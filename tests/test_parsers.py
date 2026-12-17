"""Tests for okfsmith.parsers: tiered, free-first document parsing.

Fixtures are hand-crafted with stdlib only (see tests/_helpers.py):
no heavy writer dependencies, no network.
"""

import hashlib
import importlib.util
import logging
import warnings
import zipfile
from pathlib import Path

import pytest

from okfsmith.core.bundle import Bundle
from okfsmith.parsers import (
    Page,
    ParsedDocument,
    dedup,
    notion,
    parse_file,
    router,
    sectioning,
)
from okfsmith.parsers.ingest_no_llm import DESCRIPTION, GENERATED_BY, ingest_no_llm
from okfsmith.parsers.router import Tier
from tests._helpers import (
    NOTION_HASH,
    text_stream,
    write_docx,
    write_notion_export,
    write_pdf,
    write_xlsx,
)

LONG_TEXT = ("Lorem ipsum dolor sit amet, consectetur adipiscing elit. " * 40).strip()


# ------------------------------------------------------------ pdf ------
def test_pdf_two_pages(tmp_path: Path):
    pdf = write_pdf(
        tmp_path / "two.pdf",
        [
            text_stream((24, "Report Title"), (12, "Page one has some text.")),
            text_stream((24, "Second Page"), (12, "More text on page two.")),
        ],
    )
    doc = parse_file(pdf)
    assert len(doc.pages) == 2
    assert doc.pages[0].number == 1
    assert "Report Title" in doc.pages[0].text
    assert "Second Page" in doc.pages[1].text
    assert all(not pg.needs_ocr for pg in doc.pages)
    assert doc.meta["parser"] == "liteparse"
    assert doc.meta["tier"] == "TIER1_LOCAL"


def test_pdf_table_extracted(tmp_path: Path):
    rows = [("Name", "Qty", "Price"), ("Apples", "10", "2.50"), ("Oranges", "5", "3.00")]
    parts = []
    y = 700
    for name, qty, price in rows:
        parts.append(f"BT /F1 12 Tf 72 {y} Td ({name}) Tj ET")
        parts.append(f"BT /F1 12 Tf 220 {y} Td ({qty}) Tj ET")
        parts.append(f"BT /F1 12 Tf 320 {y} Td ({price}) Tj ET")
        y -= 20
    pdf = write_pdf(tmp_path / "table.pdf", ["\n".join(parts)])
    doc = parse_file(pdf)
    assert len(doc.pages) == 1
    tables = doc.pages[0].tables
    assert tables, "expected at least one table from layout blocks"
    flat = [cell for row in tables[0] for cell in row]
    assert "Name" in flat and "Apples" in flat and "2.50" in flat


def test_pdf_scanned_page_needs_ocr(tmp_path: Path):
    # Vector rectangle only, no text operators -> no text layer.
    pdf = write_pdf(tmp_path / "scanned.pdf", ["0 0 100 100 re S"])
    doc = parse_file(pdf)
    assert len(doc.pages) == 1
    assert doc.pages[0].text == ""
    assert doc.pages[0].needs_ocr is True


def test_corrupt_pdf_warns_and_skips(tmp_path: Path, caplog):
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"this is not a pdf at all \x00\x01\x02")
    # M27: the skip notice goes through logging only — no warnings.warn, so
    # no RuntimeWarning and no caller file:line leaked onto stderr.
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # any warning becomes an error
        with caplog.at_level(logging.WARNING, logger="okfsmith.parsers"):
            doc = parse_file(bad)
    assert doc.pages == []
    assert "error" in doc.meta
    skipping = [
        r for r in caplog.records
        if r.name == "okfsmith.parsers" and "skipping" in r.getMessage()
    ]
    assert any("bad.pdf" in r.getMessage() for r in skipping)


def test_missing_file_skips(tmp_path: Path):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        doc = parse_file(tmp_path / "nope.pdf")
    assert doc.pages == [] and "error" in doc.meta


