"""Office / misc document parsing via MarkItDown (MIT).

Covers DOCX, PPTX, XLSX, HTML, CSV, ZIP and images. MarkItDown is
used for its markdown output; markdown pipe-tables in that output are also
converted into structured Page.tables.

(MD/TXT are handled by parsers.text with the stdlib, so the base install
can ingest them without this extra.)

Special cases handled here instead of plain MarkItDown:
  * XLSX -> one Page per sheet (via openpyxl, a MarkItDown extra), so sheet
    structure survives instead of one merged blob.
  * CSV  -> one Page with one table (stdlib csv module).
  * DOCX -> when MarkItDown's own conversion fails, mammoth is tried
    directly: MarkItDown >=0.1.9 pre-processes ``word/document.xml`` with
    BeautifulSoup (``features="xml"``), which strips the ``w:`` namespace
    prefixes, so mammoth then cannot find ``w:body`` and every .docx fails
    with "Could not find the body element". Mammoth on its own reads the
    same file fine, so the fallback keeps .docx ingest working; its HTML
    output is used for table structure because mammoth's markdown flattens
    tables to plain paragraphs.
  * ZIP  -> members are extracted and parsed recursively (depth 1). Text
    members (.md/.txt) use the stdlib text parser so generic zips work
    without the ``office`` extra; repeated member names are deduped
    (last occurrence wins, logged) and symlink members are skipped, per
    :mod:`ziputil`.
  * images (png/jpg/...) -> single Page with needs_ocr=True: no text layer,
    escalated to the OCR/vision tier by the router. No textless stub is
    emitted as content.

Requires the ``office`` extra: ``pip install "okfsmith[office]"``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from . import Page, ParsedDocument

import csv
import io
import logging
import re
import tempfile
import zipfile
from html.parser import HTMLParser
from pathlib import Path

from .ziputil import safe_extract

log = logging.getLogger(__name__)

_IMAGE_SUFFIXES = frozenset(
    {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tiff", ".tif", ".webp"}
)

# Zip members with these suffixes are stdlib-readable text: they go through
# parsers.text (no office extra needed), mirroring parse_file's Tier-1
# routing instead of falling through to MarkItDown.
_TEXT_SUFFIXES = frozenset({".md", ".markdown", ".txt"})


def _markitdown():
    try:
        from markitdown import MarkItDown
    except ImportError as exc:
        raise RuntimeError(
            "markitdown is not installed; install okfsmith with the office "
            'extra (`pip install "okfsmith[office]"`) to parse this file type'
        ) from exc
    return MarkItDown()


# A GFM delimiter cell: optional alignment colons around one or more
# hyphens (``---``, ``:---``, ``---:``, ``:-:``). The old check accepted
# any run of ``-: `` characters, so a colon-only row counted as a
# separator and was silently dropped from the table.
_DELIMITER_CELL_RE = re.compile(r"^:?-+:?$")
# Fence tracking mirrors parsers.sectioning: a block only closes on a run
# of the same character at least as long as the opening run, with nothing
# after it but whitespace.
_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
# HTML-comment tracking also mirrors parsers.sectioning: a commented-out
# table is not data, any more than a fenced example is. An opener inside
# an inline code span is literal text; markers inside a fence are code.
_COMMENT_OR_CODE_RE = re.compile(r"(`+)(?:(?!\1).)*?\1|<!--")


def _strip_comment_spans(line: str, in_comment: bool) -> tuple[str, bool]:
    """*line* with HTML-comment spans removed, plus the end-of-line state.

    Mirrors ``parsers.sectioning._strip_comment_spans``: inline code spans
    are kept verbatim and an opener inside one does not start a comment;
    inside a comment the first ``-->`` closes it and the remainder is
    scanned again.
    """
    out: list[str] = []
    rest = line
    while rest:
        if in_comment:
            end = rest.find("-->")
            if end == -1:
                return "".join(out), True
            rest = rest[end + 3 :]
            in_comment = False
            continue
        match = _COMMENT_OR_CODE_RE.search(rest)
        if match is None:
            out.append(rest)
            break
        if match.group(1) is not None:
            out.append(rest[: match.end()])
            rest = rest[match.end() :]
            continue
        out.append(rest[: match.start()])
        rest = rest[match.start() :]
        in_comment = True
    return "".join(out), in_comment


def _visible_markdown_lines(lines: list[str]) -> list[str]:
    """*lines* with HTML-comment spans removed (fenced code verbatim).

    Line count is preserved — a fully commented line becomes ``""`` — so
    a comment between a header row and its delimiter row still breaks the
    table, exactly as the blank line it renders as would.
    """
    visible: list[str] = []
    fence: tuple[str, int] | None = None
    in_comment = False
    for line in lines:
        fence_match = _FENCE_RE.match(line)
        if fence is None and not in_comment and fence_match and not (
            fence_match.group(1).startswith("`") and "`" in fence_match.group(2)
        ):
            run = fence_match.group(1)
            fence = (run[0], len(run))
            visible.append(line)
            continue
        if fence is not None:
            if fence_match:
                run, info = fence_match.group(1), fence_match.group(2)
                if run[0] == fence[0] and len(run) >= fence[1] and not info.strip():
                    fence = None
            visible.append(line)
            continue
        stripped, in_comment = _strip_comment_spans(line, in_comment)
        visible.append(stripped)
    return visible


def _split_table_row(line: str) -> list[str] | None:
    """Split one markdown table row into cells, or None if it has no pipe.

    The outer pipes are optional in GFM (``Name | Age`` is a two-cell
    row), and ``\\|`` is an escaped literal pipe inside a cell, not a
    separator — the old ``line.strip("|").split("|")`` missed every
    table written without outer pipes and split escaped pipes into
    phantom cells.
    """
    text = line.strip()
    cells: list[str] = []
    current: list[str] = []
    saw_pipe = False
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text) and text[i + 1] in "\\|":
            current.append(text[i + 1])
            i += 2
            continue
        if ch == "|":
            saw_pipe = True
            cells.append("".join(current))
            current = []
            i += 1
            continue
        current.append(ch)
        i += 1
    if not saw_pipe:
        return None
    cells.append("".join(current))
    if text.startswith("|"):
        cells = cells[1:]
    # A trailing pipe is an outer pipe unless escaped (odd run of
    # backslashes before it); ``\\|`` is an escaped backslash plus an
    # outer pipe.
    trailing_backslashes = len(text) - len(text[:-1].rstrip("\\")) - 1
    if text.endswith("|") and trailing_backslashes % 2 == 0:
        cells = cells[:-1]
    return [c.strip() for c in cells] or None


def _is_delimiter_row(cells: list[str] | None, width: int) -> bool:
    """True for a GFM delimiter row matching the header's cell count."""
    return (
        cells is not None
        and len(cells) == width
        and all(_DELIMITER_CELL_RE.match(c) for c in cells)
    )


