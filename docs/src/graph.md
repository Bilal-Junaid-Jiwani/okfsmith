---
title: Visualizing the knowledge graph
eyebrow: User guide
description: See how your concepts link together — okfsmith graph reports nodes, edges, orphans and dead links, and can render an interactive HTML viewer.
---

## See the graph

```bash
okfsmith graph ./kb
```

Real output for a fresh `--no-llm` bundle (two short documents, eight sections):

```
8 concepts, 12 links, 0 dead links.

Orphans (0):
  (none)

Dead links (0):
  (none)
```

What each number means:

- **concepts** — nodes in the graph (one per concept file).
- **links** — edges: a concept's body links to another concept in the bundle.
- **dead links** — link targets that resolve to nothing in the bundle (matches `W001` from [Validation](validation.html)).

A freshly ingested `--no-llm` bundle already has links: deterministic sectioning links every section to its neighbours in the same document, and to any section its text mentions by title (the `## See also` block at the end of each concept). LLM extraction adds richer, claim-based links on top.

## Orphans and dead links

- **Orphans** — concepts nothing links *to*. They're valid but isolated: readers can only reach them via `list` or search.
- **Dead links** — links pointing at targets that don't exist in the bundle (typos in hand-written links, renamed concept files).

Links are resolved the way they were written: a link inside a per-section
concept (id `doc/section`) is relative to the source *document*, so a link
naming a whole document (e.g. `other.md`) lands on that document's primary
section concept — the section whose slug matches the file stem, else the
earliest-generated section, else the first alphabetically. This is the same
rule the dashboard's Explore graph uses, and `validate` (W001) agrees with
it: interlinked documents no longer show up as dead links. Inline
links (`[text](target)`), reference-style links (`[text][label]`,
`[label][]`, `[label]` with a `[label]: target` definition), and
raw-HTML anchors (`<a href="target">`) all count — in
concept bodies and in `index.md` entries alike. Link-shaped text inside
fenced or indented code, inline code spans, HTML comments, or a
CommonMark HTML block (a `<div>` layout block, a `<pre>` example, a
`<script>` string) is not a link: syntax examples and commented-out
draft entries create no edges, dead links, or index coverage — while a
raw-HTML anchor inside such a block still counts, Markdown after the
blank line that ends it resumes, and the same indent as a paragraph
continuation or a nested list entry is content and still counts. Neither is a backslash-escaped opener
(`\[text](target)`, `\<a href="target">` render as literal text),
while an escaped image marker (`\![alt](target)`) is a link, and an
escaped `\]` inside a label does not terminate it. Inline destinations
may carry balanced parentheses (`[text](b(1).md)`), a title in any of
the three CommonMark forms (`"title"`, `'title'`, `(title)`), and
parentheses inside an angle-wrapped destination (`[text](<a)b.md>)`).
Link text may carry balanced bracket pairs (`[a [b] c](target.md)`) and
a badge image (`[![alt](img.png)](target.md)` counts as a link to
`target.md`, never to the image), while a link inside link text keeps
the inner target. Reference labels may wrap across a line break
in hard-wrapped documents (`[foo` / `bar]` matches a `[foo bar]:`
definition), but never across a blank line. A definition inside a
blockquote or list item (`> [guide]: guide.md`) registers document-wide,
exactly as CommonMark renders it — while a definition-shaped line
interrupting an open paragraph (`Foo` / `[bar]: b.md`, no blank line
between) is literal text and registers nothing. Entity references in a destination
(`[a](b&amp;c.md)`) name the character they spell (`b&c.md`), in inline
and reference-definition destinations alike. Whitespace with up to one
line ending may surround an inline destination and title, so a
formatter-wrapped link still counts, and a title may span lines or
carry its delimiter backslash-escaped — never across a blank line.

To fix them:

1. Run `okfsmith graph ./kb` to list the offenders.
2. For dead links: open the source concept and correct the link target (or create the missing concept).
3. For orphans: link to them from related concepts, or add them to an `index.md` entry — note that `index.md`-reachability is what [validation rule W002](validation.html) checks.

> [!TIP]
> Links between concepts are the edges that turn a pile of drafts into a *knowledge graph*. When you write concept bodies by hand, link freely — `graph` will tell you when a target is wrong.

## Temporal status

Graph nodes carry the same temporal status the `search` / `list` / `read`
surfaces (and the dashboard graph API) show, evaluated at now:
`current`, `superseded`, `expired`, or `not_yet_valid` (see
[Temporality](temporality.html) for what each means and which frontmatter
drives it).

- **Text** — when any node is non-current, the report gains a section
  listing it, e.g. `Non-current concepts (1):` followed by
  `  - old-policy (superseded by new-policy)`. A bundle where every
  concept is current prints no such section.
- **JSON** — every node carries `temporal_status` and `superseded_by`
  (`null` unless superseded), so scripts can filter history from live
  knowledge without a second call.
- **Mermaid** — non-current nodes get the status in their label, e.g.
  `old-policy — Old Policy (superseded by new-policy)`; current nodes
  keep their plain label.

## Output formats

`graph` renders four ways:

| `--format` | Output |
|---|---|
| `text` (default) | The summary above, printed to stdout |
| `json` | Machine-readable: nodes (with `temporal_status` / `superseded_by`), edges, orphans, dead links |
| `mermaid` | `flowchart LR` — one node per concept, e.g. `big_first_bundle["big/first-bundle — First Bundle"]`. Paste it into any Mermaid renderer. |
| `html` | An interactive visualization written to `<bundle>/viz.html` |

```bash
# write a Mermaid diagram to a file
okfsmith graph ./kb --format mermaid --output graph.mmd

# render the interactive viewer (offline: colorblind-safe palette, backlinks, search)
okfsmith graph ./kb --format html
```

The HTML viewer needs no server — open `kb/viz.html` in a browser. It shows the graph with a colorblind-safe palette, per-concept backlinks, a search box, and keyboard access. Non-current concepts (superseded, expired, or not yet valid) are struck through on the canvas and carry a temporal badge in the detail panel, so stale knowledge never reads as live. (Chat's `/graph` runs the same command inside the REPL.)

`--as-of <date|datetime>` replays the whole graph at a past/future instant: node temporal status is evaluated then, not now, in every format — and the HTML viewer labels the replay ("as of …") in its header stats, so a replayed viewer never reads as the present.

<details>
<summary>Advanced</summary>

- `--output <path>` writes to a file instead of stdout for any `--format` — combine with `--format html` to place the viewer somewhere specific: `okfsmith graph ./kb --format html --output ./site/viz.html`.
- JSON shape is `{"nodes": [...], "adjacency": {"<id>": ["<id>", ...]}, "dead_links": [...]}` — stable for scripting and CI checks.
- The default HTML output is always `<bundle>/viz.html`; pass `--output` to change it.
- Link analysis also runs inside `validate` (E001–E004/W001–W015), but `graph` is the tool for *exploring* the graph, not only conformance-checking it.

</details>

---

**Next: [Agent skill pack →](skill.html)** — teach agents the init → ingest → validate → serve workflow.
