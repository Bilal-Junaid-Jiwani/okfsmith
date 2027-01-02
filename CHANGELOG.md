# Changelog

All notable changes to okfsmith. Format follows Keep a Changelog; versions
follow SemVer.

## [Unreleased]

## [0.45.13] - 2027-01-02

### Fixed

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

## [0.45.12] - 2027-01-01

### Fixed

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

## [0.45.11] - 2026-12-31

### Fixed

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

## [0.45.10] - 2026-12-30

### Fixed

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

## [0.45.9] - 2026-12-29

### Fixed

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

## [0.45.8] - 2026-12-28

### Fixed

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

## [0.45.7] - 2026-12-27

### Fixed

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

## [0.45.6] - 2026-12-26

### Fixed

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

## [0.45.5] - 2026-12-25

### Fixed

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

## [0.45.4] - 2026-12-25

### Changed

- **Website, docs and screenshots brought current; one logo everywhere.**
  Dashboard screenshots were from v0.8.6 — regenerated fresh from the
  current dashboard (overview, ingest, graph, chat) as WebP. The anvil
  mark was refined (sharp horn, tapered waist, spark dot) and the same
  logo/favicon now ships in the README, dashboard, website, docs and a
  new og/social image. Docs CLI reference now includes the `dashboard`
  command, and the docs homepage links the dashboard guide and latest
  release.

## [0.45.3] - 2026-12-24

### Fixed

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

## [0.45.2] - 2026-12-23

### Fixed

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

## [0.45.1] - 2026-12-22

### Fixed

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

## [0.45.0] - 2026-12-22

### Added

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

## [0.44.1] - 2026-12-21

### Fixed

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

## [0.44.0] - 2026-12-20

### Added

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

## [0.43.1] - 2026-12-19

### Fixed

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

## [0.43.0] - 2026-12-18

### Added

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

## [0.42.1] - 2026-12-17

### Fixed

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

## [0.42.0] - 2026-12-16

### Added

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

## [0.41.20] - 2026-12-15

### Fixed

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


## [0.41.19] - 2026-12-14

### Fixed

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

## [0.41.18] - 2026-12-13

### Fixed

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

## [0.41.17] - 2026-12-12

### Fixed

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

## [0.41.16] - 2026-12-11

### Fixed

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

## [0.41.15] - 2026-12-10

### Added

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

## [0.41.14] - 2026-12-09

### Fixed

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

## [0.41.13] - 2026-12-08

### Fixed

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

## [0.41.12] - 2026-12-07

### Fixed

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

## [0.41.11] - 2026-12-06

### Fixed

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

## [0.41.10] - 2026-12-05

### Fixed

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

## [0.41.9] - 2026-12-04

### Fixed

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

## [0.41.8] - 2026-12-04

### Added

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

## [0.41.7] - 2026-12-03

### Fixed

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

## [0.41.6] - 2026-12-02

### Fixed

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

## [0.41.5] - 2026-12-01

### Fixed

- **The published docs site was seven releases stale.** The generated
  site (`docs/*.html`) was last rebuilt at 0.38.0 while the sources
  (`docs/src/*.md`) kept moving, so the live site was wrong in
  user-visible ways: the changelog page stopped at 0.38.0, `cli.html`
  had no `okfsmith diff` section (the command shipped in 0.41.0), and
  `mcp.html` had no Skills over MCP section (shipped in 0.40.0) —
  verified against the live site (zero `okfsmith diff` mentions on the
  CLI page, zero "Skills over MCP" on the MCP page). The site is
  rebuilt in this release (8 files: changelog, CLI reference, MCP,
  skill, temporality, `llms.txt`, search index, sitemap). A new CI job
  (`docs-fresh`) rebuilds the site on every push and fails when the
  committed HTML differs from a fresh build, so a source edit without
  a rebuild can no longer ship silently; `sitemap.xml` is excluded
  from the comparison because the builder stamps it with the build
  date. Pinned by `tests/test_docs_build.py`, which rebuilds into a
  temp copy and requires the committed pages to match byte for byte.

## [0.41.4] - 2026-11-30

### Fixed

- **`okfsmith diff` misreported every concept from a normal sync as
  Added.** In sync-state mode (the default, `okfsmith diff ./kb`) the
  snapshot's recorded concept ids were taken only from manifest entries
  whose source path sits inside the bundle root — but `sync` records
  absolute source paths, which live *outside* the bundle in the normal
  workflow, so every one of those entries was dropped as "untrusted" and
  each synced concept came back as Added (1 in the repro: a bundle
  synced from `./src`, then diffed) while a concept genuinely deleted
  from the bundle never showed as Removed. The recorded ids now define
  the snapshot regardless of where the source lives — added/removed are
  correct for outside sources too — while the security rule is unchanged:
  an outside path is still never hashed and never echoed (no host-file
  SHA-256/existence oracle; pinned by
  `test_diff_sync_state_untrusted_outside_path`). Only the "changed"
  signal still needs the source file, so it stays limited to in-bundle
  sources, and both surfaces now say so instead of letting "Changed
  (0)" read as "nothing changed" (`okfsmith sync --dry-run` checks the
  outside sources). Same fix in both copies of the logic — the core
  `diff_against_sync_state` used by the CLI and the MCP server's
  `_diff_against_sync_state` — plus four regression tests (core, CLI
  text, CLI JSON, MCP) built on a real sync-then-diff repro.

## [0.41.3] - 2026-11-29

### Fixed

- **`.docx` ingest silently dropped every file with the `office` extra
  installed.** MarkItDown >=0.1.9 pre-processes `word/document.xml` with
  BeautifulSoup (`features="xml"`), which strips the `w:` namespace
  prefixes from every element, so mammoth then cannot find `w:body` and
  the conversion fails with "Could not find the body element" — for any
  .docx, including files mammoth converts fine on its own (verified
  against markitdown 0.1.9 / mammoth 1.13.0 / beautifulsoup4 4.15.0).
  `parse_file` swallowed the failure as a graceful skip, so `okfsmith
  ingest` of a .docx produced zero pages with only a warning. The office
  parser now retries a failed MarkItDown .docx conversion directly
  through mammoth (markdown for the page text; its HTML output for the
  table structure, since mammoth's markdown flattens tables to plain
  paragraphs), and reports the parser honestly as `mammoth` in the
  document meta. The fallback is .docx-only: other types still skip
  cleanly on converter failure, and a genuinely corrupt .docx still
  warns-and-skips with the original error. The previously failing
  `test_docx_heading_and_table` now passes, plus five new regression
  tests pin the fallback, the HTML table extraction, and the
  corrupt-file path.

## [0.41.2] - 2026-11-28

### Fixed

- **CI red on the 0.41.1 release: `test_cli_diff_help` failed on every
  matrix job.** The test asserted the literal flags `--against` /
  `--as-of` / `--format` in the raw `okfsmith diff --help` output, but
  Typer forces rich color on whenever `GITHUB_ACTIONS` is set
  (`typer.rich_utils.FORCE_TERMINAL`), and its `OptionHighlighter`
  styles `--against` as two spans (`-` + `-against`), so the literal
  flag never occurs in the colored output. Locally `GITHUB_ACTIONS` is
  unset, so the test passed here while failing on every CI job — the
  0.41.1 fix (website/man-page version pins) addressed only the other
  failure from the 0.41.0 run. The test now strips ANSI codes before
  matching, the pattern `test_cli.py` and
  `test_offline_review_fixes.py` already use for colored help/error
  output, and a new `test_cli_diff_help_forced_color` regression test
  pins the colored path in-process by forcing
  `typer.rich_utils.FORCE_TERMINAL`.

## [0.41.1] - 2026-11-28

### Fixed

- **CI red on the 0.41.0 release: website and man page still stated
  0.40.0.** The version bump updated `pyproject.toml`, the changelogs,
  README, and docs, but not the two version pins the packaging tests
  guard (`docs/site/index.html` "Latest release" + footer, and the
  `man/okfsmith.1` `.TH` header), so `test_website_states_current_release`
  and `test_man_page_states_current_version` failed on every CI matrix
  job. Both now state 0.41.1, and the website's "KEPT CURRENT" section
  gains a `okfsmith diff` entry while the man page gains a `diff`
  command entry — the public pages that should have moved with the
  feature in 0.41.0.

## [0.41.0] - 2026-11-28

### Added

- **`okfsmith diff` CLI command:** the added/removed/changed comparison
  existed only as an MCP tool — a terminal user had no way to ask "what
  changed since the last sync?" without an MCP client. `okfsmith diff
  ./kb --against ./kb-backup` diffs against another bundle directory and
  `okfsmith diff ./kb` diffs against the `sync-state.json` snapshot from
  the last sync; `--format json` adds a machine-readable form for scripts
  and CI. The computation lives in the new pure-core module
  `okfsmith.core.diff` (no FastMCP, no Typer) so the CLI and the MCP tool
  agree on what "changed" means: same body-SHA-256/title comparison,
  same temporal notes on non-current rows (`_(superseded by
  \`policy-v2\`)_` / `_(expired)_` / `_(not yet valid)_`, replayed at
  `--as-of` when given), same trust rules for sync-state manifest paths
  (outside-root paths are never hashed or echoed, only counted). Without
  `--against` and without a usable snapshot it exits 1 with a clean
  `error [no-snapshot]` and a hint, never a traceback. Pinned by tests in
  `tests/test_cli_diff.py` (both modes, title-only change, `as_of`
  replay, untrusted outside-root manifest path, text + JSON output, clean
  errors); `docs/src/cli.md` documents the command, the README CLI table
  and `llms.txt` list it.

## [0.40.0] - 2026-11-27

### Added

- **MCP server serves the bundled `okfsmith-build` skill over Skills over
  MCP:** Anthropic's Skills over MCP (public beta, 24 November 2026;
  SEP-2640, `io.modelcontextprotocol/skills`) lets a server publish Agent
  Skills next to its tools, and okfsmith already shipped the skill — it
  just wasn't reachable from the server. `okfsmith mcp ./kb` now declares
  the extension in `server/discover` and answers `skills/list` /
  `skills/get`, with every skill file readable via `resources/read` at
  `skill://okfsmith-build/...` URIs, each entry carrying the verbatim
  frontmatter and a complete manifest of SHA-256 digests and sizes — so a
  client that implements the extension (Claude Code >= 2.1.331, protocol
  2026-07-28 or later) discovers the init-ingest-validate-serve playbook
  at connect time instead of needing it copied into its own skill
  directory; older clients see the `skill://` files as ordinary
  resources. The skill moved into the package
  (`src/okfsmith/skills/okfsmith-build/`) so the wheel ships it, and the
  MCP extra now requires `fastmcp>=4.2` (the version with the native
  skills provider); an older FastMCP, a missing skill directory, or an
  invalid bundled skill only logs a warning — the server still starts.
  An installed package's byte-compiled `__pycache__` is not served as
  skill content, so the published manifest is identical in every install.
  Pinned by tests in `tests/test_mcp_skills.py` (extension declared in
  `server/discover`, listing manifest digests/sizes verified against the
  files on disk, `skills/get` round trip and unknown-URI error, resource
  reads byte-identical, served in read-only and write modes, graceful
  degradation without the skill); `docs/src/mcp.md` documents the
  extension and `docs/src/skill.md` records the new location.

## [0.39.0] - 2026-11-26

### Added

- **Dashboard validate and eval runs gain `as_of` temporal replay:**
  `POST /api/v1/validate/runs` and `POST /api/v1/eval/runs` accept an
  optional `as_of` (ISO-8601 date or datetime) in the JSON body — the
  dashboard analogue of `okfsmith validate --as-of` and `okfsmith eval
  --as-of`. Until now a dashboard run always evaluated at now: a
  validate run filed its clock-dependent warnings (W006 staleness, W020
  future `last_verified`) against the present even when the question was
  "was this bundle conformant on 2025-06-01", and an eval run always
  retrieved at now. A validate run now replays W006/W020 at the given
  instant and an eval run replays retrieval at it; every run reports
  the instant used as `as_of` in its payload (resolved to now when the
  field is absent), and an unparseable value is a `400 bad-as-of`
  before any job is queued — the same code the read endpoints already
  use. Pinned by tests in `tests/test_dashboard_api.py` (bad `as_of`
  is a 400 on both endpoints; a stale concept warns W006 at now and
  passes replayed to 2025-06-01; an eval run echoes the requested
  instant); `docs/src/temporality.md` records the new fields in the
  dashboard row.

## [0.38.0] - 2026-11-25

### Added

