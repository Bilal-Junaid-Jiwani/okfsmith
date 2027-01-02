---
title: Changelog
eyebrow: Troubleshooting
description: Release history for okfsmith — what changed in each version, what's coming next, and upgrade notes. Follows Keep a Changelog and Semantic Versioning.
---

## [0.45.13] — 2027-01-02 {#v0-45-13}

### Fixed {#v0-45-13-fixed}

- **A reference definition cannot interrupt a paragraph.** CommonMark
  renders `Foo` / `[bar]: b.md` as one paragraph of literal text, but
  extraction registered the definition document-wide, so a phantom
  definition produced a graph edge, a false W001 for a dead target, and
  orphan coverage (W002) from an `index.md` entry whose definition sat
  directly under a prose line with no blank line between. Definition
  scanning now tracks what each line leaves open: a definition-shaped
  line inside an open paragraph — including a blockquote's or list
  item's own paragraph and its lazy continuation — is literal text and
  registers nothing (a later valid definition of the same label is the
  one that counts), while one directly after a heading, thematic
  break, setext heading, another definition, or a blank line, or as a
  fresh blockquote's/list item's first content, registers as before.
  An ordered list interrupting a paragraph must start at 1
  (`2. [bar]: b.md` stays paragraph text). Pinned by five tests in
  `tests/test_links_fixes.py` (paragraph interruption, block
  boundaries, container paragraphs, adversarial-input timing, graph
  edges + orphan coverage + validator W001/W002).

## [0.45.12] — 2027-01-01 {#v0-45-12}

### Fixed {#v0-45-12-fixed}

- **HTML blocks are not Markdown.** CommonMark does not parse Markdown
  inside an HTML block, but masking knew only code and comments, so a
  link-shaped line in a `<div>` layout block, a `<pre>` example, or a
  `<script>` string extracted as a real link: a phantom graph edge, a
  false W001, orphan coverage (W002) from an `index.md` example inside a
  layout block, and a reference definition inside the block registered
  document-wide. Masking now tracks CommonMark's seven HTML-block forms
  per line — in a blockquote or as a list item's first content too: a
  lone complete tag may not interrupt a paragraph, the other forms may;
  script/style/textarea text, processing instructions, declarations, and
  CDATA sections render nothing and are blanked whole; a raw-HTML anchor
  inside a block still counts exactly as it renders (brackets in its
  href included), and Markdown after the blank line that ends the block
  — the `<details>` pattern — resumes. A blank line inside a fenced
  block, which the scan revisited forever, is now carried. Pinned by
  five tests in `tests/test_links_fixes.py` (block forms, raw forms,
  paragraph/container boundaries, adversarial-input timing, graph edges
  + orphan coverage + validator W001/W002).

## [0.45.11] — 2026-12-31 {#v0-45-11}

### Fixed {#v0-45-11-fixed}

- **Indented code blocks are not links.** Indented code is CommonMark's
  third code form — four or more columns of indent where no paragraph
  is open — but masking knew only fenced and inline code, so a syntax
  example written the classic way (`    [x](missing.md)` after a blank
  line) extracted as a real link: a phantom graph edge, a false W001,
  orphan coverage (W002) from an example `index.md` entry, and a
  reference definition inside the example registered document-wide,
  while an indented ``` after a blank line was read as a fence opener
  that swallowed the rest of the body. Masking now tracks paragraph,
  blockquote, and list context per line: indent is measured inside a
  blockquote and from a list item's content indent (including
  five-plus spaces after the marker itself), blank lines inside the
  block are carried, and the same indent as a paragraph continuation,
  a list item's own paragraph, or a nested list entry stays content,
  so real links there still count. Pinned by four tests in
  `tests/test_links_fixes.py` (top-level/tab/heading/blockquote forms,
  definitions in indented code, non-code boundaries, adversarial-input
  timing, graph edges + orphan coverage + validator W001/W002).

## [0.45.10] — 2026-12-30 {#v0-45-10}

### Fixed {#v0-45-10-fixed}

- **Wrapped inline links and multi-line titles are real links.**
  CommonMark allows spaces/tabs and up to one line ending around an
  inline link's destination and title — the formatter- and
  hard-wrapped form (`[t](` / `b.md` / `)`) — and a title may itself
  span lines or contain its delimiter backslash-escaped
  (`[t](b.md "title \"x\"")`). Extraction allowed no line ending
  around a bare destination and knew neither title form, so a wrapped
  link was invisible (no graph edge, no W001, no orphan coverage
  (W002) from a wrapped `index.md` entry) and an escaped quote
  extracted the phantom target `b.md "title "x" end"`, while the
  angle-wrapped form wrongly accepted a blank-line title separator.
  Inline and reference-definition titles now share one grammar (all
  three forms, line-spanning, escaped delimiters, never across a
  blank line), and the validator's index-coverage scan reads the
  whole index with link offsets — keeping links that start on a
  list-item line — so a wrapped entry confers W002 coverage exactly
  as the graph's orphan scan already saw it, and a prose mention of
  the same target no longer shadows the entry after it. Pinned by
  five tests in `tests/test_links_fixes.py` (wrapped components, all
  title forms inline and in definitions, blank-line boundaries,
  adversarial-input timing, graph edges + orphan coverage + validator
  W001/W002).

## [0.45.9] — 2026-12-29 {#v0-45-9}

### Fixed {#v0-45-9-fixed}

- **A quoted link title may contain `)`.** `[t](b.md "title ) paren")` is
  valid CommonMark — and reference definitions already accepted it — but
  the inline scan closed the link at the title's `)`, extracting the
  truncated target `b.md "title`: a phantom dead link (false W001), no
  graph edge, and no orphan coverage (W002) from an `index.md` entry
  titled that way, while the angle-wrapped form already worked. The bare
  destination scan now consumes a quoted title as one unit (the separator
  before it may wrap to the next line, never across a blank one); a quote
  that does not open a title — an apostrophe in `it's.md`, an unclosed
  quote — falls through to the plain destination run and extracts exactly
  as before. Every character class still excludes its delimiter, so quote
  soup stays linear (QA H3 posture). Pinned by four tests in
  `tests/test_links_fixes.py` (both quote forms, spaced and
  paren-carrying destinations, wrapped separator, literal boundaries,
  adversarial-input timing, graph edges + orphan coverage + validator
  W001/W002).
- **The docs site no longer links to a 404 `missing.md`.** The changelog
  page documents link syntax with a double-backtick code span
  (`` `[x](missing.md)` ``), but the site builder's inline renderer only
  knew single-backtick spans: it paired the first two backticks of the
  double run and left the example outside any code span, where the link
  pass turned it into a real anchor to a page that does not exist. The
  builder now follows CommonMark — code spans open and close with
  same-length backtick runs, an unmatched run is literal text — so the
  example renders as code, as written. Pinned by two tests in
  `tests/test_docs_build.py` (multi-backtick spans, no `missing.md`
  anchor in the generated changelog).

## [0.45.8] — 2026-12-28 {#v0-45-8}

### Fixed {#v0-45-8-fixed}

- **Entity references in a link destination name the character they
  spell.** CommonMark parses entity and numeric character references in
  a destination, so `[a](b&amp;c.md)` — the spelling generators emit
  for a file whose name contains `&` — names `b&c.md`, and
  `b&#40;1&#41;.md` names `b(1).md`. Extraction resolved only
  backslash escapes, so an entity-spelled destination was looked up
  literally: dead in the graph, a false W001, and no orphan coverage
  (W002) from an `index.md` entry written that way, while a raw-HTML
  anchor's `href="b&amp;c.md"` already decoded. Inline and
  reference-definition destinations now resolve escapes and entities
  in one left-to-right pass: an escaped ampersand stays literal
  (`\&amp;c.md` names `&amp;c.md`), a decoded character is never
  re-scanned (`&amp;amp;` names `&amp;`), unknown names and
  semicolon-less forms (`&MadeUpEntity;`, `&amp.md`) stay literal,
  invalid numeric code points become U+FFFD, percent-escapes still
  decode only at resolution (`%26amp%3B` names a file literally called
  `&amp;`), and a decoded `../` is still contained by resolution.
  Every step consumes input, so entity soup stays linear (QA H3
  posture). Pinned by five tests in `tests/test_links_fixes.py`
  (inline and definition destinations, literal boundaries,
  adversarial-input timing, graph edges + orphan coverage + validator
  W001/W002).

## [0.45.7] — 2026-12-27 {#v0-45-7}

### Fixed {#v0-45-7-fixed}

- **Reference definitions inside a blockquote are real definitions.**
  CommonMark registers a link reference definition document-wide wherever
  it sits — including inside a blockquote, as in a callout or a quoted
  README section (`> [guide]: guide.md`) — but extraction only allowed a
  bare list marker before the label, so every blockquoted definition was
  invisible: usages resolved through it extracted nothing at all, gaining
  no graph edge, no W001 for a dead one, and no orphan coverage (W002)
  from an `index.md` entry defined that way, while a usage inside the
  quote with its definition outside already worked. Definitions now
  admit container prefixes — blockquote and list markers nested in either
  order (`>>`, `> -`, `- >`) — with destination and title continuation
  lines carrying the quote's own `>` markers. The boundaries stay literal:
  a destination that only exists inside a blockquote starting on the
  next line defines nothing, a quoted line after a plain definition is a
  blockquote rather than its title (usages quoted there still count),
  footnote and unused definitions are not links, an escaped `\>` starts
  no blockquote, and the first definition still wins across the quote
  boundary. Every prefix token consumes its delimiter, so marker soup
  stays linear (QA H3 posture). Pinned by six tests in
  `tests/test_links_fixes.py` (blockquoted definitions inside and out,
  nested containers, continuation lines, literal boundaries,
  adversarial-input timing, graph edges + orphan coverage + validator
  W001/W002).

## [0.45.6] — 2026-12-26 {#v0-45-6}

### Fixed {#v0-45-6-fixed}

- **Reference-link labels may wrap across a line break.** A hard-wrapped
  document wraps long labels mid-bracket (`[foo` / `bar]`), and
  CommonMark folds the break to one space when matching labels — but
  extraction excluded newlines from reference labels outright, so a
  wrapped shortcut or full-reference label, and any usage resolved
  through a wrapped definition label, extracted nothing at all: no
  graph edge, no W001 for a dead one, and no orphan coverage (W002)
  from an `index.md` entry defined that way — while the collapsed
  form, whose text is link text, already wrapped fine. Labels (usage,
  definition, and reference-image alike, so a wrapped image label is
  never re-scanned as a shortcut link) now admit line breaks, capped
  at CommonMark's 999 characters; a blank line still ends a label, an
  undefined wrapped label stays literal text, and every character
  class still excludes its delimiter, so bracket soup stays linear
  (QA H3 posture). Pinned by seven tests in `tests/test_links_fixes.py`
  (wrapped shortcut/full/collapsed, wrapped definitions, blank-line
  and over-long labels rejected, reference images excluded,
  adversarial-input timing, graph edges + orphan coverage + validator
  W001/W002).

## [0.45.5] — 2026-12-25 {#v0-45-5}

### Fixed {#v0-45-5-fixed}

- **Badge links and balanced brackets in link text are real links.**
  CommonMark link text may carry balanced bracket pairs
  (`[a [b] c](target.md)`) and, the spelling every README badge uses, a
  whole image (`[![alt](img.png)](target.md)`). Extraction excluded
  unescaped `[` from link text outright, so a badge link extracted
  nothing at all — the inner image dropped as an image, the outer link
  never matched — gaining no graph edge, no W001 for a dead badge
  target, and no orphan coverage (W002) from an `index.md` badge
  entry. Link text (inline, full-reference, and image alt) now admits
  a bounded number of inner forms — an image in any of its spellings,
  or a balanced pair that is not itself a link, so
  `[a [b](inner.md)](outer.md)` keeps CommonMark's inner-link
  precedence — while the reference label itself still may not contain
  unescaped brackets. The inner count is capped and every run excludes
  its delimiter, so bracket soup stays linear (QA H3 posture). Pinned
  by six tests in `tests/test_links_fixes.py` (badge forms, balanced
  brackets, inner precedence, badge reference text, adversarial-input
  timing, graph edges + orphan coverage + validator W001/W002).

## [0.45.4] — 2026-12-25 {#v0-45-4}

### Changed {#v0-45-4-changed}

- **Website, docs and screenshots brought current; one logo everywhere.**
  Dashboard screenshots were from v0.8.6 — regenerated fresh from the
  current dashboard (overview, ingest, graph, chat) as WebP. The anvil
  mark was refined (sharp horn, tapered waist, spark dot) and the same
  logo/favicon now ships in the README, dashboard, website, docs and a
  new og/social image. Docs CLI reference now includes the `dashboard`
  command, and the docs homepage links the dashboard guide and latest
  release.

## [0.45.3] — 2026-12-24 {#v0-45-3}

### Fixed {#v0-45-3-fixed}

- **Inline destinations may carry balanced parentheses, and a
  parenthesized title no longer makes the link vanish.** CommonMark
  allows balanced parentheses in a bare destination — `b(1).md` is the
  duplicate-download spelling, `foo_(bar).md` the Wikipedia one — and
  three title forms, but extraction excluded `(` from the inline paren
  content entirely: `[t](b(1).md)`, `[t](b.md (The Title))` (a title
  form reference definitions already accepted), and a quoted title
  containing parentheses (`[t](b.md "title (paren)")`) extracted
  nothing at all — no graph edge, no W001 for a dead one, and an
  `index.md` entry written that way conferred no orphan coverage
  (W002) — while an angle-wrapped destination containing a parenthesis
  (`[t](<a)b.md>)`) extracted the truncated target `<a`. The shared
  paren-content pattern now follows the destination grammar: balanced
  pairs (nested two deep) in a bare destination, parentheses literal
  inside `<...>`, and all three title forms stripped — without
  swallowing a balanced pair that belongs to the destination itself
  (`foo_(bar)` keeps its parentheses) or prose parentheses after the
  link. Backslash-escaped punctuation in a destination also resolves
  to the character it names (`b\(1\).md` is the file `b(1).md`, in
  reference definitions too), while a backslash before a
  non-punctuation character stays literal. Each character class still
  excludes its delimiter, so parenthesis soup stays linear (QA H3
  posture). Pinned by six tests in `tests/test_links_fixes.py`
  (balanced destinations, title forms, angle-wrapped parentheses,
  escaped parentheses, adversarial-input timing, graph edges + orphan
  coverage + validator W001/W002).

