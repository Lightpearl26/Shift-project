# -*- coding: utf-8 -*-

"""
editor.scene_edits
___________________________________________________________________________________________________
Description:
    Changes of the data of a scene. A key point is known by (rank of its track, instant): tidy()
    leaves one per track and instant. Everything but tidy() changes the data it is given.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from copy import deepcopy
from pickle import HIGHEST_PROTOCOL, dumps, loads
from typing import Iterable

# import game_libs
from game_libs.cinematic.script import MAX_LENGTH

Point = tuple[int, float]                   # (rank of the track, instant)
TARGETS: dict[str, str] = {"entity": "entity", "tiles": "name"}     # kind -> where its target is kept
PLACES: tuple[str, ...] = ("pos", "follow")
STEP: float = 0.001                         # instants are kept to the millisecond
LENGTH: float = 5


def new_scene(level: str) -> dict:
    """An empty scene of a level."""
    return {"level": level, "replay": False, "passages": [{"name": "Début", "length": LENGTH, "tracks": []}]}


def tidy(data: dict) -> dict:
    """Copy of a scene with its keys in order, and only one by instant in a track."""
    data = loads(dumps(data, HIGHEST_PROTOCOL))     # five times quicker than deepcopy()
    for track in (track for passage in data["passages"] for track in tracks(passage)):
        found: list[dict] = []
        for key in sorted(track.get("keys") or (), key=lambda key: key["t"]):
            key["t"] = _instant(key["t"])
            last = found[-1] if found else None
            if last is not None and key["t"] <= last["t"]:
                if last.get("ease") == key.get("ease") and not (last.keys() & key.keys()) - {"t", "ease"}:
                    last.update({**key, "t": last["t"]})
                    continue
                key["t"] = _instant(last["t"] + STEP)
            found.append(key)
        track["keys"] = found
    return data


def _instant(t: float) -> float:
    t = round(min(max(t, 0), MAX_LENGTH), 3)
    return int(t) if t == int(t) else t


# ----- Passages ----- #
def passage_of(whole: dict, name: str) -> dict:
    """The passage of a scene which has this name."""
    return next(passage for passage in whole["passages"] if name_of(passage) == name)


def name_of(passage: dict) -> str:
    """How the game calls a passage."""
    return str(passage.get("name") or "")


def add_passage(whole: dict, name: str | None = None) -> str:
    """Add an empty passage; returns its name, with a number when another one has it."""
    taken, number = {name_of(passage) for passage in whole["passages"]}, 2
    if name is None:
        name, number = "Passage", len(taken) + 1
        taken.add(name)
    free = name
    while free in taken:
        free, number = f"{name} {number}", number + 1
    whole["passages"].append({"name": free, "length": LENGTH, "tracks": []})
    return free


def rename_passage(whole: dict, old: str, new: str) -> None:
    """Change the name of a passage; what leads to it still does."""
    passage_of(whole, old)["name"] = new
    _lead(whole, old, new)


def remove_passage(whole: dict, name: str) -> None:
    """Remove a passage and what leads to it."""
    whole["passages"].remove(passage_of(whole, name))
    _lead(whole, name, None)


def _lead(whole: dict, old: str, new: str | None) -> None:
    """What leads to a passage leads to another one, or nowhere."""
    for passage in whole["passages"]:
        if passage.get("next") == {"passage": old}:
            set_next(passage, new and ("passage", new))
        for track in tracks(passage):
            for key in track.get("keys") or ():
                for answer, target in list((key.get("answers") or {}).items()):
                    if target == old:
                        _link(key, answer, new)


def link_answer(passage: dict, track: int, t: float, answer: str, target: str | None) -> None:
    """Choose the passage an answer to the dialog of a key leads to; None: the scene goes on."""
    key = key_at(passage, track, t)
    if key is not None:
        _link(key, answer, target)


def _link(key: dict, answer: str, target: str | None) -> None:
    answers = key.setdefault("answers", {})
    if target is None:
        answers.pop(answer, None)
    else:
        answers[answer] = target
    if not answers:
        del key["answers"]


def set_next(passage: dict, target: tuple[str, str] | None) -> None:
    """Choose what comes after a passage: ("passage" or "cinematic", its name), or None."""
    if target is None:
        passage.pop("next", None)
    else:
        passage["next"] = {target[0]: target[1]}


# ----- Tracks ----- #
def tracks(data: dict) -> list[dict]:
    """The tracks of a passage."""
    return data.setdefault("tracks", [])


def target_of(track: dict) -> str:
    """The id of an entity, the name of a group of tiles, or empty."""
    return track.get(TARGETS.get(track["kind"], ""), "")


def find_track(data: dict, kind: str, target: str = "") -> int | None:
    """Rank of a track, or None."""
    return next((i for i, track in enumerate(tracks(data)) if (track["kind"], target_of(track)) == (kind, target)),
                None)


def add_track(data: dict, kind: str, target: str = "") -> int:
    """Rank of a track, added when there is none."""
    rank = find_track(data, kind, target)
    if rank is None:
        rank = len(tracks(data))
        tracks(data).append({"kind": kind, **({TARGETS[kind]: target} if kind in TARGETS else {}), "keys": []})
    return rank


def remove_track(data: dict, track: int) -> None:
    """Remove a track and its keys."""
    del tracks(data)[track]


# ----- Keys ----- #
def key_at(data: dict, track: int, t: float) -> dict | None:
    """The key of a track at an instant."""
    return next((key for key in tracks(data)[track]["keys"] if key["t"] == _instant(t)), None)


def put(data: dict, track: int, t: float, values: dict, ease: str | None = None) -> Point:
    """
    Set values at an instant, in the key that is there or in a new one. A track whose first place
    comes later also gets the place at the start, so that the way there shows.
    """
    t, keys = _instant(t), tracks(data)[track]["keys"]
    moves = any(name in values for name in PLACES)
    if moves and t > 0 and not any(name in key for key in keys for name in PLACES):
        _merge(keys, {"t": 0, "pos": None})
    _merge(keys, {"t": t, **values, **({"ease": ease} if ease else {})})
    _stretch(data)
    return track, t


def _merge(keys: list[dict], new: dict) -> None:
    """Add a key, or complete the one of this instant."""
    key = next((key for key in keys if key["t"] == new["t"]), None)
    if key is None:
        key = {"t": new["t"]}
        keys.append(key)
        keys.sort(key=lambda key: key["t"])
    for name, other in (PLACES, PLACES[::-1]):
        if name in new:
            key.pop(other, None)
    if new.get("dialog", key.get("dialog")) != key.get("dialog"):
        key.pop("answers", None)                # they were those of the other dialog
    key.update(new)
    if key.get("ease") == "linear":
        del key["ease"]


def _stretch(data: dict) -> None:
    data["length"] = max(data["length"], last_key(data))


def move_keys(data: dict, points: Iterable[Point], dt: float) -> set[Point]:
    """Move keys in time, together, without going before the start; returns where they are."""
    points = set(points)
    dt = max(dt, -min((t for _, t in points), default=0))
    taken = [(track, key) for track, t in sorted(points) if (key := _take(data, track, t)) is not None]
    for track, key in taken:
        key["t"] = _instant(key["t"] + dt)
        _merge(tracks(data)[track]["keys"], key)
    _stretch(data)
    return {(track, key["t"]) for track, key in taken}


def _take(data: dict, track: int, t: float) -> dict | None:
    key = key_at(data, track, t)
    if key is not None:
        tracks(data)[track]["keys"].remove(key)
    return key


def remove_keys(data: dict, points: Iterable[Point]) -> None:
    """Remove keys."""
    for track, t in points:
        _take(data, track, t)


def copy_keys(data: dict, points: Iterable[Point]) -> list[tuple[str, str, dict]]:
    """(kind, target, key) of these keys, for paste_keys()."""
    return [(tracks(data)[track]["kind"], target_of(tracks(data)[track]), deepcopy(key))
            for track, t in sorted(points) if (key := key_at(data, track, t)) is not None]


def paste_keys(data: dict, copied: list[tuple[str, str, dict]], t: float) -> set[Point]:
    """Put copies of keys, the first one at t; returns where they are. See linked_to()."""
    first, points = min((key["t"] for *_, key in copied), default=0), set()
    for kind, target, key in copied:
        track = add_track(data, kind, target)
        new = {**deepcopy(key), "t": _instant(t + key["t"] - first)}
        _merge(tracks(data)[track]["keys"], new)
        points.add((track, new["t"]))
    _stretch(data)
    return points


def linked_to(copied: list[tuple[str, str, dict]], passages: Iterable[str]) -> list[tuple[str, str, dict]]:
    """These keys, whose answers only lead to these passages: the scene may be another one."""
    known, found = set(passages), []
    for kind, target, key in copied:
        answers = {answer: name for answer, name in key.get("answers", {}).items() if name in known}
        key = {name: value for name, value in key.items() if name != "answers"}
        found.append((kind, target, {**key, "answers": answers} if answers else key))
    return found


def drop(data: dict, track: int, t: float, names: Iterable[str]) -> None:
    """Remove values from a key, and the key when nothing is left of it."""
    key = key_at(data, track, t)
    if key is None:
        return
    for name in names:
        key.pop(name, None)
    if "dialog" not in key:
        key.pop("answers", None)
    if not key.keys() - {"t", "ease"}:
        tracks(data)[track]["keys"].remove(key)


def last_value(data: dict, track: int, t: float, name: str) -> object | None:
    """What the last key saying something about name wants, at an instant."""
    return next((key[name] for key in reversed(tracks(data)[track]["keys"]) if key["t"] <= t and name in key), None)


def arrives(data: dict, track: int, t: float) -> bool:
    """A key of this instant is reached from another one, so that the way to reach it matters."""
    return any(b == _instant(t) for _, b in slides(tracks(data)[track], every=True))


def slides(track: dict, every: bool = False) -> list[tuple[float, float]]:
    """
    (from, to) of the instants between which a value of a track goes little by little to another.
    every: even when it does not change, or changes at once.
    """
    names = {"entity": ("pos",), "camera": PLACES}.get(track["kind"])
    found = set()
    for group in ([names] if names else [("black",), ("bars",)] if track["kind"] == "screen" else []):
        keys = [key for key in track["keys"] if any(name in key for name in group)]
        found |= {(a["t"], b["t"]) for a, b in zip(keys, keys[1:]) if every or b.get("ease") != "step"
                  and any(a.get(name) != b.get(name) for name in group)}
    return sorted(found)


# ----- Length ----- #
def last_key(data: dict) -> float:
    """Instant of the last key."""
    return max((key["t"] for track in tracks(data) for key in track["keys"]), default=0)


def length(data: dict) -> float:
    """Length of a passage, in seconds."""
    return max(data["length"], last_key(data))


def set_length(data: dict, seconds: float) -> None:
    """Change the length of a passage, which keeps all its keys."""
    data["length"] = _instant(max(seconds, last_key(data), 0.1))


def shifted(data: dict, dx: int, dy: int, cells: tuple[int, int]) -> dict:
    """Copy of a scene whose places moved by (dx, dy) pixels, and tiles by so many cells."""
    data = deepcopy(data)
    for passage in data["passages"]:
        for track in passage.get("tracks") or ():
            for key in track.get("keys") or ():
                if key.get("pos") is not None and track["kind"] in ("camera", "entity"):
                    key["pos"] = [key["pos"][0] + dx, key["pos"][1] + dy]
                if track["kind"] == "tiles":
                    key["cells"] = [[x + cells[0], y + cells[1], tile] for x, y, tile in key["cells"]]
    return data
