# -*- coding: utf-8 -*-

"""
game_libs.partner
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Sora, the character of the second player: the first Acolyte of a level, directed by its script
    until a player takes it. Who directs it is read in the level itself, so that nothing has to
    follow when the level changes.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING

# import game_libs
from . import logger, perils
from .assets_registry import AssetsRegistry
from .geometry import Rect, Vector2
from .header import SORA, ComponentTypes as C

if TYPE_CHECKING:
    from .level.entity import EntityData
    from .level.level import Level

KIND: str = "Acolyte"       # blueprint of Sora
SOURCE: str = "partner"     # of the keys of Sora, once a player directs it
BESIDE: int = 56            # px between the centres of Sora and of the hero: no tile fits between them
ABOVE: int = 24             # px it is made above the hero
STUNNED: float = 2.0        # seconds it stays put after being hurt
NEEDED: tuple[C, ...] = (C.HITBOX, C.NEXTPOSITION, C.VELOCITY, C.STATE, C.PROPERTIES)


# ----- Who it is ----- #
def find(level: Level) -> EntityData | None:
    """Sora, when the level has one."""
    return next((entity for entity in level.entities if entity.kind == KIND), None)


def directed(level: Level) -> int | None:
    """The entity id of Sora while a player directs it."""
    sora = find(level)
    controlled = sora and level.engine.get_component(sora.eid, C.CONTROLLED)
    return sora.eid if controlled and controlled.source == SOURCE else None


def beside_hero(level: Level, eid: int) -> Vector2:
    """A free place for an entity next to the hero, or that of the hero."""
    hero = level.engine.get_component(level.player.eid, C.HITBOX).pos
    rect = level.engine.get_component(eid, C.HITBOX).rect.copy()
    width = level.tilemap.width * level.tilemap.tileset.tile_size
    for dx in (-BESIDE, BESIDE):
        rect.center = (round(hero.x + dx), round(hero.y - ABOVE))
        if rect.left >= 0 and rect.right <= width and not level.tilemap.colliderect(rect, SORA) \
                and not perils.in_danger(level, rect) and not perils.shut(level, rect):
            return Vector2(rect.center)
    return Vector2(hero)


def rejoin(level: Level, eid: int) -> None:
    """Put an entity beside the hero at once: it is not drawn on the way."""
    from .cinematic.stage import move           # the physics import this module, through the managers
    from .rendering.entity_renderer import EntityRenderer
    move(level, eid, beside_hero(level, eid))
    EntityRenderer._last_pos.pop(eid, None)


def summon(level: Level) -> EntityData | None:
    """Sora, made next to the hero when the level has none. None when it cannot be made."""
    sora, engine = find(level), level.engine
    if sora is not None:
        return sora
    known = set(engine.get_entities_with())
    try:
        sora = AssetsRegistry.new_entity(engine, {"name": KIND})
        rejoin(level, sora.eid)
    except Exception as e:                      # whatever a damaged file causes: the game goes on without it
        logger.error(f"[{KIND}] not made: {type(e).__name__}: {e}")
        for eid in set(engine.get_entities_with()) - known:
            engine.remove_entity(eid)
        return None
    level.entities.append(sora)
    return sora


# ----- Who directs it ----- #
def take(level: Level) -> bool:
    """A player directs Sora from now on. False when it is not there, or hidden."""
    sora = summon(level)
    if (sora is None or sora.eid in level.engine.absent
            or not all(level.engine.has_component(sora.eid, one) for one in NEEDED)):
        return False
    if directed(level) is None:
        _hand_over(level, sora.eid, SOURCE)
    return True


def give_back(level: Level) -> None:
    """The script of Sora directs it again, from its first action."""
    eid = directed(level)
    if eid is not None:
        _hand_over(level, eid, "ai")


def _hand_over(level: Level, eid: int, source: str) -> None:
    """Change who directs an entity; nothing the last one had started goes on."""
    from .cinematic.stage import restart        # as in rejoin()
    engine = level.engine
    if engine.has_component(eid, C.AI):
        restart(level, eid)
    if not engine.has_component(eid, C.CONTROLLED):
        engine.add_component(eid, C.CONTROLLED, {})
    controlled = engine.get_component(eid, C.CONTROLLED)
    controlled.source, controlled.key_state, controlled.prev_held = source, {}, frozenset()
    jump, state = engine.get_component(eid, C.JUMP), engine.get_component(eid, C.STATE)
    if jump is not None:
        jump.time_left, jump.forced = 0.0, False
    if state is not None:
        state.remove_flag("WALKING", "RUNNING")


# ----- Hurt ----- #
def stun(level: Level) -> None:
    """Something has hurt Sora: its light goes out, and it does not move for a while."""
    sora = find(level)
    if sora is None or sora.eid in level.engine.held:
        return
    level.stunned = STUNNED
    level.engine.held.add(sora.eid)
    level.engine.get_component(sora.eid, C.VELOCITY).value = Vector2(0, 0)
    level.engine.get_component(sora.eid, C.STATE).add_flag("FREEZED")


def wake(level: Level) -> None:
    """Sora comes back beside the hero, when it was stunned."""
    if level.stunned <= 0:
        return
    sora, level.stunned = find(level), 0.0
    level.engine.held.discard(sora.eid)
    level.engine.get_component(sora.eid, C.STATE).remove_flag("FREEZED")
    rejoin(level, sora.eid)


# ----- Two players ----- #
def keep_on_map(level: Level) -> None:
    """Once everything has moved: Sora flies wherever it wants, but not out of the map."""
    eid = directed(level)
    if eid is None or eid in level.engine.absent:
        return
    size, hitbox = level.tilemap.tileset.tile_size, level.engine.get_component(eid, C.HITBOX)
    whole, rect = Rect((0, 0), (level.tilemap.width * size, level.tilemap.height * size)), hitbox.rect.copy()
    velocity = level.engine.get_component(eid, C.VELOCITY)
    for axis in ("x", "y"):
        out = _overflow(rect, whole, axis)
        if out:
            setattr(rect, axis, getattr(rect, axis) + out)
            if getattr(velocity, axis) * out < 0:
                setattr(velocity, axis, 0.0)
    if rect.topleft != hitbox.rect.topleft:
        hitbox.pos = Vector2(rect.center)
        level.engine.get_component(eid, C.NEXTPOSITION).value = Vector2(rect.center)


def in_view(level: Level, eid: int) -> bool:
    """An entity is whole in the picture."""
    rect, view = level.engine.get_component(eid, C.HITBOX).rect, level.camera.rect
    return not _overflow(rect, view, "x") and not _overflow(rect, view, "y")


def _overflow(rect: Rect, view: Rect, axis: str) -> int:
    """Pixels to move a rect by along an axis to have it inside another one."""
    low, high = ("left", "right") if axis == "x" else ("top", "bottom")
    before, after = getattr(view, low) - getattr(rect, low), getattr(view, high) - getattr(rect, high)
    return int(before) if before > 0 else int(after) if after < 0 else 0
