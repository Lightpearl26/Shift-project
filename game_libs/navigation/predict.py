# -*- coding: utf-8 -*-

"""navigation.predict
___________________________________________________________________________________________________
Short look-ahead simulations: where an airborne body lands, where a running body stops.
___________________________________________________________________________________________________
(c) Lafiteau Franck 2026
"""

from __future__ import annotations
from math import ceil
from typing import TYPE_CHECKING

from ..ecs_core import physics
from ..geometry import Vector2
from ..managers.event import KeyState

if TYPE_CHECKING:
    from ..ecs_core.physics import Body
    from ..level.tilemap import TilemapData

# longest look-ahead (ticks) when waiting for a body to stop
MAX_STOP_TICKS = 40


def predict_landing(body: Body, tilemap: TilemapData, dt: float, max_time: float = 1.5) -> Vector2 | None:
    """Position where body lands if it keeps holding its current keys, None past max_time."""
    sim = body.copy()
    keys = {key: KeyState.HELD for key, state in sim.keys.items() if state}
    for _ in range(ceil(max_time / dt)):
        physics.step(sim, keys, tilemap, dt)
        if sim.state.has_flag("ON_GROUND"):
            return Vector2(sim.hitbox.pos)
    return None


def stop_x(body: Body, tilemap: TilemapData, dt: float) -> float:
    """x where body comes to rest if every key is released now."""
    sim = body.copy()
    for _ in range(MAX_STOP_TICKS):
        if abs(sim.vel.x) < 1.0:
            break
        physics.step(sim, {}, tilemap, dt)
    return sim.hitbox.pos.x
