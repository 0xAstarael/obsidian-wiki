from okf_config import load_config
from okf_links import PageIndex, convert_links, find_wikilinks, markdown_links


FILES = {
    "projects/cc/app.md": "---\ntitle: Command Center app\n---\n",
    "projects/cc/mac-mini-move.md": "---\ntags: []\n---\n",
    "projects/ff/league.md": "---\ntitle: League\n---\n",
    "projects/dnd/npcs/toran.md": "---\ntitle: Toran Durn\n---\n",
    "projects/dnd/img/map (old).png": "x",
    "entities/friends.md": "---\ntitle: Friends\n---\n",
    "drive/fote/Armor items.md": "---\ntitle: Armor items\n---\n",
    "journal/2026-07-07.md": "---\ndate: 2026-07-07\n---\n",
    "projects/raid/weeks/2026-07-07.md": "---\ntitle: Week\n---\n",
}

def conv(vault, body, src="projects/cc/cc.md"):
    root = vault(FILES)
    return convert_links(body, src, PageIndex.build(root, load_config(root)))

def test_full_path_uses_the_title(vault):
    assert conv(vault, "See [[projects/cc/app]].").text == "See [Command Center app](/projects/cc/app.md)."

def test_no_title_uses_the_file_name(vault):
    assert conv(vault, "[[projects/cc/mac-mini-move]]").text == "[mac-mini-move](/projects/cc/mac-mini-move.md)"

def test_alias_and_heading(vault):
    assert conv(vault, "[[projects/cc/app#Device checks|the checks]]").text == "[the checks](/projects/cc/app.md#Device%20checks)"

def test_escaped_pipe_in_a_table(vault):
    assert conv(vault, r"| [[entities/friends\|Friends]] | x |").text == "| [Friends](/entities/friends.md) | x |"

def test_same_page_heading(vault):
    assert conv(vault, "[[#Open items]]").text == "[Open items](#Open%20items)"

def test_relative_and_suffix(vault):
    assert conv(vault, "[[../ff/league]]").text == "[League](/projects/ff/league.md)"
    assert conv(vault, "[[npcs/toran]]", src="projects/dnd/sessions/1.md").text == "[Toran Durn](/projects/dnd/npcs/toran.md)"

def test_ambiguous_prefers_the_source_folder(vault):
    r = conv(vault, "[[2026-07-07]]", src="projects/raid/raid.md")
    assert r.text == "[Week](/projects/raid/weeks/2026-07-07.md)"
    assert [x.kind for x in r.rows] == ["converted", "ambiguous"]

def test_spaces_and_parentheses_are_encoded(vault):
    assert conv(vault, "[[drive/fote/Armor items]]").text == "[Armor items](/drive/fote/Armor%20items.md)"
    assert conv(vault, "![[map (old).png|400]]").text == "![](/projects/dnd/img/map%20%28old%29.png)"

def test_folder_target(vault):
    assert conv(vault, "[[projects/cc]]").text == "[cc](/projects/cc/)"

def test_missing_page(vault):
    r = conv(vault, "[[entities/acme]] and [[nowhere]]")
    assert r.text == "[acme](/entities/acme.md) and nowhere"
    assert [x.kind for x in r.rows] == ["missing", "unlinked"]

def test_unresolved_embed(vault):
    r = conv(vault, "![[portrait.png|400]]")
    assert r.text == "`portrait.png`" and r.rows[0].kind == "embed_unresolved"

def test_code_is_left_alone(vault):
    body = "Use `[[x]]` here.\n\n```bash\nif [[ -n \"$A\" ]]; then\n```\n"
    r = conv(vault, body)
    assert r.text == body and r.rows == [] and find_wikilinks(body) == []

def test_markdown_links_lists_targets_outside_code(vault):
    assert markdown_links("[a](/x.md) `[b](/y.md)`\n[c](https://e.test)") == [(1, "/x.md"), (2, "https://e.test")]

def test_alias_wrapped_over_two_lines(vault):
    body = "See [[projects/cc/app|the\n  app]] now.\n\nNot [[a\n\nb]].\n"
    assert conv(vault, body).text == "See [the\n  app](/projects/cc/app.md) now.\n\nNot [[a\n\nb]].\n"
    assert find_wikilinks(body) == [(1, "[[projects/cc/app|the\n  app]]")]

def test_code_in_an_alias_is_converted(vault):
    assert conv(vault, "[[projects/cc/app|`App`]]").text == "[`App`](/projects/cc/app.md)"

def test_a_code_span_may_wrap_but_not_cross_list_items(vault):
    body = "a `code\n[[x]] end` b\n\n- stray ` tick\n- [[projects/cc/app]] and ` tick\n"
    assert conv(vault, body).text == body.replace("[[projects/cc/app]]", "[Command Center app](/projects/cc/app.md)")

