"""Regression tests for links QA fixes: H3, H14, M14, M15, L2, L4, L6, L7, L8, L9.

Covers:
- H3  — ReDoS-hardened link extraction: 40 KB adversarial input completes in
        milliseconds (was ~13-23 s); bodies capped at 1 MiB.
- H14 — null byte in a link target resolves "dead", no ValueError.
- M14 — links to existing non-markdown files resolve "asset", not "dead".
- M15 — collision-free mermaid node ids (``x/y`` vs ``x-y``).
- L2  — dead links appear as comments in mermaid output.
- L4  — link targets with spaces and ``<...>``-wrapped targets are extracted.
- L6  — protocol-relative ``//x`` links resolve "external".
- L7  — over-long targets (OSError from is_file) resolve "dead", no traceback.
- L8  — ``orphans()`` survives a non-UTF-8 nested ``index.md``.
- L9  — links to reserved ``index.md``/``log.md`` resolve "reserved", not dead.
"""

from __future__ import annotations

import re
import time
from pathlib import Path

from okfsmith import links as links_mod
from okfsmith.core.bundle import Bundle
from okfsmith.links import (
    _node_id,
    build_graph,
    extract_link_targets,
    mermaid_flowchart,
    orphans,
    resolve_link,
)

_FM = "---\ntitle: T\ndescription: D\n---\n"


def _make_bundle(tmp_path: Path, files: dict) -> Bundle:
    root = tmp_path / "kb"
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content, encoding="utf-8")
    return Bundle.load(root)


def _root_of(bundle: Bundle) -> Path:
    return bundle.root


# ---------------------------------------------------------------------------
# H3 — ReDoS guard
# ---------------------------------------------------------------------------


def test_h3_open_brackets_40k_completes_fast():
    # QA repro shape: "[" * 40000 took ~13-23 s before the fix.
    body = "[" * 40000
    start = time.perf_counter()
    targets = extract_link_targets(body)
    elapsed = time.perf_counter() - start
    assert targets == []
    assert elapsed < 5.0, f"took {elapsed:.2f}s"


def test_h3_repeated_link_openers_complete_fast():
    # "[a](" * 20000 took ~130 s before the fix (target group scanned to EOF
    # from every opener).
    body = "[a](" * 20000
    start = time.perf_counter()
    targets = extract_link_targets(body)
    elapsed = time.perf_counter() - start
    assert targets == []
    assert elapsed < 5.0, f"took {elapsed:.2f}s"


def test_h3_many_legit_links_stay_fast():
    body = "".join(f"[t{i}](target-{i}.md) " for i in range(20000))
    start = time.perf_counter()
    targets = extract_link_targets(body)
    elapsed = time.perf_counter() - start
    assert len(targets) == 20000
    assert elapsed < 5.0, f"took {elapsed:.2f}s"


def test_h3_body_capped_at_1mib():
    body = "x" * 2_000_000
    start = time.perf_counter()
    assert extract_link_targets(body) == []
    assert time.perf_counter() - start < 5.0
    # A link past the cap is not extracted (documented DoS guard).
    assert extract_link_targets("x" * 1_000_000 + "[a](b.md)") == []


def test_h3_extraction_still_correct():
    assert extract_link_targets('[go](b.md "The B page")') == ["b.md"]
    assert extract_link_targets("[b](2.md) [a](1.md) [b](2.md)") == ["2.md", "1.md"]
    assert extract_link_targets("![img](x.png) [a](b.md)") == ["b.md"]
    assert extract_link_targets("[[a](b.md)](c.md)") == ["b.md"]
    assert extract_link_targets(None) == []


# ---------------------------------------------------------------------------
# H14 — null bytes
# ---------------------------------------------------------------------------


def test_h14_null_byte_target_is_dead_not_crash(tmp_path: Path):
    bundle = _make_bundle(tmp_path, {"index.md": "# I\n", "a.md": _FM + "body\n"})
    root = _root_of(bundle)
    assert resolve_link(root, root / "a.md", "a\0b.md") == ("dead", None)


def test_h14_null_byte_in_graph_build(tmp_path: Path):
    bundle = _make_bundle(
        tmp_path,
        {"index.md": "# I\n", "a.md": _FM + "[x](a\0b.md)\n"},
    )
    graph = build_graph(bundle)
    assert graph["dead_links"] == [{"source": "a", "target": "a\0b.md"}]


# ---------------------------------------------------------------------------
# M14 — asset links
# ---------------------------------------------------------------------------


def test_m14_existing_non_markdown_file_is_asset(tmp_path: Path):
    bundle = _make_bundle(
        tmp_path,
        {
            "index.md": "# I\n",
            "a.md": _FM + "[txt](notes.txt)\n",
            "notes.txt": "hello\n",
        },
    )
    root = _root_of(bundle)
    assert resolve_link(root, root / "a.md", "notes.txt") == ("asset", None)


def test_m14_asset_not_a_dead_link(tmp_path: Path):
    bundle = _make_bundle(
        tmp_path,
        {
            "index.md": "# I\n",
            "a.md": _FM + "[txt](notes.txt) [img](pic.png)\n",
            "notes.txt": "hello\n",
            "pic.png": "fakepng",
        },
    )
    graph = build_graph(bundle)
    assert graph["dead_links"] == []
    assert graph["edges"] == []


def test_m14_missing_non_markdown_file_still_dead(tmp_path: Path):
    bundle = _make_bundle(tmp_path, {"index.md": "# I\n", "a.md": _FM + "body\n"})
    root = _root_of(bundle)
    assert resolve_link(root, root / "a.md", "gone.txt") == ("dead", None)


# ---------------------------------------------------------------------------
# M15 — collision-free mermaid node ids
# ---------------------------------------------------------------------------


def test_m15_node_ids_are_injective():
    assert _node_id("x/y") != _node_id("x-y")
    assert _node_id("a b") != _node_id("a_b")
    assert _node_id("x/y") != _node_id("x_u002f_y")  # escape char itself escaped
    assert len({_node_id(c) for c in ["x/y", "x-y", "x.y", "x y", "x_y"]}) == 5


def test_m15_mermaid_has_no_phantom_self_loop():
    graph = {
        "nodes": [
            {"id": "x/y", "type": "", "title": "X Y"},
            {"id": "x-y", "type": "", "title": "X-Y"},
        ],
        "edges": [{"from": "x/y", "to": "x-y"}],
        "dead_links": [],
    }
    chart = mermaid_flowchart(graph)
    node_lines = [ln for ln in chart.splitlines() if '["' in ln]
    assert len(node_lines) == 2  # two distinct node declarations
    edge_lines = [ln for ln in chart.splitlines() if "-->" in ln]
    assert len(edge_lines) == 1
    match = re.search(r"(\S+)\s*-->\s*(\S+)", edge_lines[0])
    assert match is not None
    assert match.group(1) != match.group(2)  # not a self-loop


# ---------------------------------------------------------------------------
# L2 — dead links as mermaid comments
# ---------------------------------------------------------------------------


def test_l2_dead_links_in_mermaid_output_as_comments():
    graph = {
        "nodes": [{"id": "a", "type": "", "title": "A"}],
        "edges": [],
        "dead_links": [
            {"source": "a", "target": "missing.md"},
            {"source": "a", "target": "gone.md#frag"},
        ],
    }
    chart = mermaid_flowchart(graph)
    assert "%% dead link: a -> missing.md" in chart
    assert "%% dead link: a -> gone.md#frag" in chart


def test_l2_mermaid_without_dead_links_key_still_works():
    chart = mermaid_flowchart({"nodes": [], "edges": []})
    assert chart.startswith("flowchart LR")


# ---------------------------------------------------------------------------
# L4 — targets with spaces / angle-wrapped targets
# ---------------------------------------------------------------------------


def test_l4_target_with_spaces_extracted():
    assert extract_link_targets("[sp](my doc.md)") == ["my doc.md"]


def test_l4_angle_wrapped_target_extracted():
    assert extract_link_targets("[sp](<my doc.md>)") == ["my doc.md"]
    assert extract_link_targets('[sp](<my doc.md> "T")') == ["my doc.md"]


def test_l4_spaced_target_resolves_to_concept(tmp_path: Path):
    bundle = _make_bundle(
        tmp_path,
        {
            "index.md": "# I\n",
            "a.md": _FM + "[sp](my doc.md)\n",
            "my doc.md": _FM + "body\n",
        },
    )
    graph = build_graph(bundle)
    assert graph["edges"] == [{"from": "a", "to": "my doc"}]
    assert graph["dead_links"] == []


# ---------------------------------------------------------------------------
# L6 — protocol-relative links are external
# ---------------------------------------------------------------------------


def test_l6_protocol_relative_is_external(tmp_path: Path):
    bundle = _make_bundle(
        tmp_path,
        {
            "index.md": "# I\n",
            "a.md": _FM + "[pr](//other.md)\n",
            "other.md": _FM + "body\n",
        },
    )
    root = _root_of(bundle)
    assert resolve_link(root, root / "a.md", "//other.md") == ("external", None)
    graph = build_graph(bundle)
    assert graph["edges"] == []
    assert graph["dead_links"] == []


# ---------------------------------------------------------------------------
# L7 — OSError from is_file()
# ---------------------------------------------------------------------------


def test_l7_overlong_target_is_dead_not_crash(tmp_path: Path):
    bundle = _make_bundle(tmp_path, {"index.md": "# I\n", "a.md": _FM + "body\n"})
    root = _root_of(bundle)
    assert resolve_link(root, root / "a.md", "x" * 10000 + ".md") == ("dead", None)


