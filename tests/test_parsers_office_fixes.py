"""Regression tests for QA findings in the office/zip parsers.

Covers:
- generic-zip member dispatch: ``.txt``/``.md``/``.csv`` members go through
  the Tier-1 stdlib parsers, not MarkItDown (the genuine
  ``test_generic_zip_members`` product bug);
- H6: nested zips recurse to depth 1, per the module docstring's promise;
- L18: repeated member names are deduped deterministically, and symlink
  members are skipped instead of ingesting their raw target text.
- 0.41.3: a .docx MarkItDown failure falls back to mammoth directly —
  MarkItDown >=0.1.9 pre-processes word/document.xml with BeautifulSoup,
  which strips the ``w:`` prefixes, so every .docx fails with "Could not
  find the body element" even though mammoth reads the same file fine.
- 0.41.20: ``markdown_tables`` follows GFM — tables without outer pipes
  are found, escaped pipes stay inside their cell, fenced-code examples
  are not tables, and a delimiter row must be real hyphens matching the
  header width (ragged body rows pad/truncate to it).
- 0.42.1: a commented-out table is not data — ``markdown_tables`` tracks
  HTML comments like fences, so ``<!--`` … table … ``-->`` is skipped
  while the real table after it is still found.
"""

import importlib.util
import io
import logging
import stat
import zipfile
from pathlib import Path

import pytest

from okfsmith.parsers import parse_file
from okfsmith.parsers.office import html_tables, markdown_tables, parse_office
from tests._helpers import write_docx

requires_office = pytest.mark.skipif(
    importlib.util.find_spec("markitdown") is None,
    reason="office extra not installed",
)


def _make_zip(path: Path, members: dict) -> Path:
    """Write *members* (name -> bytes) into a zip at *path*."""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in members.items():
            zf.writestr(name, data)
    return path


def test_zip_text_members_use_stdlib_parsers(tmp_path: Path):
    """txt members are text-parsed; csv members use the stdlib CSV parser.

    This environment has no ``office`` extra installed, so extracted content
    proves the Tier-1 parsers were used instead of MarkItDown.
    """
    zf = _make_zip(
        tmp_path / "bundle.zip",
        {
            "a.txt": b"alpha content here",
            "c.csv": b"x,y\n1,2\n",
        },
    )
    doc = parse_file(zf)
    assert doc.meta["parser"] == "zip"
    assert len(doc.pages) == 2
    texts = [p.text for p in doc.pages]
    assert any("alpha content here" in t for t in texts)
    assert any("1" in t and "2" in t for t in texts)
    # member labels survive
    assert any(t.startswith("[a.txt]") for t in texts)
    assert any(t.startswith("[c.csv]") for t in texts)
    # text content is never routed to the OCR tier
    assert all(p.needs_ocr is False for p in doc.pages)


def test_zip_md_member_dispatched_to_text_parser(tmp_path: Path):
    """md/txt members of a zip go through the stdlib text parser.

    Called via parse_office directly: parse_file routes md-containing zips
    to the Notion parser, but the office zip dispatcher itself must still
    send text members to parsers.text rather than MarkItDown.
    """
    zf = _make_zip(
        tmp_path / "t.zip",
        {
            "doc.md": b"# T\n\n| a | b |\n|---|---|\n| 1 | 2 |\n",
            "n.txt": b"plain text member",
        },
    )
    doc = parse_office(zf)
    assert doc.meta["parser"] == "zip"
    assert len(doc.pages) == 2
    texts = [p.text for p in doc.pages]
    assert any("plain text member" in t for t in texts)
    md_page = next(p for p in doc.pages if p.text.startswith("[doc.md]"))
    assert md_page.tables == [[["a", "b"], ["1", "2"]]]
    assert all(p.needs_ocr is False for p in doc.pages)


