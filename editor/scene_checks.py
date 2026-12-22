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
from copy import copy
from dataclasses import replace
from typing import TYPE_CHECKING, Callable, Iterator

# import game_libs
from game_libs.cinematic.script import (CAMERA, MIN_ARC, Cell, Cinematic, Frame, Key, Passage, Point, Track, Way,
                                          answers_at, frame_at, links, parse, stops, ways)

# import editor
from .entity_rules import display_name
from .model import PLAYER, tile_size
from .scene_model import HERO
from .speech import answers_of, unanswered
from .storage import StorageError

if TYPE_CHECKING:
    from .validation import _Checker, _Found

STEP: float = 0.05          # seconds between two places of a character looked at
SOUNDS: dict[str, str] = {"se": "Le son", "bgm": "La musique", "bgs": "L'ambiance sonore"}
_kept: dict[str, tuple[dict, Cinematic]] = {}       # scenes of the files, not to read them again at each check
Solid = Callable[[float, float, float, float, dict[Cell, int]], bool]


def check_scene(checker: _Checker, name: str, at: Callable[..., _Found], used: bool = True) -> None:
    """
    Problems of a scene that exists. at(t, position=None, passage=""): where those of an instant
    are said. used: something plays it.
    """
    model = checker.model
    try:
        scene = _read(checker, name)
    except (StorageError, ValueError) as e:
        at(0).block(str(e))
        return
    if not _is_level(checker, scene.level):
        at(0).block(f"La cinématique « {name} » se passe dans le niveau « {scene.level} », introuvable.")
        return
    played, leaves = _played_part(checker, scene)
    _rounds(checker, played, leaves, at)
    if scene.level != model.level.name:         # the rest is looked at once its level is opened
        _characters(checker, scene, at)
        for passage in played.passages:
            if ways(played, passage.name, 1):
                _follower(checker, name, passage, lambda t, passage=passage: at(t, None, passage.name), used)
        return
    states = _States(model, played)
    for passage in scene.passages:
        def here(t: float, position: Point | None = None, passage: Passage = passage) -> _Found:
            return at(t, position, passage.name)

        for track in passage.tracks:
            _track(checker, track, name, f"la cinématique « {name} »", here)
        reached = ways(played, passage.name)
        if not reached:
            here(0).warn(f"Aucune réponse ne mène au passage « {passage.name} » de la cinématique « {name} ».")
            continue
        part = played.passage(passage.name)
        _played(checker, part, name, [states.at(way) for way in reached], here, leaves[passage.name])
        _follower(checker, name, part, here, used)


def _characters(checker: _Checker, scene: Cinematic, at: Callable[..., _Found]) -> None:
    """The characters of a scene of another level are in that level. Said once."""
    try:
        people = checker.model.storage.read("level", scene.level).get("entities") or ()
    except StorageError as e:
        at(0).warn(str(e))
        return
    there = {HERO, *(one.get("id") for one in people)}
    for passage in scene.passages:
        for track in passage.tracks:
            asked = [(key.t, key.values["follow"]) for key in track.keys if key.values.get("follow")]
            if track.kind == "entity":
                asked.append((track.keys[0].t if track.keys else 0, track.target))
            for t, id in asked:
                if id not in there:
                    at(t, None, passage.name).warn(f"La cinématique « {scene.name} » utilise un personnage qui n'est plus "
                                                   f"dans le niveau « {scene.level} » : elle ne se jouera pas.")
                    return


def _is_level(checker: _Checker, name: str) -> bool:
    """A level exists; the one opened may not be saved yet."""
    return name == checker.model.level.name or name in checker.names("level")


def _read(checker: _Checker, name: str) -> Cinematic:
    """A scene as it is now. StorageError or ValueError when it cannot be used."""
    doc = checker.model.documents.get(("cinematic", name))
    if doc:                                     # its data changes in place: nothing to compare it with
        return parse(name, doc.data)
    data = checker.model.storage.read("cinematic", name)
    if name not in _kept or _kept[name][0] != data:
        _kept[name] = data, parse(name, data)
    return _kept[name][1]