- **MCP server gains an explicit `--read-only` flag:** the server was
  already read-only by default (the write-back tools only appear with
  `--allow-writes`), but the docs told users the only way to get a
  strictly read-only server was to mount the bundle read-only at the
  filesystem level, and promised a future `--read-only` flag that did
  not exist. `okfsmith mcp ./kb --read-only` now selects read-only
  mode explicitly — the server registers only the nine read tools
  (`index`, `list`, `search`, `get`, `neighbors`, `traverse`,
  `provenance`, `diff`, `validate`) — so the mode is pinned in the
  launch command instead of relying on the default. Combining it with
  `--allow-writes` is a clean `error [conflicting-flags]`, never a
  traceback, and the same contradiction raises `ValueError` from
  `build_server` / `serve` for API callers. Pinned by tests in
  `tests/test_cli.py` (flag forwarding, clean conflict error) and
  `tests/test_mcp.py` (nine-tool registration, `ValueError` on the
  contradictory combination); `docs/src/mcp.md` and the `mcp` flag
  table in `docs/src/cli.md` are corrected to match.

## [0.37.2] - 2026-11-24

### Added

- **MCP `index` gains `as_of` temporal replay:** `index` was the last
  MCP read tool without one (`list`, `search`, `get`, `neighbors`,
  `traverse`, `provenance`, `diff`, and `validate` already had it) —
  an agent asking what the bundle believed on a past date got the
  present's answers on every entry, so a superseded policy read
  exactly like live knowledge. The new optional `as_of` (ISO-8601
  date or datetime, last in the signature so historic positional
  calls keep working) replays each entry's temporal status at that
  instant instead of now — an added, removed, or changed concept
  that is non-current at the instant carries its status on its entry
  line (`_(superseded by `policy-v2`)_` / `_(expired)_` /
  `_(not yet valid)_`), and the replay instant is labeled
  (`_Replayed as of …._`) like the other read tools. Entries are
  annotated at now when no `as_of` is given, matching `list` and
  `diff`; entries whose link target is not a concept in the bundle,
  and every non-entry line, pass through unchanged, so a hand-written
  index is never rewritten, only annotated. A blank `as_of` is
  ignored (evaluates at now, as before); an unparseable one returns a
  clean error, never an exception — the same wording the other tools
  already return. Pinned by tests in `tests/test_mcp_expansion.py`
  (past/future replay, datetime form, invalid and blank values,
  non-entry pass-through, and a paging round trip carrying the replay
  label).

## [0.37.1] - 2026-11-23

### Fixed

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

## [0.37.0] - 2026-11-23

### Added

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

## [0.36.0] - 2026-11-22

### Added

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

## [0.35.0] - 2026-11-21

### Added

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

## [0.34.0] - 2026-11-20

### Added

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

## [0.33.0] - 2026-11-19

### Added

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

## [0.32.0] - 2026-11-18

### Added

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
  the same replay as `check(as_of=...)`, so `run_checks` callers —
  dashboard jobs, MCP write-back gating — can replay too without
  touching the CLI. Pinned by tests in
  `tests/test_cli_asof_replay.py` (`TestValidateAsOf`) and
  `tests/test_temporal.py` (`test_check_as_of_replays_clock_dependent_warnings`).

## [0.31.0] - 2026-11-17

### Added

- **MCP `get` tool gains `as_of` temporal replay — and now flags
  non-current concepts:** `search` and `list` could already replay at a
  past/future instant (0.30.0), and the CLI's `read --as-of` (0.28.0)
  and the dashboard concept detail's `?as_of=` (0.29.0) could too —
  but the MCP `get` tool returned the document bare even for a
  superseded concept, so an agent reading one concept in full got no
  temporal status at all and no way to ask what the bundle believed
  about it at a past date. `get` now accepts `as_of` (ISO-8601 date or
  datetime) and evaluates validity windows and supersession chains at
  that instant; a non-current concept carries a note line under the
  document ("_Note: **policy-v1** is superseded by `policy-v2`._"),
  evaluated at the replay instant when one is given and at now
  otherwise, and the replay instant is labeled on the note (or on a
  "_Replayed as of …._" line when the concept is current at that
  instant), like the CLI's JSON envelope `as_of`. A blank `as_of` is
  ignored (evaluates at now, as before); an unparseable one returns a
  clean error, never an exception — the same wording `list` and
  `search` already return. The parameter sits last in the signature
  so historic positional calls keep working, and current concepts
  still read byte-identical to before. Pinned by tests in
  `tests/test_mcp.py` (`TestGetAsOf`).

## [0.30.0] - 2026-11-16

### Added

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

## [0.29.0] - 2026-11-15

### Added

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

## [0.28.1] - 2026-11-14

### Fixed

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

## [0.28.0] - 2026-11-14

### Added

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

## [0.27.1] - 2026-11-13

### Fixed

- **Ingest job reported "done" before its junk-bundle cleanup ran:**
  a zero-concept upload to a new bundle finished the job (status
  `done`, observable by polling clients) and only then removed the
  just-created empty bundle directory — so a poller could observe
  "done" while the junk directory was still on disk. Seen once on CI
  (ubuntu-latest, Python 3.13): `test_ingest_zero_concept_upload_
  removes_new_bundle` failed with "junk bundle left behind" while
  the other 13 CI jobs passed. The cleanup and registry refresh now
  run before `job.finish(...)`, so "done" is only published once the
  workspace is in its final state. The existing test is the pin.

## [0.27.0] - 2026-11-13

### Added

- **Viz HTML graph shows temporal status:** the interactive viewer
  (`okfsmith graph --format html`) is the last surface to carry the
  temporal status the `search` / `list` / `read` / `graph` surfaces
  already show — a superseded concept no longer reads as live
  knowledge in the viewer. Every node in the embedded model carries
  `temporal_status` (`current` / `superseded` / `expired` /
  `not_yet_valid`, evaluated at render time) and `superseded_by` (the
  chain head, else `null`); non-current nodes are struck through on
  the canvas (a shape channel, never color alone) with faded labels,
  get a temporal badge in the detail panel (`superseded by X` /
  `expired` / `not yet valid`), are counted in the header stats, are
  explained in the legend, and are named in the screen-reader concept
  list. Plain bundles show no non-current count and no
  strike-through legend row. Pinned by tests in
  `tests/test_viz_temporal.py`.

## [0.26.0] - 2026-11-12

### Added

- **Graph nodes show temporal status:** `okfsmith graph` now carries
  the same temporal status the `search` / `list` / `read` surfaces
  (and the dashboard graph API) already show — a superseded concept
  no longer reads as live knowledge in the graph. Every node in
  `graph --format json` carries `temporal_status` (`current` /
  `superseded` / `expired` / `not_yet_valid`, evaluated at now) and
  `superseded_by` (the chain head, else `null`); the text report gains
  a `Non-current concepts (N):` section (omitted entirely when every
  node is current, so plain bundles print byte-identical output); and
  `--format mermaid` marks non-current node labels, e.g.
  `old — Old Policy (superseded by new)`, leaving current labels
  untouched. Pinned by tests in `tests/test_graph_temporal.py`.

## [0.25.2] - 2026-11-11

### Fixed

- **Docs-changelog checker tests failed on macOS/Windows:** the
  tmp fixtures used `CHANGELOG.md` and `changelog.md` as the two
  fixture names — on case-insensitive filesystems those are the same
  file, so the docs write clobbered the root write and the "missing
  version" tests always saw `[]`, failing on all eight macOS/Windows
  CI jobs while passing on Linux. Fixtures now use distinct basenames
  (`root-changelog.md` / `docs-changelog.md`). The checker itself was
  correct; the shipped 0.25.1 tests just could not catch a regression
  on those platforms.

## [0.25.1] - 2026-11-11

### Fixed

- **Docs changelog backfill:** `docs/src/changelog.md` listed only
  9 of the 55 released versions — it jumped from 0.25.0 straight to
  0.7.1, so 47 versions (0.24.0–0.6.0, 0.4.1, 0.3.2, 0.1.0) were
  missing from the docs site changelog at
  bilal-junaid-jiwani.github.io/okfsmith/changelog.html. All 56
  versions (55 released + docs-only 0.4.0) are now present, in
  descending order with matching dates, and the docs site is rebuilt
  from the synced source.

### Added

- **CI check that the docs changelog stays complete:** a new
  `scripts/check_docs_changelog.py` (stdlib only) fails the build
  if any version in root `CHANGELOG.md` is missing from
  `docs/src/changelog.md`, wired into a `docs-changelog` job in
  `.github/workflows/ci.yml`, so the gap this release closes cannot
  silently reopen. Pinned by tests in
  `tests/test_docs_changelog_check.py` (missing version reported,
  docs-only versions tolerated, clean tree passes).

## [0.25.0] - 2026-11-10

### Added

- **MCP `search` hits and `list` rows show temporal status:**
  the MCP `search` and `list` tools now append the same temporal
  note the dashboard surfaces gained in 0.21.0–0.24.0 and
  `traverse` / `provenance` already carry — a non-current row
  reads `_(superseded by `<id>`)_`, `_(expired)_`, or
  `_(not yet valid)_`, evaluated at the `as_of` replay instant
  when one is given, never at now. Previously a superseded
  concept revealed with `include_superseded=True`, or listed
  outright, read exactly like a current one, so an agent caller
  had no way to tell history from live knowledge. Current rows
  carry no note, so they read exactly as before. Pinned by three
  new tests in `tests/test_mcp.py` (superseded hit, replay-instant
  note, superseded listing row). Docs: the temporality surface
  table, the MCP tool reference, and the MCP README now list the
  note on both tools.

## [0.24.0] - 2026-11-09

### Added

- **Graph nodes show temporal status:**
  `GET /api/v1/bundles/{id}/graph` now returns the same explicit
  `temporal_status` and `superseded_by` per node that the concepts
  listing, the concept detail endpoint, and the `/search` hits
  already carry, evaluated at now through the shared supersession
  index (one index per request, not per node) — and the dashboard
  graph canvas rings a non-current node (superseded, expired, or
  not yet valid) with a dashed outline, explained by a "not
  current" legend entry that only appears when the graph actually
  has one, so history reads as history without clicking a node
  open. Previously the graph drew every node as an identical solid
  circle, so a superseded concept linked from a current one looked
  like live knowledge until its detail panel was opened. Current
  nodes draw exactly as before. Pinned by a new API test asserting
  the graph of a superseded pair and a new test in
  `tests/test_dashboard_ui.py` asserting the draw loop rings a
  non-current node and the legend explains it. Docs: the
  temporality surface table now lists the graph endpoint and the
  dashed-ring marker.

## [0.23.0] - 2026-11-08

### Added

- **Concepts listing rows show temporal status:**
  `GET /api/v1/bundles/{id}/concepts` now returns the same
  explicit `temporal_status` and `superseded_by` per item that
  the `/search` hits and the concept detail endpoint already
  carry, evaluated at now through the shared supersession index
  (one index per request, not per item) — and the dashboard
  chat's `/search` and `/list` slash commands pass both fields
  through to their citation chips, so a chip's tooltip now names
  the concept's status (`Superseded by <id>`, `Expired`,
  `Not yet valid`) alongside its sources. Previously the
  listing — the response the `/list` chips are built from —
  carried no temporal fields at all, so a superseded concept
  listed there looked identical to a current one. Current
  concepts add no tooltip line, so they hover exactly as
  before. Pinned by a new API test asserting the listing of a
  superseded pair and a new test in
  `tests/test_dashboard_ui.py` asserting both slash-command chip
  builders pass the temporal fields through. Docs: the
  temporality surface table now lists the listing endpoint and
  the chip tooltip label.

## [0.22.0] - 2026-11-07

### Added

- **Chat citation chips show their concept's sources:**
  `GET /api/v1/search` now returns the same explicit `sources`
  list per hit that the concepts listing, the concept detail
  endpoint, and the chat message citations already carry, and the
  dashboard chat's `/search` and `/list` slash commands pass it
  through to their citation chips instead of building them with a
  hardcoded `sources: []`. Hovering a chip now names the concept's
  origin file in the tooltip; `citationChips` only appends the
  "Sources: …" line when the citation actually carries sources, so
  a sourceless concept no longer hovers as a dangling "Sources: ".
  Pinned by an updated `test_search_real_hits` (exact hit shape
  plus a non-empty `sources`) and a new test in
  `tests/test_dashboard_ui.py` asserting both slash-command chip
  builders pass `c.sources` through. Docs: the temporality surface
  table now lists `sources` among the search-hit fields.

## [0.21.0] - 2026-11-06

### Added

- **Dashboard concept detail views show temporal status:**
  `GET /api/v1/bundles/{id}/concepts/{concept_id}` now returns the
  same explicit `temporal_status` and `superseded_by` fields the
  `/search` hits already carry, evaluated at now through the shared
  supersession index — and both detail views (the Explore graph's
  detail panel and the concept modal opened from a search hit) pill
  it in the meta row. Previously a concept opened from the graph
  showed no hint whether it was current, superseded (and by what),
  expired, or not yet valid, so a superseded concept looked
  identical to a current one; the pill appears only when the status
  is not `current` (red "superseded by <id>", amber "expired",
  blue "not yet valid"), so current concepts render exactly as
  before. Pinned by a new API test asserting the detail of a
  superseded pair and a new test in `tests/test_dashboard_ui.py`
  asserting both detail renderers call the new
  `temporalStatusPill(c)` helper.

