#-*- coding: utf-8 -*-
# pylint: disable=unused-argument

"""
SHIFT PROJECT libs
____________________________________________________________________________________________________
ECS libs Systems
version : 1.0
____________________________________________________________________________________________________
Contains systems of our game ecs
____________________________________________________________________________________________________
(c) Lafiteau Franck
"""

# import external modules
from __future__ import annotations
from typing import TYPE_CHECKING, NamedTuple
import traceback
from ..geometry import Rect, Vector2

# import config
from .. import config
from .. import logger

# import Intflags from components
from .components import EntityProperty
from . import physics, pushes
from .ai_input import release_ai_keys
from .physics import Body

# import header
from ..header import ComponentTypes as C
from ..level.components import clamp_camera

if TYPE_CHECKING:
    from ..level.level import Level
    from ..ecs_core.engine import Engine
    from ..ecs_core.components import (
        XDirection,
        Velocity,
        State,
        Jump,
        Walk,
        Logic,
        Mass,
        Properties,
        NextPosition,
        Hitbox,
        MapCollision,
        WallSticking,
        CameraFollow,
        Controlled,
        EntityCollision,
        EntityAction
    )
    from ..level.sprite import SpriteSheet


# ----- TileAnimationSystem ----- #
def tile_animation_system(engine: Engine, level: Level, dt: float) -> None:
    """
    System updating animation of the tiles of the level
    """
    level.tilemap.tileset.update_animation(dt)
    for parallax in level.tilemap.parallax:
        if hasattr(parallax, "tm"):
            parallax.tm.tileset.update_animation(dt)


# ----- AiSystem ----- #
def ai_system(engine: Engine, level: Level, dt: float) -> None:
    """
    System calling AI logics for entities. One that fails is stopped, the others go on.
    """
    nav = getattr(level, "nav", None)
    if nav is not None:
        nav.new_tick()
    signals = getattr(level, "signals", None)
    if signals is not None:
        signals.deliver(eid for eid in engine.get_entities_with(C.AI)
                        if eid not in engine.absent or eid in engine.vanished)
    for eid in engine.get_entities_with(C.AI):
        if eid in engine.held or eid in engine.absent and eid not in engine.vanished:
            continue
        ai_comp = engine.get_component(eid, C.AI)
        logic: Logic = ai_comp.logic
        controlled = engine.get_component(eid, C.CONTROLLED)
        if eid in level.ai_errors or controlled is not None and controlled.source == "partner":
            continue
        try:
            logic(eid, engine, level, dt, ai_comp.runtime)
        except Exception as e:      # whatever a script makes a command do
            level.ai_errors[eid] = f"{type(e).__name__}: {e}"
            logger.error(f"AI of entity {eid} stopped: " + traceback.format_exc())
            controlled = engine.get_component(eid, C.CONTROLLED)
            if controlled is not None and controlled.source == "ai":
                release_ai_keys(engine, eid)


# ----- PlayerControlSystem ----- #
def player_control_system(engine: Engine, level: Level, dt: float) -> None:
    """
    System turning controlled entities' input into movement
    """
    for eid in engine.active_with(C.CONTROLLED):
        if not engine.has_component(eid, C.FLY):
            physics.control(Body.view(engine, eid), sound=True)
    for eid in engine.active_with(C.FLY, C.VELOCITY, C.STATE):
        physics.fly(Body.view(engine, eid), dt)


# ----- DragSystem ----- #
def drag_system(engine: Engine, level: Level, dt: float) -> None:
    """
    Apply drag to the velocity
    """
    for eid in engine.active_with(C.MASS):
        physics.drag(Body.view(engine, eid), dt)


# ----- GravitySystem ----- #
def gravity_system(engine: Engine, level: Level, dt: float) -> None:
    """
    Apply gravity to entity velocity
    """
    for eid in engine.active_with(C.STATE): # get all entities
        physics.gravity(Body.view(engine, eid), dt)


# ----- JumpSystem ----- #
def jump_system(engine: Engine, level: Level, dt: float) -> None:
    """
    Apply jump if initiated to entity velocity
    """
    for eid in engine.active_with(C.JUMP, C.MASS):
        physics.jump(Body.view(engine, eid), dt)


# ----- MovementSystem ----- #
def movement_system(engine: Engine, level: Level, dt: float) -> None:
    """
    Apply correctly walking or running initiated before
    """
    for eid in engine.active_with(C.WALK, C.XDIRECTION):
        physics.move(Body.view(engine, eid), dt)


