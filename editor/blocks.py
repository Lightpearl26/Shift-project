# -*- coding: utf-8 -*-

"""
editor.blocks
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    A script seen as blocks. The text of the .ai file stays the reference: read() refuses what
    write() could not give back with the same meaning.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from dataclasses import dataclass, field
from decimal import Decimal
from json import dumps
from math import isfinite
from typing import Iterator
import re

# import game_libs
from game_libs.ecs_core.ai import runtime as _runtime      # fills the registries
from game_libs.ecs_core.ai.components import (AIScriptParseError, _code, _try_cast_literal, parse_ai_script,
                                              parse_command, parse_condition)
from game_libs.ecs_core.ai.registry import AI_CMD_ARGS, AI_COND_ARGS

ARG = re.compile(r"(\w+):\s*(\w+)(?:\s*=\s*([^#]+))?(?:\s*#\s*(.*))?")     # as the game reads it
GROUPS: tuple[str, ...] = ("and", "or", "not")
CAST: tuple[str, ...] = ("value", "distance", "expected_value")     # numbers in a condition
FORBIDDEN: str = "#,()"


# ----- Content ----- #
@dataclass(eq=False)
class Condition:
    """A condition; `inner` holds those that and, or, not combine."""
    type: str
    params: dict = field(default_factory=dict)
    inner: list[Condition] = field(default_factory=list)


@dataclass(eq=False)
class Block:
    """An action. Two blocks are never equal, even with the same content."""
    cmd: str
    params: dict = field(default_factory=dict)
    comment: str = ""
    condition: Condition | None = None              # of an "if"
    then: list[Block] = field(default_factory=list)
    otherwise: list[Block] = field(default_factory=list)
    target: Block | None = None                     # of a "jump_to": it follows its block


@dataclass(eq=False)
class Situation:
    """Actions run while a condition is the first true one."""
    condition: Condition
    blocks: list[Block] = field(default_factory=list)
    comment: str = ""


@dataclass
class Arg:
    """A value each entity may change; default is the text of the file."""
    name: str
    type: str
    default: str | None = None
    doc: str = ""
    comment: str = ""


@dataclass(eq=False)
class Script:
    """A whole script."""
    head: str
    args: list[Arg]
    situations: list[Situation]
    tail: str = ""


class Unreadable(Exception):
    """A file that cannot be shown without losing something."""

    def __init__(self, line: int, reason: str) -> None:
        super().__init__(f"ligne {line} : {reason}")
        self.line, self.reason = line, reason


class Unwritable(Exception):
    """Something a script cannot say; the message can be shown as it is."""


def walk(blocks: list[Block]) -> Iterator[Block]:
    """These blocks and those inside their branches."""
    for block in blocks:
        yield block
        yield from walk(block.then)
        yield from walk(block.otherwise)


def conditions(condition: Condition) -> Iterator[Condition]:
    """A condition and those inside it."""
    yield condition
    for other in condition.inner:
        yield from conditions(other)


def title(text: str) -> str | None:
    """First line of a file when it is a comment."""
    return text.splitlines()[0].lstrip("# ").strip() or None if text.startswith("#") else None


# ----- Reading ----- #
class _Reader:
    """Reads a script line by line; every line must be understood."""

    def __init__(self, text: str) -> None:
        self.lines: list[str] = text.splitlines()
        self.index: int = -1
        self.code: str | None = ""          # current line without its comment, None after the last
        self.notes: list[str] = []          # comments waiting for what follows them
        self.head: str = ""
        if text.startswith("#"):
            while self.index + 1 < len(self.lines) and self.lines[self.index + 1].startswith("#"):
                self.index += 1
                self.notes.append(_note(self.lines[self.index]))
            self.head = self.take()
        self.next()

    @property
    def column(self) -> int:
        """Column where the current line starts."""
        return len(self.code) - len(self.code.lstrip())

    def next(self) -> None:
        """Go to the next line that is not a comment."""
        while True:
            self.index += 1
            if self.index >= len(self.lines):
                self.code = None
                return
            line = self.lines[self.index]
            self.code = _code(line)
            if "\t" in line[:len(line) - len(line.lstrip())]:
                self.fail("une tabulation : le jeu n'accepte que des espaces.")
            if self.code:
                return
            if line.strip():
                self.notes.append(_note(line))

    def fail(self, reason: str) -> None:
        """Give up on the current line, or on the last one."""
        raise Unreadable(min(self.index, len(self.lines) - 1) + 1, reason)

    def take(self) -> str:
        """The comments read so far."""
        notes, self.notes = self.notes, []
        return "\n".join(notes)

    def note(self) -> None:
        """Keep the comment at the end of the current line."""
        rest = self.lines[self.index][len(self.code):]
        if rest.strip():
            self.notes.append(_note(rest))

    def script(self) -> Script:
        """The whole script."""
        args, situations = None, []
        while self.code is not None:
            if self.code == "args:":
                if args is not None:
                    self.fail("les réglages sont déclarés à deux endroits.")
                args = self.args()
            elif self.code == "page:":
                situations.append(self.situation())
            else:
                self.fail(f"« {self.code.strip()} » n'est pas comprise.")
        if not situations:
            self.fail("il n'y a aucune situation.")
        return Script(self.head, args or [], situations, self.take())

    def args(self) -> list[Arg]:
        """Block of the settings."""
        self.note()
        found: list[Arg] = []
        self.next()
        while self.code is not None and self.code.startswith("    "):
            line = self.lines[self.index].strip()
            match = ARG.fullmatch(line)
            if match is None:
                self.fail(f"« {line} » n'est pas un réglage.")
            name, kind, default, doc = match.groups()
            if name in [arg.name for arg in found]:
                self.fail(f"le réglage « {name} » est déclaré deux fois.")
            found.append(Arg(name, kind, default.strip() if default else None, (doc or "").strip(), self.take()))
            last = self.index
            self.next()
            # the game stops at a comment in the first column
            if any(line.startswith("#") for line in self.lines[last + 1:self.index]):
                break
        return found

    def situation(self) -> Situation:
        """A page."""
        self.note()
        self.next()
        if self.code is None or not self.code.strip().startswith("condition:"):
            self.fail("la condition de la situation manque.")
        condition = self.condition(self.code.strip()[len("condition:"):])
        self.note()
        self.next()
        if self.code is None or self.code.strip() != "commands:":
            self.fail("la liste des actions de la situation manque.")
        self.note()
        comment = self.take()
        self.next()
        blocks = self.blocks(8)
        for block in walk(blocks):
            index = block.params.get("commandline")
            if block.cmd == "jump_to" and type(index) is int and 0 <= index < len(blocks):
                block.target = blocks[index]
        return Situation(condition, blocks, comment)

    def condition(self, text: str) -> Condition:
        """A condition of the current line."""
        try:
            return self.checked(parse_condition(text))
        except AIScriptParseError:
            self.fail(f"« {text.strip()} » n'est pas une condition.")

    def checked(self, raw: dict) -> Condition:
        """A condition as the game parsed it."""
        name, params = raw["type"], dict(raw["params"])
        if name in GROUPS:
            inner = [params["condition"]] if "condition" in params else params.get("conditions", [])
            if not inner:
                self.fail(f"« {name} » ne contient aucune condition.")
            return Condition(name, {}, [self.checked(other) for other in inner])
        if name in AI_COND_ARGS and "args" in params:
            self.fail(f"trop de valeurs pour « {name} ».")
        return Condition(name, params)

    def blocks(self, column: int) -> list[Block]:
        """Blocks written at a column."""
        found = []
        while self.code is not None and self.column:
            if self.column in range(8, column, 4):
                break                           # back to the list holding this one
            if self.column != column:
                self.fail("le retrait de la ligne est inattendu.")
            text = self.code.strip()
            if text.startswith("else"):
                self.fail("« else » ne suit aucun « if ».")
            self.note()
            if text.startswith("if "):
                block = Block("if", comment=self.take(), condition=self.condition(text[3:].rstrip(":")))
                self.next()
                block.then = self.blocks(column + 4)
                if self.code is not None and self.code == " " * column + "else:":
                    self.note()
                    self.next()
                    block.otherwise = self.blocks(column + 4)
            else:
                raw = parse_command(text)
                if raw["cmd"] in AI_CMD_ARGS and "args" in raw["kargs"]:
                    self.fail(f"trop de valeurs pour « {raw['cmd']} ».")
                block = Block(raw["cmd"], raw["kargs"], self.take())
                self.next()
            found.append(block)
        return found


def _note(line: str) -> str:
    """Text of a comment."""
    text = line.strip()[1:]
    return text[1:].rstrip() if text.startswith(" ") else text.rstrip()


def read(text: str) -> Script:
    """The blocks of a script. Unreadable when write() would not give the same script back."""
    reader = _Reader(text)
    script = reader.script()
    try:
        if _same(_meaning(script), parse_ai_script(text)):
            write(script)
            return script
        reason = "le jeu ne lit pas ce fichier comme il est écrit."
    except Unwritable as e:
        reason = str(e)
    raise Unreadable(1, reason)


# ----- Writing ----- #
def literal(value: object, word: bool = False) -> str:
    """Text of a value in a script; word: where the game never reads a number."""
    if isinstance(value, bool) or type(value) is int:
        return str(value)
    if isinstance(value, float) and isfinite(value):
        text = f"{Decimal(repr(value)):f}"
        return text if "." in text else f"{text}.0"
    if not isinstance(value, str) or not value:
        raise Unwritable("Il manque une valeur.")
    if any(c in FORBIDDEN or c.isspace() or not c.isprintable() for c in value):
        raise Unwritable(f"« {value} » : un nom ne peut contenir ni espace ni {' '.join(FORBIDDEN)}")
    if not word and _try_cast_literal(value) != value:
        raise Unwritable(f"« {value} » serait lu comme une valeur, pas comme un nom.")
    return value


def _values(name: str, params: dict, order: dict[str, list[str]]) -> list[str]:
    """Texts of the values, in the order of the language."""
    conditions = order is AI_COND_ARGS
    if name not in order:
        return [literal(value, conditions) for value in params.get("args", ())]
    names = order[name]
    given = [key for key in names if params.get(key) is not None]
    if names[:len(given)] != given:
        raise Unwritable("Il manque une valeur.")
    return [literal(params[key], conditions and key not in CAST) for key in given]


def condition_text(condition: Condition) -> str:
    """A condition in a script."""
    name, params = condition.type, condition.params
    if name in GROUPS:
        if not condition.inner:
            raise Unwritable("Il manque une condition.")
        return f"{name}({', '.join(map(condition_text, condition.inner))})"
    if name in ("True", "False"):
        return name
    if params.keys() == {"operator", "distance"}:
        value = literal(params["distance"])
        if not value.startswith("-"):
            return f"{name}({params['operator']}{value})"
    values = _values(name, params, AI_COND_ARGS)
    if name == "variable" and len(values) == 3 and all(re.fullmatch(r"-?[\w$.]+", v) for v in values[::2]):
        return f"{name}({''.join(values)})"
    return f"{name}({', '.join(values)})"


def write(script: Script) -> str:
    """Text of a script. Unwritable when the language cannot say it."""
    lines: list[str] = []

    def note(text: str, column: int = 0) -> None:
        lines.extend(f"{' ' * column}# {line}".rstrip() for line in text.splitlines())

    def blocks(items: list[Block], column: int, page: list[Block]) -> None:
        pad = " " * column
        for block in items:
            note(block.comment, column)
            if block.cmd == "if":
                lines.append(f"{pad}if {condition_text(block.condition)}:")
                blocks(block.then, column + 4, page)
                if block.otherwise:
                    lines.append(f"{pad}else:")
                    blocks(block.otherwise, column + 4, page)
            else:
                lines.append(pad + " ".join([block.cmd, *_values(block.cmd, _params(block, page), AI_CMD_ARGS)]))

    note(script.head)
    if script.head:
        lines.append("")
    elif script.situations[0].comment and not script.args:
        lines.append("")                        # else it would be read as the head
    if script.args:
        lines.append("args:")
        for arg in script.args:
            note(arg.comment, 4)
            lines.append(f"    {arg.name}: {arg.type}" + (f" = {arg.default}" if arg.default else "")
                         + (f"  # {arg.doc}" if arg.doc else ""))
        lines.append("")
    for index, page in enumerate(script.situations):
        if index:
            lines.append("")
        note(page.comment)
        lines += ["page:", f"    condition: {condition_text(page.condition)}", "    commands:"]
        blocks(page.blocks, 8, page.blocks)
    if script.tail:
        lines.append("")
        note(script.tail)
    text = "\n".join(lines) + "\n"
    if not _same(parse_ai_script(text), _meaning(script)):
        raise Unwritable("Le jeu ne lirait pas ce comportement comme il est affiché.")
    return text


def _params(block: Block, page: list[Block]) -> dict:
    """Values of a block, the rank of its target being the one of now."""
    if block.target is not None and any(other is block.target for other in page):
        return {**block.params, "commandline": next(i for i, b in enumerate(page) if b is block.target)}
    return block.params


# ----- Comparing ----- #
def _meaning(script: Script) -> dict:
    """The script as parse_ai_script() should give it."""
    def condition(item: Condition) -> dict:
        inner = [condition(other) for other in item.inner]
        params = {"condition": inner[0]} if item.type == "not" else {"conditions": inner} if inner else item.params
        return {"type": item.type, "params": params}

    def commands(items: list[Block], page: list[Block]) -> list[dict]:
        return [{"cmd": "if", "kargs": {"condition": condition(b.condition), "then": commands(b.then, page),
                                        "otherwise": commands(b.otherwise, page)}} if b.cmd == "if"
                else {"cmd": b.cmd, "kargs": _params(b, page)} for b in items]

    return {"args": {a.name: {"type": a.type, "default": a.default, "doc": a.doc} for a in script.args},
            "pages": [{"condition": condition(p.condition), "commands": commands(p.blocks, p.blocks)}
                      for p in script.situations]}


def _same(one: dict, other: dict) -> bool:
    """Same content, 1, 1.0 and True being different."""
    return dumps(one, sort_keys=True) == dumps(other, sort_keys=True)