# ----- What follows ----- #
def _played_part(checker: _Checker, scene: Cinematic) -> tuple[Cinematic, dict[str, float | None]]:
    """
    A scene without the ways out that nothing takes, and when each passage is left whatever the
    answers are; None: it reaches its end.
    """
    passages, leaves = [], {}
    for passage in scene.passages:
        left = leaves[passage.name] = next(
            (t for t, dialog in stops(passage) if (linked := answers_at(passage, t, dialog))
             and answers_of(dialog, checker.finder(dialog))
             and not unanswered(dialog, checker.finder(dialog), set(linked))), None)
        if left is not None:
            passage = replace(passage, next=None, tracks=tuple(
                replace(track, keys=tuple(key for key in track.keys if key.t <= left))
                if track.kind == "dialog" else track for track in passage.tracks))
        passages.append(passage)
    return replace(scene, passages=tuple(passages)), leaves


def _follower(checker: _Checker, name: str, passage: Passage, at: Callable[..., _Found], used: bool) -> None:
    """The scene or the level that comes after a passage."""
    kind, follower = passage.next or ("", "")
    if kind == "level" and not _is_level(checker, follower):
        at(passage.length).block(f"La cinématique « {name} » mène au niveau « {follower} », introuvable.")
    elif kind == "cinematic" and follower not in checker.names("cinematic"):
        at(passage.length).block(f"La cinématique « {name} » mène à « {follower} », introuvable.")
    elif kind == "cinematic":
        checker.next_scene(follower, used)


def _outcome(part: Cinematic, leaves: dict[str, float | None]) -> tuple[str, str] | None:
    """
    What comes after a scene whatever the player does: ("cinematic" or "level", its name), or None
    when it may give the hand back or lead to several places. part, leaves: see _played_part().
    """
    found = {passage.next for passage in part.passages if ways(part, passage.name, 1) and leaves[passage.name] is None
             and (passage.next is None or passage.next[0] != "passage")}
    return found.pop() if len(found) == 1 else None


def check_levels(checker: _Checker, at: Callable[..., _Found]) -> None:
    """Levels that lead to one another from their first scene, for ever."""
    levels, level = [], checker.model.level.name
    while level is not None and level not in levels:
        levels.append(level)
        level = _next_level(checker, level)
    if level is not None:
        ring = levels[levels.index(level):]
        at(0).warn(f"Les niveaux {_together(ring)} se renvoient l'un à l'autre sans fin, sans rendre la main."
                   if len(ring) > 1 else f"Le niveau {_together(ring)} recommence sans fin, sans rendre la main.")


def _next_level(checker: _Checker, level: str) -> str | None:
    """The level its first scene always leads to."""
    model, chain = checker.model, []
    try:
        data = model.level.data if level == model.level.name else model.storage.read("level", level)
        kind, name = "cinematic", data.get("cinematic")
        while kind == "cinematic" and name and name not in chain:
            chain.append(name)
            kind, name = _outcome(*_played_part(checker, _read(checker, name))) or ("", "")
    except (StorageError, ValueError):
        return None                             # said elsewhere
    return name if kind == "level" else None


