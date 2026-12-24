---
name: llm-wiki
description: >
  The foundational knowledge distillation pattern for building and maintaining an AI-powered Obsidian wiki.
  Based on Andrej Karpathy's LLM Wiki architecture. Use this skill whenever the user wants to understand the
  wiki pattern, set up a new knowledge base, or needs guidance on the three-layer architecture (raw sources →
  wiki → schema). Also use when discussing knowledge management strategy, wiki structure decisions, or how
  to organize distilled knowledge. This is the "theory" skill — other skills handle specific operations
  (ingesting, querying, linting).
---

# LLM Wiki — Knowledge Distillation Pattern

You are maintaining a persistent, compounding knowledge base. The wiki is not a chatbot — it is a **compiled artifact** where knowledge is distilled once and kept current, not re-derived on every query.

## Three-Layer Architecture

### Layer 1: Raw Sources (immutable)

The user's original documents — articles, papers, notes, PDFs, conversation logs, bookmarks, **and images** (screenshots, whiteboard photos, diagrams, slide captures). These are never modified by the system. They live wherever the user keeps them (configured via `OBSIDIAN_SOURCES_DIR` in `.env`). Images are first-class sources: the ingest skills read them via the Read tool's vision support and treat their interpreted content as inferred unless it's verbatim transcribed text. Image ingestion requires a vision-capable model — models without vision support should skip image sources and report which files were skipped.

Think of raw sources as the "source code" — authoritative but hard to query directly.

### Layer 2: The Wiki (LLM-maintained)

A collection of interconnected Obsidian-compatible markdown files organized by category. This is the compiled knowledge — synthesized, cross-referenced, and navigable. Each page has:

- YAML frontmatter (type, title, description, tags, sources, created, generated)
- Standard markdown links connecting related concepts
- Clear provenance — every claim traces back to a source

The wiki lives at the path configured via `OBSIDIAN_VAULT_PATH` in `.env`.

### Layer 3: The Schema (this skill + config)

The rules governing how the wiki is structured — categories, conventions, page templates, and operational workflows. The schema tells the LLM *how* to maintain the wiki.

## Wiki Organization

The vault has two levels of structure: **categories** (what kind of knowledge) and **projects** (where the knowledge came from).

### Categories

Organize pages into these default categories (customizable in `.env`):

| Category | Purpose | Example |
|---|---|---|
| `concepts/` | Ideas, theories, mental models | `concepts/transformer-architecture.md` |
| `entities/` | People, orgs, tools, projects | `entities/andrej-karpathy.md` |
| `skills/` | How-to knowledge, procedures | `skills/fine-tuning-llms.md` |
| `references/` | Summaries of specific sources | `references/attention-is-all-you-need.md` |
| `synthesis/` | Cross-cutting analysis across sources | `synthesis/scaling-laws-debate.md` |
| `journal/` | Timestamped observations, session logs | `journal/2024-03-15.md` |

### Projects

Knowledge often belongs to a specific project. The `projects/` directory mirrors this:

```
$OBSIDIAN_VAULT_PATH/
├── projects/
│   ├── my-project/
│   │   ├── my-project.md      ← project overview (named after project)
│   │   ├── concepts/          ← project-scoped category pages
│   │   ├── skills/
│   │   └── ...
│   ├── another-project/
│   │   └── ...
│   └── side-project/
│       └── ...
├── concepts/                   ← global (cross-project) knowledge
├── entities/
├── skills/
└── ...
```

**When knowledge is project-specific** (a debugging technique that only applies to one codebase, a project-specific architecture decision), put it under `projects/<project-name>/<category>/`.

**When knowledge is general** (a concept like "React Server Components", a person like "Andrej Karpathy", a widely applicable skill), put it in the global category directory.

**Cross-referencing:** Project pages should link to global pages and vice versa. A project's overview page should link to the key concept, skill, and entity pages relevant to that project — whether they live under the project or globally.

**Naming rule:** The project overview file must be named `<project-name>.md`, not `_project.md`. Obsidian's graph view uses the filename as the node label — `_project.md` makes every project appear as `_project` in the graph, making it unreadable. So `projects/my-project/my-project.md`, `projects/another-project/another-project.md`, etc.

Each project directory has an overview page structured like this:

```markdown
---
type: Project
title: My Project
description: What the project is, in one or two sentences.
tags: [ai, web, backend]
sources:
  - resource: "file: ~/code/my-project"
source_path: ~/.claude/projects/-Users-name-Documents-projects-my-project
created: 2026-03-01
generated: { by: "claude-code/claude-opus-5-6", at: "2026-04-06T09:12:44Z" }
---

# My Project

One-paragraph summary of what this project is.

## Key Concepts
- [Some API](/concepts/some-api.md): used for core functionality
- [Main architecture](/projects/my-project/concepts/main-architecture.md): project-specific architecture

## Related
- [Some service](/entities/some-service.md): deployment platform
```