# ---------------------------------------------------------- office ------
# Office-format parsing needs the `office` extra (MarkItDown). CI's base
# install only has `[test]`, so these genuinely cannot run there — skip
# with a clear reason instead of failing on the graceful-degradation path.
requires_office = pytest.mark.skipif(
    importlib.util.find_spec("markitdown") is None,
    reason="office extra not installed",
)


@requires_office
def test_docx_heading_and_table(tmp_path: Path):
    docx = write_docx(
        tmp_path / "notes.docx",
        "Project Notes",
        ["Kickoff went well. " * 30],
        table=[["Task", "Owner"], ["Design", "Ada"]],
    )
    doc = parse_file(docx)
    assert len(doc.pages) == 1
    assert "Project Notes" in doc.pages[0].text
    assert any(
        ["Task", "Owner"] == row[:2]
        for table in doc.pages[0].tables
        for row in table
    ), doc.pages[0].tables


@requires_office
def test_xlsx_per_sheet_pages(tmp_path: Path):
    xlsx = write_xlsx(
        tmp_path / "data.xlsx",
        {"Sheet1": [["Name", "Qty"], ["Apples", "10"]], "Sheet2": [["X"], ["1"]]},
    )
    doc = parse_file(xlsx)
    assert len(doc.pages) == 2
    assert doc.pages[0].tables[0][0][:2] == ["Name", "Qty"]
    assert doc.pages[1].tables[0][0] == ["X"]
    assert all(not pg.needs_ocr for pg in doc.pages)


def test_txt_and_md(tmp_path: Path):
    txt = tmp_path / "hello.txt"
    txt.write_text("# Hello\n\nSome text here.")
    doc = parse_file(txt)
    assert "Hello" in doc.pages[0].text

    md = tmp_path / "doc.md"
    md.write_text("# Title\n\n| A | B |\n|---|---|\n| 1 | 2 |\n")
    doc = parse_file(md)
    assert doc.pages[0].tables[0][0] == ["A", "B"]


def test_generic_zip_members(tmp_path: Path):
    (tmp_path / "a.txt").write_text("alpha content here")
    zf = tmp_path / "bundle.zip"
    with zipfile.ZipFile(zf, "w") as z:
        z.write(tmp_path / "a.txt", "a.txt")
    doc = parse_file(zf)
    assert len(doc.pages) == 1
    assert "alpha content here" in doc.pages[0].text


def test_image_flagged_for_ocr(tmp_path: Path):
    img = tmp_path / "photo.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 64)
    doc = parse_file(img)
    assert len(doc.pages) == 1
    assert doc.pages[0].needs_ocr is True
    assert doc.pages[0].text == ""  # no textless stub content emitted


# ---------------------------------------------------------- notion ------
def test_notion_export(tmp_path: Path):
    zf = write_notion_export(tmp_path / "export.zip")
    assert notion.looks_like_notion_export(zf)

    doc = parse_file(zf)
    assert doc.meta.get("notion") is True
    assert len(doc.pages) == 2  # one md page + one CSV database export

    index = doc.meta["notion_pages"]
    md_entry = next(e for e in index if e["title"] == "My Page")
    assert md_entry["resource"] == "https://www.notion.so/workspace/My-Page-1a2b3c4d5e6f"
    assert md_entry["assets"] == ["logo.png"]

    csv_page = doc.pages[[e["title"] for e in index].index("Tasks")]
    assert csv_page.tables[0][0] == ["Task", "Owner"]

    assert notion.notion_page_title(f"My Page {NOTION_HASH}.md") == "My Page"


def test_notion_url_absent_is_none():
    assert notion.notion_resource_url("no links here") is None


# ---------------------------------------------------------- router ------
def test_route_defaults_tier1():
    assert router.route("report.pdf") is Tier.TIER1_LOCAL
    assert router.route("notes.docx") is Tier.TIER1_LOCAL
    assert router.route("export.zip") is Tier.TIER1_LOCAL


def test_route_image_tier3():
    assert router.route("scan.png") is Tier.TIER3_OCR
    assert router.route("photo.JPG") is Tier.TIER3_OCR


