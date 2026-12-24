# OKF tools

Two scripts that turn an Obsidian wiki into [Open Knowledge Format](https://github.com/open-knowledge-format/open-knowledge-format) v0.3 and check that it stays there. Neither one uses a model. Both need `uv`, which fetches PyYAML.

```bash
uv run scripts/okf/convert.py VAULT --dry-run             # report only
uv run scripts/okf/convert.py VAULT --report report.json  # convert in place
uv run scripts/okf/convert.py VAULT --only concepts/a.md  # one page (repeatable)

uv run scripts/okf/check.py VAULT                         # failures, then a count
uv run scripts/okf/check.py VAULT --missing               # also links to pages that do not exist
uv run scripts/okf/check.py VAULT --json
uv run scripts/okf/check.py VAULT --links                 # source<TAB>line<TAB>target, every internal link
uv run scripts/okf/check.py VAULT --links-to concepts/a.md
```

## For skills

The `llm-wiki` skill defines the format and names three commands for the other skills. A skill finds this folder at `<plugin root>/scripts/okf/`.

```bash
uv run <plugin root>/scripts/okf/check.py "$OBSIDIAN_VAULT_PATH"                          # after writing pages
uv run <plugin root>/scripts/okf/check.py "$OBSIDIAN_VAULT_PATH" --links                  # the link graph
uv run <plugin root>/scripts/okf/check.py "$OBSIDIAN_VAULT_PATH" --links-to concepts/a.md # backlinks of one page
```

A `sources` entry that is a file outside the vault is written `"file: <path>"`. The validator reads a bare path as a page in the vault and reports `V-W116` when it is not there.

## The converter

- **Frontmatter:** `category` becomes `type`, taken from the top folder. `summary` becomes `description`. Each string in `sources` becomes `- resource: ...`. `updated` becomes `generated`, or `created` supplies the date when there is no `updated`. A `status` that OKF does not know becomes `stage`. A note or comment after the date in `updated` stays as a YAML comment.
- **Links:** `[[projects/x/y|Label]]` becomes `[Label](/projects/x/y.md)`. Without a label it uses the page's title. Code spans and fences are left alone.
- **`index.md` and `log.md`** get the shapes OKF gives those two files.

It edits the frontmatter as text and parses it before and after to check that nothing else changed. A page it cannot convert safely keeps its frontmatter and is listed under `conflicts`. Its links are still converted. Files are written after every page has been processed, so an error leaves the vault as it was. A second run changes nothing.

The report's `line` numbers refer to the file before the conversion.

| Report key | Meaning |
|---|---|
| `pages_changed`, `links_converted` | Counts |
| `ambiguous` | Several files matched. The nearest one was used. |
| `missing` | The page does not exist. The link points at the path it named. |
| `unlinked` | A bare name with no page. It is now plain text. |
| `embeds_unresolved` | An image that was not found. Its name is now in backticks, with its caption after it. |
| `conflicts` | Frontmatter left as it was, with the reason. `malformed frontmatter` means the `---` lines are not exact. |
| `frontmatter_fallback` | The `sources` block was rewritten from its parsed values |

Exit status: 0, or 2 when the vault path is not a folder or a page cannot be read. Nothing is written in that case.

## The checker

It runs `vendor/validate.py`, the official validator, and adds the checks that one lacks. Exit status: 0 with no failures, 1 with any, 2 when the check could not run (a bad vault path, or a file that is not UTF-8). `--links` and `--links-to` always exit 0.

| Code | Failure |
|---|---|
| `V-<code>` | An error or warning from the official validator |
| `K001` | A wikilink outside code, in the frontmatter or the body |
| `K002` | A page with no `type`. A page whose YAML does not parse gets this and `V-E002`. |
| `K003` | A page with a `type` that still has `category`, `summary` or `updated` |
| `K004` | A list line in `index.md` that is not `* [Title](/path.md) - text` |

`M001`, a link to a page that does not exist, is listed and is never a failure. OKF allows such links.

## `.okf-check.toml`

Both scripts read this file from the vault root. Start from `okf-check.example.toml`. This repo is public, so a vault's own list belongs in that vault and not here.

- `frozen`: not converted and not checked. Links from other pages into it are still converted.
- `no_type`: links are converted and checked, and no `type` is added.

An entry that ends in `/` covers a whole folder. Any other entry is one exact file. Without the file, nothing is frozen. Folders and files whose name starts with a dot are always skipped.

## Tests

```bash
uv run --with pytest --with pyyaml pytest tests/okf -q
```
