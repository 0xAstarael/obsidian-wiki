# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Which vault files the OKF tools touch, read from `.okf-check.toml` in the vault root.

Every path here and in the other modules is `rel`: vault-relative, POSIX, no leading slash.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

CONFIG_NAME = ".okf-check.toml"
RESERVED = {"index.md", "log.md"}
TYPE_BY_FOLDER = {
    "concepts": "Concept",
    "entities": "Entity",
    "skills": "Skill",
    "references": "Reference",
    "synthesis": "Synthesis",
    "projects": "Project",
    "journal": "Journal",
}


def _matches(entries: tuple[str, ...], rel: str) -> bool:
    return any(rel.startswith(e) if e.endswith("/") else rel == e for e in entries)


class VaultError(Exception):
    """The vault holds a file that the tools cannot read."""


@dataclass(frozen=True)
class Config:
    frozen: tuple[str, ...] = ()
    no_type: tuple[str, ...] = ()

    def is_frozen(self, rel: str) -> bool:
        """True for a `frozen` entry, and for a dot-path, which OKF leaves out of the bundle."""
        return any(part.startswith(".") for part in rel.split("/")) or _matches(self.frozen, rel)

    def is_no_type(self, rel: str) -> bool:
        return _matches(self.no_type, rel)


def load_config(vault: Path) -> Config:
    path = vault / CONFIG_NAME
    if not path.is_file():
        return Config()
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return Config(tuple(data.get("frozen", ())), tuple(data.get("no_type", ())))


def read_page(vault: Path, rel: str) -> str:
    """The file's text with its line endings as they are."""
    try:
        with open(vault / rel, encoding="utf-8", newline="") as f:
            return f.read()
    except (OSError, UnicodeDecodeError) as exc:
        raise VaultError(f"cannot read {rel}: {exc}") from None


def live_pages(vault: Path, cfg: Config) -> list[str]:
    """Every `.md` file that is not frozen, sorted."""
    rels = (p.relative_to(vault).as_posix() for p in vault.rglob("*.md") if p.is_file())
    return sorted(rel for rel in rels if not cfg.is_frozen(rel))