def test_ocr_escalations_message():
    parsed = ParsedDocument(
        pages=[
            Page(number=1, text="hello", tables=[], needs_ocr=False),
            Page(number=2, text="", tables=[], needs_ocr=True),
        ],
        meta={"source": "scan.pdf"},
    )
    msgs = router.ocr_escalations(parsed)
    assert len(msgs) == 1
    assert msgs[0] == (
        "scan.pdf: page 2 has no text layer — needs OCR tier "
        "(llamaparse/mistral/azure); skipping OCR in v1"
    )


# ------------------------------------------------------- sectioning ------
def _doc(text: str, pages: int = 1) -> ParsedDocument:
    per = [Page(number=i + 1, text=text, tables=[]) for i in range(pages)]
    return ParsedDocument(pages=per, meta={})


def test_sectioning_headings_and_code_blocks():
    text = (
        "# Alpha\n\nIntro text.\n\n"
        "```python\n# not a heading\nx = 1\n```\n\n"
        "## Beta\n\nBody of beta.\n\n"
        "### Gamma\n\nDeep text.\n"
    )
    doc = _doc(text + LONG_TEXT)
    result = sectioning.section(doc)
    assert not result.too_small
    titles = [(s.title, s.level) for s in result.sections]
    assert titles == [("Alpha", 1), ("Beta", 2), ("Gamma", 3)]
    assert "# not a heading" in result.sections[0].text  # fence kept, not split
    assert result.sections[0].page_span == (1, 1)


def test_sectioning_longer_fence_contains_shorter_fence_example():
    # A ```` fence wrapping a ``` example (the standard way to document
    # Markdown itself): the inner ``` lines are content, not closers, so
    # the ``#`` line between them must not split a section.
    text = (
        "# Alpha\n\n"
        "````markdown\n```\n# not a heading\n```\n````\n\n"
        "# Beta\n\nBody of beta.\n"
    )
    result = sectioning.section(_doc(text + LONG_TEXT))
    titles = [(s.title, s.level) for s in result.sections]
    assert titles == [("Alpha", 1), ("Beta", 1)]
    assert "# not a heading" in result.sections[0].text


def test_sectioning_other_fence_char_does_not_close():
    # A ~~~ line inside a ``` block is content. Toggling on it used to
    # split at the ``#`` line and then treat the real ``` closer as a
    # new opening fence, swallowing the next real heading entirely.
    text = (
        "# Alpha\n\n"
        "```\n~~~\n# not a heading\n```\n\n"
        "# Beta\n\nBody of beta.\n"
    )
    result = sectioning.section(_doc(text + LONG_TEXT))
    titles = [(s.title, s.level) for s in result.sections]
    assert titles == [("Alpha", 1), ("Beta", 1)]
    assert "# not a heading" in result.sections[0].text


def test_sectioning_closing_fence_with_info_does_not_close():
    # Only whitespace may follow a closing fence; "``` python" inside a
    # block is content (CommonMark), so the ``#`` line after it is code.
    text = (
        "# Alpha\n\n"
        "```python\ncode\n``` python\n# not a heading\n```\n\n"
        "# Beta\n\nBody of beta.\n"
    )
    result = sectioning.section(_doc(text + LONG_TEXT))
    titles = [(s.title, s.level) for s in result.sections]
    assert titles == [("Alpha", 1), ("Beta", 1)]
    assert "# not a heading" in result.sections[0].text


def test_sectioning_longer_run_closes_and_backtick_info_is_not_a_fence():
    # A longer run closes a shorter opening fence; and a backtick fence
    # whose info string contains a backtick is not a fence at all, so a
    # heading after it still splits.
    text = (
        "# Alpha\n\n"
        "```\n# not a heading\n````\n\n"
        "```a`b\n\n"
        "# Beta\n\nBody of beta.\n"
    )
    result = sectioning.section(_doc(text + LONG_TEXT))
    titles = [(s.title, s.level) for s in result.sections]
    assert titles == [("Alpha", 1), ("Beta", 1)]