# ---------------------------------------------------------------------------
# L8 — orphans() UnicodeDecodeError
# ---------------------------------------------------------------------------


def test_l8_orphans_survives_non_utf8_nested_index(tmp_path: Path):
    bundle = _make_bundle(
        tmp_path,
        {
            "index.md": "# I\n",
            # Invalid UTF-8 nested index: Bundle.load never reads it (reserved),
            # but orphans() walks it.
            "sub/index.md": b"# Sub\n\n[\xff\xfe]\n",
            "sub/thing.md": _FM + "body\n",
        },
    )
    assert orphans(bundle) == ["sub/thing"]


# ---------------------------------------------------------------------------
# L9 — reserved files
# ---------------------------------------------------------------------------


def test_l9_reserved_links_are_not_dead(tmp_path: Path):
    bundle = _make_bundle(
        tmp_path,
        {
            "index.md": "# I\n",
            "log.md": "# L\n",
            "a.md": _FM + "[i](index.md) [l](log.md)\n",
        },
    )
    root = _root_of(bundle)
    assert resolve_link(root, root / "a.md", "index.md") == ("reserved", None)
    assert resolve_link(root, root / "a.md", "log.md") == ("reserved", None)
    graph = build_graph(bundle)
    assert graph["dead_links"] == []
    assert graph["edges"] == []


def test_l9_reserved_case_insensitive(tmp_path: Path):
    bundle = _make_bundle(
        tmp_path,
        {"index.md": "# I\n", "a.md": _FM + "[i](INDEX.MD)\n"},
    )
    root = _root_of(bundle)
    assert resolve_link(root, root / "a.md", "INDEX.MD") == ("reserved", None)


# ---------------------------------------------------------------------------
# Shared-extractor contract (coordination decision)
# ---------------------------------------------------------------------------


def test_shared_extractor_name_and_signature_stable():
    import inspect

    assert links_mod.extract_link_targets.__name__ == "extract_link_targets"
    sig = inspect.signature(links_mod.extract_link_targets)
    # Optional `definitions` added 0.43.0 (reference-style links);
    # existing one-argument callers are unaffected.
    assert list(sig.parameters) == ["body", "definitions"]


# ---------------------------------------------------------------------------
# Reference-style links (0.43.0): [text][label], [label][], [label]
# ---------------------------------------------------------------------------


def test_reference_links_full_collapsed_shortcut_and_inline_order():
    body = (
        "See [the guide][guide], [other][], [third], [inline](in.md), "
        "[missing][nope] and [TODO].\n\n"
        '[guide]: guide.md "Guide"\n'
        "[other]: other.md\n"
        "[third]: third.md\n"
        "[unused]: unused.md\n"
    )
    # Usage order preserved; undefined labels and unused definitions are
    # literal text, not links.
    assert extract_link_targets(body) == [
        "guide.md",
        "other.md",
        "third.md",
        "in.md",
    ]


def test_reference_label_matching_case_whitespace_first_definition_wins():
    body = "[A][  My   Label ]\n\n[my label]: <my doc.md>\n[MY LABEL]: dup.md\n"
    assert extract_link_targets(body) == ["my doc.md"]


def test_reference_images_and_footnotes_never_count():
    body = "![alt][img] ![x](y.png) [^1] note\n\n[img]: pic.png\n[^1]: foot.md\n"
    assert extract_link_targets(body) == []
    # The same definition used as a real link does count.
    assert extract_link_targets("[a][img]\n\n[img]: pic.png\n") == ["pic.png"]


def test_reference_definition_destination_and_title_on_next_lines():
    body = "[x][a]\n\n[a]:\n  next-line.md\n  'Title'\n"
    assert extract_link_targets(body) == ["next-line.md"]


def test_reference_links_build_graph_edges_and_dead_links(tmp_path: Path):
    bundle = _make_bundle(
        tmp_path,
        {
            "index.md": "# I\n\n* [A][a]\n\n[a]: a.md\n",
            "a.md": _FM + "See [b][b] and [gone][gone].\n\n[b]: b.md\n[gone]: gone.md\n",
            "b.md": _FM + "body\n",
        },
    )
    graph = build_graph(bundle)
    assert graph["edges"] == [{"from": "a", "to": "b"}]
    assert graph["dead_links"] == [{"source": "a", "target": "gone.md"}]
    # index.md reference entry reaches a; b is body-linked only, so orphan.
    assert orphans(bundle) == ["b"]


def test_reference_links_validator_w001_and_index_coverage(tmp_path: Path):
    from okfsmith.validate import check

    bundle = _make_bundle(
        tmp_path,
        {
            "index.md": "# I\n\n* [A][a]\n\n[a]: a.md\n",
            "a.md": _FM + "See [gone][gone].\n\n[gone]: gone.md\n",
        },
    )
    report = check(str(_root_of(bundle)))
    codes = {(f.code, f.file) for f in report.warnings}
    # Dead reference link is flagged; the reference index entry covers a,
    # so no W002 orphan warning for it.
    assert ("W001", "a.md") in codes
    assert ("W002", "a.md") not in codes


# ---------------------------------------------------------------------------
# Code/comments are not links (0.43.1)
# ---------------------------------------------------------------------------


def test_links_in_fenced_code_never_count():
    body = (
        "Real [a](a.md)\n\n"
        "```md\n[example](missing.md)\n```\n\n"
        "~~~\n[tilde](missing.md)\n~~~\n\n"
        "````md\n```\n[longer](missing.md)\n```\n````\n\n"
        "> ```md\n> [quoted](missing.md)\n> ```\n"
    )
    assert extract_link_targets(body) == ["a.md"]
    # An unclosed fence makes the rest of the body code (CommonMark).
    assert extract_link_targets("[a](a.md)\n```\n[x](missing.md)\n") == ["a.md"]


def test_links_in_inline_code_spans_never_count():
    body = (
        "Use `[x](missing.md)` or `` [y](also.md) ` tick `` syntax; "
        "real [a](a.md) and [`code label`](b.md).\n"
    )
    assert extract_link_targets(body) == ["a.md", "b.md"]
    # An unmatched backtick is literal text and hides nothing after it,
    # and a code span cannot cross a blank line into the next paragraph.
    assert extract_link_targets("a ` stray [a](a.md)\n\n[b](b.md)") == [
        "a.md",
        "b.md",
    ]
    assert extract_link_targets("`code\n\n[x](missing.md)` [a](a.md)") == [
        "missing.md",
        "a.md",
    ]


def test_links_in_html_comments_never_count():
    body = (
        "<!-- [old](missing.md) -->\n"
        "<!--\n- [draft](missing.md)\n-->\n"
        "Real [a](a.md) <!-- [gone](missing.md) --> [b](b.md)\n"
    )
    assert extract_link_targets(body) == ["a.md", "b.md"]
    # A comment opener inside a code span is literal text, not a comment.
    assert extract_link_targets("`<!--` [a](a.md)") == ["a.md"]


def test_reference_definitions_in_code_or_comments_define_nothing():
    body = (
        "[fenced] [commented] [real]\n\n"
        "```\n[fenced]: missing.md\n```\n"
        "<!-- [commented]: missing.md -->\n"
        "[real]: real.md\n"
    )
    assert extract_link_targets(body) == ["real.md"]


def test_code_and_comment_links_build_no_graph_edges_or_coverage(
    tmp_path: Path,
):
    bundle = _make_bundle(
        tmp_path,
        {
            "index.md": (
                "# I\n\n* [A](a.md)\n"
                "<!-- * [B](b.md) -->\n"
                "```md\n* [C](c.md)\n```\n"
            ),
            "a.md": _FM + "Example `[x](missing.md)` and [b](b.md).\n",
            "b.md": _FM + "body\n",
            "c.md": _FM + "body\n",
        },
    )
    graph = build_graph(bundle)
    assert graph["edges"] == [{"from": "a", "to": "b"}]
    assert graph["dead_links"] == []
    # Commented-out / fenced index entries confer no coverage.
    assert orphans(bundle) == ["b", "c"]


def test_code_and_comment_links_validator_w001_and_w002(tmp_path: Path):
    from okfsmith.validate import check

    bundle = _make_bundle(
        tmp_path,
        {
            "index.md": "# I\n\n* [A](a.md)\n<!--\n* [B](b.md)\n-->\n",
            "a.md": _FM + (
                "Syntax: `[x](missing.md)`\n\n"
                "~~~md\n[y](missing.md)\n~~~\n\n"
                "<!-- [z](missing.md) -->\n"
            ),
            "b.md": _FM + "body\n",
        },
    )
    report = check(str(_root_of(bundle)))
    codes = {(f.code, f.file) for f in report.warnings}
    # No phantom dead links from code/comments; the commented-out index
    # entry does not cover b, so b is honestly an orphan.
    assert ("W001", "a.md") not in codes
    assert ("W002", "b.md") in codes
    assert ("W002", "a.md") not in codes


