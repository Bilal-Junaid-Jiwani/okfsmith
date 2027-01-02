"""Markdown link extraction and concept-link graph helpers.

Used by the ``okfsmith graph`` command. Mirrors the link-resolution rules in
``.contract/spec_decisions.md`` (W001/W002) without implementing validation
itself: a link target is dead when neither ``<target>`` nor ``<target>.md``
resolves to a file in the bundle (fragments/queries stripped, external URLs
skipped); a concept is an orphan when no ``index.md`` link entry reaches it,
directly or via a directory entry.

Section-concept fallback: links written in a per-section concept (id
``doc/section``) are relative to the source *document*, so when the plain
file-path resolution misses, :func:`resolve_link` (given the bundle's concept
ids) walks up the linking concept's id and — when the target names a whole
document that was split into per-section concepts — resolves to that
document's primary section concept (see :func:`primary_section_id`).
Genuinely broken links stay dead. This is the same rule the dashboard's
Explore graph applies, so ``okfsmith graph``, the dashboard graph, and the
W001 validator agree.
"""

from __future__ import annotations

import bisect
import re
from collections.abc import Callable
from html import unescape as _html_unescape
from html.entities import html5 as _HTML5_ENTITIES
from pathlib import Path
from urllib.parse import unquote

from okfsmith.core.bundle import Bundle
from okfsmith.core.spec import RESERVED_FILES

#: Inline markdown links. Image links (``![alt](src)``) and backslash-escaped
#: openers (``\[text](target)`` is literal text, per CommonMark) also match
#: here and are filtered by the caller, which knows whether the ``!`` / ``[``
#: is itself escaped — ``\![alt](target)`` is a link, not an image, because
#: the image marker is the escaped character.
#:
#: ReDoS-hardened (QA H3): every "scan to a delimiter" character class excludes
#: that delimiter's opener, so a failed match attempt gives up after O(1) extra
#: characters instead of scanning to end-of-input. The old pattern's
#: ``[^\\]]*`` label and ``[^)\\s]+`` target groups were quadratic on crafted
#: input (``[`` x 40000 took ~13 s; ``[a](`` x 20000 took ~130 s). The text
#: group admits only a bounded number of balanced inner pairs / badge
#: images (see ``_LABEL``; nested ``[[a](b.md)](c.md)`` still extracts
#: ``b.md`` via the inner match). A backslash-escaped character inside the
#: label (``[a\\]b](target)`` — the form index/log generation writes for
#: titles containing ``]``) does not terminate the label. Targets may contain
#: spaces (QA L4); an optional CommonMark title suffix (``"title"``,
#: ``'title'``, or ``(title)``) is stripped in :func:`extract_link_targets`.
#:
#: The paren content itself follows CommonMark's destination grammar: a bare
#: destination may carry *balanced* parentheses (``foo_(bar).md``,
#: ``b(1).md`` — the duplicate-download spelling), nested two deep, and an
#: angle-wrapped destination may contain parentheses outright
#: (``<a)b.md>``). The previous content group excluded ``(`` entirely, so
#: every such link was invisible — no graph edge, no W001, no index
#: coverage — and a parenthesized title (valid CommonMark, and already
#: accepted in reference definitions) made the whole link vanish, while
#: ``<a)b.md>`` extracted the truncated target ``<a``. Each character class
#: still excludes its delimiter, so the scan stays linear on paren soup:
#: a ``(`` can only be consumed by the balanced-pair alternative, never by
#: the plain run, so there is no ambiguous partitioning to backtrack over.
#: Whitespace between an inline link's components: spaces/tabs and up to
#: one line ending (CommonMark) — a hard-wrapped or formatter-wrapped link
#: (``[t](\n  b.md\n)``, ``[t](b.md\n  "title")``) is one link, but a blank
#: line ends the paragraph, so no component may be separated by one. The
#: angle form used to allow ``\s*`` (blank lines included) while the bare
#: form allowed no line ending around the destination at all, so every
#: wrapped bare link was invisible: no graph edge, no W001, and no orphan
#: coverage (W002) from a wrapped ``index.md`` entry.
_SEP = r"(?:[ \t]+|[ \t]*\n[ \t]*)"
_WS_OPT = r"[ \t]*(?:\n[ \t]*)?"

#: A CommonMark link title in any of its three forms. A title may span
#: lines (never a blank one) and may contain its own delimiter
#: backslash-escaped (``"title \"x\""``, ``'it\'s'``, ``(title \) end)``) —
#: extraction knew neither, so a wrapped title made the whole link vanish
#: and an escaped quote truncated it, extracting the phantom target
#: ``b.md "title "x" end"``. Each form's character class excludes its
#: delimiter and the backslash, and an escape consumes both characters,
#: so title soup stays linear (QA H3 posture).
_TITLE = (
    r"(?:\"(?:\\[^\n]|[^\"\\\n]|\n(?![ \t]*\n))*\""
    r"|'(?:\\[^\n]|[^'\\\n]|\n(?![ \t]*\n))*'"
    r"|\((?:\\[^\n]|[^()\\\n]|\n(?![ \t]*\n))*\))"
)

_PAREN_CONTENT = (
    # Angle-wrapped destination: parens are literal inside; whitespace
    # (up to one line ending) may surround it and precede its title.
    r"(?:" + _WS_OPT + r"<[^<>\n]*>(?:" + _SEP + _TITLE + r")?" + _WS_OPT
    # Bare: balanced parens, plus a title as one unit. A title may itself
    # contain ``)`` (``[t](b.md "title ) paren")`` is valid CommonMark),
    # span lines, or carry an escaped delimiter (see ``_TITLE``), so the
    # title alternative is tried first at the whitespace before it (the
    # separator may wrap to the next line, never across a blank one); a
    # quote that is not a title opener — an apostrophe in ``it's.md``, an
    # unclosed quote — falls through to the plain run, so those
    # destinations extract exactly as before. Whitespace with up to one
    # line ending may also precede the destination and follow the
    # destination/title, but a line ending inside the destination itself
    # (``[t](b.md\nc.md)``) is not a link. Every class still excludes its
    # delimiter, so quote soup stays linear (QA H3 posture).
    + r"|" + _WS_OPT + r"(?:(?:" + _SEP + _TITLE + r")"
    + r"|[^()\n]|\((?:[^()\n]|\([^()\n]*\))*\))*"
    + r"(?:[ \t]*\n[ \t]*)?)"
)

#: Link *text* (and image alt text): CommonMark allows balanced bracket
#: pairs inside it — ``[a [b] c](target)`` — and, the spelling every
#: README badge uses, a whole image: ``[![alt](img.png)](target)``.
#: The label pattern used to exclude unescaped ``[`` outright, so a
#: badge link extracted nothing at all (the inner image is dropped as
#: an image, the outer link never matched): no graph edge, no W001 for
#: a dead badge target, and an ``index.md`` badge entry conferred no
#: orphan coverage (W002). The text now admits a bounded number of
#: inner forms — an image (inline or reference) or a balanced pair
#: that is not itself a link: ``[a [b](inner.md)](outer.md)`` keeps
#: CommonMark's inner-link precedence, because a pair followed by
#: ``(``/``[`` is not admitted as label content and the scanner goes
#: on to match the inner link instead. The inner count is capped
#: (four — badges need one) and every run excludes its delimiter, so
#: bracket soup stays linear: an uncapped label would rescan
#: ``[a][a][a]...`` from every ``[`` (QA H3 posture). A lone ``!`` is
#: plain text; ``!`` only starts the image form when a ``[`` follows.
_LABEL_PLAIN = r"(?:\\[\s\S]|[^\[\]\\!]|!(?!\[))*"

#: A reference *label* (the second bracket pair, a shortcut's only pair, or
#: a definition's label): no unescaped brackets, at most 999 characters
#: (CommonMark), and line breaks are ordinary whitespace — a hard-wrapped
#: document wraps long labels mid-bracket (``[foo\nbar]``), and label
#: matching folds the break to one space. A *blank* line still ends the
#: label: it ends the paragraph, so ``[foo\n\nbar]`` is not one label.
#: The label patterns used to exclude ``\n`` outright, so every wrapped
#: reference link was invisible — no graph edge, no W001 for a dead one,
#: and an ``index.md`` entry resolved through a wrapped definition label
#: conferred no orphan coverage (W002) — while the collapsed form, whose
#: text is link text, already wrapped fine. Every character class still
#: excludes its delimiter (a scan stops at the next ``[``), so bracket
#: soup stays linear (QA H3 posture).
_REF_LABEL_CHAR = r"(?:\\[^\n]|[^\[\]\n\\]|\n(?![ \t]*\n))"
_REF_LABEL = _REF_LABEL_CHAR + r"{0,999}"
_LABEL_INNER = (
    r"(?:!\[(?:\\[\s\S]|[^\[\]\\])*\]"  # image inside the text (badge)
    r"(?:\(" + _PAREN_CONTENT + r"\)|\[" + _REF_LABEL + r"\])?"
    r"|\[(?:\\[\s\S]|[^\[\]\\])*\](?![\[(]))"  # balanced pair, not a link
)
_LABEL = _LABEL_PLAIN + r"(?:" + _LABEL_INNER + _LABEL_PLAIN + r"){0,4}"
_LINK_RE = re.compile(
    r"\[(" + _LABEL + r")\]"  # text: may span lines, balanced brackets inside
    r"\("  # opening paren (must directly follow "]", per CommonMark)
    "(" + _PAREN_CONTENT + ")"  # raw paren content: target + optional title
    r"\)"
)

