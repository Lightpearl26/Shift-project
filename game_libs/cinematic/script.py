# -*- coding: utf-8 -*-

"""
game_libs.cinematic.script
___________________________________________________________________________________________________
Description:
    A scene as its file says it, and what it shows at an instant. Nothing here knows the engine:
    the same instant always gives the same answer, in the game as in the editor.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from bisect import bisect_right
from collections import deque
from dataclasses import dataclass, replace
from functools import cached_property
from itertools import takewhile
from math import isfinite, pi, sin
from operator import attrgetter
from typing import Callable, Iterator

Point = tuple[float, float]
Cell = tuple[int, int]
Bases = dict[str, Point]        # id of an entity, or "camera" -> its place when the passage starts

KINDS: tuple[str, ...] = ("camera", "entity", "tiles", "dialog", "sound", "screen")
EASES: tuple[str, ...] = ("linear", "smooth", "step", "jump")       # how a key is reached
ANIMATIONS: tuple[str, ...] = ("idle", "walk", "fall", "jump", "crouch", "hang", "wall", "climb", "dash")
FOLLOWERS: tuple[str, ...] = ("passage", "cinematic", "level")      # what can come after a passage
CAMERA: str = "camera"
MAX_LENGTH: float = 3600.0      # seconds
MAX_ZOOM: float = 3.0
SHAKES: tuple[int, int] = (6, 7)        # back and forth per second, across and up: slow enough for the logic ticks
TRIES: int = 2000               # ways looked at between two passages
MIN_ARC: float = 48.0           # height of a jump above the higher of its two ends, in pixels


class CinematicError(ValueError):
    """A scene that cannot be read or played; the message can be shown as it is."""


@dataclass(frozen=True)
class Key:
    """Values wanted at an instant."""
    t: float
    values: dict[str, object]
    ease: str = "linear"


@dataclass(frozen=True)
class Track:
    """Keys of one thing. target: id of an entity, name of a group of tiles, or empty."""
    kind: str
    target: str
    keys: tuple[Key, ...]

    @cached_property
    def about(self) -> dict[str, tuple[Key, ...]]:
        """Its keys that say something about each value."""
        names = dict.fromkeys(name for key in self.keys for name in key.values)
        return {name: tuple(key for key in self.keys if name in key.values) for name in names}


@dataclass(frozen=True)
class Passage:
    """A part of a scene, with its own timeline."""
    name: str
    length: float
    tracks: tuple[Track, ...]
    next: tuple[str, str] | None = None     # ("passage", "cinematic" or "level", its name); None: the end


@dataclass(frozen=True)
class Cinematic:
    """A scene. level: where it happens; replay: it can be played again in the same game."""
    name: str
    level: str
    replay: bool
    passages: tuple[Passage, ...]

    def passage(self, name: str) -> Passage:
        """The passage of this name."""
        return next(passage for passage in self.passages if passage.name == name)


@dataclass(frozen=True)
class Actor:
    """What a character is asked at an instant; None: nothing."""
    pos: Point | None = None
    facing: int | None = None
    anim: str = "idle"
    visible: bool | None = None
    sprite: str | None = None
    pose: str | None = None                 # the animation when a key asks for it


@dataclass(frozen=True)
class Shot:
    """The camera between two targets (a point, or the id of an entity to follow), at u from 0 to 1."""
    start: Point | str
    end: Point | str
    u: float


@dataclass(frozen=True)
class Frame:
    """Everything a passage shows at an instant."""
    actors: dict[str, Actor]
    camera: Shot | None
    tiles: dict[Cell, int]
    black: float
    bars: float
    zoom: float = 1.0
    shake: float = 0.0


# ----- Reading ----- #
def parse(name: str, data: object) -> Cinematic:
    """The scene written in a file. CinematicError when the file is damaged."""
    def check(ok: bool, what: str) -> None:
        if not ok:
            raise CinematicError(f"La cinématique « {name} » est abîmée : {what}.")

    check(isinstance(data, dict), "contenu inattendu")
    check(isinstance(data.get("level"), str) and bool(data["level"]), "elle n'indique pas son niveau")
    passages = data.get("passages")
    check(isinstance(passages, list) and bool(passages), "elle ne contient aucun passage")
    found = tuple(_passage(passage, check) for passage in passages)
    names = [passage.name for passage in found]
    check(len(set(names)) == len(names), "deux passages portent le même nom")
    for _, target in (link for passage in found for link in links(passage)):
        check(target in names, f"elle mène au passage « {target} », introuvable")
    return Cinematic(name, data["level"], data.get("replay") is True, found)


def _passage(data: object, check: Callable[[bool, str], None]) -> Passage:
    check(isinstance(data, dict), "passage illisible")
    length, tracks = data.get("length"), data.get("tracks", [])
    check(_number(length) and 0 < length <= MAX_LENGTH, "durée illisible")
    check(isinstance(tracks, list), "pistes illisibles")
    read = tuple(_track(track, check) for track in tracks)
    last = max((key.t for track in read for key in track.keys), default=0)
    after = data.get("next")
    check(after is None or isinstance(after, dict) and len(after) == 1 and next(iter(after)) in FOLLOWERS
          and all(map(_is_name, after.values())), "suite d'un passage illisible")
    return Passage(str(data.get("name") or ""), max(length, last), read, next(iter(after.items())) if after else None)


def _track(data: object, check: Callable[[bool, str], None]) -> Track:
    check(isinstance(data, dict) and data.get("kind") in KINDS, "piste inconnue")
    kind, keys = data["kind"], data.get("keys", [])
    target = data.get({"entity": "entity", "tiles": "name"}.get(kind, ""), "")
    check(isinstance(target, str) and (kind != "entity" or bool(target)), "personnage d'une piste illisible")
    check(isinstance(keys, list), "points clés illisibles")
    return Track(kind, target, tuple(sorted((_key(kind, key, check) for key in keys), key=lambda key: key.t)))


def _key(kind: str, data: object, check: Callable[[bool, str], None]) -> Key:
    check(isinstance(data, dict) and _number(data.get("t")) and 0 <= data["t"] <= MAX_LENGTH,
          "instant d'un point clé illisible")
    where = f"point clé à {data['t']:g} s illisible"
    ease = data.get("ease", "linear")
    check(ease in EASES, where)
    rules, needed = _RULES[kind]
    values = {}
    for key, rule in rules.items():
        if key in data:
            check(rule(data[key]), where)
            values[key] = data[key]
    check(not needed or bool(values.keys() - {"answers"}), where)
    if values.get("pos") is not None:
        values["pos"] = tuple(values["pos"])
    if "cells" in values:
        values["cells"] = {(x, y): tile for x, y, tile in values["cells"]}
    return Key(data["t"], values, ease)


def _number(value: object) -> bool:
    return type(value) in (int, float) and isfinite(value)


def _is_place(value: object) -> bool:
    return value is None or isinstance(value, list) and len(value) == 2 and all(map(_number, value))


def _is_name(value: object) -> bool:
    return isinstance(value, str) and bool(value)


def _is_share(value: object) -> bool:
    return _number(value) and 0 <= value <= 1


def _is_zoom(value: object) -> bool:
    return _number(value) and 1 <= value <= MAX_ZOOM


def _are_cells(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(cell, list) and len(cell) == 3
                                           and all(type(n) is int for n in cell) for cell in value)


def _are_answers(value: object) -> bool:
    return isinstance(value, dict) and all(map(_is_name, value.values()))


def _is_text(value: object) -> bool:
    return isinstance(value, str)


# kind of track -> what its keys may hold, and whether one of them is needed
_RULES: dict[str, tuple[dict[str, Callable[[object], bool]], bool]] = {
    "camera": ({"pos": _is_place, "follow": _is_name, "zoom": _is_zoom, "shake": _is_share}, True),
    "entity": ({"pos": _is_place, "facing": lambda v: type(v) is int and v in (-1, 1),
                "anim": lambda v: v is None or v in ANIMATIONS, "visible": lambda v: isinstance(v, bool),
                "sprite": _is_name}, False),
    "tiles": ({"cells": _are_cells}, True),
    "dialog": ({"dialog": _is_name, "answers": _are_answers}, True),
    "sound": ({"se": _is_name, "bgm": _is_text, "bgs": _is_text}, True),
    "screen": ({"black": _is_share, "bars": _is_share}, True),
}


# ----- An instant ----- #
def frame_at(passage: Passage, t: float, bases: Bases, before: Frame | None = None) -> Frame:
    """What a passage shows at an instant. bases: see Bases; before: what the last passage left."""
    actors, camera, tiles, screen, lens = {}, None, {}, {"black": 0.0, "bars": 0.0}, {"zoom": 1.0, "shake": 0.0}
    if before is not None:
        actors = {id: replace(actor, anim=actor.pose or "idle") for id, actor in before.actors.items()}
        camera, tiles, screen = before.camera, dict(before.tiles), {"black": before.black, "bars": before.bars}
        lens = {"zoom": before.zoom, "shake": before.shake}
    for track in passage.tracks:
        if track.kind == "entity":
            actors[track.target] = _actor(track, t, bases, actors.get(track.target, Actor()))
        elif track.kind == "camera":
            camera = _shot(track, t, bases) or camera
            _glide(track, t, lens)
        elif track.kind == "tiles":
            for key in _reached(track, t, "cells"):
                tiles.update(key.values["cells"])
        elif track.kind == "screen":
            _glide(track, t, screen)
    return Frame(actors, camera, tiles, **screen, **lens)


def _glide(track: Track, t: float, values: dict[str, float]) -> None:
    """Give these values what the track asks at an instant; before its first key, they stay."""
    for name in values:
        a, b, u = _around(track, t, name)
        if a is not None:
            start = a.values[name]
            values[name] = start + ((b.values[name] - start) * u if b is not None else 0)


def wave(t: float) -> Point:
    """Where a shaking camera is, from -1 to 1 along each axis: always the same at an instant."""
    return sin(2 * pi * SHAKES[0] * t), sin(2 * pi * SHAKES[1] * t + 1)


def _reached(track: Track, t: float, name: str) -> Iterator[Key]:
    """Keys already passed that say something about name."""
    return takewhile(lambda key: key.t <= t, track.about.get(name, ()))


_time = attrgetter("t")


def _around(track: Track, t: float, *names: str) -> tuple[Key | None, Key | None, float]:
    """(key before, key after, share of the way between them, eased) for one of these values."""
    keys = (track.about.get(names[0], ()) if len(names) == 1 else
            [key for key in track.keys if any(name in key.values for name in names)])
    rank = bisect_right(keys, t, key=_time)
    before, after = keys[rank - 1] if rank else None, keys[rank] if rank < len(keys) else None
    if before is None or after is None:
        return before, after, 0.0
    u = (t - before.t) / (after.t - before.t)
    if after.ease == "step":
        u = 0.0
    elif after.ease == "smooth":
        u = u * u * (3 - 2 * u)
    return before, after, u


def _between(a: Point, b: Point, u: float) -> Point:
    return a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u


def _shot(track: Track, t: float, bases: Bases) -> Shot | None:
    def target(key: Key) -> Point | str:
        return key.values.get("follow") or key.values["pos"] or bases[CAMERA]

    a, b, u = _around(track, t, "pos", "follow")
    if a is None:
        return None
    start = target(a)
    if b is None or u == 0:
        return Shot(start, start, 0)
    end = target(b)
    if isinstance(start, str) or isinstance(end, str):
        return Shot(start, end, u)
    place = _between(start, end, u)
    return Shot(place, place, 0)


def _actor(track: Track, t: float, bases: Bases, before: Actor) -> Actor:
    def place(key: Key) -> Point:
        return key.values["pos"] or bases[track.target]

    a, b, u = _around(track, t, "pos")
    pos, anim = before.pos, "idle"
    if a is not None:
        pos = place(a)
        if b is not None and b.ease != "step":
            pos, anim = _on_the_way(place(a), place(b), u, b.ease)
    latest = {"anim": before.pose, "visible": before.visible, "sprite": before.sprite}
    latest |= {name: key.values[name] for name in latest for key in _reached(track, t, name)}
    return Actor(pos, _facing(track, t, place) or before.facing, latest["anim"] or anim, latest["visible"],
                 latest["sprite"], latest["anim"])


def _on_the_way(a: Point, b: Point, u: float, ease: str) -> tuple[Point, str]:
    """Place and animation between two points."""
    x, y = _between(a, b, u)
    if ease == "jump":
        top = max(MIN_ARC, abs(b[0] - a[0]) / 4) + abs(b[1] - a[1])     # above the lower end
        rise, fall = (top, top - (a[1] - b[1])) if b[1] < a[1] else (top - (b[1] - a[1]), top)
        turn = rise ** 0.5 / (rise ** 0.5 + fall ** 0.5)                # share of the time going up
        height = rise * (1 - ((u - turn) / turn) ** 2)
        return (x, a[1] - height if u < 1 else b[1]), "jump" if u < turn else "fall"
    if b[0] != a[0]:
        return (x, y), "walk"
    if b[1] != a[1]:
        return (x, y), "jump" if b[1] < a[1] else "fall"
    return (x, y), "idle"


def _facing(track: Track, t: float, place: Callable[[Key], Point]) -> int | None:
    """The side last asked, or that of the last movement when it started later."""
    since, facing = -1.0, None
    for key in _reached(track, t, "facing"):
        since, facing = key.t, key.values["facing"]
    keys = track.about.get("pos", ())
    for a, b in zip(keys[-2::-1], keys[:0:-1]):         # from the last movement
        started = b.t if b.ease == "step" else a.t
        if started <= since:
            break
        dx = place(b)[0] - place(a)[0] if started <= t else 0
        if dx:
            return 1 if dx > 0 else -1
    return facing


# ----- From passage to passage ----- #
Way = tuple[tuple[str, float], ...]         # passages gone through, and when each was left


def links(passage: Passage) -> list[tuple[float, str]]:
    """(instant, passage) of each way out: the answers, then the end."""
    found = [(key.t, target) for track in passage.tracks if track.kind == "dialog" for key in track.keys
             for target in key.values.get("answers", {}).values()]
    if passage.next is not None and passage.next[0] == "passage":
        found.append((passage.length, passage.next[1]))
    return list(dict.fromkeys(found))


def ways(cinematic: Cinematic, name: str, limit: int = 20) -> list[Way]:
    """
    How a passage is reached from the first one, the shortest ways first, without going twice
    through a passage. Empty when nothing leads to it.
    """
    outs = {passage.name: links(passage) for passage in cinematic.passages}
    near, size = {name}, 0                      # those that lead to it
    while len(near) != size:
        size = len(near)
        near |= {start for start, out in outs.items() if any(target in near for _, target in out)}
    found: list[Way] = []
    waiting: deque[tuple[str, Way]] = deque([(cinematic.passages[0].name, ())])
    for _ in range(TRIES):
        if not waiting or len(found) >= limit:
            break
        here, way = waiting.popleft()
        if here == name:
            found.append(way)
            continue
        crossed = {here, *(passed for passed, _ in way)}
        waiting.extend((target, (*way, (here, t))) for t, target in outs[here]
                       if target in near and target not in crossed)
    return found


# ----- Along the time ----- #
def stops(passage: Passage) -> list[tuple[float, str]]:
    """(instant, dialog) of each dialog, in the order they are said."""
    said = [(key.t, key.values["dialog"]) for track in passage.tracks if track.kind == "dialog"
            for key in track.keys]
    return sorted(said, key=lambda item: item[0])


def answers_at(passage: Passage, t: float, dialog: str) -> dict[str, str]:
    """answer -> passage it leads to, for a dialog said at an instant."""
    return {answer: target for track in passage.tracks if track.kind == "dialog" for key in track.keys
            if key.t == t and key.values["dialog"] == dialog for answer, target in key.values.get("answers", {}).items()}


def _sounds(passage: Passage) -> list[tuple[float, str, str]]:
    found = [(key.t, name, value) for track in passage.tracks if track.kind == "sound"
             for key in track.keys for name, value in key.values.items()]
    return sorted(found, key=lambda item: item[0])


def sounds_between(passage: Passage, t0: float, t1: float) -> list[tuple[str, str]]:
    """("se", "bgm" or "bgs", name) of what starts after t0, up to t1 included."""
    return [(kind, name) for t, kind, name in _sounds(passage) if t0 < t <= t1]


def last_music(passage: Passage) -> dict[str, str]:
    """Music and ambience the passage leaves playing."""
    return {kind: name for _, kind, name in _sounds(passage) if kind != "se"}


def cuts(passage: Passage, t0: float, t1: float) -> bool:
    """Something changes place at once after t0, up to t1 included: it is not to be drawn moving."""
    for track in passage.tracks:
        placed = [key for key in track.keys if "pos" in key.values or "follow" in key.values]
        for keys in (placed, track.about.get("zoom", ())):
            if any(t0 < key.t <= t1 and (i == 0 or key.ease == "step") for i, key in enumerate(keys)):
                return True
    return False