## [0.20.1] - 2026-11-05

### Fixed

- **Man page version pin missed in 0.20.0:** the 0.20.0 release bumped
  `pyproject.toml` and the project website but not `man/okfsmith.1`,
  so `test_man_page_states_current_version` failed and CI went red on
  the release commit (the man page also ships in the sdist, so the
  published 0.20.0 sdist carried the stale header). The header now
  states 0.20.1, matching the declared version, and the website
  version strings move with it.

## [0.20.0] - 2026-11-05

### Added

- **Dashboard Explore search gains an "Include superseded" toggle:**
  `GET /api/v1/search` has hidden superseded matches by default since
  the temporal replay landed, reporting them only as a
  `superseded_hidden` count — but the Explore page neither passed the
  API's `?include_superseded=` flag nor read that count, so a search
  whose only matches were superseded looked like it matched nothing,
  and those matches were unreachable from the dashboard without the
  CLI or chat. The search bar now has an "Include superseded" toggle
  that passes the flag (toggling it re-runs an already-shown search,
  like the trust-tier select), and with the toggle off the result
  count is followed by an honest note — "N superseded matches hidden
  — tick 'Include superseded' to show them" — including on the
  no-results state, so a hidden-only match is never reported as no
  match. Pinned by two new tests in `tests/test_dashboard_ui.py`
  asserting against the shipped `app.js`.

## [0.19.0] - 2026-11-04

### Added

- **Dashboard concept detail views show trust tier and type:**
  `GET /api/v1/bundles/{id}/concepts/{concept_id}` now returns the
  same explicit `trust_tier` and `type` fields the listing and
  `/search` responses already carry, and both detail views — the
  Explore graph's detail panel and the concept modal opened from a
  search hit — pill the real trust tier (`human-reviewed` green,
  `machine-confirmed` amber, `unverified` muted) and show the type
  next to it. Previously they showed only the opaque high/medium/low
  recency bucket, so opening a concept never said whether it was
  human-reviewed or merely unverified, nor what type it is. Pinned by
  an updated `test_concept_detail_real_data` (exact response shape
  plus the new fields) and a new test in
  `tests/test_dashboard_ui.py` asserting both detail renderers read
  `c.trust_tier` / `c.type` from the shipped `app.js`.

## [0.18.0] - 2026-11-03

### Added

- **Dashboard Explore search gains type and trust-tier filters:**
  `GET /api/v1/search` has accepted `?type=` / `?trust_tier=` since
  0.14 (the dashboard analogue of `okfsmith search --type` /
  `--tier`), but the Explore page never exposed them, so narrowing a
  search meant re-running it on the CLI or in chat. The search bar now
  has a type text input (type is free-form frontmatter text) and a
  trust-tier select (`unverified` / `machine-confirmed` /
  `human-reviewed`), both passed through to the API — blank values
  send no parameter, exactly like the API's own convention. Changing
  the trust-tier select re-runs an already-shown search, so narrowing
  needs no retyped query; the type input runs on Enter like the main
  query box. Pinned by two new tests in
  `tests/test_dashboard_ui.py` asserting against the shipped `app.js`.

## [0.17.1] - 2026-11-02

### Fixed

- **Dashboard Explore search hits showed an "unknown" trust pill:**
  the hit row rendered `tierPill(r.tier)`, but `GET /api/v1/search`
  never returns a `tier` field — its trust field is `trust_tier`
  (`tier` is the high/medium/low recency bucket the concept endpoints
  return). Every search hit therefore showed "unknown" no matter how
  trusted the concept was. Hits now pill the real `trust_tier`
  (human-reviewed green, machine-confirmed amber, unverified muted),
  and the meta line under the title also shows the concept `type` and
  a non-current `temporal_status` (e.g. superseded) instead of dropping
  both fields the API already returned. Pinned by two new tests in
  `tests/test_dashboard_ui.py` asserting against the shipped `app.js`.

## [0.17.0] - 2026-11-01

### Added

- **Chat `/list` gains `--type` and `--tier` filters (inventory
  filter parity):** the chat listing was the only concept-inventory
  surface that could not narrow at all — `okfsmith list --type` /
  `--tier`, the MCP `list` tool's `filter_type` / `tier_filter`, and
  the dashboard listing's `?type=` / `?trust_tier=` already could —
  so browsing a large bundle from the REPL meant paging through
  everything. `/list --type Guide --tier human-reviewed` now narrows
  with the same contract as the CLI: case-insensitive exact match on
  frontmatter `type` and derived trust tier, `--flag=<value>` also
  works, and an unknown tier prints a clean `Unknown trust tier ...`
  hint (never a traceback — the REPL survives, since the CLI's
  `BadParameter` is not one the loop catches). Bare words and unknown
  flags print the usage line instead of being silently ignored, and
  bare `/list` still lists everything as before. Pinned by five new
  tests in `tests/test_chat.py` (tier narrowing, case-insensitive and
  `=`-form flags, combined type+tier, type narrowing on a mixed-type
  bundle, unknown tier/flag keeping the session alive); `docs/src/
  chat.md` and the `/help` table document the flags.

## [0.16.0] - 2026-10-31

### Added

- **MCP `list` tool gains a `tier_filter` parameter (inventory
  filter parity):** the MCP `list` tool was the only concept-inventory
  surface that could not narrow by trust tier — `okfsmith list --tier`
  and the dashboard listing's `?trust_tier=` already could, and the MCP
  `search` tool already had `tier_filter` — so an agent listing a bundle
  could not ask for just the human-reviewed (or just the unverified)
  concepts without fetching the whole inventory and filtering itself.
  `list(tier_filter="human-reviewed")` now narrows to that tier, with
  the same contract as the MCP search filter: case-insensitive exact
  match against the derived trust tier, blank values ignored, and an
  unknown tier returns a clean `Error: `tier_filter` ... is not one of`
  string, never an exception. Both filters apply *before* the `limit`
  cut, so a filtered listing never loses matches below the truncation
  point, and `tier_filter` combines with `filter_type`. The parameter
  sits after `limit` in the signature so the historic positional calls
  `list(filter_type, limit)` keep working unchanged. Pinned by five new
  tests in `tests/test_mcp.py` (tier narrowing, case-insensitive and
  blank values, unknown-tier error, combined type+tier, filter-before-
  limit); `docs/src/mcp.md` and the MCP server README document it.

## [0.15.0] - 2026-10-30

### Added

- **Dashboard concept listing gains type and trust-tier filters:**
  `GET /api/v1/bundles/{id}/concepts` was the only concept-inventory
  surface that could not narrow by frontmatter `type` or trust tier —
  `okfsmith list --type` / `--tier` and the MCP `list` tool's
  `filter_type` already could — and it did not even report those two
  fields, so a dashboard client could not show them without an extra
  call per concept. The listing now accepts `?type=` and
  `?trust_tier=` (case-insensitive, blank values ignored, an unknown
  trust tier is a 400 `bad-trust-tier` like the search endpoint's,
  never a silent empty result), and every item now also carries `type`
  and `trust_tier` alongside the existing `tier` recency bucket. The
  parameter is named `trust_tier`, not `tier`, because the listing
  already uses `tier` for its high/medium/low recency axis. Additive
  only — the existing `tier` recency filter, `q` filter, and
  pagination are unchanged. Pinned by four new tests in
  `tests/test_dashboard_api.py` (type narrowing, case-insensitive and
  combined filters, 400 on an unknown trust tier, blank filters
  ignored); the existing listing-shape test now pins the two new
  fields.

### Fixed

- **Project website dashboard caption no longer claims a version the
  screenshot does not show:** the caption under the dashboard
  screenshot said "The screenshot shows okfsmith v0.8.7", but the
  screenshot itself carries a v0.8.6 badge. The version claim is
  dropped rather than bumped, since the image is a fixed capture and
  no new screenshot was taken.

## [0.14.0] - 2026-10-29

### Added

- **Dashboard search hits now carry type, trust tier, and temporal
  status:** `GET /api/v1/search` results previously returned only
  `bundle_id`, `concept_id`, `title`, `snippet`, and `score` — a
  dashboard client could not tell a current hit from a superseded,
  expired, or future one, or show its type/tier, without an extra call
  per hit, while `okfsmith search --format json` already reported all
  of it. Each hit now also carries `type` (frontmatter type),
  `trust_tier` (`unverified` / `machine-confirmed` /
  `human-reviewed`), `temporal_status` (`current` / `superseded` /
  `expired` / `not_yet_valid`, evaluated at the replay instant, so
  `?as_of=` changes the labels just as it changes the ranking), and
  `superseded_by` (the chain head, or `null`). The field is named
  `trust_tier`, not `tier`, because the dashboard's `/concepts`
  listing already uses `tier` for its high/medium/low recency bucket.
  Additive only — no existing field changed. Pinned by three new tests
  in `tests/test_dashboard_api.py::TestSearchResultFields` (type and
  trust tier on every hit, superseded labelling at now, status
  evaluated at the replay instant); `docs/src/temporality.md`
  documents it.

## [0.13.0] - 2026-10-28

### Added

- **Chat REPL `/search` gains `--limit` / `-n` (limit parity):** the chat
  was the only one of the four search interfaces without a result cap —
  the CLI has `-n` / `--limit`, the MCP `search` tool has `limit`, and
  the dashboard search has `?limit=`, but chat hardcoded 10 results.
  `/search refund --limit 2` (or `-n 2`, or `--limit=2`, anywhere in the
  argument like the other `/search` flags) now returns at most that many
  results; the default is still 10, and the raised limit actually shows
  more results because the MCP tool's evidence budget (`max_chunks`) is
  raised to match (its hard cap of 50 still applies above that). A
  missing, non-numeric, or non-positive limit prints the `/search`
  usage line, like the other value flags with no value. The `/help`
  row lists the flag (in compact placeholder form so the help table's
  no-wrap column does not truncate it), and `docs/src/chat.md` documents
  it. Pinned by thirteen new tests in `tests/test_chat_temporal.py`
  (parser shapes for the space, `=`, and `-n` forms, flag-anywhere
  with other flags, unusable-value cases, slash-command capping,
  `-n` alias, limit combined with `--type`, limit above the match
  count, usage on a bad limit, `/help` listing); the pre-existing
  parser tests were updated to the parser's new six-field return shape.

## [0.12.1] - 2026-10-27

### Fixed

- **Man page and project website now state the current release:** the
  0.12.0 release bumped `pyproject.toml` but left `man/okfsmith.1`
  ("okfsmith 0.11.1") and `docs/site/index.html` ("Latest release
  v0.11.1") stale, which the `test_packaging.py` version pins caught
  as a CI failure on the 0.12.0 commit. Both now say 0.12.1. No
  behavior change.

## [0.12.0] - 2026-10-27

### Added

- **Type/tier filter parity across all four search interfaces:** the
  CLI's `search --type` / `--tier` flags (and their filter-before-limit
  semantics from 0.11.1) now exist everywhere else too — the MCP `search`
  tool gains `type_filter` / `tier_filter` parameters, the chat REPL's
  `/search` gains `--type` / `--tier` flags (either form, anywhere in the
  argument, like `--as-of`), and the dashboard `GET /api/v1/search`
  gains `?type=` / `?trust_tier=` query parameters. The dashboard
  parameter is named `trust_tier`, not `tier`, because the dashboard's
  `/concepts` listing already uses `tier` for its own high/medium/low
  recency axis. Matching is case-insensitive everywhere, blank values
  are ignored, and an unknown trust tier is a clean error (MCP/chat) or
  a `400 bad-trust-tier` (dashboard) — never a silent empty result. On
  the MCP tool's degraded `rank_concepts` fallback path (engine
  unavailable) the filters still apply, to the already-truncated hits,
  so a filter is never silently ignored there either. Docs
  (`docs/searching.md`, `docs/mcp.md`, `docs/src/chat.md`) updated.
  Pinned by twenty-four new tests: MCP filter cases in
  `tests/test_mcp.py::TestSearchFilters` (narrowing, case-insensitivity,
  both filters combined, filter-before-limit at `limit=1`, unknown-tier
  error, blank filters ignored, no-match), dashboard cases in
  `tests/test_dashboard_api.py::TestSearchFilters` (same coverage plus
  the `400 bad-trust-tier` shape), and chat cases in
  `tests/test_chat_temporal.py` (parser shapes for `--type` / `--tier`
  including `=` form and missing-value rejection, slash-command
  narrowing, unchanged plain `/search`, garbage-tier error, `/help`
  listing the flags); the pre-existing chat parser tests were updated
  to the parser's new five-field return shape.

