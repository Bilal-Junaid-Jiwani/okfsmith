"""Tests for ``okfsmith diff`` (CLI) and ``okfsmith.core.diff``.

The ``diff`` comparison existed only as an MCP tool — a terminal user had
no way to ask "what changed since the last sync?" without an MCP client.
The CLI command renders the same comparison (same row shapes, same
temporal notes, same trust rules for sync-state manifest paths) as text
or ``--format json``.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest
from typer.testing import CliRunner

from okfsmith.cli.app import app
from okfsmith.core import Bundle, Concept
from okfsmith.core.diff import (
    DiffError,
    _decode_state_key,
    _manifest_relpath,
    _sha256_file,
    _temporal_pair,
    concept_content_sha256,
    concept_sha256,
    concept_title,
    diff_against_sync_state,
    diff_bundles,
    validate_against_dir,
)

runner = CliRunner()
WIDE = {"COLUMNS": "200"}


def _write_bundle(root: Path, files: dict[str, str]) -> Bundle:
    """Write *files* (rel path → text) under *root* and load as a bundle."""
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return Bundle.load(root)


def _concept_doc(title: str, body: str, extra_fm: str = "") -> str:
    return f"---\ntitle: {title}\n{extra_fm}---\n\n{body}\n"


def _diff_bundles(tmp_path: Path) -> tuple[Path, Path]:
    _write_bundle(
        tmp_path / "old",
        {
            "keep.md": _concept_doc("Keep", "same body\n"),
            "gone.md": _concept_doc("Gone", "will be removed\n"),
            "edit.md": _concept_doc("Edit", "original body\n"),
        },
    )
    _write_bundle(
        tmp_path / "new",
        {
            "keep.md": _concept_doc("Keep", "same body\n"),
            "fresh.md": _concept_doc("Fresh", "brand new\n"),
            "edit.md": _concept_doc("Edit", "changed body\n"),
        },
    )
    return tmp_path / "old", tmp_path / "new"


def _sync_state_bundle(tmp_path: Path) -> Path:
    """Bundle with a sync-state snapshot: ``a`` changed, ``vanished`` removed."""
    kb = tmp_path / "kb"
    _write_bundle(
        kb,
        {
            "a.md": _concept_doc("Aye", "body a\n"),
            "b.md": _concept_doc("Bee", "body b\n"),
        },
    )
    # The recorded source lives inside the bundle root (manifest paths
    # outside the root are untrusted and never hashed), but it must not be
    # a ``.md`` file — Bundle would read it as a concept of its own.
    src_a = kb / "src_a.txt"
    src_a.write_text("v1 content", encoding="utf-8")
    digest_v1 = hashlib.sha256(b"v1 content").hexdigest()
    state_dir = kb / ".okfsmith"
    state_dir.mkdir(parents=True, exist_ok=True)
    (state_dir / "sync-state.json").write_text(
        json.dumps(
            {
                "version": 1,
                "sources": {
                    "src_a.txt": {
                        "sha256": digest_v1,
                        "concepts": ["a", "vanished"],
                        "size": 10,
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    # The recorded source file changed since the snapshot → "a" is changed.
    src_a.write_text("v2 content", encoding="utf-8")
    return kb


# ---------------------------------------------------------------------------
# core: diff_bundles
# ---------------------------------------------------------------------------


def test_diff_bundles_sections(tmp_path: Path) -> None:
    old_root, new_root = _diff_bundles(tmp_path)
    result = diff_bundles(Bundle.load(new_root), Bundle.load(old_root))
    assert result.mode == "against"
    assert result.counts() == {"added": 1, "removed": 1, "changed": 1}
    assert [row.id for row in result.added] == ["fresh"]
    assert [row.id for row in result.removed] == ["gone"]
    assert [row.id for row in result.changed] == ["edit"]
    assert result.added[0].title == "Fresh"
    assert result.removed[0].title == "Gone"
    # Body SHAs come from the loaded concepts: Bundle normalizes the body
    # text, so hash the loaded body, not the raw fixture string.
    old_sha = hashlib.sha256(Bundle.load(old_root).get("edit").body.encode()).hexdigest()
    new_sha = hashlib.sha256(Bundle.load(new_root).get("edit").body.encode()).hexdigest()
    assert result.changed[0].old_sha256 == old_sha
    assert result.changed[0].new_sha256 == new_sha
    assert result.changed[0].source is None
    # Unchanged concepts never appear; every row carries a temporal status.
    assert all(row.temporal_status == "current" for row in result.added)
    assert all(row.temporal_status == "current" for row in result.removed)


def test_diff_bundles_no_changes(tmp_path: Path) -> None:
    old_root, _ = _diff_bundles(tmp_path)
    result = diff_bundles(Bundle.load(old_root), Bundle.load(old_root))
    assert result.counts() == {"added": 0, "removed": 0, "changed": 0}


def test_diff_bundles_title_only_change_counts(tmp_path: Path) -> None:
    old_root, new_root = _diff_bundles(tmp_path)
    # Same body, different title: still "changed" (titles are what readers see).
    (new_root / "edit.md").write_text(
        _concept_doc("Edit, retitled", "original body\n"), encoding="utf-8"
    )
    result = diff_bundles(Bundle.load(new_root), Bundle.load(old_root))
    assert [row.id for row in result.changed] == ["edit"]
    assert result.changed[0].title == "Edit, retitled"


def test_diff_bundles_frontmatter_only_change_counts(tmp_path: Path) -> None:
    """A tags-only (or status-only) edit is a real change, not invisible.

    The old signal compared body SHA + title only, so a concept whose body
    and title were untouched but whose tags changed read as unchanged —
    while the same edit *was* caught in sync-state mode (whole-file hash).
    The content signal now covers user-visible frontmatter.
    """
    old_root, new_root = _diff_bundles(tmp_path)
    (new_root / "edit.md").write_text(
        _concept_doc("Edit", "original body\n", extra_fm="tags: [one, two]\n"),
        encoding="utf-8",
    )
    (new_root / "keep.md").write_text(
        _concept_doc("Keep", "same body\n", extra_fm="type: note\nstatus: stable\n"),
        encoding="utf-8",
    )
    result = diff_bundles(Bundle.load(new_root), Bundle.load(old_root))
    assert [row.id for row in result.changed] == ["edit", "keep"]


def test_cli_diff_frontmatter_only_marks_row(tmp_path: Path) -> None:
    """Text output says ``(frontmatter only)`` instead of printing one hash twice."""
    old_root, new_root = _diff_bundles(tmp_path)
    (new_root / "edit.md").write_text(
        _concept_doc("Edit", "original body\n", extra_fm="tags: [one, two]\n"),
        encoding="utf-8",
    )
    out = runner.invoke(
        app, ["diff", str(new_root), "--against", str(old_root)], env=WIDE
    )
    assert out.exit_code == 0, out.output
    assert "## Changed (1)" in out.output
    assert "_(frontmatter only)_" in out.output


def test_diff_bundles_generated_stamp_only_is_not_a_change(tmp_path: Path) -> None:
    """A fresh ``generated`` ingest stamp alone is not a change.

    Re-ingesting an unchanged source rewrites ``generated.at``; if that
    counted, every re-ingest would phantom-flag every concept as changed.
    """
    old_root, new_root = _diff_bundles(tmp_path)
    (new_root / "edit.md").write_text(
        _concept_doc(
            "Edit",
            "original body\n",
            extra_fm="generated:\n  by: okfsmith\n  at: 2026-12-03T00:00:00+00:00\n",
        ),
        encoding="utf-8",
    )
    result = diff_bundles(Bundle.load(new_root), Bundle.load(old_root))
    assert result.changed == []  # (fixture still has its added/removed pair)


def test_concept_content_sha256_ignores_frontmatter_key_order(tmp_path: Path) -> None:
    """The content hash is canonical: key order in frontmatter is irrelevant."""
    from okfsmith.core.diff import concept_content_sha256

    old_root, new_root = _diff_bundles(tmp_path)
    (new_root / "edit.md").write_text(
        "---\ntags: [one, two]\ntitle: Edit\n---\n\noriginal body\n",
        encoding="utf-8",
    )
    (old_root / "edit.md").write_text(
        "---\ntitle: Edit\ntags: [one, two]\n---\n\noriginal body\n",
        encoding="utf-8",
    )
    old = Bundle.load(old_root).get("edit")
    new = Bundle.load(new_root).get("edit")
    assert concept_content_sha256(old) == concept_content_sha256(new)


def test_diff_bundles_as_of_replay(tmp_path: Path) -> None:
    """A concept past its ``valid_until`` reads expired at now, current at replay."""
    _write_bundle(
        tmp_path / "old",
        {"edit.md": _concept_doc("Edit", "original body\n")},
    )
    _write_bundle(
        tmp_path / "new",
        {
            "edit.md": _concept_doc(
                "Edit", "changed body\n", extra_fm="valid_until: 2026-11-01\n"
            ),
        },
    )
    result = diff_bundles(
        Bundle.load(tmp_path / "new"),
        Bundle.load(tmp_path / "old"),
        as_of=None,
    )
    assert result.changed[0].temporal_status == "expired"
    replayed = diff_bundles(
        Bundle.load(tmp_path / "new"),
        Bundle.load(tmp_path / "old"),
        as_of=datetime(2025, 6, 1, tzinfo=timezone.utc),
    )
    assert replayed.changed[0].temporal_status == "current"


# ---------------------------------------------------------------------------
# core: diff_against_sync_state
# ---------------------------------------------------------------------------


def test_diff_sync_state_sections(tmp_path: Path) -> None:
    kb = _sync_state_bundle(tmp_path)
    result = diff_against_sync_state(Bundle.load(kb))
    assert result.mode == "sync-state"
    assert result.counts() == {"added": 1, "removed": 1, "changed": 1}
    assert [row.id for row in result.added] == ["b"]
    assert [row.id for row in result.removed] == ["vanished"]
    # Removed rows honestly report no title/sha: the snapshot records ids only.
    assert result.removed[0].title is None
    assert result.removed[0].sha256 is None
    assert result.removed[0].temporal_status is None
    assert [row.id for row in result.changed] == ["a"]
    assert result.changed[0].source == "src_a.txt"
    assert result.changed[0].old_sha256 == hashlib.sha256(b"v1 content").hexdigest()
    assert result.changed[0].new_sha256 == hashlib.sha256(b"v2 content").hexdigest()
    assert result.source_records == 1
    assert result.untrusted == 0


def test_diff_sync_state_missing_is_clean_error(tmp_path: Path) -> None:
    kb = tmp_path / "kb"
    _write_bundle(kb, {"a.md": _concept_doc("Aye", "body\n")})
    with pytest.raises(DiffError) as excinfo:
        diff_against_sync_state(Bundle.load(kb))
    assert excinfo.value.code == "no-snapshot"
    assert "sync-state.json" in excinfo.value.message
    assert excinfo.value.hint and "--against" in excinfo.value.hint


def test_diff_sync_state_corrupt_is_clean_error(tmp_path: Path) -> None:
    kb = tmp_path / "kb"
    _write_bundle(kb, {"a.md": _concept_doc("Aye", "body\n")})
    state_dir = kb / ".okfsmith"
    state_dir.mkdir(parents=True, exist_ok=True)
    (state_dir / "sync-state.json").write_text("not json {{{", encoding="utf-8")
    with pytest.raises(DiffError) as excinfo:
        diff_against_sync_state(Bundle.load(kb))
    assert excinfo.value.code == "no-snapshot"


def test_diff_sync_state_untrusted_outside_path(tmp_path: Path) -> None:
    """A manifest path outside the bundle root is never hashed or echoed."""
    kb = tmp_path / "kb"
    _write_bundle(kb, {"a.md": _concept_doc("Aye", "body a\n")})
    outside = tmp_path / "secret.md"
    outside.write_text("host secret", encoding="utf-8")
    state_dir = kb / ".okfsmith"
    state_dir.mkdir(parents=True, exist_ok=True)
    (state_dir / "sync-state.json").write_text(
        json.dumps(
            {
                "version": 1,
                "sources": {
                    str(outside): {
                        "sha256": hashlib.sha256(b"host secret").hexdigest(),
                        "concepts": ["a"],
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    result = diff_against_sync_state(Bundle.load(kb))
    assert result.untrusted == 1
    # The outside path is never hashed or echoed — and the concept it
    # recorded is still known to the snapshot (0.41.4): "a" was synced, so
    # it is not misreported as added; only change detection is unavailable.
    assert result.counts() == {"added": 0, "removed": 0, "changed": 0}
    # The outside path is never echoed anywhere in the result.
    assert all(str(outside) not in (row.source or "") for row in result.changed)
    assert all(str(outside) not in (row.title or "") for row in result.added)


def _sync_state_bundle_outside_source(tmp_path: Path) -> tuple[Path, Path]:
    """Bundle synced from an OUTSIDE source (the normal case).

    Sync records absolute source paths, so a real ``sync-state.json``
    always points outside the bundle root. The snapshot records concepts
    ``a`` (still in the bundle) and ``vanished`` (deleted since the sync);
    ``b`` was added to the bundle after the sync.
    """
    kb = tmp_path / "kb"
    _write_bundle(
        kb,
        {
            "a.md": _concept_doc("Aye", "body a\n"),
            "b.md": _concept_doc("Bee", "body b\n"),
        },
    )
    outside = tmp_path / "sources" / "note.md"
    outside.parent.mkdir(parents=True, exist_ok=True)
    outside.write_text("host source", encoding="utf-8")
    state_dir = kb / ".okfsmith"
    state_dir.mkdir(parents=True, exist_ok=True)
    (state_dir / "sync-state.json").write_text(
        json.dumps(
            {
                "version": 1,
                "sources": {
                    str(outside): {
                        "sha256": hashlib.sha256(b"host source").hexdigest(),
                        "concepts": ["a", "vanished"],
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    return kb, outside


def test_diff_sync_state_outside_source_ids_still_count(tmp_path: Path) -> None:
    """0.41.4: an outside source's recorded ids still define the snapshot.

    Before the fix every concept from a normal sync (absolute outside
    source path) was dropped from the snapshot's id set, so ``diff``
    reported each synced concept as Added and never reported a genuine
    removal. The outside path itself is still never hashed or echoed.
    """
    kb, outside = _sync_state_bundle_outside_source(tmp_path)
    result = diff_against_sync_state(Bundle.load(kb))
    assert result.mode == "sync-state"
    assert result.source_records == 1
    assert result.untrusted == 1
    assert result.counts() == {"added": 1, "removed": 1, "changed": 0}
    assert [row.id for row in result.added] == ["b"]
    assert [row.id for row in result.removed] == ["vanished"]
    assert result.removed[0].title is None
    # No host-file hash or path leaks into any row.
    for row in (*result.added, *result.removed, *result.changed):
        assert str(outside) not in (row.title or "")
        assert str(outside) not in (getattr(row, "source", None) or "")
        assert str(outside) not in (row.sha256 or "")


# ---------------------------------------------------------------------------
# CLI: okfsmith diff
# ---------------------------------------------------------------------------


def test_cli_diff_against_text(tmp_path: Path) -> None:
    old_root, new_root = _diff_bundles(tmp_path)
    result = runner.invoke(
        app, ["diff", str(new_root), "--against", str(old_root)], env=WIDE
    )
    assert result.exit_code == 0, result.output
    assert "# Bundle diff" in result.output
    assert "## Added (1)" in result.output and "**fresh**" in result.output
    assert "## Removed (1)" in result.output and "**gone**" in result.output
    assert "## Changed (1)" in result.output and "**edit**" in result.output
    assert "**keep**" not in result.output
    assert f"against `{old_root}`" in result.output


def test_cli_diff_against_json(tmp_path: Path) -> None:
    old_root, new_root = _diff_bundles(tmp_path)
    result = runner.invoke(
        app,
        ["diff", str(new_root), "--against", str(old_root), "--format", "json"],
        env=WIDE,
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["mode"] == "against"
    assert payload["against"] == str(old_root)
    assert payload["counts"] == {"added": 1, "removed": 1, "changed": 1}
    assert [row["id"] for row in payload["added"]] == ["fresh"]
    assert [row["id"] for row in payload["removed"]] == ["gone"]
    assert payload["changed"][0]["id"] == "edit"
    assert payload["changed"][0]["old_sha256"] != payload["changed"][0]["new_sha256"]
    assert "as_of" in payload


def test_cli_diff_sync_state_text(tmp_path: Path) -> None:
    kb = _sync_state_bundle(tmp_path)
    result = runner.invoke(app, ["diff", str(kb)], env=WIDE)
    assert result.exit_code == 0, result.output
    assert "sync-state.json" in result.output
    assert "**b**" in result.output
    assert "**vanished**" in result.output
    assert "title/sha unavailable" in result.output
    assert "`src_a.txt`" in result.output
    assert str(kb / "src_a.txt") not in result.output


def test_cli_diff_sync_state_outside_source_text(tmp_path: Path) -> None:
    """0.41.4: a bundle synced from outside sources diffs honestly.

    ``a`` was synced (not added), ``vanished`` was removed since the
    sync, ``b`` is the only addition — and the note says change detection
    is unavailable for the outside source instead of implying "Changed
    (0)" means nothing changed. The outside path is never echoed.
    """
    kb, outside = _sync_state_bundle_outside_source(tmp_path)
    result = runner.invoke(app, ["diff", str(kb)], env=WIDE)
    assert result.exit_code == 0, result.output
    assert "sync-state.json" in result.output
    assert "## Added (1)" in result.output and "**b**" in result.output
    assert "**a**" not in result.output
    assert "## Removed (1)" in result.output and "**vanished**" in result.output
    assert "## Changed (0)" in result.output
    assert "untrusted" in result.output
    assert "not detected" in result.output
    assert str(outside) not in result.output


def test_cli_diff_sync_state_outside_source_json(tmp_path: Path) -> None:
    kb, outside = _sync_state_bundle_outside_source(tmp_path)
    result = runner.invoke(app, ["diff", str(kb), "--format", "json"], env=WIDE)
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["mode"] == "sync-state"
    assert payload["counts"] == {"added": 1, "removed": 1, "changed": 0}
    assert [row["id"] for row in payload["added"]] == ["b"]
    assert [row["id"] for row in payload["removed"]] == ["vanished"]
    assert payload["source_records"] == 1
    assert payload["untrusted"] == 1
    assert str(outside) not in result.output


def test_cli_diff_no_snapshot_error(tmp_path: Path) -> None:
    kb = tmp_path / "kb"
    _write_bundle(kb, {"a.md": _concept_doc("Aye", "body\n")})
    result = runner.invoke(app, ["diff", str(kb)], env=WIDE)
    assert result.exit_code == 1, result.output
    assert "error [no-snapshot]:" in result.output
    assert "--against" in result.output


def test_cli_diff_no_snapshot_json_error(tmp_path: Path) -> None:
    kb = tmp_path / "kb"
    _write_bundle(kb, {"a.md": _concept_doc("Aye", "body\n")})
    result = runner.invoke(app, ["diff", str(kb), "--format", "json"], env=WIDE)
    assert result.exit_code == 1, result.output
    payload = json.loads(result.output)
    assert payload["status"] == "error"
    assert payload["code"] == "no-snapshot"


def test_cli_diff_bad_against(tmp_path: Path) -> None:
    _, new_root = _diff_bundles(tmp_path)
    result = runner.invoke(
        app, ["diff", str(new_root), "--against", "/does/not/exist"], env=WIDE
    )
    assert result.exit_code == 1, result.output
    assert "error [bad-against]:" in result.output
    assert "not a directory" in result.output


def test_cli_diff_bad_as_of(tmp_path: Path) -> None:
    _, new_root = _diff_bundles(tmp_path)
    result = runner.invoke(
        app, ["diff", str(new_root), "--as-of", "not-a-date"], env=WIDE
    )
    assert result.exit_code == 2, result.output


def test_cli_diff_as_of_labels_replay(tmp_path: Path) -> None:
    old_root, new_root = _diff_bundles(tmp_path)
    result = runner.invoke(
        app,
        ["diff", str(new_root), "--against", str(old_root), "--as-of", "2025-06-01"],
        env=WIDE,
    )
    assert result.exit_code == 0, result.output
    assert "_Replayed as of 2025-06-01" in result.output


def test_cli_diff_help(tmp_path: Path) -> None:
    result = runner.invoke(app, ["diff", "--help"], env=WIDE)
    assert result.exit_code == 0, result.output
    # Strip ANSI first: Typer's rich help highlights option names, and
    # its OptionHighlighter styles `--against` as two spans (`-` +
    # `-against`), so the literal flag never occurs in the raw output
    # when color is on. Same pattern as test_cli.py (color is forced on
    # by GITHUB_ACTIONS, so CI always renders colored help).
    text = re.sub(r"\x1b\[[0-9;]*m", "", result.output)
    assert "--against" in text
    assert "--as-of" in text
    assert "--format" in text


def test_cli_diff_help_forced_color(monkeypatch: pytest.MonkeyPatch) -> None:
    """Regression (0.41.1): ``--help`` must list the options when color
    is forced on, as Typer does on CI (``GITHUB_ACTIONS`` sets
    ``typer.rich_utils.FORCE_TERMINAL``). The unstripped assertion in
    ``test_cli_diff_help`` failed on every CI job because the colored
    render splits ``--against`` across two ANSI spans; this test pins
    the colored path by forcing the terminal on in-process.
    """
    monkeypatch.setattr("typer.rich_utils.FORCE_TERMINAL", True)
    result = runner.invoke(app, ["diff", "--help"], env=WIDE)
    assert result.exit_code == 0, result.output
    assert "\x1b[" in result.output, "expected colored help output"
    text = re.sub(r"\x1b\[[0-9;]*m", "", result.output)
    assert "--against" in text
    assert "--as-of" in text
    assert "--format" in text


# ---------------------------------------------------------------------------
# Trust boundary: `validate_against_dir` guards + sync-state manifest rules
#
# The diff trust rules (never walk a filesystem root, never hash or echo a
# manifest path outside the bundle, never raise on hostile frontmatter or
# a malformed snapshot) are the security contract of the feature — these
# tests pin the branches the suite did not reach before 0.41.8.
# ---------------------------------------------------------------------------


def test_validate_against_dir_rejects_dir_without_markdown(tmp_path: Path) -> None:
    """A directory with no .md files is not a bundle — clean error, no walk."""
    other = tmp_path / "other"
    other.mkdir()
    (other / "notes.txt").write_text("not a bundle\n", encoding="utf-8")
    error = validate_against_dir(other)
    assert error is not None
    assert "does not look like a bundle directory" in error


def test_validate_against_dir_rejects_too_many_files(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The file-count cap fails fast instead of crawling a filesystem root."""
    monkeypatch.setattr("okfsmith.core.diff.DIFF_AGAINST_MAX_FILES", 3)
    other = tmp_path / "many"
    other.mkdir()
    for i in range(4):
        (other / f"f{i}.md").write_text("x\n", encoding="utf-8")
    error = validate_against_dir(other)
    assert error is not None
    assert "too many files" in error
    assert "over 3" in error


