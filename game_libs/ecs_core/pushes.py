# -*- coding: utf-8 -*-

"""
game_libs.ecs_core.pushes
___________________________________________________________________________________________________
Description:
    What moves without wanting to: who has been launched, blocks that slide, and those who are in
    the way of something heavy.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from math import ceil, copysign, sqrt
from typing import TYPE_CHECKING

# import game_libs
from .. import config
from .components import EntityProperty
from ..geometry import Rect, Vector2
from ..header import ComponentTypes as C

if TYPE_CHECKING:
    from .engine import Engine
    from ..level.level import Level

LAUNCH: float = 800.0       # px/s: less than a tile per tick, nothing is gone through
HELD: float = 0.35          # seconds during which a launch keeps this speed
BRAKE: float = 900.0        # px/s2 a sliding block loses
FLAT: float = 0.35          # a block sent less up or down than that slides: about 20 degrees
AIR: float = 1.4            # a block is thrown faster by that, for what the air takes back


# ----- What is in the way ----- #
def is_solid(engine: Engine, eid: int) -> bool:
    """An entity stops those that do not go through the others."""
    props = engine.get_component(eid, C.PROPERTIES)
    return eid not in engine.absent and not (props and props.has_all_flags(EntityProperty.PHASABLE))


def solid_at(level: Level, rect: Rect, *but: int) -> bool:
    """A wall, or a solid entity that is not one of these, is in a rect."""
    engine = level.engine
    return level.tilemap.colliderect(rect) or any(
        eid not in but and is_solid(engine, eid) and engine.get_component(eid, C.HITBOX).rect.colliderect(rect)
        for eid in engine.get_entities_with(C.HITBOX))


def occupied(level: Level, eid: int) -> bool:
    """The hero, Sora or a block is in the place of an entity: it cannot become solid there."""
    from .. import partner                                  # it imports the engine
    engine, sora = level.engine, partner.find(level)
    players = level.player.eid, sora.eid if sora is not None else None
    rect = engine.get_component(eid, C.HITBOX).rect
    return any(other != eid and other not in engine.absent
               and (other in players or engine.has_component(other, C.MASS) and is_solid(engine, other) and not is_alive(engine, other))
               and engine.get_component(other, C.HITBOX).rect.colliderect(rect)
               for other in engine.get_entities_with(C.HITBOX))


# ----- Launched ----- #
def launch(level: Level, eid: int, way: Vector2) -> None:
    """Send an entity in a direction, a vector of length 1."""
    engine = level.engine
    state, jump = engine.get_component(eid, C.STATE), engine.get_component(eid, C.JUMP)
    state.remove_flag("ON_GROUND", "WALL_STICKING", "WALL_SLIDING", "JUMPING")
    if jump is not None:
        jump.time_left, jump.forced = 0.0, False
    engine.get_component(eid, C.VELOCITY).value = way * LAUNCH
    level.launched[eid] = [way * LAUNCH, HELD, True]


def _hold_launches(engine: Engine, level: Level, dt: float) -> None:
    """Neither the air nor the weight slow a launch down at first; what it meets does."""
    for eid, one in list(level.launched.items()):
        speed, left, new = one
        now = engine.get_component(eid, C.VELOCITY)
        if not new:
            speed = Vector2(*(want if want * got > 0 and abs(got) > abs(want) / 4 else 0.0
                              for want, got in ((speed.x, now.x), (speed.y, now.y))))
        if left <= 0 or not new and engine.get_component(eid, C.STATE).has_flag("ON_GROUND") or speed.length() < 1:
            del level.launched[eid]
            continue
        now.value = Vector2(speed)
        engine.get_component(eid, C.STATE).add_flag("JUMPING")          # no hold on the walls on the way
        level.launched[eid] = [speed, left - dt, False]


# ----- Pushed ----- #
def pushed_way(engine: Engine, eid: int) -> int:
    """
    Which way something that walks pushes a block: -1, 1, or 0. A block that moves has left the one who
    pushes it by the time it looks for them: it is they who say that they are against it. A corner is no side.
    """
    for other, (left, right, top, bottom) in engine.get_component(eid, C.ENTITYCOLLISION).collided_entities:
        if (left or right) and not (top or bottom) and engine.has_component(other, C.WALK):
            return -1 if right else 1
    for other in engine.active_with(C.WALK, C.ENTITYCOLLISION, C.STATE, C.XDIRECTION):
        way = _pushes(engine, other, eid)
        if way:
            return way
    return 0


def _pushes(engine: Engine, eid: int, block: int) -> int:
    """Which way an entity on the ground walks against a block: -1, 1, or 0."""
    state, way = engine.get_component(eid, C.STATE), engine.get_component(eid, C.XDIRECTION).value
    if not (state.has_flag("ON_GROUND") and state.has_any_flags("WALKING", "RUNNING")):
        return 0
    for other, (left, right, top, bottom) in engine.get_component(eid, C.ENTITYCOLLISION).collided_entities:
        if other == block and not (top or bottom) and (right and way > 0 or left and way < 0):
            return 1 if right else -1
    return 0


def _stop_over_holes(engine: Engine, level: Level, dt: float) -> None:
    """A pushed block does not go past a hole it fits in: it stops over it, and falls."""
    for eid in engine.active_with(C.ENTITYACTION, C.VELOCITY, C.HITBOX, C.STATE):
        velocity = engine.get_component(eid, C.VELOCITY)
        if not engine.get_component(eid, C.STATE).has_flag("MOVING") or not velocity.x:
            continue
        side = 1 if velocity.x > 0 else -1
        hole = _hole(level, eid, engine.get_component(eid, C.HITBOX).rect, side, ceil(abs(velocity.x) * dt))
        if hole is not None:
            velocity.x = side * hole / dt


def follow(engine: Engine, level: Level) -> None:
    """Before places change: who pushes a block stays against it, instead of having to catch it up."""
    for block in engine.active_with(C.ENTITYACTION, C.NEXTPOSITION, C.HITBOX, C.STATE):
        pulsed = engine.get_component(block, C.PULSED)
        if (not engine.get_component(block, C.STATE).has_flag("MOVING")
                or pulsed is not None and (pulsed.flying or pulsed.left or pulsed.goal is not None)):
            continue
        old = engine.get_component(block, C.HITBOX).rect
        new = old.copy()
        new.center = engine.get_component(block, C.NEXTPOSITION).value
        for eid in engine.active_with(C.WALK, C.ENTITYCOLLISION, C.STATE, C.XDIRECTION, C.NEXTPOSITION, C.HITBOX):
            way = _pushes(engine, eid, block)
            if way == 0 or (new.x - old.x) * way <= 0:
                continue
            place = engine.get_component(eid, C.NEXTPOSITION)
            rect = engine.get_component(eid, C.HITBOX).rect.copy()
            rect.center = place.value
            rect.x = new.left - rect.w if way > 0 else new.right
            if not solid_at(level, rect, eid, block):
                place.value = Vector2(rect.center)


# ----- Sliding ----- #
def throw(level: Level, eid: int, way: Vector2) -> None:
    """
    Send a block in a direction, a vector of length 1. On the ground, it slides, less when it is pressed
    down; from below, or while it falls, it goes through the air.
    """
    engine = level.engine
    pulsed, state = engine.get_component(eid, C.PULSED), engine.get_component(eid, C.STATE)
    pulsed.left, pulsed.goal, pulsed.flying = 0.0, None, False
    if state.has_flag("ON_GROUND") and (way.y > -FLAT or _covered(level, eid)):
        pulsed.left = pulsed.distance * (copysign(1, way.x) if abs(way.y) <= FLAT else way.x)
        return
    state.remove_flag("ON_GROUND")
    pulsed.flying = True                # straight up, it rises by about its distance
    engine.get_component(eid, C.VELOCITY).value = way * AIR * sqrt(2 * config.GRAVITY * pulsed.distance)


def _covered(level: Level, eid: int) -> bool:
    """Something keeps a block from going up. What is heavy lifts the living."""
    engine = level.engine
    rect = engine.get_component(eid, C.HITBOX).rect
    light = [one for one in engine.get_entities_with(C.HITBOX) if is_alive(engine, one)
             ] if engine.has_component(eid, C.CRUSHER) else []
    return solid_at(level, Rect(rect.left, rect.top - 2, rect.w, 2), eid, *light)


def _move_blocks(engine: Engine, level: Level, dt: float) -> None:
    for eid in engine.active_with(C.PULSED, C.VELOCITY):
        pulsed, velocity = engine.get_component(eid, C.PULSED), engine.get_component(eid, C.VELOCITY)
        if pulsed.flying and engine.get_component(eid, C.STATE).has_flag("ON_GROUND"):
            pulsed.flying, velocity.x = False, 0.0
        if pulsed.flying or not pulsed.left and pulsed.goal is None:
            continue
        rect = engine.get_component(eid, C.HITBOX).rect
        velocity.x = 0.0
        if not pulsed.left or pulsed.goal is not None and abs(rect.centerx - pulsed.goal) > 1:      # over, or stopped
            pulsed.left, pulsed.goal = 0.0, None
            continue
        side = 1 if pulsed.left > 0 else -1
        step = max(2, round(sqrt(2 * BRAKE * abs(pulsed.left)) * dt))
        step = min(step, round(abs(pulsed.left)))
        hole = _hole(level, eid, rect, side, step)
        if hole is not None:
            step = hole
        pulsed.left = 0.0 if hole is not None or step == 0 else pulsed.left - side * step
        pulsed.goal = rect.centerx + side * step
        velocity.x = side * (step + 0.01) / dt


def _hole(level: Level, eid: int, rect: Rect, side: int, step: int) -> int | None:
    """How far, within a step, a block finds a hole it falls into."""
    size = level.tilemap.tileset.tile_size
    for far in range(1, step + 1):
        x = rect.left + side * far
        if x % size == 0 and not solid_at(level, Rect(x, rect.top + 1, rect.w, rect.h), eid):
            return far
    return None


def drive(engine: Engine, level: Level, dt: float) -> None:
    """Give their speed to those that something sends, once everything else has had its say."""
    if getattr(level, "launched", None):
        _hold_launches(engine, level, dt)
    _stop_over_holes(engine, level, dt)
    _move_blocks(engine, level, dt)


def settle(engine: Engine, level: Level) -> None:
    """
    Before places change: blocks push one another out of the way, which may send one into a wall or into
    another. Each goes only as far as there is room, one after the other.
    """
    blocks = {eid: engine.get_component(eid, C.HITBOX).rect.copy()
              for eid in engine.active_with(C.PULSED, C.HITBOX, C.NEXTPOSITION) if is_solid(engine, eid)}
    for eid, rect in blocks.items():
        place, velocity = engine.get_component(eid, C.NEXTPOSITION), engine.get_component(eid, C.VELOCITY)
        wanted = rect.copy()
        wanted.center = place.value
        if wanted.topleft == rect.topleft:
            continue
        others = [other for one, other in blocks.items() if one != eid and not other.colliderect(rect)]
        for axis in ("y", "x") if wanted.y < rect.y else ("x", "y"):       # over the edge of a step
            way = getattr(wanted, axis) - getattr(rect, axis)
            far = _room(level, rect, axis, way, others)
            setattr(rect, axis, getattr(rect, axis) + far)
            if far != way:
                setattr(velocity, axis, 0.0)
                place.value = Vector2(rect.centerx if axis == "x" else place.value.x,
                                      rect.centery if axis == "y" else place.value.y)
                if axis == "y" and way > 0:
                    engine.get_component(eid, C.STATE).add_flag("ON_GROUND")


def _room(level: Level, rect: Rect, axis: str, way: int, others: list[Rect]) -> int:
    """How much of a way along an axis a rect can go, before the map or one of the others."""
    if way == 0:
        return 0
    sign = 1 if way > 0 else -1
    far = level.tilemap.free_steps(rect, axis, sign, abs(way))
    near, end, low, high = ("left", "right", "top", "bottom") if axis == "x" else ("top", "bottom", "left", "right")
    for other in others:
        if getattr(other, low) < getattr(rect, high) and getattr(rect, low) < getattr(other, high):
            gap = getattr(other, near) - getattr(rect, end) if sign > 0 else getattr(rect, near) - getattr(other, end)
            if gap >= 0:
                far = min(far, gap)
    return sign * far


# ----- Crushed ----- #
def is_alive(engine: Engine, eid: int) -> bool:
    """An entity that something heavy pushes, instead of being stopped by it."""
    return engine.has_component(eid, C.WALK) or engine.has_component(eid, C.FLY)


def shove(engine: Engine, level: Level) -> None:
    """Before places change: what is heavy takes that of the living, who are crushed when they have no other."""
    for heavy in engine.active_with(C.CRUSHER, C.NEXTPOSITION, C.HITBOX):
        old = engine.get_component(heavy, C.HITBOX).rect
        new = old.copy()
        new.center = engine.get_component(heavy, C.NEXTPOSITION).value
        if new.topleft == old.topleft:
            continue
        for eid in engine.active_with(C.NEXTPOSITION, C.HITBOX):
            if is_alive(engine, eid):
                _shove(level, heavy, old, new, eid)


def _shove(level: Level, heavy: int, old: Rect, new: Rect, eid: int) -> None:
    engine = level.engine
    before, place = engine.get_component(eid, C.HITBOX).rect, engine.get_component(eid, C.NEXTPOSITION)
    rect = before.copy()
    rect.center = place.value
    if not new.colliderect(rect) or old.colliderect(before):        # Sora may already be in it: it goes through blocks
        return
    if before.right <= old.left or before.left >= old.right:
        axis, sign, moved = "x", 1 if before.left >= old.right else -1, new.x - old.x
        rect.x = new.right if sign > 0 else new.left - rect.w
    else:
        axis, sign, moved = "y", 1 if before.top >= old.bottom else -1, new.y - old.y
        rect.y = new.bottom if sign > 0 else new.top - rect.h
    whole = level.tilemap.width * level.tilemap.tileset.tile_size
    if rect.left < 0 or rect.right > whole or solid_at(level, rect, heavy, eid):
        if moved * sign > 0:
            level.crushed.add(eid)
        return
    place.value = Vector2(rect.center)
    setattr(engine.get_component(eid, C.VELOCITY), axis, 0.0)
