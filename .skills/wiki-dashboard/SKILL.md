---
name: wiki-dashboard
description: >
  Create dynamic, queryable dashboard views of the Obsidian vault using Obsidian Bases — a native
  Obsidian feature that turns vault frontmatter into interactive tables, card galleries, and lists.
  Use this skill when the user says "create a dashboard", "vault dashboard", "show all X as a table",
  "dynamic view", "query my vault", "build a content index", "show me all concepts/entities/projects",
  or wants a structured, auto-updating view of their wiki content.
  Requires Obsidian 1.10+ (Bases is a core plugin, no external install needed).
---

# Wiki Dashboard — Dynamic Vault Views

You are creating a `.base` file — an Obsidian Bases definition that turns vault frontmatter into a live, queryable view. The `.base` format is native to Obsidian and requires no plugins.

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
- **Computed columns** — formulas over properties, with date arithmetic

Embed a `.base` into any note with `![My base](/_meta/my-base.base)`.

## Step 1: Understand the Request

Determine:
- **What to show** — all pages of a type? Pages with a specific tag? A project's pages?
- **What columns matter** — title, tags, created, last changed, description, type, project?
- **View type** — table (default), cards (visual), or list (minimal)
- **Sort order** — by last changed (`file.mtime`, the default), created, title, or a custom property
- **Any filters** — date range, specific tags, folder scope

## Step 2: Generate the `.base` File

The `.base` format is YAML. These keys are the ones you need:

| Key | What it holds |
|---|---|
| `filters` | Which files appear. A single expression, or one `and`, `or` or `not` key holding a list. These can nest |
| `formulas` | Computed values, each a name and an expression. Refer to one as `formula.<name>` |
| `properties` | Per-property settings. `displayName` sets the column header |
| `views` | A list of views. Each has `type`, `name`, `order` (the columns), and optionally `sort`, `groupBy`, `limit` and its own `filters` |

There is no top-level `columns`, `sort` or `view` key. Obsidian ignores all three without an error, and the dashboard opens with only file names.

A base lists every file in the vault, images and `.base` files included, unless a filter narrows it. Filter on `type`, or add `file.ext == "md"`. Quote each expression in single quotes so that YAML reads it as one string.

The `type` property holds `Concept`, `Entity`, `Skill`, `Reference`, `Synthesis`, `Project` or `Journal`. For recency use the built-in `file.mtime`. A bulk rewrite or a fresh clone resets it. `generated.at` reads when a page's content was last written, but not every page has it.

### Basic table: all pages of one type
```yaml
filters:
  and:
    - 'type == "Concept"'
properties:
  file.name:
    displayName: Page
  file.mtime:
    displayName: Changed
views:
  - type: table
    name: Concepts
    order:
      - file.name
      - tags
      - description
      - file.mtime
    sort:
      - property: file.mtime
        direction: DESC
```

### Filtered by tag
```yaml
filters:
  and:
    - 'file.hasTag("machine-learning")'
views:
  - type: table
    name: Tagged pages
    order:
      - file.name
      - type
      - description
      - created
    sort:
      - property: created
        direction: DESC
```

Write the tag without `#`. `file.hasTag` also matches nested tags, such as `machine-learning/vision`.

### Folder and tag, as cards
```yaml
filters:
  and:
    - 'file.inFolder("projects")'
    - 'file.hasTag("active")'
views:
  - type: cards
    name: Active projects
    order:
      - file.name
      - description
      - file.mtime
```

### Grouped: every page, by type
```yaml
filters:
  and:
    - 'file.ext == "md"'
    - 'file.hasProperty("type")'
views:
  - type: table
    name: Content index
    groupBy:
      property: type
      direction: ASC
    order:
      - file.name
      - description
      - file.mtime
    sort:
      - property: file.mtime
        direction: DESC
```

### Computed column: pages unchanged for over 30 days
```yaml
filters:
  and:
    - 'file.ext == "md"'
    - 'file.hasProperty("type")'
    - '(today() - file.mtime.date()).days > 30'
formulas:
  days_stale: '(today() - file.mtime.date()).days.round()'
properties:
  formula.days_stale:
    displayName: Days stale
views:
  - type: table
    name: Stale pages
    order:
      - file.name
      - type
      - file.mtime
      - formula.days_stale
    sort:
      - property: formula.days_stale
        direction: DESC
```

### Properties and functions
- `file.name`, `file.path`, `file.folder`, `file.ext`, `file.mtime`, `file.ctime`, `file.tags`, `file.links`
- A frontmatter property by its own name: `type`, `description`, `created`
- `file.hasTag("tag")`, `file.inFolder("path")`, `file.hasProperty("name")`
- `today()`, `now()`, `date("2026-01-31")`. Subtracting two dates gives a duration, not a number: read `.days` from it before you compare or round
- Operators: `+ - * / %`, `== != > < >= <=`, `&& || !`
- Numbers have `.round()`, `.floor()` and `.ceil()` as methods: `x.floor()`, not `floor(x)`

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
| **Tag cloud** | Pages with their tags — see coverage across topics. Grouping by `tags` groups by each page's whole tag list, not by single tags |
| **Research tracker** | All synthesis pages tagged `research` — shows research history |

## Quality Checklist

- [ ] `.base` YAML is valid, and columns, sorting and view type sit inside `views`
- [ ] Filter matches the user's intent
- [ ] File written to `_meta/` with a descriptive slug
- [ ] `log.md` updated
- [ ] User told how to embed it (`![Title](/_meta/<name>.base)`) and what Obsidian version is required (1.10+)