def markdown_tables(md_text: str) -> list[list[list[str]]]:
    """Extract GitHub-style pipe tables from markdown text.

    Returns a list of tables; each table is a list of rows; each row a list
    of cell strings. A table is a header row followed by a delimiter row
    (``|---|---|``) with the same cell count, then body rows; the
    delimiter row is dropped and ragged body rows are padded/truncated
    to the header width, per GFM. Pipe lines inside fenced code blocks
    are examples, not tables, a commented-out table is not data, and a
    lone pipe line is not a table.
    """
    tables: list[list[list[str]]] = []
    current: list[list[str]] = []
    # Open fence as (character, run length); None when not in a fence.
    fence: tuple[str, int] | None = None

    def flush() -> None:
        nonlocal current
        if current:
            tables.append(current)
            current = []

    lines = _visible_markdown_lines(md_text.splitlines())
    i = 0
    while i < len(lines):
        line = lines[i]
        fence_match = _FENCE_RE.match(line)
        if fence is None:
            if fence_match and not (
                fence_match.group(1).startswith("`") and "`" in fence_match.group(2)
            ):
                flush()
                run = fence_match.group(1)
                fence = (run[0], len(run))
                i += 1
                continue
        else:
            if fence_match:
                run, info = fence_match.group(1), fence_match.group(2)
                if run[0] == fence[0] and len(run) >= fence[1] and not info.strip():
                    fence = None
            i += 1
            continue

        cells = _split_table_row(line)
        if current:
            if cells is not None:
                width = len(current[0])
                current.append((cells + [""] * width)[:width])
                i += 1
                continue
            flush()
            continue  # re-examine this line as a possible header
        if cells is not None and i + 1 < len(lines):
            delimiter = _split_table_row(lines[i + 1])
            if _is_delimiter_row(delimiter, len(cells)):
                current = [cells]
                i += 2
                continue
        i += 1
    flush()
    return tables


def _page_from_markdown(number: int, text: str) -> Page:
    from . import Page

    text = (text or "").strip()
    return Page(
        number=number,
        text=text,
        tables=markdown_tables(text),
        needs_ocr=not bool(text),
    )