# ----- MovePredictionSystem ----- #
def move_prediction_system(engine: Engine, level: Level, dt: float) -> None:
    """
    update NextPosition component of entity
    """
    pushes.drive(engine, level, dt)
    for eid in engine.active_with(C.NEXTPOSITION):
        physics.predict(Body.view(engine, eid), dt)


# ----- MapCollisionSystem ----- #
def map_collision_system(engine: Engine, level: Level, dt: float) -> None:
    """
    Resolve map collisions of the entity
    """
    for eid in engine.active_with(C.MAPCOLLISION, C.XDIRECTION):
        physics.map_collide(Body.view(engine, eid), level.tilemap, dt)


def _stop_at_side(before: Rect, after: Rect, wall: Rect, next_pos: NextPosition, vel: Velocity) -> None:
    """
    What slides is thin: one who runs into its side, however fast, stays on the side it comes from.
    Changes after, next_pos and vel.
    """
    if after.bottom <= wall.top or after.top >= wall.bottom:
        return
    if before.right <= wall.left < after.right:
        after.x = wall.left - after.w
    elif before.left >= wall.right > after.left:
        after.x = wall.right
    else:
        return
    next_pos.value, vel.x = Vector2(after.center), 0


# ---- EntityCollisionSystem ----- #
FAR: int = 480      # px around the way of an entity where nothing it meets can be missed


class Obstacle(NamedTuple):
    """Something solid, where it is for a whole tick."""
    eid: int
    rect: Rect
    edges: tuple[int, int, int, int]    # left, top, right, bottom
    near: Rect                          # it touches what is in there
    slides: bool
    alive: bool
    whole: bool                         # it stops even what goes through the others


def _obstacles(engine: Engine) -> list[Obstacle]:
    """What stops the entities; nothing of it moves while they are."""
    found = []
    for eid in engine.get_entities_with(C.HITBOX):
        if not pushes.is_solid(engine, eid):
            continue
        rect, slides = engine.get_component(eid, C.HITBOX).rect, engine.has_component(eid, C.SLIDE)
        found.append(Obstacle(eid, rect, (rect.left, rect.top, rect.right, rect.bottom), rect.inflate(2, 2), slides,
                              pushes.is_alive(engine, eid), slides or engine.has_component(eid, C.CRACKED)))
    return found


def entity_collision_system(engine: Engine, level: Level, dt: float) -> None:
    """
    Resolve entity collisions of the entity
    """
    from .. import perils                                   # it imports this package
    entity_ids = list(engine.active_with(C.ENTITYCOLLISION))
    if config.LOG_DEBUG:
        logger.debug(f"[entity_collision_system] Debut, entites a tester: {entity_ids}")
    perils.strike(engine, level)
    obstacles = _obstacles(engine)
    for eid in entity_ids:
        props: Properties = engine.get_component(eid, C.PROPERTIES)
        ghost = props.has_all_flags(EntityProperty.PHASABLE)        # only what stops everybody stops it
        heavy = engine.has_component(eid, C.CRUSHER)                # it pushes the living instead: see shove()
        hitbox: Hitbox = engine.get_component(eid, C.HITBOX)
        next_pos: NextPosition = engine.get_component(eid, C.NEXTPOSITION)
        vel: Velocity = engine.get_component(eid, C.VELOCITY)
        col: EntityCollision = engine.get_component(eid, C.ENTITYCOLLISION)

        # We reset previous collisions
        col.collided_entities.clear()
        col.bottom = False
        col.top = False
        col.left = False
        col.right = False

        test_rect = hitbox.rect.copy()
        test_rect.center = next_pos.value

        first = hitbox.rect
        west, north = min(first.left, test_rect.left) - FAR, min(first.top, test_rect.top) - FAR
        east, south = max(first.right, test_rect.right) + FAR, max(first.bottom, test_rect.bottom) + FAR
        for other_eid, other, (left, top, right, bottom), near, slides, alive, whole in obstacles:
            if left > east or right < west or top > south or bottom < north or other_eid == eid:
                continue
            if heavy and alive or ghost and not whole:
                continue
            if slides:
                _stop_at_side(first, test_rect, other, next_pos, vel)
            if test_rect.colliderect(near):
                if config.LOG_DEBUG:
                    logger.debug(f"[entity_collision_system] Collision detectee entre entite {eid} et entite {other_eid}")
                # Correction stricte AABB pour chaque collision
                dx = (other.centerx - test_rect.centerx)
                dy = (other.centery - test_rect.centery)
                overlap_x = (other.width + test_rect.width) // 2 - abs(dx)
                overlap_y = (other.height + test_rect.height) // 2 - abs(dy)
                if overlap_x > 0 and overlap_y > 0:
                    if overlap_x < overlap_y:
                        # Correction horizontale
                        if dx > 0:
                            test_rect.centerx -= overlap_x
                        else:
                            test_rect.centerx += overlap_x
                        vel.x = 0
                    else:
                        # Correction verticale
                        if dy > 0:
                            test_rect.centery -= overlap_y
                        else:
                            test_rect.centery += overlap_y
                        vel.y = 0
                    # Met a jour la position corrigee
                    next_pos.value = Vector2(test_rect.center)
                # Enregistre la collision a partir de la position corrigee (next_pos)
                entity_rect = hitbox.rect.copy()
                entity_rect.center = next_pos.value
                bottom = entity_rect.bottom <= other.top
                top = entity_rect.top >= other.bottom
                left = entity_rect.left >= other.right
                right = entity_rect.right <= other.left
                col.collided_entities.append(
                    (
                        other_eid,
                        (left, right, top, bottom)
                    )
                )
                col.bottom = col.bottom or bottom
                col.top = col.top or top
                col.left = col.left or left
                col.right = col.right or right

        # Mise a jour des etats apres toutes les collisions
        state: State = engine.get_component(eid, C.STATE)
        if col.bottom:
            state.add_flag("ON_GROUND")
    pushes.settle(engine, level)
    pushes.follow(engine, level)
    pushes.shove(engine, level)


