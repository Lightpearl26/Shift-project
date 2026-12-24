# -*- coding: utf-8 -*-

"""
game_libs.spawning
___________________________________________________________________________________________________
Description:
    The entities that scripts make while a level is played: put at a place, or launched. They have
    no name, and are forgotten once gone: when they have vanished, or have left the map.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from dataclasses import dataclass
from typing import TYPE_CHECKING

# import game_libs
from . import logger
from .assets_registry import AssetsRegistry
from .ecs_core import pushes
from .ecs_core.components import EntityProperty
from .geometry import Rect, Vector2
from .header import KAEL, SORA, ComponentTypes as C

if TYPE_CHECKING:
    from .level.entity import EntityData
    from .level.level import Level

MOST: int = 32              # at once in a level
PLAYERS: tuple[str, ...] = ("player", "Acolyte")        # types that are never made: there is one of each
WAYS: dict[str, tuple[float, float]] = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}
GAP: int = 2                # px between who launches and what is launched: they do not touch
SPEEDS: tuple[float, float] = (10.0, 700.0)             # px/s: short enough steps to go through nothing


@dataclass
class Birth:
    """
    Birth object: an entity asked for during a tick, made at the end of it

    Attributes:
        - kind (str): Its type.
        - by (int): Who asks for it.
        - place (Vector2 | None): Where its centre should be; None: that of who asks.
        - way (Vector2 | None): Where it is launched, a vector of length 1; None: it is only put there.
        - speed (float): px/s when it is launched.
    """
    kind: str
    by: int
    place: Vector2 | None = None
    way: Vector2 | None = None
    speed: float = 0.0


# ----- For the scripts ----- #
def check_kind(kind: str, thrown: bool = False) -> None:
    """ValueError when a type cannot be made, or launched."""
    if kind in PLAYERS:
        raise ValueError(f"[{kind}] cannot be made")
    parts = AssetsRegistry.load_blueprint(kind).components
    if "Hitbox" not in parts:
        raise ValueError(f"[{kind}] has no body")
    if thrown and ("Fly" in parts or "Velocity" not in parts):
        raise ValueError(f"[{kind}] cannot be launched")


def direction(level: Level, eid: int, name: str) -> Vector2:
    """A direction of the scripts, a vector of length 1."""
    engine = level.engine
    side = engine.get_component(eid, C.XDIRECTION)
    ahead = Vector2(-1 if side is not None and side.value < 0 else 1, 0)
    if name == "ahead":
        return ahead
    if name == "player":
        way = engine.get_component(level.player.eid, C.HITBOX).pos - engine.get_component(eid, C.HITBOX).pos
        return way / way.length() if way.length() >= 1 else ahead
    if name not in WAYS:
        raise ValueError(f"unknown direction {name}")
    return Vector2(WAYS[name])


# ----- Each tick ----- #
def tick(level: Level) -> None:
    """Make what was asked for during the tick, then forget those that are gone."""
    births, level.births = level.births, []
    for birth in births:
        if sum(one.made > 0 for one in level.entities) >= MOST:
            if not level.crowded:
                logger.warning(f"[{birth.kind}] not made: there are {MOST} already")
            level.crowded = True
            break
        level.crowded = False
        _make(level, birth)
    for entity in [one for one in level.entities if one.made and _over(level, one)]:
        forget(level, entity)


def _make(level: Level, birth: Birth) -> None:
    engine, entity = level.engine, None
    known = set(engine.get_entities_with())
    try:
        source = engine.get_component(birth.by, C.HITBOX)
        entity = AssetsRegistry.new_entity(engine, {"name": birth.kind})
        place = _beside(level, entity.eid, birth) if birth.way is not None else \
            _around(level, entity.eid, birth.place or Vector2(source.pos))
        if place is not None:
            _put(level, entity, birth, place)
            return
    except Exception as e:                      # whatever a damaged file causes: the game goes on without it
        logger.error(f"[{birth.kind}] not made: {type(e).__name__}: {e}")
    for eid in set(engine.get_entities_with()) - known:
        engine.forget(eid)


def _put(level: Level, entity: EntityData, birth: Birth, place: Vector2) -> None:
    from .cinematic.stage import move           # the physics import this module, through the scripts
    engine, entity.made = level.engine, entity.eid
    move(level, entity.eid, tuple(place))
    if birth.way is not None:
        engine.get_component(entity.eid, C.VELOCITY).value = birth.way * birth.speed
        side, pulsed = engine.get_component(entity.eid, C.XDIRECTION), engine.get_component(entity.eid, C.PULSED)
        if side is not None and abs(birth.way.x) > 0.01:
            side.value = 1.0 if birth.way.x > 0 else -1.0
        if pulsed is not None:                  # nobody pushes a block that is in the air
            pulsed.flying = True
    level.entities.append(entity)


def _around(level: Level, eid: int, wanted: Vector2) -> Vector2 | None:
    """The nearest free place; something solid is not made in who is there."""
    from .cinematic.stage import free_place
    engine = level.engine
    engine.get_component(eid, C.HITBOX).pos = Vector2(wanted)
    solid = pushes.is_solid(engine, eid)
    return free_place(level, eid, (lambda rect: not _taken(level, eid, rect)) if solid else None)


def _taken(level: Level, eid: int, rect: Rect) -> bool:
    engine = level.engine
    return any(other != eid and other not in engine.absent
               and (pushes.is_solid(engine, other) or pushes.is_alive(engine, other))
               and engine.get_component(other, C.HITBOX).rect.colliderect(rect)
               for other in engine.get_entities_with(C.HITBOX))


def _beside(level: Level, eid: int, birth: Birth) -> Vector2 | None:
    """In front of who launches; None when a wall, a door or a block is there."""
    engine, way = level.engine, birth.way
    own, new = engine.get_component(birth.by, C.HITBOX), engine.get_component(eid, C.HITBOX)
    far = min(((a + b) / 2 + GAP) / abs(part) for a, b, part in zip(own.size, new.size, way) if abs(part) > 1e-6)
    new.pos = Vector2(own.pos) + way * far
    who = SORA if engine.has_component(eid, C.FLY) else KAEL
    # one who stands there is hurt, if it is a danger; otherwise there is no room
    alive = [one for one in engine.get_entities_with(C.HITBOX) if pushes.is_alive(engine, one)] \
        if engine.has_component(eid, C.DANGER) else []
    if level.tilemap.colliderect(new.rect, who) or (
            pushes.is_solid(engine, eid) and pushes.solid_at(level, new.rect, eid, birth.by, *alive)):
        return None
    return new.pos


# ----- Gone ----- #
def _over(level: Level, entity: EntityData) -> bool:
    """An entity made by a script has vanished, its script being over, or has left the map."""
    engine, eid = level.engine, entity.eid
    if any(text is not None and text.eid == eid for text in (level.reading, level.gazing)):
        return False                            # somebody reads it
    if eid in engine.absent and not engine.vanished.get(eid):
        return True
    rect, props = engine.get_component(eid, C.HITBOX).rect, engine.get_component(eid, C.PROPERTIES)
    size = level.tilemap.tileset.tile_size
    floats = props is not None and props.has_all_flags(EntityProperty.FLOATING)
    return (rect.right <= 0 or rect.left >= level.tilemap.width * size or rect.top >= level.tilemap.height * size
            or rect.bottom <= 0 and floats)     # the others fall again


def forget(level: Level, entity: EntityData) -> None:
    """Take an entity out of a level: nothing remembers it."""
    from .rendering.entity_renderer import EntityRenderer
    eid, engine = entity.eid, level.engine
    level.entities[:] = [one for one in level.entities if one is not entity]
    engine.forget(eid)
    for body in engine.get_entities_with(C.ENTITYCOLLISION):
        touched = engine.get_component(body, C.ENTITYCOLLISION).collided_entities
        touched[:] = [one for one in touched if one[0] != eid]
    level.struck = {one: by for one, by in level.struck.items() if eid not in (one, by)}
    for kept in (level.launched, level.ai_errors, level.signals.heard, level.signals.answering):
        kept.pop(eid, None)
    level.action.answering.discard(eid)
    level.action.near = None if level.action.near == eid else level.action.near
    level.action.asked = None if level.action.asked == eid else level.action.asked
    level.glance = None if level.glance == eid else level.glance
    EntityRenderer._last_pos.pop(eid, None)
    AssetsRegistry.forget_entity(eid)
