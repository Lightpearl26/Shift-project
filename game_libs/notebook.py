# -*- coding: utf-8 -*-

"""
game_libs.notebook
___________________________________________________________________________________________________
Description:
    The story objects that Kael has found, kept from one game to the next on their computer. Those
    of a level are kept once it is finished.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from os import getpid, replace
from pathlib import Path
import json

# import game_libs
from . import logger
from .assets_registry import AssetsRegistry
from .config import LEVELS_FOLDER
from .ecs_core.ai.components import decode_ai_script_dict, parse_ai_script
from .reading import Mark, mark, walk

FILE: Path = Path("cache/notebook.json")        # of the player
Note = tuple[str, str, str]     # level, title, text
Entry = tuple[str | Mark, str | Mark, bool]     # title, text (their signs for Sora), kept for good


class Notebook:
    """
    Notebook object

    Attributes:
        - notes (list[Note]): What is kept, in the order it was found.
    """

    def __init__(self, path: Path | None = None) -> None:
        """path: its file; None: nothing is written."""
        self._path: Path | None = path
        self._whole: bool = True                # the file could be read
        self.notes: list[Note] = self._read()

    def _read(self) -> list[Note]:
        self._whole = True
        if self._path is None:
            return getattr(self, "notes", [])
        try:
            data = json.loads(self._path.read_text("utf-8"))
            return [(str(one["level"]), str(one["title"]), str(one["text"])) for one in data["notes"]]
        except FileNotFoundError:
            return []
        except (OSError, ValueError, KeyError, TypeError) as e:
            logger.error(f"[Notebook] {self._path} not read: {type(e).__name__}: {e}")
            self._whole = False
            return []

    def keep(self, level: str, found: list[tuple[str, str]]) -> None:
        """Keep what was found in a level; found twice, an object is there once, with its last text."""
        self.notes = self._read()               # another game may have written since
        if not found:
            return
        notes = {(where, title): text for where, title, text in self.notes}
        notes.update({(level, title): text for title, text in found})
        self.notes = [(where, title, text) for (where, title), text in notes.items()]
        if self._path is None:
            return
        content = {"version": 1, "notes": [dict(zip(("level", "title", "text"), note)) for note in self.notes]}
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            if not self._whole:                 # damaged: put aside, never lost
                replace(self._path, self._path.with_suffix(".damaged.json"))
            beside = self._path.with_name(f"{self._path.name}.{getpid()}.tmp")
            beside.write_text(json.dumps(content, indent=2, ensure_ascii=False), "utf-8")
            replace(beside, self._path)
        except OSError as e:
            logger.error(f"[Notebook] {self._path} not written: {e}")

    def entries(self, level: str, found: list[tuple[str, str]]) -> list[Entry]:
        """What is kept, then what has just been found in a level."""
        kept = {(where, title) for where, title, _ in self.notes}
        new = {title: text for title, text in found if (level, title) not in kept}
        return [(title, text, True) for _, title, text in self.notes] + [(*one, False) for one in new.items()]

    def missing(self, level: str = "", found: list[tuple[str, str]] = ()) -> int:
        """How many objects of the game are not found yet; found: those of a level being played."""
        have = {(where, title) for where, title, _ in self.notes} | {(level, title) for title, _ in found}
        return len(everywhere() - have)


def veiled(entries: list[Entry]) -> list[Entry]:
    """The same as Sora sees them."""
    return [(mark(title), mark(text), kept) for title, text, kept in entries]


def everywhere() -> set[tuple[str, str]]:
    """(level, title) of every story object of the game."""
    return {(path.stem, title) for path in sorted(Path(LEVELS_FOLDER).glob("*.json")) for title in titles(path.stem)}


def titles(level: str) -> list[str]:
    """The story objects of a level, from its file. A damaged file has none."""
    found = []
    try:
        entities = AssetsRegistry._read("level", level)["entities"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    for entity in entities:
        try:
            base = AssetsRegistry._read("blueprint", entity["name"]).get("overrides", {}).get("AI", {})
            own = entity.get("overrides", {}).get("AI", {})
            script = own.get("script", base.get("script"))
            text = AssetsRegistry._read("ai_script", script) if script else ""
            if "collect" in text:
                pages = decode_ai_script_dict(parse_ai_script(text), {**base.get("args", {}), **own.get("args", {})})
                found += [str(one.kargs["title"]) for page in pages for one in walk(page.commands)
                          if one.cmd == "collect" and one.kargs.get("title")]
        except Exception as e:                  # whatever a damaged script causes
            logger.warning(f"[Notebook] {level}: {type(e).__name__}: {e}")
    return found
