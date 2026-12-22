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
from . import logger
from .assets_registry import AssetsRegistry
from .ecs_core.ai.components import Idle
from .geometry import Vector2
from .header import ComponentTypes as C

if TYPE_CHECKING:
    from .level.entity import EntityData
    from .geometry import Rect
    from .level.level import Level

KIND: str = "Acolyte"       # blueprint of Sora
SOURCE: str = "partner"     # of the keys of Sora, once a player directs it
BESIDE: int = 56            # px between the centres of Sora and of the hero: no tile fits between them
GROUND: int = 8             # px below a place where there has to be a floor
AWAY: float = 2.0           # seconds out of the picture before Sora comes back next to the hero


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
    """A free place with a floor for an entity next to the hero, or that of the hero."""
    hero = level.engine.get_component(level.player.eid, C.HITBOX).pos
    rect = level.engine.get_component(eid, C.HITBOX).rect.copy()
    width = level.tilemap.width * level.tilemap.tileset.tile_size
    for dx in (-BESIDE, BESIDE):
        rect.center = (round(hero.x + dx), round(hero.y))
        if (rect.left >= 0 and rect.right <= width and not level.tilemap.colliderect(rect)
                and level.tilemap.free_steps(rect, "y", 1, GROUND) < GROUND):
            return Vector2(rect.center)
    return Vector2(hero)


def summon(level: Level) -> EntityData | None:
    """Sora, made next to the hero when the level has none. None when it cannot be made."""
    sora, engine = find(level), level.engine
    if sora is not None:
        return sora
    from .cinematic.stage import move           # the physics import this module, through the managers
    from .ecs_core.physics import Body
    known = set(engine.get_entities_with())
    try:
        sora = AssetsRegistry.new_entity(engine, {"name": KIND})
        move(level, sora.eid, beside_hero(level, sora.eid))
        ai = engine.get_component(sora.eid, C.AI)
        if level.nav is not None and ai is not None and not isinstance(ai.logic, Idle):
            level.nav.graph_for(Body.from_engine(engine, sora.eid))     # may take seconds, the first time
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
    if sora is None or sora.eid in level.engine.absent:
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
    from .cinematic.stage import restart        # as in summon()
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


# ----- Two players ----- #
class Leash:
    """Leash object: keeps Sora in the picture, which follows the hero."""

    def __init__(self) -> None:
        self._away: float = 0.0         # seconds spent out of the picture

    def hold(self, level: Level, dt: float) -> None:
        """Once everything has moved: the edges of the picture push Sora, but not through a wall."""
        eid = directed(level)
        if eid is None or eid in level.engine.absent:
            self._away = 0.0
            return
        hitbox, view = level.engine.get_component(eid, C.HITBOX), level.camera.rect
        velocity = level.engine.get_component(eid, C.VELOCITY)
        rect = hitbox.rect.copy()
        for axis in ("x", "y"):
            asked = _overflow(rect, view, axis)
            if not asked:
                continue
            sign = 1 if asked > 0 else -1
            setattr(rect, axis, getattr(rect, axis) + sign * level.tilemap.free_steps(rect, axis, sign, abs(asked)))
            if getattr(velocity, axis) * sign < 0:
                setattr(velocity, axis, 0.0)
        if rect.topleft != hitbox.rect.topleft:
            hitbox.pos = Vector2(rect.center)
            level.engine.get_component(eid, C.NEXTPOSITION).value = Vector2(rect.center)
        self._away = self._away + dt if _overflow(rect, view, "x") or _overflow(rect, view, "y") else 0.0
        if self._away >= AWAY:
            from .cinematic.stage import move       # as in summon()
            move(level, eid, beside_hero(level, eid))
            self._away = 0.0


def _overflow(rect: Rect, view: Rect, axis: str) -> int:
    """Pixels to move a rect by along an axis to have it in the view."""
    low, high = ("left", "right") if axis == "x" else ("top", "bottom")
    before, after = getattr(view, low) - getattr(rect, low), getattr(view, high) - getattr(rect, high)
    return int(before) if before > 0 else int(after) if after < 0 else 0
