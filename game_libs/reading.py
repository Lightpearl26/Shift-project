# -*- coding: utf-8 -*-

"""
game_libs.reading
___________________________________________________________________________________________________
Description:
    What is written in a level: Kael reads it, Sora only sees signs, with a hint for her. The signs
    come from the text, which cannot be found again from them.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from dataclasses import dataclass
from hashlib import sha256
from random import Random
from typing import TYPE_CHECKING, Iterator

# import game_libs
from .ecs_core.ai.components import AICommand
from .header import ComponentTypes as C

if TYPE_CHECKING:
    from .level.level import Level

SIGNS: int = 24             # different ones
WORDS: int = 60             # of signs, at most
HINT: int = 200             # characters of a hint, at most
LEFT: float = 2.0           # times the distance it is seen from: Sora has gone away
Mark = tuple[int, int]      # what the signs of a text are made from: a number, and how many words


@dataclass
class Reading:
    """A text somebody has in front of them. page: the one Kael is at."""
    eid: int
    text: str
    hint: str = ""
    page: int = 0


# ----- Signs ----- #
def mark(text: str) -> Mark:
    """What to draw the signs of a text from: always the same, and nothing of the text is in it."""
    return int.from_bytes(sha256(text.encode("utf-8")).digest()[:4], "big"), max(1, min(WORDS, len(text.split())))


def signs(seed: int, words: int) -> list[list[int]]:
    """The words of signs of a mark."""
    chance = Random(seed)
    return [[chance.randrange(SIGNS) for _ in range(chance.randint(2, 6))] for _ in range(words)]


# ----- What can be read ----- #
def walk(commands: list[AICommand]) -> Iterator[AICommand]:
    """These commands and those inside their branches."""
    for command in commands:
        yield command
        if command.cmd == "if":
            for branch in ("then", "otherwise"):
                yield from walk([AICommand.from_dict(one) for one in command.kargs.get(branch) or ()])


def written(level: Level, eid: int) -> Reading | None:
    """The text that the script of an entity gives to read when Action is pressed, or None."""
    ai = level.engine.get_component(eid, C.AI)
    if ai is None or not getattr(ai.logic, "reach", 0) or eid in level.ai_errors:
        return None
    for page, called in zip(ai.logic.pages, ai.logic.calls):
        for command in walk(page.commands) if called else ():
            if command.cmd == "read" and command.kargs.get("text"):
                return Reading(eid, str(command.kargs["text"]), str(command.kargs.get("hint") or ""))
    return None


def _away(level: Level, eid: int, other: int) -> float:
    one, two = (level.engine.get_component(who, C.HITBOX).pos for who in (eid, other))
    return one.distance_to(two)


def nearest(level: Level, sora: int) -> int | None:
    """The closest text that Sora could look at."""
    engine = level.engine
    near = sorted((_away(level, eid, sora), eid) for eid in engine.active_with(C.AI, C.HITBOX)
                  if getattr(engine.get_component(eid, C.AI).logic, "reach", 0) > _away(level, eid, sora))
    return next((eid for _, eid in near if written(level, eid) is not None), None)


# ----- What Sora sees ----- #
def look(level: Level, sora: int | None, pressed: bool) -> None:
    """
    One tick of Sora: she opens or closes a text with Action, and also sees what Kael reads.
    sora: None when nobody directs her, or when she cannot look at anything.
    """
    if level.reading is not None:
        level.gazing = None                     # she sees what Kael reads instead
    gazing, engine = level.gazing, level.engine
    if gazing is not None and (sora is None or gazing.eid in engine.absent or _away(level, gazing.eid, sora)
                               > LEFT * engine.get_component(gazing.eid, C.AI).logic.reach):
        level.gazing = gazing = None
    level.glance = None
    if gazing is not None:
        if pressed:
            level.gazing = None
    elif sora is not None and level.reading is None:
        level.glance = nearest(level, sora)
        if pressed and level.glance is not None:
            level.gazing, level.glance = written(level, level.glance), None
    seen = level.gazing or level.reading
    level.signs = None if seen is None else (*mark(seen.text), seen.hint[:HINT])


def close(level: Level) -> None:
    """Nobody reads any more."""
    level.reading = level.gazing = level.signs = level.glance = None
