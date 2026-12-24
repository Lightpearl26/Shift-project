# -*- coding: utf-8 -*-

"""
game_libs.perils
___________________________________________________________________________________________________
Description:
    What can go wrong or right in a place of a level: spikes, the void under the map, the way out.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING, Iterator

# import game_libs
from .ecs_core import pushes
from .geometry import Rect
from .header import ComponentTypes as C

if TYPE_CHECKING:
    from .level.level import Level


def in_danger(level: Level, rect: Rect) -> bool:
    """Something that hurts touches a rect."""
    return next(dangers(level, rect), None) is not None


def dangers(level: Level, rect: Rect) -> Iterator[int]:
    """What hurts in a rect. Nobody goes into something solid: it hurts who is against it."""
    engine = level.engine
    for eid in engine.active_with(C.DANGER, C.HITBOX):
        box, safe = engine.get_component(eid, C.HITBOX).rect, engine.get_component(eid, C.DANGER)
        points = Rect((box.left + safe.left, box.top + safe.top),
                      (max(1, box.w - safe.left - safe.right), max(1, box.h - safe.top - safe.bottom)))
        if pushes.is_solid(engine, eid):
            points = points.inflate(2, 2)
        if points.colliderect(rect):
            yield eid


def shut(level: Level, rect: Rect, *but: int) -> bool:
    """Something that stops even Sora, and is not one of these, is in a rect."""
    engine = level.engine
    return any(engine.get_component(eid, C.HITBOX).rect.colliderect(rect)
               for kind in (C.SLIDE, C.CRACKED) for eid in engine.active_with(kind, C.HITBOX)
               if eid not in but and pushes.is_solid(engine, eid))


def hurt(level: Level, eid: int) -> bool:
    """Something hurts an entity."""
    return in_danger(level, level.engine.get_component(eid, C.HITBOX).rect)


def fallen(level: Level, eid: int) -> bool:
    """An entity is whole under the map."""
    return level.engine.get_component(eid, C.HITBOX).rect.top >= level.tilemap.height * level.tilemap.tileset.tile_size


def way_out(level: Level, eid: int) -> str | None:
    """The level where the way out that an entity is in leads: "" for none; None when it is in no way out."""
    engine = level.engine
    middle = engine.get_component(eid, C.HITBOX).rect.inflate(-24, 0)      # not from its edge
    for one in engine.active_with(C.EXIT, C.HITBOX):
        if engine.get_component(one, C.HITBOX).rect.colliderect(middle):
            return engine.get_component(one, C.EXIT).level
    return None
