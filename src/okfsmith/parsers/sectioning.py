"""Deterministic, no-LLM sectioning.

Splits parsed pages into a heading hierarchy (ATX ``#``-style headings;
``#`` inside fenced code blocks never splits), keeping fenced code blocks
and tables attached to their section. Each section records the 1-based page
span it came from.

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
    pages: set[int]


def _flush(open_sec: _OpenSection | None, out: list[Section]) -> None:
    if open_sec is None or (not open_sec.lines and open_sec.level == 0):
        return
    pages = sorted(open_sec.pages)
    span = (pages[0], pages[-1]) if pages else (0, 0)
    out.append(
        Section(
            title=open_sec.title,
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

    def new_section(title: str, level: int, page: int) -> None:
        nonlocal current
        _flush(current, sections)
        current = _OpenSection(title=title, level=level, lines=[], pages={page})

    for page_no, line in lines:
        fence_match = _FENCE_RE.match(line)
        if fence is None:
            if fence_match and not (
                fence_match.group(1).startswith("`") and "`" in fence_match.group(2)
            ):
                # Opening fence. A backtick fence's info string may not
                # itself contain a backtick (CommonMark) — such a line
                # is ordinary text, not a fence.
                run = fence_match.group(1)
                fence = (run[0], len(run))
        elif fence_match:
            run, info = fence_match.group(1), fence_match.group(2)
            if run[0] == fence[0] and len(run) >= fence[1] and not info.strip():
                fence = None
        heading = _HEADING_RE.match(line) if fence is None else None
        if heading:
            new_section(_heading_title(heading.group(2)), len(heading.group(1)), page_no)
            continue
        if current is None:
            # Preamble before any heading.
            first = next((ln for _, ln in lines if ln.strip()), "")
            new_section(first.strip()[:80] or "Untitled", 0, page_no)
        current.lines.append(line)
        current.pages.add(page_no)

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
