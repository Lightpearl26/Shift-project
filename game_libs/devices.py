# -*- coding: utf-8 -*-

"""
game_libs.devices
___________________________________________________________________________________________________
Description:
    What the scripts of a level set going: active entities, countdowns, and the bodies that slide.
    Which lever opens which door is for the scripts. All this waits while a scene is played.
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
from .ecs_core.components import EntityProperty
from .geometry import Rect, Vector2
from .header import ComponentTypes as C
from .managers.audio import AudioManager

if TYPE_CHECKING:
    from .ecs_core.components import Slide
    from .ecs_core.engine import Engine
    from .level.level import Level

MOVE: float = 0.5           # seconds a door takes to open or to close
LIP: int = 6                # px of an open door that are still seen
EDGE: int = 12              # px under a door that is closing where one is only pushed aside
HURRY: float = 0.15         # seconds between two ticks of a countdown about to end


# ----- For the scripts ----- #
def is_on(level: Level, id: str) -> bool:
    """The entity called id is there, and active."""
    entity = level.find(id)
    return entity is not None and entity.eid in level.engine.switched and entity.eid not in level.engine.absent


def weighed(level: Level, eid: int) -> bool:
    """The hero or a block is on an entity. Sora is light, and so is what floats."""
    engine, rect = level.engine, level.engine.get_component(eid, C.HITBOX).rect.inflate(-EDGE, 0)
    return any(other != eid and (other == level.player.eid or _is_block(level, other) and not _floats(engine, other))
               and engine.get_component(other, C.HITBOX).rect.colliderect(rect)
               for other in engine.active_with(C.HITBOX, C.MASS))


def _floats(engine: Engine, eid: int) -> bool:
    props = engine.get_component(eid, C.PROPERTIES)
    return props is not None and props.has_all_flags(EntityProperty.FLOATING)


def _is_block(level: Level, eid: int) -> bool:
    return pushes.is_solid(level.engine, eid) and not pushes.is_alive(level.engine, eid)


# ----- Each tick ----- #
def tick(level: Level, dt: float) -> None:
    """Everything has moved: the countdowns go on, then what slides."""
    for eid in [eid for eid in level.engine.timers if eid not in level.engine.held]:
        _count(level, eid, level.engine.timers[eid], dt)
    for eid in level.engine.active_with(C.SLIDE, C.HITBOX):
        _slide(level, eid, level.engine.get_component(eid, C.SLIDE), dt)


def _say(level: Level, eid: int, sound: str, volume: float = 1.0) -> None:
    AudioManager.play_se(sound, volume, position=tuple(level.engine.get_component(eid, C.HITBOX).pos))


def _count(level: Level, eid: int, timer: list[float], dt: float) -> None:
    """A countdown ticks, faster and faster; it is forgotten once over."""
    timer[0], timer[2] = timer[0] - dt, timer[2] - dt
    away = eid in level.engine.absent
    if timer[0] <= 0 or away and eid not in level.engine.vanished:
        del level.engine.timers[eid]
    elif timer[2] <= 0 and not away:
        timer[2] = max(HURRY, min(1.0, timer[0] / 5))
        _say(level, eid, "Cursor", 0.6)


# ----- What slides ----- #
def _slide(level: Level, eid: int, door: Slide, dt: float) -> None:
    """Bring a door closer to where it should be; its top never moves."""
    box = level.engine.get_component(eid, C.HITBOX)
    if door.full == 0:
        door.full, door.top = box.size[1], box.rect.top
    now, step = box.size[1], ceil(door.full * dt / MOVE)
    opening = door.open
    new = max(min(LIP, door.full), now - step) if opening else min(door.full, now + step)
    solid = pushes.is_solid(level.engine, eid)
    if new > now and solid:
        new = max(now, _stopped(level, eid, box.rect, new))
    if new == now:
        door.moving = False
        return
    if opening and not door.moving:
        _say(level, eid, "Bars_Raise")
    door.moving = True
    if new > now:
        if solid:
            _press_down(level, eid, Rect(box.rect.x, door.top, box.rect.w, new))
        if new == door.full:
            _say(level, eid, "Bars_Hit")
    box.size, box.pos = (box.size[0], new), Vector2(box.pos.x, door.top + new / 2)


def _stopped(level: Level, door: int, rect: Rect, height: int) -> int:
    """How long a door can get before it lies on something that holds it."""
    engine, whole = level.engine, Rect(rect.x, rect.y, rect.w, height)
    players = level.player.eid, getattr(partner.find(level), "eid", None)
    for eid in engine.get_entities_with(C.HITBOX):
        if eid != door and eid not in players and pushes.is_solid(engine, eid):
            other = engine.get_component(eid, C.HITBOX).rect
            if other.colliderect(whole):
                height = min(height, other.top - rect.top)
    return height


def _press_down(level: Level, door: int, rect: Rect) -> None:
    """A closing door takes the place of the players: they go down, or aside from its edge, or are crushed."""
    engine = level.engine
    for player in (level.player, partner.find(level)):
        if player is None or player.eid in engine.absent or player.eid in engine.held:
            continue
        box = engine.get_component(player.eid, C.HITBOX)
        old = box.rect
        if not old.colliderect(rect):
            continue
        under, right = old.copy(), old.centerx > rect.centerx
        under.y = rect.bottom
        aside = old.copy()
        aside.x = rect.right if right else rect.left - old.w
        places = [under] if abs(aside.x - old.x) > EDGE else [aside, under]
        free = next((place for place in places if not pushes.solid_at(level, place, door, player.eid)), None)
        if free is None:
            level.crushed.add(player.eid)
            continue
        box.pos = Vector2(box.pos.x + free.x - old.x, box.pos.y + free.y - old.y)
        engine.get_component(player.eid, C.NEXTPOSITION).value = Vector2(box.pos)
        if free is under:
            velocity = engine.get_component(player.eid, C.VELOCITY)
            velocity.y = max(0.0, velocity.y)


# ----- On another computer ----- #
def picture(level: Level, eid: int) -> list[float]:
    """
    What a screen shows of an entity besides its place: active, look (-1: its usual one), seconds left
    of a countdown and in all, height of what slides. Empty when there is nothing to say.
    """
    engine, slides = level.engine, level.engine.has_component(eid, C.SLIDE)
    left, whole = engine.timers.get(eid, (0, 0))[:2]
    values = [int(eid in engine.switched), engine.looks.get(eid, -1), round(left, 2), round(whole, 2),
              engine.get_component(eid, C.HITBOX).size[1] if slides else 0]
    return [] if values == [0, -1, 0, 0, 0] else values


def show(level: Level, eid: int, values: list[float]) -> None:
    """Put an entity in the state of a picture. ValueError when it cannot be."""
    on, look, left, whole, height = values or (0, -1, 0, 0, 0)
    engine = level.engine
    (engine.switched.add if on else engine.switched.discard)(eid)
    engine.looks.pop(eid, None)
    engine.timers.pop(eid, None)
    if look >= 0:
        engine.looks[eid] = int(look)
    if left > 0:
        engine.timers[eid] = [left, whole, 0.0]
    if engine.has_component(eid, C.SLIDE):
        if not 0 < height <= config.CAMERA_SIZE[1] * 10:
            raise ValueError("it does not slide so")
        box = engine.get_component(eid, C.HITBOX)
        box.size = box.size[0], int(height)