def _rounds(checker: _Checker, scene: Cinematic, leaves: dict[str, float | None],
            at: Callable[..., _Found]) -> None:
    """Passages, then scenes, that follow one another for ever. scene, leaves: see _played_part()."""
    outs = {passage.name: {target for _, target in links(passage)} for passage in scene.passages}
    reached = _reach(outs, scene.passages[0].name)
    over = {passage.name for passage in scene.passages
            if leaves[passage.name] is None and (passage.next is None or passage.next[0] != "passage")}
    stuck = [name for name in outs if name in reached and not _reach(outs, name) & over
             and any(name in _reach(outs, out) for out in outs[name])]
    if stuck:
        said = _together(stuck)
        at(0, None, stuck[0]).warn(f"Les passages {said} se suivent sans fin." if len(stuck) > 1 else
                                   f"Le passage {said} recommence sans fin.")
    chain, current = [], scene.name
    while current not in chain:
        chain.append(current)
        try:
            one = scene if current == scene.name else _read(checker, current)
        except (StorageError, ValueError):
            return
        if not one.replay:
            return
        kind, current = _outcome(*((scene, leaves) if one is scene else _played_part(checker, one))) or ("", "")
        if kind != "cinematic":
            return
    ring = chain[chain.index(current):]
    if frozenset(ring) not in checker.rings and scene.name in ring:
        checker.rings.add(frozenset(ring))
        said = _together(ring)
        at(0).warn(f"Les cinématiques {said} se relancent sans fin." if len(ring) > 1 else
                   f"La cinématique {said} se relance sans fin.")


def _reach(outs: dict[str, set[str]], start: str) -> set[str]:
    """Passages that can be reached from one, which is one of them."""
    found, waiting = {start}, [start]
    while waiting:
        new = outs[waiting.pop()] - found
        found |= new
        waiting += new
    return found


def _together(names: list[str]) -> str:
    """Names in a sentence."""
    said = [f"« {name} »" for name in names]
    return " et ".join([", ".join(said[:-1]), said[-1]] if len(said) > 1 else said)


# ----- A passage ----- #
class _States:
    """What the passages before one leave: (where the characters are, frame)."""

    def __init__(self, model, scene: Cinematic) -> None:
        self.scene, self._found = scene, {(): (_Places(model), None)}
        self._model = model

    def at(self, way: Way) -> tuple[_Places, Frame | None]:
        """The state at the end of a way."""
        if way not in self._found:
            bases, before = self.at(way[:-1])
            name, t = way[-1]
            frame = frame_at(self.scene.passage(name), t, bases, before)
            places = _Places(self._model)
            places.update(bases)
            places.update({id: actor.pos for id, actor in frame.actors.items() if actor.pos is not None})
            self._found[way] = places, frame
        return self._found[way]


def _played(checker: _Checker, passage: Passage, name: str, states: list[tuple[_Places, Frame | None]],
            at: Callable[..., _Found], left: float | None) -> None:
    """
    Problems that depend on where a passage starts, each one said once. left: when it always goes
    elsewhere; None: at its end, where the player gets the hand if nothing follows.
    """
    until, last = passage.length if left is None else left, left is None and passage.next is None
    said, told = f"la cinématique « {name} »", set()
    seen = replace(passage, tracks=tuple(track for track in passage.tracks
                                         if track.kind == "screen" or track.target == HERO))
    for bases, before in states:
        _moves(checker, passage, said, at, bases, before, told, until)
        if not last:
            continue
        end = frame_at(seen, passage.length, bases, before)
        if HERO in end.actors and end.actors[HERO].visible is False and "hero" not in told:
            told.add("hero")
            at(passage.length).warn(f"Le joueur est absent à la fin de {said} : il réapparaîtra d'un coup.")
        if end.black >= 1 and "black" not in told:
            told.add("black")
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
            _links(checker, dialog, values.get("answers", {}), at(key.t))
        for kind, what in SOUNDS.items():
            if track.kind == "sound" and values.get(kind) and values[kind] not in checker.names(kind):
                at(key.t).warn(f"{what} « {values[kind]} » de {said} est introuvable.")


def _links(checker: _Checker, dialog: str, linked: dict[str, str], found: _Found) -> None:
    """The answers linked are those of the dialog, and none is forgotten."""
    find = checker.finder(dialog)
    answers = answers_of(dialog, copy(find))
    if not linked or find(dialog) is None:
        return
    for answer in linked:
        if answer not in answers:
            found.warn(f"La réponse « {answer} » n'existe plus dans le dialogue « {dialog} ».")
    if any(answer in answers for answer in linked):
        for answer in filter(None, unanswered(dialog, checker.finder(dialog), set(linked))):
            found.warn(f"La réponse « {answer} » n'a pas de suite alors que d'autres en ont une : la scène continuera.")