## [0.45.2] — 2026-12-23 {#v0-45-2}

### Fixed {#v0-45-2-fixed}

- **Backslash-escaped link syntax is literal text, not a link — and an
  escaped image marker is a link.** Extraction knew code spans, fences,
  and HTML comments were not links (0.43.1), but not CommonMark's other
  literal-text form: `\[text](missing.md)` — how a bundle documents link
  syntax in prose, or disables a draft entry — extracted anyway, gaining
  phantom graph edges, false W001 dead links, and `index.md` orphan
  coverage (W002) from an entry a reader cannot click. The same held for
  an escaped shortcut (`\[label]`) and an escaped anchor opener
  (`\<a href="missing.md">`). Conversely `\![alt](target)` was dropped
  as an image even though the escaped character is the image marker
  itself, so every renderer shows a link. Escaped link punctuation is
  now placeholder-masked in one linear pass before scanning (so escape
  soup like `\[` repeated stays fast, QA H3 posture) and restored in
  extracted targets: escaped openers are literal, `\![alt](target)` /
  `\![alt][label]` / `\![label]` are links, an even backslash run
  (`\\[text](target)`, `\\![alt](img.png)`) keeps its CommonMark
  meaning, and an escaped `\]` inside a label no longer terminates it —
  `[title\]x](target)`, the form index/log generation itself writes for
  a title containing `]`, now extracts instead of conferring no coverage.
  Reference labels match with escapes resolved. Pinned by six tests in
  `tests/test_links_fixes.py` (escaped openers, reference forms, escaped
  image marker, escaped bracket in label, adversarial-input timing,
  graph edges + orphan coverage + validator W001/W002).

## [0.45.1] — 2026-12-22 {#v0-45-1}

### Fixed {#v0-45-1-fixed}

- **The `office` extra now floors pillow at the patched release, and
  CI's dependency audit is green again.** The audit gate went red the
  day 0.45.0 shipped: CVE-2026-137940 (an ImageMath `INT32_MIN / -1`
  crash) was published against pillow — every release, including the
  latest 13.0.0, with no fix available to upgrade to. Pillow reaches
  the `office` extra transitively via python-pptx (`Pillow>=3.3.2`,
  unbounded), so a constrained environment could also silently resolve
  back to pillow<13, which carries dozens of advisories fixed only in
  13.0.0. The extra now requires `pillow>=13.0.0` on Python ≥3.11 and
  `pillow>=12.3.0` (the last 3.10-compatible release) on 3.10, following
  the SECURITY-floor pattern the other extras already use. For the
  unfixable advisory itself: it is unreachable here — neither okfsmith,
  markitdown, nor python-pptx calls ImageMath — so the CI audit ignores
  exactly CVE-2026-137940, with the removal condition written next to
  it: the ignore comes out and the floor rises the moment a fixed
  pillow ships. No code changes; the 0.45.0 feature is untouched.

## [0.45.0] — 2026-12-22 {#v0-45-0}

### Added {#v0-45-0-added}

- **Raw-HTML anchors are now real links everywhere.** Markdown bodies
  routinely carry raw HTML — a centered nav, a badge row, a table cell
  that needs attributes — and `<a href="other.md">` is exactly as much a
  link as `[text](other.md)`: every renderer makes it clickable. Link
  extraction only knew the Markdown forms (inline and reference-style),
  so a bundle linked with anchors had no graph edges, its dead HTML
  links never raised W001, and an `index.md` entry written as an anchor
  conferred no orphan coverage (W002). The shared extractor now parses
  anchor attributes for real — double-quoted, single-quoted, and
  unquoted values, attributes in any order, whitespace around `=`,
  case-insensitive tag/attribute names, the first `href` winning on
  duplicates (HTML rule), and character references decoded the way a
  browser resolves them (`href="a&amp;b.md"` names `a&b.md`) — and
  merges anchors with the Markdown forms in document order. A `>` or
  `href=` inside another attribute's quoted value neither ends the tag
  early nor poses as the href, `<a`-shaped text inside a quoted value
  is not a tag, and an href-less named anchor, an `<img src>` (an image,
  like `![alt](src)`), and an unterminated tag are not links; anchors
  inside fenced code, inline code spans, or HTML comments stay masked
  like every other link form. The scan is a single linear pass, so
  adversarial tag soup stays fast (QA H3 posture). Pinned by six tests
  in `tests/test_links_fixes.py` (forms + document order, real attribute
  parsing, non-links and masking, adversarial-input timing, graph
  edges + dead links + orphan coverage, validator W001/W002).

## [0.44.1] — 2026-12-21 {#v0-44-1}

### Fixed {#v0-44-1-fixed}

- **Percent-encoded link targets resolve to the file they name.**
  A Markdown destination is a URL, so a concept file with a space or a
  non-ASCII letter in its name is linked percent-encoded —
  `[doc](my%20doc.md)`, `[café](caf%C3%A9.md)` — the only spelling a
  plain (non-angle) destination allows, and the one GitHub and editors
  generate. Resolution looked for a file literally named `my%20doc.md`,
  so such links were dead in `graph`, raised a false W001, and an
  `index.md` entry written that way conferred no orphan coverage
  (W002), while the angle-wrapped spelling `<my doc.md>` worked. The
  shared resolver now percent-decodes the path after stripping any
  fragment/query (an encoded `%23` stays part of the filename), in the
  file-path and concept-id resolution alike, so graph, orphans,
  validator W001/W002, the viewer, and MCP link normalization agree.
  `+` stays a literal plus (never a space), invalid escapes like
  `100%.md` still find the literal-`%` file, and containment runs on the
  decoded path, so an encoded traversal (`%2e%2e%2f…`) is dead, never
  an escape. Pinned by five tests in `tests/test_links_fixes.py`
  (space/UTF-8/`+`/literal-`%` resolution, encoded traversal and
  garbage stay dead, graph edges + orphan coverage, validator
  W001/W002, id-space resolution).

## [0.44.0] — 2026-12-20 {#v0-44-0}

### Added {#v0-44-0-added}

- **Search is accent-insensitive — `cafe` finds `café`, `zurich` finds
  `Zürich`.** The tokenizer lowercased and split, but kept accents as
  distinct letters, so a query typed without them (the common case on a
  US keyboard) silently missed every accented mention in titles, tags,
  and bodies — and worse, the same visible word tokenized differently
  by encoding: composed `café` (NFC) kept its accent while decomposed
  `cafe` + combining acute (NFD, as macOS filesystems and some editors
  produce) lost it to the token split, so an NFD document could miss an
  NFC query for the identical word. Tokenization now folds before
  splitting, identically for documents and queries across the CLI, MCP,
  chat, and dashboard search (one shared engine): casefolding (`straße`
  matches `strasse`, `İstanbul` is one token), diacritic stripping
  (`résumé`/`resume`, `naïve`/`naive`), hand-folded letters with no
  Unicode decomposition (`Æsop`/`aesop`, `œuvre`/`oeuvre`,
  `smørgås`/`smorgas`, `Łódź`/`lodz`), and compatibility forms
  (`ﬁle`/`file`, fullwidth `ＡＢＣ`/`abc`). Non-Latin scripts keep their
  letters — `北京`, `москва`, and `한국어` tokenize whole as before —
  and ASCII text skips the Unicode machinery, so the common case costs
  nothing. Phrases and exclusions fold the same way (`"naive resume"`,
  `-zurich`). Pinned by six tests in `tests/test_search.py` (folded
  tokens, NFC/NFD agreement, no-decomposition letters, compatibility
  forms, non-Latin scripts, accentless query/phrase/exclusion against
  an accented body).

## [0.43.1] — 2026-12-19 {#v0-43-1}

### Fixed {#v0-43-1-fixed}

- **Link-shaped text in code and HTML comments is no longer a link.**
  The shared link extractor scanned the raw body, so a bundle documenting
  Markdown syntax — an inline `` `[x](missing.md)` `` example, a fenced
  code block showing link syntax, a commented-out draft entry — gained
  phantom graph edges and dead links, and a commented-out or fenced
  `index.md` entry conferred orphan coverage (W002) for a concept no
  reader can reach. The validator pre-stripped code with crude local
  regexes that knew neither tilde fences, longer fences, multi-backtick
  spans, nor comments, so `validate` and `graph` also disagreed. Extraction
  now masks fenced code (backtick/tilde, same-character closing run,
  blockquote fences), inline code spans (exact-length closing run in the
  same paragraph; an unmatched backtick stays literal), and HTML comments
  before scanning — reference definitions inside code/comments define
  nothing, and a comment opener inside a code span starts no comment. The
  validator's code-stripping delegates to the same shared masking, so
  graph, orphans, W001, and W002 agree. Pinned by six tests in
  `tests/test_links_fixes.py` (fenced/tilde/longer/blockquote/unclosed
  fences, inline and multi-backtick spans plus unmatched backtick,
  comments, definitions in code/comments, graph edges + orphans,
  validator W001/W002).

## [0.43.0] — 2026-12-18 {#v0-43-0}

### Added {#v0-43-0-added}

- **Reference-style Markdown links are now real links everywhere.**
  Link extraction only knew inline `[text](target)` links, so the other
  standard Markdown form — `[text][label]`, `[label][]`, and shortcut
  `[label]`, resolved through `[label]: target` definitions (common in
  READMEs and docs that keep URLs in a block at the bottom) — was
  invisible: a bundle linked that way had no graph edges, its dead
  reference links never raised W001, and an `index.md` written with
  reference entries left every concept an orphan (W002). Extraction now
  follows CommonMark: label matching is case- and whitespace-insensitive,
  the first definition wins, angle-wrapped destinations and titles
  (including on the following line) are handled, and an unused
  definition, an undefined label, bracketed prose like `[TODO]`,
  reference images, and footnote definitions are not links. The shared
  extractor gained an optional `definitions` argument so the validator's
  per-line `index.md` entry scan can resolve labels defined elsewhere in
  the file; existing one-argument callers are unaffected. Pinned by six
  tests in `tests/test_links_fixes.py` (full/collapsed/shortcut order
  alongside inline, label matching and first-definition-wins, images and
  footnotes excluded, next-line destination/title, graph edges + dead
  links + orphans, validator W001/W002).

## [0.42.1] — 2026-12-17 {#v0-42-1}

### Fixed {#v0-42-1-fixed}

- **Commented-out Markdown was ingested as real content.** The sectioner
  and the table extractor tracked fenced code blocks but had no HTML
  comment state, so a draft section commented out with `<!--` … `-->`
  (common in READMEs and docs) still split into its own section — and a
  draft concept under `--no-llm` ingest — a commented-out pipe table was
  extracted and attached as data, and a license comment before the first
  heading became a preamble section titled after the comment itself.
  Both now track comment state alongside fences: ATX and setext headings
  inside a comment never split, commented tables are skipped, and a
  comment-only preamble is dropped like a blank one (real preamble text
  after a comment takes the title from the text). Markers inside a
  fenced block stay inert code, an opener inside an inline code span
  (`` `<!--` ``) is literal text, and a heading that itself opens a
  comment still comments out the lines that follow. Pinned by three
  tests in `tests/test_parsers.py` (commented ATX/setext headings,
  fence/code-span markers inert, comment-only preamble) and one in
  `tests/test_parsers_office_fixes.py` (commented table skipped, real
  table after it kept).

## [0.42.0] — 2026-12-16 {#v0-42-0}

### Added {#v0-42-0-added}

- **Ingest sectioning now splits on setext headings, not just ATX.**
  Setext is the other standard Markdown heading form — a title underlined
  with `===` (H1) or `---` (H2), common in older docs and README files —
  but the sectioner only recognised `#`-style headings, so a setext
  document never split at all: the whole file became one unheaded
  preamble section with the titles and underlines left in the body text,
  and `--no-llm` ingest produced a single draft concept for it.
  Sectioning now follows CommonMark: the paragraph directly above an
  underline becomes the title (multi-line titles join with spaces),
  while a `---` after a blank line stays a thematic break, an underline
  below a list, blockquote, table, or indented code is not a heading,
  and setext-looking lines inside fenced code blocks never split.
  A document that starts with blank lines also no longer emits a
  phantom empty preamble section titled after the raw heading line.
  Pinned by four tests in `tests/test_parsers.py` (setext H1/H2 split
  alongside ATX, multi-line title with real preamble kept, underline
  without a paragraph never splits, blank-lines-first preamble).

## [0.41.20] — 2026-12-15 {#v0-41-20}

### Fixed {#v0-41-20-fixed}

- **Markdown table extraction missed GFM tables without outer pipes,
  split escaped pipes into phantom cells, and treated fenced-code
  examples as real tables.** The extractor only recognised rows that
  both started and ended with `|`, so the common hand-written form
  (`Name | Age` over `---|---`) produced no table at all; a cell
  containing an escaped pipe (`a \| b`) was split at the escape,
  shifting every later cell; and a table shown inside a fenced code
  block — the standard way to document table syntax — was extracted
  and attached to the section as if it were data. A colon-only row
  also counted as a delimiter and was silently dropped. Extraction
  now follows GFM: outer pipes are optional, `\|` stays inside its
  cell, fenced blocks are skipped with the same fence tracking as
  sectioning, the delimiter row must be real hyphens matching the
  header width, and ragged body rows pad/truncate to that width.
  Pinned by four tests in `tests/test_parsers_office_fixes.py`
  (no-outer-pipe and alignment delimiters, escaped pipe, fenced
  example vs real table, delimiter validation plus ragged rows).


## [0.41.19] — 2026-12-14 {#v0-41-19}

### Fixed {#v0-41-19-fixed}

- **A UTF-8 BOM in front of a windows-1252 body crashed text ingest,
  and bytes undefined in windows-1252 leaked a raw decode error.**
  The BOM branch decoded strictly as utf-8-sig with no fallback, so
  a markdown/text file an editor had saved as windows-1252 with a BOM
  prepended (a real combination) raised `UnicodeDecodeError` and was
  warn-skipped wholesale, instead of taking the same windows-1252
  fallback a BOM-less latin-1 file gets. Separately, the five byte
  values undefined in windows-1252 (`0x81`, `0x8D`, `0x8F`, `0x90`,
  `0x9D`) made the fallback decode itself raise, leaking a raw
  `UnicodeDecodeError` out of `parse_text_file` instead of the clean,
  catchable `BinaryContentError` every other undecodable input gets.
  The BOM is now stripped before the fallback, and an undecodable
  fallback is rejected as binary. Pinned by two tests in
  `tests/test_parsers_text_fixes.py` (BOM + cp1252 body decodes with
  the logged warning, undefined cp1252 bytes raise
  `BinaryContentError` and warn-skip via `parse_file`).