def test_percent_encoded_targets_resolve_to_decoded_files(tmp_path: Path):
    root = tmp_path / "kb"
    root.mkdir()
    for name in ("a.md", "my doc.md", "café.md", "c++.md", "100%.md"):
        (root / name).write_text(_FM + "body\n", encoding="utf-8")
    src = root / "a.md"
    assert resolve_link(root, src, "my%20doc.md") == ("ok", "my doc")
    assert resolve_link(root, src, "caf%C3%A9.md") == ("ok", "café")
    # Fragment stripped before decoding; encoded # stays in the filename.
    assert resolve_link(root, src, "my%20doc.md#section") == ("ok", "my doc")
    # `+` in a path is a literal plus, never a space.
    assert resolve_link(root, src, "c++.md") == ("ok", "c++")
    # Invalid escape passes through and still finds the literal-% file;
    # the properly encoded spelling of the same name works too.
    assert resolve_link(root, src, "100%.md") == ("ok", "100%")
    assert resolve_link(root, src, "100%25.md") == ("ok", "100%")


def test_percent_encoded_traversal_and_garbage_stay_dead(tmp_path: Path):
    root = tmp_path / "kb"
    root.mkdir()
    (root / "a.md").write_text(_FM + "body\n", encoding="utf-8")
    (tmp_path / "outside.md").write_text(_FM + "secret\n", encoding="utf-8")
    src = root / "a.md"
    # Decoded traversal is contained exactly like a literal ../
    assert resolve_link(root, src, "%2e%2e%2foutside.md") == ("dead", None)
    assert resolve_link(root, src, "..%2foutside.md") == ("dead", None)
    # Encoded null byte and invalid UTF-8: dead, never a crash.
    assert resolve_link(root, src, "a%00b.md") == ("dead", None)
    assert resolve_link(root, src, "%ff%fe.md") == ("dead", None)


def test_percent_encoded_links_build_graph_edges_and_coverage(
    tmp_path: Path,
):
    bundle = _make_bundle(
        tmp_path,
        {
            "index.md": "# I\n\n* [A](a.md)\n* [My Doc](my%20doc.md)\n",
            "a.md": _FM + "See [the doc](my%20doc.md) and [gone](no%20such.md).\n",
            "my doc.md": _FM + "body\n",
        },
    )
    graph = build_graph(bundle)
    assert graph["edges"] == [{"from": "a", "to": "my doc"}]
    assert graph["dead_links"] == [{"source": "a", "target": "no%20such.md"}]
    assert orphans(bundle) == []


def test_percent_encoded_links_validator_w001_and_w002(tmp_path: Path):
    from okfsmith.validate import check

    bundle = _make_bundle(
        tmp_path,
        {
            "index.md": "# I\n\n* [A](a.md)\n* [My Doc](my%20doc.md)\n",
            "a.md": _FM + "See [the doc](my%20doc.md).\n",
            "my doc.md": _FM + "body\n",
        },
    )
    report = check(str(_root_of(bundle)))
    codes = {(f.code, f.file) for f in report.warnings}
    assert ("W001", "a.md") not in codes
    assert ("W002", "my doc.md") not in codes


def test_percent_encoded_id_space_resolution():
    from okfsmith.links import _resolve_id_target

    assert _resolve_id_target("a", "my%20doc.md") == "my doc"
    assert _resolve_id_target("dir/a", "../caf%C3%A9") == "café"
    assert _resolve_id_target("a", "c++.md") == "c++"


# ---------------------------------------------------------------------------
# Raw-HTML anchors are links (0.45.0)
# ---------------------------------------------------------------------------


def test_html_anchor_forms_and_document_order():
    body = (
        '[md](a.md) <a href="b.md">B</a> '
        "<A class='nav' HREF = 'c.md'>C</A> "
        '<a href=d.md>D</a> [ref][r] <a href="a.md">dup</a>\n\n'
        "[r]: r.md\n"
    )
    assert extract_link_targets(body) == ["a.md", "b.md", "c.md", "d.md", "r.md"]
    # Multiline tags and attributes after the href.
    assert extract_link_targets('<a\n  href="multi.md"\n  title="t">x</a>') == [
        "multi.md"
    ]


def test_html_anchor_attribute_parsing_is_real_parsing():
    # A `>` or `href=` inside another attribute's quoted value neither
    # ends the tag early nor poses as the href; duplicate href keeps the
    # first value (HTML rule); character references decode as a browser
    # resolves them.
    assert extract_link_targets(
        '<a title="2 > 1, href=\'fake.md\'" href="real.md">x</a>'
    ) == ["real.md"]
    assert extract_link_targets('<a href="first.md" href="second.md">x</a>') == [
        "first.md"
    ]
    assert extract_link_targets('<a href="a&amp;b.md">x</a>') == ["a&b.md"]
    # `<a`-shaped text inside a quoted attribute value is not a tag.
    assert extract_link_targets(
        '<a title="<a href=\'inner.md\'>">x</a> <a href="outer.md">o</a>'
    ) == ["outer.md"]


def test_html_non_links_never_count():
    body = (
        '<a name="anchor">x</a> <img src="pic.png"> '
        '<abbr href="abbr.md">x</abbr> <a href="">empty</a> '
        '<a href="unterminated.md"'
    )
    assert extract_link_targets(body) == []
    # Anchor-shaped text in code/comments is masked like Markdown links.
    masked = (
        "```\n<a href=\"fenced.md\">x</a>\n```\n"
        '`<a href="span.md">x</a>` <!-- <a href="comment.md">x</a> --> '
        '<a href="real.md">r</a>'
    )
    assert extract_link_targets(masked) == ["real.md"]


def test_html_anchor_adversarial_input_stays_fast():
    for body in ("<a " * 50000, "<a <" * 50000, '<a href="' + "x" * 200000):
        start = time.perf_counter()
        assert extract_link_targets(body) == []
        assert time.perf_counter() - start < 2.0


def test_html_links_build_graph_edges_and_coverage(tmp_path: Path):
    bundle = _make_bundle(
        tmp_path,
        {
            "index.md": '# I\n\n* <a href="a.md">A</a>\n* [B](b.md)\n',
            "a.md": _FM + 'See <a href="b.md">B</a> and <a href="gone.md">G</a>.\n',
            "b.md": _FM + "body\n",
            "c.md": _FM + "body\n",
        },
    )
    graph = build_graph(bundle)
    assert graph["edges"] == [{"from": "a", "to": "b"}]
    assert graph["dead_links"] == [{"source": "a", "target": "gone.md"}]
    # The anchor index entry reaches a; c is reached by nothing.
    assert orphans(bundle) == ["c"]


def test_html_links_validator_w001_and_w002(tmp_path: Path):
    from okfsmith.validate import check

    bundle = _make_bundle(
        tmp_path,
        {
            "index.md": '# I\n\n* <a href="a.md">A</a>\n',
            "a.md": _FM + 'See <a href="gone.md">G</a>.\n',
        },
    )
    report = check(str(_root_of(bundle)))
    codes = {(f.code, f.file) for f in report.warnings}
    # Dead HTML link is flagged; the anchor index entry covers a,
    # so no W002 orphan warning for it.
    assert ("W001", "a.md") in codes
    assert ("W002", "a.md") not in codes


# ---------------------------------------------------------------------------
# Backslash-escaped link syntax is literal text (0.45.2)
# ---------------------------------------------------------------------------


def test_escaped_openers_are_not_links():
    # CommonMark: \[text](target) renders as literal text. It used to
    # extract anyway — phantom graph edges, false W001 dead links, and
    # index coverage from an entry a reader cannot click. An even run of
    # backslashes is an escaped backslash, so the link is live again.
    body = r"\[gone](missing.md) [real](real.md) \\[also](also.md)"
    assert extract_link_targets(body) == ["real.md", "also.md"]
    assert extract_link_targets(r"\\\[gone](missing.md)") == []
    # Escaped raw-HTML anchor opener likewise.
    body = r"\<a href='missing.md'>x</a> <a href='real.md'>y</a>"
    assert extract_link_targets(body) == ["real.md"]
    assert extract_link_targets(r"\\<a href='real.md'>y</a>") == ["real.md"]


def test_escaped_reference_forms_are_not_links():
    # An escaped shortcut is literal text. In an escaped full reference
    # the first bracket is literal, so the second stands alone as a
    # shortcut reference — exactly how CommonMark renders it.
    defs = "\n\n[ref]: missing.md\n"
    assert extract_link_targets(r"\[ref]" + defs) == []
    assert extract_link_targets(r"\[text][ref]" + defs) == ["missing.md"]
    assert extract_link_targets(r"\\[text][ref]" + defs) == ["missing.md"]


def test_escaped_image_marker_is_a_link():
    # \![alt](target): the image marker is the escaped character, so the
    # bracket is an ordinary link. \\! is an escaped backslash plus a live
    # marker — an image again.
    assert extract_link_targets(r"\![alt](real.md)") == ["real.md"]
    assert extract_link_targets(r"\\![alt](img.png)") == []
    assert extract_link_targets(r"\\\![alt](real.md)") == ["real.md"]
    defs = "\n\n[ref]: real.md\n"
    assert extract_link_targets(r"\![alt][ref]" + defs) == ["real.md"]
    assert extract_link_targets(r"\![ref]" + defs) == ["real.md"]
    assert extract_link_targets(r"![alt][ref]" + defs) == []


def test_escaped_bracket_inside_label_does_not_terminate_it():
    # [a\]b](target) — the form index/log generation writes for a title
    # containing ] — is one link with label "a]b", not a truncated label
    # followed by prose. Reference labels match with escapes resolved.
    assert extract_link_targets(r"[title\]x](real.md)") == ["real.md"]
    assert extract_link_targets(r"[a\]b][ref]" + "\n\n[ref]: real.md\n") == [
        "real.md"
    ]
    assert extract_link_targets(r"[a\]b]" + "\n\n[a\\]b]: real.md\n") == ["real.md"]
    # An image whose alt contains \] is still an image, not a link.
    assert extract_link_targets(r"![a\]b](img.png) [x](real.md)") == ["real.md"]