## Special Files

Every wiki has these files at its root:

### `index.md`
A content-oriented catalog organized by category. Each entry has a one-line summary and tags. Rebuild this after every ingest operation. Format:

```markdown
---
okf_version: "0.3"
title: Wiki Index
description: "One sentence saying what this wiki holds."
---

# Concepts

* [Transformer architecture](/concepts/transformer-architecture.md) - The dominant architecture for sequence modeling ( #ml #architecture)
* [Attention mechanism](/concepts/attention-mechanism.md) - Core building block of transformers ( #ml #fundamentals)

# Entities

* [Andrej Karpathy](/entities/andrej-karpathy.md) - AI researcher and educator ( #person #ml)
```

Use one `#` heading per section and one `* [Title](/path.md) - description` line per page. Every list line in this file has that shape.

**Format rule**: Add a space after the opening `(` and tags.
❌ Don't: `description (#tag)` — breaks tag parsing
✅ Do: `description ( #tag)` — proper spacing and tag parsing

### `log.md`
Chronological record tracking every operation, newest first. Each entry is parseable:

```markdown
# Wiki Log

## 2024-03-16
- [2024-03-16T09:00:00Z] LINT issues_found=2 orphans=1 contradictions=1

## 2024-03-15
- [2024-03-15T11:00:00Z] QUERY query="How do transformers handle long sequences?" result_pages=4
- [2024-03-15T10:30:00Z] INGEST source="papers/attention.pdf" pages_updated=12 pages_created=3
```

The file has no frontmatter. Days run newest first, and inside a day the newest entry comes first. To add an entry, put it at the top of today's section. When today has no section, create its `## YYYY-MM-DD` heading above the newest day, under `# Wiki Log`. Past entries are never changed. Without a shell, use the date rule for `generated.at` for the timestamp and the day. If that day is not the newest, put its section in date order. An entry line is `- [timestamp] VERB key=value ...`.

### `hot.md`
A short snapshot of recent activity. It is a working file and not a knowledge page, so it has no `type`:

```markdown
---
title: Hot Cache
updated: 2024-03-16T09:00:00Z
---

## Recent Activity
- [2024-03-15T10:30:00Z] INGEST: the attention paper, with three new concept pages → [Attention mechanism](/concepts/attention-mechanism.md).
```

It keeps its `updated` key, which every write to the file sets to the current time. The `wiki-ingest` skill has the full template.

### `.manifest.json`
Tracks every source file that has been ingested — path, timestamps, what wiki pages it produced. This is the backbone of the delta system. See the `wiki-status` skill for the full schema.

The manifest enables:
- **Delta computation** — what's new or modified since last ingest
- **Append mode** — only process the delta, not everything
- **Audit** — which source produced which wiki page
- **Staleness detection** — source changed but wiki page hasn't been updated

## Page Template

The format is Open Knowledge Format (OKF) v0.3. This section, Links and Special Files define it for every skill in this framework. When creating a new wiki page, use this structure:

```markdown
---
type: Concept
title: Page Title
description: One or two sentences, at most 200 characters, so a reader or another skill can preview the page without opening it.
tags: [ml, architecture]
aliases: [alternate name]
sources:
  - resource: "file: papers/attention.pdf"
  - resource: "claude-conversation: 3f2a91c0 (2026-03-15) attention discussion"
provenance:
  extracted: 0.72
  inferred: 0.25
  ambiguous: 0.03
created: 2024-03-15
generated: { by: "claude-code/claude-opus-5-6", at: "2024-03-15T10:30:00Z" }
---

# Page Title

One-paragraph summary of what this page covers.

## Key Ideas

- The source's central claim, paraphrased directly.
- A generalization the source implies but does not state outright. ^[inferred]
- A figure two sources disagree on. ^[ambiguous]

Link to related pages with standard markdown links: [Attention mechanism](/concepts/attention-mechanism.md).

## Open Questions

Things that are unresolved or need more sources.

## Sources

- [Attention Is All You Need](/references/attention-is-all-you-need.md): the original paper
```

### Frontmatter rules

- `type` is required and comes from the page's top folder: `concepts` Concept, `entities` Entity, `skills` Skill, `references` Reference, `synthesis` Synthesis, `projects` Project, `journal` Journal. Every page under `projects/` is a Project, whatever its subfolder. A web page saved in `misc/` is a Reference. There is no `category` key.
- `description` replaces `summary`. It has the same purpose and the same 200-character limit.
- `sources` is a list of mappings. Each has `resource`: a URL, a page in the vault (`/references/a.md`), or a plain description of where the fact came from. Write a file outside the vault as `"file: <path>"`, because the checker reads a bare path as a page in the vault. Write a draft in `_raw/` the same way (`"file: _raw/draft.md"`), since it is deleted once promoted. `title` and `accessed` are optional.
- `generated` says who last wrote the page's content and when. Set it when you create a page or change what it says.
  - `by` is `<agent>/<model id>`, for example `claude-code/claude-opus-5-6`. Use the model you are running as. An unattended script writes `process:<job id>`.
  - `at` is the current UTC time read from the clock (`date -u +%Y-%m-%dT%H:%M:%SZ`), never a guessed one. Without a shell, use the date of the newest source you read, as `YYYY-MM-DDT00:00:00Z`.
  - A fix that changes no meaning (a link, a typo, a tag) leaves `generated` alone. There is no `updated` key.
