# -*- coding: utf-8 -*-

"""ecs_core.ai.action
___________________________________________________________________________________________________
The Action key: which entity answers when the player presses it.
___________________________________________________________________________________________________
(c) Lafiteau Franck 2026
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...level.level import Level


@dataclass
class ActionKey:
    """
    ActionKey object: the entities of a level and the Action key

    Attributes:
        - near (int | None): The entity that would answer now; it shows a sign.
        - asked (int | None): The one called by a press, during this tick only.
        - answering (set[int]): Those whose situation goes on until the end of its actions.
    """
    near: int | None = None
    asked: int | None = None
    answering: set[int] = field(default_factory=set)


def distance_to_player(level: Level, eid: int) -> float:
    """Distance between the centres of an entity and of the player."""
    hero, own = (level.engine.get_component(one, "Hitbox").pos for one in (level.player.eid, eid))
    return hero.distance_to(own)


def look(level: Level) -> int | None:
    """The nearest entity that a press would make do something else, or None."""
    engine, found = level.engine, []
    for eid in engine.active_with("AI", "Hitbox"):
        ai = engine.get_component(eid, "AI")
        reach = getattr(ai.logic, "reach", 0)
        controlled = engine.get_component(eid, "Controlled")
        if controlled is not None and controlled.source == "partner":
            continue                    # a player directs it
        if not reach or eid in level.ai_errors or eid in level.action.answering:
            continue
        distance = distance_to_player(level, eid)
        if distance < reach:
            found.append((distance, eid, ai))
    for _, eid, ai in sorted(found, key=lambda one: one[:2]):
        try:
            if _answers(level, eid, ai):
                return eid
        except Exception:               # the script is stopped, with the reason, when it runs
            continue
    return None


def _answers(level: Level, eid: int, ai) -> bool:
    def page() -> int:
        return ai.logic.page_for(eid, level.engine, level, ai.runtime)

    usual = page()
    level.action.asked = eid
    try:
        asked = page()
    finally:
        level.action.asked = None
    return asked not in (usual, -1) and ai.logic.calls[asked]