def test_escaped_link_soup_stays_fast():
    for body in (r"\[" * 40000, r"[a\]" * 20000, r"\![a](b.md) " * 5000):
        start = time.perf_counter()
        extract_link_targets(body)
        assert time.perf_counter() - start < 2.0


def test_escaped_links_graph_orphans_and_validator(tmp_path: Path):
    from okfsmith.validate import check

    bundle = _make_bundle(
        tmp_path,
        {
            # The escaped index entry confers no coverage on b; the entry
            # whose title carries an escaped ] does reach a.
            "index.md": "# I\n\n* [A \\] title](a.md)\n* \\[B](b.md)\n",
            "a.md": _FM + r"Literal \[gone](missing.md), real [B](b.md)." + "\n",
            "b.md": _FM + "body\n",
        },
    )
    graph = build_graph(bundle)
    assert graph["edges"] == [{"from": "a", "to": "b"}]
    assert graph["dead_links"] == []
    assert orphans(bundle) == ["b"]
    report = check(str(_root_of(bundle)))
    codes = {(f.code, f.file) for f in report.warnings}
    assert ("W001", "a.md") not in codes
    assert ("W002", "a.md") not in codes
    assert ("W002", "b.md") in codes


# ---------------------------------------------------------------------------
# Balanced parentheses in inline destinations (0.45.3)
# ---------------------------------------------------------------------------


def test_balanced_parentheses_in_inline_destination():
    # CommonMark destinations may carry balanced parentheses — b(1).md is
    # the duplicate-download spelling, foo_(bar).md the Wikipedia one.
    # Extraction excluded "(" from the paren content entirely, so every
    # such link was invisible: no graph edge, no W001, no index coverage.
    body = (
        "[a](b(1).md) [b](foo_(bar).md) [c](b((c)).md) [d]((d).md) "
        '![img](pic(1).png) [e](e.md "T")'
    )
    assert extract_link_targets(body) == [
        "b(1).md",
        "foo_(bar).md",
        "b((c)).md",
        "(d).md",
        "e.md",
    ]
    # Same through the reference-aware scan (definitions present): an
    # image with a parenthesized destination is still an image, and an
    # escaped image marker is still a link.
    body = r"![img](pic(1).png) \![a](b(1).md) [ref]" + "\n\n[ref]: r.md\n"
    assert extract_link_targets(body) == ["b(1).md", "r.md"]


def test_parenthesized_and_paren_carrying_titles():
    # (title) is a valid CommonMark title — reference definitions already
    # accepted it — but inline it made the whole link vanish. A quoted
    # title containing parentheses did the same.
    assert extract_link_targets("[t](b.md (The Title))") == ["b.md"]
    assert extract_link_targets('[t](b.md "title (paren)")') == ["b.md"]
    assert extract_link_targets("[t](b.md 'title (paren)')") == ["b.md"]
    assert extract_link_targets("[t](<my doc.md> (The Title))") == ["my doc.md"]
    # A balanced pair that is part of the destination is not a title:
    # no whitespace before its "(" (or a suffix after it) keeps it.
    assert extract_link_targets("[t](foo_(bar))") == ["foo_(bar)"]
    assert extract_link_targets("[t](my doc (1).md)") == ["my doc (1).md"]
    # Prose parentheses after a link are not swallowed into it.
    assert extract_link_targets("[t](b.md) (prose)") == ["b.md"]


def test_angle_wrapped_destination_may_contain_parentheses():
    # Inside <...> parentheses are literal, so <a)b.md> names a)b.md.
    # It used to extract the truncated target "<a".
    assert extract_link_targets("[t](<a)b.md>)") == ["a)b.md"]
    assert extract_link_targets("[t](<a)b.md> (Title))") == ["a)b.md"]
    assert extract_link_targets('[t](<a(b.md> "Title (x)")') == ["a(b.md"]


def test_escaped_parentheses_in_destination_resolve():
    # b\(1\).md names the file b(1).md — the escape is spelling, not part
    # of the filename. Same in a reference definition. A backslash before
    # a non-punctuation character is literal and stays.
    assert extract_link_targets(r"[t](b\(1\).md)") == ["b(1).md"]
    assert extract_link_targets("[r]\n\n" + r"[r]: b\(1\).md" + "\n") == ["b(1).md"]
    assert extract_link_targets(r"[t](dir\file.md)") == [r"dir\file.md"]


def test_parenthesis_soup_stays_fast():
    for body in (
        "[a](" * 20000,
        "[a](b(" * 20000,
        "[a](" + "(x)" * 30000,
        "[a](" + "((x))" * 20000,
        "[t](b.md (title)) " * 5000,
    ):
        start = time.perf_counter()
        extract_link_targets(body)
        assert time.perf_counter() - start < 2.0


def test_parenthesized_links_graph_orphans_and_validator(tmp_path: Path):
    from okfsmith.validate import check

    bundle = _make_bundle(
        tmp_path,
        {
            # The index entry carries a parenthesized title; the concept
            # it names has parentheses in its filename.
            "index.md": "# I\n\n* [B](b(1).md (The B))\n",
            "a.md": _FM + "See [B](b(1).md) and [gone](gone(1).md).\n",
            "b(1).md": _FM + "body\n",
            "c.md": _FM + "body\n",
        },
    )
    graph = build_graph(bundle)
    assert graph["edges"] == [{"from": "a", "to": "b(1)"}]
    assert graph["dead_links"] == [{"source": "a", "target": "gone(1).md"}]
    # The titled index entry reaches b(1); a and c are reached by nothing.
    assert orphans(bundle) == ["a", "c"]
    report = check(str(_root_of(bundle)))
    codes = {(f.code, f.file) for f in report.warnings}
    assert ("W001", "a.md") in codes
    assert ("W002", "b(1).md") not in codes
    assert ("W002", "c.md") in codes


# ---------------------------------------------------------------------------
# Badge links / balanced brackets in link text
# ---------------------------------------------------------------------------


def test_badge_link_extracts_outer_target_not_image():
    # [![alt](img.png)](target) — the spelling every README badge uses.
    # The inner image is an image; the outer link is the link.
    assert extract_link_targets("[![alt](img.png)](target.md)") == ["target.md"]
    assert extract_link_targets("[![alt](img.png) text](t.md)") == ["t.md"]
    assert extract_link_targets("[text ![alt](i.png)](t.md)") == ["t.md"]
    # Titles on either destination, reference/shortcut image forms.
    assert extract_link_targets('[![a](i.png "T")](t.md "U")') == ["t.md"]
    assert extract_link_targets("[![a][img]](t.md)") == ["t.md"]
    assert extract_link_targets("[![a]](t.md)") == ["t.md"]
    # A badge with no outer link, and an image whose alt is a badge,
    # stay images — nothing extracts.
    assert extract_link_targets("![alt](img.png)") == []
    assert extract_link_targets("![![alt](i.png)](img2.png)") == []
    # Masked contexts stay masked; document order is kept.
    assert extract_link_targets("`[![a](i.png)](t.md)`") == []
    assert extract_link_targets("[![a](i.png)](t.md) [b](u.md)") == ["t.md", "u.md"]


def test_balanced_brackets_in_link_text():
    assert extract_link_targets("[a [b] c](target.md)") == ["target.md"]
    assert extract_link_targets("[a [b] [c]](t.md)") == ["t.md"]
    assert extract_link_targets("[a ! b](t.md)") == ["t.md"]
    # Ordinary bracketed prose is still literal text.
    assert extract_link_targets("array[0] and [TODO]") == []


def test_link_inside_link_text_keeps_inner_precedence():
    # CommonMark: links may not contain links — the inner one wins and
    # the outer brackets are literal text.
    assert extract_link_targets("[a [b](inner.md)](outer.md)") == ["inner.md"]
    body = "[a [b][ref]](outer.md)\n\n[ref]: inner.md\n"
    assert extract_link_targets(body) == ["inner.md"]


def test_badge_text_in_reference_links():
    body = "[![alt](i.png)][tgt]\n\n[tgt]: target.md\n"
    assert extract_link_targets(body) == ["target.md"]
    body = "[![alt][img]][tgt]\n\n[img]: i.png\n[tgt]: target.md\n"
    assert extract_link_targets(body) == ["target.md"]
    body = "[a [b] c][tgt]\n\n[tgt]: target.md\n"
    assert extract_link_targets(body) == ["target.md"]
    # The plain reference forms are unchanged.
    body = "[t][tgt] [tgt][] [tgt]\n\n[tgt]: target.md\n"
    assert extract_link_targets(body) == ["target.md"]


def test_bracket_soup_stays_fast():
    for body in (
        "[a]" * 20000,
        "[![a](b)]" * 10000,
        "[![a](" * 20000,
        "[[a]]" * 20000,
        "[a [b] " * 10000,
        "[!" * 20000,
    ):
        start = time.perf_counter()
        extract_link_targets(body)
        assert time.perf_counter() - start < 2.0