#: Matches URI schemes (``https:``, ``mailto:``) and other external targets.
_EXTERNAL_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")

#: Trailing CommonMark title suffix (``"..."``, ``'...'``, or ``(...)``)
#: stripped from the raw paren content to recover the bare link target
#: (QA M12). The parenthesized form needs the whitespace before it, so a
#: destination that merely ends in a balanced pair (``b(1).md``,
#: ``foo_(bar)``) keeps its parentheses.
_TITLE_SUFFIX_RE = re.compile(_SEP + "(" + _TITLE + ")" + _WS_OPT + r"$")

#: Maximum body length scanned for links. A hard cap (QA H3) so multi-megabyte
#: bodies cannot be used for CPU-exhaustion DoS; links past the cap are not
#: extracted.
_MAX_LINK_SCAN_LEN = 1_000_000

#: A CommonMark link reference definition: ``[label]: target "title"`` at the
#: start of a line (up to three leading spaces, optionally inside container
#: blocks — a blockquote, a list item, or both nested, as in
#: ``> [label]: target`` or ``> - [label]: target``), the destination bare
#: or ``<angle-wrapped>``, an optional title in quotes or parentheses on the
#: same or the following line (a following line inside a blockquote carries
#: its own ``>`` markers). A definition registers document-wide wherever it
#: sits, so one quoted in a callout or a blockquoted README section resolves
#: usages anywhere in the body — but extraction only allowed a bare list
#: marker before the label, so every blockquoted definition was invisible:
#: no graph edge, no W001 for a dead one, and no orphan coverage (W002)
#: from an ``index.md`` entry defined that way. Reference-style
#: links (``[text][label]``, ``[label][]``, shortcut ``[label]``) are the
#: other standard Markdown link form — common in READMEs and docs that keep
#: URLs in a block at the bottom — but extraction only knew inline
#: ``[text](target)`` links, so a bundle linked that way had no graph edges,
#: its dead reference links never raised W001, and an ``index.md`` written
#: with reference entries left every concept an orphan (W002). Every
#: "scan to a delimiter" class excludes its delimiter, keeping the same
#: ReDoS posture as ``_LINK_RE`` (QA H3). Footnote definitions
#: (``[^1]: ...``) are not link definitions and are skipped by the caller.
# Groups: 1 = container prefix (blockquote/list markers), 2 = label,
# 3 = blockquote markers on a following-line destination, 4 = destination,
# 5 = blockquote markers on a following-line title. Groups 3/5 let the
# caller reject a "definition" whose destination only exists inside a
# blockquote that starts on the next line (see _reference_definitions).
_REF_DEF_RE = re.compile(
    r"^ {0,3}((?:>[ \t]?|(?:[-*+]|\d{1,9}[.)])[ \t])*) {0,3}"
    r"\[(" + _REF_LABEL_CHAR + r"{1,999})\]:"
    r"[ \t]*(?:\n[ \t]*((?:>[ \t]?)*)[ \t]*)?"
    r"(<[^<>\n]*>|\S+)"
    # The title follows the same grammar as an inline title (``_TITLE``):
    # it may span lines (never a blank one) and carry its delimiter
    # backslash-escaped, on the destination's line or the following one.
    r"(?:[ \t]+" + _TITLE
    + r"|[ \t]*\n[ \t]*((?:>[ \t]?)*)[ \t]*" + _TITLE + r")?"
    r"[ \t]*$",
    re.MULTILINE,
)

#: One-pass scanner used when reference definitions exist: image forms
#: (inline or reference) capture their alt text and target/label, inline
#: links capture their raw paren content, and full/collapsed/shortcut
#: reference links capture their label. Backslash-escaped punctuation is
#: placeholder-masked before scanning (see :func:`_mask_escaped_punctuation`),
#: so an escaped ``\[`` opener presents no bracket to match and an escaped
#: ``\!`` leaves a plain link bracket. Labels
#: may contain backslash-escaped brackets (``[a\\]b]``). A shortcut is only a
#: link when a definition for its label exists (checked by the caller), so
#: ordinary bracketed prose — ``[TODO]``, ``array[0]`` — stays literal text,
#: as CommonMark renders it.
_LINK_OR_REF_RE = re.compile(
    # image form: alt, paren content, ref label — groups 1-3. The label
    # may wrap across a line break (see ``_REF_LABEL``); it must, or the
    # wrapped label of a reference image would be re-scanned as a
    # shortcut link and the image extracted as a link.
    r"!\[(" + _LABEL + r")\]"
    r"(?:\((" + _PAREN_CONTENT + r")\)|\[(" + _REF_LABEL + r")\])?"
    r"|\[(" + _LABEL + r")\]\((" + _PAREN_CONTENT + r")\)"  # inline: 4-5
    # full/collapsed: groups 6-7. The text is link text, so it admits
    # the same balanced pairs / badge image as the inline form
    # (``[![alt](img.png)][label]``); the label itself still may not
    # contain unescaped brackets (CommonMark link-label rule), but it
    # may wrap across a line break like any label.
    r"|\[(" + _LABEL + r")\]\[(" + _REF_LABEL + r")\]"
    r"|\[(" + _REF_LABEL_CHAR + r"{1,999})\](?![\[(])"  # shortcut: group 8
)


#: A fenced-code delimiter line: leading whitespace (a fence nested in a
#: list item is indented past column 3 — the sectioner accepts the same
#: trade-off), optional blockquote markers, a run of 3+ backticks or
#: tildes, then the info string. A fence only closes on a run of the same
#: character at least as long as the opening run with nothing after it but
#: whitespace (CommonMark) — the same rule the sectioner applies, so a
#: ```` ``` ```` example inside a ```` ```` ```` fence (or a ``~~~`` line
#: inside a backtick fence) stays code.
_FENCE_LINE_RE = re.compile(r"^[ \t]*(?:>[ \t]?)*(`{3,}|~{3,})(.*)$")

#: Tokens that can open a non-content span outside a fence: an HTML comment,
#: a backtick run (inline code span), or a line break (the next line may
#: open a fence).
_NON_CONTENT_TOKEN_RE = re.compile(r"<!--|`+|\n")

#: Paragraph boundaries and fence-looking line starts. An inline code span
#: cannot cross either (a blank line ends the paragraph; a fence interrupts
#: it), so a backtick run whose only same-length partner lies past one is
#: literal text, not a code span.
_PARAGRAPH_END_RE = re.compile(r"\n[ \t]*\n")
_FENCE_START_RE = re.compile(r"\n[ \t]*(?:>[ \t]?)*(?:`{3,}|~{3,})")

#: Line shapes the indented-code check in :func:`mask_code_and_comments`
#: needs: a list marker (its content indent decides how deep code inside
#: the item must sit), an ATX heading, a thematic break, and a setext
#: underline. An indented code block is CommonMark's third code form —
#: four or more spaces of indent where no paragraph is open — and it was
#: the one form masking did not know, so a syntax example written the
#: classic way (``    [x](missing.md)`` after a blank line) extracted as
#: a real link: a phantom graph edge, a false W001, index coverage from
#: an example entry, and a reference definition inside the example
#: registered document-wide.
_LIST_MARKER_RE = re.compile(r"([-+*]|\d{1,9}[.)])([ \t]+|$)")
_HEADING_LINE_RE = re.compile(r"#{1,6}(?:[ \t]+|$)")
_THEMATIC_LINE_RE = re.compile(
    r"(?:(?:-[ \t]*){3,}|(?:_[ \t]*){3,}|(?:\*[ \t]*){3,})$"
)
_SETEXT_LINE_RE = re.compile(r"(?:=+|-+)[ \t]*$")
_QUOTE_MARKER_RE = re.compile(r" {0,3}> ?")

#: CommonMark HTML blocks: Markdown is not parsed inside one, so a
#: link-shaped line in a ``<div>`` layout block, a ``<pre>`` example, or a
#: ``<script>`` string is not a link — but masking knew only code and
#: comments, so every such line extracted as a real link (a phantom graph
#: edge, a false W001, orphan coverage (W002) from an ``index.md`` example
#: inside a layout ``<div>``, and a reference definition inside the block
#: registered document-wide), while a raw-HTML anchor in the same block
#: *is* rendered and must keep counting. The opener forms below are
#: CommonMark's seven HTML-block conditions (condition 2, an HTML comment,
#: is already masked wherever it appears): raw-text tags
#: (``script``/``style``/``textarea``) and processing instructions,
#: declarations, and CDATA sections run to their end marker and render no
#: content at all; ``pre`` and the block-tag / complete-tag forms run to
#: the next blank line (or their ``</pre>``) with anchors live and
#: Markdown inert. A complete-tag block (condition 7) may not interrupt a
#: paragraph; the other forms may.
_HTML_RAW_TAG_RE = re.compile(r"<(pre|script|style|textarea)(?=[\s>]|$)", re.I)
_HTML_BLOCK_TAG_RE = re.compile(
    r"</?(?:address|article|aside|base|basefont|blockquote|body|caption"
    r"|center|col|colgroup|dd|details|dialog|dir|div|dl|dt|fieldset"
    r"|figcaption|figure|footer|form|frame|frameset|h[1-6]|head|header"
    r"|hr|html|iframe|legend|li|link|main|menu|menuitem|nav|noframes|ol"
    r"|optgroup|option|p|param|search|section|summary|table|tbody|td"
    r"|tfoot|th|thead|title|tr|track|ul)(?=[\s>]|/>|$)",
    re.I,
)
_HTML_COMPLETE_TAG_RE = re.compile(
    r"(?:</([A-Za-z][A-Za-z0-9-]*)\s*>"
    r"|<([A-Za-z][A-Za-z0-9-]*)"
    r"(?:\s+[A-Za-z_:][A-Za-z0-9_.:-]*"
    r"(?:\s*=\s*(?:[^ \t\"'=<>`]+|'[^']*'|\"[^\"]*\"))?)*"
    r"\s*/?>)[ \t]*$"
)
#: Characters that change state while masking an HTML block line.
_HTML_INTERESTING_RE = re.compile(r"<!--|-->|[<>\[\]\"']")