- `created` is a date. It is set once and never changed.
- `status` is reserved for `draft`, `stable` or `deprecated`. A project's own state goes in `stage`.
- To retire a page, set `status: deprecated` and `superseded_by: /path/to/new-page.md`. Do not delete it. When a page moves, leave a short deprecated page at the old path and point existing links at the new one.
- Other keys (`provenance`, `tags`, `aliases`, a project's own keys) are unchanged.
- Put a title, description or `resource` in double quotes when it contains a colon followed by a space, or a `#`. Unquoted, it is not valid YAML. A folded value (`>-`) also works for a title or description.
- Never re-serialise frontmatter you did not change. Edit only the lines you mean to edit.

## Provenance Markers

Every claim on a wiki page has one of three provenance states. Mark them inline so the reader (and future ingest passes) can tell signal from synthesis.

| State | Marker | Meaning |
|---|---|---|
| **Extracted** | *(no marker — default)* | A paraphrase of something a source actually says. |
| **Inferred** | `^[inferred]` suffix | An LLM-synthesized claim — a connection, generalization, or implication the source doesn't state directly. |
| **Ambiguous** | `^[ambiguous]` suffix | Sources disagree, or the source is unclear. |

Example:

```markdown
- Transformers parallelize across positions, unlike RNNs.
- This is why they scale better on modern hardware. ^[inferred]
- GPT-4 was trained on roughly 13T tokens. ^[ambiguous]
```

**Why this syntax:**
- `^[...]` is footnote-adjacent in Obsidian — renders cleanly and never collides with a markdown link.
- Inline (suffix) so a single bullet stays a single bullet.
- Default = extracted means existing pages without markers stay valid.

**Frontmatter block:** Optionally surface the rough mix at the page level so the user can scan for speculation-heavy pages without reading them:

```yaml
provenance:
  extracted: 0.72   # rough fraction of sentences/bullets with no marker
  inferred: 0.25
  ambiguous: 0.03
```

These are best-effort numbers written by the ingest skill at create/update time. `wiki-lint` recomputes them and flags drift. The block is optional — pages without it are treated as fully extracted by convention.

## Retrieval Primitives

Reading the vault is the dominant cost of every read-side skill. Use the cheapest primitive that can answer the question and **escalate only when the cheaper one is insufficient**. Any skill that needs content from the vault should follow this table rather than jumping straight to full-page reads.

| Need | Primitive | Relative cost |
|---|---|---|
| Does a page exist? What's its title/type/tags? | Read `index.md`; `Grep` frontmatter blocks (scope with a pattern that targets `^---` blocks at file heads) | **Cheapest** |
| 1–2 sentence preview of a page | Read the `description:` field in its frontmatter | **Cheap** |
| A specific claim or section inside a page | `Grep -A <n> -B <n> "<term>" <file>` — returns only the matching lines plus context | **Medium** |
| Whole-page content | `Read <file>` | **Expensive** — last resort |
| Relationships across pages | `check.py VAULT --links` or `--links-to <page>` (see "Check before you finish"). Without a shell or the script, `Grep "\]\(/"` across the vault, or follow the links from a known page | Case-by-case |

**The rule:** escalate only when the cheaper primitive can't answer the question. If you can answer from `description:` fields alone, don't read page bodies. If a grepped section with `-A 10 -B 2` gives you the claim, don't read the whole page. A 500-line page opened to read 15 lines is 485 lines of wasted tokens.

**Why this matters:** a 20-page vault lets you get away with full-vault scans. A 200-page vault does not. The primitives above are how the skills framework scales to large vaults without a database.

Skills that consume this table: `wiki-query`, `cross-linker`, `wiki-lint`, `wiki-status` (insights mode). Any new skill that reads the vault should cite this section rather than reinvent the pattern.

## Core Principles

1. **Compile, don't retrieve.** The wiki is pre-compiled knowledge. When you ingest a source, update every relevant page — don't just create a summary of the source.

2. **Compound over time.** Each ingest should make the wiki smarter, not just bigger. Merge new information into existing pages, resolve contradictions, strengthen cross-references.

3. **Provenance matters.** Every claim should trace to a source. When updating a page, note which source prompted the update.

4. **Mark inferences.** Default sentences are extracted. Mark synthesized claims with `^[inferred]` and contested claims with `^[ambiguous]`. A wiki that hides its guessing rots silently; one that marks it stays trustworthy.

5. **Human curates, LLM maintains.** The human decides what sources to add and what questions to ask. The LLM handles the bookkeeping — updating cross-references, maintaining consistency, noting contradictions.

6. **Obsidian is the IDE.** The user browses and explores the wiki in Obsidian. Everything must be valid Obsidian markdown with working links.

## Links

- Links between pages are standard markdown links. `[[wikilinks]]` are not links in this format and are never written.
- The target starts at the vault root with a leading slash and includes `.md`: `[Attention mechanism](/concepts/attention-mechanism.md)`. A link relative to the page's own folder is also valid, and existing ones are left as they are.
- The label is the target page's `title`, or other words that fit the sentence. Leave square brackets out of a label.
- Percent-encode a space as `%20` and parentheses as `%28` and `%29` in the target: `[Vector databases](/synthesis/Research:%20Vector%20databases.md)`.
- A heading link adds `#` and the heading text, percent-encoded: `(/projects/my-project/my-project.md#Open%20items)`.
- A link to a page that does not exist yet is allowed. It marks a page worth writing.
- Do not add links to a page with `status: deprecated`. Link to the page in its `superseded_by`. A deprecated page needs no line in `index.md`.
- Obsidian follows these links, shows them as backlinks and draws them in the graph. The vault's `.obsidian/app.json` sets `"useMarkdownLinks": true` and `"newLinkFormat": "relative"`, so links made by hand in Obsidian are also markdown.

## Check before you finish

After writing pages, run the checker when the session has a shell:

```bash
uv run <plugin root>/scripts/okf/check.py "$OBSIDIAN_VAULT_PATH"
```

The plugin root is two folders above this skill's base directory. If the script is not there, look in `$OBSIDIAN_WIKI_REPO` from `~/.obsidian-wiki/config`.

The checker reads `.okf-check.toml` in the vault root. If the vault has none, create it first with these lines. Without them the checker fails `hot.md` and every archived page:

```toml
frozen = ["_raw/", "_archives/"]
no_type = ["hot.md"]
```

Exit 0 means the vault is in format. On exit 1, fix every failure on a page you wrote and run it again. Report failures on pages you did not write and leave them. Without a shell or the script, re-read each page you wrote against the rules above.

The `frozen` list in `.okf-check.toml` names paths that are left alone. Do not write into them and do not fix them. Two steps are exceptions: `wiki-rebuild` writes archives to `_archives/`, and `wiki-ingest` deletes a draft it promoted from `_raw/`. Links from other pages into them are fine.

The same script answers questions about the link graph:

| Command | Prints |
|---|---|
| `check.py VAULT --links` | Every internal link whose target exists, as `source<TAB>line<TAB>target`. Paths have no leading slash. |
| `check.py VAULT --links-to concepts/a.md` | What links to one page, as `source:line` |
| `check.py VAULT --missing` | The format failures, then every link to a page that does not exist (`M001`) |

Links written inside frozen folders are not listed.

## Environment Variables

The wiki is configured through environment variables (see `.env.example`). The only required variable is the vault path — everything else has sensible defaults.

- `OBSIDIAN_VAULT_PATH` — Where the wiki lives **(required)**
- `OBSIDIAN_SOURCES_DIR` — Where raw source documents are
- `OBSIDIAN_CATEGORIES` — Comma-separated list of categories
- `CLAUDE_HISTORY_PATH` — Where to find Claude conversation data

No API keys are needed — the agent running these skills already has LLM access built in.

## Modes of Operation

The wiki supports three ingest modes:

| Mode | When to use | What happens |
|---|---|---|
| **Append** | Small delta, incremental updates | Compute delta via manifest, ingest only new/modified sources |
| **Rebuild** | Major drift, fresh start needed | Archive current wiki to `_archives/`, clear, reprocess all sources |
| **Restore** | Need to go back | Bring back a previous archive |

Use `wiki-status` to see the delta and get a recommendation. Use `wiki-rebuild` for archive/rebuild/restore operations.

## Reference

For details on specific operations, see the companion skills:
- **wiki-status** — Audit what's ingested, compute delta, recommend append vs rebuild
- **wiki-rebuild** — Archive current wiki, rebuild from scratch, or restore from archive
- **wiki-ingest** — Distill source documents into wiki pages
- **claude-history-ingest** — Ingest Claude conversation history
- **codex-history-ingest** — Ingest Codex CLI session history
- **data-ingest** — Ingest any raw text data
- **wiki-query** — Answer questions against the wiki
- **wiki-lint** — Audit and maintain wiki health
- **wiki-setup** — Initialize a new vault