def test_badge_links_graph_orphans_and_validator(tmp_path: Path):
    from okfsmith.validate import check

    bundle = _make_bundle(
        tmp_path,
        {
            # The index entry is a badge link; it reaches b.
            "index.md": "# I\n\n* [![B](badge.png)](b.md)\n",
            "a.md": _FM + "See [![B](badge.png)](b.md) and [![G](g.png)](gone.md).\n",
            "b.md": _FM + "body\n",
            "c.md": _FM + "body\n",
        },
    )
    graph = build_graph(bundle)
    assert graph["edges"] == [{"from": "a", "to": "b"}]
    assert graph["dead_links"] == [{"source": "a", "target": "gone.md"}]
    # The badge index entry reaches b; a and c are reached by nothing.
    assert orphans(bundle) == ["a", "c"]
    report = check(str(_root_of(bundle)))
    codes = {(f.code, f.file) for f in report.warnings}
    assert ("W001", "a.md") in codes
    assert ("W002", "b.md") not in codes
    assert ("W002", "c.md") in codes


def test_wrapped_shortcut_reference_label_resolves():
    # Hard-wrapped documents wrap long labels mid-bracket; CommonMark
    # folds the line break to one space when matching labels.
    assert extract_link_targets("[foo\nbar]\n\n[foo bar]: b.md\n") == ["b.md"]
    assert extract_link_targets("[foo\n  bar]\n\n[foo bar]: b.md\n") == ["b.md"]
    assert extract_link_targets("[\nfoo\n]\n\n[foo]: b.md\n") == ["b.md"]
    assert extract_link_targets("[Foo\nBAR]\n\n[foo bar]: b.md\n") == ["b.md"]


def test_wrapped_full_and_collapsed_reference_labels_resolve():
    body = "[text][foo\nbar] and [foo\nbar][]\n\n[foo bar]: b.md\n"
    assert extract_link_targets(body) == ["b.md"]


def test_wrapped_definition_label_resolves():
    assert extract_link_targets("[foo\nbar]: b.md\n\n[foo bar]\n") == ["b.md"]
    assert extract_link_targets("[foo\n  bar]: b.md\n\n[foo bar]\n") == ["b.md"]
    # Usage and definition may wrap differently; both fold to one space.
    assert extract_link_targets("[foo\nbar]\n\n[foo   bar]: b.md\n") == ["b.md"]


def test_blank_line_breaks_a_reference_label():
    # A blank line ends the paragraph, so it ends the label too — in the
    # usage and in the definition alike. An undefined wrapped label and
    # wrapped bracketed prose stay literal text.
    assert extract_link_targets("[foo\n\nbar]\n\n[foo bar]: b.md\n") == []
    assert extract_link_targets("[t][foo\n\nbar]\n\n[foo bar]: b.md\n") == []
    assert extract_link_targets("[foo\n\nbar]: b.md\n\n[foo bar]\n") == []
    assert extract_link_targets("[foo\n \nbar]\n\n[foo bar]: b.md\n") == []
    assert extract_link_targets("[foo\nbar] and [TODO\nitem]\n") == []
    # Labels cap at 999 characters (CommonMark), wrapped or not.
    long_label = "a" * 1000
    body = f"[{long_label}]\n\n[{long_label}]: b.md\n"
    assert extract_link_targets(body) == []


def test_wrapped_reference_image_label_stays_an_image():
    # The wrapped label of a reference image is consumed as the image's
    # label, never re-scanned as a shortcut link; an escaped marker with
    # a wrapped label is a link, and a badge whose inner image label
    # wraps still extracts the outer target.
    assert extract_link_targets("![alt][foo\nbar]\n\n[foo bar]: i.png\n") == []
    body = "\\![alt][foo\nbar]\n\n[foo bar]: b.md\n"
    assert extract_link_targets(body) == ["b.md"]
    body = "[![alt][foo\nbar]](b.md)\n\n[foo bar]: i.png\n"
    assert extract_link_targets(body) == ["b.md"]
    # The plain reference forms are unchanged.
    body = "[t][tgt] [tgt][] [tgt]\n\n[tgt]: target.md\n"
    assert extract_link_targets(body) == ["target.md"]


def test_wrapped_label_soup_stays_fast():
    for body in (
        "[a\n" * 20000,
        "[foo\nbar] " * 10000 + "\n[foo bar]: b.md\n",
        "[a\n" + "b\n" * 20000,
    ):
        start = time.perf_counter()
        extract_link_targets(body)
        assert time.perf_counter() - start < 2.0


def test_wrapped_labels_graph_orphans_and_validator(tmp_path: Path):
    from okfsmith.validate import check

    bundle = _make_bundle(
        tmp_path,
        {
            # The index entry resolves through a wrapped definition label.
            "index.md": "# I\n\n* [bee entry]\n\n[bee\nentry]: b.md\n",
            "a.md": _FM + "See [bee\nentry] and [gone\nlink].\n\n"
            "[bee entry]: b.md\n[gone link]: gone.md\n",
            "b.md": _FM + "body\n",
            "c.md": _FM + "body\n",
        },
    )
    graph = build_graph(bundle)
    assert graph["edges"] == [{"from": "a", "to": "b"}]
    assert graph["dead_links"] == [{"source": "a", "target": "gone.md"}]
    # The wrapped-label index entry reaches b; a and c are reached by
    # nothing.
    assert orphans(bundle) == ["a", "c"]
    report = check(str(_root_of(bundle)))
    codes = {(f.code, f.file) for f in report.warnings}
    assert ("W001", "a.md") in codes
    assert ("W002", "b.md") not in codes
    assert ("W002", "c.md") in codes


def test_blockquoted_reference_definition_resolves():
    # A definition registers document-wide wherever it sits (CommonMark),
    # including inside a blockquote — a callout or a quoted README section.
    body = "> [guide]: guide.md\n\nSee [the guide][guide], [guide][], [guide].\n"
    assert extract_link_targets(body) == ["guide.md"]
    # Usage inside the same blockquote resolves too.
    assert extract_link_targets("> See [guide].\n>\n> [guide]: guide.md\n") == [
        "guide.md"
    ]
    assert extract_link_targets(">[guide]: guide.md\n\n[guide]\n") == ["guide.md"]
    assert extract_link_targets("   > [guide]: guide.md\n\n[guide]\n") == ["guide.md"]


def test_reference_definition_in_nested_containers_resolves():
    # Blockquotes and list items nest in either order.
    for prefix in (">> ", "> > ", "> - ", "- > ", "> 1. "):
        body = f"{prefix}[guide]: guide.md\n\n[guide]\n"
        assert extract_link_targets(body) == ["guide.md"], prefix


def test_blockquoted_definition_continuation_lines():
    # Destination and title may sit on the following line, carrying the
    # blockquote's own markers; angle-wrapped destinations work as usual.
    assert extract_link_targets("> [x]:\n> target.md\n\n[x]\n") == ["target.md"]
    assert extract_link_targets('> [x]: target.md\n> "Title"\n\n[x]\n') == ["target.md"]
    assert extract_link_targets('> [x]: target.md "T"\n\n[x]\n') == ["target.md"]
    assert extract_link_targets("> [x]: <my doc.md>\n\n[x]\n") == ["my doc.md"]


def test_blockquote_boundaries_stay_literal():
    # A destination that only exists inside a blockquote starting on the
    # next line defines nothing; the label stays literal text.
    assert extract_link_targets("[x]:\n> target.md\n\n[x]\n") == []
    # A quoted line after a plain definition is a blockquote, not its
    # title, so a usage quoted there still counts.
    body = '[x]: target.md\n> "[y]"\n\n[y]: y.md\n'
    assert extract_link_targets(body) == ["y.md"]
    # Footnotes and unused definitions in a blockquote are not links, an
    # escaped marker starts no blockquote, and the first definition wins
    # across the quote boundary.
    assert extract_link_targets("> [^1]: note\n\n[^1]\n") == []
    assert extract_link_targets("> [x]: target.md\n\nno usage\n") == []
    assert extract_link_targets("\\> [x]: target.md\n\n[x]\n") == []
    body = "> [x]: first.md\n\n[x]: second.md\n\n[x]\n"
    assert extract_link_targets(body) == ["first.md"]


def test_blockquote_marker_soup_stays_fast():
    for body in (
        "> " * 20000 + "[x]: y.md\n\n[x]\n",
        "> [x]: y.md\n" * 10000,
        ">" * 40000,
    ):
        start = time.perf_counter()
        extract_link_targets(body)
        assert time.perf_counter() - start < 2.0


def test_blockquoted_definitions_graph_orphans_and_validator(tmp_path: Path):
    from okfsmith.validate import check

    bundle = _make_bundle(
        tmp_path,
        {
            # The index entry resolves through a blockquoted definition.
            "index.md": "# I\n\n* [bee entry]\n\n> [bee entry]: b.md\n",
            "a.md": _FM + "See [bee] and [gone].\n\n> [bee]: b.md\n> [gone]: gone.md\n",
            "b.md": _FM + "body\n",
            "c.md": _FM + "body\n",
        },
    )
    graph = build_graph(bundle)
    assert graph["edges"] == [{"from": "a", "to": "b"}]
    assert graph["dead_links"] == [{"source": "a", "target": "gone.md"}]
    # The blockquoted-definition index entry reaches b; a and c do not.
    assert orphans(bundle) == ["a", "c"]
    report = check(str(_root_of(bundle)))
    codes = {(f.code, f.file) for f in report.warnings}
    assert ("W001", "a.md") in codes
    assert ("W002", "b.md") not in codes
    assert ("W002", "c.md") in codes