def test_nested_zip_recursed_to_depth_1(tmp_path: Path):
    inner = io.BytesIO()
    with zipfile.ZipFile(inner, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("data.csv", "a,b\n1,2\n")
        zf.writestr("note.txt", "inner text content")
    outer = _make_zip(
        tmp_path / "outer.zip",
        {"top.txt": b"top level text", "inner.zip": inner.getvalue()},
    )
    doc = parse_file(outer)
    texts = [p.text for p in doc.pages]
    assert len(doc.pages) == 3
    assert any("top level text" in t for t in texts)
    assert any("inner text content" in t for t in texts)
    assert any("1" in t and "2" in t for t in texts)
    # nested members are labeled with their path inside the outer zip
    assert any(t.startswith("[inner.zip/data.csv]") for t in texts)
    assert any(t.startswith("[inner.zip/note.txt]") for t in texts)


def test_nested_zip_below_depth_1_skipped_with_warning(tmp_path: Path, caplog):
    deep = io.BytesIO()
    with zipfile.ZipFile(deep, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("deep.txt", "too deep content")
    mid = io.BytesIO()
    with zipfile.ZipFile(mid, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("mid.txt", "mid level content")
        zf.writestr("deep.zip", deep.getvalue())
    outer = _make_zip(tmp_path / "outer.zip", {"mid.zip": mid.getvalue()})
    with caplog.at_level(logging.WARNING, logger="okfsmith.parsers.office"):
        doc = parse_file(outer)
    texts = [p.text for p in doc.pages]
    assert any("mid level content" in t for t in texts)
    assert not any("too deep content" in t for t in texts)
    assert any("below depth limit" in r.message for r in caplog.records)


def test_duplicate_member_names_deduped_deterministically(tmp_path: Path, caplog):
    zf = tmp_path / "dups.zip"
    with zipfile.ZipFile(zf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("dup.txt", "first occurrence")
        z.writestr("other.txt", "other content")
        z.writestr("dup.txt", "second occurrence")
    with caplog.at_level(logging.WARNING, logger="okfsmith.parsers.ziputil"):
        doc = parse_file(zf)
    dup_pages = [p for p in doc.pages if p.text.startswith("[dup.txt]")]
    assert len(dup_pages) == 1
    # last occurrence wins (documented, matches zipfile's name lookup)
    assert "second occurrence" in dup_pages[0].text
    assert "first occurrence" not in dup_pages[0].text
    assert any("duplicate zip member" in r.message for r in caplog.records)
    # deterministic: same archive parses identically every time
    doc2 = parse_file(zf)
    assert [p.text for p in doc2.pages] == [p.text for p in doc.pages]


def test_symlink_member_not_ingested_as_content(tmp_path: Path, caplog):
    zf = tmp_path / "link.zip"
    link_info = zipfile.ZipInfo("evil.txt")
    link_info.external_attr = (stat.S_IFLNK | 0o777) << 16
    with zipfile.ZipFile(zf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("ok.txt", "legit content")
        z.writestr(link_info, "/etc/passwd")
    with caplog.at_level(logging.WARNING, logger="okfsmith.parsers.ziputil"):
        doc = parse_file(zf)
    texts = [p.text for p in doc.pages]
    assert any("legit content" in t for t in texts)
    assert not any("/etc/passwd" in t for t in texts)
    assert not any("evil.txt" in t for t in texts)
    assert any("symlink" in r.message for r in caplog.records)


# ------------------------------------------------- 0.41.3: docx mammoth fallback ------


def test_html_tables_extracts_cells():
    """Header cells, nested <p> wrappers, whitespace collapse, multi-table."""
    html = (
        "<table><tr><th> Task </th><th>Owner</th></tr>"
        "<tr><td><p>Design</p></td><td><p>Ada</p><p>Lovelace</p></td></tr></table>"
        "<p>between</p>"
        "<table><tr><td>  spaced   out  </td></tr></table>"
    )
    assert html_tables(html) == [
        [["Task", "Owner"], ["Design", "Ada Lovelace"]],
        [["spaced out"]],
    ]
    assert html_tables("") == []
    assert html_tables("<p>no tables here</p>") == []


def test_html_tables_ignores_nested_table():
    """A table nested inside a cell must not merge into the outer row."""
    html = (
        "<table><tr><td>outer</td><td>"
        "<table><tr><td>inner</td></tr></table>"
        "</td></tr></table>"
    )
    assert html_tables(html) == [[["outer", ""]]]


@requires_office
def test_docx_markitdown_failure_falls_back_to_mammoth(tmp_path: Path, monkeypatch):
    """A MarkItDown .docx failure retries through mammoth directly.

    Pins the fallback independently of the installed MarkItDown version:
    force its convert() to raise exactly like the >=0.1.9 pre-processor
    does ("Could not find the body element"), and the same file must
    still parse — heading in the text, table rows structured, parser
    honestly reported as mammoth.
    """
    from markitdown import MarkItDown

    docx = write_docx(
        tmp_path / "notes.docx",
        "Project Notes",
        ["Kickoff went well. " * 30],
        table=[["Task", "Owner"], ["Design", "Ada"]],
    )

    def _boom(self, *args, **kwargs):
        raise ValueError(
            "Could not find the body element: are you sure this is a docx file?"
        )

    monkeypatch.setattr(MarkItDown, "convert", _boom)
    doc = parse_file(docx)
    assert len(doc.pages) == 1
    assert "Project Notes" in doc.pages[0].text
    assert doc.pages[0].tables == [[["Task", "Owner"], ["Design", "Ada"]]]
    assert doc.meta["parser"] == "mammoth"
    assert "error" not in doc.meta


@requires_office
def test_docx_markitdown_failure_for_non_docx_still_skips(tmp_path: Path, monkeypatch):
    """The mammoth fallback is .docx-only: other types still skip cleanly."""
    from markitdown import MarkItDown

    html = tmp_path / "page.html"
    html.write_text("<h1>Hello</h1><p>world</p>", encoding="utf-8")

    def _boom(self, *args, **kwargs):
        raise RuntimeError("converter exploded")

    monkeypatch.setattr(MarkItDown, "convert", _boom)
    doc = parse_file(html)
    assert doc.pages == []
    assert "error" in doc.meta


@requires_office
def test_corrupt_docx_still_skips_gracefully(tmp_path: Path):
    """A genuinely unreadable .docx still warns-and-skips, never crashes.

    Mammoth fails on it too, so the original MarkItDown error is the one
    reported in meta — the fallback must not mask a corrupt file as a
    successful (empty) parse.
    """
    bad = tmp_path / "bad.docx"
    bad.write_bytes(b"this is not a docx at all \x00\x01\x02")
    doc = parse_file(bad)
    assert doc.pages == []
    assert "error" in doc.meta


def test_markdown_table_without_outer_pipes():
    """GFM outer pipes are optional; the old extractor missed these."""
    md = "Name | Age\n---|---\nAda | 36\n"
    assert markdown_tables(md) == [[["Name", "Age"], ["Ada", "36"]]]
    # Alignment colons in the delimiter row are still a delimiter.
    md = "Name | Age\n:---|---:\nAda | 36\n"
    assert markdown_tables(md) == [[["Name", "Age"], ["Ada", "36"]]]


def test_markdown_table_escaped_pipe_stays_in_cell():
    md = "| Expr | Val |\n|---|---|\n| a \\| b | 1 |\n"
    assert markdown_tables(md) == [[["Expr", "Val"], ["a | b", "1"]]]


def test_markdown_table_in_fenced_code_is_not_a_table():
    """A table shown as a code example must not become a real table,
    and the real table after the fence must still be found."""
    md = (
        "```md\n| A |\n|---|\n| example |\n```\n\n"
        "| B |\n|---|\n| real |\n"
    )
    assert markdown_tables(md) == [[["B"], ["real"]]]


def test_markdown_table_delimiter_must_be_real_and_match_width():
    # Colon-only "separator" is not a delimiter row.
    assert markdown_tables("| A |\n| : |\n| 1 |\n") == []
    # Delimiter narrower than the header is not a table (GFM).
    assert markdown_tables("A | B\n---\n1 | 2\n") == []
    # No delimiter row at all: pipe lines alone are not a table.
    assert markdown_tables("| A | B |\n| 1 | 2 |\n") == []
    assert markdown_tables("hello\n|\nworld\n") == []
    # Ragged body rows pad/truncate to the header width.
    md = "| A | B |\n|---|---|\n| 1 |\n| 2 | 3 | 4 |\n"
    assert markdown_tables(md) == [[["A", "B"], ["1", ""], ["2", "3"]]]


def test_markdown_table_in_html_comment_is_not_a_table():
    """A commented-out table is not data, and the real table after the
    comment must still be found. A trailing comment on a header row is
    not part of the last cell, and comment markers inside a fence do not
    comment out what follows."""
    md = (
        "<!--\nName | Age\n--- | ---\nBob | 3\n-->\n\n"
        "Real | Table\n--- | ---\nAnn | 4\n"
    )
    assert markdown_tables(md) == [[["Real", "Table"], ["Ann", "4"]]]
    md = "Name | Age <!-- people -->\n--- | ---\nAda | 36\n"
    assert markdown_tables(md) == [[["Name", "Age"], ["Ada", "36"]]]
    md = "```\n<!--\n```\n\nA | B\n--- | ---\n1 | 2\n"
    assert markdown_tables(md) == [[["A", "B"], ["1", "2"]]]
