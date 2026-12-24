import json
import subprocess
import sys
from pathlib import Path

from check import all_links, check_vault, links_to


CLEAN = {
    ".okf-check.toml": 'frozen = ["drive/"]\nno_type = ["hot.md"]\n',
    "index.md": '---\nokf_version: "0.3"\ntitle: Wiki Index\ndescription: "x"\n---\n\n# Concepts\n\n* [Alpha](/concepts/a.md) - alpha\n',
    "log.md": "# Wiki Log\n\n## 2026-12-19\n- [2026-12-19] INGEST x=1\n",
    "hot.md": "---\ntitle: Hot Cache\n---\n\n## Recent Activity\n",
    "concepts/a.md": "---\ntype: Concept\ntitle: Alpha\n---\n\n[Beta](/concepts/b.md) [gone](/concepts/none.md) [rel](./b.md)\n",
    "concepts/b.md": "---\ntype: Concept\ntitle: Beta\nsources:\n  - resource: \"memory: x\"\n---\n",
    "drive/old.md": "---\ncategory: x\n---\n[[anything]]\n",
}

def codes(root):
    return sorted({f["code"] for f in check_vault(root).failures})

def test_clean_vault_passes_and_lists_the_missing_link(vault):
    res = check_vault(vault(CLEAN))
    assert res.failures == []
    assert [(m["path"], m["code"]) for m in res.missing_links] == [("concepts/a.md", "M001")]

def test_each_failure(vault):
    assert codes(vault({**CLEAN, "concepts/c.md": "---\ntype: Concept\n---\n[[concepts/a]]\n"})) == ["K001"]
    assert codes(vault({**CLEAN, "concepts/c.md": "---\ntitle: C\n---\n"})) == ["K002", "V-W120"]
    assert codes(vault({**CLEAN, "concepts/c.md": "---\ntype: Concept\nsummary: s\n---\n"})) == ["K003"]
    assert codes(vault({**CLEAN, "index.md": CLEAN["index.md"] + "- [[concepts/a]] — old\n"})) == ["K001", "K004"]
    assert codes(vault({**CLEAN, "log.md": "---\ntitle: Wiki Log\n---\n"})) == ["V-E006"]
    assert codes(vault({**CLEAN, "concepts/c.md": "---\ntype: Concept\nstatus: shortlist\n---\n"})) == ["V-W105"]
    assert codes(vault({**CLEAN, "concepts/c.md": "---\ntype: Concept\nsources:\n  - plain string\n---\n"})) == ["V-W106"]

def test_wikilinks_in_code_do_not_fail(vault):
    assert codes(vault({**CLEAN, "concepts/c.md": "---\ntype: Concept\n---\n`[[x]]`\n"})) == []

def test_links_to_and_all_links(vault):
    root = vault(CLEAN)
    assert links_to(root, "concepts/b.md") == [("concepts/a.md", 6), ("concepts/a.md", 6)]
    assert all_links(root) == [("concepts/a.md", 6, "concepts/b.md"), ("concepts/a.md", 6, "concepts/b.md"),
                               ("index.md", 9, "concepts/a.md")]

def test_cli_exit_codes(vault):
    script = Path(__file__).parents[2] / "scripts/okf/check.py"
    def run(root):
        return subprocess.run([sys.executable, str(script), str(root)], capture_output=True, text=True).returncode
    assert run(vault(CLEAN)) == 0
    assert run(vault({**CLEAN, "concepts/c.md": "---\ntitle: C\n---\n"})) == 1

def test_failure_lines_are_lines_of_the_file(vault):
    root = vault({**CLEAN, "concepts/c.md": "---\ntype: Concept\ntitle: \"[[x]]\"\nupdated: 2026-01-01\n---\n\n[[y]]\n"})
    assert [(f["code"], f["line"]) for f in check_vault(root).failures] == [("K001", 3), ("K003", 4), ("K001", 7)]

def test_links_and_missing_links_in_reserved_and_no_type_files(vault):
    root = vault({**CLEAN, "hot.md": "---\ntitle: Hot\n---\n\n[A](concepts/a.md#x%20y) [B](/gone/)\n",
                  "log.md": "# Wiki Log\n\n## 2026-12-19\n- [2026-12-19] [a](/concepts/) [e](https://x.test) [h](#top)\n"})
    assert links_to(root, "concepts/a.md") == [("hot.md", 5), ("index.md", 9)]
    assert ("log.md", 4, "concepts/") in all_links(root)
    assert ("hot.md", 5) in [(m["path"], m["line"]) for m in check_vault(root).missing_links]

def test_a_link_out_of_the_vault_is_not_followed(vault):
    root = vault({**CLEAN, "concepts/c.md": "---\ntype: Concept\n---\n[x](../../v1/index.md)\n"})
    assert check_vault(root).failures == []
    assert all(row[0] != "concepts/c.md" for row in all_links(root))

def test_cli_output(vault):
    script = Path(__file__).parents[2] / "scripts/okf/check.py"
    root = vault(CLEAN)
    def run(*args):
        return subprocess.run([sys.executable, str(script), *map(str, args)], capture_output=True, text=True)
    assert run(root).stdout == "0 failures, 1 links to missing pages\n"
    assert run(root, "--missing").stdout.startswith("concepts/a.md:6: M001 ")
    assert json.loads(run(root, "--json").stdout)["failures"] == []
    assert run(root, "--links").stdout.splitlines()[-1] == "index.md\t9\tconcepts/a.md"
    assert run(root, "--links-to", "/concepts/a.md").stdout == "index.md:9\n"
    assert run(root / "nowhere").returncode == 2

def test_a_vault_without_an_index_fails(vault):
    files = {k: v for k, v in CLEAN.items() if k != "index.md"}
    assert codes(vault(files)) == ["V-W125"]