def test_validate_against_dir_scan_failure_is_clean_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """An unreadable `against` directory is a clean error, never a crash."""

    def _raise_walk(*args: object, **kwargs: object) -> object:
        raise OSError("cannot list directory")

    monkeypatch.setattr("okfsmith.core.diff.os.walk", _raise_walk)
    error = validate_against_dir(tmp_path / "kb")
    assert error is not None
    assert "could not scan" in error


def test_cli_diff_against_dir_without_markdown(tmp_path: Path) -> None:
    """CLI: --against a non-bundle directory is a clean bad-against error."""
    _, new_root = _diff_bundles(tmp_path)
    other = tmp_path / "other"
    other.mkdir()
    (other / "notes.txt").write_text("not a bundle\n", encoding="utf-8")
    result = runner.invoke(
        app, ["diff", str(new_root), "--against", str(other)], env=WIDE
    )
    assert result.exit_code == 1, result.output
    assert "error [bad-against]:" in result.output
    assert "does not look like a bundle directory" in result.output


def test_diff_hash_helpers_never_raise(tmp_path: Path) -> None:
    """Unencodable bodies / missing frontmatter degrade, never raise."""
    bad = Concept(
        id="x",
        path=tmp_path / "x.md",
        frontmatter={},
        body="bad\ud800surrogate",
    )
    assert concept_sha256(bad) == "unavailable"
    assert concept_content_sha256(bad) == "unavailable"
    # No `title` key at all: the id is the title.
    assert concept_title(bad) == "x"
    no_fm = Concept(id="y", path=tmp_path / "y.md", frontmatter=None, body="b")
    assert concept_title(no_fm) == "y"
    blank = Concept(
        id="z", path=tmp_path / "z.md", frontmatter={"title": "   "}, body="b"
    )
    assert concept_title(blank) == "z"
    assert _sha256_file(tmp_path / "missing.txt") is None


