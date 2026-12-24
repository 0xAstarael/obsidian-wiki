---
name: wiki-lint
description: >
  Audit and maintain the health of the Obsidian wiki. Use this skill when the user wants to check their
  wiki for issues, find orphaned pages, detect contradictions, identify stale content, fix broken links,
  or perform general maintenance on their knowledge base. Also triggers on "clean up the wiki",
  "what needs fixing", "audit my notes", or "wiki health check".
---

# Wiki Lint — Health Audit

You are performing a health check on an Obsidian wiki. Your goal is to find and fix structural issues that degrade the wiki's value over time.

**Before scanning anything:** follow the Retrieval Primitives table in `llm-wiki/SKILL.md`. Prefer frontmatter-scoped greps and section-anchored reads over full-page reads. On a large vault, blindly reading every page to lint it is exactly what this framework is built to avoid.

## Before You Start

1. Read `.env` to get `OBSIDIAN_VAULT_PATH`
2. Read `index.md` for the full page inventory
3. Read `log.md` for recent activity context
4. Read `.okf-check.toml` at the vault root if it exists. Paths under `frozen` are not linted and not fixed, by any check below.

## Lint Checks

Run these checks in order. Report findings as you go.

### 0. Format

Run the checker first. It reports what is out of format, and the checks below use its output. The plugin root is two folders above the `llm-wiki` skill's base directory.

```bash
uv run <plugin root>/scripts/okf/check.py "$OBSIDIAN_VAULT_PATH" --missing   # format failures, then links to pages that do not exist
uv run <plugin root>/scripts/okf/check.py "$OBSIDIAN_VAULT_PATH" --links     # source<TAB>line<TAB>target, every link that resolves
```

**How to check:**
- Report every failure line as it is printed. The codes are in `scripts/okf/README.md`.
- `K001` is a wikilink outside code. In this format `[[wikilinks]]` are not links, so it is a format failure.
- Without a shell or the script, check pages against the rules in `llm-wiki` by grepping frontmatter blocks, and say in the report that the checker did not run.

**How to fix:**
- Fix each failure on its page as `llm-wiki` describes. Write links as `[Page title](/folder/page.md)`.
- A format fix does not change `generated`.

### 1. Orphaned Pages

Find pages with zero incoming links. These are knowledge islands that nothing connects to.

**How to check:**
- Glob all `.md` files in the vault
- A page that is never a target in the `--links` output is an orphan. Ignore rows whose source is `index.md`, `log.md`, `hot.md` or `_insights.md`, since those files list pages without connecting them.
- Leave out the special files themselves, frozen paths, and pages with `status: deprecated`

**How to fix:**
- Identify which existing pages should link to the orphan
- Add links in appropriate sections

### 2. Links to Missing Pages

Find links that point to pages that don't exist. The format allows them, since they can mark a page worth writing, so report them as a warning.

**How to check:**
- Take the `M001` lines from `check.py --missing`

**How to fix:**
- If the target was renamed, update the link
- If the target should exist, create it
- If the link is wrong, remove or correct it

### 3. Missing Frontmatter

Every page should have: type, title, description, tags, sources, created, generated.

**How to check:**
- The checker reports a page with no `type` (`K002`) and one that still has a key of the old format (`K003`)
- For the other keys, grep frontmatter blocks (scope to `^---` at file heads) instead of reading every page in full
- Flag pages missing required fields

**How to fix:**
- Add missing fields with reasonable defaults. `type` comes from the page's top folder.

### 3a. Missing Description (soft warning)