def test_sectioning_heading_title_keeps_glued_hash():
    # A closing sequence must be preceded by whitespace (CommonMark):
    # "## C#" is a section about C#, not a section titled "C". A real
    # closing sequence ("## Title ##") is still stripped.
    text = (
        "## C#\n\nBody.\n\n"
        "## F# notes ##\n\nMore.\n\n"
        "## Issue #42\n\nEven more.\n"
    )
    result = sectioning.section(_doc(text + LONG_TEXT))
    titles = [(s.title, s.level) for s in result.sections]
    assert titles == [("C#", 2), ("F# notes", 2), ("Issue #42", 2)]


def test_sectioning_indented_heading_splits_but_code_block_does_not():
    # CommonMark allows up to three leading spaces before an ATX
    # heading; four or more is an indented code block, so a "# comment"
    # there must not split a section.
    text = (
        "# Alpha\n\n"
        "    # not a heading\n\n"
        "  ## Beta\n\nBody of beta.\n"
    )
    result = sectioning.section(_doc(text + LONG_TEXT))
    titles = [(s.title, s.level) for s in result.sections]
    assert titles == [("Alpha", 1), ("Beta", 2)]
    assert "# not a heading" in result.sections[0].text


def test_sectioning_setext_headings_split():
    # Setext is the other standard Markdown heading form (``===`` is H1,
    # ``---`` is H2). The sectioner knew ATX only, so a setext document
    # never split: the whole file became one unheaded preamble section
    # with the titles and underlines left in the body text.
    text = (
        "My Title\n========\n\nIntro text.\n\n"
        "Sub Head\n--------\n\nBody of sub.\n\n"
        "## Atx Head\n\nMore.\n"
    )
    result = sectioning.section(_doc(text + LONG_TEXT))
    titles = [(s.title, s.level) for s in result.sections]
    assert titles == [("My Title", 1), ("Sub Head", 2), ("Atx Head", 2)]
    assert result.sections[0].text == "Intro text."
    assert result.sections[1].text == "Body of sub."
    assert "====" not in result.sections[0].text
    assert "----" not in result.sections[1].text


def test_sectioning_setext_multiline_title_and_preamble_kept():
    # A setext title is the whole paragraph above the underline, joined
    # with spaces; real preamble text before it stays its own section.
    text = (
        "Intro para.\n\n"
        "A Long\nWrapped Title\n===\n\nBody.\n"
    )
    result = sectioning.section(_doc(text + LONG_TEXT))
    titles = [(s.title, s.level) for s in result.sections]
    assert titles == [("Intro para.", 0), ("A Long Wrapped Title", 1)]
    assert result.sections[0].text == "Intro para."


def test_sectioning_underline_without_paragraph_is_not_a_heading():
    # An underline only makes a setext heading directly below a
    # paragraph. After a blank line ``---`` is a thematic break and
    # ``===`` is paragraph text; below a list, blockquote, table, or
    # indented code it is not a heading either; inside a fence it is
    # code. None of these may split a section.
    text = (
        "# Alpha\n\npara\n\n---\n\nmore\n\n===\n\n"
        "- one\n- two\n---\n\n"
        "> quoted\n---\n\n"
        "| a | b |\n|---|---|\n| 1 | 2 |\n---\n\n"
        "    code line\n---\n\n"
        "```\nTitle\n===\n```\n\n"
        "# Beta\n\nBody of beta.\n"
    )
    result = sectioning.section(_doc(text + LONG_TEXT))
    titles = [(s.title, s.level) for s in result.sections]
    assert titles == [("Alpha", 1), ("Beta", 1)]
    assert "Title\n===" in result.sections[0].text  # fence kept, not split


def test_sectioning_blank_lines_before_first_heading_no_phantom_preamble():
    # A document starting with blank lines used to emit a phantom empty
    # preamble section titled after the raw heading line ("# Title").
    for text in ("\n\n# Title\n\nBody.\n", "\n\nTitle\n===\n\nBody.\n"):
        result = sectioning.section(_doc(text + LONG_TEXT))
        titles = [(s.title, s.level) for s in result.sections]
        assert titles == [("Title", 1)]