def _parse_xlsx(path: Path) -> ParsedDocument:
    """One Page per sheet, via openpyxl (no MarkItDown merge)."""
    from . import Page, ParsedDocument

    try:
        import openpyxl
    except ImportError:
        log.warning("openpyxl missing; falling back to MarkItDown for %s", path.name)
        return _parse_with_markitdown(path)

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    pages: list[Page] = []
    for i, name in enumerate(wb.sheetnames, start=1):
        ws = wb[name]
        rows: list[list[str]] = []
        for row in ws.iter_rows(values_only=True):
            cells = ["" if v is None else str(v) for v in row]
            if any(cells):
                rows.append(cells)
        if not rows:
            pages.append(Page(number=i, text="", tables=[], needs_ocr=False))
            continue
        md = "\n".join("| " + " | ".join(r) + " |" for r in rows)
        pages.append(Page(number=i, text=f"## {name}\n\n{md}", tables=[rows]))
    wb.close()
    return ParsedDocument(
        pages=pages,
        meta={"source": str(path), "tier": "TIER1_LOCAL", "parser": "openpyxl"},
    )


def _parse_csv(path: Path) -> ParsedDocument:
    from . import ParsedDocument

    with open(path, newline="", encoding="utf-8-sig") as fh:
        rows = [list(row) for row in csv.reader(fh) if any(row)]
    md = "\n".join("| " + " | ".join(r) + " |" for r in rows)
    page = _page_from_markdown(1, md)
    page.tables = [rows] if rows else []
    return ParsedDocument(
        pages=[page],
        meta={"source": str(path), "tier": "TIER1_LOCAL", "parser": "csv"},
    )


def _parse_zip_member(member: Path, _depth: int) -> ParsedDocument:
    """Dispatch one extracted zip member to the right parser.

    Mirrors :func:`parse_file`'s Tier-1 routing: text members (``.md`` /
    ``.txt``) go through :mod:`parsers.text` (stdlib only), so generic zips
    parse on a base install instead of warn-and-skipping every member.
    Everything else goes to :func:`parse_office`, which handles CSV/XLSX,
    images and MarkItDown types itself.
    """
    from . import text

    if member.suffix.lower() in _TEXT_SUFFIXES:
        return text.parse_text_file(member)
    return parse_office(member, _depth=_depth + 1)


def _parse_zip(path: Path, _depth: int = 0, _prefix: str = "") -> ParsedDocument:
    from . import ParsedDocument

    pages: list = []
    with tempfile.TemporaryDirectory(prefix="okfsmith-zip-") as tmp:
        with zipfile.ZipFile(path) as zf:
            safe_extract(zf, tmp)
        members = sorted(
            p for p in Path(tmp).rglob("*") if p.is_file() and not p.name.startswith(".")
        )
        for member in members:
            rel = _prefix + member.relative_to(tmp).as_posix()
            try:
                if member.suffix.lower() == ".zip":
                    if _depth >= 1:
                        log.warning(
                            "zip member %s skipped: nested zip below depth limit",
                            rel,
                        )
                        continue
                    # Depth-1 recursion, as the module docstring promises.
                    # The recursive call labels its own pages with _prefix,
                    # so they must not be relabeled again below.
                    sub = _parse_zip(member, _depth=_depth + 1, _prefix=f"{rel}/")
                    nested = True
                else:
                    sub = _parse_zip_member(member, _depth=_depth)
                    nested = False
            except Exception as exc:  # one bad member must not kill the zip
                log.warning("zip member %s skipped: %s", rel, exc)
                continue
            for pg in sub.pages:
                if not nested:
                    pg.text = f"[{rel}]\n\n{pg.text}" if pg.text else f"[{rel}]"
                pg.number = len(pages) + 1
                pages.append(pg)
    return ParsedDocument(
        pages=pages,
        meta={"source": str(path), "tier": "TIER1_LOCAL", "parser": "zip"},
    )


def _parse_image(path: Path) -> ParsedDocument:
    """Images have no text layer: flag for the OCR/vision tier, no stub text."""
    from . import Page, ParsedDocument

    return ParsedDocument(
        pages=[Page(number=1, text="", tables=[], needs_ocr=True)],
        meta={
            "source": str(path),
            "tier": "TIER3_OCR",
            "parser": "none",
            "note": "image file: no text layer; needs OCR/vision tier",
        },
    )