def test_entity_references_in_inline_destination_decode():
    # CommonMark parses entity/numeric references in a destination:
    # `b&amp;c.md` names the file `b&c.md` (the spelling generators emit
    # for a name containing `&`), exactly as a raw-HTML href already did.
    assert extract_link_targets("[a](b&amp;c.md)") == ["b&c.md"]
    assert extract_link_targets('[a](<b&amp;c.md> "t")') == ["b&c.md"]
    assert extract_link_targets("[a](b&#38;c.md)") == ["b&c.md"]
    assert extract_link_targets("[a](b&#x26;c.md)") == ["b&c.md"]
    assert extract_link_targets("[a](f&ouml;&ouml;.md)") == ["föö.md"]
    # Decoded parentheses/spaces are filename text, not syntax.
    assert extract_link_targets("[a](b&#40;1&#41;.md)") == ["b(1).md"]
    assert extract_link_targets("[a](my&#32;doc.md)") == ["my doc.md"]
    assert extract_link_targets('[a](b&#34;c.md)') == ['b"c.md']
    # An entity in the title never touches the destination.
    assert extract_link_targets('[a](b.md "x &amp; y")') == ["b.md"]


def test_entity_references_in_reference_definition_decode():
    assert extract_link_targets("[a][x]\n\n[x]: b&amp;c.md\n") == ["b&c.md"]
    assert extract_link_targets("[x]: <b&amp;c.md>\n\n[a][x]\n") == ["b&c.md"]
    assert extract_link_targets("> [x]: b&#38;c.md\n\n[x]\n") == ["b&c.md"]


def test_entity_boundaries_stay_literal():
    # Unknown names and semicolon-less forms are not entities in
    # CommonMark (unlike HTML5 attribute values).
    assert extract_link_targets("[a](b&MadeUpEntity;c.md)") == [
        "b&MadeUpEntity;c.md"
    ]
    assert extract_link_targets("[a](b&amp.md)") == ["b&amp.md"]
    assert extract_link_targets("[a](b&copy.md)") == ["b&copy.md"]
    # An escaped ampersand is literal: `\&amp;c.md` names `&amp;c.md`,
    # and a decoded character is never re-scanned.
    assert extract_link_targets(r"[a](\&amp;c.md)") == ["&amp;c.md"]
    assert extract_link_targets("[a](&amp;amp;.md)") == ["&amp;.md"]
    # Percent-escapes decode later, at resolution: `%26amp%3B` still
    # names a file literally called `&amp;`.
    assert extract_link_targets("[a](b%26amp%3Bc.md)") == ["b%26amp%3Bc.md"]
    # Invalid numeric code points become U+FFFD, as rendered.
    assert extract_link_targets("[a](&#0;.md)") == ["\ufffd.md"]
    assert extract_link_targets("[a](&#xD800;.md)") == ["\ufffd.md"]
    assert extract_link_targets("[a](&#9999999;.md)") == ["\ufffd.md"]
    # Entities inside code spans are literal text, and the link with
    # them is not a link at all.
    assert extract_link_targets("`[a](b&amp;c.md)`") == []
    # A decoded traversal is still contained at resolution time.
    assert extract_link_targets("[a](&#46;&#46;/evil.md)") == ["../evil.md"]


def test_entity_soup_stays_fast():
    for body in (
        "[a](" + "&amp;" * 10000 + ".md)",
        "[a](" + "&" * 20000 + ".md)",
        "[a](" + "&#x" * 10000 + ".md)",
        "&amp;" * 20000,
    ):
        start = time.perf_counter()
        extract_link_targets(body)
        assert time.perf_counter() - start < 2.0


def test_entity_destinations_graph_orphans_and_validator(tmp_path: Path):
    from okfsmith.validate import check

    bundle = _make_bundle(
        tmp_path,
        {
            # The index entry names `b&c.md` the entity way.
            "index.md": "# I\n\n* [bee](b&amp;c.md)\n",
            "a.md": _FM + "See [bee](b&amp;c.md), [gone](gone&amp;x.md), "
            "and [esc](&#46;&#46;/evil.md).\n",
            "b&c.md": _FM + "body\n",
            "c.md": _FM + "body\n",
        },
    )
    graph = build_graph(bundle)
    assert graph["edges"] == [{"from": "a", "to": "b&c"}]
    assert graph["dead_links"] == [
        {"source": "a", "target": "gone&x.md"},
        {"source": "a", "target": "../evil.md"},
    ]
    # The entity-spelled index entry reaches b&c; a and c do not.
    assert orphans(bundle) == ["a", "c"]
    report = check(str(_root_of(bundle)))
    codes = {(f.code, f.file) for f in report.warnings}
    assert ("W001", "a.md") in codes
    assert ("W002", "b&c.md") not in codes
    assert ("W002", "c.md") in codes


# ---------------------------------------------------------------------------
# Quoted titles containing ")" (0.45.9)
# ---------------------------------------------------------------------------


def test_quoted_title_may_contain_closing_paren():
    # A quoted title may itself contain ")" -- valid CommonMark, and
    # reference definitions already accepted it -- but the bare-paren
    # scan closed the link at the title's ")", extracting the truncated
    # target 'b.md "title': a phantom dead link, no graph edge, and no
    # orphan coverage from an index entry titled that way.
    assert extract_link_targets('[t](b.md "title ) paren")') == ["b.md"]
    assert extract_link_targets("[t](b.md 'title ) paren')") == ["b.md"]
    assert extract_link_targets('[t](my doc.md "title )")') == ["my doc.md"]
    assert extract_link_targets('[t](b(1).md "title )")') == ["b(1).md"]
    # The separator before the title may wrap to the next line (never
    # across a blank line, which ends the paragraph).
    assert extract_link_targets('[t](b.md\n"title )")') == ["b.md"]
    assert extract_link_targets('[t](b.md\n\n"title")') == []
    # Prose after the link is not swallowed; a following link still counts.
    assert extract_link_targets('[t](b.md "a)b") [u](c.md)') == ["b.md", "c.md"]
    # An image titled that way stays an image.
    assert extract_link_targets('![i](img.png "title )") [t](b.md)') == ["b.md"]


def test_quote_that_is_not_a_title_stays_in_destination():
    # A quote that does not open a title -- an apostrophe inside a
    # destination, an unclosed quote -- extracts exactly as before.
    assert extract_link_targets("[t](it's.md) and 'x' [u](c.md)") == [
        "it's.md",
        "c.md",
    ]
    assert extract_link_targets('[t](b.md "unclosed)') == ['b.md "unclosed']
    assert extract_link_targets("[t](foo_(bar))") == ["foo_(bar)"]
    assert extract_link_targets("[t](my doc (1).md)") == ["my doc (1).md"]


def test_quoted_title_soup_stays_fast():
    for body in (
        '[t](b.md "title )") ' * 5000,
        '[a](b.md "' * 5000,
        "[a](b.md '" * 5000,
        '[a](b.md "' + "x" * 50000,
    ):
        start = time.perf_counter()
        extract_link_targets(body)
        assert time.perf_counter() - start < 2.0


def test_quoted_title_paren_graph_orphans_and_validator(tmp_path: Path):
    from okfsmith.validate import check

    bundle = _make_bundle(
        tmp_path,
        {
            # The index entry's title contains ")"; the concept it names
            # must be reached, not orphaned behind a truncated target.
            "index.md": '# I\n\n* [B](b.md "The B) entry")\n',
            "a.md": _FM + 'See [B](b.md "see )") and [gone](gone.md "x )").\n',
            "b.md": _FM + "body\n",
            "c.md": _FM + "body\n",
        },
    )
    graph = build_graph(bundle)
    assert graph["edges"] == [{"from": "a", "to": "b"}]
    assert graph["dead_links"] == [{"source": "a", "target": "gone.md"}]
    assert orphans(bundle) == ["a", "c"]
    report = check(str(_root_of(bundle)))
    codes = {(f.code, f.file) for f in report.warnings}
    assert ("W001", "a.md") in codes
    assert ("W002", "b.md") not in codes
    assert ("W002", "c.md") in codes


# ---------------------------------------------------------------------------
# Wrapped inline links and multi-line / escaped-delimiter titles (0.45.10)
# ---------------------------------------------------------------------------


def test_inline_link_components_may_wrap():
    # CommonMark allows spaces/tabs and up to one line ending around an
    # inline link's destination and title -- the form formatters and
    # hard-wrapped documents produce. The bare scan allowed no line
    # ending around the destination at all, so every wrapped link was
    # invisible: no graph edge, no W001, no orphan coverage (W002) from
    # a wrapped index.md entry.
    assert extract_link_targets("[t](\nb.md)") == ["b.md"]
    assert extract_link_targets("[t](b.md\n)") == ["b.md"]
    assert extract_link_targets("[t](  \n  b.md  \n  )") == ["b.md"]
    assert extract_link_targets("[t](\nmy doc.md\n)") == ["my doc.md"]
    assert extract_link_targets("[t](\n<my doc.md>\n)") == ["my doc.md"]
    # The separator before a title may wrap, in all three title forms,
    # and whitespace may follow the title.
    assert extract_link_targets('[t](b.md\n"title")') == ["b.md"]
    assert extract_link_targets("[t](b.md\n'title')") == ["b.md"]
    assert extract_link_targets("[t](b.md\n(title))") == ["b.md"]
    assert extract_link_targets('[t](b.md "title"\n)') == ["b.md"]
    # An image wrapped that way stays an image.
    assert extract_link_targets("![i](\nimg.png\n) [t](b.md)") == ["b.md"]


