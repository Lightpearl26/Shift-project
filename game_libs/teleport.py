# -*- coding: utf-8 -*-

"""
game_libs.teleport
___________________________________________________________________________________________________
Description:
    Put an entity somewhere else at once, in the same level.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING

# import game_libs
from . import partner, perils
from .geometry import Vector2
from .header import ComponentTypes as C

if TYPE_CHECKING:
    from .level.level import Level


def place(level: Level, eid: int, point: tuple[float, float]) -> None:
    """
    Put the centre of an entity at a point, or as near as the walls and the doors let it. Sora comes
    with the hero. ValueError when there is no room around: the entity stays where it was.
    """
    from .cinematic.stage import free_place, move           # the physics import the managers
    box = level.engine.get_component(eid, C.HITBOX)
    old = Vector2(box.pos)
    move(level, eid, point)
    free = free_place(level, eid, lambda rect: not perils.shut(level, rect, eid))
    if free is None:
        move(level, eid, old)
        raise ValueError(f"no room at {point[0]:g} {point[1]:g}")
    move(level, eid, free)
    sora = partner.find(level)
    if eid == level.player.eid and sora is not None and sora.eid not in level.engine.absent:
        partner.rejoin(level, sora.eid)


def at_once(level: Level, eid: int, point: tuple[float, float]) -> None:
    """place(), seen at once: nothing is drawn on the way."""
    from .ecs_core.systems import camera_system
    from .managers.display import DisplayManager
    from .rendering.entity_renderer import EntityRenderer
    from .rendering.level_renderer import LevelRenderer
    place(level, eid, point)
    if eid not in (level.player.eid, level.watched):
        EntityRenderer._last_pos.pop(eid, None)
        return
    camera_system(level.engine, level, 1e9)
    LevelRenderer.forget()
    DisplayManager.reset_history()