## [0.41.18] — 2026-12-13 {#v0-41-18}

### Fixed {#v0-41-18-fixed}

- **Ingest sectioning mangled headings ending in a glued `#` and
  missed indented headings.** The heading pattern stripped any
  trailing `#` run, so `## C#` became a section titled "C" (same for
  `F#`); CommonMark only treats a closing sequence as such when
  whitespace precedes it, so `## Title ##` still strips to "Title"
  while `## C#` keeps its `#`. The pattern also anchored `#` at
  column 0, so a heading indented by one to three spaces — valid
  CommonMark, common in nested docs — never split a section and its
  body merged into the previous one; four or more spaces remains an
  indented code block and does not split. Pinned by two tests in
  `tests/test_parsers.py` (glued-hash titles plus real closing
  sequence, indented heading vs indented code block).

## [0.41.17] — 2026-12-12 {#v0-41-17}

### Fixed {#v0-41-17-fixed}

- **A fenced code block could end early during ingest sectioning,
  splitting a section at a `#` line that was still code — and
  swallowing the next real heading.** The sectioner toggled its
  in-fence flag on *any* fence-looking line, ignoring the fence
  character and run length. So the standard way to document Markdown
  itself — a ```` ```` ```` fence wrapping a ```` ``` ```` example —
  closed at the inner ```` ``` ````, and a `# comment` inside the
  example became a section of its own; a `~~~` line inside a
  ```` ``` ```` block (or a would-be closer carrying an info string,
  ```` ``` python ````) did the same, after which the real closing
  fence re-opened a phantom block and the next genuine heading was
  eaten as code. Fence tracking now follows CommonMark: a block only
  closes on a run of the same character at least as long as the
  opening run with nothing after it but whitespace, a longer run
  closes a shorter opener, and a backtick fence whose info string
  contains a backtick is not a fence at all. Pinned by four tests in
  `tests/test_parsers.py` (nested longer fence, other-character line
  inside a block, info-carrying would-be closer, longer-run close
  plus backtick-in-info).

## [0.41.16] — 2026-12-11 {#v0-41-16}

### Fixed {#v0-41-16-fixed}

- **A corrupt lock file naming an invalid PID could wedge or crash
  ingest and sync.** Both lock staleness checks (the dedup manifest
  lock in `parsers/dedup.py` and the sync lock in `core/sync.py`)
  parsed the lock's first token as a PID and probed it with
  `os.kill(pid, 0)` without validating it. A lock containing `0`
  probed the caller's own process group and looked alive forever —
  every manifest record waited out the 30-second lock timeout, and
  the sync lock was never reclaimable — while a number too large
  for a C long (e.g. `99999999999999999999`) raised `OverflowError`
  straight out of `record_ingested` / `acquire_sync_lock`. Invalid
  PIDs (zero, negative, or overflowing) are now treated like any
  other unreadable lock: the existing age check decides, so an old
  corrupt lock is reclaimed and a fresh one is still respected.
  Pinned by parametrized tests in `tests/test_parsers.py` and
  `tests/test_sync_lock_safety.py` (old invalid-PID locks reclaimed
  end-to-end, fresh ones refused).

## [0.41.15] — 2026-12-10 {#v0-41-15}

### Added {#v0-41-15-added}

- **The MCP server's "skills never take the server down" guarantee is
  now pinned by tests.** `attach_bundled_skills` promises that a
  missing skill directory, a FastMCP older than 4.2, or an invalid
  bundled skill only logs a warning while the nine read tools still
  register — but only the missing-directory and `__pycache__`
  filtering branches had tests; the other degradation paths were
  untested (the module sat at 24% coverage). Four tests in
  `tests/test_mcp_skills.py` now cover them: an empty skills root and
  a folder without `SKILL.md` both degrade to `False` with the server
  still building, an invalid skill is skipped while a valid sibling
  is still published over `skills/list`, and a FastMCP without the
  skills provider (simulated by making `fastmcp.skills`
  unimportable) degrades the same way. `src/okfsmith/mcp_server/
  skills.py` is now at 100% coverage. No behavior change — the
  degradation paths were verified to already work before pinning
  them.

## [0.41.14] — 2026-12-09 {#v0-41-14}

### Fixed {#v0-41-14-fixed}

- **Deleting a concept left its (now empty) folder behind forever.**
  `Bundle.delete_concept` unlinked the `.md` file but never pruned the
  parent directories, so every `okfsmith sync` removal of the last
  concept in a subdirectory left an empty folder in the bundle — and
  repeated syncs accumulated dead directories. Deletion now prunes
  empty ancestors bottom-up, stopping at the first directory that
  still holds anything (another concept, a non-concept file) and never
  touching the bundle root or a symlinked parent. Pinned by three
  unit tests in `tests/test_sync.py` (nested empty dirs pruned, dir
  kept while a sibling lives there, dir kept when it holds a
  non-concept file) plus an end-to-end assertion in the sync-removal
  test that the removed concept's subdirectory is gone.

## [0.41.13] — 2026-12-08 {#v0-41-13}

### Fixed {#v0-41-13-fixed}

- **Quoted phrases in the chat REPL's `/search` silently degraded to
  bare terms whenever any flag was present.** `/search "refund policy"
  --limit 5` (or `--as-of`, `--type`, `--tier`) stripped the quotes
  while splitting the arguments (`shlex.split`), so the phrase matched
  any document containing both words anywhere — the scattered-words
  document matched — while the same phrase with no flag took the legacy
  path, which passes the raw argument through and matched adjacently.
  The same stripping broke `-"exact phrase"` exclusions with a flag:
  `-"deprecated stuff"` became a `-deprecated` term exclusion plus a
  spurious `stuff` include term. The argument splitter now keeps the
  quotes in place in keyword tokens (flag values may still be quoted
  and are unquoted when consumed), so the keywords fed to the search
  engine parse exactly as typed, matching the CLI and MCP behavior and
  the engine's own unbalanced-quote rule. Pinned by four parser tests
  and three end-to-end `/search` tests in
  `tests/test_chat_temporal.py` (quoted phrase with/without a flag
  matches the adjacent document only; excluded phrase with a flag
  excludes; quoted flag values unquote; unbalanced quote keeps the
  rest as keywords). `docs/searching.md` notes the chat parity.

## [0.41.12] — 2026-12-07 {#v0-41-12}

### Fixed {#v0-41-12-fixed}

- **`-"exact phrase"` search exclusions were silently inverted — they
  returned only the documents the user asked to exclude.** `okfsmith
  search` supports quoted phrases and `-term` exclusions, but the two
  were never combined: `parse_query` dropped a bare `-` pending token
  when a quote opened, so `-"deprecated stuff"` parsed as an *included*
  phrase and `billing -"deprecated stuff"` returned exactly the
  document containing "deprecated stuff" and nothing else. The parser
  now carries the pending `-` into the phrase as
  `Query.excluded_phrases`, and `SearchIndex.search` drops any document
  where the phrase occurs adjacently inside a single field — the same
  per-field rule as include phrases, so a phrase split across a field
  boundary does not exclude, and `-"a"` (a stopword) stays a no-op
  exactly like `-a`. An unbalanced `-"foo bar` is excluded the same
  way, and an excluded-phrase-only query still returns `[]`, matching
  the existing exclusions-only rule. `docs/searching.md` now documents
  the quoted-exclusion syntax. Pinned by nine regression tests in
  `tests/test_search.py` (parser: excluded phrase, with terms,
  unbalanced, empty, excluded-only emptiness; search: exclusion
  removes the hit, excluded-only returns empty, field-boundary span
  does not exclude, multiple excluded phrases all apply).

## [0.41.11] — 2026-12-06 {#v0-41-11}

### Fixed {#v0-41-11-fixed}

- **A small Markdown file could hang or OOM-kill `okfsmith` via YAML
  alias expansion.** YAML anchors/aliases let a ~25-line frontmatter
  block build an exponentially large value graph — `&a0 [leaf]` then
  `&aN [*a(N-1), *a(N-1)]` doubles the expanded node count per level —
  so a depth-18 file expanded to 2**18 nodes while the parsed graph
  stayed tiny (shared references), invisible to the M28 line/char caps.
  Every consumer that traverses frontmatter values then expanded it
  again: `read --format json` emitted a 167 MB document from that file
  and was OOM-killed at depth 20+, `diff` took 56 s and was OOM-killed
  at depth 22, and even `list` died stringifying a deep `title` — all
  breaking the "expected failures print `error [CODE]`, never a
  traceback" contract with a hang instead of an error. The loader now
  measures the *expanded* traversal (iterative walk: 50,000-node /
  depth-100 caps, cycle-safe) and treats a block past either cap as
  unparseable — kept as body, like the other pathological-nesting cases
  — so the refusal happens once, at parse time, instead of hanging a
  command; the validator reports the same block as E001, in parity with
  the loader (mirroring the M28 precedent). The three recursive
  normalizers (`read`/`list` JSON, the `diff` content hash, and the
  graph HTML viewer) gain the same depth-100 cap the MCP server already
  uses, so a direct caller can never exhaust the stack either.
  Ordinary alias reuse (the same small mapping referenced twice) still
  parses, and the node budget stays above the M28 boundary (a 20,000-line
  flat mapping is ~40,001 visits). Pinned by five regression tests in
  `tests/test_core_frontmatter_fixes.py` and eleven in
  `tests/test_cli_jsonable_fixes.py` (end-to-end `read`/`list`/`validate`/
  `diff`/`graph --format html` on the alias-bomb bundle, plus the
  depth-cap unit tests).

## [0.41.10] — 2026-12-05 {#v0-41-10}

### Fixed {#v0-41-10-fixed}

- **`okfsmith validate` crashed with a `RecursionError` traceback on
  bundles with a long supersession chain.** `SupersessionIndex.find_cycles`
  (the W019 cycle check) walked the supersession graph recursively, so a
  bundle with ~1,000 chained concepts — e.g. versioned policy docs where
  each version supersedes the next — blew past Python's recursion limit
  and dumped a traceback instead of a validation report, breaking the
  "expected failures print `error [CODE]`, never a traceback" contract.
  The walk is now an explicit-stack iterative DFS, matching the already
  iterative `resolve_head` (fixed for the same reason in the QA HIGH-2
  pass): same visit order, same canonical cycle output — verified
  identical to the recursive walk on 300 random graphs, and a 2,000-deep
  chain plus a 1,500-node cycle at the far end of a chain are both
  handled. Pinned by three regression tests in `tests/test_temporal.py`
  (long acyclic chain, long chain with a far cycle, and the
  end-to-end validator run over a 1,200-concept chain).

## [0.41.9] — 2026-12-04 {#v0-41-9}

### Fixed {#v0-41-9-fixed}

- **Python 3.13 broke the `diff` trust boundary for symlink loops.**
  `Path.resolve()` on 3.13 no longer raises on a symlink loop — it
  returns the loop path unresolved — so a manifest path through a loop
  (e.g. `loop/x.txt` where `loop` points at itself) passed
  `_manifest_relpath` as a trusted inside-root path instead of
  degrading to untrusted. The fix rejects a result that is still a
  symlink after resolving: a fully resolved path is never a symlink,
  so that can only mean the path did not resolve. Caught by the new
  0.41.8 regression test, which failed on all three Python 3.13 CI
  jobs (Ubuntu, macOS, Windows) while passing on 3.10–3.12; it now
  passes on 3.12 and 3.13. No host file was ever hashed through the
  hole: the change-detection loop still skips files that do not exist,
  so the loop entry was counted as trusted but never read.
  `core/diff.py` coverage is 98% on Python 3.12 and 97% on 3.13; the
  remaining lines are unreachable defensive code.

## [0.41.8] — 2026-12-04 {#v0-41-8}

### Added {#v0-41-8-added}

- **Regression tests pin the `okfsmith diff` trust boundary.** Ten new
  tests in `tests/test_cli_diff.py` cover the branches the suite had not
  reached: the `--against` directory guards (no markdown files, the
  5,000-file cap, an unreadable directory — all clean `bad-against`
  errors), the sync-state manifest trust rules (`..` escapes, absolute
  outside paths, symlinked entries, and symlink loops are never hashed
  or echoed; malformed records — a non-mapping record, a missing
  SHA-256, a deleted source file, a corrupt `sync-key-b64:` key —
  degrade instead of crashing), and the never-raises fallbacks
  (`concept_sha256` / `concept_content_sha256` return `unavailable` on
  unencodable bodies, `concept_title` falls back to the concept id, a
  failing temporal index degrades to no status). `core/diff.py`
  coverage rises from 86% to 99%; the three remaining lines are
  unreachable defensive code (a re-check after path resolution, and an
  import fallback). No behavior changes.

## [0.41.7] — 2026-12-03 {#v0-41-7}

### Fixed {#v0-41-7-fixed}

- **`okfsmith diff` (and the MCP `diff` tool) missed frontmatter-only
  changes.** The "changed" signal compared body SHA-256 plus title only,
  so a concept whose body and title were untouched but whose tags, type,
  status, or validity dates changed read as unchanged in `--against`
  mode — while the same edit *was* caught in sync-state mode (whole-file
  hash), so the two modes disagreed. The signal is now a content hash of
  body + user-visible frontmatter (canonical JSON, key order ignored),
  shared by the CLI and the MCP tool. The volatile `generated` ingest
  stamp is excluded, so re-ingesting an unchanged source does not
  phantom-flag every concept as changed. A frontmatter-only change is
  marked `_(frontmatter only)_` on its row instead of printing the same
  body hash twice. Pinned by four regression tests in
  `tests/test_cli_diff.py` (tags-only, status/type, `generated`-only,
  key-order stability) plus the CLI text marker test, and one MCP test in
  `tests/test_mcp_expansion.py`; `docs/src/cli.md` and `docs/src/mcp.md`
  now state the content rule.

## [0.41.6] — 2026-12-02 {#v0-41-6}

### Fixed {#v0-41-6-fixed}