def test_title_may_span_lines_and_escape_its_delimiter():
    # A link title may span lines (never a blank one) and may contain
    # its own delimiter backslash-escaped. Extraction knew neither: a
    # wrapped title made the whole link vanish, and an escaped quote
    # extracted the phantom target 'b.md "title "x" end"'.
    assert extract_link_targets('[t](b.md "title\nmore")') == ["b.md"]
    assert extract_link_targets("[t](b.md 'title\nmore')") == ["b.md"]
    assert extract_link_targets("[t](b.md (title\nmore))") == ["b.md"]
    assert extract_link_targets(r'[t](b.md "title \"x\" end")') == ["b.md"]
    assert extract_link_targets(r"[t](b.md 'it\'s fine')") == ["b.md"]
    assert extract_link_targets(r"[t](b.md (title \) end))") == ["b.md"]
    assert extract_link_targets('[t](<b.md> "title\nmore")') == ["b.md"]
    # Reference definitions follow the same title grammar, on the
    # destination's line or the following one.
    assert extract_link_targets('[a]: b.md "title\nmore"\n\n[a]') == ["b.md"]
    assert extract_link_targets('[a]: b.md\n  "title\n  more"\n\n[a]') == ["b.md"]
    assert extract_link_targets('[a]: b.md "title \\"x\\""\n\n[a]') == ["b.md"]
    assert extract_link_targets('> [a]: b.md "title\n> more"\n\n[a]') == ["b.md"]


def test_wrapped_link_literal_boundaries():
    # A blank line ends the paragraph: no component may be separated by
    # one, a title may not contain one, and a line ending inside the
    # destination itself is not a link. The angle form used to accept
    # the blank-line title separator (``\s*``) outright.
    assert extract_link_targets("[t](\n\nb.md)") == []
    assert extract_link_targets("[t](b.md\n\n)") == []
    assert extract_link_targets('[t](b.md "title\n\nmore")') == []
    assert extract_link_targets('[t](<b.md>\n\n"title")') == []
    assert extract_link_targets("[t](b.md\nc.md)") == []
    assert extract_link_targets('[t](b.md "title\nmore)') == []


def test_wrapped_link_soup_stays_fast():
    for body in (
        "[t](\nb.md \"title\nmore\") " * 5000,
        '[a](b.md "title\n' * 5000,
        r'[a](b.md "title \"x\" ' * 5000,
        "[a](\n" * 5000,
    ):
        start = time.perf_counter()
        extract_link_targets(body)
        assert time.perf_counter() - start < 2.0


def test_wrapped_link_graph_orphans_and_validator(tmp_path: Path):
    from okfsmith.validate import check

    bundle = _make_bundle(
        tmp_path,
        {
            # A prose mention of b.md comes first; the wrapped entry
            # after it must still confer coverage (offsets, not
            # de-duplicated targets, decide what is an entry).
            "index.md": (
                "# I\n\nSee [B](b.md) in prose.\n\n"
                '* [B](\n  b.md "The\n  B entry")\n'
            ),
            "a.md": _FM + 'See [B](\nb.md) and [gone](gone.md "x\ny").\n',
            "b.md": _FM + "body\n",
            "c.md": _FM + "body\n",
        },
    )
    graph = build_graph(bundle)
    assert graph["edges"] == [{"from": "a", "to": "b"}]
    assert graph["dead_links"] == [{"source": "a", "target": "gone.md"}]
    assert orphans(bundle) == ["a", "c"]
    report = check(str(_root_of(bundle)))
    codes = {(f.code, f.file) for f in report.warnings}
    assert ("W001", "a.md") in codes
    assert ("W002", "b.md") not in codes
    assert ("W002", "c.md") in codes


# ---------------------------------------------------------------------------
# Indented code blocks are not links (0.45.11)
# ---------------------------------------------------------------------------


def test_links_in_indented_code_never_count():
    # Indented code is CommonMark's third code form; masking knew fenced
    # and inline code but not this one, so a syntax example written the
    # classic way extracted as a real link (phantom edge, false W001),
    # and a definition inside the example registered document-wide.
    body = (
        "Syntax example:\n\n"
        "    [example](missing.md)\n"
        "    <a href=\"also-missing.md\">x</a>\n\n"
        "Real [a](a.md).\n"
    )
    assert extract_link_targets(body) == ["a.md"]
    # A tab is four columns; code may follow a heading with no blank
    # line, and may resume after blank lines inside the block.
    assert extract_link_targets("\t[x](missing.md)\n\n[y](b.md)") == ["b.md"]
    assert extract_link_targets("# H\n    [x](missing.md)\n[y](b.md)") == ["b.md"]
    assert extract_link_targets(
        "    [x](missing.md)\n\n    [y](also.md)\n\n[z](b.md)"
    ) == ["b.md"]
    # Definitions inside indented code define nothing, at top level or
    # in a blockquote (indent measured inside the quote).
    assert extract_link_targets("[x]\n\n    [x]: missing.md\n") == []
    assert extract_link_targets(
        "> quote\n>\n>     [x](missing.md)\n\n[y](b.md)"
    ) == ["b.md"]
    # An indented ``` after a blank line is code text, not a fence that
    # swallows the rest of the body.
    assert extract_link_targets("para\n\n    ```\nreal [y](b.md)\n") == ["b.md"]


def test_indented_content_that_is_not_code_still_counts():
    # The same indent is content where a paragraph is open, inside a
    # list item's own paragraph, or as a nested list entry -- masking
    # those would hide real links and index coverage.
    assert extract_link_targets("para text\n    [x](b.md)\n") == ["b.md"]
    assert extract_link_targets("- item\n\n    [x](b.md)\n") == ["b.md"]
    assert extract_link_targets("1. item\n\n    [x](b.md)\n") == ["b.md"]
    assert extract_link_targets(
        "- [A](a.md)\n    - [B](b.md)\n"
    ) == ["a.md", "b.md"]
    assert extract_link_targets(
        "- [A](a.md)\n\n    - [B](b.md)\n"
    ) == ["a.md", "b.md"]
    assert extract_link_targets("> quote\n>     [x](b.md)\n") == ["b.md"]
    # Code inside a list item sits four columns past its content
    # indent, including five-plus spaces after the marker itself.
    assert extract_link_targets(
        "- item\n\n      [x](missing.md)\n\n[y](b.md)"
    ) == ["b.md"]
    assert extract_link_targets("-     [x](missing.md)\n\n[y](b.md)") == ["b.md"]


def test_indented_code_soup_stays_fast():
    for body in (
        "    [x](missing.md)\n\n" * 5000,
        "- item\n\n    [x](b.md)\n\n" * 5000,
        ">     [x](missing.md)\n>\n" * 5000,
    ):
        start = time.perf_counter()
        extract_link_targets(body)
        assert time.perf_counter() - start < 2.0


def test_indented_code_graph_orphans_and_validator(tmp_path: Path):
    from okfsmith.validate import check

    bundle = _make_bundle(
        tmp_path,
        {
            # The indented entry is a code example, not coverage for b.
            "index.md": "# I\n\n* [A](a.md)\n\n      * [B](b.md)\n",
            "a.md": _FM + (
                "Example:\n\n    [x](missing.md)\n\nSee [B](b.md).\n"
            ),
            "b.md": _FM + "body\n",
            "c.md": _FM + "body\n",
        },
    )
    graph = build_graph(bundle)
    assert graph["edges"] == [{"from": "a", "to": "b"}]
    assert graph["dead_links"] == []
    assert orphans(bundle) == ["b", "c"]
    report = check(str(_root_of(bundle)))
    codes = {(f.code, f.file) for f in report.warnings}
    assert ("W001", "a.md") not in codes
    assert ("W002", "b.md") in codes
    assert ("W002", "a.md") not in codes


# ---------------------------------------------------------------------------
# HTML blocks are not Markdown (0.45.12)
# ---------------------------------------------------------------------------


def test_markdown_inside_html_block_never_counts():
    # CommonMark does not parse Markdown inside an HTML block; masking
    # knew only code and comments, so a link-shaped line in a layout
    # <div> extracted as a real link (phantom edge, false W001) and a
    # definition inside the block registered document-wide. A raw-HTML
    # anchor in the same block renders, so it still counts -- brackets
    # in its href included -- and Markdown after the blank line that
    # ends the block counts again.
    body = (
        '<div align="center">\n'
        "[example](missing.md) <a href=\"real.md\">R</a>\n"
        "</div>\n\n"
        "Real [a](a.md).\n"
    )
    assert extract_link_targets(body) == ["real.md", "a.md"]
    assert extract_link_targets(
        '<div>\n<a href="a[1].md">x</a>\n</div>\n'
    ) == ["a[1].md"]
    assert extract_link_targets("<div>\n[x]: missing.md\n</div>\n\n[x]\n") == []
    assert extract_link_targets(
        "[x]: b.md\n\n<div>\n[x]\n</div>\n\n[x]\n"
    ) == ["b.md"]
    # A link-shaped attribute value is attribute text, not a link, and a
    # commented-out anchor inside the block stays commented out.
    assert extract_link_targets(
        '<div title="[x](missing.md)">\n<!-- <a href="gone.md"> -->\n'
        '<a href="real.md">r</a>\n</div>\n'
    ) == ["real.md"]


