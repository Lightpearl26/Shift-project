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
    from .ecs_core.engine import Engine
    from .level.level import Level


def in_danger(level: Level, rect: Rect) -> bool:
    """Something that hurts touches a rect."""
    return next(dangers(level, rect), None) is not None


def dangers(level: Level, rect: Rect) -> Iterator[int]:
    """What hurts in a rect. Nobody goes into something solid: it hurts who is against it."""
    engine = level.engine
    for eid in engine.active_with(C.DANGER, C.HITBOX):
        if _points(engine, eid).colliderect(rect):
            yield eid


def _points(engine: Engine, eid: int) -> Rect:
    """Where a danger hurts: all around it when it is solid, otherwise without its safe edges."""
    box, safe = engine.get_component(eid, C.HITBOX).rect, engine.get_component(eid, C.DANGER)
    if pushes.is_solid(engine, eid):
        return box.inflate(2, 2)
    return Rect((box.left + safe.left, box.top + safe.top),
                (max(1, box.w - safe.left - safe.right), max(1, box.h - safe.top - safe.bottom)))


def strike(engine: Engine, level: Level) -> None:
    """Before places change: the dangers that move meet the living on their way, which may be stopped by them."""
    ways = None
    for eid in engine.active_with(C.DANGER, C.NEXTPOSITION, C.HITBOX):
        if ways is None:
            ways = [(one, engine.get_component(one, C.HITBOX).rect, _step(engine, one))
                    for one in engine.active_with(C.NEXTPOSITION, C.HITBOX) if pushes.is_alive(engine, one)]
        points, (x, y), solid = _points(engine, eid), _step(engine, eid), pushes.is_solid(engine, eid)
        for one, rect, (dx, dy) in ways:
            if one == eid or one in level.struck:
                continue
            # solid ones are stopped by each other where they were when the tick began: it is a contact too
            if _meet(points, rect, x - dx, y - dy) or solid and (_meet(points, rect, x, y) or _meet(rect, points, dx, dy)):
                level.struck[one] = eid


def _step(engine: Engine, eid: int) -> tuple[float, float]:
    """How far an entity goes during this tick."""
    old, new = engine.get_component(eid, C.HITBOX).pos, engine.get_component(eid, C.NEXTPOSITION).value
    return new.x - old.x, new.y - old.y


def _meet(moving: Rect, still: Rect, dx: float, dy: float) -> bool:
    """A rect that goes this far touches another one on its way."""
    start, end = 0.0, 1.0
    for low, high, first, last, step in ((moving.left, moving.right, still.left, still.right, dx),
                                         (moving.top, moving.bottom, still.top, still.bottom, dy)):
        if abs(step) < 1e-9:
            if high <= first or low >= last:
                return False
            continue
        near, far = sorted(((first - high) / step, (last - low) / step))
        start, end = max(start, near), min(end, far)
    return start < end


def shut(level: Level, rect: Rect, *but: int) -> bool:
    """Something that stops even Sora, and is not one of these, is in a rect."""
    engine = level.engine
    return any(engine.get_component(eid, C.HITBOX).rect.colliderect(rect)
               for kind in (C.SLIDE, C.CRACKED) for eid in engine.active_with(kind, C.HITBOX)
               if eid not in but and pushes.is_solid(engine, eid))


def hurt(level: Level, eid: int) -> bool:
    """Something hurts an entity, or has met it during the last tick."""
    return eid in level.struck or in_danger(level, level.engine.get_component(eid, C.HITBOX).rect)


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
