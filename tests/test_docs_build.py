"""Tests for the generated docs site (``docs/*.html``).

Regression (0.41.5): the generated site was last rebuilt at 0.38.0 while
the sources kept moving, so the live site was wrong in user-visible ways
— the changelog page stopped at 0.38.0 (seven releases behind), cli.html
had no ``okfsmith diff`` section (the command shipped in 0.41.0), and
mcp.html had no Skills over MCP section (shipped in 0.40.0). The sources
(``docs/src/*.md``) were current the whole time; only the generated HTML
was stale, and nothing checked that the two agree.

``test_docs_site_is_fresh`` rebuilds the site into a temp copy and
requires the committed HTML to match byte for byte, so a source edit
without a rebuild fails here until ``python3 docs/build.py`` is run.
``sitemap.xml`` is excluded from the comparison on purpose: the builder
stamps every page with the build date, so a rebuild on a new day rewrites
it even when nothing changed — any genuinely stale build still shows up
in the content pages, which the comparison does cover.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

WORKTREE = Path(__file__).resolve().parents[1]
DOCS_DIR = WORKTREE / "docs"

# Generated files the builder writes (sitemap.xml excluded — see module
# docstring; robots.txt is static content the builder rewrites verbatim).
GENERATED_FILES = (
    "install.html",
    "quickstart.html",
    "dashboard.html",
    "chat.html",
    "ingesting.html",
    "validation.html",
    "temporality.html",
    "syncing.html",
    "eval.html",
    "graph.html",
    "skill.html",
    "faq.html",
    "cli.html",
    "providers.html",
    "mcp.html",
    "troubleshooting.html",
    "changelog.html",
    "index.html",
    "robots.txt",
    "llms.txt",
    "assets/js/search-index.json",
)


def _declared_version() -> str:
    """The version declared in pyproject.toml (text-parsed for Python 3.10)."""
    text = (WORKTREE / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(r'^version = "([^"]+)"', text, re.MULTILINE)
    assert match, "version not found in pyproject.toml"
    return match.group(1)


def _latest_changelog_version() -> str:
    """The newest ``## [X.Y.Z]`` heading in the root CHANGELOG.md."""
    text = (WORKTREE / "CHANGELOG.md").read_text(encoding="utf-8")
    versions = re.findall(r"^## \[(\d+\.\d+\.\d+)\]", text, re.MULTILINE)
    assert versions, "no version headings in CHANGELOG.md"
    return versions[0]


def test_generated_changelog_lists_current_version():
    """The published changelog page must name the current release.

    Regression (0.41.5): the page stopped at 0.38.0 while the project
    shipped seven more releases — a visitor reading "what changed" saw a
    changelog seven versions out of date.
    """
    page = (DOCS_DIR / "changelog.html").read_text(encoding="utf-8")
    version = _latest_changelog_version()
    assert version == _declared_version(), (
        "CHANGELOG.md's newest entry is not the declared version; "
        f"newest {version!r} vs declared {_declared_version()!r} — "
        "bump the version or add the changelog entry first"
    )
    assert f"[{version}]" in page, (
        f"docs/changelog.html does not list [{version}] — run "
        "`python3 docs/build.py` to regenerate the site"
    )


def test_docs_site_is_fresh(tmp_path: Path):
    """A fresh ``docs/build.py`` run must reproduce the committed site.

    Rebuilds into a temp copy (never touching the worktree) and compares
    every generated file byte for byte, so a ``docs/src/*.md`` edit that
    was never built fails here. ``sitemap.xml`` is excluded: it carries
    the build date, so it differs across days by design.
    """
    copy = tmp_path / "docs"
    shutil.copytree(DOCS_DIR, copy, ignore=shutil.ignore_patterns("__pycache__"))
    result = subprocess.run(
        [sys.executable, str(copy / "build.py")],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, (
        f"docs/build.py failed in a temp copy: {result.stdout}\n{result.stderr}"
    )
    stale: list[str] = []
    for rel in GENERATED_FILES:
        built = (copy / rel).read_text(encoding="utf-8")
        committed = (DOCS_DIR / rel).read_text(encoding="utf-8")
        if built != committed:
            stale.append(rel)
    assert not stale, (
        "generated docs site is stale — these files differ from a fresh "
        f"`python3 docs/build.py` run: {', '.join(stale)}; run the builder "
        "and commit the regenerated files"
    )


def test_docs_search_index_is_valid_json():
    """The client-side search index must parse (the builder writes it)."""
    data = json.loads((DOCS_DIR / "assets" / "js" / "search-index.json").read_text(encoding="utf-8"))
    assert isinstance(data, list) and data, "search index is empty"
    for entry in data:
        assert "url" in entry and "title" in entry, f"search entry missing url/title: {entry!r}"


def _load_docs_builder():
    """Import docs/build.py as a module (it is a script, not a package)."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "okfsmith_docs_build", DOCS_DIR / "build.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_docs_inline_multi_backtick_code_span_is_one_span():
    """A double-backtick span documents single backticks inside it.

    Regression (0.45.9): the builder's single-backtick regex paired the
    first two backticks of `` `` `[x](missing.md)` `` ``, leaving the
    example link outside any code span for the link pass to turn into a
    real anchor -- the live changelog page linked to a 404 ``missing.md``.
    Code spans open/close with same-length backtick runs (CommonMark).
    """
    inline = _load_docs_builder().inline
    assert (
        inline("an inline `` `[x](missing.md)` `` example")
        == "an inline <code>`[x](missing.md)`</code> example"
    )
    assert inline("`` `<!--` `` literal") == "<code>`&lt;!--`</code> literal"
    assert inline("```` ``` ```` fence") == "<code>```</code> fence"
    # Ordinary spans, unmatched runs, and real links are unchanged.
    assert inline("a `code` span") == "a <code>code</code> span"
    assert inline("unmatched ` tick") == "unmatched ` tick"
    assert inline("[x](y.html)") == '<a href="y.html">x</a>'


def test_docs_changelog_has_no_missing_md_anchor():
    """The example link in the 0.43.1 entry must not be a live anchor."""
    page = (DOCS_DIR / "changelog.html").read_text(encoding="utf-8")
    assert '<a href="missing.md">' not in page
    assert "<code>`[x](missing.md)`</code>" in page