- **Quoted-phrase search matched phrases that never occur.** The phrase
  filter checked adjacency against the weighted token stream, where
  fields are concatenated and repeated by weight — so `"knowledge graph"`
  matched a concept whose title ends in "knowledge" and whose body
  starts with "graph", and `"graph graph"` matched a concept titled
  just "Graph" (the title is repeated ×3 in the scored stream). Phrase
  adjacency is now checked per field against each field's own
  unweighted tokens, so a phrase must occur adjacently inside one field
  (id, title, description, tags, or body). The same engine powers the
  CLI, the MCP `search` tool, and chat `/search`, so all three are fixed
  together. Pinned by three regression tests in `tests/test_search.py`
  (field-boundary span, weight-repetition phantom, genuine in-field
  phrase still matches); `docs/searching.md` now states the per-field
  rule.

## [0.41.5] — 2026-12-01 {#v0-41-5}

### Fixed {#v0-41-5-fixed}

- **The published docs site was seven releases stale.** The generated
  site (`docs/*.html`) was last rebuilt at 0.38.0 while the sources
  (`docs/src/*.md`) kept moving, so the live site was wrong in
  user-visible ways: the changelog page stopped at 0.38.0, `cli.html`
  had no `okfsmith diff` section (the command shipped in 0.41.0), and
  `mcp.html` had no Skills over MCP section (shipped in 0.40.0) —
  verified against the live site. The site is rebuilt in this release
  (8 files: changelog, CLI reference, MCP, skill, temporality,
  `llms.txt`, search index, sitemap). A new CI job (`docs-fresh`)
  rebuilds the site on every push and fails when the committed HTML
  differs from a fresh build, so a source edit without a rebuild can no
  longer ship silently; `sitemap.xml` is excluded from the comparison
  because the builder stamps it with the build date. Pinned by
  `tests/test_docs_build.py`, which rebuilds into a temp copy and
  requires the committed pages to match byte for byte.

## [0.41.4] — 2026-11-30 {#v0-41-4}

### Fixed {#v0-41-4-fixed}

- **`okfsmith diff` misreported every concept from a normal sync as
  Added.** In sync-state mode the snapshot's recorded concept ids were
  taken only from manifest entries whose source path sits inside the
  bundle root — but `sync` records absolute source paths, which live
  *outside* the bundle in the normal workflow, so every one of those
  entries was dropped as "untrusted" and each synced concept came back
  as Added, while a concept genuinely deleted from the bundle never
  showed as Removed. The recorded ids now define the snapshot
  regardless of where the source lives — added/removed are correct for
  outside sources too — while the security rule is unchanged: an outside
  path is still never hashed and never echoed. Only the "changed"
  signal still needs the source file, so it stays limited to in-bundle
  sources, and both surfaces now say so instead of letting "Changed
  (0)" read as "nothing changed". Same fix in the core
  `diff_against_sync_state` (CLI) and the MCP server's
  `_diff_against_sync_state`, plus four regression tests (core, CLI
  text, CLI JSON, MCP) built on a real sync-then-diff repro.

## [0.41.3] — 2026-11-29 {#v0-41-3}

### Fixed {#v0-41-3-fixed}

- **`.docx` ingest silently dropped every file with the `office` extra
  installed.** MarkItDown >=0.1.9 pre-processes `word/document.xml` with
  BeautifulSoup, which strips the `w:` namespace prefixes, so mammoth
  then cannot find `w:body` and the conversion fails for any .docx. The
  office parser now retries a failed MarkItDown .docx conversion directly
  through mammoth (markdown for the page text; its HTML output for table
  structure), and reports the parser honestly as `mammoth` in the
  document meta. The fallback is .docx-only; a genuinely corrupt .docx
  still warns-and-skips with the original error.

## [0.41.2] — 2026-11-28 {#v0-41-2}

### Fixed {#v0-41-2-fixed}

- **CI red on the 0.41.1 release: `test_cli_diff_help` failed on every
  matrix job.** The test asserted the literal `--help` flags in the raw
  output, but Typer forces rich color on whenever `GITHUB_ACTIONS` is
  set, and its `OptionHighlighter` styles `--against` as two spans
  (`-` + `-against`), so the literal flag never occurs in the colored
  output. The test now strips ANSI codes before matching (the pattern
  already used for colored help/error output elsewhere), and a new
  `test_cli_diff_help_forced_color` regression test pins the colored
  path in-process.

## [0.41.1] — 2026-11-28 {#v0-41-1}

### Fixed {#v0-41-1-fixed}

- **CI red on the 0.41.0 release: website and man page still stated
  0.40.0.** The version bump updated `pyproject.toml`, the changelogs,
  README, and docs, but not the two version pins the packaging tests
  guard (`docs/site/index.html` "Latest release" + footer, and the
  `man/okfsmith.1` `.TH` header), so the packaging tests failed on
  every CI matrix job. Both now state 0.41.1, and the website's "KEPT
  CURRENT" section gains a `okfsmith diff` entry while the man page
  gains a `diff` command entry.

## [0.41.0] — 2026-11-28 {#v0-41-0}

### Added {#v0-41-0-added}

- **`okfsmith diff` CLI command:** the added/removed/changed comparison
  existed only as an MCP tool — a terminal user had no way to ask "what
  changed since the last sync?" without an MCP client. `okfsmith diff
  ./kb --against ./kb-backup` diffs against another bundle directory and
  `okfsmith diff ./kb` diffs against the `sync-state.json` snapshot from
  the last sync; `--format json` adds a machine-readable form for scripts
  and CI. The computation lives in the new pure-core module
  `okfsmith.core.diff` (no FastMCP, no Typer) so the CLI and the MCP tool
  agree on what "changed" means: same body-SHA-256/title comparison,
  same temporal notes on non-current rows, same trust rules for
  sync-state manifest paths (outside-root paths are never hashed or
  echoed, only counted). Without `--against` and without a usable
  snapshot it exits 1 with a clean `error [no-snapshot]` and a hint,
  never a traceback. Pinned by tests in `tests/test_cli_diff.py`;
  `docs/src/cli.md` documents the command, the README CLI table and
  `llms.txt` list it.

## [0.40.0] — 2026-11-27 {#v0-40-0}

### Added {#v0-40-0-added}

- **MCP server serves the bundled `okfsmith-build` skill over Skills over
  MCP:** `okfsmith mcp ./kb` declares the `io.modelcontextprotocol/skills`
  extension (SEP-2640, public beta 24 November 2026) in `server/discover`
  and answers `skills/list` / `skills/get`, with every skill file readable
  via `resources/read` at `skill://okfsmith-build/...` URIs and a complete
  manifest of SHA-256 digests and sizes — so a client that implements the
  extension (Claude Code >= 2.1.331, protocol 2026-07-28 or later)
  discovers the init-ingest-validate-serve playbook at connect time. The
  skill moved into the package (`src/okfsmith/skills/okfsmith-build/`) so
  the wheel ships it, and the MCP extra now requires `fastmcp>=4.2`; an
  older FastMCP, a missing skill directory, or an invalid bundled skill
  only logs a warning — the server still starts.

## [0.39.0] — 2026-11-26 {#v0-39-0}

### Added {#v0-39-0-added}

- **Dashboard validate and eval runs gain `as_of` temporal replay:**
  `POST /api/v1/validate/runs` and `POST /api/v1/eval/runs` accept an
  optional `as_of` (ISO-8601 date or datetime) in the JSON body — the
  dashboard analogue of `validate --as-of` / `eval --as-of`. A validate
  run replays the clock-dependent warnings (W006 staleness, W020 future
  `last_verified`) at that instant and an eval run replays retrieval at
  it; each run reports the instant used as `as_of`, and an unparseable
  value is a `400 bad-as-of` before any job is queued.

## [0.38.0] — 2026-11-25 {#v0-38-0}

### Added {#v0-38-0-added}

- **MCP server gains an explicit `--read-only` flag:** `okfsmith mcp
  ./kb --read-only` selects read-only mode explicitly — only the nine
  read tools are registered — so the mode is pinned in the launch
  command instead of relying on the default. Combined with
  `--allow-writes` it is a clean `error [conflicting-flags]`, never a
  traceback, and the same contradiction raises `ValueError` from
  `build_server` / `serve`. The stale `docs/src/mcp.md` line claiming
  the flag was "not currently implemented" is corrected, and the `mcp`
  flag table in `docs/src/cli.md` lists the new flag.

## [0.37.2] — 2026-11-24 {#v0-37-2}

### Added {#v0-37-2-added}

- **MCP `index` gains `as_of` temporal replay:** `index` was the last
  MCP read tool without one — an agent asking what the bundle believed
  on a past date got the present's answers on every entry, so a
  superseded policy read exactly like live knowledge. The new optional
  `as_of` (ISO-8601 date or datetime, last in the signature so historic
  positional calls keep working) replays each entry's temporal status
  at that instant instead of now — a non-current concept carries its
  status on its entry line (`_(superseded by `policy-v2`)_` /
  `_(expired)_` / `_(not yet valid)_`), and the replay instant is
  labeled (`_Replayed as of …._`) like the other read tools. Entries
  are annotated at now when no `as_of` is given, matching `list` and
  `diff`; entries whose link target is not a concept in the bundle,
  and every non-entry line, pass through unchanged, so a hand-written
  index is never rewritten, only annotated. A blank `as_of` is ignored
  (evaluates at now, as before); an unparseable one returns a clean
  error, never an exception — the same wording the other tools already
  return. Pinned by tests in `tests/test_mcp_expansion.py` (past/future
  replay, datetime form, invalid and blank values, non-entry
  pass-through, and a paging round trip carrying the replay label).

## [0.37.1] — 2026-11-23 {#v0-37-1}

### Fixed {#v0-37-1-fixed}

- **Dedup manifest race under concurrent ingest (security audit F1,
  CWE-362):** `record_ingested` did an unlocked load → mutate →
  `write_text` on `<bundle>/.okfsmith/manifest.json`, so two ingests
  into the same bundle running at once — the dashboard's 4-worker job
  pool, or a CLI ingest racing the dashboard — could lose each other's
  records (last write wins), and overlapping writes could tear the
  JSON, which `load_manifest` then silently degraded to empty: all
  dedup state for the bundle gone, and already-ingested files no
  longer recognized on re-ingest. The manifest read-modify-write now
  runs under a per-bundle lock (an in-process per-path lock plus an
  `O_CREAT | O_EXCL` lock file reclaimed with the sync lock's
  live-PID staleness discipline) and the write is atomic (temp file +
  `os.replace`). `unrecord_digest` takes the same lock, so a
  record/unrecord pair cannot lose updates either. Pinned by threaded
  regression tests in `tests/test_parsers.py` (barrier-released
  parallel rounds: no lost records, manifest always valid; both fail
  on the pre-fix code).
- **Dashboard `_sync_worker` published "done" before refreshing the
  registry:** the exact ordering 0.27.1 reversed in `_ingest_worker` —
  a client polling the sync job to `done` could immediately read the
  pre-refresh registry snapshot. `registry.refresh()` now runs before
  `job.finish(...)`, matching the ingest worker.

## [0.37.0] — 2026-11-23 {#v0-37-0}

### Added {#v0-37-0-added}

- **MCP `diff` gains `as_of` temporal replay:** `diff` was the last
  MCP read tool without one (`index` returns raw `index.md` text, so
  replay does not apply there) — every other read tool could replay
  validity and supersession at a past or future instant, but `diff`
  evaluated every temporal status at now, so an agent asking "what
  changed before this policy was superseded?" got the present's
  answers on every row: an added replacement read exactly like a live
  concept and a removed original read exactly like a current one. The
  new optional `as_of` (ISO-8601 date or datetime, last in the
  signature so historic positional calls keep working) replays each
  row's temporal status at that instant instead of now — an added,
  removed, or changed concept that is non-current at the instant
  carries its status on its row (`_(superseded by `policy-v2`)_` /
  `_(expired)_` / `_(not yet valid)_`), and the replay instant is
  labeled (`_Replayed as of …._`) like the other read tools. Removed
  concepts are evaluated against the combined supersession graph of
  both bundles, so a superseder that only exists in the current bundle
  still counts; in the sync-state mode a removed concept has no
  frontmatter on file, so its row carries no note. A blank `as_of` is
  ignored (evaluates at now, as before); an unparseable one returns a
  clean error, never an exception — the same wording the other tools
  already return. Pinned by tests in `tests/test_mcp_expansion.py`
  (`TestDiffAsOf`, both `against` and sync-state modes). Docs:
  `mcp.md`, `temporality.md`, and the MCP server README describe the
  replay (and the README gains the previously missing `diff` row);
  docs site rebuilt; website and man-page version strings move to 0.37.0.

## [0.36.0] — 2026-11-22 {#v0-36-0}

### Added {#v0-36-0-added}

- **MCP `neighbors` gains `as_of` temporal replay:** `list`, `search`,
  `get`, `traverse`, `provenance`, and `validate` could all replay
  validity and supersession at a past or future instant, but `neighbors`
  — the tool that shows a concept's outgoing links and incoming
  backlinks — evaluated every temporal status at now, so an agent asking
  "which concepts did this policy link to before it was superseded?" got
  the present's answers on every row: a link to a superseded concept read
  exactly like a link to a current one. The new optional `as_of`
  (ISO-8601 date or datetime, last in the signature so historic
  positional calls keep working) replays each row's temporal status at
  that instant instead of now — an outgoing target or incoming source
  that is non-current at the instant carries its status on its row
  (`_(superseded by `policy-v2`)_` / `_(expired)_` / `_(not yet valid)_`),
  the center concept carries a note line when it is non-current
  (`_Note: **policy-v1** is superseded by `policy-v2`._`), and the replay
  instant is labeled (`_Replayed as of …._`) like the other read tools.
  A blank `as_of` is ignored (evaluates at now, as before); an
  unparseable one returns a clean error, never an exception — the same
  wording the other tools already return. Pinned by tests in
  `tests/test_mcp.py` (`TestNeighborsAsOf`). Docs: `mcp.md`,
  `temporality.md`, and the MCP server README describe the replay;
  docs site rebuilt; website and man-page version strings move to 0.36.0.

## [0.35.0] — 2026-11-21 {#v0-35-0}

### Added {#v0-35-0-added}

