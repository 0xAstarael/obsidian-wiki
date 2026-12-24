# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Convert the two reserved files, the root `index.md` and `log.md` (OKF sections 8 and 9)."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

from okf_frontmatter import join, load_mapping, split
from okf_links import LinkRow, PageIndex, code_ranges, convert_links, find_wikilinks

INDEX_ENTRY = re.compile(r"^\* \[[^\]]+\]\([^)\s]+\)( - .*)?$")
INDEX_FRONTMATTER = """okf_version: "0.3"
title: Wiki Index
description: "Yunke's personal knowledge base. Projects, concepts, entities, skills, references, synthesis and the journal."
"""
LINKED_ITEM = re.compile(r"^[-*] (\[[^\]]+\]\([^)\s]+\))\s*(?:[—–:-](?:\s+|$))?(.*)$")
LOG_ENTRY = re.compile(r"^[-*] \[(\d{4}-\d{2}-\d{2})([^\]]*)")
DAY_HEADING = re.compile(r"^## \d{4}-\d{2}-\d{2}\s*$")


@dataclass
class SpecialResult:
    text: str
    rows: list[LinkRow]


def _links(text: str, rel: str, index: PageIndex) -> tuple[str, list[LinkRow]]:
    """The body with its links converted, and the rows with line numbers of the whole file."""
    body = split(text)[1]
    offset = text.count("\n") - body.count("\n")
    result = convert_links(body, rel, index)
    return result.text, [replace(row, line=row.line + offset) for row in result.rows]


def is_index_entry_line(line: str) -> bool:
    return line.startswith(("- ", "* "))


def convert_index(text: str, index: PageIndex) -> SpecialResult:
    fm, body = split(text)
    if (
        "okf_version" in (load_mapping(fm) or {})
        and not find_wikilinks(body)
        and all(INDEX_ENTRY.match(line) for line in body.split("\n") if is_index_entry_line(line))
    ):
        return SpecialResult(text, [])

    body, rows = _links(text, "index.md", index)
    out = []
    for line in body.split("\n"):
        if line.strip() == "# Wiki Index" or line.startswith("*This index is automatically maintained"):
            continue
        if line.startswith("## "):
            line = line[1:]
        elif m := LINKED_ITEM.match(line):
            line = f"* {m[1]} - {m[2]}" if m[2] else f"* {m[1]}"
        out.append(line)
    return SpecialResult(join(INDEX_FRONTMATTER, "\n" + "\n".join(out).lstrip("\n"), text), rows)


def convert_log(text: str, index: PageIndex) -> SpecialResult:
    body, rows = _links(text, "log.md", index)
    loose: list[str] = []
    entries: list[tuple[str, str, list[str]]] = []  # (day, full stamp, lines)
    current = loose
    # A fence that never closes is not trusted, or it would swallow every entry after it.
    fences = [(start, end) for start, end in code_ranges(body)
              if end < len(body) or body[start:end].rstrip().endswith(("```", "~~~"))]
    pos = 0
    for line in body.split("\n"):
        in_code = any(start < pos < end for start, end in fences)
        pos += len(line) + 1
        if in_code:
            current.append(line)
        elif m := LOG_ENTRY.match(line):
            current = [line]
            entries.append((m[1], m[1] + m[2], current))
        elif line.strip() == "# Wiki Log" or DAY_HEADING.match(line):
            current = loose
        else:
            if line.startswith("#"):
                current = loose
            current.append(line)

    out = "# Wiki Log\n"
    note = "\n".join(loose).strip("\n")
    if note:
        out += f"\n{note}\n"
    entries.sort(key=lambda e: e[1], reverse=True)  # stable, so equal stamps keep their order
    day = None
    for entry_day, _, lines in entries:
        if entry_day != day:
            out += f"\n## {entry_day}\n"
            day = entry_day
        out += "\n".join(lines).rstrip("\n") + "\n"
    return SpecialResult(join(None, out, text), rows)
