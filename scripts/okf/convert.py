# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Convert an Obsidian wiki to Open Knowledge Format v0.3, in place. A second run changes nothing.

Usage: uv run scripts/okf/convert.py VAULT [--dry-run] [--only REL]... [--report FILE]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from okf_config import RESERVED, VaultError, live_pages, load_config, read_page
from okf_frontmatter import FmResult, convert_frontmatter, is_malformed, join, split
from okf_links import PageIndex, convert_links
from okf_special import convert_index, convert_log

LISTS = {"ambiguous": "ambiguous", "missing": "missing", "unlinked": "unlinked", "embed_unresolved": "embeds_unresolved"}


def convert_vault(vault: Path, *, dry_run: bool = False, only: list[str] | None = None) -> dict:
    cfg = load_config(vault)
    index = PageIndex.build(vault, cfg)
    report: dict = {"pages_changed": 0, "links_converted": 0, **{name: [] for name in LISTS.values()},
                    "conflicts": [], "frontmatter_fallback": []}
    writes: list[tuple[Path, str]] = []  # written last, so an error leaves the vault as it was

    for rel in live_pages(vault, cfg):
        if only is not None and rel not in only:
            continue
        text = read_page(vault, rel)

        if rel in RESERVED:
            result = (convert_index if rel == "index.md" else convert_log)(text, index)
            new, rows, offset = result.text, result.rows, 0
        else:
            fm, body = split(text)
            offset = text.count("\n") - body.count("\n")
            links = convert_links(body, rel, index)
            rows = links.rows
            if not cfg.is_no_type(rel):
                if is_malformed(fm, body):
                    converted = FmResult(fm, conflict="malformed frontmatter")
                else:
                    converted = convert_frontmatter(fm, rel)
                fm = converted.text
                if converted.conflict:
                    report["conflicts"].append({"path": rel, "line": 1, "detail": converted.conflict})
                if converted.fallback:
                    report["frontmatter_fallback"].append({"path": rel, "line": 1, "detail": "sources"})
            new = join(fm, links.text, text)

        for row in rows:
            if row.kind == "converted":
                report["links_converted"] += 1
            else:
                report[LISTS[row.kind]].append({"path": rel, "line": row.line + offset, "detail": row.target})
        if new != text:
            report["pages_changed"] += 1
            writes.append((vault / rel, new))

    if not dry_run:
        for path, new in writes:
            path.write_text(new, encoding="utf-8", newline="")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Convert an Obsidian wiki to Open Knowledge Format v0.3, in place.")
    parser.add_argument("vault", type=Path)
    parser.add_argument("--dry-run", action="store_true", help="report only, write nothing")
    parser.add_argument("--only", action="append", metavar="REL", help="convert only this page (repeatable)")
    parser.add_argument("--report", type=Path, metavar="FILE", help="write the full report as JSON")
    args = parser.parse_args(argv)
    if not args.vault.is_dir():
        print(f"convert.py: {args.vault} is not a directory", file=sys.stderr)
        return 2
    try:
        report = convert_vault(args.vault, dry_run=args.dry_run, only=args.only)
    except VaultError as exc:
        print(f"convert.py: {exc}. Nothing was changed.", file=sys.stderr)
        return 2
    for name, value in report.items():
        print(name, len(value) if isinstance(value, list) else value)
    if args.report:
        args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