- **New MCP `validate` tool — the MCP analogue of `okfsmith validate`:**
  `index`, `list`, `search`, `get`, `neighbors`, `traverse`, `provenance`,
  and `diff` could all read the bundle over MCP, but an agent connected
  over MCP could not check it — conformance (E001–E004) and the advisory
  warnings (W001–W020) were CLI-only, so an agent had to shell out to ask
  "is this bundle conformant?" The new read-only `validate` tool runs the
  same `okfsmith.validate.check` the CLI runs, over the same on-disk
  bundle, so the verdict never disagrees with the CLI's: a status line up
  top ("Conformant: no errors, no warnings." / "Conformant with N
  warning(s)." / "INVALID: …"), then `## Errors` / `## Warnings` sections
  with one row per finding (`code` — `file` — message), the concept count,
  and evidence-budget paging (`max_chunks` / `max_tokens` /
  `continuation_token`) like the other read tools. `strict` treats warnings
  as failures, like the CLI's `--strict` flag, and `as_of` (ISO-8601 date or
  datetime) replays the two clock-dependent warnings — W006 (content stale:
  `stale_after` has passed) and W020 (`last_verified` lies in the future) —
  at that instant instead of now, labeled "_Validated as of …._" like the
  CLI's line, so an audit can ask "was this bundle conformant, and stale,
  in June 2025?" A blank `as_of` is ignored (evaluates at now, as before);
  an unparseable one returns a clean error, never an exception — the same
  wording `list` / `search` / `get` already return. Pinned by tests in
  `tests/test_mcp.py` (`TestValidate`). Docs: `mcp.md`, `cli.md`,
  `temporality.md`, `skill.md`, and the MCP server README list the
  thirteenth tool (nine read tools now); docs site rebuilt; website and
  man-page version strings move to 0.35.0.

## [0.34.0] — 2026-11-20 {#v0-34-0}

### Added {#v0-34-0-added}

- **MCP `traverse` and `provenance` tools gain `as_of` temporal replay —
  the last MCP read tools to get it:** `search` and `list` could already
  replay at a past/future instant (0.30.0), `get` followed (0.31.0), and
  the CLI's `graph --as-of` (0.28.0) and the dashboard graph's `?as_of=`
  (0.29.0) could too — but the MCP `traverse` tool hid superseded
  concepts, sorted by currency, and annotated temporal notes all at
  *now*, and `provenance` stamped its temporal status line at *now* as
  well, so an agent walking the link graph or tracing a concept's
  provenance at a past date got the present's partitioning. Both tools
  now accept `as_of` (ISO-8601 date or datetime) as their last parameter
  and evaluate validity windows and supersession chains at that instant;
  the replay instant is labeled ("_Replayed as of …._") so a replay
  never reads as the present. A blank `as_of` is ignored (evaluates at
  now, as before); an unparseable one returns a clean error, never an
  exception — the same wording `list` / `search` / `get` already return.
  Pinned by tests in `tests/test_mcp.py` (`TestTraverseAsOf`,
  `TestProvenanceAsOf`).

## [0.33.0] — 2026-11-19 {#v0-33-0}

### Added {#v0-33-0-added}

