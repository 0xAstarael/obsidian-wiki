import yaml
from okf_frontmatter import convert_frontmatter, join, page_title, split


OLD = """title: Command Center hub
category: projects
tags: [hub]
summary: >-
  Personal monitoring hub: Python and SQLite.
  Live since 2026-10-06.
sources:
  - "claude-conversation: a849e225 (2026-10-05) hub spec"
  - "memory: project_command_center_hub.md"
created: 2026-10-06
updated: 2026-12-23
"""

def test_core_renames():
    r = convert_frontmatter(OLD, "projects/command-center/command-center.md")
    new = yaml.safe_load(r.text)
    assert r.changed and r.conflict is None and not r.fallback
    assert new["type"] == "Project" and "category" not in new
    assert new["description"].startswith("Personal monitoring hub: Python")
    assert new["description"].endswith("Live since 2026-10-06.")
    assert new["sources"][1] == {"resource": "memory: project_command_center_hub.md"}
    assert new["generated"] == {"by": "obsidian-wiki/0.1.0", "at": "2026-12-23T00:00:00Z"}
    assert "updated" not in new and str(new["created"]) == "2026-10-06"
    assert r.text.splitlines()[0] == "title: Command Center hub"      # order kept
    assert r.text.splitlines()[1] == "type: Project"                  # replaced in place

def test_idempotent():
    once = convert_frontmatter(OLD, "projects/x/x.md").text
    again = convert_frontmatter(once, "projects/x/x.md")
    assert again.text == once and not again.changed

def test_type_from_folder_not_from_category():
    assert "type: Concept" in convert_frontmatter("title: A\ncategory: concept\n", "concepts/a.md").text

def test_no_category_inserts_type_first():
    assert convert_frontmatter("date: 2026-12-01\nmode: weekday\n", "journal/2026-12-01.md").text.startswith("type: Journal\n")

def test_no_frontmatter_gets_a_type_block():
    assert convert_frontmatter(None, "skills/a.md").text == "type: Skill\n"

def test_updated_with_a_time_goes_to_utc():
    r = convert_frontmatter("title: A\nupdated: 2026-05-15T10:30:00-04:00\n", "concepts/a.md")
    assert yaml.safe_load(r.text)["generated"]["at"] == "2026-05-15T14:30:00Z"

def test_created_only():
    new = yaml.safe_load(convert_frontmatter("title: A\ncreated: 2026-05-01\n", "concepts/a.md").text)
    assert new["generated"]["at"] == "2026-05-01T00:00:00Z" and str(new["created"]) == "2026-05-01"

def test_no_dates_no_generated():
    assert "generated" not in convert_frontmatter("title: A\n", "concepts/a.md").text

def test_status_renamed_only_for_non_okf_values():
    assert "stage: shortlist" in convert_frontmatter("title: A\nstatus: shortlist\n", "projects/h/a.md").text
    assert "status: deprecated" in convert_frontmatter("title: A\nstatus: deprecated\n", "projects/h/a.md").text

def test_inline_sources_list():
    new = yaml.safe_load(convert_frontmatter("title: A\nsources: [papers/a.pdf, b]\n", "concepts/a.md").text)
    assert new["sources"] == [{"resource": "papers/a.pdf"}, {"resource": "b"}]

def test_multiline_source_falls_back_to_a_rewritten_block():
    fm = 'title: A\nsources:\n  - "first line\n    second line"\n'
    r = convert_frontmatter(fm, "concepts/a.md")
    assert yaml.safe_load(r.text)["sources"] == [{"resource": "first line second line"}] and r.conflict is None

def test_existing_source_mappings_are_kept():
    fm = "title: A\nsources:\n  - resource: https://x.test/a\n    title: A\n"
    assert not convert_frontmatter("type: Concept\n" + fm, "concepts/a.md").changed

def test_invalid_yaml_is_a_conflict_and_untouched():
    fm = "title: A\nsummary: bad: value: here\n"
    r = convert_frontmatter(fm, "concepts/a.md")
    assert r.conflict == "invalid YAML" and r.text == fm and not r.changed

def test_unknown_folder_is_a_conflict():
    assert convert_frontmatter("title: A\n", "misc/a.md").conflict == "no type rule for folder misc"

def test_block_scalar_summary_keeps_its_lines():
    fm = "title: A\nsummary: |\n  line one\n  line two\ntags: [x]\n"
    assert yaml.safe_load(convert_frontmatter(fm, "concepts/a.md").text)["description"] == "line one\nline two\n"

def test_crlf_and_bom_survive():
    original = "\ufeff---\r\ntitle: A\r\ncategory: concepts\r\n---\r\n\r\nBody\r\n"
    fm, body = split(original)
    out = join(convert_frontmatter(fm, "concepts/a.md").text, body, original)
    assert out == "\ufeff---\r\ntitle: A\r\ntype: Concept\r\n---\r\n\r\nBody\r\n"

def test_page_title():
    assert page_title('title: "Mac mini move"\ntags: []\n') == "Mac mini move"
    assert page_title("tags: []\n") is None

def test_conflicting_keys_leave_the_page_alone():
    for fm in ("type: Concept\ncategory: concepts\n", "generated: { by: x/1 }\nupdated: 2026-01-01\n",
               "summary: a\ndescription: b\n", "status: live\nstage: b\n"):
        r = convert_frontmatter(fm, "concepts/a.md")
        assert r.conflict and r.text == fm and not r.changed

def test_unreadable_date_is_a_conflict():
    r = convert_frontmatter("title: A\nupdated: last week\n", "concepts/a.md")
    assert r.conflict == "unreadable date in updated" and not r.changed

def test_split_and_join_round_trip():
    for text in ("---\ntitle: A\n---", "---\ntitle: A\n---\n", "no frontmatter\n", "", "---\nnever closed\n",
                 "---\n---\nbody", "\ufeff---\r\na: 1\r\n---\r\nx"):
        fm, body = split(text)
        assert join(fm, body, text) == text

def test_a_note_or_comment_after_the_date_is_kept_as_a_comment():
    r = convert_frontmatter("title: A\nupdated: 2026-12-10 (visited; passed)\n", "projects/h/a.md")
    assert r.text.endswith('generated: { by: "obsidian-wiki/0.1.0", at: "2026-12-10T00:00:00Z" }  # (visited; passed)\n')
    r = convert_frontmatter("title: A\nupdated: 2026-12-10  # third week home\n", "projects/h/a.md")
    assert r.text.endswith('at: "2026-12-10T00:00:00Z" }  # third week home\n')

def test_page_title_of_a_page_with_invalid_yaml():
    assert page_title('title: "Beta"\nsummary: bad: yaml: here\n') == "Beta"
    assert page_title("title: a: b\nsummary: x\n") is None

def test_mixed_line_endings_stay_on_their_lines():
    original = "---\ntitle: A\n---\none\r\ntwo\nthree\r\n"
    fm, body = split(original)
    assert join("type: X\n" + fm, body, original) == "---\ntype: X\ntitle: A\n---\none\r\ntwo\nthree\r\n"