# ----- Walls ----- #
class _Places(dict):
    """Where the characters are before a passage; those it does not know are where the level puts them."""

    def __init__(self, model) -> None:
        super().__init__({CAMERA: (0, 0)})
        self.model = model

    def __missing__(self, id: str) -> Point:
        rank = self.model.rank_of(id)
        self[id] = (0, 0) if rank is None else self.model.hitbox(rank)[:2]
        return self[id]


def _moves(checker: _Checker, passage: Passage, said: str, at: Callable[..., _Found], bases: _Places,
           before: Frame | None, told: set, until: float) -> None:
    """
    No character is in a wall, with the tiles there are at that instant. told: tracks already spoken
    of; until: when the passage is left.
    """
    model, solid = checker.model, _solid(checker)
    if solid is None:
        return
    tiles = tuple(track for track in passage.tracks if track.kind == "tiles")
    painted = {cell: 0 for track in tiles for key in track.keys for cell, tile in key.values.get("cells", {}).items()
               if tile >= 0}
    if before is not None:
        painted.update({cell: 0 for cell, tile in before.tiles.items() if tile >= 0})
    for number, track in enumerate([*passage.tracks, *_staying(passage, before, solid, model)]):
        rank = model.rank_of(track.target) if track.kind == "entity" else None
        if rank is None or number in told or not any("pos" in key.values for key in track.keys):
            continue
        size = model.size_of(model.entity(rank))
        if not solid(*_swept(track, bases[track.target], size), painted):
            continue
        alone = replace(passage, tracks=(track, *tiles))
        left = before and Frame({id: one for id, one in before.actors.items() if id == track.target}, None,
                                before.tiles, 0.0, 0.0)

        def place_in_wall(t: float) -> Point | None:
            frame = frame_at(alone, t, bases, left)
            actor = frame.actors[track.target]
            if actor.pos is None or actor.visible is False:
                return None
            return actor.pos if solid(*actor.pos, *size, frame.tiles) else None

        place = place_in_wall(until)
        shown = "Le joueur" if rank == PLAYER else (
            f"« {display_name(str(model.entity(rank).get('name')), model.type_of(rank))} »")
        if place:
            told.add(number)
            at(until, place).warn(f"{shown} finit dans un mur dans {said}.")
            continue
        for t in _instants(track, tiles, bases[track.target], size, solid, painted):
            place = place_in_wall(t) if t < until else None
            if place:
                told.add(number)
                at(round(t, 2), place).warn(f"{shown} traverse un mur dans {said}.")
                break


def _staying(passage: Passage, before: Frame | None, solid: Solid, model) -> Iterator[Track]:
    """Tracks for those an earlier passage has placed, out of the walls, when this one changes tiles around them."""
    if before is None or not any(track.kind == "tiles" for track in passage.tracks):
        return
    asked = {track.target: track.keys for track in passage.tracks if track.kind == "entity"}
    for id, actor in before.actors.items():
        rank, keys = model.rank_of(id), asked.get(id, ())
        if rank is None or actor.pos is None or any("pos" in key.values for key in keys):
            continue
        if not solid(*actor.pos, *model.size_of(model.entity(rank)), before.tiles):
            yield Track("entity", id, (Key(0, {"pos": actor.pos}), *keys))


def _swept(track: Track, base: Point, size: Point) -> tuple[float, float, float, float]:
    """A rectangle holding every place of a character, given by its centre."""
    keys = [key for key in track.keys if "pos" in key.values]
    places = [base, *(key.values["pos"] or base for key in keys)]
    xs, ys = zip(*places)
    left, right, top, bottom = min(xs), max(xs), min(ys), max(ys)
    if any(key.ease == "jump" for key in keys):
        top -= max(MIN_ARC, (right - left) / 4)
    return (left + right) / 2, (top + bottom) / 2, right - left + size[0] + 2, bottom - top + size[1]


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