- **`chat` gains `--as-of` temporal replay — the last interactive surface
  to get it:** `search`, `list`, `read`, `graph`, and `eval` could
  already replay at a past/future instant (0.28.0), the dashboard read
  endpoints could too (0.29.0), the MCP `list` / `get` tools followed
  (0.30.0 / 0.31.0), `validate` followed (0.32.0), and the dashboard
  chat session already accepted `as_of` — but the interactive CLI chat
  answered every question at *now*: its `/search` slash command had a
  per-query `--as-of`, yet the Q&A retrieval itself, `/list`, `/read`,
  `/validate`, and `/graph` had no session replay at all, so "what did
  the bundle say about refunds in October 2026?" had no answer in a
  chat session. `okfsmith chat ./kb --as-of 2026-10-01` now replays the
  whole session at that instant: answers, `/list`, `/read`, `/search`
  when it carries no `--as-of` of its own, `/validate`, and `/graph`
  evaluate validity windows and supersession chains at that instant
  instead of now (a per-query `--as-of` still wins over the session
  instant). The banner labels the replay instant ("Replaying as of
  …") and the no-match message does too, so an answer never reads as
  the present. A garbage `--as-of` is a usage error (exit 2), like the
  other replay flags. The session engine gains the same replay as
  `ChatSession(as_of=...)` / `run_chat(as_of=...)`, so programmatic
  callers can replay too without touching the CLI. Pinned by tests in
  `tests/test_chat_asof_replay.py`.

## [0.32.0] — 2026-11-18 {#v0-32-0}

### Added {#v0-32-0-added}

- **`validate` gains `--as-of` temporal replay — the last CLI surface
  to get it:** `search`, `list`, `read`, `graph`, and `eval` could
  already replay at a past/future instant (0.28.0), the dashboard read
  endpoints could too (0.29.0), and the MCP `list` / `get` tools
  followed (0.30.0 / 0.31.0) — but `validate` evaluated its two
  clock-dependent warnings only at *now*, so "was this bundle
  conformant, and stale, in June 2025?" had no answer. `okfsmith
  validate ./kb --as-of 2025-06-01` now evaluates W006 (content stale:
  `stale_after` has passed) and W020 (`last_verified` lies in the
  future) at that instant instead of now; every other rule is
  time-independent, so a replay changes only those two codes. The JSON
  envelope reports the evaluated instant as `as_of` when the flag is
  given (and omits the key otherwise, so plain output is byte-identical
  to before), and text output labels a replay ("Validated as of …") so
  it never reads as the present. A garbage `--as-of` is a usage error
  (exit 2), like the other replay flags. The validator library gains
  the same replay as `check(as_of=...)`, so `run_checks` callers can
  replay too without touching the CLI. Pinned by tests in
  `tests/test_cli_asof_replay.py` (`TestValidateAsOf`) and
  `tests/test_temporal.py` (`test_check_as_of_replays_clock_dependent_warnings`).

## [0.31.0] — 2026-11-17 {#v0-31-0}

### Added {#v0-31-0-added}

- **MCP `get` tool gains `as_of` temporal replay — and now flags
  non-current concepts:**
  `search` and `list` could already replay at a past/future instant
  (0.30.0), and the CLI's `read --as-of` (0.28.0) and the dashboard
  concept detail's `?as_of=` (0.29.0) could too — but the MCP `get`
  tool returned the document bare even for a superseded concept, so
  an agent reading one concept in full got no temporal status at all
  and no way to ask what the bundle believed about it at a past date.
  `get` now accepts `as_of` (ISO-8601 date or datetime) and evaluates
  validity windows and supersession chains at that instant; a
  non-current concept carries a note line under the document
  ("_Note: **policy-v1** is superseded by `policy-v2`._"), evaluated
  at the replay instant when one is given and at now otherwise, and
  the replay instant is labeled on the note (or on a "_Replayed as of
  …._" line when the concept is current at that instant), like the
  CLI's JSON envelope `as_of`. A blank `as_of` is ignored (evaluates
  at now, as before); an unparseable one returns a clean error, never
  an exception — the same wording `list` and `search` already return.
  The parameter sits last in the signature so historic positional
  calls keep working, and current concepts still read byte-identical
  to before. Pinned by tests in `tests/test_mcp.py` (`TestGetAsOf`).

## [0.30.0] — 2026-11-16 {#v0-30-0}

### Added {#v0-30-0-added}

- **MCP `list` tool gains `as_of` temporal replay:**
  `search` could already replay at a past/future instant, and the CLI's
  `list --as-of` (0.28.0) and the dashboard listing's `?as_of=` (0.29.0)
  could too — but the MCP `list` tool evaluated temporal status only
  at *now*, so an agent asking "what did the bundle believe in October
  2026?" got the present's answers on every row. `list` now accepts
  `as_of` (ISO-8601 date or datetime) and evaluates validity windows
  and supersession chains at that instant; the listing title reports
  the evaluated instant ("Concepts (N), as of ..."), like the CLI's
  JSON envelope `as_of`. A blank `as_of` is ignored (evaluates at now,
  as before); an unparseable one returns a clean error, never an
  exception — the same wording `search` already returns. The parameter
  sits last in the signature so historic positional calls keep working.
  Pinned by tests in `tests/test_mcp.py` (`TestListAsOf`).

## [0.29.0] — 2026-11-15 {#v0-29-0}

### Added {#v0-29-0-added}

- **Dashboard read endpoints gain `?as-of=` temporal replay:**
  `GET /api/v1/search` (and `/snapshot`) could already replay at a
  past/future instant, but the concepts listing
  (`GET /api/v1/bundles/{id}/concepts`), the concept detail
  (`GET /api/v1/bundles/{id}/concepts/{concept_id}`), and the graph
  (`GET /api/v1/bundles/{id}/graph`) evaluated temporal status only
  at *now* — "what did the bundle believe in October 2026?" had no
  answer there, even though the CLI's `list` / `read` / `graph`
  gained `--as-of` in 0.28.0. All three now accept `?as_of=` (ISO-8601
  date or datetime) and evaluate validity windows and supersession
  chains at that instant; each envelope reports the evaluated instant
  as `as_of`, like `/search`. A blank `as_of` is ignored (evaluates
  at now, as before); an unparseable one is a `400 bad-as-of`, the
  same error the search endpoint already returns. The shared parsing
  now lives in one helper (`_replay_at`), which `/search` uses too.
  Pinned by tests in `tests/test_dashboard_api.py`
  (`TestReadEndpointsAsOfReplay`).

## [0.28.1] — 2026-11-14 {#v0-28-1}

### Fixed {#v0-28-1-fixed}

- **CI-only test failure in the 0.28.0 replay tests:** the
  invalid-`--as-of` test asserted the `BadParameter` wording verbatim,
  but on GitHub Actions Typer colorizes and wraps its rich error
  panel (it forces terminal output when `GITHUB_ACTIONS` is set), so
  the plain substring never matched — 1 of 12 CI test jobs failed
  while the suite passed locally (`TERM=dumb` disables color there).
  The test now strips ANSI escapes and collapses whitespace before
  asserting the wording. No shipped code changed; the 0.28.0 feature
  itself was already green everywhere else (install-check and Pages
  passed on the 0.28.0 commit).

## [0.28.0] — 2026-11-14 {#v0-28-0}

### Added {#v0-28-0-added}

- **`list`, `read`, and `graph` gain `--as-of` temporal replay:**
  `search` / `eval` / chat / MCP could already replay at a past/future
  instant, but the other three inventory surfaces evaluated temporal
  status only at *now* — "what did the bundle believe in 2019?" had no
  answer there. Now `okfsmith list ./kb --as-of 2025-06-01`,
  `okfsmith read ./kb <id> --as-of 2025-06-01`, and
  `okfsmith graph ./kb --as-of 2025-06-01` evaluate validity windows
  and supersession chains at that instant in every output format
  (text, JSON, Mermaid, and the HTML viewer). Each JSON envelope
  reports the evaluated instant as `as_of` (like `search`), and the
  HTML viewer labels a replay ("as of …") in its header stats so a
  replayed viewer never reads as the present; without the flag the
  viewer keeps its exact previous stats line. A garbage `--as-of`
  value is a usage error (exit 2), like `search` / `eval`. The shared
  `--as-of` parsing now lives in one helper (`_parse_as_of`), which
  also accepts Typer's `OptionInfo` sentinel so chat's `/list` and
  `/read` — which call the commands directly — keep working. Pinned
  by tests in `tests/test_cli_asof_replay.py`.

## [0.27.1] — 2026-11-13 {#v0-27-1}

### Fixed {#v0-27-1-fixed}

- **Ingest job reported "done" before its junk-bundle cleanup ran** —
  a zero-concept upload to a new bundle finished the job and only
  then removed the just-created empty directory, so a poller could
  observe "done" while the junk directory was still on disk (seen
  once on CI, ubuntu-latest / Python 3.13). The cleanup and registry
  refresh now run before `job.finish(...)`, so "done" is only
  published once the workspace is in its final state.

## [0.27.0] — 2026-11-13 {#v0-27-0}

### Added {#v0-27-0-added}

- **Viz HTML graph shows temporal status** — the interactive viewer
  (`okfsmith graph --format html`) is the last surface to carry the
  temporal status the other surfaces already show. Nodes carry
  `temporal_status` and `superseded_by`; non-current nodes are struck
  through on the canvas (a shape channel, never color alone), get a
  temporal badge in the detail panel, are counted in the header
  stats, and are named in the screen-reader concept list. Plain
  bundles show no non-current count and no strike-through legend row.

## [0.26.0] — 2026-11-12 {#v0-26-0}

### Added {#v0-26-0-added}

- **Graph nodes show temporal status** — `okfsmith graph` now carries
  the same temporal status the `search` / `list` / `read` surfaces
  (and the dashboard graph API) already show. JSON nodes carry
  `temporal_status` and `superseded_by`; the text report lists
  non-current concepts; Mermaid labels mark them. Plain bundles print
  byte-identical output to before.

## [0.25.2] — 2026-11-11 {#v0-25-2}

### Fixed {#v0-25-2-fixed}

- **Docs-changelog checker tests failed on macOS/Windows** — the tmp
  fixtures used `CHANGELOG.md` and `changelog.md`, which are the same
  file on case-insensitive filesystems. Fixtures now use distinct
  basenames (`root-changelog.md` / `docs-changelog.md`).

## [0.25.1] — 2026-11-11 {#v0-25-1}

### Fixed {#v0-25-1-fixed}

- **Docs changelog backfill** — the docs changelog listed only 9 of
  the 55 released versions, jumping from 0.25.0 straight to 0.7.1.
  All 56 versions (55 released + docs-only 0.4.0) are now present.

### Added {#v0-25-1-added}

- **CI check that the docs changelog stays complete** — a new
  `scripts/check_docs_changelog.py` fails the build if any version
  in root `CHANGELOG.md` is missing from `docs/src/changelog.md`.

## [0.25.0] — 2026-11-10 {#v0-25-0}

### Added {#v0-25-0-added}

- **MCP `search` hits and `list` rows show temporal status** — a
  non-current row now reads `_(superseded by `<id>`)_`,
  `_(expired)_`, or `_(not yet valid)_`, evaluated at the `as_of`
  replay instant when one is given. Previously a superseded
  concept revealed with `include_superseded=True`, or listed
  outright, read exactly like a current one.

## [0.24.0] — 2026-11-09 {#v0-24-0}

### Added {#v0-24-0-added}

- **Graph nodes show temporal status:** `GET /api/v1/bundles/{id}/graph`
  now returns the same explicit `temporal_status` and `superseded_by`
  per node that the concepts listing, the concept detail endpoint, and
  the `/search` hits already carry, evaluated at now through the shared
  supersession index — and the dashboard graph canvas rings a
  non-current node (superseded, expired, or not yet valid) with a dashed
  outline, explained by a "not current" legend entry.

## [0.23.0] — 2026-11-08 {#v0-23-0}

### Added {#v0-23-0-added}

- **Concepts listing rows show temporal status:** `GET
  /api/v1/bundles/{id}/concepts` now returns the same explicit
  `temporal_status` and `superseded_by` per item that the `/search` hits
  and the concept detail endpoint already carry, evaluated at now
  through the shared supersession index — and the dashboard chat's
  `/search` and `/list` slash commands pass both fields through to their
  citation chips.

## [0.22.0] — 2026-11-07 {#v0-22-0}

### Added {#v0-22-0-added}

- **Chat citation chips show their concept's sources:** `GET
  /api/v1/search` now returns the same explicit `sources` list per hit
  that the concepts listing, the concept detail endpoint, and the chat
  message citations already carry, and the dashboard chat's `/search`
  and `/list` slash commands pass it through to their citation chips
  instead of building them with a hardcoded `sources: []`.

## [0.21.0] — 2026-11-06 {#v0-21-0}

### Added {#v0-21-0-added}

- **Dashboard concept detail views show temporal status:** `GET
  /api/v1/bundles/{id}/concepts/{concept_id}` now returns the same
  explicit `temporal_status` and `superseded_by` fields the `/search`
  hits already carry, evaluated at now through the shared supersession
  index — and both detail views (the Explore graph's detail panel and
  the concept modal opened from a search hit) pill it in the meta row.

## [0.20.1] — 2026-11-05 {#v0-20-1}

### Fixed {#v0-20-1-fixed}

- **Man page version pin missed in 0.20.0:** the 0.20.0 release bumped
  `pyproject.toml` and the project website but not `man/okfsmith.1`, so
  `test_man_page_states_current_version` failed and CI went red on the
  release commit (the man page also ships in the sdist, so the published
  0.20.0 sdist carried the stale header).

## [0.20.0] — 2026-11-05 {#v0-20-0}

### Added {#v0-20-0-added}

- **Dashboard Explore search gains an "Include superseded" toggle:**
  `GET /api/v1/search` has hidden superseded matches by default since
  the temporal replay landed, reporting them only as a
  `superseded_hidden` count — but the Explore page neither passed the
  API's `?include_superseded=` flag nor read that count, so a search
  whose only matches were superseded looked like it matched nothing, and
  those matches were unreachable from the dashboard without the CLI or
  chat.

## [0.19.0] — 2026-11-04 {#v0-19-0}

### Added {#v0-19-0-added}

- **Dashboard concept detail views show trust tier and type:** `GET
  /api/v1/bundles/{id}/concepts/{concept_id}` now returns the same
  explicit `trust_tier` and `type` fields the listing and `/search`
  responses already carry, and both detail views — the Explore graph's
  detail panel and the concept modal opened from a search hit — pill the
  real trust tier (`human-reviewed` green, `machine-confirmed` amber,
  `unverified` muted) and show the type next to it.

## [0.18.0] — 2026-11-03 {#v0-18-0}

### Added {#v0-18-0-added}

- **Dashboard Explore search gains type and trust-tier filters:** `GET
  /api/v1/search` has accepted `?type=` / `?trust_tier=` since 0.14 (the
  dashboard analogue of `okfsmith search --type` / `--tier`), but the
  Explore page never exposed them, so narrowing a search meant
  re-running it on the CLI or in chat.

## [0.17.1] — 2026-11-02 {#v0-17-1}

### Fixed {#v0-17-1-fixed}

- **Dashboard Explore search hits showed an "unknown" trust pill:** the
  hit row rendered `tierPill(r.tier)`, but `GET /api/v1/search` never
  returns a `tier` field — its trust field is `trust_tier` (`tier` is
  the high/medium/low recency bucket the concept endpoints return).

## [0.17.0] — 2026-11-01 {#v0-17-0}

### Added {#v0-17-0-added}

- **Chat `/list` gains `--type` and `--tier` filters (inventory filter
  parity):** the chat listing was the only concept-inventory surface
  that could not narrow at all — `okfsmith list --type` / `--tier`, the
  MCP `list` tool's `filter_type` / `tier_filter`, and the dashboard
  listing's `?type=` / `?trust_tier=` already could — so browsing a
  large bundle from the REPL meant paging through everything.

## [0.16.0] — 2026-10-31 {#v0-16-0}

### Added {#v0-16-0-added}

- **MCP `list` tool gains a `tier_filter` parameter (inventory filter
  parity):** the MCP `list` tool was the only concept-inventory surface
  that could not narrow by trust tier — `okfsmith list --tier` and the
  dashboard listing's `?trust_tier=` already could, and the MCP `search`
  tool already had `tier_filter` — so an agent listing a bundle could
  not ask for just the human-reviewed (or just the unverified) concepts
  without fetching the whole inventory and filtering itself.

## [0.15.0] — 2026-10-30 {#v0-15-0}

### Added {#v0-15-0-added}

- **Dashboard concept listing gains type and trust-tier filters:** `GET
  /api/v1/bundles/{id}/concepts` was the only concept-inventory surface
  that could not narrow by frontmatter `type` or trust tier — `okfsmith
  list --type` / `--tier` and the MCP `list` tool's `filter_type`
  already could — and it did not even report those two fields, so a
  dashboard client could not show them without an extra call per
  concept.

### Fixed {#v0-15-0-fixed}

- **Project website dashboard caption no longer claims a version the
  screenshot does not show:** the caption under the dashboard screenshot
  said "The screenshot shows okfsmith v0.8.7", but the screenshot itself
  carries a v0.8.6 badge.

## [0.14.0] — 2026-10-29 {#v0-14-0}

### Added {#v0-14-0-added}

- **Dashboard search hits now carry type, trust tier, and temporal
  status:** `GET /api/v1/search` results previously returned only
  `bundle_id`, `concept_id`, `title`, `snippet`, and `score` — a
  dashboard client could not tell a current hit from a superseded,
  expired, or future one, or show its type/tier, without an extra call
  per hit, while `okfsmith search --format json` already reported all of
  it.

## [0.13.0] — 2026-10-28 {#v0-13-0}

### Added {#v0-13-0-added}

- **Chat REPL `/search` gains `--limit` / `-n` (limit parity):** the
  chat was the only one of the four search interfaces without a result
  cap — the CLI has `-n` / `--limit`, the MCP `search` tool has `limit`,
  and the dashboard search has `?limit=`, but chat hardcoded 10 results.

## [0.12.1] — 2026-10-27 {#v0-12-1}

### Fixed {#v0-12-1-fixed}

- **Man page and project website now state the current release:** the
  0.12.0 release bumped `pyproject.toml` but left `man/okfsmith.1`
  ("okfsmith 0.11.1") and `docs/site/index.html` ("Latest release
  v0.11.1") stale, which the `test_packaging.py` version pins caught as
  a CI failure on the 0.12.0 commit.

## [0.12.0] — 2026-10-27 {#v0-12-0}

### Added {#v0-12-0-added}

- **Type/tier filter parity across all four search interfaces:** the
  CLI's `search --type` / `--tier` flags (and their filter-before-limit
  semantics from 0.11.1) now exist everywhere else too — the MCP
  `search` tool gains `type_filter` / `tier_filter` parameters, the chat
  REPL's `/search` gains `--type` / `--tier` flags (either form,
  anywhere in the argument, like `--as-of`), and the dashboard `GET
  /api/v1/search` gains `?type=` / `?trust_tier=` query parameters.

## [0.11.1] — 2026-10-26 {#v0-11-1}

### Fixed {#v0-11-1-fixed}

- **`search --type` / `--tier` filters no longer lose matches below the
  `--limit` cut:** the filters used to apply *after* results were
  truncated to `--limit`, so `search ./kb refund --type guide -n 1`
  returned nothing when the only guide ranked second.

## [0.11.0] — 2026-10-25 {#v0-11-0}

### Added {#v0-11-0-added}

- **Chat REPL `/search` gains temporal replay (`--as-of`,
  `--include-superseded`):** the chat slash command now accepts the same
  temporal query flags as `okfsmith search --as-of` /
  `--include-superseded`, the MCP `search` tool's `as_of`, and the
  dashboard `GET /api/v1/search` — completing temporal-replay parity
  across all four search interfaces (the 0.10.0 notes claimed four-way
  parity, but chat's `/search` never actually accepted the flags).

## [0.10.0] — 2026-10-24 {#v0-10-0}

### Added {#v0-10-0-added}

- **Dashboard `GET /api/v1/search` gains `as_of` temporal replay and
  `include_superseded`:** the dashboard search endpoint now accepts the
  same temporal query parameters as `okfsmith search --as-of` /
  `--include-superseded` and the MCP `search` tool's `as_of` —
  completing temporal-replay parity across all four interfaces (CLI,
  chat, MCP, dashboard).

## [0.9.0] — 2026-10-23 {#v0-9-0}

### Added {#v0-9-0-added}

- **MCP `search` tool gains `as_of` temporal replay:** the MCP server's
  `search` tool now accepts an `as_of` parameter (ISO-8601 date or
  datetime) — the MCP analogue of the CLI's `--as-of` flag.

## [0.8.7] — 2026-10-22 {#v0-8-7}

### Fixed {#v0-8-7-fixed}

- **Dashboard `GET /api/v1/sync/sources` docstring drift:** the
  endpoint's contract docstring promised a `never` source status that
  the code never emits (only `ok`, `stale`, and `error` are possible).

### Added {#v0-8-7-added}

- **`tests/test_dashboard_sync_sources.py`:** status-contract coverage
  for `GET /api/v1/sync/sources` — previously only the empty-sources
  shape was asserted.

## [0.8.6] — 2026-10-21 {#v0-8-6}

### Fixed {#v0-8-6-fixed}

- **CI-only test fix (no runtime changes):**
  `test_cli_min_chars_requires_no_llm` asserted on the raw text of
  Typer's rich error panel; on CI the panel is color-styled (ANSI) and
  wrapped, so the exact phrase never matched and every matrix job went
  red for 0.8.5.

## [0.8.5] — 2026-10-21 {#v0-8-5}

Six fixes from an external hands-on review of the offline (`--no-llm`)
path — an independent tester installed the package and ran the pipeline
in a sandbox; every finding below was reproduced against the code before
being fixed.

### Fixed {#v0-8-5-fixed}

- **Offline concepts were stamped with a stale version:** `generated.by`
  on every `--no-llm` concept read `okfsmith/0.2.0` (a hardcoded literal
  in `parsers/ingest_no_llm.py`) regardless of the installed release.

- **PDFs now split into sections:** the PDF parser rebuilds page text
  from liteparse's font structure — lines set in a larger or bold font
  become ATX headings, so sectioning splits a multi-section PDF into one
  concept per section instead of a single document-wide concept.

- **Offline graph is no longer empty:** each `--no-llm` concept now ends
  with a `## See also` section linking its sibling sections of the same
  document — the previous/next section, plus any section whose title the
  section's text mentions.

- **Offline descriptions are section-specific:** the frontmatter
  `description` is derived from the section's own text (first meaningful
  sentence, trimmed) instead of one identical line — "Draft concept
  extracted without LLM; needs review" — on every concept.

### Added {#v0-8-5-added}

- **`--min-chars N` on `ingest` and `sync`:** the stub-prevention
  threshold (sources under ~1000 total characters produce no concepts)
  is now overridable.

- **`sources[]` in offline concepts:** `--no-llm` concepts now emit the
  same `sources[]` frontmatter the LLM pipeline produces — one entry
  citing the source document, page-pinned from the section's page span —
  plus `source_digest` with the source file's SHA-256 when the caller
  computed one (CLI ingest and the dashboard do).

### Tests {#v0-8-5-tests}

- New `tests/test_offline_review_fixes.py` (21 tests) pins all six
  fixes, including a multi-section styled-PDF fixture, `--min-chars`
  CLI/dry-run/sync behaviour, validator cleanliness of offline bundles
  (no W001/W005/W008/W015), and graph edges from offline links.

- `test_ingest_no_llm_draft_shape` updated for derived descriptions; the
  dashboard concepts-filter test now queries a body-only term (linked
  titles are body content and legitimately match).

## [0.8.4] — 2026-10-21 {#v0-8-4}

### Fixed {#v0-8-4-fixed}

- **Dashboard launch-token docs corrected:** the launch flow moved from
  a `?token=` query parameter to a `#token=` URL fragment (fragments are
  never sent to the server and never land on a browser's command line),
  but the module docstrings in `dashboard/server.py`,
  `cli/dashboard_cmd.py`, and `dashboard/auth.py` still described the
  old query-parameter flow.

### Added {#v0-8-4-added}

- **Auth-contract unit tests:** new `tests/test_dashboard_auth.py` (9
  tests) pins `TokenAuth.check` edge cases the HTTP tests don't reach —
  case-insensitive `Bearer` scheme, whitespace trimming, a failed
  `?token=` attempt not burning the single use, the query burn not
  breaking the bearer path, and the 401 response shape
  (`WWW-Authenticate: Bearer`).

## [0.8.3] — 2026-10-20 {#v0-8-3}

### Fixed {#v0-8-3-fixed}

- **Ingest embedding calls cut ~8x with `--embeddings`:** the
  embedding-similarity duplicate check re-embedded *every* existing
  concept's title+body for *every* new section (S sections × M existing
  concepts = S×M wasted embedding API calls).

## [0.8.2] — 2026-10-17 {#v0-8-2}

### Fixed {#v0-8-2-fixed}

- **CI fix (take 2):** the 0.8.1 fix for
  `test_ingest_embeddings_rejected_with_no_llm` (wide panel via
  `COLUMNS=200`) was not sufficient: when color is enabled — as on CI —
  typer's rich error panel highlights option names with ANSI styles
  *inside* the words (`--embeddings` renders as styled `-` +
  `-embeddings`), so the plain-text substring never matches.

## [0.8.1] — 2026-10-17 {#v0-8-1}