def test_sectioning_html_comment_headings_do_not_split():
    # HTML comments are not content: a commented-out draft section must
    # not split (it used to emit a phantom section, and a draft concept
    # downstream), for ATX and setext headings alike. The real heading
    # after the comment still splits, and the comment lines stay in the
    # enclosing section's body.
    text = (
        "# Real\n\nIntro.\n\n"
        "<!--\n# Draft Section\n\nDraft Title\n===\n-->\n\n"
        "## After\n\nBody of after.\n"
    )
    result = sectioning.section(_doc(text + LONG_TEXT))
    titles = [(s.title, s.level) for s in result.sections]
    assert titles == [("Real", 1), ("After", 2)]
    assert "# Draft Section" in result.sections[0].text


def test_sectioning_comment_markers_in_fence_and_code_span_are_inert():
    # Markers inside a fenced block are code, and an opener inside an
    # inline code span is literal text: neither may comment out the real
    # heading that follows. A heading that itself opens a comment does
    # comment out the lines after it.
    text = (
        "# Real\n\nUse `<!--` to comment out a draft.\n\n"
        "```md\n<!--\n# code heading\n-->\n```\n\n"
        "## After\n\nBody.\n\n"
        "## Opens <!--\n# Draft\n-->\n\n"
        "## Last\n\nBody of last.\n"
    )
    result = sectioning.section(_doc(text + LONG_TEXT))
    titles = [(s.title, s.level) for s in result.sections]
    assert titles == [("Real", 1), ("After", 2), ("Opens <!--", 2), ("Last", 2)]


def test_sectioning_comment_only_preamble_is_not_a_section():
    # A license comment before the first heading used to become a preamble
    # section titled after the comment itself. Comment-only preambles are
    # dropped like blank ones; real preamble text after a comment keeps
    # its section and takes the title from the text, not the comment.
    text = "<!-- license\nMIT -->\n\n# Title\n\nBody.\n"
    result = sectioning.section(_doc(text + LONG_TEXT))
    assert [(s.title, s.level) for s in result.sections] == [("Title", 1)]

    text = "<!-- note -->\n\nReal intro.\n\n# Title\n\nBody.\n"
    result = sectioning.section(_doc(text + LONG_TEXT))
    titles = [(s.title, s.level) for s in result.sections]
    assert titles == [("Real intro.", 0), ("Title", 1)]


def test_sectioning_tables_attached_and_page_span():
    pages = [
        Page(number=1, text="# One\n\nfirst", tables=[[["a"]]]),
        Page(number=2, text="# Two\n\nsecond", tables=[]),
    ]
    result = sectioning.section(ParsedDocument(pages=pages, meta={}))
    assert result.sections[0].tables == [[["a"]]]
    assert result.sections[0].page_span == (1, 1)
    assert result.sections[1].page_span == (2, 2)


def test_sectioning_too_small():
    result = sectioning.section(_doc("# Tiny\n\nshort"))
    assert result.too_small is True


def test_sectioning_no_headings_single_section():
    result = sectioning.section(_doc("Just prose.\n" + LONG_TEXT))
    assert len(result.sections) == 1
    assert result.sections[0].level == 0


# ------------------------------------------------------ ingest_no_llm ------
def _big_doc() -> ParsedDocument:
    text = f"# Alpha\n\n{LONG_TEXT}\n\n## Beta\n\n{LONG_TEXT}\n"
    return ParsedDocument(
        pages=[Page(number=1, text=text, tables=[])],
        meta={"source": "notes.docx"},
    )


def test_ingest_no_llm_draft_shape(tmp_path: Path):
    bundle = Bundle(tmp_path / "bundle")
    ids = ingest_no_llm(bundle, _big_doc(), "notes.docx")
    assert len(ids) == 2

    concept = bundle.get(ids[0])
    assert concept is not None
    fm = concept.frontmatter
    assert fm["type"] == "Draft"
    assert fm["status"] == "draft"
    assert fm["tags"] == ["draft", "no-llm"]
    # 0.8.5: descriptions are derived from the section's own text (first
    # sentence), not the old one-size-fits-all DESCRIPTION line.
    assert fm["description"] == (
        "Lorem ipsum dolor sit amet, consectetur adipiscing elit."
    )
    assert fm["description"] != DESCRIPTION
    assert fm["resource"] == "notes.docx"
    assert fm["generated"]["by"] == GENERATED_BY
    assert fm["generated"]["at"]  # ISO timestamp present
    assert fm["title"] == "Alpha"
    assert len(concept.body) > 0

    # second section got its own concept, ids are unique
    assert ids[0] != ids[1]
    assert bundle.get(ids[1]).frontmatter["title"] == "Beta"


