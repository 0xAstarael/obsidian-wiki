# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Convert a page's frontmatter to OKF v0.3 by editing its lines as text.

The YAML library only reads: every edit is checked by parsing the text before and after.
The one block that may be rewritten from parsed values is `sources`.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Any

import yaml

from okf_config import TYPE_BY_FOLDER

BOM = "\ufeff"
GENERATED_BY = "obsidian-wiki/0.1.0"
OKF_STATUSES = {"draft", "stable", "deprecated"}
TOP_KEY = re.compile(r"^([A-Za-z_][\w-]*)\s*:(?=\s|$)")
ITEM = re.compile(r"^(\s*)-(\s+)(\S.*)$")


@dataclass
class FmResult:
    text: str | None
    changed: bool = False
    conflict: str | None = None
    fallback: bool = False


class Conflict(Exception):
    pass


# ---- the file around the frontmatter ----------------------------------------


def split(text: str) -> tuple[str | None, str]:
    """Return (frontmatter, rest of the file) with LF line endings and no BOM."""
    text = text.removeprefix(BOM).replace("\r\n", "\n")
    lines = text.split("\n")
    if lines[0] != "---" or "---" not in lines[1:]:
        return None, text
    end = lines.index("---", 1)
    return "".join(line + "\n" for line in lines[1:end]), "\n".join(lines[end + 1:])


def _restore_endings(text: str, body: str, original: str) -> str:
    """Give `text` the line endings of `original`, line by line in the body when they are mixed."""
    endings = re.findall(r"\r?\n", original)
    if "\r\n" not in endings:
        return text
    lines = text.split("\n")
    count = len(lines) - 1
    usual = max(("\n", "\r\n"), key=endings.count)
    if len(set(endings)) == 1 or body.count("\n") != split(original)[1].count("\n"):
        new = [usual] * count
    else:  # the body still has its lines, so each keeps its own ending
        kept = body.count("\n")
        tail = endings[len(endings) - kept:]
        new = [endings[0]] * (count - kept) + tail
    return "".join(line + end for line, end in zip(lines, [*new, ""]))


def is_malformed(fm: str | None, body: str) -> bool:
    """True when `split` found no frontmatter in a file that starts with a `---` line."""
    return fm is None and re.match(r"\s*---[ \t]*(\n|$)", body) is not None


def join(fm: str | None, body: str, original: str) -> str:
    """Rebuild a file from its parts with the BOM and line endings of `original`."""
    text = body if fm is None else f"---\n{fm}---\n{body}"
    if fm is not None and not body and original and not original.endswith("\n"):
        text = text[:-1]
    text = _restore_endings(text, body, original)
    return BOM + text if original.startswith(BOM) else text


def load_mapping(fm: str | None) -> dict | None:
    """The parsed frontmatter, {} for none or an empty block, None when it is not a mapping."""
    try:
        data = yaml.safe_load(fm or "")
    except (yaml.YAMLError, ValueError):  # ValueError: a date such as 2026-13-45
        return None
    if data is None:
        return {}
    return data if isinstance(data, dict) else None


def page_title(fm: str | None) -> str | None:
    data = load_mapping(fm)
    if data is None:  # invalid YAML elsewhere in the block: read the title line by itself
        lines = (fm or "").split("\n")
        i = _find(lines, "title")
        data = load_mapping(lines[i]) if i is not None else None
    title = (data or {}).get("title")
    return str(title).strip() or None if title is not None else None


def key_line(fm: str, key: str) -> int | None:
    """The 1-based line of a top-level key in the frontmatter text."""
    i = _find(fm.split("\n"), key)
    return None if i is None else i + 1


# ---- the rules --------------------------------------------------------------


def _find(lines: list[str], key: str) -> int | None:
    for i, line in enumerate(lines):
        m = TOP_KEY.match(line)
        if m and m[1] == key:
            return i
    return None


def _block_end(lines: list[str], start: int) -> int:
    """The index after the last line that belongs to the key at `start`."""
    end = start + 1
    while end < len(lines) and not TOP_KEY.match(lines[end]):
        end += 1
    return end


def _rename(lines: list[str], old: str, new: str) -> None:
    i = _find(lines, old)
    if i is None:
        raise Conflict("verification failed")
    lines[i] = new + lines[i][len(old):]


def _stamp(value: Any, key: str) -> tuple[str, str]:
    """Return (UTC timestamp, note that followed the date in a plain string)."""
    note = ""
    try:
        if isinstance(value, str):
            head, note = re.fullmatch(r"(\d{4}-\d\d-\d\d(?:[Tt ]\d\S*)?)\s*(.*)", value.strip(), re.S).groups()
            value = datetime.fromisoformat(head)
        if not isinstance(value, datetime):
            value = datetime(value.year, value.month, value.day)
    except (AttributeError, ValueError):
        raise Conflict(f"unreadable date in {key}") from None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), " ".join(note.split())


