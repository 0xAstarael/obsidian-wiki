from okf_config import load_config
from okf_links import PageIndex
from okf_special import INDEX_ENTRY, convert_index, convert_log


def test_index(vault):
    root = vault({"concepts/a.md": "---\ntitle: Alpha\n---\n", "projects/p/p.md": "---\ntitle: Proj\n---\n"})
    text = ("---\ntitle: Wiki Index\n---\n\n# Wiki Index\n\n*This index is automatically maintained. Last updated: 2026-12-19*\n\n"
            "## Concepts\n\n- [[concepts/a]] — first thing ( #x)\n\n## Projects\n\n- [[projects/p/p|The project]]: see [[concepts/a]]\n")
    out = convert_index(text, PageIndex.build(root, load_config(root))).text
    assert out.startswith('---\nokf_version: "0.3"\ntitle: Wiki Index\ndescription: "The pages of this wiki, by section.')
    assert "# Concepts\n\n* [Alpha](/concepts/a.md) - first thing ( #x)\n" in out
    assert "# Projects\n\n* [The project](/projects/p/p.md) - see [Alpha](/concepts/a.md)\n" in out
    assert "## " not in out and "[[" not in out and "automatically maintained" not in out
    assert convert_index(out, PageIndex.build(root, load_config(root))).text == out

def test_log(vault):
    root = vault({"projects/p/p.md": "---\ntitle: Proj\n---\n"})
    text = ("---\ntitle: Wiki Log\n---\n\n# Wiki Log\n\n"
            "- [2026-12-09T01:00:30Z] CLAUDE_HISTORY_INGEST a=1: early\n"
            "- [2026-12-19] INGEST b=2: see [[projects/p/p]]\n\n"
            "- [2026-12-09T04:52:40Z] CLAUDE_HISTORY_INGEST a=1: late\n  continued line\n")
    out = convert_log(text, PageIndex.build(root, load_config(root))).text
    assert out == ("# Wiki Log\n\n## 2026-12-19\n- [2026-12-19] INGEST b=2: see [Proj](/projects/p/p.md)\n\n"
                   "## 2026-12-09\n- [2026-12-09T04:52:40Z] CLAUDE_HISTORY_INGEST a=1: late\n  continued line\n"
                   "- [2026-12-09T01:00:30Z] CLAUDE_HISTORY_INGEST a=1: early\n")
    assert convert_log(out, PageIndex.build(root, load_config(root))).text == out

def build(vault, files=None):
    root = vault(files or {"concepts/a.md": "---\ntitle: Alpha\n---\n"})
    return PageIndex.build(root, load_config(root))

def test_index_entry_added_in_the_old_shape_after_the_conversion(vault):
    index = build(vault)
    done = convert_index("---\ntitle: Wiki Index\n---\n\n# Wiki Index\n\n## Concepts\n\n- [[concepts/a]]\n", index).text
    assert done.endswith("# Concepts\n\n* [Alpha](/concepts/a.md)\n")
    again = convert_index(done + "- [[concepts/a|New]] – text\n", index)
    assert again.text == done + "* [New](/concepts/a.md) - text\n"
    assert [(r.kind, r.line) for r in again.rows] == [("converted", 10)]

def test_index_separators(vault):
    index = build(vault)
    for sep in (" — ", " – ", " - ", ": "):
        assert convert_index(f"- [[concepts/a]]{sep}b — c\n", index).text.endswith("\n* [Alpha](/concepts/a.md) - b — c\n")

def test_index_entry_pattern():
    assert INDEX_ENTRY.match("* [A](/a.md) - x") and INDEX_ENTRY.match("* [A](/a.md)")
    assert not INDEX_ENTRY.match("- [A](/a.md) - x") and not INDEX_ENTRY.match("* [A](/a.md) — x")

def test_log_keeps_loose_text_and_inner_blank_lines(vault):
    text = "# Wiki Log\n\nA note.\n\n- [2026-12-19] one\n\n  second paragraph\n\n- [2026-12-19] two\n"
    out = convert_log(text, build(vault)).text
    assert out == "# Wiki Log\n\nA note.\n\n## 2026-12-19\n- [2026-12-19] one\n\n  second paragraph\n- [2026-12-19] two\n"
    assert convert_log(out, build(vault)).text == out

def test_log_rows_carry_the_line_of_the_file(vault):
    r = convert_log("---\ntitle: Wiki Log\n---\n\n# Wiki Log\n\n- [2026-12-19] [[gone]]\n", build(vault)).rows
    assert [(x.kind, x.line) for x in r] == [("unlinked", 7)]

def test_log_star_entries_and_dated_lines_in_a_fence(vault):
    text = "# Wiki Log\n\n- [2026-01-01] a\n  ```\n- [2020-01-01] sample\n  ```\n* [2026-01-05] b\n"
    out = convert_log(text, build(vault)).text
    assert out == ("# Wiki Log\n\n## 2026-01-05\n* [2026-01-05] b\n\n"
                   "## 2026-01-01\n- [2026-01-01] a\n  ```\n- [2020-01-01] sample\n  ```\n")
    assert convert_log(out, build(vault)).text == out

def test_an_unclosed_fence_in_the_log_does_not_swallow_later_entries(vault):
    text = "# Wiki Log\n\n- [2026-01-02] a\n  ```\n  code\n- [2026-01-01] b\n"
    assert "## 2026-01-01\n- [2026-01-01] b\n" in convert_log(text, build(vault)).text