### Fixed {#v0-8-1-fixed}

- **CI fix:** `test_ingest_embeddings_rejected_with_no_llm` asserted on
  the `--embeddings`/`--no-llm` usage-error text, but rich wraps the
  error panel to the terminal width — on CI's narrow non-tty the message
  wrapped mid-phrase and the substring check failed on all 12 matrix
  jobs.

## [0.8.0] — 2026-10-17 {#v0-8-0}

### Added {#v0-8-0-added}

- **Opt-in embedding-similarity duplicate detection for ingest**
  (`okfsmith ingest --embeddings openai`, or `OKFSMITH_EMBEDDINGS`):
  after the existing exact-title, same-resource, and stemmed-token
  title-similarity checks, a new branch embeds each new concept's
  title+body via any OpenAI-compatible `/embeddings` endpoint and merges
  the best existing concept at cosine similarity ≥ 0.87 — catching
  paraphrases the offline checks miss ("How to sync your vault" vs
  "Vault synchronization guide").

- Docs: `docs/OVERVIEW.md` (Link step), `docs/commands.md` (ingest
  flags), and `docs/llm.md` (new "Embedding similarity" section)
  describe the feature truthfully; the old "v1 TODO, not yet
  implemented" note is gone.

## [0.7.15] — 2026-10-16 {#v0-7-15}

### Added {#v0-7-15-added}

Together with the existing suite, `core/sync.py` is now at 96% line
coverage and `dashboard/settings.py` at 100%.

- **Regression tests pinning the 0.7.13 security hardening:** the
  sync-lock module's concurrency safety invariants now have dedicated
  coverage in `tests/test_sync_lock_safety.py` (22 tests): a lock naming
  a live PID is never reclaimed no matter its age, a dead-PID lock is
  reclaimed only once older than 10 minutes, and the releaser removes
  the lock only when it still names our own PID.

- **`tests/test_dashboard_settings.py` (6 tests)** for the
  lock-protected `DashboardSettings` store:
  `update`/`get`/`snapshot`/`clear` contract, snapshot-copy isolation,
  concurrent-update safety, and — the audit invariant — `os.environ` is
  never mutated by settings overrides.

## [0.7.14] — 2026-10-15 {#v0-7-14}

### Fixed {#v0-7-14-fixed}

- **MCP server no longer serves a stale index until restart:** every
  read tool (`index`, `list`, `search`, `get`, `neighbors`, `traverse`,
  `provenance`, `diff`) now re-checks a cheap on-disk fingerprint (file
  path, size, mtime per `*.md`) before serving and reloads the bundle —
  rebuilding the supersession index — whenever a concept was added,
  edited, or deleted by the CLI or any other process after the server
  started.

## [0.7.13] — 2026-10-15 {#v0-7-13}

### Security {#v0-7-13-security}

This release fixes 10 findings from an independent security audit of the
0.7.12 codebase (trust-tier integrity, secrets handling, concurrency,
authentication, and input validation).

- **CRITICAL — `_inject_backlinks` no longer mutates `human-reviewed`
  concepts:** retroactive backlink injection now skips concepts whose
  trust tier is `human-reviewed`, so ingesting an untrusted document can
  no longer append LLM-generated text to a human-verified concept while
  its badge remains.

- **MCP server is read-only by default:** `okfsmith mcp` now registers
  only the 8 read tools unless `--allow-writes` is passed, and
  `downgrade_trust=true` from an agent is rejected unless
  `--allow-trust-downgrade` is given by the server operator.

- **Dashboard settings no longer mutate process-global `os.environ`:**
  `PUT /api/v1/settings` writes to a lock-protected in-memory store on
  `app.state`; background jobs receive an immutable config snapshot, so
  a settings change can no longer race a running ingest/sync/eval job.

- **`OPENAI_API_KEY` is now provider-scoped and cleartext HTTP is
  blocked:** the legacy key falls back only for `provider == "openai"`,
  and `OpenAICompatibleBackend` raises `LLMError` instead of sending an
  API key over non-loopback `http://`.

- **`sync.lock` never steals a live lock:** a lock naming a live PID is
  no longer treated as stale, whatever its age; reclamation now requires
  a dead (or unreadable) PID *and* age > 10 minutes.

- **MCP network transports require a token:** `--transport sse` /
  `streamable-http` now enforce a per-launch bearer token
  (`--auth-token` / `OKFSMITH_MCP_TOKEN` / auto-generated and printed
  once).

- **Dashboard bootstrap token moved to URL fragment:** the launch URL is
  now `#token=...` instead of `?token=...`, so the token no longer
  appears in the OS process table; the frontend sends it as an
  `Authorization` header.

- **Re-ingest stamps `supersedes`:** when plain `ingest` creates a
  `-2`/`-3` suffixed duplicate, the new concept's frontmatter records
  `supersedes: [<old id>]` so the temporal model demotes the stale
  version in search/RAG.

- **`eval/golden.json` size caps:** `load_golden_set()` now refuses
  files over 5 MiB (`golden-too-large`) and sets over 1,000 questions
  (`golden-too-many`).

- **History file permissions + single version source:** `~/.okfsmith` is
  `0o700` and the history file `0o600`; `__version__` now comes from
  `importlib.metadata` instead of a second hardcoded string.

## [0.7.12] — 2026-10-14 {#v0-7-12}

### Fixed {#v0-7-12-fixed}

- **Validator now honors the M28 frontmatter size guard like the bundle
  loader:** a frontmatter block larger than 20,000 lines or 1,000,000
  characters is treated as unparseable (E001) instead of being parsed
  normally.

## [0.7.11] — 2026-10-13 {#v0-7-11}

### Fixed {#v0-7-11-fixed}

- **Validator no longer fails BOM-prefixed concepts with E001:** the
  frontmatter splitter (`_split_frontmatter`) saw a leading UTF-8 BOM
  (`"\ufeff---"`) as the first line and — because `str.strip()` does not
  remove U+FEFF — concluded the file had no frontmatter block, emitting
  a hard E001 ("no parseable YAML frontmatter block found"), while the
  bundle loader (`parse_frontmatter`, rule L22) has always stripped the
  BOM and loaded the concept fine.

## [0.7.10] — 2026-10-12 {#v0-7-10}

### Fixed {#v0-7-10-fixed}

- **W017 no longer warns on valid same-day afternoon windows:** the
  validator's empty-window check compared
  `parse_temporal(valid_until)`'s midnight with
  `parse_temporal(valid_from)`, while the retrieval engine evaluates a
  date-only `valid_until` with inclusive end-of-day semantics
  (`_parse_window_end`: the whole day through 23:59:59.999999 UTC).

## [0.7.9] — 2026-10-11 {#v0-7-9}

### Fixed {#v0-7-9-fixed}

- **Validator rejected valid concepts containing an indented `---`
  line:** the validator's frontmatter splitter closed the frontmatter
  block at *any* line that looked like `---`, while the bundle loader
  (rule M24) only accepts a closing fence at column 0 — an indented
  `---` inside a YAML block scalar is content, not a fence.

## [0.7.8] — 2026-10-10 {#v0-7-8}

### Fixed {#v0-7-8-fixed}

- **MCP documentation described a read-only server that no longer
  exists:** `docs/src/mcp.md` (and the built `docs/mcp.html` /
  `llms.txt`) called `okfsmith mcp` a "read-only MCP server", promised
  "your bundle is never modified", said it "exposes eight tools", and
  closed with "The server is fully **read-only** — there is no tool that
  writes, edits, or deletes concepts… without fear." All of that has
  been false since the governed write-back tools shipped in 0.4.1.

## [0.7.7] — 2026-10-09 {#v0-7-7}

### Fixed {#v0-7-7-fixed}

- **Public pages stated a release that was no longer current:** the
  project website (`docs/site/index.html`) said "Latest release v0.6.0"
  in its PyPI card and "okfsmith v0.6.0" in the footer, and the man page
  (`man/okfsmith.1`) still carried "okfsmith 0.1.0" in its `.TH` header
  — while the shipped package was already at 0.7.6.

## [0.7.6] — 2026-10-08 {#v0-7-6}

### Fixed {#v0-7-6-fixed}

- **Dashboard missing-deps hint named pre-0.6.1 dependency pins:** when
  the dashboard extras were missing, `okfsmith dashboard` told users to
  run `pip install "fastapi>=0.110,<0.122" "uvicorn>=0.29,<0.32"` —
  ranges entirely below the floors this package has declared since 0.6.1
  (`fastapi>=0.122,<0.143`, `uvicorn>=0.35,<0.55`), and the `<0.122`
  line pulls the starlette 0.50.x releases the 0.6.1 floor raise was
  made to escape.

## [0.7.5] — 2026-10-07 {#v0-7-5}

### Fixed {#v0-7-5-fixed}

- **Dashboard port probe gives the correct answer on Windows:**
  `find_free_port` probed with `SO_REUSEADDR`, which on Windows lets a
  probe bind a port another process is already listening on — so an
  occupied port was reported as free and `serve()` would then fail when
  uvicorn tried to bind it.

## [0.7.4] — 2026-10-07 {#v0-7-4}

### Fixed {#v0-7-4-fixed}

- **Dashboard launch no longer crashes at the top of the port range:**
  `find_free_port` scanned upward without bound, so when port 65535 was
  occupied the scan walked past the last valid port and died with a raw
  `OverflowError: bind(): port must be 0-65535` traceback.

### Added {#v0-7-4-added}

- **Test coverage for the dashboard launch layer:**
  `tests/test_dashboard_launch.py` (17 tests) pins `find_free_port`
  (free/occupied/exhausted/out-of-range), `serve` (loopback-only bind,
  access-log-off token hygiene, `--no-open`, browser-failure fallback,
  occupied-port fallback message), and the `dashboard` command's error
  exits (bad port, bad dir, missing deps, start failure).

## [0.7.3] — 2026-10-06 {#v0-7-3}

### Fixed {#v0-7-3-fixed}

- **Search index builds ~2x faster (stemmer memoization):** the BM25
  stemmer is a pure function called once per token, but token
  vocabularies repeat heavily, so `SearchIndex.from_bundle` re-ran the
  suffix-stripping logic ~millions of times per build — profiling showed
  `stem()` dominating index-construction time (6M+ `endswith` calls for
  5,000 concepts).

## [0.7.2] — 2026-10-05 {#v0-7-2}

### Added {#v0-7-2-added}

- **Test coverage for the dashboard background-job manager:** the SSE
  job infrastructure (`okfsmith.dashboard.jobs` — `Job` lifecycle, step
  timing, terminal `{"status": ...}` publication, `JobManager`
  submit/evict/list, `sse_format`, `new_id`) previously had a single
  retention test; it is now pinned by `tests/test_dashboard_jobs.py` (22
  tests).

## [0.7.1] — 2026-10-04 {#v0-7-1}

### Fixed {#v0-7-1-fixed}

- **Shared section-concept link resolution for `graph` and W001** — links
  written in a per-section concept (id `doc/section`) are relative to the
  source *document*, but only the dashboard's Explore graph applied that
  rule — `okfsmith graph` reported such links as dead and `validate` raised
  a spurious W001. The rule now lives in the shared `okfsmith.links`
  resolver, so `graph`, the dashboard graph, and W001 agree: a target naming
  a whole document split into sections resolves to its primary section
  concept. Genuinely broken links are still dead.

## [0.7.0] — 2026-10-03 {#v0-7-0}

### Added {#v0-7-0-added}

- **Native Anthropic Messages API backend** — `--provider anthropic`
  (or just `ANTHROPIC_API_KEY` with nothing else configured) now speaks
  Anthropic's native API directly: no OpenAI-compatible proxy needed.
  Default model `claude-haiku-4-5`; system prompts use the API's native
  `system` parameter.

## [0.6.1] — 2026-10-01 {#v0-6-1}

### Fixed {#v0-6-1-fixed}

- **CI audit gate red: dependency security floors.** The `pip-audit`
  step in CI failed on published advisories: `fastmcp` 2.13.0.2
  (PYSEC-2026-2474, PYSEC-2026-2475, PYSEC-2026-2476,
  GHSA-rcfx-77hg-w2wv) and `starlette` 0.50.x (PYSEC-2026-161,
  PYSEC-2026-248, PYSEC-2026-249, PYSEC-2026-2280, PYSEC-2026-2281).

## [0.6.0] — 2026-10-01 {#v0-6-0}

### Added {#v0-6-0-added}

- **Similarity-based entity resolution in the extraction pipeline:**
  dedup (`_find_duplicate`) gains a third branch after exact
  normalized-title match and same-resource match — a Jaccard coefficient
  over stemmed title tokens (`title_similarity`, reusing the search
  module's tokenizer + stemmer), merging candidates at similarity ≥ 0.8
  with deterministic id tie-breaking.

## [0.5.2] — 2026-09-29 {#v0-5-2}

### Fixed {#v0-5-2-fixed}

- **Dashboard frontend missing from the PyPI wheel** — the 0.5.1 wheel
  shipped only the dashboard's Python files, so a pip-installed
  `okfsmith dashboard` showed the "frontend bundle has not been built yet"
  placeholder instead of the SPA. The `okfsmith/dashboard/static/*` bundle
  now ships in wheels and sdists, guarded by regression tests.

## [0.5.1] — 2026-09-28 {#v0-5-1}

### Fixed {#v0-5-1-fixed}

- **Knowledge-graph edge resolution for section concepts** — when a
  document is split into per-section concepts (id `doc/section`),
  markdown links in those concepts are relative to the source
  *document*, but the resolver treated the id as a file path, so the
  Explore graph silently dropped edges for interlinked documents. Links
  now resolve to the target document's primary section concept;
  genuinely broken links are still marked dead.

## [0.5.0] — 2026-09-28 {#v0-5-0}

### Added {#v0-5-0-added}

- **Web dashboard (`okfsmith dashboard`)** — a local-first web UI covering
  all ten product areas: Overview, Ingest (drag-and-drop with live
  parse → chunk → embed → validate → index progress), Explore
  (interactive knowledge graph), Temporal, Chat (grounded, with clickable
  citations), Validate, MCP, Eval, Doctor, and Settings. Binds only to
  `127.0.0.1`, per-launch token auth, default port 8931 with free-port
  fallback, fully offline packaged assets (no CDN). The knowledge graph
  renders ECharts-style: solid cluster-colored circles with labels
  inside, degree-scaled hubs, edge-to-edge arrows, and a cluster legend.
  See [Web dashboard](dashboard.html).

## [0.4.1] — 2026-09-28 {#v0-4-1}

### Fixed {#v0-4-1-fixed}

- **Runtime `__version__` mismatch:** `okfsmith --version` and the chat
  startup banner reported `0.3.2` because `src/okfsmith/__init__.py` was
  never bumped in the v0.4.0 release commit (only `pyproject.toml` was).

Fixed in this cycle from the pre-release QA audit (full details in the
QA bug report); criticals and highs listed, mediums/lows summarized.

- **Adversarial QA, final pass — MCP concurrent-create race (HIGH):**
  simultaneous `write_concept` calls for the same slug could all report
  success — the check-then-write (`exists()` → `os.replace`) let N
  threads pass the existence check before any rename, so losers silently
  clobbered the winner while each appended an audit entry.

- **Adversarial QA, final pass — sync dedup-shared update (HIGH):** when
  an updated file dedup-skipped against a donor's identical content, the
  state entry kept the OLD digest and the old concepts' ids (the donor
  fallback only applied when no stale ids were found).

