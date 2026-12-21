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
from typing import Iterator
from unicodedata import combining, normalize
import re

# import game_libs
from game_libs.ecs_core.ai.vocabulary import COMMANDS, CONDITIONS, Phrase, phrase_of

# import editor
from .blocks import Arg, Block, Condition, Script, Situation, Unwritable, conditions, literal, walk
from .scripts import cast

Path = tuple[int | str, ...]
Item = Block | Situation
TYPES: dict[str, str] = {"number": "float", "whole": "int", "point": "int", "dialog": "dialog", "sound": "sound"}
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
    return Condition(phrase.name, _usual(phrase), inner if phrase.name in ("and", "or", "not") else [])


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


# ----- Settings ----- #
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


def make_setting(script: Script, item: Block | Condition, names: tuple[str, ...], label: str) -> None:
    """Let each entity have its own value; names: ("target", "y") for a point."""
    taken = {arg.name for arg in script.args}
    ends = ("_x", "_y") if len(names) == 2 else ("",)
    plain = "".join(c for c in normalize("NFD", label.lower()) if not combining(c))
    base = name = re.sub(r"[^a-z0-9]+", "_", plain).strip("_") or "reglage"
    number = 1
    while any(name + end in taken for end in ends):
        number += 1
        name = f"{base}_{number}"
    phrase = (phrase_of(item.cmd, item.params, COMMANDS) if isinstance(item, Block)
              else phrase_of(item.type, item.params, CONDITIONS))
    param = phrase.params.get(names[0]) if phrase else None
    kind = TYPES.get(param.kind) if param else None
    label = " ".join(label.split())
    for key, end in zip(names, ends):
        value = item.params.get(key)
        script.args.append(Arg(name + end, kind or _type(value), None if value is None else literal(value),
                               label + end.replace("_", " ").upper()))
        item.params[key] = f"${name}{end}"


def _type(value: object) -> str:
    return "bool" if isinstance(value, bool) else {int: "int", float: "float"}.get(type(value), "str")


def fix_setting(script: Script, name: str) -> None:
    """Remove a setting: its usual value goes back where it was used."""
    arg = next(arg for arg in script.args if arg.name == name)
    value = cast(arg.type, arg.default)
    if value is None and uses(script, name):
        raise Unwritable(f"Donnez d'abord une valeur habituelle à « {arg.doc or name} ».")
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
             if (item.cmd == "set_variable" if isinstance(item, Block) else item.type == "variable")]
    return list(dict.fromkeys(n for n in found if n and n != MOVE_FAILED and not str(n).startswith("$")))
