"""Deterministic, no-LLM sectioning.

Splits parsed pages into a heading hierarchy (ATX ``#``-style headings and
setext ``===``/``---`` underlines; headings inside fenced code blocks or
HTML comments never split), keeping fenced code blocks and tables attached
to their section.
Each section records the 1-based page span it came from.

Sources whose total text is under ``min_chars`` characters (default
``TOO_SMALL_CHARS``; overridable via ``okfsmith ingest --min-chars``) are
marked ``too_small=True`` so downstream ingest defers entity creation
instead of emitting stub concepts.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

TOO_SMALL_CHARS = 1000

# CommonMark ATX heading: up to three leading spaces (four or more is an
# indented code block), 1-6 hashes, then either end-of-line or whitespace
# plus the title. The optional closing sequence is stripped separately in
# _heading_title because it must be preceded by whitespace — the old
# trailing ``#*`` in this pattern ate the ``#`` in ``## C#``, titling the
# section "C", and the anchored ``^#`` missed indented headings entirely.
_HEADING_RE = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*$")
_CLOSING_HASHES_RE = re.compile(r"(?:^|[ \t])#+[ \t]*$")


def _heading_title(raw: str | None) -> str:
    """Title text with a CommonMark closing sequence removed.

    ``## Title ##`` -> ``Title`` and ``## ##`` -> ``""``, but a ``#``
    glued to the title (``## C#``) is part of the title and stays.
    """
    return _CLOSING_HASHES_RE.sub("", raw or "").strip()
# A fence is a run of 3+ backticks or 3+ tildes plus an optional info
# string. The run's character and length matter (CommonMark): a fence
# only closes on a run of the *same* character at least as long as the
# opening run, with nothing after it but whitespace. Toggling on any
# fence-looking line let a ``` example inside a ```` fence (or a ~~~
# line inside a ``` fence) end the block early, so a ``#`` line that
# was still code split a section — and the real closing fence then
# re-opened a phantom block that swallowed the next real heading.
_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")

# Setext heading underline (CommonMark): up to three leading spaces, then a
# run of ``=`` (level 1) or ``-`` (level 2) and nothing else. It only makes
# a heading when the line(s) directly above it form a paragraph — after a
# blank line ``---`` is a thematic break and ``===`` is plain paragraph
# text, and after a list, blockquote, table, or fence it is not a heading
# either. The old sectioner knew ATX only, so a document written with
# setext headings (the other standard Markdown heading form, common in
# older docs and README files) never split at all: the whole file became
# one unheaded preamble section, titles and underlines included in the
# body text.
_SETEXT_RE = re.compile(r"^ {0,3}(=+|-+)[ \t]*$")

# HTML comments are not content: a commented-out draft section (common in
# READMEs and docs) must not split, any more than a heading inside a fence
# does — the old sectioner had no comment state, so ``<!--`` … ``# Draft``
# … ``-->`` emitted a phantom section (and a draft concept downstream),
# and a license comment before the first heading became a preamble section
# titled after the comment itself. An opener inside an inline code span
# (`` `<!--` ``, documenting the syntax) is literal text, not a comment;
# markers inside a fenced block are code and never toggle the state.
_COMMENT_OR_CODE_RE = re.compile(r"(`+)(?:(?!\1).)*?\1|<!--")


def _strip_comment_spans(line: str, in_comment: bool) -> tuple[str, bool]:
    """*line* with HTML-comment spans removed, plus the end-of-line state.

    *in_comment* is the state carried from the previous line. Inline code
    spans are kept verbatim and an opener inside one does not start a
    comment. Inside a comment the first ``-->`` closes it (comment content
    is raw HTML, so code spans do not apply there); text after the close
    is scanned again, so ``--> <!--`` reopens on the same line.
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
            # Inline code span: literal text, keep it and scan past it.
            out.append(rest[: match.end()])
            rest = rest[match.end() :]
            continue
        out.append(rest[: match.start()])
        rest = rest[match.start() :]
        in_comment = True
    return "".join(out), in_comment


def _visible_lines(lines: list[str]) -> list[str]:
    """*lines* with HTML-comment spans removed (fenced code verbatim).

    Line count is preserved — a fully commented line becomes ``""`` — so
    callers can tell real content from comment-only text.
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
# Lines that cannot be (part of) a setext title paragraph: list items,
# blockquotes, table rows, thematic breaks, and indented code. A trailing
# block containing one of these is not a paragraph, so an underline below
# it keeps its non-heading meaning.
_NOT_PARAGRAPH_RE = re.compile(
    r"^ {0,3}(?:[-*+] |\d{1,9}[.)] |>|\|)"
    r"|^ {0,3}(?:(?:-[ \t]*){3,}|(?:\*[ \t]*){3,}|(?:_[ \t]*){3,})$"
)


def _setext_title(lines: list[str]) -> tuple[str, int] | None:
    """Setext title at the end of *lines*, as ``(title, line_count)``.

    The title is the trailing paragraph block: the run of non-blank lines
    directly above the underline, joined with spaces (CommonMark renders
    the line breaks as spaces). Returns None when there is no such block
    or the block is not a paragraph (list, blockquote, table, thematic
    break, indented code, or another underline).
    """
    start = len(lines)
    while start > 0 and lines[start - 1].strip():
        start -= 1
    block = lines[start:]
    if not block:
        return None
    if block[0].startswith(("    ", "\t")):
        return None  # indented code block, not a paragraph
    for line in block:
        if _NOT_PARAGRAPH_RE.match(line) or _SETEXT_RE.match(line):
            return None
        if _FENCE_RE.match(line):
            return None
        visible, still_open = _strip_comment_spans(line, False)
        if still_open or visible != line:
            # A real HTML comment in the block interrupts the paragraph
            # (CommonMark HTML block), so the underline is not a heading.
            # An opener inside an inline code span is literal title text:
            # the strip keeps it verbatim, so it does not fire this check.
            return None
    return " ".join(line.strip() for line in block), len(block)


@dataclass
class Section:
    title: str
    level: int                       # 1..6 for headings; 0 = unheaded preamble
    text: str                        # body text (heading line excluded)
    page_span: tuple[int, int]       # (first_page, last_page), 1-based
    tables: list[list[list[str]]] = field(default_factory=list)


@dataclass
class DocumentSections:
    sections: list[Section]
    too_small: bool                  # True -> defer entity creation


@dataclass
class _OpenSection:
    title: str
    level: int
    lines: list[str]
    # Page each body line came from, parallel to ``lines``, plus the page
    # the heading itself was on. Tracked per line (not as a set) so a
    # setext title lifted out of the body takes its pages with it instead
    # of stretching the previous section's span onto the title's page.
    line_pages: list[int]
    heading_page: int


def _flush(open_sec: _OpenSection | None, out: list[Section]) -> None:
    if open_sec is None:
        return
    title = open_sec.title
    if open_sec.level == 0:
        # A preamble of nothing but blank lines (a document that starts
        # with empty lines before its first heading) is not a section.
        # The old check only dropped a preamble with zero lines, so the
        # blank lines produced a phantom empty section titled after the
        # first non-blank line of the document — often the raw heading
        # line itself, ``#`` included. A comment-only preamble (a license
        # header before the first heading) is the same phantom, so the
        # check runs on comment-stripped lines; when real preamble text
        # follows a comment, the title comes from that text, not from
        # the comment line the section was opened with.
        content = [
            line.strip() for line in _visible_lines(open_sec.lines) if line.strip()
        ]
        if not content:
            return
        title = content[0][:80]
    pages = sorted({open_sec.heading_page, *open_sec.line_pages})
    span = (pages[0], pages[-1]) if pages else (0, 0)
    out.append(
        Section(
            title=title,
            level=open_sec.level,
            text="\n".join(open_sec.lines).strip(),
            page_span=span,
            tables=[],
        )
    )


def section(parsed, min_chars: int = TOO_SMALL_CHARS) -> DocumentSections:
    """Split a ParsedDocument into sections.

    *min_chars* is the stub-prevention threshold: sources whose total text
    is shorter are flagged ``too_small``. Callers expose it to users as
    ``--min-chars``; the default preserves the historical 1000-char floor.
    """
    pages = list(parsed.pages or [])
    total_chars = sum(len(p.text or "") for p in pages)

    # Flatten to (page_number, line) pairs, tracking fenced code blocks.
    lines: list[tuple[int, str]] = []
    for pg in pages:
        for line in (pg.text or "").splitlines():
            lines.append((pg.number, line))

    sections: list[Section] = []
    current: _OpenSection | None = None
    # Open fence as (character, run length); None when not in a fence.
    fence: tuple[str, int] | None = None
    # Inside an HTML comment: lines are kept as body text but can never
    # split a section or open a fence.
    in_comment = False

    def new_section(title: str, level: int, page: int) -> None:
        nonlocal current
        _flush(current, sections)
        current = _OpenSection(
            title=title, level=level, lines=[], line_pages=[], heading_page=page
        )

    for page_no, line in lines:
        was_comment = in_comment
        fence_match = _FENCE_RE.match(line)
        if fence is None and not in_comment:
            if fence_match and not (
                fence_match.group(1).startswith("`") and "`" in fence_match.group(2)
            ):
                # Opening fence. A backtick fence's info string may not
                # itself contain a backtick (CommonMark) — such a line
                # is ordinary text, not a fence.
                run = fence_match.group(1)
                fence = (run[0], len(run))
        elif fence is not None and fence_match:
            run, info = fence_match.group(1), fence_match.group(2)
            if run[0] == fence[0] and len(run) >= fence[1] and not info.strip():
                fence = None
        if fence is None:
            # Not in a fence (a just-opened fence keeps ``fence`` set, so
            # comment markers in its info string stay inert; a just-closed
            # fence line carries no markers by construction). Update the
            # comment state from this line before any ``continue`` below,
            # so a heading that opens a comment (``## Title <!--``) still
            # comments out the lines that follow.
            _, in_comment = _strip_comment_spans(line, in_comment)
        heading = (
            _HEADING_RE.match(line) if fence is None and not was_comment else None
        )
        if heading:
            new_section(_heading_title(heading.group(2)), len(heading.group(1)), page_no)
            continue
        if fence is None and not was_comment and current is not None:
            setext = _SETEXT_RE.match(line)
            if setext:
                found = _setext_title(current.lines)
                if found is not None:
                    title, count = found
                    title_page = current.line_pages[-count]
                    del current.lines[-count:]
                    del current.line_pages[-count:]
                    level = 1 if setext.group(1).startswith("=") else 2
                    new_section(title, level, title_page)
                    continue
        if current is None:
            # Preamble before any heading.
            first = next((ln for _, ln in lines if ln.strip()), "")
            new_section(first.strip()[:80] or "Untitled", 0, page_no)
        current.lines.append(line)
        current.line_pages.append(page_no)

    _flush(current, sections)

    # Attach each page's tables to the first section touching that page.
    page_tables = {pg.number: list(pg.tables or []) for pg in pages}
    for page_no, tables in page_tables.items():
        if not tables:
            continue
        for sec in sections:
            if sec.page_span[0] <= page_no <= sec.page_span[1]:
                sec.tables.extend(tables)
                break

    return DocumentSections(
        sections=sections,
        too_small=total_chars < min_chars,
    )


__all__ = ["Section", "DocumentSections", "section", "TOO_SMALL_CHARS"]
