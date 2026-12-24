"""The skills and repo documents describe OKF v0.3 and carry no text of the old page format."""

import filecmp
import re
from pathlib import Path

import pytest

from check import check_vault

ROOT = Path(__file__).parents[2]
WIKILINK = re.compile(r"\[\[[^\s\]]")  # `[[page`, not bash's `[[ -n`
OLD_KEY = re.compile(r"^(category|summary|updated):", re.M)
# One sentence each may name wikilinks, to say they are not links. Only this exact text is allowed.
NAMED = "[[wikilinks]]"
ALLOWED_WIKILINKS = {"skills/llm-wiki/SKILL.md": 1, "skills/wiki-lint/SKILL.md": 1}

DOCUMENTS = [
    "AGENTS.md",
    "README.md",
    "SETUP.md",
    ".env.example",
    ".agent/rules/obsidian-wiki.md",
    ".agent/workflows/obsidian-wiki.md",
    ".cursor/rules/obsidian-wiki.mdc",
    ".kiro/steering/obsidian-wiki.md",
    ".windsurf/rules/obsidian-wiki.md",
    ".github/copilot-instructions.md",
]
FORMAT_FILES = [
    str(p.relative_to(ROOT))
    for pattern in ("skills/*/SKILL.md", "skills/*/references/*.md")
    for p in sorted(ROOT.glob(pattern))
] + DOCUMENTS

WRITERS = [
    "wiki-ingest",
    "data-ingest",
    "ingest-url",
    "wiki-capture",
    "wiki-update",
    "wiki-research",
    "wiki-synthesize",
    "claude-history-ingest",
    "codex-history-ingest",
    "copilot-history-ingest",
    "hermes-history-ingest",
    "openclaw-history-ingest",
]


def fenced(text):
    """The text inside ``` fences, joined. A hot.md template is left out, since hot.md keeps `updated`."""
    blocks = re.findall(r"```[^\n]*\n(.*?)```", text, re.S)
    return "\n".join(b for b in blocks if "title: Hot Cache" not in b)


@pytest.mark.parametrize("path", FORMAT_FILES)
def test_no_old_format(path):
    text = (ROOT / path).read_text()
    assert "OBSIDIAN_LINK_FORMAT" not in text
    named = text.count(NAMED)
    assert named <= ALLOWED_WIKILINKS.get(path, 0)
    assert len(WIKILINK.findall(text)) == named
    assert not OLD_KEY.search(fenced(text)), OLD_KEY.search(fenced(text))


def test_skills_copy_is_identical():
    def differences(cmp):
        found = [*cmp.left_only, *cmp.right_only, *cmp.diff_files, *cmp.funny_files]
        for sub in cmp.subdirs.values():
            found += differences(sub)
        return found

    assert differences(filecmp.dircmp(ROOT / "skills", ROOT / ".skills")) == []


@pytest.mark.parametrize("name", ["plugin.json", "marketplace.json"])
def test_version(name):
    assert '"version": "0.2.1"' in (ROOT / ".claude-plugin" / name).read_text()


@pytest.mark.parametrize("skill", WRITERS)
def test_every_writer_points_at_the_definition(skill):
    text = (ROOT / "skills" / skill / "SKILL.md").read_text()
    assert "llm-wiki" in text
    assert "Check before you finish" in text


def templates(skill):
    """The frontmatter templates and special files a skill shows, found by a line each one holds."""
    blocks = re.findall(r"```[^\n]*\n(.*?)```", (ROOT / "skills" / skill / "SKILL.md").read_text(), re.S)
    return lambda marker: next(b for b in blocks if marker in b)


def test_the_format_definition_passes_its_own_checker(vault):
    find = templates("llm-wiki")
    result = check_vault(vault({
        "concepts/page-title.md": find("title: Page Title"),
        "projects/my-project/my-project.md": find("title: My Project"),
        "index.md": find("title: Wiki Index"),
        "log.md": find("# Wiki Log"),
        "hot.md": find("title: Hot Cache"),
        ".okf-check.toml": 'no_type = ["hot.md"]\n',
    }))
    assert result.failures == []


def test_a_new_vault_passes_the_checker(vault):
    find = templates("wiki-setup")
    fill = lambda text: text.replace("YYYY-MM-DD", "2024-03-15").replace("TIMESTAMP", "2024-03-15T10:30:00Z")
    result = check_vault(vault({
        "index.md": fill(find("title: Wiki Index")),
        "log.md": fill(find("# Wiki Log")),
        "hot.md": fill(find("title: Hot Cache")),
        ".okf-check.toml": find("frozen ="),
    }))
    assert result.failures == []


def test_the_insights_page_passes_the_checker(vault):
    page = templates("wiki-status")("title: Wiki Insights")
    page = page.replace("YYYY-MM-DD", "2024-03-15").replace("TIMESTAMP", "2024-03-15T10:30:00Z")
    index = templates("llm-wiki")("title: Wiki Index")
    result = check_vault(vault({"index.md": index, "_insights.md": page.replace("<agent>/<model id>", "claude-code/x")}))
    assert result.failures == []