def test_ingest_no_llm_too_small_creates_nothing(tmp_path: Path):
    bundle = Bundle(tmp_path / "bundle")
    assert ingest_no_llm(bundle, _doc("# Tiny\n\nshort"), "tiny.txt") == []
    assert list(bundle.iter_concepts()) == []


def test_ingest_no_llm_skips_ocr_pages(tmp_path: Path):
    bundle = Bundle(tmp_path / "bundle")
    parsed = ParsedDocument(
        pages=[
            Page(number=1, text=f"# Real\n\n{LONG_TEXT}", tables=[], needs_ocr=False),
            Page(number=2, text="", tables=[], needs_ocr=True),
        ],
        meta={"source": "scan.pdf"},
    )
    ids = ingest_no_llm(bundle, parsed, "scan.pdf")
    assert len(ids) == 1  # only the born-digital section; no textless stub
    assert bundle.get(ids[0]).frontmatter["title"] == "Real"


def test_ingest_no_llm_parse_error_creates_nothing(tmp_path: Path):
    bundle = Bundle(tmp_path / "bundle")
    parsed = ParsedDocument(pages=[], meta={"error": "boom"})
    assert ingest_no_llm(bundle, parsed, "bad.pdf") == []


# ------------------------------------------------------------ dedup ------
def test_sha256_of(tmp_path: Path):
    f = tmp_path / "f.bin"
    f.write_bytes(b"abc123")
    assert dedup.sha256_of(f) == hashlib.sha256(b"abc123").hexdigest()


def test_manifest_dedup_roundtrip(tmp_path: Path):
    bundle = Bundle(tmp_path / "bundle")
    digest = "0" * 64
    assert dedup.already_ingested(bundle, digest) is False
    dedup.record_ingested(bundle, digest, "notes.docx")
    assert dedup.already_ingested(bundle, digest) is True
    mp = tmp_path / "bundle" / ".okfsmith" / "manifest.json"
    assert mp.exists()
    assert not dedup.already_ingested(bundle, "1" * 64)


def test_manifest_corrupt_is_empty(tmp_path: Path):
    bundle = Bundle(tmp_path / "bundle")
    mp = dedup.manifest_path(bundle)
    mp.parent.mkdir(parents=True, exist_ok=True)
    mp.write_text("{not json")
    assert dedup.load_manifest(bundle) == {}
    assert dedup.already_ingested(bundle, "0" * 64) is False


@pytest.mark.parametrize("content", ["0\n", "-5\n", "99999999999999999999\n"])
def test_manifest_lock_with_invalid_pid_is_reclaimed_when_old(tmp_path: Path, content):
    """A corrupt manifest lock naming no real holder must not wedge ingest.

    Pre-fix, "0" probed our own process group via os.kill(0, 0) and looked
    alive forever (every record waited out the lock timeout), and a PID
    too large for a C long raised OverflowError out of record_ingested.
    Invalid PIDs are unreadable locks: the age check decides.
    """
    import os
    import time

    bundle = Bundle(tmp_path / "bundle")
    lock = dedup.manifest_path(bundle).parent / dedup.MANIFEST_LOCK_FILENAME
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(content, encoding="utf-8")
    old = time.time() - 3600
    os.utime(lock, (old, old))
    assert dedup._manifest_lock_is_stale(lock) is True
    dedup.record_ingested(bundle, "0" * 64, "notes.docx")
    assert dedup.already_ingested(bundle, "0" * 64) is True
    assert not lock.exists()  # reclaimed, then released normally