def test_raw_html_block_forms_render_nothing():
    # script/style/textarea text, processing instructions, declarations,
    # and CDATA sections render no content: link-shaped text and even
    # anchor-shaped strings inside them are inert, blank lines inside
    # them are carried, and an anchor after the end marker on the
    # closing line renders again. <pre> is the exception: anchors in it
    # render, Markdown in it does not.
    assert extract_link_targets(
        "<script>\nvar s = '[x](missing.md)';\n"
        "var a = '<a href=\"gone.md\">';\n\n</script>\n[y](b.md)\n"
    ) == ["b.md"]
    assert extract_link_targets(
        '<script src="x.js"></script> <a href="real.md">r</a> '
        "[y](missing.md)\n[z](b.md)\n"
    ) == ["real.md", "b.md"]
    assert extract_link_targets(
        "<style>\n[x](missing.md)\n</style>\n"
        "<textarea>\n[y](also.md)\n</textarea>\n[z](b.md)\n"
    ) == ["b.md"]
    assert extract_link_targets(
        "<?php echo '[x](missing.md)'; ?>\n<!DOCTYPE html>\n"
        "<![CDATA[\n[y](also.md)\n]]>\n[z](b.md)\n"
    ) == ["b.md"]
    assert extract_link_targets(
        '<pre>\n[x](missing.md) <a href="real.md">r</a>\n</pre>\n[y](b.md)\n'
    ) == ["real.md", "b.md"]


def test_html_block_boundaries_still_count():
    # A lone complete tag may not interrupt a paragraph (CommonMark
    # condition 7), inline HTML in a paragraph hides nothing, and the
    # <details> pattern -- HTML, blank line, Markdown list -- resumes
    # exactly where renderers resume. Blockquote and list-item blocks
    # end when the line leaves the container.
    assert extract_link_targets("para\n<span>\n[x](b.md)\n") == ["b.md"]
    assert extract_link_targets(
        "para\n<div>\n[x](missing.md)\n\n[y](b.md)\n"
    ) == ["b.md"]
    assert extract_link_targets(
        "<details>\n<summary>Advanced</summary>\n\n- [x](b.md)\n\n</details>\n"
    ) == ["b.md"]
    assert extract_link_targets(
        "> <div>\n> [x](missing.md)\n> </div>\n\n[y](b.md)\n"
    ) == ["b.md"]
    assert extract_link_targets("> <div>\n[x](b.md)\n") == ["b.md"]
    assert extract_link_targets(
        "- <div>\n  [x](missing.md)\n\n  [y](b.md)\n"
    ) == ["b.md"]
    assert extract_link_targets(
        "- <div>\n  [x](missing.md)\n[y](b.md)\n"
    ) == ["b.md"]
    # A blank line inside a fenced block is carried, not revisited
    # forever (the scan used to hang on it).
    assert extract_link_targets(
        "```\n\n[x](missing.md)\n\n```\n[y](b.md)\n"
    ) == ["b.md"]


def test_html_block_soup_stays_fast():
    for body in (
        "<div>\n[x](missing.md)\n</div>\n\n" * 5000,
        "<script>\n[x](missing.md)\n</script>\n" * 5000,
        '<div title="[x](missing.md)">\n' * 5000,
        "<span>\n" * 20000,
    ):
        start = time.perf_counter()
        extract_link_targets(body)
        assert time.perf_counter() - start < 2.0


def test_html_block_graph_orphans_and_validator(tmp_path: Path):
    from okfsmith.validate import check

    bundle = _make_bundle(
        tmp_path,
        {
            # The layout-block entry is an example, not coverage for b;
            # the anchor entry covers a.
            "index.md": (
                "# I\n\n* <a href=\"a.md\">A</a>\n\n"
                "<div>\n* [B](b.md)\n</div>\n"
            ),
            "a.md": _FM + (
                "<div>\n[x](missing.md)\n</div>\n\nSee [B](b.md).\n"
            ),
            "b.md": _FM + "body\n",
            "c.md": _FM + "body\n",
        },
    )
    graph = build_graph(bundle)
    assert graph["edges"] == [{"from": "a", "to": "b"}]
    assert graph["dead_links"] == []
    assert orphans(bundle) == ["b", "c"]
    report = check(str(_root_of(bundle)))
    codes = {(f.code, f.file) for f in report.warnings}
    assert ("W001", "a.md") not in codes
    assert ("W002", "b.md") in codes
    assert ("W002", "a.md") not in codes


# ---------------------------------------------------------------------------
# A reference definition cannot interrupt a paragraph (0.45.13)
# ---------------------------------------------------------------------------


def test_reference_definition_cannot_interrupt_paragraph():
    # CommonMark: "Foo / [bar]: b.md" is one paragraph of literal text,
    # not a definition -- but extraction registered it document-wide, so
    # the phantom definition produced a graph edge, a false W001, and
    # orphan coverage (W002) from an index.md entry whose definition sat
    # directly under a prose line. The label stays literal, a second
    # definition-shaped line right after it is literal too (the
    # paragraph is still open), and a later definition of the same
    # label after a blank line is the one that registers.
    assert extract_link_targets("Foo\n[bar]: b.md\n\n[bar]\n") == []
    assert extract_link_targets("Foo\nbar\n[baz]: b.md\n\n[baz]\n") == []
    assert extract_link_targets("Foo\n[a]: a.md\n[b]: b.md\n\n[a] [b]\n") == []
    assert extract_link_targets("Foo\n[foo\nbar]: b.md\n\n[foo bar]\n") == []
    assert extract_link_targets("[a]: a.md\ntext\n[b]: b.md\n\n[a] [b]\n") == [
        "a.md"
    ]
    assert extract_link_targets(
        "Foo\n[x]: first.md\n\n[x]: second.md\n\n[x]\n"
    ) == ["second.md"]


def test_reference_definition_boundaries_still_count():
    # A definition may directly follow a heading, a thematic break, a
    # setext heading, another definition, or a blank line -- no blank
    # line is required after a block element -- and one that is a fresh
    # blockquote's or list item's first content starts a new container,
    # so it registers even directly under a paragraph.
    assert extract_link_targets("# Heading\n[bar]: b.md\n\n[bar]\n") == ["b.md"]
    assert extract_link_targets("---\n[bar]: b.md\n\n[bar]\n") == ["b.md"]
    assert extract_link_targets("Foo\n---\n[bar]: b.md\n\n[bar]\n") == ["b.md"]
    assert extract_link_targets("Foo\n===\n[bar]: b.md\n\n[bar]\n") == ["b.md"]
    assert extract_link_targets("[a]: a.md\n[b]: b.md\n\n[a] [b]\n") == [
        "a.md",
        "b.md",
    ]
    assert extract_link_targets("Foo\n\n[bar]: b.md\n[bar]\n") == ["b.md"]
    assert extract_link_targets("Foo\n> [bar]: b.md\n\n[bar]\n") == ["b.md"]
    assert extract_link_targets("Foo\n- [bar]: b.md\n\n[bar]\n") == ["b.md"]
    assert extract_link_targets("Foo\n1. [bar]: b.md\n\n[bar]\n") == ["b.md"]
    assert extract_link_targets("> # H\n> [bar]: b.md\n\n[bar]\n") == ["b.md"]
    assert extract_link_targets("- Foo\n\n  [bar]: b.md\n\n[bar]\n") == ["b.md"]


def test_reference_definition_container_paragraphs():
    # The same rule inside containers: a definition-shaped line in a
    # blockquote's or list item's own paragraph -- or as that
    # paragraph's lazy continuation, marker omitted -- is literal text.
    # An ordered list interrupting a paragraph must start at 1, and an
    # empty list item cannot interrupt one at all.
    assert extract_link_targets("> quoted\n> [bar]: b.md\n\n[bar]\n") == []
    assert extract_link_targets("> quoted\n[bar]: b.md\n\n[bar]\n") == []
    assert extract_link_targets("- item text\n  [bar]: b.md\n\n[bar]\n") == []
    assert extract_link_targets("- item text\n[bar]: b.md\n\n[bar]\n") == []
    assert extract_link_targets("Foo\n2. [bar]: b.md\n\n[bar]\n") == []
    assert extract_link_targets("Foo\n* \n[bar]: b.md\n\n[bar]\n") == []


def test_reference_definition_paragraph_soup_stays_fast():
    for body in (
        "Foo\n[x]: y.md\n" * 5000,
        "[x]: y.md\n" * 10000,
        "> quoted\n> [x]: y.md\n" * 5000,
        "word " * 20000 + "\n[x]: y.md\n\n[x]\n",
    ):
        start = time.perf_counter()
        extract_link_targets(body)
        assert time.perf_counter() - start < 2.0


def test_reference_definition_paragraph_graph_orphans_and_validator(
    tmp_path: Path,
):
    from okfsmith.validate import check

    bundle = _make_bundle(
        tmp_path,
        {
            # The bee definition sits directly under a prose line, so
            # it is literal text and the entry confers no coverage for
            # b; the a entry is defined after a blank line and covers a.
            "index.md": (
                "# I\n\n* [A][a]\n\nIntro text\n[bee entry]: b.md\n\n"
                "* [bee entry]\n\n[a]: a.md\n"
            ),
            "a.md": _FM + "See [gone].\n[gone]: gone.md\n\nSee [B](b.md).\n",
            "b.md": _FM + "body\n",
            "c.md": _FM + "body\n",
        },
    )
    graph = build_graph(bundle)
    assert graph["edges"] == [{"from": "a", "to": "b"}]
    assert graph["dead_links"] == []
    assert orphans(bundle) == ["b", "c"]
    report = check(str(_root_of(bundle)))
    codes = {(f.code, f.file) for f in report.warnings}
    assert ("W001", "a.md") not in codes
    assert ("W002", "b.md") in codes
    assert ("W002", "a.md") not in codes