- **Adversarial QA, final pass — temporal chain resolution (HIGH):**
  `SupersessionIndex.resolve_head` enumerated all simple paths with no
  memoization — exponential blowup on branching DAGs from frontmatter
  (32 concepts: `list` 18.7s, `search` 17.7s; 40 nodes ≈ minutes).

- **Adversarial QA, final pass — symlinked sync source (MEDIUM):**
  syncing through a symlinked source root printed "skipped: source is a
  symlink" and then deleted every concept synced from the real directory
  (the resolved path still scoped the deletions).

- **Adversarial QA, final pass — watch-mode staleness (LOW):** the
  mtime+size fast path is blind to a same-size edit with a preserved
  mtime.

- **Adversarial QA, final pass — eval threshold types (LOW):**
  `run_eval()` with a wrongly-typed `metric_threshold` (`"0.9"`,
  `[0.9]`, `{"context_relevancy": "high"}`, `True`) or `fail_under`
  (`"50"`, `nan`) leaked a raw `TypeError`; all such inputs now raise
  `EvalError("bad-threshold")` (the CLI already rejected them with exit
  2).

- **Adversarial QA, final pass — eval golden-set sanity (MEDIUM):** the
  golden `expected_answer` was never compared against the bundle — a
  fabricated reference answer passed the gate with full confidence.

- **Adversarial QA, final pass — MCP write-back (1 MEDIUM, 4 LOW):**
  `_reload_bundle` now evicts in-memory phantom concepts backed by
  `.preview-*.md` validation temps (a concurrent preview's temp file
  could previously be served by `get`/`list`).

- **MCP expansion (reviewer-1, 10 findings on the P6 MCP expansion):**
  continuation-token paging is now computed over result *items* only —
  notes and `##` section headers no longer consume the `max_chunks`
  budget, "N more" counts remaining items, and follow-on pages rebuild
  page 1 with the same unit-only budget, so paged output round-trips to
  exactly the unpaged item output.

- **Sync hardening (reviewer-1, 10 findings on `okfsmith sync`):**
  symlinked sources are now skipped with a per-file warning row instead
  of ingesting outside content (resolved-outside paths can never enter
  the sync state).

- **Critical (10):** symlink escapes confined to the bundle root in
  `ensure_index`/`append_log` (C1); concept ids `index`/`log` no longer
  overwrite the reserved files (C2); same-stem files in different
  directories no longer silently overwrite each other on ingest (C3);
  non-mapping/invalid-YAML frontmatter is preserved, not silently
  discarded on load+resave (C4); UTF-16 sources no longer ingest as
  NUL-garbage concepts (C5); validator no longer follows symlinked `.md`
  files or blesses escaping links (C6); slug collisions no longer
  silently overwrite concepts (C7); non-UTF-8 `.md` now yields `error
  [unreadable-file]` naming the file instead of a `UnicodeDecodeError`
  traceback in `read`/`validate`/`list`/`graph`/`chat` (C8); impossible
  YAML dates report E001 instead of crashing with `ValueError` (C9);
  scalar `verified`/`tags` frontmatter (e.g. `verified: yes`) no longer
  crash MCP tools and CLI trust paths with `TypeError` (C10).

- **High (17):** unreadable directory-discovered files report a per-file
  "failed" row instead of aborting the batch with `PermissionError`
  (H1); concurrent ingests no longer lose index entries (H2); quadratic
  link regexes hardened against crafted-input DoS (H3); deep YAML
  nesting is caught instead of crashing with `RecursionError` (H4);
  text-only Notion exports (no `_files/` dir) are recognized (H5);
  nested ZIPs are parsed to documented depth 1 instead of being silently
  skipped (H6); `graph --output` no longer silently overwrites existing
  files (H7) and handles directory/missing-parent targets cleanly across
  formats (H8); `ingest` with a file path as the bundle emits `error
  [not-a-directory]` (H9); FIFO/non-file ingest sources get a clean
  error instead of `NotADirectoryError` (H10); `init` I/O failures
  surface `error [io-error]` (H11); directories named `*.md` no longer
  crash `list`/`read`/`validate` (H12); `read --format json` handles
  non-JSON-native frontmatter values (H13); null bytes in link targets
  no longer crash `graph` (H14); over-long titles are truncated to
  filesystem-safe lengths (H15); LLM transport failures retry instead of
  aborting the whole extraction run (H16); `Bundle.load` no longer hangs
  on a FIFO named `*.md` (H17).

- **Medium/low (30 + 25):** summary of the remaining audit fixes — BOM
  handling in titles/frontmatter (M9), latin-1 mojibake flagged not
  silently corrupted (M10), binary-file detection on ingest (M11),
  `--dry-run` dedup-manifest parity (M18), parse errors reported
  accurately instead of the stub-prevention message (M2), phantom
  `'---'` concepts from frontmatter'd sources (M3), non-UTF-8 filename
  log encoding (M8), `validate --strict` output matches its exit code
  (M7), titled-link W001/W002 false positives (M12),
  code-block/graph-vs-validator link disagreements (M13, L3), mermaid
  node-ID collisions (M15), `check()` no longer creates missing dirs
  (M16), chat `/model` typo no longer kills the REPL session (M25),
  `graph --format text` inflection and other low-severity polish
  (L1–L25); stale `--bundle` flag usage removed from the MCP README
  (M26).

- **okfsmith eval (reviewer-2, 4 findings on the P4 eval harness):** a
  golden `must_cite` concept that retrieval never surfaced now fails its
  question with a `retrieval` diagnosis (previously it silently passed
  whenever the metric scores cleared their thresholds); the run's judge
  mode is derived from the per-score method labels alone — a configured
  LLM judge whose every call fails reports `heuristic`, and `mixed` is
  reserved for genuinely mixed runs.

### Added {#v0-4-1-added}

- **`okfsmith eval` (P4):** golden-set evaluation harness — the RAG
  Triad (context relevancy, faithfulness, answer relevancy) per
  question, not just averages.

- **`okfsmith eval` golden-set sanity warnings:** every question now
  gets a non-gating reference-support check — when a non-empty
  `expected_answer` shares almost no vocabulary with the retrieved
  context, the question carries a `warnings` entry (rendered as `!`
  lines in CLI output and in the JSON report) asking a human to verify
  the golden record.

- **MCP governed write-back:** four new tools on the MCP server —
  `preview_write_concept` (side-effect-free dry run showing the exact
  id, file path, frontmatter with provenance block, and serialized
  content), `write_concept` (create), `update_concept` (patch
  title/body/sources/links, with `dry_run` diff previews), and
  `audit_log` (reads the append-only `<bundle>/.okfsmith/audit.jsonl`).

- **Temporal model (P2):** time-aware retrieval over `valid_from` /
  `valid_until` / `supersedes` / `last_verified` frontmatter.

- `okfsmith sync BUNDLE SOURCE...`: incremental synchronization (P1).
  Each source file is SHA-256 fingerprinted and diffed against
  `<bundle>/.okfsmith/sync-state.json`; only new, changed, renamed, or
  deleted files are processed.

- `okfsmith search BUNDLE QUERY`: BM25 full-text search over a bundle,
  stdlib-only (no new dependencies).

- Docs: new `docs/searching.md` user guide (query syntax, tokenization,
  field weights, JSON shape, CLI/MCP/chat parity); README CLI table now
  lists `search`, documents `list --type`, and shows the correct
  `okfsmith chat v0.3.0` banner.

### Deferred {#v0-4-1-deferred}

- Re-ingest pruning / ghost-concept cleanup (M1): superseded for the
  `sync` path — `okfsmith sync` now replaces concepts on update and
  deletes concepts for removed sources (see Added above).

- Validator line numbers (M29): cosmetic; `Finding` carries no line
  field by design.

- Byte-identical ingest output (L12): `generated.at` timestamps are
  inherently time-dependent; a frozen-time mechanism is needed.

## [0.4.0] — 2026-09-28 {#v0-4-0}

### Added {#v0-4-0-added}

- **`okfsmith sync`** — incremental sync of a bundle with its sources:
  SHA-256 change detection, `added` / `updated` / `renamed` / `removed`
  handling (renames detected by content hash, updates replace under the
  same ids — never `name-2` duplicates), atomic resumable state,
  `--watch` polling, `--dry-run`, `--format json`. See
  [Syncing sources](syncing.html).
- **Temporal knowledge model** — concepts carry `valid_from` /
  `valid_until` validity windows, `supersedes` replacement chains, and
  `last_verified` freshness; retrieval ranks by currency, and
  `--as-of <date>` on `search` / `eval` replays any instant. Superseded
  concepts are hidden by default, never deleted. See
  [Temporal model](temporality.html).
- **MCP expansion** — four new read tools: `traverse` (BFS link-graph
  expansion, depth ≤ 3, cycle-safe), `provenance` (concept → sources →
  ingest manifest), `diff` (bundle vs bundle or vs sync snapshot), plus
  evidence budgets on every tool (`max_chunks`, `max_tokens`,
  `continuation_token`) for bounded agent context. See
  [MCP server](mcp.html).
- **`okfsmith eval`** — golden Q&A eval harness: scores golden sets on the
  RAG Triad (context relevancy / faithfulness / answer relevancy),
  diagnoses failures as retrieval vs generation, runs heuristic (keyless)
  or LLM-judge, and gates CI with `--fail-under`. See
  [Evaluating bundles](eval.html).
- **Governed MCP write-back** — four new tools (`preview_write_concept`,
  `write_concept`, `update_concept`, `audit_log`) let agents contribute
  under code-enforced governance: writes always land at the `unverified`
  trust tier, human-reviewed concepts need explicit `downgrade_trust`,
  validator-gated, atomic, append-only audited. See
  [MCP server](mcp.html).

## [0.3.2] — 2026-09-28 {#v0-3-2}

### Fixed {#v0-3-2-fixed}

- PyPI project page was blank ("The author of this package has not
  provided a project description") on every release: the upload script
  only sent identity/digest fields, never the release metadata.

## [0.3.0] — 2026-09-26 {#v0-3-0}

### Added {#v030-added}

- **Interactive chat REPL** (`okfsmith chat`) — ask questions over your
  bundle in natural language, Claude-Code style: citations, slash
  commands (`/search`, `/read`, `/validate`, `/graph`, `/doctor`, …),
  extractive fallback when no LLM is reachable, and generative answers
  via Ollama or any OpenAI-compatible provider. See
  [Interactive chat](chat.html).
- **Any-model provider system** — 15 `--provider` presets
  (`ollama`, `lmstudio`, `openai`, `groq`, `mistral`, `deepseek`,
  `openrouter`, `together`, `fireworks`, `deepinfra`, `anyscale`,
  `perplexity`, `xai`, `gemini`, `agentrouter`), plus `--api-base` /
  `OKFSMITH_API_BASE` for any other OpenAI-compatible endpoint. Keys are
  never displayed, logged, or saved to disk. See
  [Providers & API keys](providers.html).
- **Chat startup UI** — Qwen/Claude/Antigravity-style makeover: gradient
  ASCII `OKFSMITH` banner, bundle-aware `kb ›` prompt, and `✦` answer
  markers. Piped and `NO_COLOR` output stays plain.
- **This documentation website** — the Claude-Code-style docs you are
  reading, now live at
  [bilal-junaid-jiwani.github.io/okfsmith](https://bilal-junaid-jiwani.github.io/okfsmith/)
  via GitHub Pages.

## [0.2.0] — 2026-09-26 {#v0-2-0}

### Added {#v020-added}

- `okfsmith doctor` — environment check covering dependencies, optional
  extras, Ollama reachability, and API-key status (keys are always
  reported as `set (hidden)`, never echoed).
- `--format json` output for `list`, `read`, `validate`, and `graph`
  for scripting and CI.
- `--dry-run` for `ingest` — parse and plan without writing anything.
- Shell completion via `okfsmith --install-completion` /
  `--show-completion`, plus a man page.
- Progress bars for long ingests.

### Fixed

- Graph viewer (`viz.html`) pointer-event bug — click and drag now work
  in the interactive visualization.
- README/CLI help-text mismatches — documented commands and flags now
  match the real CLI exactly.

### Security

- Link containment in ingested content.
- Zip-bomb guards on archive inputs.
- Symlink skipping during directory ingestion.
- Fixed a HIGH-severity CVE in the MarkItDown dependency.

## [0.1.0] — 2026-09-26 {#v0-1-0}

Initial public release: init/ingest/validate/list/graph CLI, OKF §11
validator, offline HTML graph viewer, MCP server, `okfsmith-build` skill
pack.

### Upgrade notes

Upgrade with `pip install --upgrade okfsmith`. No bundle migration is
needed — bundles created by earlier versions validate unchanged.
`okfsmith search`, `okfsmith get`, and `okfsmith completions` were never
CLI commands (search/get are MCP tools and chat slash commands;
completion uses `--install-completion`).

## Links {#links}

- Full release history with downloadable artifacts:
  [github.com/Bilal-Junaid-Jiwani/okfsmith/releases](https://github.com/Bilal-Junaid-Jiwani/okfsmith/releases)
- Source repository:
  [github.com/Bilal-Junaid-Jiwani/okfsmith](https://github.com/Bilal-Junaid-Jiwani/okfsmith)