@pytest.mark.parametrize("content", ["0\n", "-5\n", "99999999999999999999\n"])
def test_manifest_lock_with_invalid_pid_is_not_stale_when_fresh(tmp_path: Path, content):
    """Fresh invalid-PID locks follow the unreadable rule: not yet stale."""
    bundle = Bundle(tmp_path / "bundle")
    lock = dedup.manifest_path(bundle).parent / dedup.MANIFEST_LOCK_FILENAME
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(content, encoding="utf-8")
    assert dedup._manifest_lock_is_stale(lock) is False


def test_record_ingested_concurrent_no_lost_records(tmp_path: Path):
    """Regression (audit F1): parallel record_ingested calls into one bundle
    must not lose records or tear the manifest.

    Pre-fix, record_ingested did an unlocked load -> mutate -> write_text:
    barrier-released thread pairs lost one record in ~2/3 of rounds and
    overlapping writes could leave corrupt JSON that load_manifest then
    silently degraded to {} (all dedup state gone). The dashboard's
    4-worker job pool reaches this via concurrent ingests into one bundle.
    """
    import threading

    bundle = Bundle(tmp_path / "bundle")
    rounds, workers = 30, 2
    errors: list[BaseException] = []

    def record(barrier: threading.Barrier, r: int, tag: str) -> None:
        try:
            barrier.wait(timeout=10)
            dedup.record_ingested(bundle, f"{r:02d}-{tag}", f"{tag}.txt")
        except BaseException as exc:  # noqa: B036 - collected, asserted below
            errors.append(exc)

    for r in range(rounds):
        barrier = threading.Barrier(workers)
        threads = [
            threading.Thread(target=record, args=(barrier, r, tag))
            for tag in ("aaaa", "bbbb")
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=30)

    assert errors == []
    sources = dedup.load_manifest(bundle)
    expected = {f"{r:02d}-{tag}" for r in range(rounds) for tag in ("aaaa", "bbbb")}
    assert set(sources) == expected  # no lost updates, manifest never corrupt


def test_record_unrecord_concurrent_consistent(tmp_path: Path):
    """Concurrent record + unrecord on one bundle leave a valid manifest
    whose contents match some serial interleaving (no torn writes)."""
    import threading

    bundle = Bundle(tmp_path / "bundle")
    keep = [f"keep-{i}" for i in range(10)]
    gone = [f"gone-{i}" for i in range(10)]
    for d in keep + gone:
        dedup.record_ingested(bundle, d, "seed.txt")
    errors: list[BaseException] = []

    def unrecord() -> None:
        try:
            for d in gone:
                assert dedup.unrecord_digest(bundle, d) is True
        except BaseException as exc:  # noqa: B036 - collected, asserted below
            errors.append(exc)

    def record() -> None:
        try:
            for i in range(10):
                dedup.record_ingested(bundle, f"new-{i}", "new.txt")
        except BaseException as exc:  # noqa: B036 - collected, asserted below
            errors.append(exc)

    threads = [threading.Thread(target=unrecord), threading.Thread(target=record)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)

    assert errors == []
    sources = dedup.load_manifest(bundle)
    assert set(sources) == set(keep) | {f"new-{i}" for i in range(10)}


def test_txt_and_md_parse_without_office_extra(tmp_path: Path, monkeypatch):
    """Regression: moving MarkItDown to the `office` extra must not break
    .md/.txt ingestion on a base install. Simulate 'markitdown not
    installed' and prove the stdlib text parser still handles them."""
    import sys

    monkeypatch.setitem(sys.modules, "markitdown", None)

    md = tmp_path / "notes.md"
    md.write_text("# Title\n\nSome body text.\n")
    doc = parse_file(md)
    assert not doc.meta.get("error"), doc.meta
    assert "Title" in doc.pages[0].text

    txt = tmp_path / "notes.txt"
    txt.write_text("plain text body")
    doc = parse_file(txt)
    assert not doc.meta.get("error"), doc.meta
    assert "plain text body" in doc.pages[0].text

    # ... but office formats still degrade gracefully without the extra.
    from tests._helpers import write_docx

    docx = write_docx(tmp_path / "doc.docx", "H", ["para"])
    doc = parse_file(docx)
    assert "markitdown is not installed" in doc.meta.get("error", "")
