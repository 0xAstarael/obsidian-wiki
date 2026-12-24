# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Find wikilinks and markdown links in a page body, and convert the first kind to the second."""

from __future__ import annotations

import bisect
import os
import posixpath
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

from okf_config import Config
from okf_frontmatter import page_title, split

# The alias may wrap onto the next lines of its paragraph, which happens in hard-wrapped pages.
WIKILINK = re.compile(r"(!?)\[\[((?:(?!\]\]|\[\[|\n).)+(?:\n(?!\s*(?:\n|[-*+]\s|\d+[.)]\s|#{1,6}\s|\|))(?:(?!\]\]|\[\[|\n).)+)*)\]\]")
# The last alternative is a page path with a raw space. It is no valid link, but it is meant as one.
MD_TARGET = re.compile(
    r"(?<!\\)\]\(\s*(?:<([^>\n]*)>|((?:[^()\s]|\([^()\s]*\))+)|([^()<>\n\"']*?\.md(?:#[^()<>\n\"']*)?))"
    r"(?:\s+(?:\"[^\"]*\"|'[^']*'))?\s*\)"
)
EMBED_SIZE = re.compile(r"(?:^|\\?\|)\s*\d+(?:x\d+)?$")
OTHER_FILE = re.compile(r"\.(?:png|jpe?g|gif|webp|svg|heic|pdf|mp[34]|mov|wav|m4a|csv|tsv|jsonl?|txt|html?|ya?ml|toml|py|canvas|base)$", re.I)
FENCE = re.compile(r"^([ \t]*(?:>[ \t]*)*(?:[-*+][ \t]+|\d+[.)][ \t]+)?)(`{3,}|~{3,})([^\n]*)$")
CODE_SPAN = re.compile(r"(?<![`\\])(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.S)
# A line that starts a new block, so a code span cannot reach across it.
BLOCK_START = re.compile(r"^\s*(?:$|[-*+]\s|\d+[.)]\s|#{1,6}\s|\||>)")


# ---- code ranges ------------------------------------------------------------


def _leaves(prefix: str, line: str) -> bool:
    """True when `line` is outside the quote or list item that a fence after `prefix` was opened in."""
    if ">" in prefix:
        return not line.lstrip().startswith(">")
    if prefix.strip():
        return bool(line.strip()) and len(line) - len(line.lstrip()) < len(prefix)
    return False


def code_ranges(body: str) -> list[tuple[int, int]]:
    """Character ranges of fenced blocks and inline code spans, in order."""
    ranges: list[tuple[int, int]] = []
    para_start = pos = fence_start = 0
    fence = None
    prefix = ""

    def close_paragraph(end: int) -> None:
        for m in CODE_SPAN.finditer(body, para_start, end):
            ranges.append(m.span())

    for text in body.split("\n"):
        end = min(pos + len(text) + 1, len(body))
        m = FENCE.match(text)
        if fence is not None and _leaves(prefix, text):
            ranges.append((fence_start, pos))
            fence, para_start = None, pos
        if fence is not None:
            if m and m[2][0] == fence[0] and len(m[2]) >= len(fence) and not m[3].strip():
                ranges.append((fence_start, end))
                fence, para_start = None, end
        elif m and not (m[2][0] == "`" and "`" in m[3]):
            close_paragraph(pos)
            prefix, fence, fence_start = m[1], m[2], pos
        elif BLOCK_START.match(text):
            close_paragraph(pos)
            para_start = pos
        pos = end
    if fence is not None:
        ranges.append((fence_start, len(body)))
    else:
        close_paragraph(len(body))
    return ranges


def _outside_code(pattern: re.Pattern, body: str) -> list[re.Match]:
    ranges = code_ranges(body)
    starts = [s for s, _ in ranges]

    def in_code(at: int) -> bool:
        i = bisect.bisect_right(starts, at) - 1
        return i >= 0 and at < ranges[i][1]

    return [m for m in pattern.finditer(body) if not in_code(m.start())]


def _line(body: str, at: int) -> int:
    return body.count("\n", 0, at) + 1


def find_wikilinks(body: str) -> list[tuple[int, str]]:
    """(line, raw text) of each wikilink outside code."""
    return [(_line(body, m.start()), m[0]) for m in _outside_code(WIKILINK, body)]


def markdown_links(body: str) -> list[tuple[int, str]]:
    """(line, target) of each markdown link and image outside code."""
    return [(_line(body, m.start()), next(g for g in m.groups() if g is not None)) for m in _outside_code(MD_TARGET, body)]


# ---- resolution -------------------------------------------------------------


def _key(path: str) -> str:
    return unicodedata.normalize("NFC", path).casefold()


@dataclass
class PageIndex:
    files: dict[str, str] = field(default_factory=dict)  # _key(rel) -> rel
    folders: dict[str, str] = field(default_factory=dict)
    titles: dict[str, str] = field(default_factory=dict)  # rel -> title
    by_name: dict[str, list[str]] = field(default_factory=dict)  # _key(file name) -> rels

    @classmethod
    def build(cls, vault: Path, cfg: Config) -> PageIndex:
        """Index every file, frozen pages included, since links into them are converted too."""
        index = cls()
        for folder, dirs, names in os.walk(vault):
            folder = Path(folder)
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            for name in sorted(n for n in names if not n.startswith(".")):
                path = folder / name
                rel = path.relative_to(vault).as_posix()
                index.files[_key(rel)] = rel
                index.by_name.setdefault(_key(name), []).append(rel)
                if name.endswith(".md") and path.is_file():
                    title = page_title(split(path.read_text(encoding="utf-8", errors="replace"))[0])
                    if title:
                        index.titles[rel] = " ".join(title.split())
            if folder != vault:
                rel = folder.relative_to(vault).as_posix()
                index.folders[_key(rel)] = rel
        return index

    def exact(self, target: str) -> str | None:
        return self.files.get(_key(target)) or self.files.get(_key(target + ".md"))

    def locate(self, path: str) -> str | None:
        """The file at this vault path, or the folder with a trailing `/`."""
        folder = self.folders.get(_key(path))
        return self.files.get(_key(path)) or (folder and folder + "/")

    def by_suffix(self, target: str, source_rel: str) -> list[str]:
        """Files whose path ends with `/<target>`, best match first."""
        found = []
        for want in (_key(target), _key(target + ".md")):
            found += [r for r in self.by_name.get(want.rsplit("/", 1)[-1], []) if _key(r).endswith("/" + want)]
        home = posixpath.dirname(source_rel) + "/"
        return sorted(found, key=lambda r: (not r.startswith(home), len(r), r))


@dataclass
class LinkRow:
    kind: str  # converted, ambiguous, missing, unlinked or embed_unresolved
    source_rel: str
    line: int
    target: str


@dataclass
class LinkResult:
    text: str
    rows: list[LinkRow]


def _resolve(target: str, source_rel: str, index: PageIndex) -> tuple[str | None, bool, str]:
    """Return (rel of the file or `folder/`, whether several matched, target as a vault path)."""
    path = target.strip("/") if not target.startswith(("./", "../")) else target
    if target.startswith(("./", "../")):
        path = posixpath.normpath(posixpath.join(posixpath.dirname(source_rel), target))
    found = index.exact(path)
    if found:
        return found, False, path
    matches = index.by_suffix(path, source_rel) if path == target else []
    if matches:
        return matches[0], len(matches) > 1, path
    folder = index.folders.get(_key(path))
    return (folder + "/" if folder else None), False, path


def _file_label(path: str) -> str:
    return path.rstrip("/").rsplit("/", 1)[-1].removesuffix(".md")


def _balanced(label: str) -> str:
    """The label with its brackets escaped when they do not pair up, since those end a link early."""
    depth = 0
    for char in re.sub(r"\\.", "", label):
        depth += (char == "[") - (char == "]")
        if depth < 0:
            break
    return re.sub(r"(?<!\\)([\[\]])", r"\\\1", label) if depth else label


def convert_links(body: str, source_rel: str, index: PageIndex) -> LinkResult:
    rows: list[LinkRow] = []
    out, last = [], 0

    for m in _outside_code(WIKILINK, body):
        parts = re.split(r"\\?\|", m[2], maxsplit=1)
        target, _, heading = (" ".join(p.split()) for p in parts[0].partition("#"))
        alias = _balanced(parts[1].strip()) if len(parts) > 1 else ""
        line = _line(body, m.start())
        fragment = "#" + quote(heading, safe="") if heading else ""

        def row(kind: str) -> None:
            rows.append(LinkRow(kind, source_rel, line, target + ("#" + heading if heading else "")))

        found, several, path = _resolve(target, source_rel, index) if target else (None, False, "")
        if m[1]:
            caption = EMBED_SIZE.sub("", alias).strip()
            if found and not found.endswith("/"):
                text = f"![{caption}](/{quote(found)}{fragment})"
                row("converted")
            else:
                text = f"`{target or '#' + heading}`" + (f" ({caption})" if caption else "")
                row("embed_unresolved")
        elif not target:
            text = f"[{alias or _balanced(heading)}]({fragment})"
            row("converted")
        elif found:
            text = f"[{alias or _title_label(found, body, m.start(), index)}](/{quote(found)}{fragment})"
            row("converted")
        elif "/" in target and not path.startswith(".."):
            path = path if OTHER_FILE.search(path) else path.removesuffix(".md") + ".md"
            text = f"[{alias or _file_label(path)}](/{quote(path)}{fragment})"
            row("missing")
        else:
            text = alias or _file_label(target) + ("#" + heading if heading else "")
            row("unlinked")
        if several:
            row("ambiguous")
        out += [body[last:m.start()], text]
        last = m.end()

    return LinkResult("".join(out) + body[last:], rows)


def _title_label(rel: str, body: str, at: int, index: PageIndex) -> str:
    """The page's title, or its file name, safe inside a label at this place in the body."""
    label = index.titles.get(rel) or _file_label(rel)
    label = label.replace("[", "(").replace("]", ")")
    in_table = body[body.rfind("\n", 0, at) + 1:at].lstrip().startswith("|")
    return label.replace("|", r"\|") if in_table else label