def _html_block_opener(content: str) -> tuple[str, str | None, bool] | None:
    """``(mode, end marker, may interrupt a paragraph)`` if *content* opens
    a CommonMark HTML block, else ``None``.

    ``mode`` is ``"raw"`` when nothing in the block renders (script/style/
    textarea text, a processing instruction, a declaration, a CDATA
    section) and ``"html"`` when raw HTML renders but Markdown does not
    (``pre``, block tags, a lone complete tag). ``end marker`` is the
    lower-case text whose line ends the block, or ``None`` when a blank
    line ends it.
    """
    if not content.startswith("<"):
        return None
    raw = _HTML_RAW_TAG_RE.match(content)
    if raw is not None:
        tag = raw.group(1).lower()
        return ("html" if tag == "pre" else "raw", f"</{tag}", True)
    if content.startswith("<?"):
        return ("raw", "?>", True)
    if content.startswith("<![CDATA["):
        return ("raw", "]]>", True)
    if re.match(r"<![A-Z]", content):
        return ("raw", ">", True)
    if _HTML_BLOCK_TAG_RE.match(content):
        return ("html", None, True)
    complete = _HTML_COMPLETE_TAG_RE.match(content)
    if complete is not None:
        open_tag = complete.group(2)
        if open_tag is None or open_tag.lower() not in (
            "pre",
            "script",
            "style",
            "textarea",
        ):
            return ("html", None, False)
    return None


