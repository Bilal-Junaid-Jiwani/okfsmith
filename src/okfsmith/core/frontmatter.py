"""YAML frontmatter parsing and serialization for OKF concept documents.

Unknown keys are always preserved — this module never rejects a document for
carrying keys it does not understand (OKF v0.2 §11). Key order is preserved
on serialization so diffs stay clean.

No network calls; depends only on ``pyyaml``.
"""

from __future__ import annotations

import yaml

_DELIMITER = "---"
_BOM = "\ufeff"
# DoS guard (M28): frontmatter is metadata — a block bigger than this is
# treated as unparseable instead of being fed to the YAML parser unbounded.
_MAX_FRONTMATTER_LINES = 20_000
_MAX_FRONTMATTER_CHARS = 1_000_000

# DoS guard (alias expansion): YAML anchors/aliases let a tiny document
# build an exponentially large object graph — e.g. ``&a0 [leaf]`` then
# ``&aN [*a(N-1), *a(N-1)]`` doubles the expanded node count per level, so
# a ~25-line block expands to 2**18 nodes at depth 18 and hangs or OOM-kills
# every consumer that traverses frontmatter values (``read --format json``
# emitted a 167 MB document from one such file; ``diff`` took 56 s and was
# then OOM-killed at depth 22; even ``list`` died stringifying a deep
# ``title``). The parsed graph itself is small (shared references), so the
# line/char caps above cannot see it — the guard below measures the
# *expanded* traversal instead. A mapping whose expanded value graph
# exceeds either cap is treated as unparseable, like the other
# pathological-nesting cases. 50,000 expanded nodes / depth 100 is far
# above any real metadata (frontmatter is normally flat, < 100 nodes) yet
# still refuses the exponential cases after milliseconds of walking; the
# node budget must stay above the M28 boundary — a 20,000-line flat
# mapping is ~40,001 visits, and the loader still parses at that limit.
_MAX_EXPANDED_NODES = 50_000
_MAX_VALUE_DEPTH = 100


def _expanded_value_ok(value: object) -> bool:
    """True when *value*'s expanded traversal stays within the alias caps.

    Walks the parsed YAML value iteratively (explicit stack, so hostile
    nesting can never exhaust the Python stack) counting every visit —
    a shared substructure referenced twice counts twice, which is exactly
    the work a naive traversal would do — and stops at
    :data:`_MAX_EXPANDED_NODES` visits or :data:`_MAX_VALUE_DEPTH` depth.
    A container already on the current path is a cycle (``&a {x: *a}``),
    not expansion: it counts once and is not descended into, so the walk
    always terminates. Never raises.
    """
    path: set[int] = set()
    # Frames: (node, depth, is_exit_marker). The exit marker pops the
    # container off the current path once its children are done, so a
    # shared substructure reached again later (a sibling, not a cycle)
    # is still counted again — that is the expansion being measured.
    stack: list[tuple[object, int, bool]] = [(value, 0, False)]
    visits = 0
    while stack:
        node, depth, is_exit = stack.pop()
        if is_exit:
            path.discard(id(node))
            continue
        if depth > _MAX_VALUE_DEPTH:
            return False
        visits += 1
        if visits > _MAX_EXPANDED_NODES:
            return False
        if isinstance(node, dict):
            if id(node) in path:
                continue
            path.add(id(node))
            stack.append((node, depth, True))
            for key, item in node.items():
                stack.append((key, depth + 1, False))
                stack.append((item, depth + 1, False))
        elif isinstance(node, (list, tuple, set, frozenset)):
            if id(node) in path:
                continue
            path.add(id(node))
            stack.append((node, depth, True))
            for item in node:
                stack.append((item, depth + 1, False))
    return True


class _LenientTimestampLoader(yaml.SafeLoader):
    """``yaml.SafeLoader`` that degrades impossible timestamps to strings.

    PyYAML's timestamp constructor raises a plain ``ValueError`` on
    impossible dates such as ``2026-13-99``. Frontmatter is untrusted user
    input, so a typo'd date degrades to a plain string here instead of
    raising out of the parser — the rest of the mapping stays parseable and
    callers can report a precise advisory (e.g. validator W016) rather than
    treating the whole block as unparseable. Valid timestamps still
    construct ``date``/``datetime`` objects exactly as ``SafeLoader`` does.
    """


def _construct_lenient_timestamp(loader: yaml.SafeLoader, node: yaml.Node):
    try:
        return yaml.SafeLoader.construct_yaml_timestamp(loader, node)
    except ValueError:
        return loader.construct_scalar(node)


_LenientTimestampLoader.add_constructor("tag:yaml.org,2002:timestamp", _construct_lenient_timestamp)