def _source_items(values: list, indent: str) -> list[str]:
    """A `sources` block written from parsed values."""
    out = []
    for value in values:
        if isinstance(value, str):
            out.append(f"{indent}- resource: {json.dumps(value, ensure_ascii=False)}")
        else:
            dumped = yaml.safe_dump([value], sort_keys=False, allow_unicode=True, width=10**6)
            out += [indent + line for line in dumped.rstrip("\n").split("\n")]
    return out


def _wrap_items(block: list[str], values: list) -> list[str]:
    """Put `resource: ` before each plain string item, keeping its scalar as written."""
    out, indent, n = [], None, 0
    for line in block:
        m = ITEM.match(line)
        if m and indent is None:
            indent = m[1]
        if m and m[1] == indent and n < len(values):
            if isinstance(values[n], str):
                line = f"{m[1]}-{m[2]}resource: {m[3]}"
            n += 1
        out.append(line)
    return out


def _wrapped(values: list) -> list:
    return [{"resource": v} if isinstance(v, str) else v for v in values]


def _convert(lines: list[str], old: dict, page_type: str) -> tuple[list[str], bool]:
    expected = dict(old)

    if "category" in old:
        if "type" in old:
            raise Conflict("both type and category")
        i = _find(lines, "category")
        if i is None:
            raise Conflict("verification failed")
        lines[i] = f"type: {page_type}"
        del expected["category"]
        expected["type"] = page_type
    elif "type" not in old:
        lines.insert(0, f"type: {page_type}")
        expected["type"] = page_type

    status = old.get("status")
    renames = [("summary", "description", "summary" in old),
               ("status", "stage", status is not None and status not in OKF_STATUSES)]
    for key, new_key, applies in renames:
        if applies:
            if new_key in old:
                raise Conflict(f"both {key} and {new_key}")
            _rename(lines, key, new_key)
            expected[new_key] = expected.pop(key)

    if "updated" in old and "generated" in old:
        raise Conflict("both generated and updated")
    date_key = "updated" if "updated" in old else "created"
    if date_key in old and "generated" not in old:
        stamp, note = _stamp(old[date_key], date_key)
        line = f'generated: {{ by: "{GENERATED_BY}", at: "{stamp}" }}'
        i = _find(lines, date_key)
        if i is None:
            raise Conflict("verification failed")
        if date_key == "updated":
            comment = re.search(r"\s#\s*(.*)$", lines[i])
            note = comment[1] if comment else note
            lines[i] = line + (f"  # {note}" if note else "")
            del expected["updated"]
        else:
            lines.insert(_block_end(lines, i), line)
        expected["generated"] = {"by": GENERATED_BY, "at": stamp}

    sources = old.get("sources")
    if not (isinstance(sources, list) and any(isinstance(s, str) for s in sources)):
        if load_mapping("\n".join(lines)) != expected:
            raise Conflict("verification failed")
        return lines, False

    expected["sources"] = _wrapped(sources)
    start = _find(lines, "sources")
    if start is None:
        raise Conflict("verification failed")
    end = _block_end(lines, start)
    block = lines[start + 1:end]
    inline = not re.fullmatch(r"sources\s*:\s*(#.*)?", lines[start])
    if not inline:
        new = lines[:start + 1] + _wrap_items(block, sources) + lines[end:]
        got = load_mapping("\n".join(new))
        if got == expected:
            return new, False
    new = lines[:start] + ["sources:"] + _source_items(sources, "  ") + lines[end:]
    if load_mapping("\n".join(new)) != expected:
        raise Conflict("verification failed")
    return new, not inline


def convert_frontmatter(fm: str | None, rel: str) -> FmResult:
    folder = rel.split("/")[0]
    if folder not in TYPE_BY_FOLDER or "/" not in rel:
        return FmResult(fm, conflict=f"no type rule for folder {folder}")
    if fm is None:
        return FmResult(f"type: {TYPE_BY_FOLDER[folder]}\n", changed=True)
    old = load_mapping(fm)
    if old is None:
        return FmResult(fm, conflict="invalid YAML")
    try:
        lines, fallback = _convert(fm.split("\n")[:-1], old, TYPE_BY_FOLDER[folder])
    except Conflict as exc:
        return FmResult(fm, conflict=str(exc))
    text = "".join(line + "\n" for line in lines)
    return FmResult(text, changed=text != fm, fallback=fallback)