def test_fences_close_only_on_the_same_marker(vault):
    body = "````md\n```\n[[x]]\n```\n````\n~~~\n[[x]]\n```\n~~~\n[[projects/cc/app]]\n"
    assert conv(vault, body).text == body.replace("[[projects/cc/app]]", "[Command Center app](/projects/cc/app.md)")

def test_unresolved_relative_target_is_named_from_the_root(vault):
    r = conv(vault, "[[../ff/gone]]")
    assert r.text == "[gone](/projects/ff/gone.md)" and [x.kind for x in r.rows] == ["missing"]

def test_a_title_with_brackets_or_a_pipe_does_not_break_the_link(vault):
    root = vault({"concepts/a.md": '---\ntitle: "A [b] | c"\n---\n'})
    out = convert_links("| [[concepts/a]] |", "concepts/x.md", PageIndex.build(root, load_config(root))).text
    assert out == r"| [A (b) \| c](/concepts/a.md) |"

def test_row_carries_line_and_target(vault):
    r = conv(vault, "\n\n[[nowhere]]").rows[0]
    assert (r.kind, r.source_rel, r.line, r.target) == ("unlinked", "projects/cc/cc.md", 3, "nowhere")

def test_markdown_link_target_shapes(vault):
    body = '[a](</a b.md> "t") [b](/x_(y).md) ![](/i.png)\n[two\nlines](/z.md)'
    assert [t for _, t in markdown_links(body)] == ["/a b.md", "/x_(y).md", "/i.png", "/z.md"]

def test_a_lone_carriage_return_does_not_shift_code_ranges(vault):
    body = "a\rb\n\n`[[x]]` [[projects/cc/app]]\n"
    assert conv(vault, body).text == "a\rb\n\n`[[x]]` [Command Center app](/projects/cc/app.md)\n"

def test_an_unclosed_fence_ends_with_its_quote_or_list_item():
    assert find_wikilinks("> ```\n> [[x]]\n\nafter [[a]]\n") == [(4, "[[a]]")]
    assert find_wikilinks("- ```\n  [[x]]\n\n  [[y]]\n- next [[a]]\n") == [(5, "[[a]]")]
    assert find_wikilinks("- ```\n  [[x]]\n  ```\n  then [[a]]\n") == [(4, "[[a]]")]
    assert find_wikilinks("> ```\n> [[x]]\n```\n[[y]]\n```\n[[a]]\n") == [(6, "[[a]]")]

def test_an_escaped_backtick_does_not_open_a_code_span():
    assert find_wikilinks("a \\` tick [[a]] and \\` more\n") == [(1, "[[a]]")]
    assert find_wikilinks("`C:\\` [[a]] `[[x]]`\n") == [(1, "[[a]]")]

def test_embed_keeps_a_caption_and_drops_a_size(vault):
    assert conv(vault, "![[map (old).png|The map]]").text == "![The map](/projects/dnd/img/map%20%28old%29.png)"
    assert conv(vault, "![[map (old).png|400x300]]").text == "![](/projects/dnd/img/map%20%28old%29.png)"
    assert conv(vault, "![[gone.png|The map]]").text == "`gone.png` (The map)"
    assert conv(vault, "![[#Part]]").text == "`#Part`"

def test_alias_wrapped_over_three_lines(vault):
    assert conv(vault, "[[projects/cc/app|a\nb\nc]]").text == "[a\nb\nc](/projects/cc/app.md)"
    assert find_wikilinks("- stray [[ here\n- and ]] there\n") == []

def test_unbalanced_brackets_in_an_alias_are_escaped(vault):
    assert conv(vault, "[[projects/cc/app|x ] y]]").text == r"[x \] y](/projects/cc/app.md)"
    assert conv(vault, "[[projects/cc/app|x [y] z]]").text == "[x [y] z](/projects/cc/app.md)"

def test_missing_file_that_is_not_a_page_gets_no_md(vault):
    assert conv(vault, "[[foo/bar.png]]").text == "[bar.png](/foo/bar.png)"
    assert conv(vault, "[[foo/v0.2]]").text == "[v0.2](/foo/v0.2.md)"

def test_unlinked_name_keeps_its_heading(vault):
    r = conv(vault, "[[nowhere#Hist]]")
    assert r.text == "nowhere#Hist" and r.rows[0].target == "nowhere#Hist"

def test_markdown_links_sees_raw_spaces_and_single_quoted_titles():
    assert markdown_links("[x](/no such.md) [y](/nope.md 'T') [z](/a b.md#c d)") == [
        (1, "/no such.md"), (1, "/nope.md"), (1, "/a b.md#c d")]
    assert markdown_links("f[0](see the notes)") == []