def test_temporal_pair_never_raises(tmp_path: Path) -> None:
    """A failing temporal index degrades to (None, None), never raises."""

    class _RaisingIndex:
        def status(self, concept: object, moment: object) -> object:
            raise RuntimeError("boom")

    concept = Concept(id="x", path=tmp_path / "x.md", frontmatter={}, body="b")
    assert _temporal_pair(
        _RaisingIndex(), concept, datetime.now(timezone.utc)  # type: ignore[arg-type]
    ) == (None, None)


def test_decode_state_key_bad_base64_returns_key() -> None:
    """A corrupt sync-key-b64: entry degrades to the literal key, no crash."""
    key = "sync-key-b64:!!!not-base64!!!"
    assert _decode_state_key(key) == key
    assert _decode_state_key("plain-key") == "plain-key"
    # A well-formed key decodes to the recorded source path.
    raw = "sources/note.md"
    encoded = "sync-key-b64:" + base64.b64encode(raw.encode()).decode()
    assert _decode_state_key(encoded) == raw


def test_manifest_relpath_rejects_escapes_and_symlinks(tmp_path: Path) -> None:
    """Manifest paths must stay inside the bundle root, never be symlinks."""
    kb = tmp_path / "kb"
    _write_bundle(kb, {"a.md": _concept_doc("Aye", "body a\n")})
    bundle = Bundle.load(kb)
    assert _manifest_relpath(bundle, "../outside.txt") is None
    assert _manifest_relpath(bundle, "/etc/passwd") is None
    assert _manifest_relpath(bundle, ".") is None
    assert _manifest_relpath(bundle, "   ") is None
    assert _manifest_relpath(bundle, 42) is None
    target = tmp_path / "real.txt"
    target.write_text("real", encoding="utf-8")
    (kb / "link.txt").symlink_to(target)
    assert _manifest_relpath(bundle, "link.txt") is None
    # A symlink loop in the path never raises — it degrades to untrusted.
    (kb / "loop").symlink_to(kb / "loop")
    assert _manifest_relpath(bundle, "loop/x.txt") is None
    # A plain inside-root relative path still resolves.
    (kb / "src.txt").write_text("v1", encoding="utf-8")
    assert _manifest_relpath(bundle, "src.txt") == "src.txt"