def lenient_safe_load(text: str):
    """``yaml.safe_load`` that never raises on impossible timestamps.

    Untrusted-data hardening: a typo'd date degrades to a string (reported
    downstream as a malformed field) instead of raising ``ValueError``.
    Genuinely malformed YAML still raises ``yaml.YAMLError`` as usual.

    Note: this builds the ``SafeLoader``-derived loader directly instead of
    going through the generic load entry point, so the CI tripwire that
    guards against the unsafe default YAML ``Loader`` keeps working.
    """
    loader = _LenientTimestampLoader(text)
    try:
        return loader.get_single_data()
    finally:
        loader.dispose()


def _closing_fence(lines: list[str]) -> int | None:
    """Return the index of the closing ``---`` fence, or ``None``.

    Only a ``---`` line at column 0 (no leading whitespace) counts as a
    fence. An indented ``---`` can only be the content of an indented YAML
    block scalar — a genuine YAML document marker must start at column 0 —
    so it must not terminate the frontmatter block early (M24).
    """
    for i in range(1, len(lines)):
        line = lines[i]
        if line[:1].isspace():
            continue
        if line.strip() == _DELIMITER:
            return i
    return None


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Split *text* into a ``(frontmatter, body)`` tuple.

    The document must start with a ``---`` line and contain a closing ``---``
    line at column 0. If either fence is missing, this returns ``({}, text)``.

    The YAML between the fences must parse to a mapping. If it is not valid
    YAML — including pathologically nested input (which raises
    ``RecursionError``) — or if it parses to something that is not a mapping
    (e.g. a bare list), the document is still never rejected: ``({}, text)``
    is returned and the whole text, frontmatter lines included, is kept as
    the body. A load + re-save therefore never deletes the user's original
    frontmatter lines. An empty YAML section is treated as an empty mapping.

    A mapping that parses but expands pathologically is refused the same
    way: YAML aliases can build an exponentially large value graph from a
    tiny block (see :func:`_expanded_value_ok`), and every downstream
    traversal — JSON output, diff hashing, even ``str()`` of a field —
    would expand it again. Such a block is treated as unparseable so the
    refusal happens once, here, instead of hanging a command.

    Impossible timestamps such as ``2026-13-99`` do NOT make the block
    unparseable: the lenient loader degrades them to plain strings so the
    rest of the mapping is preserved (callers such as the validator report
    them as malformed-field advisories, e.g. W016, instead of E001).

    A leading UTF-8 BOM is stripped before parsing so it cannot mask the
    opening fence (L22).

    DoS guard (M28): a frontmatter block larger than
    ``_MAX_FRONTMATTER_LINES`` lines or ``_MAX_FRONTMATTER_CHARS`` characters
    is treated as unparseable (``({}, text)``) instead of being fed to the
    YAML parser unbounded.
    """
    text = text.removeprefix(_BOM)
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != _DELIMITER:
        return {}, text
    closing = _closing_fence(lines)
    if closing is None:
        return {}, text
    if closing - 1 > _MAX_FRONTMATTER_LINES:
        # Absurdly large metadata block: refuse to parse it (M28).
        return {}, text
    block = "".join(lines[1:closing])
    if len(block) > _MAX_FRONTMATTER_CHARS:
        return {}, text
    try:
        data = lenient_safe_load(block)
    except (yaml.YAMLError, ValueError, RecursionError):
        # Unparseable YAML: keep the whole text as the body instead of
        # crashing or silently dropping the frontmatter lines.
        return {}, text
    if data is None:
        data = {}
    if not isinstance(data, dict):
        # Non-mapping frontmatter (e.g. a bare list): keep the whole text
        # as the body so a load + re-save preserves the original lines.
        return {}, text
    if not _expanded_value_ok(data):
        # Alias-expanded beyond the caps (see _MAX_EXPANDED_NODES): the
        # block parses, but no consumer could traverse it safely.
        return {}, text
    return data, "".join(lines[closing + 1 :])


def serialize_frontmatter(frontmatter: dict, body: str = "") -> str:
    """Serialize *frontmatter* and *body* back to an OKF document.

    Round-trip safe: ``parse_frontmatter(serialize_frontmatter(fm, body))``
    returns ``(fm, body)``. Key insertion order of *frontmatter* is preserved
    (``sort_keys=False``); unknown keys pass through untouched.
    """
    dumped = yaml.safe_dump(
        dict(frontmatter),
        sort_keys=False,
        allow_unicode=True,
        default_flow_style=False,
    )
    return f"{_DELIMITER}\n{dumped}{_DELIMITER}\n{body}"
