from okf_config import TYPE_BY_FOLDER, load_config


def test_folder_and_file_entries(vault):
    root = vault({".okf-check.toml": 'frozen = ["drive/", "projects/mail/mail-triage.md"]\nno_type = ["hot.md"]\n'})
    cfg = load_config(root)
    assert cfg.is_frozen("drive/fote/A B.md")
    assert cfg.is_frozen("projects/mail/mail-triage.md")
    assert not cfg.is_frozen("projects/mail/other.md")
    assert not cfg.is_frozen("drive.md")
    assert cfg.is_no_type("hot.md") and not cfg.is_frozen("hot.md")

def test_missing_file_means_empty_lists(vault):
    cfg = load_config(vault({}))
    assert not cfg.is_frozen("drive/x.md") and not cfg.is_no_type("hot.md")

def test_type_by_folder():
    assert TYPE_BY_FOLDER == {"concepts": "Concept", "entities": "Entity", "skills": "Skill",
        "references": "Reference", "synthesis": "Synthesis", "projects": "Project", "journal": "Journal"}

def test_dot_paths_are_frozen(vault):
    cfg = load_config(vault({}))
    assert cfg.is_frozen(".obsidian/notes.md") and cfg.is_frozen("projects/.x/a.md")