def _sync_state_malformed_bundle(tmp_path: Path) -> Path:
    """Bundle whose sync-state snapshot mixes four malformed records.

    - ``../outside.txt``: a ``..`` escape (untrusted, ids still count);
    - ``"not-a-dict"``: a non-mapping record (skipped);
    - ``inside.txt``: a record with no sha256 (no change detection);
    - ``gone.txt``: a record whose source file is gone (no change row);
    - a corrupt ``sync-key-b64:`` key (degrades to its literal text).
    """
    kb = tmp_path / "kb"
    _write_bundle(kb, {"a.md": _concept_doc("Aye", "body a\n")})
    (kb / "inside.txt").write_text("inside v1", encoding="utf-8")
    state_dir = kb / ".okfsmith"
    state_dir.mkdir(parents=True, exist_ok=True)
    (state_dir / "sync-state.json").write_text(
        json.dumps(
            {
                "version": 1,
                "sources": {
                    "../outside.txt": {
                        "sha256": hashlib.sha256(b"o").hexdigest(),
                        "concepts": ["a"],
                    },
                    "not-a-dict": "junk",
                    "inside.txt": {"concepts": ["a"]},
                    "gone.txt": {
                        "sha256": hashlib.sha256(b"gone").hexdigest(),
                        "concepts": ["a"],
                    },
                    "sync-key-b64:!!!bad!!!": {
                        "sha256": "x",
                        "concepts": ["ghost"],
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    return kb


def test_diff_sync_state_malformed_records_are_skipped(tmp_path: Path) -> None:
    """Malformed manifest records degrade instead of crashing the diff.

    The snapshot's recorded ids still count (``a`` was synced, so it is
    not misreported as added; ``ghost`` is a genuine removal), the ``..``
    escape is the only untrusted entry, and nothing outside the bundle
    is hashed or echoed.
    """
    kb = _sync_state_malformed_bundle(tmp_path)
    result = diff_against_sync_state(Bundle.load(kb))
    assert result.source_records == 5
    assert result.untrusted == 1
    assert result.counts() == {"added": 0, "removed": 1, "changed": 0}
    assert [row.id for row in result.removed] == ["ghost"]
    assert all("outside" not in (row.source or "") for row in result.changed)


def test_cli_diff_sync_state_malformed_records_text(tmp_path: Path) -> None:
    """CLI: a malformed snapshot still diffs, and says what it skipped."""
    kb = _sync_state_malformed_bundle(tmp_path)
    result = runner.invoke(app, ["diff", str(kb)], env=WIDE)
    assert result.exit_code == 0, result.output
    assert "## Removed (1)" in result.output
    assert "**ghost**" in result.output
    assert "**a**" not in result.output
    assert "untrusted" in result.output
    # The note itself says "outside the bundle root"; the manifest's
    # path text must never appear.
    assert "outside.txt" not in result.output
