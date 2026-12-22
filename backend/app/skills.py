"""Agent Skills for the Patient assistant: folders of clinic know-how that the model loads only when it needs them.

A skill is skills/<name>/SKILL.md, which starts with YAML front matter (name, description), plus any extra files.
At startup only the front matter is read, to list the skills in the system prompt. The body comes back
from load_skill, and extra files from read_skill_file, which never leaves the skill's own folder.
"""
import logging
from functools import lru_cache
from pathlib import Path

import yaml

from . import config

log = logging.getLogger(__name__)

FILE_MAX_CHARS = 20_000
READABLE = {".md", ".txt", ".csv"}


class SkillError(Exception):
    """A request the loader refuses. The message is safe to show the model."""


def _split(text: str) -> tuple[dict, str]:
    """(front matter, body). Raises ValueError if there is no front matter."""
    text = text.lstrip("\ufeff")
    if not text.startswith("---"):
        raise ValueError("no front matter")
    _, front, body = text.split("---", 2)
    meta = yaml.safe_load(front)
    if not isinstance(meta, dict) or not meta.get("name") or not meta.get("description"):
        raise ValueError("front matter needs a name and a description")
    return meta, body.strip()


@lru_cache(maxsize=1)
def catalog() -> dict[str, dict]:
    """{name: {"name", "description", "dir"}} for every skill folder. Reads only the front matter's file once."""
    found: dict[str, dict] = {}
    root = Path(config.SKILLS_DIR)
    for md in sorted(root.glob("*/SKILL.md")) if root.is_dir() else []:
        try:
            meta, _ = _split(md.read_text(encoding="utf-8"))
        except (ValueError, yaml.YAMLError, OSError) as error:
            log.warning("Skipped skill %s: %s", md.parent.name, error)
            continue
        if meta["name"] != md.parent.name:
            log.warning("Skipped skill %s: its name is %s", md.parent.name, meta["name"])
            continue
        found[meta["name"]] = {"name": meta["name"], "description": " ".join(str(meta["description"]).split()),
                               "dir": md.parent}
    return found


def reload() -> None:
    catalog.cache_clear()


def prompt_list() -> str:
    """The 'Available skills' lines for the system prompt: names and descriptions only."""
    return "\n".join(f"- {s['name']}: {s['description']}" for s in catalog().values())


def _skill(name: str) -> dict:
    skill = catalog().get((name or "").strip())
    if not skill:
        raise SkillError(f"There is no skill called {name!r}. Available skills: {', '.join(catalog()) or 'none'}.")
    return skill


def load(name: str) -> str:
    """The instructions in SKILL.md, without the front matter."""
    _, body = _split((_skill(name)["dir"] / "SKILL.md").read_text(encoding="utf-8"))
    return body


def read_file(name: str, file: str) -> str:
    """One file from inside the skill's folder. Anything outside it is refused."""
    folder = _skill(name)["dir"].resolve()
    try:
        wanted = Path(file or "")
        target = (folder / wanted).resolve()
        inside = not wanted.is_absolute() and target.is_relative_to(folder)
    except (ValueError, OSError):  # a null byte, a bad name
        inside = False
    if not inside:
        raise SkillError("That file is not inside the skill's folder, so it can't be read.")
    if not target.is_file() or target.suffix.lower() not in READABLE:
        raise SkillError(f"The skill has no file called {file!r}.")
    return target.read_text(encoding="utf-8")[:FILE_MAX_CHARS]
