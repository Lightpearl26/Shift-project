#-*- coding: utf-8 -*-

"""
SHIFT PROJECT libs
____________________________________________________________________________________________________
ECS libs AI input
version : 1.0
____________________________________________________________________________________________________
AI-driven entities play through a Controlled component, exactly like the player: these helpers
write their held keys as PRESSED / HELD key states.
____________________________________________________________________________________________________
(c) Lafiteau Franck
"""

# import external modules
from __future__ import annotations
from typing import TYPE_CHECKING

from ..header import ComponentTypes as C
from .physics import key_states

if TYPE_CHECKING:
    from .engine import Engine


def set_ai_keys(engine: Engine, eid: int, held: frozenset[str]) -> None:
    """
    Hold exactly the keys `held` this tick (adds an AI Controlled component if missing)
    """
    controlled = engine.get_component(eid, C.CONTROLLED)
    if controlled is None:
        engine.add_component(eid, C.CONTROLLED, {"source": "ai"})
        controlled = engine.get_component(eid, C.CONTROLLED)
    controlled.key_state = key_states(controlled.prev_held, held)
    controlled.prev_held = frozenset(held)


def release_ai_keys(engine: Engine, eid: int) -> None:
    """
    Release every key held by the AI
    """
    set_ai_keys(engine, eid, frozenset())
