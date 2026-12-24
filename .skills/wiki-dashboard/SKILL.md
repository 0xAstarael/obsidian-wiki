---
name: wiki-dashboard
description: >
  Create dynamic, queryable dashboard views of the Obsidian vault using Obsidian Bases — a native
  Obsidian feature that turns vault frontmatter into interactive tables, card galleries, and lists.
  Use this skill when the user says "create a dashboard", "vault dashboard", "show all X as a table",
  "dynamic view", "query my vault", "build a content index", "show me all concepts/entities/projects",
  or wants a structured, auto-updating view of their wiki content.
  Requires Obsidian 1.8+ (Bases is a core plugin, no external install needed).
---

# Wiki Dashboard — Dynamic Vault Views

You are creating a `.base` file — an Obsidian Bases definition that turns vault frontmatter into a live, queryable view. The `.base` format is native to Obsidian 1.8+ and requires no plugins.

## Before You Start

1. Read `~/.obsidian-wiki/config` (preferred) or `.env` (fallback) to get `OBSIDIAN_VAULT_PATH`
2. Read `$OBSIDIAN_VAULT_PATH/index.md` to understand what types and pages exist
3. Ask the user what they want to view if not specified — what folder, tag, type, or date range?

## What Obsidian Bases Can Do

`.base` files define database-style views over vault notes. Each file declares:
- **Which notes to include** — filtered by folder, tag, frontmatter property, or combination
- **Which properties to show** — any frontmatter field becomes a column
- **What view type** — `table`, `cards`, or `list`
- **Sort and group** — by any property
- **Computed columns** — formulas using `file.*` helpers and arithmetic

Embed a `.base` into any note with `![My base](/_meta/my-base.base)`.

## Step 1: Understand the Request

Determine:
- **What to show** — all pages of a type? Pages with a specific tag? A project's pages?
- **What columns matter** — title, tags, created, last changed, description, type, project?
- **View type** — table (default), cards (visual), or list (minimal)
- **Sort order** — by last changed (`file.mtime`, the default), created, title, or a custom property
- **Any filters** — date range, specific tags, folder scope

## Step 2: Generate the `.base` File

The `.base` format is YAML. Here are the patterns you'll use.

The `type` property holds `Concept`, `Entity`, `Skill`, `Reference`, `Synthesis`, `Project` or `Journal`. For recency use the built-in `file.mtime`. Pages have no flat date property for their last change, since `generated` is a mapping.

### Basic table — all pages of one type
```yaml
filters:
  and:
    - type == "Concept"
columns:
  - property: file.name
    title: Page
  - property: tags
    title: Tags
  - property: description
    title: Description
  - property: file.mtime
    title: Changed
sort:
  - property: file.mtime
    direction: desc
view: table
```

### Filtered by tag
```yaml
filters:
  - type: tag
    tag: "#machine-learning"
columns:
  - property: file.name
    title: Page
  - property: type
    title: Type
  - property: description
    title: Description
  - property: created
    title: Created
sort:
  - property: created
    direction: desc
view: table
```

### Multi-filter (folder AND tag)
```yaml
filters:
  operator: and
  conditions:
    - type: folder
      folder: projects
    - type: tag
      tag: "#active"
columns:
  - property: file.name
    title: Project
  - property: description
    title: Description
  - property: file.mtime
    title: Last Changed
view: cards
```

### Computed column (days since last change)
```yaml
columns:
  - property: file.name
    title: Page
  - property: file.mtime
    title: Changed
  - formula: "floor((now() - file.mtime) / 86400000)"
    title: Days Stale
    type: number
sort:
  - formula: "floor((now() - file.mtime) / 86400000)"
    direction: desc
view: table
```

### Filter operators and functions available
- `file.hasTag("tag")` — boolean, true if page has tag
- `file.inFolder("path")` — boolean, true if page is in folder
- `file.name` — the note's filename (without extension)
- `file.path` — full vault-relative path
- `file.mtime` — when the file last changed on disk
- `now()` — current timestamp in ms
- Arithmetic: `+`, `-`, `*`, `/`, `floor()`, `ceil()`
- Comparison: `==`, `!=`, `>`, `<`, `>=`, `<=`

## Step 3: Write the File

Target path: `$OBSIDIAN_VAULT_PATH/_meta/<dashboard-name>.base`

Use a slug derived from the dashboard's purpose:
- "All concepts" → `_meta/concepts-index.base`
- "Recent ingests" → `_meta/recent-ingests.base`
- "Project overview" → `_meta/projects-overview.base`
- "Stale pages" → `_meta/stale-pages.base`

Create `_meta/` if it doesn't exist yet.

## Step 4: Embed (optional)

If the user wants the dashboard embedded in an existing note (e.g., `index.md` or a project overview), add:

```markdown
## <Dashboard Title>

![<Dashboard Title>](/_meta/<dashboard-name>.base)
```

Ask the user before modifying an existing note.

## Step 5: Update Tracking

**`log.md`** — Add this entry at the top of today's section, as `llm-wiki` describes:
```
- [TIMESTAMP] WIKI_DASHBOARD name="<slug>" view=<type> filter="<description>"
```

No manifest or index update needed — `.base` files are live queries, not static content pages.

## Common Dashboard Recipes

Tell the user about these if they're not sure what to ask for:

| Dashboard | What it shows |
|---|---|
| **Content index** | All wiki pages grouped by `type`, sortable by last change |
| **Entity tracker** | All entity pages (people, tools, orgs) with tags and sources |
| **Ingestion log** | Pages sorted by `created` date — see what was added recently |
| **Stale content** | Pages not changed in 30+ days — maintenance view |
| **Project overview** | All project pages with last-sync date |
| **Tag cloud** | Pages grouped by tag — see coverage across topics |
| **Research tracker** | All synthesis pages tagged `research` — shows research history |

## Quality Checklist

- [ ] `.base` YAML is valid and uses correct field names
- [ ] Filter matches the user's intent
- [ ] File written to `_meta/` with a descriptive slug
- [ ] `log.md` updated
- [ ] User told how to embed it (`![Title](/_meta/<name>.base)`) and what Obsidian version is required (1.8+)
