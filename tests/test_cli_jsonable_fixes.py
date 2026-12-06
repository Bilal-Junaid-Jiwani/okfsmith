"""Regression tests for H13: ``read --format json`` on non-JSON-native frontmatter.

``_jsonable`` must convert ``bytes`` (e.g. ``!!binary`` YAML tags, which
PyYAML loads as ``bytes``) instead of letting ``json.dumps`` raise
``TypeError: Object of type bytes is not JSON serializable``.
"""

from __future__ import annotations

import base64
import datetime
import json
from pathlib import Path

from typer.testing import CliRunner

from okfsmith.cli.app import app
from okfsmith.cli.commands import _jsonable

runner = CliRunner()


def test_jsonable_bytes_utf8_decodes_to_str() -> None:
    assert _jsonable(b"hello") == "hello"


def test_jsonable_bytes_non_utf8_becomes_base64_marker() -> None:
    raw = b"\xff\xfe\xfd"
    out = _jsonable(raw)
    assert out == {"$binary": base64.b64encode(raw).decode("ascii")}
    json.dumps(out)  # the whole point: must be JSON-serializable


def test_jsonable_bytearray() -> None:
    assert _jsonable(bytearray(b"abc")) == "abc"


def test_jsonable_bytes_dict_key() -> None:
    assert _jsonable({b"k": b"v"}) == {"k": "v"}


def test_jsonable_datetime_still_iso() -> None:
    assert _jsonable(datetime.date(2026, 1, 2)) == "2026-01-02"


def test_jsonable_nested_bytes_json_roundtrip() -> None:
    payload = {"fm": {"blob": b"\x89PNG", "tags": [b"a"]}, "n": 1}
    json.dumps(_jsonable(payload))


def _write_bundle(tmp_path: Path, text: str) -> Path:
    bundle = tmp_path / "kb"
    bundle.mkdir()
    (bundle / "index.md").write_text("# Index\n", encoding="utf-8")
    (bundle / "weird.md").write_text(text, encoding="utf-8")
    return bundle


def test_read_json_binary_frontmatter_no_crash(tmp_path: Path) -> None:
    # QA H13 repro: ``!!binary`` bytes in frontmatter (UTF-8-decodable).
    bundle = _write_bundle(
        tmp_path, '---\ntitle: W\nblob: !!binary "aGVsbG8="\n---\n\nBody\n'
    )
    result = runner.invoke(app, ["read", str(bundle), "weird", "--format", "json"])
    assert result.exit_code == 0, result.output
    assert "Traceback" not in result.output
    payload = json.loads(result.output)
    assert payload["frontmatter"]["blob"] == "hello"


def test_read_json_nonutf8_binary_frontmatter_no_crash(tmp_path: Path) -> None:
    # Non-UTF-8 bytes must not crash either; they become a $binary marker.
    bundle = _write_bundle(tmp_path, "---\ntitle: T\ndata: !!binary |-\n  //79\n---\nbody\n")
    result = runner.invoke(app, ["read", str(bundle), "weird", "--format", "json"])
    assert result.exit_code == 0, result.output
    assert "Traceback" not in result.output
    payload = json.loads(result.output)
    assert set(payload["frontmatter"]["data"]) == {"$binary"}


# --- Alias expansion (0.41.11): YAML anchors/aliases can build an
# exponentially large frontmatter graph from a ~25-line file. Before the
# loader guard, ``read --format json`` on such a file emitted a 167 MB
# document (depth 18) and was OOM-killed at depth 20+, ``diff`` took 56 s
# and was OOM-killed at depth 22, and even ``list`` died stringifying a
# deep ``title``. Every command below must now finish fast with exit 0
# (and ``validate`` must report the refused block as E001, in parity
# with the loader, instead of calling the bundle conformant).


def _alias_doubling_doc(depth: int) -> str:
    lines = ["---", "title: T", "type: Note", "tags:", "  deep: &a0 [leaf]"]
    for i in range(1, depth + 1):
        lines.append(f"  l{i}: &a{i} [*a{i - 1}, *a{i - 1}]")
    lines.append(f"  nested: *a{depth}")
    lines.append("---")
    lines.append("")
    lines.append("Body text about nesting.")
    return "\n".join(lines)


def _write_bomb_bundle(tmp_path: Path) -> Path:
    bundle = tmp_path / "kb"
    bundle.mkdir()
    (bundle / "index.md").write_text("# Index\n", encoding="utf-8")
    (bundle / "deep.md").write_text(_alias_doubling_doc(18), encoding="utf-8")
    return bundle


