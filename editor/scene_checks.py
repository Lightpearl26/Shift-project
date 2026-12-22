# -*- coding: utf-8 -*-

"""
editor.scene_checks
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Problems of a scene of the level being edited. Part of editor.validation.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from dataclasses import replace
from typing import TYPE_CHECKING, Callable, Iterator

# import game_libs
from game_libs.cinematic.script import CAMERA, MIN_ARC, Cell, Passage, Point, Track, frame_at, parse

# import editor
from .entity_rules import display_name
from .model import PLAYER, tile_size
from .scene_model import HERO
from .storage import StorageError

if TYPE_CHECKING:
    from .validation import _Checker, _Found

STEP: float = 0.05          # seconds between two places of a character looked at
SOUNDS: dict[str, str] = {"se": "Le son", "bgm": "La musique", "bgs": "L'ambiance sonore"}
Solid = Callable[[float, float, float, float, dict[Cell, int]], bool]


def check_scene(checker: _Checker, name: str, at: Callable[..., _Found]) -> None:
    """
    Problems of a scene that exists. at(t, position=None): where those of an instant are said.
    """
    model = checker.model
    try:
        doc = model.documents.get(("cinematic", name))
        scene = parse(name, doc.data if doc else model.storage.read("cinematic", name))
    except (StorageError, ValueError) as e:
        at(0).block(str(e))
        return
    said = f"la cinématique « {name} »"
    if scene.level != model.level.name:
        at(0).warn(f"La cinématique « {name} » se passe dans le niveau « {scene.level} » : elle ne se jouera pas ici.")
        return
    for passage in scene.passages[:1]:          # the only one played for now
        for track in passage.tracks:
            _track(checker, track, name, said, at)
        _moves(checker, passage, said, at)
        end = frame_at(passage, passage.length, _Places(model))
        if HERO in end.actors and end.actors[HERO].visible is False:
            at(passage.length).warn(f"Le joueur est absent à la fin de {said} : il réapparaîtra d'un coup.")
        if end.black >= 1:
            at(passage.length).warn(f"La cinématique « {name} » finit au noir : l'image reviendra dès que le joueur "
                                    "aura la main.")


def _track(checker: _Checker, track: Track, name: str, said: str, at: Callable[..., _Found]) -> None:
    """Everything the keys of a track name exists."""
    model = checker.model
    gone = f"La cinématique « {name} » utilise un personnage qui n'est plus dans le niveau."
    if track.kind == "entity" and model.rank_of(track.target) is None:
        at(track.keys[0].t if track.keys else 0).block(gone)
        return
    for key in track.keys:
        values = key.values
        if values.get("follow") and model.rank_of(values["follow"]) is None:
            at(key.t).block(gone)
        sprite, dialog = values.get("sprite"), values.get("dialog")
        if sprite and sprite not in checker.names("spritesheet"):
            at(key.t).block(f"La cinématique « {name} » utilise l'apparence « {sprite} », introuvable.")
        if dialog:
            checker.dialog(dialog, at(key.t))
        for kind, what in SOUNDS.items():
            if track.kind == "sound" and values.get(kind) and values[kind] not in checker.names(kind):
                at(key.t).warn(f"{what} « {values[kind]} » de {said} est introuvable.")


# ----- Walls ----- #
class _Places(dict):
    """Where the characters are before the scene."""

    def __init__(self, model) -> None:
        super().__init__({CAMERA: (0, 0)})
        self.model = model

    def __missing__(self, id: str) -> Point:
        rank = self.model.rank_of(id)
        self[id] = (0, 0) if rank is None else self.model.hitbox(rank)[:2]
        return self[id]


def _moves(checker: _Checker, passage: Passage, said: str, at: Callable[..., _Found]) -> None:
    """No character is in a wall, with the tiles there are at that instant."""
    model, solid = checker.model, _solid(checker)
    if solid is None:
        return
    tiles = tuple(track for track in passage.tracks if track.kind == "tiles")
    painted = {cell: 0 for track in tiles for key in track.keys for cell, tile in key.values.get("cells", {}).items()
               if tile >= 0}
    bases = _Places(model)
    for track in passage.tracks:
        rank = model.rank_of(track.target) if track.kind == "entity" else None
        if rank is None or not any("pos" in key.values for key in track.keys):
            continue
        size, alone = model.size_of(model.entity(rank)), replace(passage, tracks=(track, *tiles))

        def place_in_wall(t: float) -> Point | None:
            frame = frame_at(alone, t, bases)
            actor = frame.actors[track.target]
            if actor.pos is None or actor.visible is False:
                return None
            return actor.pos if solid(*actor.pos, *size, frame.tiles) else None

        place = place_in_wall(passage.length)
        shown = "Le joueur" if rank == PLAYER else (
            f"« {display_name(str(model.entity(rank).get('name')), model.type_of(rank))} »")
        if place:
            at(passage.length, place).warn(f"{shown} finit dans un mur dans {said}.")
            continue
        for t in _instants(track, tiles, bases[track.target], size, solid, painted):
            place = place_in_wall(t) if t < passage.length else None
            if place:
                at(round(t, 2), place).warn(f"{shown} traverse un mur dans {said}.")
                break


def _instants(track: Track, tiles: tuple[Track, ...], base: Point, size: Point, solid: Solid,
              painted: dict[Cell, int]) -> Iterator[float]:
    """Instants worth a look: there are none while the character is near no wall."""
    changes = sorted(key.t for one in tiles for key in one.keys)
    keys = [key for key in track.keys if "pos" in key.values]
    for a, b in zip(keys, [*keys[1:], None]):
        (ax, ay), (bx, by) = (key.values["pos"] or base for key in (a, b or a))
        top, bottom = min(ay, by), max(ay, by)
        if b is not None and b.ease == "jump":
            top -= max(MIN_ARC, abs(bx - ax) / 4)
        if solid((ax + bx) / 2, (top + bottom) / 2, abs(bx - ax) + size[0] + 2, bottom - top + size[1], painted):
            yield a.t
            if b is None or b.ease == "step" or (ax, ay) == (bx, by):
                yield from (t for t in changes if t > a.t and (b is None or t < b.t))
            else:
                yield from (a.t + STEP * i for i in range(1, int((b.t - a.t) / STEP) + 1))


def _solid(checker: _Checker) -> Solid | None:
    """
    solid(x, y, w, h, changed): a rectangle, given by its centre, touches a wall; changed: tiles
    that are not those of the map. Same rule as TilemapData.colliderect().
    """
    data = checker.model.map.data
    tileset = checker.tileset(data["tileset"])
    if tileset is None:
        return None
    ts, rows, (width, height) = tile_size(tileset), data["tiles"], data["size"]
    walls = {i for i, tile in enumerate(tileset["tiles"]) if tile.get("hitbox")}

    def solid(x: float, y: float, w: float, h: float, changed: dict[Cell, int]) -> bool:
        left, top = int(x - w / 2), int(y - h / 2)
        w, h = max(1, int(w)), max(1, int(h))
        return any(changed.get((column, line), rows[line][column]) in walls
                   for line in range(max(0, top // ts), min(height, (top + h - 1) // ts + 1))
                   for column in range(max(0, left // ts), min(width, (left + w - 1) // ts + 1)))
    return solid
