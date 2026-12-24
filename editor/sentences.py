# -*- coding: utf-8 -*-

"""
editor.sentences
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Blocks as the user reads them: French sentences, one per line, without any interface.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from dataclasses import dataclass
import re

# import game_libs
from game_libs.ecs_core.ai.vocabulary import COMMANDS, CONDITIONS, Param, Phrase, phrase_of

# import editor
from .block_edits import Item, Path, at, setting_labels
from .blocks import GROUPS, Arg, Block, Condition, Script, condition_text, literal

HOLE: str = "…"             # a value to fill in


# ----- Values ----- #
def plain(text: str) -> str:
    """A sentence without its values."""
    return re.sub(r"\{\w+\}", HOLE, text)


def menu_text(phrase: Phrase) -> str:
    """Name of a command or a condition in a list."""
    name = phrase.title or plain(phrase.text)
    return name[0].upper() + name[1:]


def number_text(value: float) -> str:
    """A number as it is written in French."""
    return f"{value:.12g}".replace(".", ",")


def value_text(param: Param, value: object, labels: dict[str, str]) -> str:
    """A value in a sentence."""
    if value is None:
        return HOLE
    if isinstance(value, str) and value.startswith("$"):
        return f"« {labels.get(value[1:], value[1:])} »"
    for choice, text in param.choices:
        if choice == value:
            return text
    if param.kind == "level" and value == "here":
        return "ce niveau"
    if isinstance(value, bool):
        return "oui" if value else "non"
    if param.kind == "action" and isinstance(value, int):
        return str(value + 1)
    if isinstance(value, (int, float)):
        return f"{number_text(value)} {param.unit}".strip()
    return str(value)


def _fill(phrase: Phrase, params: dict, args: list[Arg]) -> str:
    labels = setting_labels(args)

    def text(match: re.Match) -> str:
        key = match[1]
        param, value = phrase.params[key], params.get(key)
        if param.kind != "point" or value is None or str(value).startswith("$"):
            return value_text(param, value, labels)
        return f"{value_text(param, value, labels)}, {value_text(param, params.get('y'), labels)}"

    return re.sub(r"\{(\w+)\}", text, phrase.text)


def block_text(block: Block, args: list[Arg]) -> str:
    """An action as a sentence; the text of the script when the editor does not know it."""
    if block.cmd == "if":
        return f"Si {condition_words(block.condition, args)}"
    phrase = phrase_of(block.cmd, block.params, COMMANDS)
    if phrase is None:
        values = block.params.get("args", block.params.values())
        return " ".join([block.cmd, *map(str, values)])
    return _fill(phrase, block.params, args)


def condition_words(condition: Condition, args: list[Arg], inside: bool = False) -> str:
    """A condition as a sentence."""
    if condition.type in GROUPS:
        inner = [condition_words(other, args, condition.type != "not") for other in condition.inner]
        if condition.type == "not":
            return f"pas ({inner[0]})"
        text = {"and": " et ", "or": " ou "}[condition.type].join(inner)
        return f"({text})" if inside else text
    phrase = phrase_of(condition.type, condition.params, CONDITIONS)
    return condition_text(condition) if phrase is None else _fill(phrase, condition.params, args)


def situation_text(script: Script, rank: int) -> str:
    """When a situation applies."""
    condition = script.situations[rank].condition
    always = condition.type == "True"
    text = "toujours" if always else f"quand {condition_words(condition, script.args)}"
    return f"Sinon, {text}" if rank else text[0].upper() + text[1:]


def incomplete(item: Block) -> bool:
    """A value of an action is missing."""
    phrase = phrase_of(item.cmd, item.params, COMMANDS)
    return phrase is not None and any(
        item.params.get(name) is None or param.kind == "point" and item.params.get("y") is None
        for name, param in phrase.params.items())


# ----- Lines ----- #
@dataclass(frozen=True)
class Row:
    """
    A line of the editor of blocks. slots: where something dropped just below may go, the
    innermost place first; none when it cannot be dropped there.
    """
    kind: str                       # "situation", "note", "block", "else" or "empty"
    path: Path                      # what a click chooses
    depth: int = 0
    slots: tuple[Path, ...] = ()


def rows(script: Script) -> list[Row]:
    """Every line of a script."""
    found: list[Row] = []

    def close(slot: Path) -> None:
        """Something may also go after a block that ends on the last line."""
        last = found[-1]
        found[-1] = Row(last.kind, last.path, last.depth, (*last.slots, slot))

    def add(blocks: list[Block], start: Path, depth: int) -> None:
        for rank, block in enumerate(blocks):
            path, after = (*start, rank), (*start, rank + 1)
            if block.comment:
                found.append(Row("note", path, depth))
            if block.cmd != "if":
                found.append(Row("block", path, depth, (after,)))
                continue
            found.append(Row("block", path, depth, ((*path, "then", 0),)))
            add(block.then, (*path, "then"), depth + 1)
            found.append(Row("else", path, depth, ((*path, "otherwise", 0),)))
            add(block.otherwise, (*path, "otherwise"), depth + 1)
            close(after)

    for rank, situation in enumerate(script.situations):
        if situation.comment:
            found.append(Row("note", (rank,)))
        found.append(Row("situation", (rank,), 0, ((rank, 0),)))
        if not situation.blocks:
            found.append(Row("empty", (rank,), 0, ((rank, 0),)))
        add(situation.blocks, (rank,), 0)
    return found


def depth_of(path: Path) -> int:
    """How many "Si" hold a block."""
    return len(path) // 2 - 1


def slot_near(row: Row, depth: float) -> Path:
    """The place below a line that suits how far to the right the mouse is, in depths."""
    return next((slot for slot in row.slots if depth_of(slot) <= depth), row.slots[-1])


# ----- The block chosen ----- #
def _own(item: Item) -> tuple:
    """What a block says, without what it holds."""
    if isinstance(item, Block):
        condition = None if item.condition is None else repr_condition(item.condition)
        params = {} if item.target is not None else item.params
        return item.cmd, repr(params), condition, item.comment
    return "situation", repr_condition(item.condition), item.comment


def repr_condition(condition: Condition) -> str:
    """A condition, whether or not it can be written."""
    return f"{condition.type}{condition.params}{[repr_condition(other) for other in condition.inner]}"


def _whole(item: Item) -> tuple:
    """What a block says, and what it holds."""
    inside = (item.then, item.otherwise) if isinstance(item, Block) else (item.blocks,)
    return _own(item), tuple(tuple(map(_whole, blocks)) for blocks in inside)


def follow(old: Script, new: Script, path: Path) -> Path | None:
    """Path of a block once the script has changed, None when it is gone or could be another one."""
    before, after = ({row.path: at(script, row.path) for row in rows(script)} for script in (old, new))
    if path not in before:
        return None
    if (before.keys() == after.keys() and _own(before[path])[0] == _own(after[path])[0]
            and sum(_own(before[p]) != _own(after[p]) for p in before) <= 1):
        return path                             # one value at most has changed
    wanted = _whole(before[path])
    same = [p for p, item in after.items() if _whole(item) == wanted]
    return same[0] if len(same) == 1 else None
