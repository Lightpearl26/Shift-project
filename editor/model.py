# -*- coding: utf-8 -*-

"""
editor.model
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Documents opened in the editor (a level, its map and its backgrounds) and every action on
    them. Works on the data of the files as they are, so what the editor does not know is kept.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from copy import deepcopy
from dataclasses import dataclass, field
from itertools import count
from typing import Callable, Iterable
import re

# import game_libs
from game_libs import config
from game_libs.ecs_core.ai.components import parse_args_block

# import editor
from .history import History
from .storage import Storage, StorageError, check_name
from .tile_ops import Cell, Changes, clip, resized

MAX_SIZE: int = 1000        # tiles along a side
TILE_SIZE: int = 48         # of a tileset that does not say


@dataclass
class Document:
    """A file opened in the editor."""
    kind: str
    name: str
    data: dict
    state: int = 0                      # changes with each action, comes back when undone
    saved_state: int | None = 0         # None: not on the disk yet

    @property
    def dirty(self) -> bool:
        """It differs from its file."""
        return self.state != self.saved_state


@dataclass(frozen=True)
class Change:
    """What an action, its undo or its redo has just modified."""
    kind: str                           # "tiles" | "map" | "level" | "open"
    tilemap: str | None = None
    cells: frozenset[Cell] = field(default_factory=frozenset)


# ----- EditorModel class ----- #
class EditorModel:
    """
    EditorModel object

    Attributes:
        - level (Document | None): The level opened.
        - documents (dict): Every document opened, by (kind, name).
        - active_map (str): Name of the map being painted: the one of the level or of one of
          its backgrounds.
        - listeners (list): Called with a Change after each modification.
    """

    def __init__(self, storage: Storage | None = None) -> None:
        self.storage: Storage = storage or Storage()
        self.history: History = History()
        self.level: Document | None = None
        self.documents: dict[tuple[str, str], Document] = {}
        self.active_map: str = ""
        self.listeners: list[Callable[[Change], None]] = []
        self._states = count(1)

    # ----- Documents ----- #
    @property
    def map(self) -> Document:
        """Map of the level."""
        return self.documents[("tilemap", self.level.data["tilemap"])]

    @property
    def painted(self) -> Document:
        """Map being painted."""
        return self.documents[("tilemap", self.active_map)]

    @property
    def dirty(self) -> bool:
        """Something is not saved."""
        return any(doc.dirty for doc in self.documents.values())

    def new_level(self, name: str, width: int, height: int, tileset: str) -> None:
        """Open a new level with its own empty map of the same name; written by save()."""
        self._check_free(name)
        _check_size(width, height)
        ts = tile_size(self.storage.read("tileset", tileset))
        level = {
            "tilemap": name,
            "systems": list(config.SYSTEM_PRIORITY),
            "player": {"Hitbox": {"x": ts * 3 // 2, "y": ts * 3 // 2}},
            "camera": {"x": width * ts / 2, "y": height * ts / 2},
            "entities": [],
        }
        tilemap = {"size": [width, height], "bgm": "", "bgs": "", "tileset": tileset,
                   "tiles": [[-1] * width for _ in range(height)], "parallax": []}
        self._switch(Document("level", name, level, saved_state=None),
                     [Document("tilemap", name, tilemap, saved_state=None)])

    def open_level(self, name: str) -> None:
        """Open a level with its map and backgrounds. On StorageError nothing changes."""
        with self.storage.reading():
            level, maps = self._read_level(name)
        self._switch(level, maps)

    def _read_level(self, name: str) -> tuple[Document, list[Document]]:
        data = self.storage.read("level", name)
        if not isinstance(data.get("tilemap"), str):
            raise StorageError(f"Le niveau « {name} » n'indique pas sa carte.")
        for part in ("player", "camera"):
            if data.get(part) is None:
                data[part] = {}
        _check_level(name, data)
        maps = [self._read_map(data["tilemap"])]
        for layer in maps[0].data["parallax"]:
            other = layer.get("name")
            if layer.get("type") == "tilemap" and other not in [doc.name for doc in maps]:
                try:
                    maps.append(self._read_map(str(other)))
                except StorageError:
                    pass            # shown as a problem of the level
        self.storage.read("tileset", maps[0].data["tileset"])       # nothing to show without it
        return Document("level", name, data), maps

    def _read_map(self, name: str) -> Document:
        """Read a map, checking what the editor and the renderer rely on."""
        data = self.storage.read("tilemap", name)
        data.setdefault("parallax", [])
        _check_map(name, data)
        return Document("tilemap", name, data)

    @staticmethod
    def check_documents(documents: list[Document]) -> tuple[Document, list[Document]]:
        """(level, maps, the one of the level first), or an error when they do not fit together."""
        level = next(doc for doc in documents if doc.kind == "level")
        _check_level(level.name, level.data)
        maps = [doc for doc in documents if doc.kind == "tilemap"]
        for doc in maps:
            _check_map(doc.name, doc.data)
        maps.sort(key=lambda doc: doc.name != level.data["tilemap"])
        if maps[0].name != level.data["tilemap"]:
            raise StorageError(f"La carte du niveau « {level.name} » manque.")
        return level, maps

    def open_documents(self, documents: list[Document]) -> None:
        """Open documents that do not come from the files of the project."""
        level, maps = self.check_documents(documents)
        self._switch(level, maps)
        self._states = count(1 + max(doc.state for doc in documents))

    def _switch(self, level: Document, maps: list[Document]) -> None:
        self.level = level
        self.documents = {(doc.kind, doc.name): doc for doc in (level, *maps)}
        self.active_map = maps[0].name
        self.history = History()
        self._notify(Change("open"))

    def save(self, *, force: bool = False) -> list[str]:
        """
        Write the documents modified, maps first; returns their names. force: overwrite files
        modified outside the editor; without it, ExternalChange names them all and nothing is
        written.
        """
        return self._write(list(self.documents.values()), force)

    def _write(self, documents: list[Document], force: bool) -> list[str]:
        """Write those modified among these documents."""
        modified = sorted((doc for doc in documents if doc.dirty), key=lambda doc: doc.kind == "level")
        if not force:
            self.storage.check_outside((doc.kind, doc.name) for doc in modified)
        for doc in modified:
            self.storage.write(doc.kind, doc.name, doc.data, force=force)
            doc.saved_state = doc.state
        return [doc.name for doc in modified]

    def save_as(self, name: str, *, force: bool = False) -> None:
        """
        Go on with a copy of the level and of its map, saved under a new name. When a file
        cannot be written, the level opened stays the same. force: as in save(), for the
        backgrounds modified.
        """
        self._check_free(name)
        level, tilemap = self.level, self.map
        self._write([doc for doc in self.documents.values() if doc is not level and doc is not tilemap], force)
        self._write_copy(name)
        self._rename_map(name)
        self._rename(level, name)
        level.saved_state, tilemap.saved_state = level.state, tilemap.state
        self._notify(Change("open"))

    def duplicate_level(self, name: str) -> None:
        """Write a copy of the level and of its map as they are now; the level stays open."""
        self._check_free(name)
        self._write_copy(name)

    def _write_copy(self, name: str) -> None:
        """Write the map then the level under a free name, or nothing."""
        self.storage.write("tilemap", name, self.map.data)
        try:
            self.storage.write("level", name, {**self.level.data, "tilemap": name})
        except StorageError:
            self.storage.discard("tilemap", name)
            raise

    def shared_with(self) -> list[str]:
        """Other levels showing the map of this one."""
        return self.other_users(self.level.data["tilemap"])

    def other_users(self, tilemap: str) -> list[str]:
        """Other levels showing a map, as their own or as a background."""
        own = self.level.name.casefold()
        return [n for n in self.storage.levels_showing(tilemap) if n.casefold() != own]

    def _other_players(self, tilemap: str) -> list[str]:
        """Other levels played on a map: what stands on it would not follow its tiles."""
        own = self.level.name.casefold()
        return [n for n in self.storage.levels_using(tilemap) if n.casefold() != own]

    def detach_map(self, name: str) -> None:
        """Give the level its own copy of its map."""
        self._check_free(name, ("tilemap",))
        self._rename_map(name)
        self._notify(Change("open"))

    def _check_free(self, name: str, kinds: Iterable[str] = ("level", "tilemap")) -> None:
        reason = check_name(name)
        if reason:
            raise StorageError(reason)
        for kind in kinds:
            if self.storage.exists(kind, name):
                what = "Un niveau" if kind == "level" else "Une carte"
                raise StorageError(f"{what} porte déjà le nom « {name} ».")

    def _rename_map(self, name: str) -> None:
        """The map opened becomes a new one: the file it was read from is left as it is."""
        tilemap = self.map
        if self.active_map == tilemap.name:
            self.active_map = name
        self._rename(tilemap, name)
        self.level.data["tilemap"] = name
        self.level.saved_state = None

    def _rename(self, doc: Document, name: str) -> None:
        del self.documents[(doc.kind, doc.name)]
        doc.name, doc.saved_state = name, None
        self.documents[(doc.kind, name)] = doc

    # ----- Actions ----- #
    def _notify(self, change: Change) -> None:
        for listener in list(self.listeners):
            listener(change)

    def _apply(self, label: str, docs: list[Document], do: Callable[[], None],
               undo: Callable[[], None], change: Callable[[], Change]) -> None:
        """One step of the history modifying docs."""
        before, after = [doc.state for doc in docs], next(self._states)

        def run(action: Callable[[], None], states: list[int]) -> None:
            action()
            for doc, state in zip(docs, states):
                doc.state = state
            self._notify(change())

        self.history.apply(label, lambda: run(do, [after] * len(docs)), lambda: run(undo, before))

    def _set(self, label: str, doc: Document, values: dict, kind: str) -> None:
        """Set values in doc.data, unless they are there already."""
        data = doc.data
        if all(key in data and data[key] == value for key, value in values.items()):
            return
        old = {key: data[key] for key in values if key in data}

        def undo() -> None:
            for key in values:
                if key in old:
                    data[key] = old[key]
                else:
                    del data[key]

        self._apply(label, [doc], lambda: data.update(values), undo,
                    lambda: Change(kind, doc.name if kind == "map" else None))

    def undo(self) -> str | None:
        """Undo the last action; returns its label."""
        return self.history.undo()

    def redo(self) -> str | None:
        """Do again the last action undone; returns its label."""
        return self.history.redo()

    # ----- Tiles ----- #
    def paint(self, changes: Changes, label: str = "Peindre") -> None:
        """Set tiles of the active map; cells outside it or already right are ignored."""
        doc = self.painted
        width, height = doc.data["size"]
        grid = doc.data["tiles"]
        new = {(x, y): tile for (x, y), tile in clip(changes, width, height).items()
               if y < len(grid) and x < len(grid[y]) and grid[y][x] != tile}
        if not new:
            return
        old = {(x, y): grid[y][x] for x, y in new}

        def put(tiles: Changes) -> None:
            rows = doc.data["tiles"]
            for (x, y), tile in tiles.items():
                rows[y][x] = tile

        cells = frozenset(new)
        self._apply(label, [doc], lambda: put(new), lambda: put(old),
                    lambda: Change("tiles", doc.name, cells))

    def resize(self, left: int, top: int, right: int, bottom: int) -> None:
        """
        Add tiles on each side of the active map, or remove them when negative. What stands on
        the map of the level follows its tiles.
        """
        doc = self.painted
        width, height = doc.data["size"]
        new_size = [width + left + right, height + top + bottom]
        _check_size(*new_size)
        if (left or top) and self._other_players(doc.name):
            raise StorageError("D'autres niveaux utilisent cette carte : leurs éléments ne suivraient "
                               "pas. Faites d'abord une copie de la carte pour ce niveau.")
        old = {key: doc.data[key] for key in ("size", "tiles")}
        # the size declared rules, even when the rows of the file do not match it
        rows = [(row + [-1] * width)[:width] for row in old["tiles"][:height]]
        rows += [[-1] * width for _ in range(height - len(rows))]
        new = {"size": new_size, "tiles": resized(rows, left, top, right, bottom)}
        if new == old:
            return
        docs, moved = [doc], {}
        if doc is self.map and (left or top):
            ts = tile_size(self.storage.read("tileset", doc.data["tileset"]))
            docs.append(self.level)
            moved = self._shifted(left * ts, top * ts)
        level = self.level.data
        kept = {key: level[key] for key in moved}

        def put(values: dict, parts: dict) -> None:
            doc.data.update(values)
            level.update(parts)

        self._apply("Changer la taille", docs, lambda: put(new, moved), lambda: put(old, kept),
                    lambda: Change("map", doc.name))

    def tiles_cut(self, left: int, top: int, right: int, bottom: int) -> int:
        """How many tiles of the active map resize() would remove."""
        width, height = self.painted.data["size"]
        kept_x = range(max(0, -left), min(width, width + right))
        kept_y = range(max(0, -top), min(height, height + bottom))
        return sum(tile != -1 for y, row in enumerate(self.painted.data["tiles"])
                   for x, tile in enumerate(row) if x not in kept_x or y not in kept_y)

    def fixed_entities(self) -> list[str]:
        """Types of the entities going to points that would not move with the map."""
        found = {}
        for entity in self.level.data.get("entities") or ():
            args = ((entity.get("overrides") or {}).get("AI") or {}).get("args") or {}
            if fixed_positions(self.script_of(entity) or "", args):
                found[str(entity.get("name"))] = None
        return list(found)

    def _shifted(self, dx: int, dy: int) -> dict:
        """Parts of the level holding positions, moved by (dx, dy) pixels."""
        level = self.level.data
        parts = {key: deepcopy(level[key]) for key in ("player", "camera", "entities") if key in level}
        _shift(parts["player"].setdefault("Hitbox", {}), "x", "y", dx, dy)
        _shift(parts["camera"], "x", "y", dx, dy)
        for entity in parts.get("entities") or ():
            overrides = entity.setdefault("overrides", {})
            _shift(overrides.setdefault("Hitbox", {}), "x", "y", dx, dy)
            args = (overrides.get("AI") or {}).get("args") or {}
            for x, y in position_args(self.script_of(entity) or ""):
                if x in args and y in args:
                    _shift(args, x, y, dx, dy)
        return parts

    def script_of(self, entity: dict) -> str | None:
        """Text of the script an entity runs, or None."""
        name = ((entity.get("overrides") or {}).get("AI") or {}).get("script")
        try:
            if name is None:
                blueprint = self.storage.read("blueprint", str(entity.get("name")))
                name = (blueprint.get("overrides", {}).get("AI") or {}).get("script")
            return self.storage.read("ai_script", name)["text"] if name else None
        except StorageError:
            return None

    def set_tileset(self, name: str) -> None:
        """Change the tileset of the active map; tiles it does not have are erased."""
        doc = self.painted
        last = len(self.storage.read("tileset", name)["tiles"])
        tiles = [[tile if tile < last else -1 for tile in row] for row in doc.data["tiles"]]
        self._set("Changer le jeu de tuiles", doc, {"tileset": name, "tiles": tiles}, "map")

    def tiles_lost(self, tileset: str) -> int:
        """How many tiles of the active map set_tileset() would erase."""
        last = len(self.storage.read("tileset", tileset)["tiles"])
        return sum(tile >= last for row in self.painted.data["tiles"] for tile in row)

    def set_map_field(self, key: str, value: object) -> None:
        """Set the music ("bgm") or the ambience ("bgs") of the level."""
        self._set("Changer le son", self.map, {key: value}, "map")

    # ----- Level ----- #
    def tile_size(self) -> int:
        """Size of the tiles of the map being painted, in pixels."""
        return tile_size(self.storage.read("tileset", self.painted.data["tileset"]))

    def tile_count(self) -> int | None:
        """How many tiles the map being painted can use, None when its tileset is unreadable."""
        try:
            return len(self.storage.read("tileset", self.painted.data["tileset"])["tiles"])
        except (StorageError, KeyError, TypeError):
            return None

    def player_size(self) -> tuple[int, int]:
        """Width and height of the player, in pixels."""
        try:
            base = self.storage.read("blueprint", "player").get("overrides", {}).get("Hitbox") or {}
        except StorageError:
            base = {}
        hitbox = {"width": 48, "height": 48, **base, **(self.level.data["player"].get("Hitbox") or {})}
        return hitbox["width"], hitbox["height"]

    def move_player(self, x: float, y: float) -> None:
        """Place the centre of the player."""
        player = self.level.data["player"]
        hitbox = {**(player.get("Hitbox") or {}), "x": round(x), "y": round(y)}
        self._set("Déplacer le joueur", self.level, {"player": {**player, "Hitbox": hitbox}}, "level")

    def set_camera(self, x: float, y: float) -> None:
        """Place the centre of the camera at the start of the level."""
        camera = {**self.level.data["camera"], "x": round(x), "y": round(y)}
        self._set("Changer le cadrage", self.level, {"camera": camera}, "level")

    # ----- Backgrounds ----- #
    def add_background(self, entry: dict, index: int = 0) -> None:
        """
        Add {"type": "img", "path": ...} or {"type": "tilemap", "name": ...} behind the map; the
        first one is the closest.
        """
        if entry["type"] == "tilemap":
            name = entry["name"]
            if self.reaches(name, self.map.name):
                raise StorageError(f"« {name} » ne peut pas servir de fond à cette carte : c'est elle, "
                                   "ou elle l'affiche déjà.")
            if ("tilemap", name) not in self.documents:
                self.documents[("tilemap", name)] = self._read_map(name)
        self._set_backgrounds("Ajouter un fond", lambda layers: layers.insert(index, entry))

    def remove_background(self, index: int) -> None:
        """Remove a background."""
        self._set_backgrounds("Retirer un fond", lambda layers: layers.pop(index))

    def move_background(self, index: int, to: int) -> None:
        """Move a background to another place of the list."""
        self._set_backgrounds("Déplacer un fond", lambda layers: layers.insert(to, layers.pop(index)))

    def _set_backgrounds(self, label: str, action: Callable[[list], object]) -> None:
        doc, layers = self.map, self.map.data["parallax"]
        old, new = list(layers), list(layers)
        action(new)

        def put(values: list) -> None:
            layers[:] = values
            if self.active_map not in (doc.name, *(layer.get("name") for layer in layers)):
                self.active_map = doc.name      # the map being painted is no longer shown

        if new != old:
            self._apply(label, [doc], lambda: put(new), lambda: put(old),
                        lambda: Change("map", doc.name))

    def reaches(self, name: str, target: str, seen: frozenset[str] = frozenset()) -> bool:
        """The map called name is target, or shows it through its backgrounds."""
        if name.casefold() == target.casefold():
            return True
        if name.casefold() in seen:
            return False
        doc = self.documents.get(("tilemap", name))
        data = doc.data if doc else self._read_map(name).data
        return any(self.reaches(str(layer.get("name")), target, seen | {name.casefold()})
                   for layer in data["parallax"] if layer.get("type") == "tilemap")


# ----- Helpers ----- #
def _check_level(name: str, data: dict) -> None:
    if not _readable(data):
        raise StorageError(f"Le niveau « {name} » est abîmé : éléments illisibles.")


def _check_map(name: str, data: dict) -> None:
    """What the editor and the renderer rely on."""
    size, tiles, layers = data.get("size"), data.get("tiles"), data.get("parallax")
    if not (isinstance(size, list) and len(size) == 2
            and all(type(n) is int and n > 0 for n in size)
            and isinstance(tiles, list)
            and all(isinstance(row, list) and all(type(t) is int for t in row) for row in tiles)
            and isinstance(data.get("tileset"), str)):
        raise StorageError(f"La carte « {name} » est abîmée : taille ou tuiles illisibles.")
    if not (isinstance(layers, list) and all(isinstance(layer, dict) for layer in layers)):
        raise StorageError(f"La carte « {name} » est abîmée : fonds illisibles.")


def tile_size(tileset: dict) -> int:
    """Size of the tiles of a tileset, in pixels."""
    return tileset.get("tile_size", TILE_SIZE)


def _readable(level: dict) -> bool:
    """The parts of a level the editor reads and moves have the expected shape."""
    def point(value: object) -> bool:
        return isinstance(value, dict) and all(
            isinstance(value.get(axis, 0), (int, float)) for axis in ("x", "y", "width", "height"))

    def overrides(value: object) -> bool:
        if not isinstance(value, dict):
            return False
        ai = value.get("AI") or {}
        return (point(value.get("Hitbox") or {}) and isinstance(ai, dict)
                and isinstance(ai.get("args") or {}, dict))

    entities = level.get("entities") or []
    return (overrides(level["player"]) and point(level["camera"]) and isinstance(entities, list)
            and all(isinstance(e, dict) and overrides(e.get("overrides") or {}) for e in entities))


def _check_size(width: int, height: int) -> None:
    if not (1 <= width <= MAX_SIZE and 1 <= height <= MAX_SIZE):
        raise StorageError(f"Une carte fait de 1 à {MAX_SIZE} tuiles de côté.")


def _shift(point: dict, x: str, y: str, dx: int, dy: int) -> None:
    for key, delta in ((x, dx), (y, dy)):
        value = point.get(key, 0)
        if isinstance(value, (int, float)):
            point[key] = value + delta


def position_args(script: str) -> list[tuple[str, str]]:
    """Settings of a script that are positions: numbers declared as "<name>_x" and "<name>_y"."""
    lines = script.splitlines()
    start = next((i for i, text in enumerate(lines) if text.startswith("args:")), None)
    if start is None:
        return []
    block = []
    for text in lines[start + 1:]:
        if text.strip() and not text.startswith("    "):
            break
        block.append(text)
    numbers = [name for name, meta in parse_args_block(block).items()
               if meta["type"] in ("int", "float")]
    return [(name, f"{name[:-2]}_y") for name in numbers
            if name.endswith("_x") and f"{name[:-2]}_y" in numbers]


def fixed_positions(script: str, args: dict) -> bool:
    """The script goes to a point that moving the entities of a level would not move."""
    number = r"-?\d+(?:\.\d+)?"
    if re.search(rf"^\s*move_to\s+{number}\s+{number}\b", script, re.M):
        return True
    return any(name not in args for pair in position_args(script) for name in pair)