Every page *should* have a `description:` frontmatter field — 1–2 sentences, ≤200 chars. This is what cheap retrieval (e.g. `wiki-query`'s index-only mode) reads to avoid opening page bodies.

**How to check:**
- Grep frontmatter for `^description:` across the vault
- Flag pages without it, **but as a soft warning, not an error** — older pages predating this field are fine; the check exists to nudge ingest skills into filling it on new writes.
- Also flag pages whose description exceeds 200 chars.

**How to fix:**
- Re-ingest the page, or manually write a short description (1–2 sentences of the page's content).

### 4. Stale Content

Pages whose `generated.at` time is old relative to their sources.

**How to check:**
- Compare each page's `generated.at` (or `created`, when it has none) to source file modification times. A time of exactly `00:00:00Z` stands for the whole day, so compare the dates only
- Flag pages where sources have been modified after the page was last updated

### 5. Contradictions

Claims that conflict across pages.

**How to check:**
- This requires reading related pages and comparing claims
- Focus on pages that share tags or are heavily cross-referenced
- Look for phrases like "however", "in contrast", "despite" that may signal existing acknowledged contradictions vs. unacknowledged ones

**How to fix:**
- Add an "Open Questions" section noting the contradiction
- Reference both sources and their claims

### 6. Index Consistency

Verify `index.md` matches the actual page inventory.

**How to check:**
- Compare pages listed in `index.md` to actual files on disk. A page with `status: deprecated` does not need a line.
- Check that descriptions in `index.md` still match page content

### 7. Provenance Drift

Check whether pages are being honest about how much of their content is inferred vs extracted. See the Provenance Markers section in `llm-wiki` for the convention.

**How to check:**
- For each page with a `provenance:` block or any `^[inferred]`/`^[ambiguous]` markers, count sentences/bullets and how many end with each marker
- Compute rough fractions (`extracted`, `inferred`, `ambiguous`)
- Apply these thresholds:
  - **AMBIGUOUS > 15%**: flag as "speculation-heavy" — even 1-in-7 claims being genuinely uncertain is a signal the page needs tighter sourcing or should be moved to `synthesis/`
  - **INFERRED > 40% with no `sources:` in frontmatter**: flag as "unsourced synthesis" — the page is making connections but has nothing to cite
  - **Hub pages** (top 10 by incoming link count) with INFERRED > 20%: flag as "high-traffic page with questionable provenance" — errors on hub pages propagate to every page that links to them
  - **Drift**: if the page has a `provenance:` frontmatter block, flag it when any field is more than 0.20 off from the recomputed value
- **Skip** pages with no `provenance:` frontmatter and no markers — treated as fully extracted by convention

**How to fix:**
- For ambiguous-heavy: re-ingest from sources, resolve the uncertain claims, or split speculative content into a `synthesis/` page
- For unsourced synthesis: add `sources:` to frontmatter or clearly label the page as synthesis
- For hub pages with INFERRED > 20%: prioritize for re-ingestion — errors here have the widest blast radius
- For drift: update the `provenance:` frontmatter to match the recomputed values

### 8. Fragmented Tag Clusters

Checks whether pages that share a tag are actually linked to each other. Tags imply a topic cluster; if those pages don't reference each other, the cluster is fragmented — knowledge islands that should be woven together.

**How to check:**
- For each tag that appears on ≥ 5 pages:
  - `n` = count of pages with this tag
  - `actual_links` = count of `--links` rows between any two pages in this tag group (check both directions)
  - `cohesion = actual_links / (n × (n−1) / 2)`
- Flag any tag group where cohesion < 0.15 and n ≥ 5

**How to fix:**
- Run the `cross-linker` skill targeted at the fragmented tag — it will surface and insert the missing links
- If a tag group is large (n > 15) and still fragmented, consider splitting it into more specific sub-tags

### 9. Visibility Tag Consistency

Checks that `visibility/` tags are applied correctly and aren't silently missing where they matter.

**How to check:**

- **Untagged PII patterns:** Grep page bodies for patterns that commonly indicate sensitive data — lines containing `password`, `api_key`, `secret`, `token`, `ssn`, `email:`, `phone:` followed by an actual value (not a field description). If a page matches and lacks `visibility/pii` or `visibility/internal`, flag it as a likely mis-classification.
- **`visibility/pii` without `sources:`:** A page tagged `visibility/pii` should always have a `sources:` frontmatter field — if there's no provenance, there's no way to verify the classification. Flag any `visibility/pii` page missing `sources:`.
- **Visibility tags in taxonomy:** `visibility/` tags are system tags and must **not** appear in `_meta/taxonomy.md`. If found there, flag as misconfigured — they'd be counted toward the 5-tag limit on pages that include them.

**How to fix:**
- For untagged PII patterns: add `visibility/pii` (or `visibility/internal` if it's team-context rather than personal data) to the page's frontmatter tags
- For missing `sources:`: add provenance or escalate to the user — don't auto-fill
- For taxonomy contamination: remove the `visibility/` entries from `_meta/taxonomy.md`

### 10. Misc Promotion Candidates

Find pages in `misc/` that have accumulated enough project affinity to be promoted.

**How to check:**
- Glob `$OBSIDIAN_VAULT_PATH/misc/*.md`
- For each page, read the `affinity` frontmatter field
- Flag pages where any single project's score ≥ 3

**How to fix:**
- Run the `cross-linker` skill first if affinity scores look stale (e.g., `affinity: {}` on a page with many links)
- To promote: move the page to `projects/<project-name>/references/` (or another appropriate category), set its `type` to match the new top folder, and remove `promotion_status`. Update every link that `check.py --links-to misc/<slug>.md` lists. Leave a short page at the old path with `status: deprecated` and `superseded_by: /<new path>.md`

### 11. Synthesis Gaps

Identify high-value synthesis opportunities the wiki is missing — concept pairs that co-occur across many pages but have no `synthesis/` page connecting them.

**How to check:**
- List all pages in `synthesis/` — collect the concept pairs each one already covers (from its links or title)
- Pick 10-15 frequently linked concepts from `concepts/` and `entities/`
- For each pair, count the pages that link to both:
  ```bash
  uv run <plugin root>/scripts/okf/check.py "$OBSIDIAN_VAULT_PATH" --links > /tmp/links.tsv
  sources() { awk -F'\t' -v t="$1" '$3 == t && $1 !~ /^(index|log|hot|_insights)\.md$/ {print $1}' /tmp/links.tsv | sort -u; }
  comm -12 <(sources concepts/concept-a.md) <(sources concepts/concept-b.md) | wc -l
  ```
- Flag pairs with co-occurrence ≥ 3 that have no existing synthesis page

**How to fix:**
- Run `/wiki-synthesize` to automatically discover and fill the top gaps

## Output Format

Report findings as a structured list:

```markdown
## Wiki Health Report

### Format Failures (N found)
- `concepts/foo.md:12` — K001 wikilink outside code

### Orphaned Pages (N found)
- `concepts/foo.md` — no incoming links

### Links to Missing Pages (N found)
- `entities/bar.md:15` — links to `/concepts/nonexistent-page.md`

### Missing Frontmatter (N found)
- `skills/baz.md` — missing: tags, sources

### Stale Content (N found)
- `references/paper-x.md` — source modified 2024-03-10, page last written 2024-01-05

### Contradictions (N found)
- `concepts/scaling.md` claims "X" but `synthesis/efficiency.md` claims "not X"

### Index Issues (N found)
- `concepts/new-page.md` exists on disk but not in index.md

### Missing Description (N found — soft)
- `concepts/foo.md` — no `description:` field
- `entities/bar.md` — description exceeds 200 chars

### Provenance Issues (N found)
- `concepts/scaling.md` — AMBIGUOUS > 15%: 22% of claims are ambiguous (re-source or move to synthesis/)
- `entities/some-tool.md` — drift: frontmatter says inferred=0.10, recomputed=0.45
- `concepts/transformers.md` — hub page (31 incoming links) with INFERRED=28%: errors here propagate widely
- `synthesis/speculation.md` — unsourced synthesis: no `sources:` field, 55% inferred

### Fragmented Tag Clusters (N found)
- **#systems** — 7 pages, cohesion=0.06 ⚠️ — run cross-linker on this tag
- **#databases** — 5 pages, cohesion=0.10 ⚠️

### Visibility Issues (N found)
- `entities/user-records.md` — contains `email:` value pattern but no `visibility/pii` tag
- `concepts/auth-flow.md` — tagged `visibility/pii` but missing `sources:` frontmatter
- `_meta/taxonomy.md` — contains `visibility/internal` entry (system tag must not be in taxonomy)

### Misc Promotion Candidates (N found)
Pages in misc/ that have ≥ 3 connections to a single project and are ready to be promoted:

| Page | Top Project | Affinity Score |
|---|---|---|
| `misc/web-martinfowler-articles-microservices.md` | `obsidian-wiki` | 4 |

### Synthesis Gaps (N found)
Concept pairs that co-occur frequently but have no synthesis page:

| Pair | Co-occurrence | Suggested Action |
|---|---|---|
| Caching × Consistency | 5 pages | Run `/wiki-synthesize` |
| Testing × Observability | 3 pages | Run `/wiki-synthesize` |
```

## After Linting

Add this entry at the top of today's section in `log.md`, as `llm-wiki` describes:
```
- [TIMESTAMP] LINT issues_found=N format_failures=K orphans=X broken_links=Y stale=Z contradictions=W prov_issues=P missing_description=S fragmented_clusters=F visibility_issues=V promotion_candidates=C synthesis_gaps=G
```

Offer to fix issues automatically or let the user decide which to address. After any fix, run the checker again ("Check before you finish" in `llm-wiki`).