# ----- EntityActionSystem ----- #
def entity_action_system(engine: Engine, level: Level, dt: float) -> None:
    """
    Handle entities actions on collision with other entities
    """
    entity_ids = list(engine.active_with(C.ENTITYCOLLISION, C.ENTITYACTION))
    if config.LOG_DEBUG:
        logger.debug(f"[entity_action_system] Entites a tester: {entity_ids}")
    for eid in entity_ids:
        col: EntityCollision = engine.get_component(eid, C.ENTITYCOLLISION)
        action: EntityAction = engine.get_component(eid, C.ENTITYACTION)
        if config.LOG_DEBUG:
            logger.debug(f"[entity_action_system] eid={eid} collided_entities={col.collided_entities}")
        action(eid, engine, level, dt)


# ----- UpdateHitboxSystem ----- #
def sync_hitbox_system(engine: Engine, level: Level, dt: float) -> None:
    """
    Update hitbox if movement made
    """
    for eid in engine.active_with(C.NEXTPOSITION):
        physics.sync(Body.view(engine, eid))


# ----- CameraSystem ----- #
def camera_system(engine: Engine, level: Level, dt: float) -> None:
    """
    Making camera following the marked entity
    """
    eid = next(engine.get_entities_with(C.CAMERAFOLLOW), None)

    if eid is None or getattr(level, "camera_held", False):
        return

    watched = getattr(level, "watched", None)
    rect: Rect = engine.get_component(eid if watched is None else watched, C.HITBOX).rect
    follow: CameraFollow = engine.get_component(eid, C.CAMERAFOLLOW)

    cam = level.camera
    follow.deadzone.center = cam.pos

    new_cam = cam.pos

    if rect.left < follow.deadzone.left:
        new_cam.x -= follow.deadzone.left - rect.left
    elif rect.right > follow.deadzone.right:
        new_cam.x += rect.right - follow.deadzone.right

    if rect.top < follow.deadzone.top:
        new_cam.y -= follow.deadzone.top - rect.top
    elif rect.bottom > follow.deadzone.bottom:
        new_cam.y += rect.bottom - follow.deadzone.bottom

    # Smooth follow
    t = min(dt * follow.damping, 1.0)
    cam.pos = clamp_camera(cam.pos.lerp(new_cam, t), cam.size, level.tilemap)


# ----- AnimationSystem ----- #
def animation_system(engine: Engine, level: Level, dt: float) -> None:
    """
    Update entities sprites if they have one
    """
    level.player.sprite.update(level.player.eid, dt)
    for entity in level.entities:
        sprite: SpriteSheet = entity.sprite
        eid: int = entity.eid
        if sprite:
            sprite.update(eid, dt)
