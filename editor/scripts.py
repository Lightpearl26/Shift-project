# -*- coding: utf-8 -*-

"""
editor.scripts
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    What the editor reads in a behaviour (.ai script): the settings it declares, the points among
    them, and what it asks of the entity and of the project.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Iterator
import re

# import game_libs
from game_libs.ecs_core.ai import runtime as _runtime      # fills the registries
from game_libs.ecs_core.ai.components import (AICommand, AIPage, awaited, decode_ai_script_dict, parse_ai_script,
                                              parse_args_block, presses, signal_name)
from game_libs.ecs_core.ai.registry import AI_CMD_REGISTRY, AI_COND_REGISTRY

WALKING: frozenset[str] = frozenset(("move_to", "move_to_player", "move_left", "move_right"))
SLIDING: frozenset[str] = frozenset(("slide",))
JUMPING: frozenset[str] = frozenset(("jump", "initiate_jump"))
MAKING: frozenset[str] = frozenset(("create", "create_here", "launch"))
NUMBERS: tuple[str, ...] = ("int", "float")


class ScriptError(Exception):
    """A script the game could not run; the message can be shown as it is."""


@dataclass(frozen=True)
class Setting:
    """A value of a script that each entity may change."""
    name: str
    type: str
    default: int | float | bool | str | None
    text: str                           # its description, or its name

    def accepts(self, value: object) -> bool:
        """This value is of the type of the setting."""
        if self.type == "bool" or isinstance(value, bool):
            return self.type == "bool" and isinstance(value, bool)
        return isinstance(value, {"int": int, "float": (int, float)}.get(self.type, str))


@dataclass(frozen=True)
class Needs:
    """What a script asks for."""
    capabilities: frozenset[str]        # "walk", "jump"
    dialogs: frozenset[str]
    cinematics: frozenset[str]
    sounds: frozenset[str]
    unknown: frozenset[str]             # commands and conditions the game does not have
    destinations: tuple[tuple[float, float], ...]
    deaf: bool                          # a situation waits for Action from a distance nobody can be at
    levels: frozenset[str]              # where it sends the player
    gives: tuple[tuple[str, str], ...]  # objects, with their look, that the player receives
    takes: tuple[tuple[str, str], ...]
    reads: tuple[tuple[str, str], ...]  # texts, with their hint
    collects: tuple[tuple[str, str], ...]       # story objects: title, text
    images: frozenset[str]              # that it may take
    sends: frozenset[str]               # signals
    waits: frozenset[str]
    covered: frozenset[str]             # signals awaited only under a situation that is always true
    commands: frozenset[str]            # all it may do
    makes: frozenset[str]               # types of entities
    launches: frozenset[str]            # those among them that are launched
    looks: frozenset[str]               # names or numbers of rows of its image


# ----- Settings ----- #
def settings(script: str) -> list[Setting]:
    """Settings declared by a script, in its order."""
    return list(_settings(script))


@lru_cache(maxsize=256)
def _settings(script: str) -> tuple[Setting, ...]:
    lines = script.splitlines()
    start = next((i for i, text in enumerate(lines) if text.startswith("args:")), None)
    if start is None:
        return ()
    block = []
    for text in lines[start + 1:]:
        if text.strip() and not text.startswith("    "):
            break
        block.append(text)
    return tuple(Setting(name, meta["type"], cast(meta["type"], meta["default"]), meta["doc"] or name)
                 for name, meta in parse_args_block(block).items())


def cast(kind: str, text: str | None) -> int | float | bool | str | None:
    """Value of a default as the game reads it; None when it has none, or cannot read it."""
    if text is None:
        return None
    if kind == "bool":
        return text.lower() in ("1", "true", "yes")
    try:
        return {"int": int, "float": float}.get(kind, str)(text)
    except ValueError:
        return None


def points(script: str) -> list[tuple[str, str, str]]:
    """Settings that are positions: numbers declared as "<name>_x" and "<name>_y", and a label."""
    return pairs(settings(script))


def pairs(found: list[Setting]) -> list[tuple[str, str, str]]:
    """Those of these settings that are positions."""
    numbers = {s.name: s for s in found if s.type in NUMBERS}
    places = []
    for name, setting in numbers.items():
        other = f"{name[:-2]}_y"
        if name.endswith("_x") and other in numbers:
            label = name[:-2] if setting.text == name else re.sub(r"\s*\bX\b", "", setting.text)
            places.append((name, other, label))
    return places


def fixed_positions(script: str, args: dict) -> bool:
    """The script goes to a point that moving the entities of a level would not move."""
    number = r"-?\d+(?:\.\d+)?"
    if re.search(rf"^\s*(?:move_to|(?:teleport|create)\s+\w+)\s+{number}\s+{number}\b", script, re.M):
        return True
    ends = {name for x, y, _ in points(script) for name in (x, y)}
    return any(s.name in ends and s.name not in args and s.default is not None for s in settings(script))


# ----- Needs ----- #
def needs(script: str, args: dict) -> Needs:
    """What a script asks for, run with these settings. ScriptError when it cannot be read."""
    try:
        pages = decode_ai_script_dict(parse_ai_script(script), args)
        commands = [c for page in pages for c in _commands(page.commands)]
        conditions = [name for page in pages for name in _conditions(vars(page.condition))]
        distances = [distance for page in pages for distance in presses(page.condition.type, page.condition.params)]
        conditions += [name for c in commands if c.cmd == "if"
                       for name in _conditions(c.kargs["condition"])]
    except Exception as e:              # whatever a damaged script makes the parser do
        raise ScriptError(str(e)) from e
    used = {c.cmd for c in commands}
    return Needs(
        frozenset([name for name, group in (("walk", WALKING), ("jump", JUMPING), ("slide", SLIDING)) if used & group]),
        frozenset(str(c.kargs["name"]) for c in commands if c.cmd == "dialog" and "name" in c.kargs),
        frozenset(str(c.kargs["name"]) for c in commands if c.cmd == "cinematic" and "name" in c.kargs),
        frozenset(str(c.kargs["name"]) for c in commands if c.cmd == "play_sound" and "name" in c.kargs),
        frozenset(used - AI_CMD_REGISTRY.keys()) | frozenset(set(conditions) - AI_COND_REGISTRY.keys()),
        tuple(point for c in commands if c.cmd in ("move_to", "create") or c.cmd == "teleport" and c.kargs.get("to", "here") == "here"
              for point in _destination(c.kargs)),
        any(distance <= 0 for distance in distances),
        frozenset(str(c.kargs["to"]) for c in commands if c.cmd == "teleport" and c.kargs.get("to", "here") != "here"),
        _objects(commands, "give_item"), _objects(commands, "take_item"),
        _said(commands, "read", "text", "hint"), _said(commands, "collect", "title", "text"),
        frozenset(str(c.kargs["image"]) for c in commands if c.cmd == "show_image" and c.kargs.get("image") is not None),
        frozenset(signal_name(c.kargs["name"]) for c in commands
                  if c.cmd == "send_signal" and c.kargs.get("name") is not None),
        *_waits(pages), frozenset(used),
        frozenset(str(c.kargs["kind"]) for c in commands if c.cmd in MAKING and c.kargs.get("kind") is not None),
        frozenset(str(c.kargs["kind"]) for c in commands if c.cmd == "launch" and c.kargs.get("kind") is not None),
        frozenset(str(c.kargs["look"]) for c in commands if c.cmd == "show_look" and c.kargs.get("look") is not None))


def _waits(pages: list[AIPage]) -> tuple[frozenset[str], frozenset[str]]:
    """The signals that wake a script, and those among them that it never hears."""
    heard, covered, always = set(), set(), False
    for page in pages:
        names = set(awaited(page.condition.type, page.condition.params))
        (covered if always else heard).update(names)
        # one that has vanished only listens to signals
        always = always or page.condition.type == "True" and not any(c.cmd == "vanish" for c in _commands(page.commands))
    return frozenset(heard | covered), frozenset(covered - heard)


@lru_cache(maxsize=512)
def _signals(script: str, args: tuple[tuple[str, object], ...]) -> frozenset[str]:
    try:
        found = needs(script, dict(args))
    except ScriptError:
        return frozenset()
    return found.sends | found.waits


def signals(script: str, args: dict) -> frozenset[str]:
    """Names of the signals that a script sends or waits for, run with these settings."""
    names = {setting.name: setting.default for setting in settings(script) if setting.default is not None}
    return frozenset(name for name in _signals(script, tuple(sorted({**names, **args}.items())))
                     if name and not name.startswith("$"))


def _said(commands: list[AICommand], name: str, *keys: str) -> tuple[tuple[str, ...], ...]:
    """What these commands have written in these values."""
    return tuple(tuple(str(c.kargs.get(key) or "").strip() for key in keys) for c in commands if c.cmd == name)


def _objects(commands: list[AICommand], name: str) -> tuple[tuple[str, str], ...]:
    return tuple((str(c.kargs.get("item")), str(c.kargs.get("look", 0))) for c in commands if c.cmd == name)


@lru_cache(maxsize=256)
def switches(script: str) -> bool:
    """An entity directed by this script becomes active: it is a mechanism."""
    return re.search(r"^\s*set_active\b", script, re.M) is not None


@lru_cache(maxsize=256)
def linked(script: str) -> str | None:
    """The setting that holds the mechanisms a script waits for."""
    return next((s.name for s in settings(script) if s.type == "devices"), None)


def _commands(commands: list[AICommand]) -> Iterator[AICommand]:
    """These commands and those inside their branches."""
    for command in commands:
        yield command
        if command.cmd == "if":
            for branch in ("then", "otherwise"):
                yield from _commands([AICommand.from_dict(c) for c in command.kargs[branch]])


def _conditions(condition: dict) -> Iterator[str]:
    """Names of a condition and of those inside it."""
    yield condition["type"]
    params = condition.get("params") or {}
    inner = [params["condition"]] if "condition" in params else params.get("conditions", ())
    for other in inner:
        yield from _conditions(other)


def _destination(kargs: dict[str, Any]) -> list[tuple[float, float]]:
    try:
        return [(float(kargs["target" if "target" in kargs else "x"]), float(kargs["y"]))]
    except (KeyError, TypeError, ValueError):
        return []                       # the player, or a setting without a value
