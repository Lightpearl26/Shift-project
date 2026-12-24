# -*- coding: utf-8 -*-

"""
game_libs.pulse
___________________________________________________________________________________________________
Description:
    The impulse of Sora: all around it at once, it launches the hero, sends the blocks away and
    breaks what is cracked. Walls and doors stop it. Then it has to recharge.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from math import ceil
from typing import TYPE_CHECKING

# import game_libs
from . import config, partner
from .ecs_core import pushes
from .geometry import Rect, Vector2
from .header import ComponentTypes as C
from .managers.audio import AudioManager

if TYPE_CHECKING:
    from .level.level import Level

NAME: str = "pulse"         # in Level.recharge
KEY: str = "PULSE"          # the action that starts it
RAY: int = 4                # px between two points looked at, on the way to something


def ready(level: Level) -> bool:
    """Sora is there, awake, and has recharged."""
    sora = partner.find(level)
    return (sora is not None and sora.eid not in level.engine.absent and level.stunned <= 0
            and level.recharge.get(NAME, 0.0) <= 0)


def tick(level: Level, dt: float) -> None:
    """Time goes by for the recharge and the ring."""
    for name, left in list(level.recharge.items()):
        level.recharge[name] = max(0.0, left - dt)
    if level.ring is not None:
        x, y, age = level.ring
        level.ring = (x, y, age + dt) if age + dt < config.PULSE_RING else None


def release(level: Level) -> bool:
    """The impulse, now. False when it is not ready."""
    if not ready(level):
        return False
    engine, sora = level.engine, partner.find(level).eid
    centre = Vector2(engine.get_component(sora, C.HITBOX).pos)
    level.recharge[NAME], level.ring = config.PULSE_RECHARGE, (centre.x, centre.y, 0.0)
    AudioManager.play_se("Boulder", position=tuple(centre))
    touched = [eid for eid in engine.get_entities_with(C.HITBOX)        # all chosen before anything moves or breaks
               if eid not in engine.absent and reaches(level, centre, engine.get_component(eid, C.HITBOX).rect)]
    for eid in touched:
        place = Vector2(engine.get_component(eid, C.HITBOX).pos)
        if eid == level.player.eid:
            pushes.launch(level, eid, away(centre, place))
        elif engine.has_component(eid, C.CRACKED):
            engine.absent.add(eid)
            AudioManager.play_se("Crate_Break", position=tuple(place))
        elif engine.has_component(eid, C.PULSED):
            pushes.throw(level, eid, away(centre, place))
    return True


def away(centre: Vector2, place: Vector2) -> Vector2:
    """Where the impulse sends what is at a place: a vector of length 1, up when Sora is right there."""
    way = place - centre
    return way * (1 / way.length()) if way.length() > 1 else Vector2(0, -1)


def reaches(level: Level, centre: Vector2, rect: Rect) -> bool:
    """The impulse gets to a rect: near enough, and neither a wall nor a door on the way."""
    near = Vector2(min(max(centre.x, rect.left), rect.right - 1), min(max(centre.y, rect.top), rect.bottom - 1))
    if near.distance_to(centre) > config.PULSE_REACH:
        return False
    return any(_clear(level, centre, end) for end in (near, Vector2(rect.center)))


def _clear(level: Level, start: Vector2, end: Vector2) -> bool:
    count = max(1, ceil(start.distance_to(end) / RAY))
    doors = [level.engine.get_component(eid, C.HITBOX).rect for eid in level.engine.active_with(C.SLIDE, C.HITBOX)
             if pushes.is_solid(level.engine, eid)]
    points = [Rect(int(point.x), int(point.y), 1, 1)
              for point in (start.lerp(end, i / count) for i in range(count + 1))]
    return not any(level.tilemap.colliderect(point) or any(door.colliderect(point) for door in doors)
                   for point in points)
