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

# import editor
from .entity_rules import CAPABILITIES, capabilities, display_name, effective
from .model import PLAYER, Document, EditorModel, tile_size
from .script_model import CHANGES
from .scripts import Needs, ScriptError, needs, points, settings
from .storage import StorageError

Point = tuple[float, float]


@dataclass(frozen=True)
class Problem:
    """Something wrong in the level."""
    blocking: bool                      # the game could not run the level
    message: str
    position: Point | None = None       # point of the level to show
    entity: int | None = None           # rank of the entity concerned, or PLAYER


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
        self._scripts: dict[tuple[str, str], Needs | None] = {}
        self._lists: dict[str, list[str]] = {}

    def run(self) -> list[Problem]:
        """Every problem, in the order they are found."""
        tilemap = self.model.map
        tiles = self._map(tilemap)
        self._backgrounds(tilemap)
        self._sounds(tilemap.data)
        for index in (PLAYER, *range(len(self.model.entities()))):
            self._entity(index, tiles)
        others = self.model.shared_with()
        if others:
            self._warn(f"La carte sert aussi à {quoted(others)} : la modifier y change aussi le "
                       "décor.")
        return self.problems

    def _block(self, message: str, position: Point | None = None) -> None:
        self.problems.append(Problem(True, message, position))

    def _warn(self, message: str, position: Point | None = None) -> None:
        self.problems.append(Problem(False, message, position))

    def _read(self, kind: str, name: str, found: _Found | None = None) -> dict | None:
        """Content of a file, or None after having said what is wrong with it."""
        key = (kind, name)
        if key not in self._files:
            try:
                self._files[key] = ({"text": self.model.text(kind, name)} if kind in CHANGES
                                    else self.storage.read(kind, name))
            except StorageError as e:
                self._files[key] = str(e)
        content = self._files[key]
        if isinstance(content, str):
            (found.block if found else self._block)(content)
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
    def _entity(self, index: int, tiles: list[dict] | None) -> None:
        entity = self.model.entity(index)
        box = self.model.hitbox(index)
        position, name = box[:2], str(entity.get("name"))
        found = _Found(self, position, index)
        try:
            blueprint = self.model.blueprint(name)
        except StorageError as e:
            found.block(str(e))
            return
        sprite = entity.get("sprite", blueprint.get("sprite"))
        if sprite:
            self._sprite(str(sprite), found)
        shown = f"« {display_name(name, blueprint)} »"
        if "AI" in blueprint.get("components", ()):
            self._behaviour(effective(blueprint, entity.get("overrides") or {}, "AI"),
                            capabilities(blueprint), shown, found, tiles)
        if tiles is not None:
            self._place("Le joueur" if index == PLAYER else shown, box, found, tiles)

    def _sprite(self, name: str, found: _Found) -> None:
        sheet = self._read("spritesheet", name, found)
        if sheet is not None and not self._exists(config.SPRITES_FOLDER, str(sheet.get("image"))):
            found.block(f"L'image de l'apparence « {name} » est introuvable.")

    def _behaviour(self, ai: dict, able: set[str], shown: str, found: _Found,
                   tiles: list[dict] | None) -> None:
        name = ai.get("script")
        if ai.get("name", "Idle") == "Idle":
            return
        if ai["name"] != "AIPageLogic" or not name:
            found.block(f"Le comportement de {shown} n'est pas utilisable : choisissez-en un autre.")
            return
        script = self._read("ai_script", str(name), found)
        if script is None:
            return
        args = ai.get("args") or {}
        places = {end: label for x, y, label in points(script["text"]) for end in (x, y)}
        for setting in settings(script["text"]):
            if args.get(setting.name, setting.default) is None:
                asked = places.get(setting.name, setting.text)
                found.block(f"Donnez une valeur à « {asked} » pour {shown}.")
                return
        said = self.model.script_label(str(name))
        needed = self._needs(str(name), script["text"], args)
        if needed is None:
            found.block(f"Le comportement « {said} » de {shown} est illisible.")
            return
        for capability, verb in (("walk", "se déplace"), ("jump", "saute")):
            if capability in needed.capabilities - able:
                found.block(f"{shown} {verb}, mais son type n'a pas « {CAPABILITIES[capability]} ».")
        for unknown in sorted(needed.unknown):
            found.block(f"Le comportement « {said} » utilise une action inconnue : {unknown}.")
        for dialog in sorted(needed.dialogs - set(self._names("dialog"))):
            found.block(f"Le dialogue « {dialog} » est introuvable.")
        for sound in sorted(needed.sounds - set(self._names("se"))):
            found.warn(f"Le son « {sound} » est introuvable.")
        for point in needed.destinations if tiles is not None else ():
            where = self._wrong_place(*point, 0, 0, tiles)
            if where:
                _Found(self, point, found.entity).warn(f"Une destination de {shown} est {where}.")

    def _needs(self, name: str, text: str, args: dict) -> Needs | None:
        """What a script asks for, None when it cannot be read; many entities may share one."""
        key = (name, repr(args))
        if key not in self._scripts:
            try:
                self._scripts[key] = needs(text, args)
            except ScriptError:
                self._scripts[key] = None
        return self._scripts[key]

    def _names(self, kind: str) -> list[str]:
        """Names of the dialogs or of the sound effects of the project."""
        if kind not in self._lists:
            self._lists[kind] = (self.storage.names(kind) if kind == "dialog"
                                 else [PurePath(path).stem for path in self.storage.files(kind)])
        return self._lists[kind]

    def _place(self, shown: str, box: tuple[float, float, float, float], found: _Found,
               tiles: list[dict]) -> None:
        where = self._wrong_place(*box, tiles)
        if where:
            found.warn(f"{shown} est {where}.")

    def _wrong_place(self, x: float, y: float, w: float, h: float, tiles: list[dict]) -> str | None:
        """What is wrong with a rectangle, given by its centre; same rule as TilemapData.colliderect()."""
        data = self.model.map.data
        ts = tile_size(self._read("tileset", data["tileset"]))
        (width, height), rows = data["size"], data["tiles"]
        if not (0 <= x < width * ts and 0 <= y < height * ts):
            return "hors de la carte"
        left, top = int(x - w / 2), int(y - h / 2)
        w, h = max(1, int(w)), max(1, int(h))
        for row in rows[max(0, top // ts):(top + h - 1) // ts + 1]:
            for tile in row[max(0, left // ts):(left + w - 1) // ts + 1]:
                if 0 <= tile < len(tiles) and tiles[tile].get("hitbox"):
                    return "dans un mur"
        return None


class _Found:
    """Where the problems of one entity are said to be."""

    def __init__(self, checker: _Checker, position: Point, entity: int) -> None:
        self.checker, self.position, self.entity = checker, position, entity

    def block(self, message: str) -> None:
        """The game could not run."""
        self.checker.problems.append(Problem(True, message, self.position, self.entity))

    def warn(self, message: str) -> None:
        """Worth a look."""
        self.checker.problems.append(Problem(False, message, self.position, self.entity))
