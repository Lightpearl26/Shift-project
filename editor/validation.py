# -*- coding: utf-8 -*-

"""
editor.validation
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Problems of the level being edited: what would prevent the game from running it, and what is
    probably a mistake.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from dataclasses import dataclass
from os.path import basename
from pathlib import PurePath
from typing import Iterable

# import game_libs
from game_libs import config
from game_libs.ecs_core.ai.components import decode_ai_script_dict, parse_ai_script

# import editor
from .model import Document, EditorModel, tile_size
from .storage import StorageError

Point = tuple[float, float]


@dataclass(frozen=True)
class Problem:
    """Something wrong in the level."""
    blocking: bool                      # the game could not run the level
    message: str
    position: Point | None = None       # point of the level to show


def quoted(names: Iterable[str]) -> str:
    """Names in a sentence."""
    return ", ".join(f"« {name} »" for name in names)


def check(model: EditorModel) -> list[Problem]:
    """Problems of the level opened, the blocking ones first."""
    problems = _Checker(model).run()
    return sorted(dict.fromkeys(problems), key=lambda p: not p.blocking)


# ----- _Checker class ----- #
class _Checker:
    """One check of a level; files are read once."""

    def __init__(self, model: EditorModel) -> None:
        self.model, self.storage = model, model.storage
        self.problems: list[Problem] = []
        self._files: dict[tuple[str, str], dict | str] = {}

    def run(self) -> list[Problem]:
        """Every problem, in the order they are found."""
        level, tilemap = self.model.level.data, self.model.map
        tiles = self._map(tilemap)
        self._backgrounds(tilemap)
        self._sounds(tilemap.data)
        self._entity({"name": "player", "sprite": "player", "overrides": level["player"]},
                     "Le joueur", tiles)
        for entity in level.get("entities") or ():
            self._entity(entity, f"« {entity.get('name')} »", tiles)
        others = self.model.shared_with()
        if others:
            self._warn(f"La carte sert aussi à {quoted(others)} : la modifier y change aussi le "
                       "décor.")
        return self.problems

    def _block(self, message: str, position: Point | None = None) -> None:
        self.problems.append(Problem(True, message, position))

    def _warn(self, message: str, position: Point | None = None) -> None:
        self.problems.append(Problem(False, message, position))

    def _read(self, kind: str, name: str, position: Point | None = None) -> dict | None:
        """Content of a file, or None after having said what is wrong with it."""
        key = (kind, name)
        if key not in self._files:
            try:
                self._files[key] = self.storage.read(kind, name)
            except StorageError as e:
                self._files[key] = str(e)
        content = self._files[key]
        if isinstance(content, str):
            self._block(content, position)
            return None
        return content

    # ----- Maps ----- #
    def _map(self, doc: Document) -> list[dict] | None:
        """Check a map; returns the tiles of its tileset when they can be used."""
        own = doc is self.model.map
        name, (width, height), rows = doc.data["tileset"], doc.data["size"], doc.data["tiles"]
        place = "" if own else f" de la carte de fond « {doc.name} »"
        if len(rows) != height or any(len(row) != width for row in rows):
            self._block(f"La taille{place or ' de la carte'} ne correspond pas à ses tuiles : "
                        "changez sa taille dans les réglages pour la corriger.")
        tileset = self._read("tileset", name)
        if tileset is None:
            return None
        tiles, files = tileset.get("tiles"), tileset.get("files")
        if not (isinstance(tiles, list) and isinstance(files, list)
                and all(isinstance(tile, dict) for tile in tiles)):
            self._block(f"Le jeu de tuiles « {name} » est abîmé.")
            return None
        for file in files:
            if not self._exists(config.TILESET_GRAPHICS_FOLDER, str(file)):
                self._block(f"L'image « {file} » du jeu de tuiles « {name} » est introuvable.")
        wrong = next(((x, y) for y, row in enumerate(rows)
                      if row and (max(row) >= len(tiles) or min(row) < -1)
                      for x, tile in enumerate(row) if not -1 <= tile < len(tiles)), None)
        if wrong:
            ts = tile_size(tileset)
            self._block(f"Une tuile du décor{place} n'existe pas dans « {name} ».",
                        ((wrong[0] + 0.5) * ts, (wrong[1] + 0.5) * ts) if own else None)
        return tiles

    def _exists(self, folder: str, name: str) -> bool:
        return (self.storage.root / folder / name).is_file()

    def _backgrounds(self, tilemap: Document) -> None:
        for layer in tilemap.data["parallax"]:
            kind = layer.get("type")
            if kind == "img" and isinstance(layer.get("path"), str):
                if not self._exists("", layer["path"]):
                    self._block(f"L'image de fond « {basename(layer['path'])} » est introuvable.")
            elif kind == "tilemap" and isinstance(layer.get("name"), str):
                self._background_map(layer["name"], tilemap.name)
            else:
                self._block("Un fond est abîmé : retirez-le de la liste.")

    def _background_map(self, name: str, shown_by: str) -> None:
        doc = self.model.documents.get(("tilemap", name))
        if doc is None:
            self._block(f"La carte de fond « {name} » est introuvable ou abîmée.")
            return
        try:
            loops = self.model.reaches(name, shown_by)
        except StorageError as e:
            self._block(str(e))
            return
        if loops:
            self._block(f"La carte de fond « {name} » s'affiche elle-même, en boucle.")
        elif doc is not self.model.map:
            self._map(doc)
            others = self.model.other_users(name) if doc.dirty else ()
            if others:
                self._warn(f"Le fond « {name} » que vous avez modifié sert aussi à {quoted(others)}.")

    def _sounds(self, data: dict) -> None:
        for category, what in (("bgm", "La musique"), ("bgs", "L'ambiance sonore")):
            name = data.get(category)
            if name and name not in [PurePath(path).stem for path in self.storage.files(category)]:
                self._warn(f"{what} « {name} » est introuvable.")

    # ----- Entities ----- #
    def _entity(self, entity: dict, label: str, tiles: list[dict] | None) -> None:
        overrides = entity.get("overrides") or {}
        own = overrides.get("Hitbox") or {}
        position = (own.get("x", 0), own.get("y", 0))
        blueprint = self._read("blueprint", str(entity.get("name")), position)
        if blueprint is None:
            return
        base = blueprint.get("overrides") or {}
        if entity.get("sprite"):
            self._sprite(entity["sprite"], position)
        if "AI" in blueprint.get("components", ()):
            self._script({**(base.get("AI") or {}), **(overrides.get("AI") or {})}, label, position)
        if tiles is not None:
            self._place({**(base.get("Hitbox") or {}), **own}, label, position, tiles)

    def _sprite(self, name: str, position: Point) -> None:
        sheet = self._read("spritesheet", name, position)
        if sheet is not None and not self._exists(config.SPRITES_FOLDER, str(sheet.get("image"))):
            self._block(f"L'image de l'apparence « {name} » est introuvable.", position)

    def _script(self, ai: dict, label: str, position: Point) -> None:
        name = ai.get("script")
        script = self._read("ai_script", name, position) if name else None
        if script is None:
            return
        try:
            decode_ai_script_dict(parse_ai_script(script["text"]), ai.get("args") or {})
        except Exception:       # whatever a damaged script makes the parser do
            self._block(f"Le comportement « {name} » de {label} est illisible.", position)

    def _place(self, hitbox: dict, label: str, position: Point, tiles: list[dict]) -> None:
        """Same overlap rule as TilemapData.colliderect()."""
        data = self.model.map.data
        ts = tile_size(self._read("tileset", data["tileset"]))
        (width, height), rows, (x, y) = data["size"], data["tiles"], position
        if not (0 <= x < width * ts and 0 <= y < height * ts):
            self._warn(f"{label} est hors de la carte.", position)
            return
        w, h = hitbox.get("width", 0), hitbox.get("height", 0)
        left, top = int(x - w / 2), int(y - h / 2)
        for row in rows[max(0, top // ts):(top + h - 1) // ts + 1]:
            for tile in row[max(0, left // ts):(left + w - 1) // ts + 1]:
                if 0 <= tile < len(tiles) and tiles[tile].get("hitbox"):
                    self._warn(f"{label} est dans un mur.", position)
                    return