def _line_context(line: str) -> tuple[int, int, str]:
    """``(blockquote depth, indent columns, content)`` for one line.

    Blockquote markers (up to three leading spaces, ``>``, one optional
    space) are stripped first, so indent is measured inside the quote:
    ``>     code`` is indented code in the quote, ``>    text`` is a
    quoted paragraph. A tab advances to the next multiple of four
    columns, as CommonMark expands it.
    """
    depth = 0
    rest = line
    while True:
        match = _QUOTE_MARKER_RE.match(rest)
        if match is None:
            break
        depth += 1
        rest = rest[match.end() :]
    columns = 0
    index = 0
    while index < len(rest) and rest[index] in " \t":
        if rest[index] == "\t":
            columns = (columns // 4 + 1) * 4
        else:
            columns += 1
        index += 1
    return depth, columns, rest[index:]


def _is_escaped(text: str, pos: int) -> bool:
    """True when *pos* is preceded by an odd number of backslashes."""
    count = 0
    while pos > 0 and text[pos - 1] == "\\":
        count += 1
        pos -= 1
    return count % 2 == 1


#: Punctuation whose backslash escape changes link parsing. An escaped
#: ``[``/``]``/``!``/``<``/``>``/``(``/``)`` (or an escaped backslash, which
#: decides whether the next character is escaped) is masked to a
#: private-use placeholder before scanning, so ``\[text](target)`` presents
#: no opener to match at all. Masking in one linear pass also keeps
#: adversarial escape soup (``\[`` x 40000) fast: without it, every escaped
#: opener's label scan runs to end-of-input looking for a closing ``]``
#: that is itself escaped, which is quadratic. Placeholders are restored
#: in extracted targets and labels (see :func:`_unmask_escaped`).
_ESCAPABLE_PUNCT = "\\[]!<>()"
_PLACEHOLDER_BASE = 0xE000


def _mask_escaped_punctuation(text: str) -> str:
    """*text* with backslash-escaped link punctuation placeholder-masked.

    Length and offsets are preserved; only the escaped character itself is
    replaced. ``\\[`` masks the ``[`` (literal text, no link), ``\\![``
    masks the ``!`` (a link, not an image), ``\\\\[`` masks the second
    backslash (the ``[`` is live), and ``[a\\]b]`` masks the inner ``]``
    so it cannot terminate the label.
    """
    if "\\" not in text:
        return text
    chars = list(text)
    pos = 0
    length = len(text)
    while pos < length - 1:
        if text[pos] == "\\" and text[pos + 1] in _ESCAPABLE_PUNCT:
            chars[pos + 1] = chr(_PLACEHOLDER_BASE + ord(text[pos + 1]))
            pos += 2
        else:
            pos += 1
    return "".join(chars)


def _unmask_escaped(text: str) -> str:
    """Restore placeholder-masked escaped punctuation in *text*."""
    if not text:
        return text
    return "".join(
        chr(ord(char) - _PLACEHOLDER_BASE)
        if _PLACEHOLDER_BASE <= ord(char) < _PLACEHOLDER_BASE + 0x80
        else char
        for char in text
    )


def _is_image_marker(text: str, pos: int) -> bool:
    """True when the ``[`` at *pos* is preceded by an unescaped ``!``.

    ``![alt](src)`` is an image; ``\\![alt](target)`` is a link whose text
    starts with a literal ``!`` (the marker itself is escaped), and
    ``\\\\![alt](src)`` is an image again (escaped backslash, live marker).
    """
    return pos > 0 and text[pos - 1] == "!" and not _is_escaped(text, pos - 1)


def mask_code_and_comments(text: str) -> str:
    """*text* with code, comments, and HTML blocks made link-inert.

    Masked characters become spaces; newlines and the overall length are
    preserved, so line-oriented callers (the validator's per-line
    ``index.md`` entry scan) keep their line structure. Link-shaped text in
    code or comments is not a link — a bundle documenting Markdown syntax
    (`` `[x](missing.md)` ``, a fenced or indented example, a
    commented-out draft entry) must not gain graph edges, dead-link W001
    findings, or index coverage from it, and a reference definition inside
    code/a comment defines nothing. Markdown inside a CommonMark HTML
    block is likewise inert (its brackets are blanked; brackets inside a
    tag become the escaped-punctuation placeholder so an anchor's
    ``href="a[1].md"`` survives for the HTML scan), while a raw-HTML
    anchor in the block stays live exactly as it renders; script/style/
    textarea text, processing instructions, declarations, and CDATA
    sections render nothing and are blanked whole. This is the single shared
    implementation: extraction applies it here, and the validator's
    code-stripping delegates to it instead of its old crude regexes
    (which knew neither tilde fences, longer fences, multi-backtick
    spans, nor comments at all).

    CommonMark details kept: a fence closes only on a same-character run at
    least as long as the opener with no info string; a backtick fence's
    info string may not contain backticks; an inline code span closes on a
    run of exactly the opener's length within the same paragraph (an
    unmatched backtick is literal text and hides nothing after it); a
    comment opener inside a code span (`` `<!--` ``) starts no comment,
    and markers inside a fence or comment are inert. An indented code
    block — four-plus columns of indent (a tab counts) where no paragraph
    is open, inside a blockquote or a list item measured from that
    container's content indent — is masked line by line, blank lines
    inside it included; the same indent as a paragraph continuation, a
    list item's own paragraph, or a nested list entry stays content, so
    real links there still count. An HTML block opens at a line start
    (inside a blockquote, or as a list item's first content) under
    CommonMark's seven conditions — a lone complete tag may not interrupt
    a paragraph, the other forms may — and ends at its end marker's line
    or the next blank line; leaving the blockquote or dedenting out of
    the list item ends it too, and Markdown after the blank line counts
    again. Backtick-run and boundary positions
    are precomputed once and bisected, so adversarial backtick soup stays
    linear-ish instead of rescanning per opener (QA H3 posture).
    """
    if not text:
        return text
    chars = list(text)

    def mask(start: int, end: int) -> None:
        for i in range(start, end):
            if chars[i] != "\n":
                chars[i] = " "

    # HTML-block scanner state, carried across the block's lines: inside
    # a tag (brackets there are attribute text, placeholder-masked so an
    # anchor href keeps them), inside a quoted attribute value, or inside
    # an HTML comment (blanked whole, anchors included).
    html_in_tag = False
    html_tag_quote: str | None = None
    html_comment_start: int | None = None

    def mask_html_text(start: int, end: int) -> None:
        """Blank Markdown brackets in ``text[start:end]`` (an HTML block
        line or line remainder), preserving tags and anchors."""
        nonlocal html_in_tag, html_tag_quote, html_comment_start
        for token in _HTML_INTERESTING_RE.finditer(text, start, end):
            piece = token.group()
            if html_comment_start is not None:
                if piece == "-->":
                    mask(max(html_comment_start, start), token.end())
                    html_comment_start = None
                continue
            if piece in "[]":
                chars[token.start()] = (
                    chr(_PLACEHOLDER_BASE + ord(piece))
                    if html_in_tag
                    else " "
                )
            elif html_in_tag:
                if html_tag_quote is not None:
                    if piece == html_tag_quote:
                        html_tag_quote = None
                elif piece in "\"'":
                    html_tag_quote = piece
                elif piece == ">":
                    html_in_tag = False
            elif piece == "<!--":
                html_comment_start = token.start()
            elif piece == "<" and token.end() < length and (
                text[token.end()].isalpha() or text[token.end()] in "/!?"
            ):
                html_in_tag = True
        if html_comment_start is not None:
            mask(max(html_comment_start, start), end)

    def consume_html_line(
        start: int, end: int, mode: str, end_marker: str | None
    ) -> bool:
        """Mask one HTML-block line; True while the block continues."""
        if end_marker is not None:
            found = text[start:end].lower().find(end_marker)
            if found != -1:
                marker_end = start + found + len(end_marker)
                if mode == "raw":
                    # Nothing up to the end marker renders; the rest of
                    # the line is ordinary HTML-block text, where an
                    # anchor after ``</script>`` still renders.
                    mask(start, marker_end)
                    mask_html_text(marker_end, end)
                else:
                    mask_html_text(start, end)
                return False
        if mode == "raw":
            mask(start, end)
        else:
            mask_html_text(start, end)
        return True

    # Same-length closing-run lookup for code spans, plus span boundaries.
    runs: dict[int, list[int]] = {}
    for run in re.finditer(r"`+", text):
        runs.setdefault(run.end() - run.start(), []).append(run.start())
    boundaries = sorted(
        [m.start() for m in _PARAGRAPH_END_RE.finditer(text)]
        + [m.start() for m in _FENCE_START_RE.finditer(text)]
    )

    fence: tuple[str, int] | None = None
    # Indented-code state, tracked per line (the token scan below visits
    # every line start except lines inside a multi-line comment or code
    # span, whose paragraph context simply carries over). ``prev_kind``
    # is what the previous line left open: an indented block may only
    # start where no paragraph is open (``start``/``blank``/``block``),
    # never as a paragraph continuation. ``list_stacks`` maps blockquote
    # depth to the open list items there as ``(marker, content)`` indents,
    # so code inside an item must sit four columns past its content
    # indent while the item's own indented paragraph stays content.
    prev_kind = "start"
    prev_depth = 0
    blank_run = 0
    in_indented_code = False
    list_stacks: dict[int, list[tuple[int, int]]] = {}
    # Open HTML block: (mode, end marker, blockquote depth, minimum
    # continuation indent). See _html_block_opener for mode/end marker.
    html_block: tuple[str, str | None, int, int] | None = None
    pos = 0
    length = len(text)
    while pos < length:
        if pos == 0 or text[pos - 1] == "\n":
            line_end = text.find("\n", pos)
            if line_end == -1:
                line_end = length
            fence_match = _FENCE_LINE_RE.match(text[pos:line_end])
            if fence is not None:
                mask(pos, line_end)
                if fence_match:
                    run, info = fence_match.group(1), fence_match.group(2)
                    if (
                        run[0] == fence[0]
                        and len(run) >= fence[1]
                        and not info.strip()
                    ):
                        fence = None
                prev_kind = "block"
                blank_run = 0
                # An empty line inside the fence must still advance
                # past its newline, or the scan revisits it forever.
                pos = line_end if line_end > pos else min(line_end + 1, length)
                continue
            depth, indent, content = _line_context(text[pos:line_end])
            if html_block is not None:
                mode, end_marker, html_depth, min_indent = html_block
                continues = depth >= html_depth and (
                    (not content and end_marker is not None)
                    or (
                        bool(content)
                        and (indent >= min_indent or depth > html_depth)
                    )
                )
                if continues:
                    if not content:
                        # Blank line inside a raw/pre block: carried,
                        # like a blank line inside indented code.
                        mask(pos, line_end)
                    elif not consume_html_line(pos, line_end, mode, end_marker):
                        html_block = None
                        html_in_tag = False
                        html_tag_quote = None
                        html_comment_start = None
                    prev_kind = "block"
                    prev_depth = depth
                    blank_run = 0
                    in_indented_code = False
                    pos = (
                        line_end if line_end > pos else min(line_end + 1, length)
                    )
                    continue
                # A blank line (blank-terminated forms), leaving the
                # blockquote, or dedenting out of the list item ends
                # the block; this line is ordinary Markdown again.
                html_block = None
                html_in_tag = False
                html_tag_quote = None
                html_comment_start = None
            if not content:
                blank_run += 1
                prev_kind = "blank"
                prev_depth = depth
                if blank_run >= 2 and not in_indented_code:
                    # Two blank lines end a list (CommonMark); they do
                    # not end an indented code block, which may carry
                    # blank lines and resume indented after them.
                    list_stacks.clear()
                pos = min(line_end + 1, length)
                continue
            blank_run = 0
            for deeper in [d for d in list_stacks if d > depth]:
                del list_stacks[deeper]
            stack = list_stacks.setdefault(depth, [])
            required = stack[-1][1] + 4 if stack else 4
            if indent >= required and prev_kind != "paragraph":
                # Indented code block. Checked before the fence opener:
                # an indented ``` after a blank line is code text, not
                # a fence that swallows the rest of the body.
                mask(pos, line_end)
                in_indented_code = True
                prev_kind = "block"
                prev_depth = depth
                pos = line_end
                continue
            in_indented_code = False
            if fence_match and not (
                fence_match.group(1).startswith("`")
                and "`" in fence_match.group(2)
            ):
                run = fence_match.group(1)
                fence = (run[0], len(run))
                mask(pos, line_end)
                prev_kind = "block"
                prev_depth = depth
                pos = line_end
                continue
            # HTML block opener: at the line start (up to three columns
            # of indent, or three past a list item's content indent), or
            # as a list item's first content. Checked before the line
            # classification so a block tag interrupting a paragraph is
            # not read as its continuation; a lone complete tag may not
            # interrupt one (CommonMark condition 7).
            marker = _LIST_MARKER_RE.match(content)
            indent_limit = (
                stack[-1][1] + 3 if stack and indent >= stack[-1][1] else 3
            )
            opener = (
                _html_block_opener(content) if indent <= indent_limit else None
            )
            min_indent = stack[-1][1] if stack and indent >= stack[-1][1] else 0
            marker_content_indent: int | None = None
            if opener is None and marker is not None and indent < required:
                following = marker.group(2)
                rest = content[marker.end() :]
                if rest.strip() and len(following.expandtabs(4)) < 5:
                    opener = _html_block_opener(rest)
                    if opener is not None:
                        marker_content_indent = (
                            indent
                            + len(marker.group(1))
                            + len(following.expandtabs(4))
                        )
                        min_indent = marker_content_indent
            if opener is not None:
                mode, end_marker, may_interrupt = opener
                paragraph_open = (
                    prev_kind == "paragraph"
                    and depth == prev_depth
                    and marker_content_indent is None
                    and not (stack and indent < stack[-1][1])
                )
                if may_interrupt or not paragraph_open:
                    if marker_content_indent is not None:
                        while stack and stack[-1][0] >= indent:
                            stack.pop()
                        stack.append((indent, marker_content_indent))
                    if consume_html_line(pos, line_end, mode, end_marker):
                        html_block = (mode, end_marker, depth, min_indent)
                    else:
                        html_in_tag = False
                        html_tag_quote = None
                        html_comment_start = None
                    prev_kind = "block"
                    prev_depth = depth
                    pos = line_end
                    continue
            # Classify what this line leaves open for the next one.
            marker = _LIST_MARKER_RE.match(content)
            if indent <= 3 and (
                _HEADING_LINE_RE.match(content)
                or _THEMATIC_LINE_RE.match(content)
                or content.startswith("<!--")
            ):
                while stack and indent < stack[-1][1]:
                    stack.pop()
                prev_kind = "block"
            elif prev_kind == "paragraph" and _SETEXT_LINE_RE.match(content):
                prev_kind = "block"
            elif marker is not None and indent < required:
                while stack and stack[-1][0] >= indent:
                    stack.pop()
                marker_width = len(marker.group(1))
                following = marker.group(2)
                rest = content[marker.end() :]
                if not rest.strip() or len(following.expandtabs(4)) >= 5:
                    # Five-plus spaces after the marker (or an empty
                    # item) put the content one column past it, so the
                    # rest of the line is indented code inside the item
                    # (``-     [x](missing.md)``), not item text.
                    content_indent = indent + marker_width + 1
                else:
                    content_indent = (
                        indent + marker_width + len(following.expandtabs(4))
                    )
                stack.append((indent, content_indent))
                if rest.strip() and len(following.expandtabs(4)) >= 5:
                    mask(pos, line_end)
                    in_indented_code = True
                    prev_kind = "block"
                    pos = line_end
                    continue
                prev_kind = "paragraph"
            else:
                if prev_kind != "paragraph":
                    # A dedented paragraph after a blank line is outside
                    # the list items it no longer reaches into; a lazy
                    # continuation line (previous line still a paragraph)
                    # leaves the stack alone.
                    while stack and indent < stack[-1][1]:
                        stack.pop()
                prev_kind = "paragraph"
            prev_depth = depth
        token = _NON_CONTENT_TOKEN_RE.search(text, pos)
        if token is None:
            break
        if token.group() == "\n":
            pos = token.end()
            continue
        if _is_escaped(text, token.start()):
            pos = token.end()
            continue
        if token.group() == "<!--":
            end = text.find("-->", token.end())
            end = length if end == -1 else end + 3
            mask(token.start(), end)
            pos = end
            continue
        # Backtick run: a code span only if an exact-length partner exists
        # before the paragraph/fence boundary; otherwise literal text.
        run_len = token.end() - token.start()
        partners = runs.get(run_len, [])
        idx = bisect.bisect_left(partners, token.end())
        if idx >= len(partners):
            pos = token.end()
            continue
        close = partners[idx]
        bound_idx = bisect.bisect_left(boundaries, token.end())
        if bound_idx < len(boundaries) and boundaries[bound_idx] < close:
            pos = token.end()
            continue
        mask(token.start(), close + run_len)
        pos = close + run_len
    return "".join(chars)


#: Backslash escape of an ASCII punctuation character (CommonMark).
_ESCAPED_PUNCT_RE = re.compile(r"\\([!\"#$%&'()*+,\-./:;<=>?@\[\\\]^_`{|}~])")
_ASCII_PUNCT = "!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~"

#: A CommonMark entity / numeric character reference: ``&name;`` with a
#: valid HTML5 name, ``&#123;`` (1-7 digits), or ``&#x1F600;`` (1-6 hex
#: digits) — the trailing semicolon is required, unlike HTML5 attribute
#: values, so ``&copy`` and ``&amp.md`` are literal text.
_ENTITY_REF_RE = re.compile(
    r"&(?:#([0-9]{1,7})|#[xX]([0-9a-fA-F]{1,6})|([A-Za-z][A-Za-z0-9]{1,31}));"
)


def _decode_link_destination(raw: str) -> str:
    """Destination text with backslash escapes and entities resolved.

    CommonMark parses both in a link destination: ``b\\(1\\).md`` and
    ``b&#40;1&#41;.md`` both name ``b(1).md``, and ``b&amp;c.md`` names
    ``b&c.md`` — the spelling generators emit for a file whose name
    contains ``&``. Extraction resolved only the backslash form, so an
    entity-spelled destination was looked up literally: dead in the
    graph, a false W001, and no orphan coverage (W002) from an
    ``index.md`` entry written that way, while a raw-HTML anchor's
    ``href="b&amp;c.md"`` already decoded. The two forms resolve in one
    left-to-right pass, so an escaped ampersand stays literal
    (``\\&amp;c.md`` names ``&amp;c.md``, never ``&c.md``) and a decoded
    character is never re-scanned (``&amp;amp;`` names ``&amp;``).
    Unknown names and semicolon-less forms stay literal; an invalid
    numeric code point (zero, a surrogate, past U+10FFFF) becomes
    U+FFFD, as CommonMark renders it. Percent-escapes are untouched
    here — resolution decodes those later, so ``%26amp%3B`` still names
    a file literally called ``&amp;``. Every step consumes input, so
    entity soup stays linear (QA H3 posture).
    """
    if "\\" not in raw and "&" not in raw:
        return raw
    out: list[str] = []
    pos = 0
    length = len(raw)
    while pos < length:
        char = raw[pos]
        if char == "\\" and pos + 1 < length and raw[pos + 1] in _ASCII_PUNCT:
            out.append(raw[pos + 1])
            pos += 2
            continue
        if char == "&":
            match = _ENTITY_REF_RE.match(raw, pos)
            if match is not None:
                decimal, hexadecimal, name = match.groups()
                if name is not None:
                    decoded = _HTML5_ENTITIES.get(name + ";")
                    if decoded is not None:
                        out.append(decoded)
                        pos = match.end()
                        continue
                else:
                    codepoint = (
                        int(decimal) if decimal else int(hexadecimal, 16)
                    )
                    if (
                        codepoint == 0
                        or codepoint > 0x10FFFF
                        or 0xD800 <= codepoint <= 0xDFFF
                    ):
                        out.append("\ufffd")
                    else:
                        out.append(chr(codepoint))
                    pos = match.end()
                    continue
        out.append(char)
        pos += 1
    return "".join(out)


def _normalize_label(label: str) -> str:
    """CommonMark reference-label matching: case-folded, whitespace-folded.

    Backslash escapes are resolved first, so a label written ``[a\\]b]``
    matches the same label however its brackets are spelled.
    """
    unescaped = _ESCAPED_PUNCT_RE.sub(r"\1", _unmask_escaped(label or ""))
    return " ".join(unescaped.split()).casefold()


def _definition_interruptions(
    text: str, matches: list[re.Match[str]]
) -> list[bool]:
    """Per match in *matches*: True when it interrupts an open paragraph.

    A link reference definition cannot interrupt a paragraph (CommonMark):
    ``Foo`` / ``[bar]: b.md`` is one paragraph of literal text, not a
    definition — but extraction registered it anyway, so the phantom
    definition produced a graph edge, a false W001 for a dead target, and
    orphan coverage (W002) from an ``index.md`` entry whose definition
    sat directly under a prose line with no blank line between. A
    definition may still directly follow a heading, a thematic break, a
    setext heading, another definition, or a blank line, and one that is
    a list item's or a fresh blockquote's first content starts a new
    container, so it registers even under a paragraph — while the same
    line inside the paragraph's own blockquote or list item, or as its
    lazy continuation (``> Foo`` / ``[bar]: b.md``), does not. An
    ordered list interrupting a paragraph must start at 1, so
    ``Foo`` / ``2. [bar]: b.md`` stays paragraph text too.

    One forward pass over the lines, classifying what each leaves open
    (the masked text has code/HTML-block lines blanked, so they read as
    the block boundaries they are); definition spans are skipped whole,
    so a wrapped label/destination/title is never re-read as prose.
    That keeps definition soup linear (QA H3 posture).
    """
    by_start = {match.start(): index for index, match in enumerate(matches)}
    interrupts = [False] * len(matches)
    para_depth: int | None = None  # blockquote depth of the open paragraph
    para_in_list = False
    skip_until = -1
    offset = 0
    for line in text.split("\n"):
        start = offset
        offset += len(line) + 1
        if start < skip_until:
            continue
        index = by_start.get(start)
        if index is not None:
            match = matches[index]
            label = _normalize_label(match.group(2))
            prefix = match.group(1)
            def_depth = prefix.count(">")
            markers = prefix.replace(">", " ").split()
            in_blockquote = def_depth > 0
            if not label:
                # ``[ ]: b.md`` is paragraph text, not a definition.
                if para_depth is None:
                    para_depth = def_depth
                skip_until = match.end()
                continue
            if label.startswith("^"):
                # Footnote definitions never register here; the line is
                # block-like, so it does not leave a paragraph open for
                # a definition after it.
                para_depth = None
                para_in_list = False
                skip_until = match.end()
                continue
            if match.group(3) and not in_blockquote:
                # Destination inside a blockquote starting on the next
                # line: no definition at this level (see caller), and
                # the label line itself is paragraph text; the quoted
                # line is classified on its own next pass.
                if para_depth is None:
                    para_depth = def_depth
                continue
            if para_depth is not None:
                if markers:
                    last = markers[-1]
                    ordered = last[0].isdigit()
                    interrupts[index] = (
                        ordered
                        and int(last[:-1]) != 1
                        and not para_in_list
                        and def_depth <= para_depth
                    )
                elif def_depth > para_depth:
                    interrupts[index] = False  # a fresh blockquote
                else:
                    interrupts[index] = True
            if interrupts[index]:
                # Literal paragraph text: the paragraph stays open, so
                # a definition-shaped line right after it is literal
                # too, and a later valid definition of the same label
                # is the one that registers.
                skip_until = match.end()
            else:
                para_depth = None
                para_in_list = False
                skip_until = match.end()
                if match.group(5) and not in_blockquote:
                    # The ``> "title"`` line is a blockquote, not the
                    # title (see caller): let it classify on its own.
                    newline = text.find("\n", match.end(4))
                    if newline != -1:
                        skip_until = newline
            continue
        depth, indent, content = _line_context(line)
        if not content:
            para_depth = None
            para_in_list = False
            continue
        if indent <= 3 and (
            _HEADING_LINE_RE.match(content)
            or _THEMATIC_LINE_RE.match(content)
            or (para_depth is not None and _SETEXT_LINE_RE.match(content))
        ):
            para_depth = None
            para_in_list = False
            continue
        marker = _LIST_MARKER_RE.match(content) if indent < 4 else None
        if marker is not None:
            rest = content[marker.end() :]
            if not rest.strip():
                # An empty list item cannot interrupt a paragraph; with
                # none open it leaves nothing open either.
                continue
            if _HEADING_LINE_RE.match(rest) or _THEMATIC_LINE_RE.match(rest):
                para_depth = None
                para_in_list = False
            else:
                para_depth = depth
                para_in_list = True
            continue
        if para_depth is None or depth > para_depth:
            para_depth = depth
            para_in_list = False
        # Same depth is the paragraph's next line; shallower is its
        # lazy continuation — either way it stays open as it was.
    return interrupts


def _reference_definitions(
    text: str,
) -> tuple[dict[str, str], list[tuple[int, int]]]:
    """Definitions in *text* plus their spans (so usages never match inside
    a definition line itself — an unused definition is not a link).

    A definition-shaped line that interrupts an open paragraph is
    literal text, not a definition (see :func:`_definition_interruptions`):
    it registers nothing and gets no span, so a ``[label]`` inside it is
    an ordinary shortcut usage if a real definition exists elsewhere.
    """
    definitions: dict[str, str] = {}
    spans: list[tuple[int, int]] = []
    matches = list(_REF_DEF_RE.finditer(text))
    interrupts = _definition_interruptions(text, matches)
    for match, interrupting in zip(matches, interrupts, strict=True):
        if interrupting:
            continue
        label = _normalize_label(match.group(2))
        if not label or label.startswith("^"):
            continue
        in_blockquote = ">" in match.group(1)
        if match.group(3) and not in_blockquote:
            # ``[label]:`` then ``> target.md``: the destination sits in a
            # blockquote that starts on the next line, so no definition
            # exists at this level and the label stays literal text.
            continue
        span = match.span()
        if match.group(5) and not in_blockquote:
            # The definition itself is real, but a ``> "title"`` line after
            # it is a blockquote, not its title: end the span at the
            # destination line so usages quoted there still count.
            newline = text.find("\n", match.end(4))
            if newline != -1:
                span = (span[0], newline)
        spans.append(span)
        if label in definitions:
            continue  # first definition wins (CommonMark)
        target = match.group(4).strip()
        if target.startswith("<") and target.endswith(">") and len(target) >= 2:
            target = target[1:-1].strip()
        if target:
            # Backslash escapes and entity references in a destination
            # name the character they spell (``b\(1\).md`` and
            # ``b&#40;1&#41;.md`` are both the file ``b(1).md``), exactly
            # as in an inline destination — see
            # :func:`_decode_link_destination`.
            definitions[label] = _decode_link_destination(
                _unmask_escaped(target)
            )
    return definitions, spans


def link_reference_definitions(body: str) -> dict[str, str]:
    """Map normalized reference labels to targets defined in *body*.

    The first definition of a label wins (CommonMark); later duplicates are
    ignored. Footnote definitions (``[^label]: ...``) never count, a
    definition inside fenced, indented, or inline code, an HTML
    comment, or an HTML block defines nothing, and neither does a
    definition-shaped line interrupting an open paragraph (``Foo`` /
    ``[bar]: b.md`` is literal text) — though one directly after a
    heading, thematic break, setext heading, another definition, or a
    blank line, or as a fresh blockquote's/list item's first content,
    registers as usual. Bodies longer than 1 MiB are truncated before scanning
    (QA H3).
    """
    text = _mask_escaped_punctuation(
        mask_code_and_comments((body or "")[:_MAX_LINK_SCAN_LEN])
    )
    definitions, _ = _reference_definitions(text)
    return definitions


#: Opening of a raw-HTML anchor tag. Markdown bodies routinely carry raw
#: HTML links — a centered nav, a badge row, a table cell that needs
#: attributes — and ``<a href="other.md">`` is exactly as much a link as
#: ``[text](other.md)``: every renderer makes it clickable. Extraction
#: only knew the Markdown forms, so a bundle linked that way had no graph
#: edges, its dead HTML links never raised W001, and an ``index.md`` entry
#: written as an anchor conferred no orphan coverage (W002).
_A_TAG_RE = re.compile(r"<a(?=[\s/>])", re.IGNORECASE)


def _html_link_targets(text: str) -> list[tuple[int, str]]:
    """``(offset, target)`` for every raw-HTML ``<a href=...>`` in *text*.

    Attributes are parsed, not regex-guessed: double-quoted, single-quoted,
    and unquoted values, attributes in any order, whitespace around ``=``,
    and a ``>`` or ``href=`` inside another attribute's quoted value can
    neither end the tag early nor pose as the href. Tag and attribute
    names are case-insensitive; a duplicate ``href`` keeps the first
    value (HTML rule); character references in the value are decoded the
    way a browser resolves them (``href="a&amp;b.md"`` names ``a&b.md``).
    An anchor with no ``href`` (a named anchor), an ``<img src>`` (an
    image, like ``![alt](src)``), and an unterminated tag are not links.
    The scan is a single pass — each tag region is walked once and
    ``<a``-shaped text inside a quoted attribute value is never
    re-scanned — so adversarial tag soup stays linear (QA H3 posture).
    """
    found: list[tuple[int, str]] = []
    cursor = 0
    length = len(text)
    for match in _A_TAG_RE.finditer(text):
        if match.start() < cursor:
            continue  # inside a tag already walked
        if _is_escaped(text, match.start()):
            continue  # ``\<a href=...>`` is literal text, not a tag
        pos = match.end()
        href: str | None = None
        closed = False
        while pos < length:
            while pos < length and (text[pos].isspace() or text[pos] == "/"):
                pos += 1
            if pos >= length:
                break
            if text[pos] == ">":
                closed = True
                pos += 1
                break
            if text[pos] == "<":
                break  # malformed: a new tag starts here, this one never did
            name_start = pos
            while pos < length and not text[pos].isspace() and text[pos] not in "=/>":
                pos += 1
            name = text[name_start:pos].lower()
            if not name:
                pos += 1  # stray character (e.g. ``=``): never spin
                continue
            while pos < length and text[pos].isspace():
                pos += 1
            value: str | None = None
            if pos < length and text[pos] == "=":
                pos += 1
                while pos < length and text[pos].isspace():
                    pos += 1
                if pos < length and text[pos] in "\"'":
                    quote = text[pos]
                    end = text.find(quote, pos + 1)
                    if end == -1:
                        pos = length
                        break
                    value = text[pos + 1 : end]
                    pos = end + 1
                else:
                    value_start = pos
                    while pos < length and not text[pos].isspace() and text[pos] != ">":
                        pos += 1
                    value = text[value_start:pos]
            if name == "href" and href is None and value is not None:
                href = value
        cursor = max(cursor, pos)
        if closed and href is not None:
            target = _unmask_escaped(_html_unescape(href).strip())
            if target:
                found.append((match.start(), target))
    return found


def _inline_target(content: str) -> str:
    """Bare target from raw inline-link paren content (title stripped)."""
    # Strip an optional trailing CommonMark title: `[t](b.md "The B")`,
    # `[t](b.md (The B))` — but never a balanced pair that is part of the
    # destination itself (`[t](b(1).md)` has no whitespace before its `(`).
    title_match = _TITLE_SUFFIX_RE.search(content)
    if title_match:
        content = content[: title_match.start()]
    # Angle-wrapped targets: `[t](<my doc.md>)` (QA L4).
    content = content.strip()
    if content.startswith("<") and content.endswith(">") and len(content) >= 2:
        content = content[1:-1].strip()
    # Backslash escapes and entity references in a destination name the
    # character they spell: `[t](b\(1\).md)`, `[t](b&#40;1&#41;.md)`, and
    # `[t](b&amp;c.md)` name `b(1).md`, `b(1).md`, and `b&c.md`. Only
    # ASCII punctuation escapes resolve (CommonMark), so a Windows-style
    # `dir\file.md` keeps its backslash. Decoding runs after the title
    # strip above, so an entity-spelled quote (`b&#34;c.md`) is filename
    # text, never a title opener.
    return _decode_link_destination(_unmask_escaped(content))


def extract_link_targets_with_offsets(
    body: str, definitions: dict[str, str] | None = None
) -> list[tuple[int, str]]:
    """Return ``(offset, raw target)`` for every link in markdown *body*.

    Document order, one entry per occurrence (a target linked twice
    appears twice, at each offset) — the validator's index-coverage scan
    needs the offsets to tell a list entry (``* [Title](path)``, however
    the link wraps onto following lines) from a prose mention of the
    same target earlier in the file. :func:`extract_link_targets` is
    the de-duplicated, targets-only form.

    This is the single shared link-extraction implementation, also used by the
    validator (which must not define its own link regex). Supports CommonMark
    inline links (bare targets, spaces allowed, QA L4, balanced parentheses
    in the destination — ``b(1).md`` — and backslash-escaped punctuation
    and entity/numeric character references resolved to the character
    they spell, in inline and reference-definition destinations alike —
    ``b&amp;c.md`` names ``b&c.md``; ``<angle-wrapped>`` targets, which
    may contain parentheses outright; an optional ``"title"``/``'title'``/
    ``(title)`` suffix, stripped — whitespace with up to one line ending
    may surround the destination and title (a formatter-wrapped link),
    and a title may itself span lines or carry its delimiter
    backslash-escaped, never across a blank line; link text may carry
    balanced bracket
    pairs and a badge image — ``[![alt](img.png)](target)`` extracts
    ``target``, never the image — while a link inside link text keeps
    CommonMark's inner precedence) and
    reference-style links — full ``[text][label]`` (badge text included),
    collapsed ``[label][]``,
    and shortcut ``[label]`` — resolved through the body's
    ``[label]: target`` definitions (a label may wrap across a line
    break, as hard-wrapped documents spell it, in the usage and in the
    definition alike — but never across a blank line; label matching is
    case- and whitespace-insensitive, the break folding to one space;
    the first definition wins; a definition inside a
    blockquote or list item (``> [label]: target``) registers
    document-wide, destination/title continuation lines included, while
    a definition-shaped line interrupting an open paragraph is literal
    text and registers nothing; an
    unused definition or an undefined label is literal text, not a
    link; reference images and
    footnote definitions never count), and raw-HTML anchors
    (``<a href="target">``, any attribute order/quoting, character
    references decoded; ``<img src>`` and href-less anchors never count)
    — merged with the Markdown forms in document order. Link-shaped text
    inside fenced or indented code, inline code spans, HTML
    comments, or a CommonMark HTML block (a ``<div>`` layout block, a
    ``<pre>`` example, a ``<script>`` string) is not a link and is masked
    before scanning (see :func:`mask_code_and_comments`) — a raw-HTML
    anchor inside such a block still counts, as it renders, and Markdown
    after the block's blank line counts again — and
    neither is a backslash-escaped opener (``\\[text](target)``,
    ``\\[text][label]``, ``\\<a href="target">`` render as literal text);
    an escaped image marker (``\\![alt](target)``) is a link, and an escaped
    ``\\]`` inside a label does not terminate it.
    *definitions*
    supplies labels defined outside *body*, and definitions found in
    *body* itself fill in any label it does not already carry. Bodies
    longer than 1 MiB are truncated before scanning (DoS guard, QA H3).
    """
    text = _mask_escaped_punctuation(
        mask_code_and_comments((body or "")[:_MAX_LINK_SCAN_LEN])
    )
    own, def_spans = _reference_definitions(text)
    merged = dict(definitions or {})
    for label, target in own.items():
        merged.setdefault(label, target)

    # (offset, target) pairs from every link form, merged in document
    # order at the end so Markdown and raw-HTML links interleave the way
    # a reader meets them.
    found: list[tuple[int, str]] = []

    def add(offset: int, content: str) -> None:
        if content:
            found.append((offset, content))

    if not merged:
        # No reference definitions anywhere: the original inline-only scan.
        for match in _LINK_RE.finditer(text):
            if _is_escaped(text, match.start()):
                continue  # ``\[text](target)`` is literal text
            if _is_image_marker(text, match.start()):
                continue  # ``![alt](src)`` is an image; ``\![alt]`` is a link
            add(match.start(), _inline_target(match.group(2)))
    else:
        def_starts = [start for start, _ in def_spans]

        def in_definition(offset: int) -> bool:
            # Inside a definition line is not a usage (bisect: spans are
            # sorted and disjoint, so this stays linear on
            # definition-heavy bodies).
            idx = bisect.bisect_right(def_starts, offset) - 1
            return idx >= 0 and offset < def_spans[idx][1]

        for match in _LINK_OR_REF_RE.finditer(text):
            if in_definition(match.start()):
                continue
            if text[match.start()] == "!":
                # Image form. A live marker is an image, consumed so its
                # label cannot match as a shortcut reference on the next
                # scan position; an escaped marker (``\![alt](target)``,
                # ``\![alt][label]``, ``\![label]``) is a link.
                if not _is_escaped(text, match.start()):
                    continue
                if match.group(2) is not None:
                    add(match.start(), _inline_target(match.group(2)))
                else:
                    label = _normalize_label(
                        match.group(3) or match.group(1) or ""
                    )
                    if label in merged:
                        add(match.start(), merged[label])
                continue
            if _is_escaped(text, match.start()):
                continue  # escaped opener (masking normally prevents this)
            if _is_image_marker(text, match.start()):
                continue  # image with a label the image form could not span
            if match.group(5) is not None:
                add(match.start(), _inline_target(match.group(5)))
            elif match.group(6) is not None:
                # Full `[text][label]`; collapsed `[label][]` reuses text.
                label = _normalize_label(match.group(7) or match.group(6))
                if label in merged:
                    add(match.start(), merged[label])
            elif match.group(8) is not None:
                label = _normalize_label(match.group(8))
                if label in merged:
                    add(match.start(), merged[label])
        found.extend(
            (offset, target)
            for offset, target in _html_link_targets(text)
            if not in_definition(offset)
        )
        return sorted(found, key=lambda pair: pair[0])

    found.extend(_html_link_targets(text))
    return sorted(found, key=lambda pair: pair[0])


def _ordered_unique(found: list[tuple[int, str]]) -> list[str]:
    """Targets in document order, de-duplicated by first occurrence."""
    seen: list[str] = []
    seen_set: set[str] = set()
    for _offset, target in sorted(found, key=lambda pair: pair[0]):
        if target not in seen_set:
            seen_set.add(target)
            seen.append(target)
    return seen


def extract_link_targets(
    body: str, definitions: dict[str, str] | None = None
) -> list[str]:
    """Return raw link targets from markdown *body*, in order, de-duplicated.

    See :func:`extract_link_targets_with_offsets` for the full grammar;
    this is its targets-only form.
    """
    return _ordered_unique(
        extract_link_targets_with_offsets(body, definitions)
    )


def _strip_fragment_query(target: str) -> str:
    return target.split("#", 1)[0].split("?", 1)[0].strip()


def decode_link_target(target: str) -> str:
    """Percent-decode a link target's path part (``my%20doc.md`` → ``my doc.md``).

    A Markdown link destination is a URL, so a file whose name contains a
    space, a non-ASCII letter, or another reserved character is linked in
    percent-encoded form — that is the only spelling plain (non-angle)
    destinations allow, and the one GitHub and every editor generate.
    Resolution used to look for a file literally named ``my%20doc.md``, so
    such links were dead in the graph, raised W001, and an ``index.md``
    entry written that way conferred no orphan coverage (W002) — while the
    angle-wrapped spelling ``<my doc.md>`` worked. Decoding happens *after*
    fragment/query stripping, so an encoded ``%23``/``%3F`` stays part of
    the filename, and it is plain :func:`urllib.parse.unquote`, never
    ``unquote_plus``: ``+`` in a path is a literal plus, not a space.
    Invalid escapes (``100%.md``) and invalid UTF-8 sequences pass through
    without raising — they simply resolve dead, like any other missing
    file. Callers must still containment-check the decoded path: an encoded
    ``%2e%2e%2f`` is a real ``../`` once decoded.
    """
    return unquote(target)


def primary_section_id(
    concept_ids: set[str],
    doc_id: str,
    gen_at: Callable[[str], str] | None = None,
) -> str | None:
    """Return the primary concept id for a whole-document link target.

    When a markdown link points at a document (``other.md``) that was split
    into per-section concepts (``other/<section>``), the edge targets the
    document's primary concept: the section whose slug matches the file stem,
    else the earliest-generated section, else the first id alphabetically.
    ``gen_at`` maps a concept id to its ``generated.at`` timestamp string
    (missing/unknown sorts first — same as an empty timestamp).
    Returns ``None`` when no concept belongs to that document.
    """
    prefix = doc_id + "/"
    cands = [i for i in concept_ids if i.startswith(prefix)]
    if not cands:
        return None
    stem = doc_id.rsplit("/", 1)[-1]
    for i in cands:
        if i.rsplit("/", 1)[-1] == stem:
            return i
    key = (lambda i: (gen_at(i), i)) if gen_at is not None else (lambda i: ("", i))
    return sorted(cands, key=key)[0]


def _resolve_id_target(concept_id: str, raw: str) -> str | None:
    """Resolve a raw markdown link target to a concept id, or ``None``.

    Id-space twin of the file-path resolution in :func:`resolve_link`:
    external URIs (any scheme) and pure ``#fragment`` links are not concept
    links; ``/a/b`` is bundle-absolute; anything else resolves relative to
    the linking concept's directory; a trailing ``.md`` suffix, query strings
    and fragments are stripped; ``.``/``..`` segments collapse (never above
    the bundle root).
    """
    raw = (raw or "").strip().strip("<>")
    if not raw or raw.startswith("#"):
        return None
    if _EXTERNAL_RE.match(raw):
        return None  # external resource — not a concept link
    target = decode_link_target(re.split(r"[#?]", raw, maxsplit=1)[0].strip())
    if not target:
        return None
    if target.startswith("/"):
        target = target[1:]
    else:
        base = concept_id.rpartition("/")[0]
        target = f"{base}/{target}" if base else target
    parts: list[str] = []
    for part in target.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if parts:
                parts.pop()
            continue
        parts.append(part)
    target = "/".join(parts)
    if target.lower().endswith(".md"):
        target = target[: -len(".md")]
    return target or None


def _section_concept_fallback(
    root: Path,
    source_path: Path,
    clean: str,
    concept_ids: set[str],
    gen_at: Callable[[str], str] | None,
) -> str | None:
    """Walk-up + primary-section resolution for section-concept links.

    The link is written relative to the source *document*, but the linking
    concept may be a section of that document (id like ``doc/section``), so
    a miss at the concept's own level is retried at each ancestor level.
    When the target names a whole document split into per-section concepts,
    the target document's primary section concept id is returned.
    Returns ``None`` when nothing resolves.
    """
    try:
        rel = source_path.resolve().relative_to(root.resolve())
    except (OSError, ValueError):
        return None
    source_id = rel.with_suffix("").as_posix() if rel.suffix.lower() == ".md" else rel.as_posix()
    target = _resolve_id_target(source_id, clean)
    if not target or target == source_id:
        return None
    if target in concept_ids:
        return target
    base = source_id
    while "/" in base:
        base = base.rpartition("/")[0]
        cand = _resolve_id_target(base, clean)
        if not cand or cand == source_id:
            continue
        if cand in concept_ids:
            return cand
        primary = primary_section_id(concept_ids, cand, gen_at)
        if primary and primary != source_id:
            return primary
    return None


def resolve_link(
    root: Path,
    source_path: Path,
    target: str,
    *,
    concept_ids: set[str] | None = None,
    gen_at: Callable[[str], str] | None = None,
) -> tuple[str, str | None]:
    """Resolve a raw markdown link *target* against the bundle.

    Returns ``(kind, concept_id)`` where *kind* is one of:

    - ``"external"`` — URI scheme, protocol-relative ``//host`` (QA L6), or
      pure fragment; not bundle content.
    - ``"ok"`` — resolves to a concept document; *concept_id* is its id.
    - ``"dir"`` — resolves to a directory (index directory entry).
    - ``"asset"`` — resolves to an existing non-markdown file (QA M14); not
      dead, but not a concept either (no graph edge, no dead-link entry).
    - ``"reserved"`` — resolves to a reserved bundle file (``index.md`` /
      ``log.md``, any casing); not a concept, never reported dead (QA L9).
    - ``"dead"`` — resolves to nothing in the bundle. Null bytes (QA H14) and
      filesystem errors (QA L7) also resolve here instead of raising.

    When *concept_ids* is given (the bundle's concept id set) and the
    file-path resolution misses *inside* the bundle, the section-concept
    fallback runs: links written in a per-section concept are retried
    relative to the source document, and a target naming a whole document
    split into per-section concepts resolves to its primary section
    (:func:`primary_section_id`). Targets escaping the bundle root stay
    dead — the fallback never runs for them.
    """
    clean = _strip_fragment_query(target)
    # QA L6: protocol-relative links are external, matching the validator.
    if not clean or clean.startswith("#") or clean.startswith("//") or _EXTERNAL_RE.match(clean):
        return "external", None
    # Percent-encoded destinations name the decoded file (see
    # decode_link_target); the containment check below runs on the decoded
    # path, so an encoded traversal (%2e%2e%2f) is dead, never an escape.
    clean = decode_link_target(clean)
    base = root / clean.lstrip("/") if clean.startswith("/") else source_path.parent / clean
    # Security (audit-3 finding 1): links may walk up out of the bundle
    # (e.g. ``[x](../../evil.md)``). Resolve and contain: anything outside
    # the bundle root is dead, never a ValueError crash (DoS) and never an
    # existence oracle for host files.
    try:
        resolved_base = base.resolve()
    except (OSError, ValueError):
        # QA H14: null bytes raise ValueError ("embedded null byte").
        return "dead", None
    try:
        resolved_base.relative_to(root)
    except ValueError:
        return "dead", None
    # QA L9: reserved bundle files are never concepts, but linking them is
    # not a dead link.
    if resolved_base.name.lower() in RESERVED_FILES:
        return "reserved", None
    candidates = [resolved_base, resolved_base.parent / (resolved_base.name + ".md")]
    try:
        for candidate in candidates:
            if candidate.is_file():
                if candidate.suffix.lower() == ".md":
                    rel = candidate.relative_to(root)
                    return "ok", rel.with_suffix("").as_posix()
                # QA M14: an existing non-markdown file is an asset, not dead.
                return "asset", None
            if candidate.is_dir():
                return "dir", None
        if resolved_base.is_dir():
            return "dir", None
    except (OSError, ValueError):
        # QA L7: over-long targets raise OSError (ENAMETOOLONG) from is_file().
        return "dead", None
    if concept_ids is not None:
        fallback = _section_concept_fallback(root, source_path, clean, concept_ids, gen_at)
        if fallback is not None:
            return "ok", fallback
    return "dead", None


def _node_for(bundle: Bundle, concept_id: str, sindex=None, at=None) -> dict:
    concept = bundle.get(concept_id)
    fm = concept.frontmatter if concept else {}
    title = fm.get("title") or concept_id
    node = {"id": concept_id, "type": str(fm.get("type") or ""), "title": str(title)}
    # Temporal status at *at* (``now`` when the caller passes an index built
    # for the current instant): graph nodes carry the same status the
    # ``search`` / ``list`` / ``read`` surfaces show, so a superseded concept
    # does not read as live knowledge in the graph either. Without an index
    # (direct callers) the node is plain ``current``.
    if sindex is not None and concept is not None and at is not None:
        status = sindex.status(concept, at)
        node["temporal_status"] = status.name
        node["superseded_by"] = status.superseded_by
    else:
        node["temporal_status"] = "current"
        node["superseded_by"] = None
    return node


def _gen_at_of(frontmatter: dict | None) -> str:
    """Extract the ``generated.at`` timestamp string from frontmatter."""
    fm = frontmatter or {}
    return str((fm.get("generated") or {}).get("at") or "")


def build_graph(bundle: Bundle, as_of=None) -> dict:
    """Build the concept link graph.

    Returns ``{"nodes": [...], "edges": [...], "dead_links": [...]}`` where
    nodes carry ``id``/``type``/``title`` plus ``temporal_status`` (``current`` /
    ``superseded`` / ``expired`` / ``not_yet_valid``, evaluated at ``as_of``
    when given, else now) and
    ``superseded_by`` (the head of the supersession chain, else ``None``),
    edges are ``{"from", "to"}`` dicts,
    and dead links are ``{"source", "target"}`` dicts (raw target text).
    Asset and reserved-file links are skipped silently: they are neither
    edges nor dead links.

    Links written in per-section concepts resolve relative to the source
    document (section-concept fallback): a target naming a whole document
    split into sections links to that document's primary section concept.
    """
    from okfsmith.core.temporal import SupersessionIndex, utcnow

    concepts = list(bundle.iter_concepts())
    sindex = SupersessionIndex.from_bundle(bundle)
    now = as_of if as_of is not None else utcnow()
    nodes = {c.id: _node_for(bundle, c.id, sindex, now) for c in concepts}
    concept_ids = set(nodes)
    by_id = {c.id: c for c in concepts}

    def _gen_at(cid: str) -> str:
        return _gen_at_of(by_id[cid].frontmatter)

    edges: list[dict] = []
    dead_links: list[dict] = []
    seen_edges: set[tuple[str, str]] = set()
    for concept in concepts:
        for target in extract_link_targets(concept.body):
            kind, concept_id = resolve_link(
                bundle.root, concept.path, target, concept_ids=concept_ids, gen_at=_gen_at
            )
            if kind in ("external", "dir", "asset", "reserved"):
                continue
            if kind == "ok" and concept_id in nodes:
                key = (concept.id, concept_id)
                if key not in seen_edges:
                    seen_edges.add(key)
                    edges.append({"from": concept.id, "to": concept_id})
            else:
                dead_links.append({"source": concept.id, "target": target})
    return {"nodes": list(nodes.values()), "edges": edges, "dead_links": dead_links}


def orphans(bundle: Bundle) -> list[str]:
    """Concept ids not reachable from any ``index.md`` link entry.

    Whole-document link entries resolve through the same section-concept
    fallback as :func:`build_graph`: an entry naming a document split into
    per-section concepts reaches that document's primary section.
    """
    concepts = list(bundle.iter_concepts())
    concept_ids = {c.id for c in concepts}
    by_id = {c.id: c for c in concepts}

    def _gen_at(cid: str) -> str:
        return _gen_at_of(by_id[cid].frontmatter)

    indexed: set[str] = set()
    for index_path in sorted(bundle.root.rglob("index.md")):
        try:
            text = index_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            # QA L8: a non-UTF-8 nested index.md must not crash the graph.
            continue
        for target in extract_link_targets(text):
            kind, concept_id = resolve_link(
                bundle.root, index_path, target, concept_ids=concept_ids, gen_at=_gen_at
            )
            if kind == "ok" and concept_id:
                indexed.add(concept_id)
            elif kind == "dir":
                # A directory entry reaches every concept beneath it.
                clean = decode_link_target(_strip_fragment_query(target)).lstrip("/")
                try:
                    prefix = (index_path.parent / clean).resolve().relative_to(
                        bundle.root
                    ).as_posix()
                except (ValueError, OSError):
                    continue
                for concept in bundle.iter_concepts():
                    if concept.id == prefix or concept.id.startswith(prefix + "/"):
                        indexed.add(concept.id)
    return sorted(c.id for c in bundle.iter_concepts() if c.id not in indexed)


def _node_id(concept_id: str) -> str:
    """Collision-free Mermaid node id for a concept id (QA M15).

    The mapping is injective: ``_`` is doubled first, then every remaining
    disallowed character becomes ``_u<codepoint>_``, so distinct concept ids
    (e.g. ``x/y`` vs ``x-y``, previously both ``x_y``) can never collide. The
    ``n_`` prefix keeps ids valid even when they start with a digit.
    """
    escaped = concept_id.replace("_", "__")
    escaped = re.sub(r"[^A-Za-z0-9_]", lambda m: f"_u{ord(m.group(0)):04x}_", escaped)
    return f"n_{escaped}" if escaped else "n_empty"


def temporal_mark(node: dict) -> str | None:
    """Short temporal marker for a graph node, or ``None`` when current.

    Nodes built by :func:`build_graph` carry ``temporal_status`` /
    ``superseded_by``; hand-built node dicts (tests, older callers) without
    those keys are treated as current, so their output is unchanged.
    """
    status = node.get("temporal_status") or "current"
    if status == "current":
        return None
    if status == "superseded":
        head = node.get("superseded_by")
        return f"superseded by {head}" if head else "superseded"
    if status == "expired":
        return "expired"
    if status == "not_yet_valid":
        return "not yet valid"
    return status


def mermaid_flowchart(graph: dict) -> str:
    """Render the graph as a Mermaid ``flowchart``.

    Dead links are included as ``%%`` comments (QA L2) so no information from
    ``graph --format text`` is lost in the mermaid rendering.
    """
    lines = ["flowchart LR"]
    for node in graph["nodes"]:
        label = f'{node["id"]} — {node["title"]}'.replace('"', "'").replace("]", ")")
        # Non-current nodes are marked, same vocabulary as the text/JSON
        # graph output; current nodes keep their label byte-identical.
        mark = temporal_mark(node)
        if mark:
            label = f"{label} ({mark})"
        lines.append(f'    {_node_id(node["id"])}["{label}"]')
    for edge in graph["edges"]:
        lines.append(f'    {_node_id(edge["from"])} --> {_node_id(edge["to"])}')
    for item in graph.get("dead_links", []):
        source = str(item["source"]).replace("\n", " ")
        target = str(item["target"]).replace("\n", " ")
        lines.append(f"    %% dead link: {source} -> {target}")
    return "\n".join(lines) + "\n"