def _parse_with_markitdown(path: Path) -> ParsedDocument:
    from . import ParsedDocument

    md = _markitdown()
    try:
        result = md.convert(str(path))
    except Exception as exc:
        # A converter failure must not silently drop a readable file: for
        # .docx, MarkItDown >=0.1.9 breaks on its own pre-processor (see
        # _parse_docx_with_mammoth), so retry through mammoth directly.
        # Any other suffix, or a mammoth failure too, re-raises the
        # original error so parse_file's graceful skip still applies.
        if path.suffix.lower() != ".docx":
            raise
        log.warning(
            "markitdown failed for %s (%s: %s); retrying with mammoth",
            path.name,
            type(exc).__name__,
            exc,
        )
        try:
            return _parse_docx_with_mammoth(path)
        except Exception:
            raise exc from None
    text = (result.text_content or "").strip()
    page = _page_from_markdown(1, text)
    return ParsedDocument(
        pages=[page],
        meta={"source": str(path), "tier": "TIER1_LOCAL", "parser": "markitdown"},
    )


class _TableParser(HTMLParser):
    """Collect outermost ``<table>`` elements as lists of cell-text rows.

    Cell text accumulates across nested inline tags (mammoth wraps cell
    content in ``<p>``); nested tables are ignored rather than merged into
    the outer row. Never raises on malformed HTML.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: list[list[list[str]]] = []
        self._depth = 0
        self._table: list[list[str]] | None = None
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag == "table":
            self._depth += 1
            if self._depth == 1:
                self._table = []
        elif self._depth == 1 and tag == "tr" and self._table is not None:
            self._row = []
        elif (
            self._depth == 1
            and tag in ("td", "th")
            and self._row is not None
        ):
            self._cell = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "table":
            if self._depth == 1 and self._table is not None:
                self.tables.append(self._table)
                self._table = None
            self._depth = max(0, self._depth - 1)
        elif self._depth == 1 and tag == "tr" and self._table is not None:
            if self._row is not None:
                self._table.append(self._row)
            self._row = None
        elif (
            self._depth == 1
            and tag in ("td", "th")
            and self._row is not None
        ):
            if self._cell is not None:
                self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif self._depth == 1 and tag in ("p", "br", "div", "li"):
            # Block boundaries inside a cell separate runs ("Ada" + "Lovelace"
            # from two <p>s); the join at cell close collapses the space.
            if self._cell is not None:
                self._cell.append(" ")

    def handle_data(self, data: str) -> None:
        if self._depth == 1 and self._cell is not None:
            self._cell.append(data)


def html_tables(html: str) -> list[list[list[str]]]:
    """Extract tables from an HTML fragment (see :class:`_TableParser`)."""
    parser = _TableParser()
    try:
        parser.feed(html or "")
        parser.close()
    except Exception:
        return []
    return [t for t in parser.tables if t]


def _parse_docx_with_mammoth(path: Path) -> ParsedDocument:
    """Parse a .docx directly with mammoth (MarkItDown fallback).

    MarkItDown >=0.1.9 pre-processes ``word/document.xml`` with
    BeautifulSoup (``features="xml"``), which strips the ``w:`` namespace
    prefixes from every element; mammoth then cannot find ``w:body`` and
    raises ``ValueError: Could not find the body element`` for any .docx
    — including files mammoth converts fine on its own (verified against
    markitdown 0.1.9 / mammoth 1.13.0 / beautifulsoup4 4.15.0). The page
    text comes from mammoth's markdown; tables come from its HTML output,
    because mammoth's markdown flattens tables to plain paragraphs.
    """
    from . import ParsedDocument

    try:
        import mammoth
    except ImportError as exc:
        raise RuntimeError(
            "mammoth is not installed; install okfsmith with the office "
            'extra (`pip install "okfsmith[office]"`) to parse this file type'
        ) from exc
    data = path.read_bytes()
    md_text = mammoth.convert_to_markdown(io.BytesIO(data)).value
    html = mammoth.convert_to_html(io.BytesIO(data)).value
    page = _page_from_markdown(1, md_text)
    tables = html_tables(html)
    if tables:
        page.tables = tables
    return ParsedDocument(
        pages=[page],
        meta={
            "source": str(path),
            "tier": "TIER1_LOCAL",
            "parser": "mammoth",
            "note": "markitdown conversion failed; parsed with mammoth directly",
        },
    )


def parse_office(path: str | Path, _depth: int = 0) -> ParsedDocument:
    """Parse an office/misc file into a ParsedDocument."""
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix in _IMAGE_SUFFIXES:
        return _parse_image(p)
    if suffix == ".xlsx":
        return _parse_xlsx(p)
    if suffix == ".csv":
        return _parse_csv(p)
    if suffix == ".zip":
        return _parse_zip(p, _depth=_depth)
    return _parse_with_markitdown(p)


__all__ = ["parse_office", "markdown_tables", "html_tables"]
