import json
import subprocess
import sys
from pathlib import Path

import pytest
from check import check_vault
from convert import convert_vault
from okf_config import VaultError


VAULT = {
    ".okf-check.toml": 'frozen = ["drive/", "projects/dnd/"]\nno_type = ["hot.md"]\n',
    "index.md": "---\ntitle: Wiki Index\n---\n\n# Wiki Index\n\n## Concepts\n\n- [[concepts/a]] — alpha\n",
    "log.md": "---\ntitle: Wiki Log\n---\n\n# Wiki Log\n\n- [2026-12-19] INGEST x=1: [[concepts/a]]\n",
    "hot.md": "---\ntitle: Hot Cache\nupdated: 2026-12-22T16:17:11Z\n---\n\n## Recent Activity\n\n- [2026-12-22T16:17:11Z] X: [[concepts/a]]\n",
    "concepts/a.md": "---\ntitle: Alpha\ncategory: concepts\nsummary: A thing.\nupdated: 2026-12-01\n---\n\nSee [[projects/dnd/npc]] and [[concepts/b]].\n",
    "concepts/b.md": "---\ntitle: Beta\nsummary: bad: yaml: here\n---\n\n[[concepts/a]]\n",
    "projects/dnd/npc.md": "---\ntitle: NPC\ncategory: npcs\ntype: inn / tavern\n---\n\n[[../other]]\n",
    "drive/A B.md": "---\ntitle: A B\n---\n[[x]]\n",
    ".obsidian/notes.md": "[[concepts/a]]\n",
}

def test_whole_vault(vault):
    root = vault(VAULT)
    frozen_before = (root / "projects/dnd/npc.md").read_text()
    rep = convert_vault(root)
    a = (root / "concepts/a.md").read_text()
    assert "type: Concept" in a and "description: A thing." in a
    assert "See [NPC](/projects/dnd/npc.md) and [Beta](/concepts/b.md)." in a
    assert (root / "projects/dnd/npc.md").read_text() == frozen_before
    assert (root / "drive/A B.md").read_text().endswith("[[x]]\n")
    assert (root / ".obsidian/notes.md").read_text() == "[[concepts/a]]\n"
    hot = (root / "hot.md").read_text()
    assert "updated: 2026-12-22T16:17:11Z" in hot and "type:" not in hot and "[Alpha](/concepts/a.md)" in hot
    b = (root / "concepts/b.md").read_text()
    assert "summary: bad: yaml: here" in b and "[Alpha](/concepts/a.md)" in b
    assert [c["path"] for c in rep["conflicts"]] == ["concepts/b.md"]
    assert not (root / "log.md").read_text().startswith("---")
    assert rep["pages_changed"] == 5

def test_second_run_changes_nothing(vault):
    root = vault(VAULT)
    convert_vault(root)
    before = {p: p.read_bytes() for p in root.rglob("*.md")}
    assert convert_vault(root)["pages_changed"] == 0
    assert before == {p: p.read_bytes() for p in root.rglob("*.md")}

def test_dry_run_and_only(vault):
    root = vault(VAULT)
    assert convert_vault(root, dry_run=True)["pages_changed"] == 5
    assert "category: concepts" in (root / "concepts/a.md").read_text()
    assert convert_vault(root, only=["concepts/b.md"])["pages_changed"] == 1
    assert "category: concepts" in (root / "concepts/a.md").read_text()

def test_report_rows_name_the_line_in_the_file(vault):
    root = vault({"concepts/a.md": "---\ntitle: A\n---\n\n[[nowhere]] ![[p.png]]\n[[entities/gone]]\n"})
    rep = convert_vault(root)
    assert rep["unlinked"] == [{"path": "concepts/a.md", "line": 5, "detail": "nowhere"}]
    assert rep["embeds_unresolved"] == [{"path": "concepts/a.md", "line": 5, "detail": "p.png"}]
    assert rep["missing"] == [{"path": "concepts/a.md", "line": 6, "detail": "entities/gone"}]

def test_crlf_file_keeps_its_line_endings_on_disk(vault):
    root = vault({"concepts/a.md": "---\r\ntitle: A\r\n---\r\n\r\nBody\r\n"})
    convert_vault(root)
    assert (root / "concepts/a.md").read_bytes() == b"---\r\ntype: Concept\r\ntitle: A\r\n---\r\n\r\nBody\r\n"

def test_nothing_is_written_when_a_page_cannot_be_read(vault):
    root = vault({"concepts/a.md": "---\ntitle: A\n---\n"})
    (root / "concepts/b.md").write_bytes(b"\xff\xfe")
    with pytest.raises(VaultError, match="concepts/b.md"):
        convert_vault(root)
    assert (root / "concepts/a.md").read_text() == "---\ntitle: A\n---\n"

def test_cli(vault, tmp_path):
    script = Path(__file__).parents[2] / "scripts/okf/convert.py"
    report = tmp_path / "r.json"
    def run(*args):
        return subprocess.run([sys.executable, str(script), *map(str, args)], capture_output=True, text=True)
    done = run(vault(VAULT), "--report", report)
    assert done.returncode == 0 and "pages_changed 5\n" in done.stdout and "conflicts 1\n" in done.stdout
    assert json.loads(report.read_text())["pages_changed"] == 5
    assert run(tmp_path / "nowhere").returncode == 2


def test_converted_vault_passes_the_check_except_for_the_broken_page(vault):
    root = vault(VAULT)
    convert_vault(root)
    assert sorted({(f["code"], f["path"]) for f in check_vault(root).failures}) == [
        ("K002", "concepts/b.md"), ("V-E002", "concepts/b.md")]

def test_a_block_that_only_looks_like_frontmatter_is_a_conflict(vault):
    for text in ("--- \ntitle: Z\n---\nBody\n", "---\ntitle: Z\n--- \nBody\n", "\n---\ntitle: Z\n---\nBody\n"):
        root = vault({"index.md": '---\nokf_version: "0.3"\n---\n', "concepts/z.md": text})
        assert [c["detail"] for c in convert_vault(root)["conflicts"]] == ["malformed frontmatter"]
        assert (root / "concepts/z.md").read_text() == text
        assert "K002" in {f["code"] for f in check_vault(root).failures}

def test_an_unreadable_file_is_named_and_exits_2(vault):
    scripts = Path(__file__).parents[2] / "scripts/okf"
    root = vault({**VAULT, "drive/bad.md": "x"})
    (root / "drive/bad.md").write_bytes(b"\xff\xfe")
    assert convert_vault(root)["pages_changed"] == 5      # frozen, so the converter does not need it
    run = subprocess.run([sys.executable, str(scripts / "check.py"), str(root)], capture_output=True, text=True)
    assert run.returncode == 2 and "drive/bad.md" in run.stderr and "Traceback" not in run.stderr
    (root / "drive/bad.md").unlink()
    (root / "concepts/dangling.md").symlink_to(root / "nowhere.md")
    run = subprocess.run([sys.executable, str(scripts / "check.py"), str(root)], capture_output=True, text=True)
    assert run.returncode == 2 and "concepts/dangling.md" in run.stderr
    (root / "concepts/b.md").write_bytes(b"\xff")
    run = subprocess.run([sys.executable, str(scripts / "convert.py"), str(root)], capture_output=True, text=True)
    assert run.returncode == 2 and "concepts/b.md" in run.stderr and "Traceback" not in run.stderr