def test_read_json_alias_bomb_finishes_small(tmp_path: Path) -> None:
    bundle = _write_bomb_bundle(tmp_path)
    result = runner.invoke(app, ["read", str(bundle), "deep", "--format", "json"])
    assert result.exit_code == 0, result.output
    assert "Traceback" not in result.output
    # The refused block parses to no frontmatter, so the JSON stays tiny
    # (before the guard this emitted 167 MB from the same 25-line file).
    assert len(result.output) < 10_000
    assert json.loads(result.output)["frontmatter"] == {}


def test_read_text_alias_bomb_finishes(tmp_path: Path) -> None:
    bundle = _write_bomb_bundle(tmp_path)
    result = runner.invoke(app, ["read", str(bundle), "deep"])
    assert result.exit_code == 0, result.output
    assert "Traceback" not in result.output


def test_list_alias_bomb_finishes(tmp_path: Path) -> None:
    bundle = _write_bomb_bundle(tmp_path)
    result = runner.invoke(app, ["list", str(bundle)])
    assert result.exit_code == 0, result.output
    assert "Traceback" not in result.output


def test_validate_alias_bomb_reports_e001(tmp_path: Path) -> None:
    # Parity with the loader: a block the loader refuses must not
    # validate clean — the concept has no parseable frontmatter (E001).
    bundle = _write_bomb_bundle(tmp_path)
    result = runner.invoke(app, ["validate", str(bundle)])
    assert "E001" in result.output, result.output
    assert result.exit_code != 0


def test_diff_alias_bomb_finishes(tmp_path: Path) -> None:
    import shutil

    bundle = _write_bomb_bundle(tmp_path)
    other = tmp_path / "kb2"
    shutil.copytree(bundle, other)
    result = runner.invoke(app, ["diff", str(bundle), "--against", str(other)])
    assert result.exit_code == 0, result.output
    assert "Traceback" not in result.output


def test_graph_html_alias_bomb_finishes(tmp_path: Path) -> None:
    bundle = _write_bomb_bundle(tmp_path)
    out = tmp_path / "viz.html"
    result = runner.invoke(
        app, ["graph", str(bundle), "--format", "html", "--output", str(out)]
    )
    assert result.exit_code == 0, result.output
    assert "Traceback" not in result.output
    assert out.exists() and out.stat().st_size < 1_000_000


def test_list_deep_title_alias_bomb_finishes(tmp_path: Path) -> None:
    # The same expansion hidden in a scalar field: ``str(title)`` used
    # to repr-expand the whole graph and OOM the most basic command.
    lines = ["---", "title: &a0 [leaf]"]
    for i in range(1, 19):
        lines.append(f"x{i}: &a{i} [*a{i - 1}, *a{i - 1}]")
    lines.append("title: *a18")
    lines.append("type: Note")
    lines.append("---")
    lines.append("")
    lines.append("Body.")
    bundle = tmp_path / "kb"
    bundle.mkdir()
    (bundle / "index.md").write_text("# Index\n", encoding="utf-8")
    (bundle / "one.md").write_text("\n".join(lines), encoding="utf-8")
    result = runner.invoke(app, ["list", str(bundle)])
    assert result.exit_code == 0, result.output
    assert "Traceback" not in result.output


def _deep_value(depth: int) -> dict:
    value: object = "leaf"
    for _ in range(depth):
        value = [value]
    return {"k": value}


def test_jsonable_deep_chain_collapses_not_crashes() -> None:
    # Direct-caller guard: a 200-deep value (past the cap) collapses to
    # the placeholder instead of raising RecursionError.
    from okfsmith.cli.commands import _jsonable

    out = _jsonable(_deep_value(200))
    assert "<nested too deep>" in json.dumps(out)


def test_canonical_jsonable_deep_chain_collapses_not_crashes() -> None:
    from okfsmith.core.diff import _canonical_jsonable

    out = _canonical_jsonable(_deep_value(200))
    assert "<nested too deep>" in json.dumps(out)


def test_viz_jsonable_deep_chain_collapses_not_crashes() -> None:
    from okfsmith.viz import _jsonable as _viz_jsonable

    out = _viz_jsonable(_deep_value(200))
    assert "<nested too deep>" in json.dumps(out)


def test_canonical_jsonable_normal_values_unchanged() -> None:
    # The depth cap must not change hashes for ordinary frontmatter.
    from okfsmith.core.diff import _canonical_jsonable

    value = {"title": "T", "tags": ["a", "b"], "n": 3}
    assert _canonical_jsonable(value) == value
