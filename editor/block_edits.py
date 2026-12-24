# -*- coding: utf-8 -*-

"""
editor.block_edits
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Changes made to the blocks of a script. A path tells where a block is:
    (situation,), (situation, rank), (situation, rank, "then" or "otherwise", rank)...
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from contextlib import contextmanager
from copy import deepcopy
from typing import Iterable, Iterator
from unicodedata import combining, normalize
import re

# import game_libs
from game_libs.ecs_core.ai.vocabulary import COMMANDS, CONDITIONS, Phrase, phrase_of

# import editor
from .blocks import GROUPS, Arg, Block, Condition, Script, Situation, Unwritable, conditions, literal, walk
from .scripts import Setting, cast, pairs

Path = tuple[int | str, ...]
Item = Block | Situation
TYPES: dict[str, str] = {"number": "float", "whole": "int", "point": "int", "dialog": "dialog", "sound": "sound",
                         "cinematic": "cinematic", "devices": "devices", "look": "look", "level": "level",
                         "words": "words", "image": "image", "signal": "signal",
                         "type": "type", "direction": "direction"}
MOVE_FAILED: str = "move_failed"        # set by the game itself


# ----- Places ----- #
def _list(script: Script, path: Path) -> list | None:
    """List in which the last number of a path is a rank."""
    if len(path) == 1:
        return script.situations
    if not 0 <= path[0] < len(script.situations):
        return None
    found = script.situations[path[0]].blocks
    for rank, branch in zip(path[1:-1:2], path[2::2]):
        if not 0 <= rank < len(found) or found[rank].cmd != "if":
            return None
        found = getattr(found[rank], branch)
    return found


def at(script: Script, path: Path) -> Item | None:
    """What a path leads to."""
    found = _list(script, path)
    return found[path[-1]] if found is not None and 0 <= path[-1] < len(found) else None


def path_of(script: Script, item: Item) -> Path | None:
    """Path of a block or of a situation."""
    def search(items: list[Block], start: Path) -> Path | None:
        for rank, block in enumerate(items):
            if block is item:
                return *start, rank
            for branch in ("then", "otherwise"):
                found = search(getattr(block, branch), (*start, rank, branch))
                if found:
                    return found
        return None

    for rank, situation in enumerate(script.situations):
        found = (rank,) if situation is item else search(situation.blocks, (rank,))
        if found:
            return found
    return None


@contextmanager
def _jumps(script: Script) -> Iterator[None]:
    """
    After a change, a jump whose target left the situation goes to the action that followed it, or
    to the first one.
    """
    before = {id(s): list(s.blocks) for s in script.situations}
    yield
    for situation in script.situations:
        blocks = situation.blocks
        here = {id(b) for b in blocks}
        for block in walk(blocks):
            if block.cmd != "jump_to" or block.target is not None and id(block.target) in here:
                continue
            number = block.params.get("commandline")
            if block.target is None and not (type(number) is int and 0 <= number < len(blocks)):
                continue                        # a restart, whatever the number of actions
            old = before.get(id(situation), [])
            rank = next((i for i, b in enumerate(old) if b is block.target), len(old))
            block.target = next((b for b in old[rank:] if id(b) in here), blocks[0])


# ----- Blocks ----- #
def new_block(phrase: Phrase) -> Block:
    """A block with its usual values."""
    return Block(phrase.name, _usual(phrase))


def new_condition(phrase: Phrase) -> Condition:
    """A condition with its usual values."""
    inner = [_near() for _ in range(1 if phrase.name == "not" else 2)]
    return Condition(phrase.name, _usual(phrase), inner if phrase.name in GROUPS else [])


def new_if() -> Block:
    """A block choosing between two lists of actions."""
    return Block("if", condition=_near())


def _near() -> Condition:
    return Condition("distance_to_player", {"operator": "<", "distance": 200})


def _usual(phrase: Phrase) -> dict:
    values = {name: param.default for name, param in phrase.params.items() if param.default is not None}
    return {**phrase.fixed, **values}


def insert(script: Script, path: Path, items: list[Item]) -> Path:
    """Put blocks (or situations) before what is at a path; returns the path of the first one."""
    with _jumps(script):
        _list(script, path)[path[-1]:path[-1]] = items
    return path


def remove(script: Script, path: Path) -> None:
    """Remove a block or a situation."""
    found = _list(script, path)
    if len(path) == 1 and len(found) == 1:
        raise Unwritable("Il faut au moins une situation.")
    with _jumps(script):
        del found[path[-1]]


def move(script: Script, source: Path, target: Path) -> Path | None:
    """
    Move a block or a situation before what is at another path; returns its new path, None when
    it would go into itself.
    """
    if len(target) > len(source) and target[:len(source)] == source:
        return None
    here, there, rank = _list(script, source), _list(script, target), target[-1]
    with _jumps(script):
        item = here.pop(source[-1])
        there.insert(rank - (here is there and source[-1] < rank), item)
    return path_of(script, item)


def copy(item: Item) -> Item:
    """A copy sharing nothing with the original, but the target of its jumps."""
    blocks = list(walk(item.blocks if isinstance(item, Situation) else [item]))
    inside = {id(block) for block in blocks}
    return deepcopy(item, {id(b.target): b.target for b in blocks
                           if b.target is not None and id(b.target) not in inside})


def add_situation(script: Script, index: int) -> Path:
    """Add an empty situation."""
    return insert(script, (index,), [Situation(_near())])


def paste(script: Script, path: Path, items: list[Item], args: list[Arg]) -> Path:
    """Insert copies made from a script with these settings, bringing those they use."""
    insert(script, path, items)
    blocks = [block for item in items
              for block in walk(item.blocks if isinstance(item, Situation) else [item])]
    if len(path) > 1:
        page = script.situations[path[0]].blocks
        pasted = {id(block) for block in blocks}
        old = [block for block in page if id(block) not in pasted]
        for block in blocks:
            number = block.params.get("commandline")
            if (block.cmd == "jump_to" and id(block.target) not in pasted and type(number) is int
                    and 0 <= number < len(old)):
                block.target = old[number]
    known = {arg.name for arg in script.args}
    script.args += [deepcopy(arg) for arg in args if arg.name not in known and uses(script, arg.name)]
    return path


def place_for_situation(script: Script, chosen: Path | None) -> int:
    """Rank of a new situation: after the one chosen, but never after a last "always"."""
    last = len(script.situations)
    if script.situations[-1].condition.type == "True":
        last -= 1
    return last if chosen is None else min(last, chosen[0] + 1)


# ----- Conditions ----- #
def change_phrase(condition: Condition, phrase: Phrase) -> None:
    """Say something else, keeping the values that still have a meaning."""
    if phrase.name in GROUPS:
        inner = condition.inner or [Condition(condition.type, condition.params)]
        if phrase.name == "not":
            inner = inner[:1] if condition.type == "not" else [Condition(condition.type, condition.params, condition.inner)]
        elif len(inner) < 2:
            inner = [*inner, _near()]
        condition.type, condition.params, condition.inner = phrase.name, {}, inner
        return
    old = phrase_of(condition.type, condition.params, CONDITIONS)
    kept = {key: condition.params[key] for key, param in phrase.params.items()
            if old and key in old.params and old.params[key].kind == param.kind and key in condition.params}
    condition.type, condition.params, condition.inner = phrase.name, {**_usual(phrase), **kept}, []


def add_condition(condition: Condition) -> None:
    """One more condition: beside those of a group, or with a single one."""
    if condition.type not in ("and", "or"):
        first = Condition(condition.type, condition.params, condition.inner)
        condition.type, condition.params, condition.inner = "and", {}, [first]
    condition.inner.append(_near())


def remove_condition(group: Condition, inner: Condition) -> None:
    """Remove a condition of a group; the last one left takes its place."""
    group.inner.remove(inner)
    if len(group.inner) == 1:
        last, = group.inner
        group.type, group.params, group.inner = last.type, last.params, last.inner


# ----- Settings ----- #
def as_settings(args: list[Arg]) -> list[Setting]:
    """The settings of a script being changed."""
    return [Setting(arg.name, arg.type, cast(arg.type, arg.default), arg.doc or arg.name) for arg in args]


def setting_labels(args: list[Arg]) -> dict[str, str]:
    """How each setting is called; both numbers of a point have the name of the point."""
    found = {arg.name: arg.doc or arg.name for arg in args}
    for x, y, label in pairs(as_settings(args)):
        found[x] = found[y] = label
    return found


def _holders(script: Script) -> Iterator[Block | Condition]:
    """Everything that has values."""
    for situation in script.situations:
        yield from conditions(situation.condition)
        for block in walk(situation.blocks):
            yield block
            if block.condition is not None:
                yield from conditions(block.condition)


def uses(script: Script, name: str) -> int:
    """How many values follow a setting."""
    return sum([value, *(value if isinstance(value, list) else ())].count(f"${name}")
               for item in _holders(script) for value in item.params.values())


def make_setting(script: Script, item: Block | Condition, names: tuple[str, ...], label: str,
                 kept: Iterable[str] = ()) -> None:
    """
    Let each entity have its own value. names: ("target", "y") for a point. kept: names the entities
    still have a value for, from settings removed since.
    """
    taken = {arg.name for arg in script.args} | set(kept)
    ends = ("_x", "_y") if len(names) == 2 else ("",)
    plain = "".join(c for c in normalize("NFD", label.lower()) if not combining(c))
    base = name = re.sub(r"[^a-z0-9]+", "_", plain).strip("_") or "reglage"
    number = 1
    while any(name + end in taken for end in ends):
        number += 1
        name = f"{base}_{number}"
    kind = _kind_of(item, names[0])
    label, values = " ".join(label.split()), [item.params.get(key) for key in names]
    if kind == "int":                           # the fields accept decimals
        values = [int(v) if isinstance(v, float) and v.is_integer() else v for v in values]
        kind = "float" if any(isinstance(v, float) for v in values) else kind
    for key, end, value in zip(names, ends, values):
        script.args.append(Arg(name + end, kind, None if value is None else literal(value),
                               label + end.replace("_", " ").upper()))
        item.params[key] = f"${name}{end}"


def offered_settings(script: Script, item: Block | Condition,
                     names: tuple[str, ...]) -> list[tuple[str, tuple[str, ...]]]:
    """(label, names) of the settings that could give this value."""
    points = pairs(as_settings(script.args))
    if len(names) == 2:
        return [(label, (x, y)) for x, y, label in points]
    ends = {name for x, y, _ in points for name in (x, y)}
    kind = _kind_of(item, names[0])
    group = ("int", "float") if kind in ("int", "float") else (kind,)
    return [(arg.doc or arg.name, (arg.name,)) for arg in script.args
            if arg.type in group and arg.name not in ends]


def use_setting(item: Block | Condition, names: tuple[str, ...], settings: tuple[str, ...]) -> None:
    """Make a value follow a setting that exists."""
    item.params.update({name: f"${setting}" for name, setting in zip(names, settings)})


def use_value(script: Script, item: Block | Condition, names: tuple[str, ...]) -> None:
    """Stop following a setting: its usual value takes its place. A setting without use goes away."""
    declared = {arg.name: arg for arg in script.args}
    used = {name: declared.get(str(item.params[name])[1:]) for name in names}
    values = {name: arg and cast(arg.type, arg.default) for name, arg in used.items()}
    if None in values.values():
        first = next(arg for name, arg in used.items() if values[name] is None)
        label = setting_labels(script.args)[first.name] if first else "ce reglage"
        raise Unwritable(f"Donnez d'abord une valeur habituelle a « {label} ».")
    item.params.update(values)
    for arg in used.values():
        if not uses(script, arg.name):
            script.args.remove(arg)


def _kind_of(item: Block | Condition, name: str) -> str:
    """Type of the setting that gives a value."""
    phrase = (phrase_of(item.cmd, item.params, COMMANDS) if isinstance(item, Block)
              else phrase_of(item.type, item.params, CONDITIONS))
    param = phrase.params.get(name) if phrase else None
    return (TYPES.get(param.kind) if param else None) or _type(item.params.get(name))


def _type(value: object) -> str:
    return "bool" if isinstance(value, bool) else {int: "int", float: "float"}.get(type(value), "str")


def fix_setting(script: Script, name: str) -> None:
    """Remove a setting: its usual value goes back where it was used."""
    arg = next(arg for arg in script.args if arg.name == name)
    value = cast(arg.type, arg.default)
    if value is None and uses(script, name):
        raise Unwritable(f"Donnez d'abord une valeur habituelle a « {setting_labels(script.args)[name]} ».")
    for item in _holders(script):
        for key, used in item.params.items():
            if used == f"${name}":
                item.params[key] = value
            elif isinstance(used, list):        # of a command the editor does not know
                item.params[key] = [value if other == f"${name}" else other for other in used]
    script.args.remove(arg)


def variables(script: Script) -> list[str]:
    """Names that the script remembers or looks at, but those of the game."""
    found = [item.params.get("name") for item in _holders(script)
             if (item.cmd in ("set_variable", "set_random") if isinstance(item, Block) else item.type == "variable")]
    return list(dict.fromkeys(n for n in found if n and n != MOVE_FAILED and not str(n).startswith("$")))