## [0.11.1] - 2026-10-26

### Fixed

- **`search --type` / `--tier` filters no longer lose matches below the
  `--limit` cut:** the filters used to apply *after* results were
  truncated to `--limit`, so `search ./kb refund --type guide -n 1`
  returned nothing when the only guide ranked second. The filters now
  live in `search_bundle_detailed` and apply to every partition group
  *before* truncation (same for the `search_bundle` helper), and the
  JSON `superseded_hidden` count now counts only superseded hits that
  pass the active filters. Ranking without filters is unchanged. Pinned
  by eleven new tests in `tests/test_search_filters.py` (engine-level
  filter-before-limit cases for type, tier, and the hidden count, plus
  CLI end-to-end cases); the `test_cli_search_fixes.py` search stub was
  updated to mirror the new engine contract (it now applies the filters
  itself instead of relying on CLI post-filtering).

## [0.11.0] - 2026-10-25

### Added

- **Chat REPL `/search` gains temporal replay (`--as-of`,
  `--include-superseded`):** the chat slash command now accepts the same
  temporal query flags as `okfsmith search --as-of` /
  `--include-superseded`, the MCP `search` tool's `as_of`, and the
  dashboard `GET /api/v1/search` — completing temporal-replay parity
  across all four search interfaces (the 0.10.0 notes claimed four-way
  parity, but chat's `/search` never actually accepted the flags).
  `/search refund --as-of 2026-10-01` replays validity windows and
  supersession at that instant (a superseded concept resurrects when the
  replacement was not yet valid); `--include-superseded` shows superseded
  concepts demoted last instead of hiding them. Flags may appear anywhere
  in the argument (`--as-of=<value>` also works) and quoted phrases
  survive. The flags forward to the MCP `search` tool through the shared
  BM25 engine, so a garbage `--as-of` prints a clean `Error:` line and
  the REPL stays alive, and the legacy "now" emptiness pre-check is
  skipped on the temporal path (it would otherwise wrongly report "no
  match" for a past instant that resurrects a concept). The plain
  `/search <keywords>` path is byte-for-byte unchanged, including its
  yellow no-match line. Docs (`docs/src/chat.md`, `docs/searching.md`)
  updated. Pinned by thirteen new tests in
  `tests/test_chat_temporal.py`: argument parsing (flags anywhere,
  `--as-of=` form, quoted phrases, flags-only and missing-value
  rejection) plus end-to-end REPL cases (past instant resurrects with
  the `as of` replay label, future instant keeps supersession hiding,
  `--include-superseded` shows both, default still hides superseded,
  garbage `--as-of` is a clean error, missing value prints usage,
  `/help` lists the flags).

## [0.10.0] - 2026-10-24

### Added

- **Dashboard `GET /api/v1/search` gains `as_of` temporal replay and
  `include_superseded`:** the dashboard search endpoint now accepts the same
  temporal query parameters as `okfsmith search --as-of` /
  `--include-superseded` and the MCP `search` tool's `as_of` — completing
  temporal-replay parity across all four interfaces (CLI, chat, MCP,
  dashboard). `?as_of=<ISO-8601 date or datetime>` replays validity windows
  and supersession at that instant (blank is ignored; an unparseable value
  returns `400 bad-as-of`); `?include_superseded=true` shows superseded
  concepts demoted last instead of hiding them. The response envelope now
  always reports the `as_of` instant the partitioning was evaluated at and
  `superseded_hidden` (summed across bundles on a `bundle_id=all` sweep);
  individual hit rows are unchanged. Docs (`docs/temporality.md`,
  `docs/src/temporality.md`) updated. Pinned by eight new tests in
  `tests/test_dashboard_api.py::TestSearchTemporal`: past instant resurrects
  the superseded concept (ranked ahead of the not-yet-valid replacement),
  future instant keeps supersession hiding, datetime form accepted, garbage
  value returns `400`, blank value ignored, `include_superseded` shows both,
  and the two combined.

## [0.9.0] - 2026-10-23

### Added

- **MCP `search` tool gains `as_of` temporal replay:** the MCP server's
  `search` tool now accepts an `as_of` parameter (ISO-8601 date or
  datetime) — the MCP analogue of the CLI's `--as-of` flag. Agents can ask
  what the bundle said about a topic at a past or future instant:
  validity windows and supersession are replayed at that instant through
  the same shared BM25 engine (`search_bundle_detailed`), so `policy-v1`
  surfaces again for a query run `as_of` before its replacement's
  `valid_from`. The replay instant is labeled in the response title, like
  the CLI's JSON envelope `as_of`. An unparseable value returns a clean
  `Error:` string (the tools' "never an exception" contract holds);
  blank is ignored. Docs (`docs/mcp.md`, `docs/src/mcp.md`) updated. Pinned
  by seven new tests in `tests/test_mcp.py::TestSearchAsOf`: past instant
  resurrects the superseded concept (ranked ahead of the not-yet-valid
  replacement), future instant keeps supersession hiding, datetime form
  accepted, garbage value returns `Error:` not an exception, blank value
  ignored, and combination with `include_superseded`.

## [0.8.7] - 2026-10-22

### Fixed

- **Dashboard `GET /api/v1/sync/sources` docstring drift:** the endpoint's
  contract docstring promised a `never` source status that the code never
  emits (only `ok`, `stale`, and `error` are possible). The docstring now
  lists exactly what the endpoint returns.

### Added

- **`tests/test_dashboard_sync_sources.py`:** status-contract coverage for
  `GET /api/v1/sync/sources` — previously only the empty-sources shape was
  asserted. Real `okfsmith sync` runs now pin `ok` after sync, `stale`
  after a source edit, `error` after a source delete, the permanent-failure
  reason surfacing, the 404 for an unknown bundle id, and the per-file
  behavior when a *directory* is synced (the engine expands directories into
  per-file state records; a later edit of one file goes `stale`).

## [0.8.6] - 2026-10-21

### Fixed

- **CI-only test fix (no runtime changes):**
  `test_cli_min_chars_requires_no_llm` asserted on the raw text of
  Typer's rich error panel; on CI the panel is color-styled (ANSI) and
  wrapped, so the exact phrase never matched and every matrix job went
  red for 0.8.5. The test now uses the suite's established pattern
  (wide `COLUMNS` + ANSI strip). The 0.8.5 package code was unaffected —
  this release exists so the release commit is CI-green, following the
  0.8.1/0.8.2 precedent.

## [0.8.5] - 2026-10-21

Six fixes from an external hands-on review of the offline (`--no-llm`)
path — an independent tester installed the package and ran the pipeline
in a sandbox; every finding below was reproduced against the code before
being fixed.

### Fixed

- **Offline concepts were stamped with a stale version:**
  `generated.by` on every `--no-llm` concept read `okfsmith/0.2.0`
  (a hardcoded literal in `parsers/ingest_no_llm.py`) regardless of the
  installed release. The stamp now derives from the installed
  distribution version (`okfsmith/<version>`), the same single source of
  truth as `okfsmith.__version__`.
- **PDFs now split into sections:** the PDF parser rebuilds page text
  from liteparse's font structure — lines set in a larger or bold font
  become ATX headings, so sectioning splits a multi-section PDF into one
  concept per section instead of a single document-wide concept.
  Hard-wrapped prose lines are joined back into paragraphs (lines broken
  mid-sentence no longer stay broken); list items, captions, and table
  rows are not merged.
- **Offline graph is no longer empty:** each `--no-llm` concept now ends
  with a `## See also` section linking its sibling sections of the same
  document — the previous/next section, plus any section whose title the
  section's text mentions. Links are derived only from that document
  structure and text, never invented.
- **Offline descriptions are section-specific:** the frontmatter
  `description` is derived from the section's own text (first meaningful
  sentence, trimmed) instead of one identical line —
  "Draft concept extracted without LLM; needs review" — on every
  concept. That generic line remains only as the fallback for sections
  with no body text (e.g. tables-only).

### Added

- **`--min-chars N` on `ingest` and `sync`:** the stub-prevention
  threshold (sources under ~1000 total characters produce no concepts)
  is now overridable. Lower it to ingest legitimately short notes; `0`
  disables the check. Previously the threshold was fixed and short notes
  were silently skipped with no remedy short of merging files.
- **`sources[]` in offline concepts:** `--no-llm` concepts now emit the
  same `sources[]` frontmatter the LLM pipeline produces — one entry
  citing the source document, page-pinned from the section's page span —
  plus `source_digest` with the source file's SHA-256 when the caller
  computed one (CLI ingest and the dashboard do). The docs claimed every
  concept carries `sources[]`; offline mode was the exception.

### Tests

- New `tests/test_offline_review_fixes.py` (21 tests) pins all six
  fixes, including a multi-section styled-PDF fixture, `--min-chars`
  CLI/dry-run/sync behaviour, validator cleanliness of offline bundles
  (no W001/W005/W008/W015), and graph edges from offline links.
- `test_ingest_no_llm_draft_shape` updated for derived descriptions; the
  dashboard concepts-filter test now queries a body-only term (linked
  titles are body content and legitimately match).

## [0.8.4] - 2026-10-21

### Fixed

- **Dashboard launch-token docs corrected:** the launch flow moved from a
  `?token=` query parameter to a `#token=` URL fragment (fragments are never
  sent to the server and never land on a browser's command line), but the
  module docstrings in `dashboard/server.py`, `cli/dashboard_cmd.py`, and
  `dashboard/auth.py` still described the old query-parameter flow. They now
  describe the fragment bootstrap, with the single-use `?token=` fallback
  documented as legacy (old bookmarks) only.

### Added

- **Auth-contract unit tests:** new `tests/test_dashboard_auth.py` (9 tests)
  pins `TokenAuth.check` edge cases the HTTP tests don't reach —
  case-insensitive `Bearer` scheme, whitespace trimming, a failed
  `?token=` attempt not burning the single use, the query burn not breaking
  the bearer path, and the 401 response shape
  (`WWW-Authenticate: Bearer`).

## [0.8.3] - 2026-10-20

### Fixed

- **Ingest embedding calls cut ~8x with `--embeddings`:** the
  embedding-similarity duplicate check re-embedded *every* existing
  concept's title+body for *every* new section (S sections × M existing
  concepts = S×M wasted embedding API calls). Existing concepts' vectors
  are now cached per ingest run (keyed by concept id) — each existing
  concept is embedded at most once, and only the new section's text is
  embedded per check. The cache entry is dropped when a merge changes a
  concept's body, so later sections always compare against fresh content.
  Merge decisions are unchanged (same vectors, same deterministic
  tie-break). 3 new tests in `tests/test_embeddings.py` pin the
  call-count behavior and the merge-invalidation contract.

## [0.8.2] - 2026-10-17

### Fixed

- **CI fix (take 2):** the 0.8.1 fix for
  `test_ingest_embeddings_rejected_with_no_llm` (wide panel via
  `COLUMNS=200`) was not sufficient: when color is enabled — as on CI —
  typer's rich error panel highlights option names with ANSI styles
  *inside* the words (`--embeddings` renders as styled `-` +
  `-embeddings`), so the plain-text substring never matches. The test now
  strips ANSI escape sequences before matching, keeping the wide panel
  against mid-phrase wrapping.

## [0.8.1] - 2026-10-17

### Fixed

- **CI fix:** `test_ingest_embeddings_rejected_with_no_llm` asserted on the
  `--embeddings`/`--no-llm` usage-error text, but rich wraps the error panel
  to the terminal width — on CI's narrow non-tty the message wrapped
  mid-phrase and the substring check failed on all 12 matrix jobs. The test
  now runs with `COLUMNS=200` (the file's existing `WIDE` convention), so
  the message stays on one line everywhere.

## [0.8.0] - 2026-10-17

### Added

- **Opt-in embedding-similarity duplicate detection for ingest**
  (`okfsmith ingest --embeddings openai`, or `OKFSMITH_EMBEDDINGS`):
  after the existing exact-title, same-resource, and stemmed-token
  title-similarity checks, a new branch embeds each new concept's
  title+body via any OpenAI-compatible `/embeddings` endpoint and merges
  the best existing concept at cosine similarity ≥ 0.87 — catching
  paraphrases the offline checks miss ("How to sync your vault" vs
  "Vault synchronization guide"). New module
  `okfsmith.extract.embeddings`: `Embedder` ABC, `OpenAIEmbedder`
  (injectable `httpx.Client`, transient failures retried with backoff),
  `cosine_similarity` / `embed_text` helpers, and `resolve_embedder`.
  Key handling mirrors the chat backends: the ingest `--api-key` /
  `OKFSMITH_API_KEY` is reused (legacy `OPENAI_API_KEY` only for the
  `openai` provider), keys are never sent over cleartext HTTP to
  non-loopback hosts, and `--embeddings` with `--no-llm` is a usage
  error. Without the flag, ingest stays fully offline — default behavior
  is unchanged. 35 new tests in `tests/test_embeddings.py` plus a CLI
  validation test.
- Docs: `docs/OVERVIEW.md` (Link step), `docs/commands.md` (ingest flags),
  and `docs/llm.md` (new "Embedding similarity" section) describe the
  feature truthfully; the old "v1 TODO, not yet implemented" note is gone.

## [0.7.15] - 2026-10-16

### Added

- **Regression tests pinning the 0.7.13 security hardening:** the sync-lock
  module's concurrency safety invariants now have dedicated coverage in
  `tests/test_sync_lock_safety.py` (22 tests): a lock naming a live PID is
  never reclaimed no matter its age (`acquire_sync_lock` raises
  `SyncLockedError` instead of stealing it), a dead-PID lock is reclaimed
  only once older than 10 minutes, the releaser removes the lock only when
  it still names our own PID, the `touch_sync_lock` heartbeat refreshes only
  our own lock, and the symlinked state-dir refusal. Corrupt-state recovery
  branches and the atomic state-write error path are covered too.
- **`tests/test_dashboard_settings.py` (6 tests)** for the lock-protected
  `DashboardSettings` store: `update`/`get`/`snapshot`/`clear` contract,
  snapshot-copy isolation, concurrent-update safety, and — the audit
  invariant — `os.environ` is never mutated by settings overrides.

  Together with the existing suite, `core/sync.py` is now at 96% line
  coverage and `dashboard/settings.py` at 100%.

## [0.7.14] - 2026-10-15

### Fixed

- **MCP server no longer serves a stale index until restart:** every read
  tool (`index`, `list`, `search`, `get`, `neighbors`, `traverse`,
  `provenance`, `diff`) now re-checks a cheap on-disk fingerprint (file
  path, size, mtime per `*.md`) before serving and reloads the bundle —
  rebuilding the supersession index — whenever a concept was added, edited,
  or deleted by the CLI or any other process after the server started. No
  reload happens when nothing changed, and a fingerprint failure keeps
  serving the last good in-memory state instead of raising. Regression
  tests prove post-start adds/edits/deletes are visible without restarting
  the server.

## [0.7.13] - 2026-10-15

### Security

This release fixes 10 findings from an independent security audit of the
0.7.12 codebase (trust-tier integrity, secrets handling, concurrency,
authentication, and input validation).

- **CRITICAL — `_inject_backlinks` no longer mutates `human-reviewed`
  concepts:** retroactive backlink injection now skips concepts whose trust
  tier is `human-reviewed`, so ingesting an untrusted document can no longer
  append LLM-generated text to a human-verified concept while its badge
  remains.
- **MCP server is read-only by default:** `okfsmith mcp` now registers only
  the 8 read tools unless `--allow-writes` is passed, and
  `downgrade_trust=true` from an agent is rejected unless
  `--allow-trust-downgrade` is given by the server operator.
- **Dashboard settings no longer mutate process-global `os.environ`:**
  `PUT /api/v1/settings` writes to a lock-protected in-memory store on
  `app.state`; background jobs receive an immutable config snapshot, so a
  settings change can no longer race a running ingest/sync/eval job.
- **`OPENAI_API_KEY` is now provider-scoped and cleartext HTTP is blocked:**
  the legacy key falls back only for `provider == "openai"`, and
  `OpenAICompatibleBackend` raises `LLMError` instead of sending an API key
  over non-loopback `http://`.
- **`sync.lock` never steals a live lock:** a lock naming a live PID is no
  longer treated as stale, whatever its age; reclamation now requires a dead
  (or unreadable) PID *and* age > 10 minutes. Long syncs heartbeat the lock
  via `touch_sync_lock()`.
- **MCP network transports require a token:** `--transport sse` /
  `streamable-http` now enforce a per-launch bearer token
  (`--auth-token` / `OKFSMITH_MCP_TOKEN` / auto-generated and printed once).
- **Dashboard bootstrap token moved to URL fragment:** the launch URL is now
  `#token=...` instead of `?token=...`, so the token no longer appears in the
  OS process table; the frontend sends it as an `Authorization` header.
- **Re-ingest stamps `supersedes`:** when plain `ingest` creates a `-2`/`-3`
  suffixed duplicate, the new concept's frontmatter records
  `supersedes: [<old id>]` so the temporal model demotes the stale version in
  search/RAG.
- **`eval/golden.json` size caps:** `load_golden_set()` now refuses files
  over 5 MiB (`golden-too-large`) and sets over 1,000 questions
  (`golden-too-many`).
- **History file permissions + single version source:** `~/.okfsmith` is
  `0o700` and the history file `0o600`; `__version__` now comes from
  `importlib.metadata` instead of a second hardcoded string.

## [0.7.12] - 2026-10-14

### Fixed
- **Validator now honors the M28 frontmatter size guard like the bundle
  loader:** a frontmatter block larger than 20,000 lines or 1,000,000
  characters is treated as unparseable (E001) instead of being parsed
  normally. The loader has always refused such blocks (`parse_frontmatter`
  returns empty metadata and keeps the whole text as the body) to avoid
  feeding unbounded input to the YAML parser, but the validator's splitter
  parsed them anyway — so a concept whose metadata the runtime silently
  drops could validate cleanly, and the `validate` command was the one entry
  point without the DoS guard. The splitter now delegates to the loader's
  own `_MAX_FRONTMATTER_LINES` / `_MAX_FRONTMATTER_CHARS` constants, so
  validator and loader agree — the same parity pattern as the 0.7.9
  closing-fence, 0.7.10 W017, and 0.7.11 BOM fixes. Four regression tests pin
  both guard limits and the exact boundary (20,000 lines / 1,000,000 chars
  still parse), plus the end-to-end E001 case and the validator/loader split
  agreement.

## [0.7.11] - 2026-10-13

### Fixed
- **Validator no longer fails BOM-prefixed concepts with E001:** the
  frontmatter splitter (`_split_frontmatter`) saw a leading UTF-8 BOM
  (`"\ufeff---"`) as the first line and — because `str.strip()` does not
  remove U+FEFF — concluded the file had no frontmatter block, emitting a
  hard E001 ("no parseable YAML frontmatter block found"), while the bundle
  loader (`parse_frontmatter`, rule L22) has always stripped the BOM and
  loaded the concept fine. Windows editors commonly save files with a BOM,
  so a perfectly valid concept was rejected by validation but accepted
  everywhere else. The splitter now strips the BOM first, delegating to the
  loader's own `_BOM` constant, so validator and loader agree — the same
  parity pattern as the 0.7.9 closing-fence and 0.7.10 W017 fixes. A
  BOM-prefixed root `index.md` frontmatter block gets the same treatment
  (it shares the splitter). Two regression tests pin the no-E001 case and
  the validator/loader split agreement.

## [0.7.10] - 2026-10-12

### Fixed
- **W017 no longer warns on valid same-day afternoon windows:** the
  validator's empty-window check compared `parse_temporal(valid_until)`'s
  midnight with `parse_temporal(valid_from)`, while the retrieval engine
  evaluates a date-only `valid_until` with inclusive end-of-day semantics
  (`_parse_window_end`: the whole day through 23:59:59.999999 UTC). A concept
  with `valid_from: 2026-03-31T12:00:00` and `valid_until: 2026-03-31` is
  window-valid all afternoon at runtime (retrieval reports `current`), yet
  the validator warned "`valid_until` … is before `valid_from`; the concept
  is never window-valid". W017 now delegates to the retrieval engine's own
  `_parse_window_end` rule for `valid_until`, so validator and retrieval
  agree — the same parity pattern as the 0.7.9 frontmatter-fence fix.
  Truly inverted windows (e.g. `valid_from: 2026-04-01`,
  `valid_until: 2026-03-31`) still warn, and the W016 malformedness checks
  are unchanged. Three regression tests pin the no-warning case, the
  validator/retrieval agreement, and the still-warns case.

## [0.7.9] - 2026-10-11

### Fixed
- **Validator rejected valid concepts containing an indented `---` line:**
  the validator's frontmatter splitter closed the frontmatter block at *any*
  line that looked like `---`, while the bundle loader (rule M24) only
  accepts a closing fence at column 0 — an indented `---` inside a YAML
  block scalar is content, not a fence. A concept whose `description: |`
  block scalar contained an indented `---` line (with `type:` after it) had
  its frontmatter truncated mid-block by the validator: `type` landed in
  the validator's "body" and the file failed with a hard E002
  (`frontmatter 'type' is missing`), even though `Bundle.load`, search, and
  the CLI all treated it as perfectly valid. All frontmatter-dependent
  warnings were likewise computed on the truncated frontmatter. The
  validator now delegates to the loader's own `_closing_fence` rule, so both
  agree; a document with no column-0 closing fence still yields E001, as
  before. Three regression tests pin the split parity, the no-E002 case,
  and the still-E001 case.

## [0.7.8] - 2026-10-10

### Fixed
- **MCP documentation described a read-only server that no longer exists:**
  `docs/src/mcp.md` (and the built `docs/mcp.html` / `llms.txt`) called
  `okfsmith mcp` a "read-only MCP server", promised "your bundle is never
  modified", said it "exposes eight tools", and closed with "The server is
  fully **read-only** — there is no tool that writes, edits, or deletes
  concepts… without fear." All of that has been false since the governed
  write-back tools shipped in 0.4.1: `build_server` registers twelve tools,
  including `preview_write_concept`, `write_concept`, `update_concept`, and
  `audit_log`, with no read-only flag or gate. The docs now describe the
  real surface — eight read tools plus four governed write-back tools —
  including the actual governance (writes land `unverified` with `verified`
  markers stripped, are validator-gated and rolled back on new errors,
  provenance-stamped, appended to the audit log, never silently overwrite
  an existing concept, and need explicit `downgrade_trust=true` to touch a
  human-reviewed concept), and honestly note that a strictly read-only
  server requires serving a copy or a read-only mount today. README's MCP
  paragraph (which listed only five tools) and `docs/src/cli.md` ("eight
  MCP tools") are corrected the same way. Two new regression tests in
  `tests/test_packaging.py` parse the `server.tool(...)` registrations out
  of `build_server`'s source and fail if a registered tool is ever
  undocumented in the MCP guide or README again, or if the read-only false
  claims return; they run as text checks so they also execute in the CI
  test job, which installs no `mcp` extra.

## [0.7.7] - 2026-10-09

### Fixed
- **Public pages stated a release that was no longer current:** the
  project website (`docs/site/index.html`) said "Latest release v0.6.0"
  in its PyPI card and "okfsmith v0.6.0" in the footer, and the man page
  (`man/okfsmith.1`) still carried "okfsmith 0.1.0" in its `.TH` header —
  while the shipped package was already at 0.7.6. Anyone landing on the
  site or reading the man page was told the current release was several
  releases behind the truth. All three mentions now state the version
  this package declares, and two new regression tests
  (`test_website_states_current_release`,
  `test_man_page_states_current_version` in `tests/test_packaging.py`)
  read the version from `pyproject.toml` and fail if the website or the
  man page ever drift behind it again — the same guard pattern as the
  dashboard missing-deps hint fix in 0.7.6.

## [0.7.6] - 2026-10-08

### Fixed
- **Dashboard missing-deps hint named pre-0.6.1 dependency pins:** when
  the dashboard extras were missing, `okfsmith dashboard` told users to
  run `pip install "fastapi>=0.110,<0.122" "uvicorn>=0.29,<0.32"` —
  ranges entirely below the floors this package has declared since
  0.6.1 (`fastapi>=0.122,<0.143`, `uvicorn>=0.35,<0.55`), and the
  `<0.122` line pulls the starlette 0.50.x releases the 0.6.1 floor
  raise was made to escape. Following the hint therefore installed an
  environment that violated okfsmith's own metadata. The hint now
  names the declared constraints. Covered by a new regression test
  (`test_dashboard_cmd_missing_deps_hint_matches_declared_pins`) that
  reads the specifiers from `pyproject.toml` and fails if the hint and
  the declared pins ever drift apart again; the previous
  missing-deps test asserted only the error code, which is how the
  stale hint survived the 0.6.1 floor raise.

## [0.7.5] - 2026-10-07

### Fixed
- **Dashboard port probe gives the correct answer on Windows:**
  `find_free_port` probed with `SO_REUSEADDR`, which on Windows lets a
  probe bind a port another process is already listening on — so an
  occupied port was reported as free and `serve()` would then fail when
  uvicorn tried to bind it. The probe now uses a plain bind, which asks
  exactly the question the launcher needs answered on every platform
  (a `TIME_WAIT` port now counts as taken and the launcher moves to the
  next port, which it reports). Caught by the new launch-layer tests
  failing on all Windows CI jobs while Linux/macOS passed.

## [0.7.4] - 2026-10-07

### Fixed
- **Dashboard launch no longer crashes at the top of the port range:**
  `find_free_port` scanned upward without bound, so when port 65535 was
  occupied the scan walked past the last valid port and died with a raw
  `OverflowError: bind(): port must be 0-65535` traceback. The scan is
  now bounded at 65535 and raises a clear `OSError`
  ("no free loopback port in range …; free a port or pass a lower
  --port"), which the `okfsmith dashboard` command reports as
  `error [dashboard-start-failed]: …` with exit code 1. Out-of-range
  preferred ports are rejected with `ValueError` instead of probing.

### Added
- **Test coverage for the dashboard launch layer:**
  `tests/test_dashboard_launch.py` (17 tests) pins `find_free_port`
  (free/occupied/exhausted/out-of-range), `serve` (loopback-only bind,
  access-log-off token hygiene, `--no-open`, browser-failure fallback,
  occupied-port fallback message), and the `dashboard` command's error
  exits (bad port, bad dir, missing deps, start failure). This layer
  previously had no tests at all.

## [0.7.3] - 2026-10-06

### Fixed
- **Search index builds ~2x faster (stemmer memoization):** the BM25
  stemmer is a pure function called once per token, but token
  vocabularies repeat heavily, so `SearchIndex.from_bundle` re-ran the
  suffix-stripping logic ~millions of times per build — profiling showed
  `stem()` dominating index-construction time (6M+ `endswith` calls for
  5,000 concepts). `stem` is now memoized with an LRU cache (64k
  entries); the cache is a pure-function memo, so results and ranking are
  byte-identical (verified differentially against the old logic over
  3,181 corpus + edge-case + random words, zero mismatches). On the
  5,000-concept benchmark corpus, `from_bundle` dropped from ~3.7–5.2s to
  ~2.1s, giving the `< 5 s` perf-budget tests comfortable headroom under
  load. All existing parity/determinism tests still pass unchanged.

## [0.7.2] - 2026-10-05

### Added
- **Test coverage for the dashboard background-job manager:** the SSE
  job infrastructure (`okfsmith.dashboard.jobs` — `Job` lifecycle, step
  timing, terminal `{"status": ...}` publication, `JobManager`
  submit/evict/list, `sse_format`, `new_id`) previously had a single
  retention test; it is now pinned by `tests/test_dashboard_jobs.py`
  (22 tests), covering step-transition timing stamps, honest close-out
  of open steps on finish, queue wake-ups, bounded retention that never
  evicts active jobs, worker-exception → error-status conversion, and
  concurrent-emit thread safety.

## [0.7.1] - 2026-10-04

### Fixed
- **Shared section-concept link resolution for `okfsmith graph` and W001:**
  links written in a per-section concept (id `doc/section`) are relative to
  the source *document*, but only the dashboard's Explore graph applied that
  rule (0.5.1) — `okfsmith graph` reported such links as dead and `validate`
  raised a spurious W001 for them (e.g. `alpha/alpha-guide` linking
  `beta.md` when `beta` was split into per-section concepts). The rule now
  lives in the shared `okfsmith.links` resolver: on a miss, the target is
  retried at each ancestor level of the linking concept's id, and a target
  naming a whole document split into sections resolves to that document's
  primary section concept (section slug == file stem, else
  earliest-generated, else alphabetical). `okfsmith graph`, the dashboard
  graph, and W001 now agree; genuinely broken links are still dead, and
  links escaping the bundle root still resolve dead (the fallback never runs
  for them). Covered by `tests/test_links_section_fallback.py` (11 tests).

## [0.7.0] - 2026-10-03

### Added
- **Native Anthropic Messages API backend:** `--provider anthropic`
  (or just `ANTHROPIC_API_KEY` with no provider/base configured) now
  speaks Anthropic's native API directly — `POST
  https://api.anthropic.com/v1/messages` with the `x-api-key` and
  `anthropic-version` headers — instead of warning that the native API
  "cannot be called directly" and falling back to Ollama. This closes the
  last `TODO` in the codebase. System prompts are hoisted into the API's
  native `system` parameter, consecutive same-role turns are merged to
  satisfy the API's alternation rule, and reply text blocks are
  concatenated in order. Key precedence for the provider: `--api-key` →
  `OKFSMITH_API_KEY` → `ANTHROPIC_API_KEY` (provider-scoped, never leaks
  into other providers) → legacy `OPENAI_API_KEY`. Default model for the
  provider is `claude-haiku-4-5` (`--model` / `OKFSMITH_MODEL` override).
  A custom `--api-base` with the anthropic provider is treated as the
  Messages API host (`/v1/messages` is appended; the OpenAI-compat
  bare-host `/v1` rule does not apply). Covered by
  `tests/test_llm_anthropic.py` (32 tests); the dashboard provider list
  labels it "Native Anthropic Messages API".

## [0.6.1] - 2026-10-01

### Fixed
- **CI audit gate red: dependency security floors.** The `pip-audit` step in
  CI failed on published advisories: `fastmcp` 2.13.0.2 (PYSEC-2026-2474,
  PYSEC-2026-2475, PYSEC-2026-2476, GHSA-rcfx-77hg-w2wv) and `starlette`
  0.50.x (PYSEC-2026-161, PYSEC-2026-248, PYSEC-2026-249, PYSEC-2026-2280,
  PYSEC-2026-2281). Root cause: the old `uvicorn<0.32` cap forced pip to
  resolve the vulnerable fastmcp 2.13.0.2 (fastmcp>=3.2 needs
  `uvicorn>=0.35`), and `fastapi<0.122` pinned the vulnerable starlette
  0.50.x. Floors raised: `fastapi>=0.122,<0.143` (pulls starlette>=1.x),
  `uvicorn>=0.35,<0.55`, `fastmcp>=3.2,<5` (mcp extra). The audit step now
  also upgrades pip itself before running pip-audit, so the runner's pip
  CVEs can't fail the gate.

## [0.6.0] - 2026-10-01

### Added
- **Similarity-based entity resolution in the extraction pipeline:** dedup
  (`_find_duplicate`) gains a third branch after exact normalized-title match
  and same-resource match — a Jaccard coefficient over stemmed title tokens
  (`title_similarity`, reusing the search module's tokenizer + stemmer),
  merging candidates at similarity ≥ 0.8 with deterministic id tie-breaking.
  This is the dependency-free, offline-safe stand-in for the embedding
  similarity the pipeline previously logged as a v1 TODO: no model downloads,
  no network, reproducible across processes. Exact-match precedence is
  unchanged; low-overlap titles (e.g. "Incremental Sync" vs
  "Incremental Sync Guide", 2/3) still stay separate. Covered by
  `tests/test_extract_similarity.py` (15 tests).

## [0.5.2] - 2026-09-29

### Fixed
- **Dashboard frontend missing from the PyPI wheel:** the 0.5.1 wheel shipped
  only the dashboard's Python files, so a pip-installed
  `okfsmith dashboard` showed the "frontend bundle has not been built yet"
  placeholder instead of the SPA. `[tool.setuptools.package-data]` now
  includes `okfsmith/dashboard/static/*` in wheels and sdists, with
  regression tests (`tests/test_packaging.py`) guarding every runtime data
  directory against the same mistake.
- **Stale `test_version`:** `tests/test_core_smoke.py::test_version`
  hardcoded `"0.3.2"` and failed on every release since; it now compares
  `okfsmith.__version__` against the version declared in `pyproject.toml`.

## [0.5.1] - 2026-09-28

### Fixed
- **Knowledge-graph edge resolution for section concepts:** when a document
  is split into per-section concepts (id `doc/section`), markdown links in
  those concepts are relative to the source *document*, but the resolver
  treated the id as a file path — so `guide/related` linking `other.md`
  produced a dead `guide/other` edge (hidden entirely by the dashboard
  API) instead of linking the `other` document's primary concept. Links
  now resolve to the target document's primary section concept; genuinely
  broken links are still marked dead, and closer-scope nested ids still
  win. Found during demo testing of the v0.5.0 dashboard.

## [0.5.0] - 2026-09-28

### Added
- **Web dashboard (`okfsmith dashboard`):** a local-first web UI covering
  all ten product areas — Overview, Ingest (drag-and-drop with live
  parse → chunk → embed → validate → index progress), Explore
  (interactive knowledge graph), Temporal, Chat (grounded, with clickable
  citations), Validate, MCP, Eval, Doctor, and Settings. Binds only to
  `127.0.0.1`, per-launch token auth, default port 8931 with free-port
  fallback, fully offline packaged assets (no CDN). The knowledge graph
  renders ECharts-style: solid cluster-colored circles with labels
  inside, degree-scaled hubs, edge-to-edge arrows, and a cluster legend.
  See the [Web dashboard guide](https://bilal-junaid-jiwani.github.io/okfsmith/dashboard.html).

## [0.4.1] - 2026-09-28

### Fixed
- **Runtime `__version__` mismatch:** `okfsmith --version` and the chat
  startup banner reported `0.3.2` because `src/okfsmith/__init__.py` was
  never bumped in the v0.4.0 release commit (only `pyproject.toml` was).
  Now `__version__ = "0.4.1"` everywhere; single source of truth kept in
  sync by the release checklist.


### Added
- **`okfsmith eval` (P4):** golden-set evaluation harness — the RAG Triad
  (context relevancy, faithfulness, answer relevancy) per question, not just
  averages. Golden Q&A sets live at `<bundle>/eval/golden.json`
  (`{id, question, expected_answer, must_cite, tags}`; `okfsmith eval BUNDLE
  --init-sample` writes a starter set from the bundle's own concepts;
  malformed files fail as `error [golden-invalid]` / `error [golden-schema]`,
  never a traceback). Retrieval reuses the shared BM25 engine (same ranking
  as `search`/chat/MCP, including temporal supersession hiding with
  `--as-of` and `--include-superseded`). Keyless `--no-llm` heuristic scoring
  works end-to-end; with an LLM backend configured, the judge generates
  answers and scores metrics as `llm-judge`, degrading per-metric to
  heuristics on failure — every score is method-labeled, never presented as
  LLM-judged when it isn't. Per-question table with pass/fail vs thresholds
  (defaults 0.6 / 0.6 / 0.4, `--metric-threshold` overrides all) plus the
  actionable retrieval-vs-generation diagnosis for every failure (a golden
  `must_cite` concept not retrieved → retrieval; retrieved but answer wrong
  → generation). `--fail-under <0-100>` gates CI (exit 0 pass, exit 1 below);
  `--format json` emits the full machine-readable report. Sample golden set
  shipped at `examples/bundles/okf-primer/eval/golden.json`; new docs page
  `docs/eval.html`; CLI reference, README, SITEMAP, and man page updated.
- **`okfsmith eval` golden-set sanity warnings:** every question now gets a
  non-gating reference-support check — when a non-empty `expected_answer`
  shares almost no vocabulary with the retrieved context, the question
  carries a `warnings` entry (rendered as `!` lines in CLI output and in the
  JSON report) asking a human to verify the golden record. The gate still
  measures bundle quality only; a deliberately salted fabrication can evade
  this keyless check (documented in `docs/eval.html`).
- **MCP governed write-back:** four new tools on the MCP server —
  `preview_write_concept` (side-effect-free dry run showing the exact id,
  file path, frontmatter with provenance block, and serialized content),
  `write_concept` (create), `update_concept` (patch title/body/sources/links,
  with `dry_run` diff previews), and `audit_log` (reads the append-only
  `<bundle>/.okfsmith/audit.jsonl`). Writes are atomic (temp file +
  same-filesystem claim — creates let exactly one concurrent writer win via
  an atomic link, updates rename over the old file),
  always land at the `unverified` trust tier (any `verified` markers in
  input are stripped), stamp a `provenance` history entry in frontmatter
  (actor `mcp:<tool>`, UTC timestamp, input sources), are gated on the
  bundle validator (new errors ⇒ refused and rolled back; validator failure
  fails closed), never overwrite an existing concept (collisions return a
  structured error suggesting `update_concept`), and refuse to alter
  human-reviewed concepts without explicit `downgrade_trust=true` (the
  downgrade removes the `verified` marker and is recorded in provenance).
- **Temporal model (P2):** time-aware retrieval over `valid_from` /
  `valid_until` / `supersedes` / `last_verified` frontmatter. Retrieval
  groups hits by currency — validity window, then supersession, then trust
  tier, then `last_verified` recency (BM25 score orders hits within a
  group; trust and recency are tie-breakers; recency alone never demotes a
  human-reviewed concept below an unverified one). Concepts outside their
  validity window are demoted but still shown (marked `expired` / `future`);
  superseded concepts are hidden by default (shown last with
  `--include-superseded`, marked `superseded→<id>`) and never deleted.
  New CLI surface: `okfsmith search --as-of <ISO-8601 date|datetime>`
  replays validity and supersession chains at that instant;
  `--include-superseded` reveals hidden predecessors. `list` gains a
  `Valid` column (`—` for concepts with no temporal fields) and JSON
  `temporal_status`; `read` appends a one-line `[temporal: …]` badge for
  temporal/superseded concepts (plain current concepts print byte-identical
  output) and JSON `temporal_status`; `search` JSON always reports `as_of`
  and `superseded_hidden`. `validate` gains advisory warnings W016–W020
  (malformed temporal fields, `valid_until` before `valid_from`, dangling
  `supersedes` references, supersession cycles, future `last_verified`);
  warnings never affect conformance. `sync` carries temporal frontmatter
  over onto re-ingested concepts that keep the same ids (source values
  win); renamed/restructured concepts start fresh, and `sync` never
  auto-stamps `supersedes`. Malformed temporal frontmatter is untrusted
  input: it degrades to validator warnings, never tracebacks or eval/path
  use; `supersedes` lists are capped at 100 entries. The shared BM25
  engine applies the same ranking to CLI, chat, and MCP. New docs page
  `docs/temporality.html`; validation/CLI/syncing/searching docs, README,
  SITEMAP, and man page updated.
- `okfsmith sync BUNDLE SOURCE...`: incremental synchronization (P1).
  Each source file is SHA-256 fingerprinted and diffed against
  `<bundle>/.okfsmith/sync-state.json`; only new, changed, renamed, or
  deleted files are processed. `added` ingests (same LLM / `--no-llm`
  path as `ingest`); `updated` re-ingests and *replaces* the old
  concepts under the same ids (never `name-2` duplicates);
  `renamed` (identical content hash at a new path) keeps concept ids
  and history, rewriting only the `resource` provenance; `removed`
  deletes the file's concepts. Additions are applied before
  deletions. State writes are atomic (temp-file + rename) and resumable:
  an interrupted run leaves `incomplete: true` and the next run adopts
  already-ingested concepts instead of duplicating them. Safety rules:
  pre-flight on updates (a changed file whose new content would not
  ingest keeps its old concepts — reported `skipped`, never wiped),
  shared identical content is reference-counted, deletions are scoped
  to the sources passed in the current run, concept deletion is
  confined to the bundle root, and unreadable files become per-file
  `failed` rows instead of aborting the run. Modes: one-shot by
  default (`--poll` makes it explicit), `--watch` re-scans on a timer
  (`--interval` seconds, default 5; Ctrl-C stops cleanly),
  `--dry-run` previews without writing, `--format text|json` (stable
  JSON shape: `bundle`, `sources`, `dry_run`, `resumed`, `summary`,
  `files`; errors also come back as JSON error objects). New modules:
  `okfsmith.core.sync` (state, `plan_sync`, concept helpers),
  `okfsmith.cli.sync` (engine + rendering + watch loop);
  `Bundle.delete_concept()` (path-confined) and
  `dedup.unrecord_digest()` (stale manifest cleanup on replace/delete).
  39 new tests in `tests/test_sync.py`. Guides: `docs/src/syncing.md`
  (new docs-site page), `docs/commands.md`, `docs/src/cli.md`, man
  page, README CLI table. This addresses deferred item M1 (re-ingest
  pruning) for the sync path — see below.
- `okfsmith search BUNDLE QUERY`: BM25 full-text search over a bundle,
  stdlib-only (no new dependencies). Query syntax: bare terms, quoted
  phrases (`"knowledge graph"`), exclusions (`-deprecated`); an
  unbalanced quote is treated as a phrase, never an error. Tokenizer
  lowercases, splits on non-alphanumeric runs, drops ~40 English
  stopwords, and applies a small deterministic suffix stemmer
  (`sses→ss`, `ies→i`, `ing`/`ed`/`s` with length guards), so `running`
  matches `run`. Field weights: concept id/title ×3, description/tags
  ×2, body ×1; BM25 with k1=1.2, b=0.75; scores sort descending, ties
  broken by concept id for deterministic ordering. Flags: `--limit`/`-n`
  (default 10, must be ≥1), `--format text|json`, `--tier`, `--type`
  (same semantics as `list`). Text output is a rich table
  `Score | ID | Type | Title | Tier` (IDs never truncated) plus an
  `N result(s)` line; zero results exits 0 with `0 result(s)` and a
  stderr hint. JSON shape: `{"query", "results":
  [{"id","type","title","tier","score"}], "count"}`. Empty query is a
  usage error (exit 2); all failures print `error [CODE]:` + hint, never
  a traceback. The MCP server's `search` tool and the chat REPL's
  `/search` use the same engine, so CLI/MCP/chat results rank
  identically; `rank_concepts` is kept as a deprecated thin shim.
  No persistent on-disk index in v1 (built in memory per invocation;
  once at MCP startup). Guide: `docs/searching.md`.
- Docs: new `docs/searching.md` user guide (query syntax, tokenization,
  field weights, JSON shape, CLI/MCP/chat parity); README CLI table now
  lists `search`, documents `list --type`, and shows the correct
  `okfsmith chat v0.3.0` banner.

### Fixed
- **Adversarial QA, final pass — MCP concurrent-create race (HIGH):**
  simultaneous `write_concept` calls for the same slug could all report
  success — the check-then-write (`exists()` → `os.replace`) let N threads
  pass the existence check before any rename, so losers silently clobbered
  the winner while each appended an audit entry. Creates now claim the
  destination atomically with `os.link` (same-directory temp file, so the
  link is same-filesystem): exactly one writer wins, the rest get
  `Error: … already exists` with an `update_concept` hint, and no audit
  entry is written for refused duplicates. Updates (`overwrite=True`) still
  use `os.replace` — last-writer-wins is correct there and fully audited.
- **Adversarial QA, final pass — sync dedup-shared update (HIGH):** when an
  updated file dedup-skipped against a donor's identical content, the state
  entry kept the OLD digest and the old concepts' ids (the donor fallback
  only applied when no stale ids were found). Deleting the donor then
  orphaned live content: the bundle silently lost concepts the source file
  still contained. A dedup-shared update now always records the new digest
  and the donor's concept ids (shared ownership), so deleting the donor
  keeps the shared concepts and the next sync is a clean no-op.
- **Adversarial QA, final pass — temporal chain resolution (HIGH):**
  `SupersessionIndex.resolve_head` enumerated all simple paths with no
  memoization — exponential blowup on branching DAGs from frontmatter (32
  concepts: `list` 18.7s, `search` 17.7s; 40 nodes ≈ minutes). It is now a
  memoized dynamic program over `(concept, at)`: O(V+E) per retrieval pass,
  exact on acyclic graphs (differential-tested against the old algorithm on
  hundreds of random DAGs), deterministic and terminating on cyclic input
  (the depth cap it replaces is gone; over-long chains now resolve to the
  true head). The 32-node hostile bundle lists in ~0.2s.
- **Adversarial QA, final pass — symlinked sync source (MEDIUM):** syncing
  through a symlinked source root printed "skipped: source is a symlink"
  and then deleted every concept synced from the real directory (the
  resolved path still scoped the deletions). A refused source root is now
  excluded from deletion scoping — the bundle is untouched; real-directory
  syncs still detect deletions normally.
- **Adversarial QA, final pass — watch-mode staleness (LOW):** the
  mtime+size fast path is blind to a same-size edit with a preserved
  mtime. Watch mode now runs a full re-hash pass every 5 minutes
  (`_WATCH_FULL_VERIFY_INTERVAL`), bounding how long such a change can go
  unnoticed; the limitation is documented in the `--watch` help text.
- **Adversarial QA, final pass — eval threshold types (LOW):**
  `run_eval()` with a wrongly-typed `metric_threshold` (`"0.9"`, `[0.9]`,
  `{"context_relevancy": "high"}`, `True`) or `fail_under` (`"50"`, `nan`)
  leaked a raw `TypeError`; all such inputs now raise
  `EvalError("bad-threshold")` (the CLI already rejected them with exit 2).
- **Adversarial QA, final pass — eval golden-set sanity (MEDIUM):** the
  golden `expected_answer` was never compared against the bundle — a
  fabricated reference answer passed the gate with full confidence. Every
  question now gets a non-gating reference-support check: when a non-empty
  `expected_answer` shares almost no vocabulary with the retrieved
  context, the question carries a `warnings` entry (CLI `!` lines + JSON
  report field) asking a human to verify the golden record. The limitation
  (a deliberately salted fabrication can evade the keyless check) is
  documented in `docs/eval.html`.
- **Adversarial QA, final pass — MCP write-back (1 MEDIUM, 4 LOW):**
  `_reload_bundle` now evicts in-memory phantom concepts backed by
  `.preview-*.md` validation temps (a concurrent preview's temp file could
  previously be served by `get`/`list`); `update_concept` no-op detection
  is whitespace-normalized (a semantically identical body patch on the
  conventional blank-line-after-frontmatter form no longer rewrites the
  file or spams audit/provenance); `preview_write_concept` only prunes
  directories it created itself (pre-existing empty dirs survive);
  `sources`/`links` deeper than 32 levels, cyclic, over 10k nested items,
  or over 1M chars are refused with a clean error (previously
  `RecursionError` or multi-MB files + validator CPU burn); the recursive
  sanitizers are depth-limited and cycle-safe as defense in depth; a
  symlinked `.okfsmith/` directory now fails writes closed (rolled back,
  nothing audited outside the bundle).
- **MCP expansion (reviewer-1, 10 findings on the P6 MCP expansion):**
  continuation-token paging is now computed over result *items* only —
  notes and `##` section headers no longer consume the `max_chunks`
  budget, "N more" counts remaining items, and follow-on pages rebuild
  page 1 with the same unit-only budget, so paged output round-trips to
  exactly the unpaged item output (previously page 1 was built over
  notes+items while later pages used items only, silently dropping hits
  whenever notes were present); out-of-range tokens return a clean
  `Error: … out of range` instead of a bare "(continued)" header; the
  invalid-token error no longer claims a token could be "from another
  query" — tokens are opaque result-offset cursors; `max_tokens=0` now
  emits no item content (with the truncation marker and no
  un-progressable token) while negative/unparseable values are
  documented and treated as unbounded; `sync-state.json` source paths are
  treated as untrusted manifest entries in `diff` and `provenance` —
  only bundle-contained, non-symlink paths are hashed and displayed
  (bundle-relative, never absolute), outside paths, `..` escapes, and
  symlinks are skipped with an `untrusted manifest` marker instead of
  leaking host file digests/paths; `provenance` ingested records moved
  to their own section, appear exactly once (not under every
  `sources[]` entry), and are visible even when `sources[]` is absent;
  sync-state diff removed-entries render id plus an honest
  title/sha-unavailable detail instead of a bare id; `diff(against=…)`
  pre-scans with a 5000-file cap and rejects non-bundle directories
  before loading, so it can no longer walk `/` for seconds before
  failing; the `search` docs row now describes BM25 ranking (title
  highest, body lowest).
Fixed in this cycle from the pre-release QA audit (full details in the
QA bug report); criticals and highs listed, mediums/lows summarized.
- **Sync hardening (reviewer-1, 10 findings on `okfsmith sync`):**
  symlinked sources are now skipped with a per-file warning row instead of
  ingesting outside content (resolved-outside paths can never enter the
  sync state); an updated file's state entry records only the concepts its
  own new content produced, so deleting the last sharer of identical
  content deletes the stale concepts (per-concept owner lists via
  `core.sync.concept_owners`); the dedup-manifest digest record is kept
  while any other state entry still references the digest; files under the
  bundle directory are excluded from source scanning (with a note), so a
  bundle inside the synced tree can no longer self-ingest; the sync state
  refuses to write through a symlinked `<bundle>/.okfsmith/`
  (`error [sync-refused]`, audit-C1 pattern); non-UTF-8 filenames now
  round-trip through the state file reversibly (no more phantom renames —
  second sync reports 0 changes); concurrent syncs serialize on
  `<bundle>/.okfsmith/sync.lock` (`O_CREAT|O_EXCL`, stale locks reclaimed,
  loser exits with clean `error [sync-locked]`); watch-mode
  `--format json` is now JSONL (one compact object per line per cycle),
  documented in `--help` and `docs/src/syncing.md`; sources that can never
  succeed without user action (e.g. `.docx` without the `office` extra)
  are recorded as permanent per-source failures and reported every run
  without setting the `incomplete` flag (no more resume nag);
  `docs/src/syncing.md` safety wording updated to the actual symlink
  behavior. 18 new regression tests in `tests/test_sync.py`.
- **Critical (10):** symlink escapes confined to the bundle root in
  `ensure_index`/`append_log` (C1); concept ids `index`/`log` no longer
  overwrite the reserved files (C2); same-stem files in different
  directories no longer silently overwrite each other on ingest (C3);
  non-mapping/invalid-YAML frontmatter is preserved, not silently
  discarded on load+resave (C4); UTF-16 sources no longer ingest as
  NUL-garbage concepts (C5); validator no longer follows symlinked
  `.md` files or blesses escaping links (C6); slug collisions no longer
  silently overwrite concepts (C7); non-UTF-8 `.md` now yields
  `error [unreadable-file]` naming the file instead of a
  `UnicodeDecodeError` traceback in `read`/`validate`/`list`/`graph`/
  `chat` (C8); impossible YAML dates report E001 instead of crashing
  with `ValueError` (C9); scalar `verified`/`tags` frontmatter
  (e.g. `verified: yes`) no longer crash MCP tools and CLI trust paths
  with `TypeError` (C10).
- **High (17):** unreadable directory-discovered files report a per-file
  "failed" row instead of aborting the batch with `PermissionError`
  (H1); concurrent ingests no longer lose index entries (H2);
  quadratic link regexes hardened against crafted-input DoS (H3); deep
  YAML nesting is caught instead of crashing with `RecursionError`
  (H4); text-only Notion exports (no `_files/` dir) are recognized
  (H5); nested ZIPs are parsed to documented depth 1 instead of being
  silently skipped (H6); `graph --output` no longer silently overwrites
  existing files (H7) and handles directory/missing-parent targets
  cleanly across formats (H8); `ingest` with a file path as the bundle
  emits `error [not-a-directory]` (H9); FIFO/non-file ingest sources
  get a clean error instead of `NotADirectoryError` (H10); `init` I/O
  failures surface `error [io-error]` (H11); directories named `*.md`
  no longer crash `list`/`read`/`validate` (H12); `read --format json`
  handles non-JSON-native frontmatter values (H13); null bytes in link
  targets no longer crash `graph` (H14); over-long titles are truncated
  to filesystem-safe lengths (H15); LLM transport failures retry instead
  of aborting the whole extraction run (H16); `Bundle.load` no longer
  hangs on a FIFO named `*.md` (H17).
- **Medium/low (30 + 25):** summary of the remaining audit fixes —
  BOM handling in titles/frontmatter (M9), latin-1 mojibake flagged not
  silently corrupted (M10), binary-file detection on ingest (M11),
  `--dry-run` dedup-manifest parity
  (M18), parse errors reported accurately instead of the stub-prevention
  message (M2), phantom `'---'` concepts from frontmatter'd sources
  (M3), non-UTF-8 filename log encoding (M8), `validate --strict` output
  matches its exit code (M7), titled-link W001/W002 false positives
  (M12), code-block/graph-vs-validator link disagreements (M13, L3),
  mermaid node-ID collisions (M15), `check()` no longer creates missing
  dirs (M16), chat `/model` typo no longer kills the REPL session
  (M25), `graph --format text` inflection and other low-severity
  polish (L1–L25); stale `--bundle` flag usage removed from the MCP
  README (M26).
- **okfsmith eval (reviewer-2, 4 findings on the P4 eval harness):** a golden
  `must_cite` concept that retrieval never surfaced now fails its question
  with a `retrieval` diagnosis (previously it silently passed whenever the
  metric scores cleared their thresholds); the run's judge mode is derived
  from the per-score method labels alone — a configured LLM judge whose
  every call fails reports `heuristic`, and `mixed` is reserved for
  genuinely mixed runs (the text header wording updated to match);
  `--init-sample` starter questions are now self-consistent (phrased from
  the concept's own vocabulary instead of `What is {title}?`, whose
  question-word the keyless answer-relevancy heuristic could never cover),
  so the starter set passes `eval --no-llm` on a healthy bundle; removed
  the dead duplicate `eval` command — the old spec-YAML design whose
  `from okfsmith.cli.eval import ...` never resolved — leaving only the P4
  `eval`.

### Deferred (deliberate, pending design decisions)
- Re-ingest pruning / ghost-concept cleanup (M1): superseded for the
  `sync` path — `okfsmith sync` now replaces concepts on update and
  deletes concepts for removed sources (see Added above). Plain
  `ingest` still creates `-2`, `-3`, … suffixed versions on re-ingest
  by design (the C3 no-silent-overwrite rule); use `sync` when sources
  change in place.
- Validator line numbers (M29): cosmetic; `Finding` carries no line
  field by design.
- Byte-identical ingest output (L12): `generated.at` timestamps are
  inherently time-dependent; a frozen-time mechanism is needed.

## [0.3.2] — 2026-09-28

### Fixed
- PyPI project page was blank ("The author of this package has not provided
  a project description") on every release: the upload script only sent
  identity/digest fields, never the release metadata. It now sends the full
  metadata form fields (summary, long description, classifiers, dependencies,
  project URLs) parsed from the distribution's own PKG-INFO/METADATA,
  twine-style. README links/images now use absolute GitHub URLs so they
  render on PyPI.

## [0.3.0] — 2026-09-26

### Added
- "Any model, any API key": `--provider` presets for 15 OpenAI-compatible
  endpoints (`openrouter`, `groq`, `mistral`, `deepseek`, `together`,
  `fireworks`, `deepinfra`, `anyscale`, `perplexity`, `xai`, `gemini`,
  `openai`, `agentrouter`, `lmstudio`, `ollama`) on `okfsmith ingest` and
  `okfsmith chat`, plus `--api-base` for literally anything else (Azure
  OpenAI, self-hosted vLLM / llama.cpp, any compat proxy). Keys via
  `OKFSMITH_API_KEY` (env, preferred), `--api-key` (with a one-time
  shell-history warning), `AGENTROUTER_API_KEY` (honored when the provider
  is `agentrouter`), or legacy `OPENAI_API_KEY`; models via `--model` /
  `OKFSMITH_MODEL`. OpenRouter is the flagship — one key routes to hundreds
  of models via `vendor/model`-style IDs. `okfsmith doctor` now reports the resolved
  provider, base URL, model, and key status (`set (hidden)` / `not set`) —
  keys are never displayed, logged, or persisted. Unknown `--provider`
  names fail loudly with the valid list. Anthropic's native API is not
  OpenAI-compatible: it needs a compat proxy via `--api-base` (or the
  `openrouter` preset).
- `okfsmith chat BUNDLE`: interactive Claude Code / Gemini CLI style REPL over
  a bundle — natural-language questions answered with `[concept-id]` citations,
  multi-turn follow-ups resolved against recent context, slash commands
  (`/help`, `/ingest`, `/list`, `/read`, `/search`, `/validate`, `/graph`,
  `/doctor`, `/model`, `/clear`, `/exit`), persistent line history at
  `~/.okfsmith/history`. Generative answers via Ollama (default) or
  `OPENAI_API_KEY`; falls back to extractive mode when no LLM is reachable
  (`--no-llm` forces it). Hallucinated citations are stripped — every cited
  concept is a real bundle concept.
- `rank_concepts()` in `okfsmith.mcp_server.server`: shared retrieval ranking
  used by both the MCP `search` tool and the chat REPL.
- **MCP server expansion (P6):** three new read-only tools — `traverse`
  (breadth-first neighborhood expansion over markdown links: depth capped at
  3, cycle-safe visited set, optional `relation_filter` matched against link
  text or target id, currency-aware ordering with superseded concepts hidden
  by default), `provenance` (claim → source chain: `sources[]` frontmatter +
  footnote refs → the `sync-state.json` ingested-source manifest with source
  file and SHA-256 digest; never crashes on missing/malformed sources), and
  `diff` (bundle version diff: added/removed/changed concepts by id + title +
  body SHA-256, against another bundle directory via `against=` or against
  the `sync-state.json` snapshot). Evidence budgets on all eight tools:
  `max_chunks` (per-response item cap, default 10 for `search`/`traverse` and
  50 elsewhere, hard cap 50), `max_tokens` (approximate output budget,
  truncates at whole-item boundaries with a `…[truncated, N more]` marker),
  and `continuation_token` (opaque paging token; invalid tokens return a
  clean error, never a traceback). `search` gains `include_superseded` to
  reveal hidden predecessors. All existing tool signatures are backward
  compatible and default outputs are byte-identical. Docs (`docs/src/mcp.md`)
  updated.

### Changed
- `okfsmith chat` startup UI redesigned in the Qwen Code / Claude Code /
  Antigravity CLI aesthetic: giant gradient (yellow→orange→magenta) ASCII
  `OKFSMITH` logo, dimmed `okfsmith chat vX.Y.Z` line, Antigravity-style
  `Bundle: <name> (<N> concepts) · <provider> · <model>` info line,
  Qwen-style "Tips for getting started:" list, colored bundle-aware prompt
  (`kb ›`), and a subtle `✦` marker before answers. Piped / `NO_COLOR`
  output stays plain ASCII with zero escape codes. The banner no longer
  shows LLM key status (still in `/model` and `doctor`, masked).
- Documentation website: new static docs site in `docs/` (13 pages +
  `index.html`), styled after the Claude Code docs — warm dark theme, sticky
  topbar with search (Ctrl/Cmd+K), six-tab section bar, grouped sidebar nav,
  sticky "On this page" TOC, per-code-block and per-page copy buttons.
  Built by `python3 docs/build.py` (no npm, no build step); deploys as-is
  from GitHub Pages with `/docs` as the source folder. Includes
  `sitemap.xml`, `robots.txt`, `llms.txt`, JSON-LD metadata, `404.html`,
  and client-side search over a generated index.

## [0.2.0] — 2026-09-26

### Added
- Positional bundle argument across all commands (`okfsmith ingest BUNDLE SOURCE...`)
- `okfsmith doctor` environment check (dependencies, extras, Ollama, writability)
- JSON output modes for `list` and `read`; `validate --format json` now reports top-level `status`, `concepts`, `error_count`, `warning_count`
- `ingest` flags: multiple sources, `--recursive`, `--dry-run`, `--quiet`, TTY progress
- `init --force` confirmation (bypass with `--yes`)
- Constrained `--format` / `--tier` / `--transport` choices (exit 2 on misuse)
- Stable CLI error codes (`error [CODE]:` + hint, no tracebacks); JSON error objects for JSON commands
- Interactive graph viewer upgrades: `#empty[hidden]` fix, Okabe–Ito colorblind-safe palette, trust-by-shape legend, keyboard access, Esc handling, screen-reader concept list, backlinks in detail panel, minimal-markdown rendering, reset view, match count, neighborhood emphasis, loading/error states
- Rich-markup escaping for all dynamic CLI table content
- Security regression test suite (`tests/test_security.py`)
- Docs: install/quickstart/commands/pipeline/parsing/llm/validation/mcp/skill/troubleshooting/faq guides, `llms.txt`

### Changed
- MarkItDown moved to the optional `office` extra (leaner default install)
- Dependency bounds tightened (typer, pyyaml, rich, httpx, liteparse, fastmcp, docling, pytest)
- PyPI metadata: description, keywords, classifiers, project URLs

### Security
- markitdown floor `>=0.1.5` (CVE-2025-11849 mammoth arbitrary file read; CVE-2025-64512 pdfminer.six RCE)
- Link targets contained inside the bundle root (escaping links become dead links)
- ZipSlip-safe extraction with member-count and total-size caps
- `Bundle.load` skips symlinked concepts and reserved files
- Subdir traversal rejected in index/log helpers
- Human-review errors no longer disclose absolute bundle paths
- Viz `safeHref`: strip leading C0 controls before scheme check (blocks `\x01javascript:` bypass); behavioral node regression test
- Viz `md()`: `javascript:`/`data:`/`vbscript:`/protocol-relative URLs never become anchors

### Fixed
- Sub-1000-char ingest reports `skipped (below 1000-char minimum; stub prevention)` instead of hollow `ok`; digest not recorded; `--dry-run` parity
- `okfsmith mcp` without the `mcp` extra emits `error [missing-extra]` + hint (no traceback)
- `init` on a file path emits `error [not-a-directory]` (no traceback)
- `graph --output` works for json/mermaid/text (was silently ignored); graph JSON includes `dead_links`
- `list` IDs never truncate (copy-paste safe); empty `list` shows next-step hint
- `ruff check src/ tests/` fully clean; CI workflow fixed (master trigger, cross-platform smoke, honest PyMuPDF check)
- Docs: trust derived from `verified` (not a literal `trust:` field); embedding similarity labeled v1 TODO; Notion CSV = one document each; canonical spec URLs in examples

## [0.1.0] — 2026-09-26

Initial public release: init/ingest/validate/list/graph CLI, OKF §11
validator, offline HTML graph viewer, MCP server, `okfsmith-build` skill pack.
