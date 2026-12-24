# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Check that a wiki is Open Knowledge Format v0.3: Google's validator, plus the checks it lacks.

Usage: uv run scripts/okf/check.py VAULT [--json] [--missing] [--links] [--links-to REL]

Exit status: 0 no failures, 1 failures, 2 the check could not run. See README.md for the codes.
"""

from __future__ import annotations

import argparse
import json
import posixpath
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote

from okf_config import RESERVED, Config, VaultError, live_pages, load_config, read_page
from okf_frontmatter import key_line, load_mapping, split
from okf_links import PageIndex, find_wikilinks, markdown_links
from okf_special import INDEX_ENTRY, is_index_entry_line

VALIDATOR = Path(__file__).parent / "vendor" / "validate.py"
OLD_KEYS = ("category", "summary", "updated")
EXTERNAL = re.compile(r"^(?:[a-zA-Z][a-zA-Z0-9+.-]*:|//)")


@dataclass
class CheckResult:
    failures: list[dict]
    missing_links: list[dict]


def _row(code: str, path: str, line: int, message: str) -> dict:
    return {"code": code, "path": path, "line": line, "message": message}


def _sorted(rows: list[dict]) -> list[dict]:
    return sorted(rows, key=lambda r: (r["path"], r["line"], r["code"]))


def _validator_failures(vault: Path, cfg: Config) -> list[dict]:
    for path in sorted(vault.rglob("*.md")):  # it reads frozen pages too, and dies on a bad one without naming it
        rel = path.relative_to(vault).as_posix()
        if not any(part.startswith(".") for part in rel.split("/")):
            read_page(vault, rel)
    run = subprocess.run([sys.executable, str(VALIDATOR), str(vault), "--json"], capture_output=True, text=True)
    if run.returncode not in (0, 1) or not run.stdout:
        raise VaultError(f"validate.py failed with exit {run.returncode}: {run.stderr.strip()}")
    out = []
    for f in json.loads(run.stdout)["findings"]:
        rel, code = f["path"], f["code"]
        if f["level"] not in ("error", "warning") or code == "W115":
            continue
        # "." is the bundle itself, which is where a missing index.md is reported.
        if rel != "." and (cfg.is_frozen(rel) or (code == "W120" and cfg.is_no_type(rel))):
            continue
        out.append(_row(f"V-{code}", rel, f["line"] or 1, f["message"]))
    return out


def _page_failures(rel: str, text: str, cfg: Config) -> list[dict]:
    fm, body = split(text)
    offset = text.count("\n") - body.count("\n")
    links = [(line + 1, raw) for line, raw in find_wikilinks(fm or "")]
    links += [(line + offset, raw) for line, raw in find_wikilinks(body)]
    out = [_row("K001", rel, line, f"wikilink {' '.join(raw.split())}") for line, raw in links]

    if rel == "index.md":
        for n, line in enumerate(body.split("\n"), start=1 + offset):
            if is_index_entry_line(line) and not INDEX_ENTRY.match(line):
                out.append(_row("K004", rel, n, "index entry is not `* [Title](/path.md) - text`"))
    if rel in RESERVED or cfg.is_no_type(rel):
        return out

    meta = load_mapping(fm) or {}
    if not str(meta.get("type") or "").strip():
        out.append(_row("K002", rel, 1, "no type"))
    else:
        for key in OLD_KEYS:
            if key in meta:
                out.append(_row("K003", rel, 1 + (key_line(fm, key) or 0), f"old key {key}"))
    return out


def _links(vault: Path, cfg: Config) -> tuple[list[tuple[str, int, str]], list[dict]]:
    """Every internal link: the rows that resolve, and those that do not."""
    index = PageIndex.build(vault, cfg)
    found, missing = [], []
    for rel in live_pages(vault, cfg):
        text = read_page(vault, rel)
        body = split(text)[1]
        offset = text.count("\n") - body.count("\n")
        for line, target in markdown_links(body):
            if EXTERNAL.match(target):
                continue
            path = unquote(re.split(r"[#?]", target, maxsplit=1)[0])
            if not path:
                continue
            base = "" if path.startswith("/") else posixpath.dirname(rel)
            path = posixpath.normpath(posixpath.join(base, path.lstrip("/")))
            if path in (".", "..") or path.startswith("../"):
                continue  # the vault root itself, or outside the vault
            hit = index.locate(path)
            if hit:
                found.append((rel, line + offset, hit))
            else:
                missing.append(_row("M001", rel, line + offset, f"no page at {target}"))
    return found, missing


def all_links(vault: Path) -> list[tuple[str, int, str]]:
    """(source, line, target) of each internal link that resolves. A folder target ends in `/`."""
    vault = vault.resolve()
    return _links(vault, load_config(vault))[0]


def links_to(vault: Path, rel: str) -> list[tuple[str, int]]:
    return [(source, line) for source, line, target in all_links(vault) if target == rel]


def check_vault(vault: Path) -> CheckResult:
    vault = vault.resolve()
    cfg = load_config(vault)
    failures = _validator_failures(vault, cfg)
    for rel in live_pages(vault, cfg):
        failures += _page_failures(rel, read_page(vault, rel), cfg)
    return CheckResult(_sorted(failures), _sorted(_links(vault, cfg)[1]))


def main(argv: list[str] | None = None) -> int:
    try:
        return _run(argv)
    except VaultError as exc:
        print(f"check.py: {exc}", file=sys.stderr)
        return 2


def _run(argv: list[str] | None) -> int:
    parser = argparse.ArgumentParser(description="Check that a wiki is Open Knowledge Format v0.3.")
    parser.add_argument("vault", type=Path)
    parser.add_argument("--json", action="store_true", help="print failures and missing links as JSON")
    parser.add_argument("--missing", action="store_true", help="also print each link to a page that does not exist")
    parser.add_argument("--links", action="store_true", help="print every internal link as source, line, target")
    parser.add_argument("--links-to", metavar="REL", help="print source:line of every link to this page")
    args = parser.parse_args(argv)
    if not args.vault.is_dir():
        print(f"check.py: {args.vault} is not a directory", file=sys.stderr)
        return 2
    if args.links:
        for source, line, target in all_links(args.vault):
            print(f"{source}\t{line}\t{target}")
        return 0
    if args.links_to:
        for source, line in links_to(args.vault, args.links_to.lstrip("/")):
            print(f"{source}:{line}")
        return 0

    result = check_vault(args.vault)
    if args.json:
        print(json.dumps({"failures": result.failures, "missing_links": result.missing_links}, indent=2, ensure_ascii=False))
    else:
        for r in result.failures + (result.missing_links if args.missing else []):
            print(f"{r['path']}:{r['line']}: {r['code']} {r['message']}")
        print(f"{len(result.failures)} failures, {len(result.missing_links)} links to missing pages")
    return 1 if result.failures else 0


if __name__ == "__main__":
    sys.exit(main())
