#-*- coding: utf-8 -*-

"""
SHIFT PROJECT libs
____________________________________________________________________________________________________
ECS libs Physics
version : 1.0
____________________________________________________________________________________________________
Physics stages of one entity, shared by the ECS systems and by offline simulation
(pathfinding, trajectory prediction). The systems loop over entities and call these stages on a
live view of the components; step() replays a whole physics tick on a detached copy.
____________________________________________________________________________________________________
(c) Lafiteau Franck
"""

# import external modules
from __future__ import annotations
from copy import deepcopy
from dataclasses import dataclass, field
from math import cos, sin, radians
from typing import TYPE_CHECKING, Optional

# import config
from .. import config

from .components import EntityProperty
from ..geometry import Vector2
from ..header import KAEL, SORA, ComponentTypes as C
from ..managers.event import KeyState
from ..managers.audio import AudioManager

if TYPE_CHECKING:
    from .engine import Engine
    from .components import (
        Hitbox, Velocity, NextPosition, State, Properties, XDirection, Walk, Jump, Mass,
        MapCollision, WallSticking, Fly
    )
    from ..level.tilemap import TilemapData


# ----- Body ----- #
@dataclass
class Body:
    """
    Physics components of one entity (None when the entity lacks the component)
    """
    hitbox: Hitbox
    vel: Velocity
    next_pos: NextPosition
    state: State
    props: Properties
    xdir: Optional[XDirection] = None
    walk: Optional[Walk] = None
    jump: Optional[Jump] = None
    mass: Optional[Mass] = None
    col: Optional[MapCollision] = None
    wstick: Optional[WallSticking] = None
    keys: dict[str, KeyState] = field(default_factory=dict)
    fly: Optional[Fly] = None

    @classmethod
    def view(cls, engine: Engine, eid: int) -> Body:
        """
        Body sharing the live components of entity eid
        """
        get = engine.get_component
        controlled = get(eid, C.CONTROLLED)
        return cls(
            get(eid, C.HITBOX), get(eid, C.VELOCITY), get(eid, C.NEXTPOSITION),
            get(eid, C.STATE), get(eid, C.PROPERTIES), get(eid, C.XDIRECTION),
            get(eid, C.WALK), get(eid, C.JUMP), get(eid, C.MASS), get(eid, C.MAPCOLLISION),
            get(eid, C.WALLSTICKING), controlled.key_state if controlled else {}, get(eid, C.FLY)
        )

    @classmethod
    def from_engine(cls, engine: Engine, eid: int) -> Body:
        """
        Detached copy of the physics components of entity eid
        """
        return cls.view(engine, eid).copy()

    def copy(self) -> Body:
        """
        Deep copy of the body
        """
        return deepcopy(self)


# ----- Inputs ----- #
def key_states(prev: frozenset[str], cur: frozenset[str]) -> dict[str, KeyState]:
    """
    Key states of the held keys cur, knowing the keys held on the previous tick
    """
    return {key: KeyState.HELD if key in prev else KeyState.PRESSED for key in cur}


# ----- Stages ----- #
def control(body: Body, sound: bool = False) -> None:
    """
    Turn the held keys into movement flags and jump requests
    """
    xdir, state, jump, keys = body.xdir, body.state, body.jump, body.keys
    if jump is not None and jump.forced:
        jump = None     # a scripted jump runs to its end whatever the keys
    if jump is not None and state.has_flag("CAN_JUMP"):
        if keys.get("JUMP") == KeyState.PRESSED:
            if state.has_flag("ON_GROUND"):
                jump.time_left = jump.duration
                jump.direction = 90.0
            if state.has_flag("WALL_STICKING") or state.has_flag("WALL_SLIDING"):
                jump.time_left = jump.duration
                if xdir.value == 1.0:
                    jump.direction = 120.0
                    xdir.value = -1.0
                else:
                    jump.direction = 60.0
                    xdir.value = 1.0
            if sound:
                AudioManager.play_se("JUMP", position=tuple(body.hitbox.pos))
        else:
            jump.time_left = 0.0

    if jump is not None and state.has_flag("JUMPING") \
            and not keys.get("JUMP") in (KeyState.HELD, KeyState.PRESSED):
        jump.time_left = 0.0

    if state.has_flag("CAN_MOVE"):
        if keys.get("RIGHT") == KeyState.HELD:
            xdir.value = 1.0
            state.add_flag("RUNNING")

        elif keys.get("LEFT") == KeyState.HELD:
            xdir.value = -1.0
            state.add_flag("RUNNING")

        else:
            state.remove_flag("RUNNING")


def fly(body: Body, dt: float) -> None:
    """
    Fly the way the script or the held keys ask, taking and losing speed smoothly
    """
    asked, body.fly.aim = body.fly.aim, None
    if asked is None:
        way = {key: 1 if body.keys.get(key) else 0 for key in ("LEFT", "RIGHT", "UP", "DOWN")}
        asked = Vector2(way["RIGHT"] - way["LEFT"], way["DOWN"] - way["UP"])
        if asked.length() > 1:
            asked = asked * (1 / asked.length())
    velocity = body.vel.value
    velocity = velocity + (asked * body.fly.speed - velocity) * min(1.0, body.fly.response * dt)
    body.vel.value = velocity if velocity.length() > 1 else Vector2(0, 0)
    if body.xdir is not None and abs(asked.x) > 0.1:
        body.xdir.value = 1.0 if asked.x > 0 else -1.0
    (body.state.add_flag if asked.length() > 0.2 else body.state.remove_flag)("RUNNING")


def drag(body: Body, dt: float) -> None:
    """
    Apply drag to the velocity
    """
    state, vel = body.state, body.vel
    if body.fly is not None or state.has_flag("NO_DRAG") or body.props.has_all_flags(EntityProperty.FLOATING):
        return

    if state.has_flag("ON_GROUND"):
        coef = 10.0
    elif state.has_flag("WALL_SLIDING"):
        coef = 20.0
    else:
        coef = 5.0

    drag_factor = 1.0 - coef * config.DRAG_BASE * dt * body.mass.value
    drag_factor = max(0.0, min(1.0, drag_factor))  # Clamp pour eviter l'inversion

    vel.value *= drag_factor

    if vel.value.length() < 0.01:
        vel.value = Vector2(0, 0)


def gravity(body: Body, dt: float) -> None:
    """
    Apply gravity to the velocity
    """
    if (body.fly is not None or body.props.has_all_flags(EntityProperty.FLOATING)
            or body.state.has_flag("IGNORE_GRAVITY")):
        return
    body.vel.y += config.GRAVITY * dt


def jump(body: Body, dt: float) -> None:
    """
    Apply the jump force while a jump is running
    """
    jmp, vel, state = body.jump, body.vel, body.state
    if jmp.time_left > 0:
        state.remove_flag("CAN_JUMP")
        state.add_flag("JUMPING")
        jmp.time_left -= dt
        t = radians(jmp.direction)
        force = jmp.strength * Vector2(cos(t), -sin(t))
        vel.value += force / body.mass.value * dt
    else:
        jmp.forced = False
        state.remove_flag("JUMPING")
        if not state.has_flag("CAN_JUMP"):
            state.add_flag("FALLING")
        else:
            state.remove_flag("FALLING")


def move(body: Body, dt: float) -> None:
    """
    Apply walking or running initiated before
    """
    if body.fly is not None:
        return
    state, walk = body.state, body.walk
    coef = 1.0 if state.has_flag("ON_GROUND") else 0.3
    if state.has_flag("CAN_MOVE"):
        speed = 0.0
        if state.has_flag("WALKING"):
            speed = walk.walk_speed
        elif state.has_flag("RUNNING"):
            speed = walk.run_speed
        body.vel.x += body.xdir.value * coef * speed * dt


def predict(body: Body, dt: float) -> None:
    """
    Update the next position from the velocity
    """
    body.next_pos.value = body.hitbox.pos + body.vel.value * dt


def _wall_contact(body: Body, facing: float, dt: float) -> None:
    """
    Wall sticking then sliding when pressing against a wall in the air
    """
    state, col, wstick = body.state, body.col, body.wstick
    if body.xdir.value == facing and not (col.top or col.bottom) and not state.has_flag("JUMPING"):
        if wstick is not None:
            if not state.has_any_flags("WALL_SLIDING", "WALL_STICKING"):
                state.add_flag("WALL_STICKING")
                wstick.time_left = wstick.duration
                body.vel.y = 0
            else:
                if wstick.time_left > 0:
                    wstick.time_left -= dt
                else:
                    state.remove_flag("WALL_STICKING")
                    state.add_flag("WALL_SLIDING")


def map_collide(body: Body, tilemap: TilemapData, dt: float) -> None:
    """
    Resolve collisions with the tilemap and update contact flags
    """
    hitbox, next_pos, vel, col, state = body.hitbox, body.next_pos, body.vel, body.col, body.state

    who = KAEL if body.fly is None else SORA        # the walls of Sora stop all that flies

    # First we reset previous collisions
    col.reset()

    # Then we apply AABB collisions system
    d = next_pos.value - hitbox.pos
    test_rect = hitbox.rect.copy()
    test_rect.center = hitbox.pos + d

    if tilemap.colliderect(test_rect, who):
        # On cherche la distance maximale sans collision sur chaque axe separement
        temp_rect = hitbox.rect.copy()
        temp_rect.center = hitbox.pos
        # (the same as moving pixel by pixel until a collision, computed directly)
        dx = d.x
        if dx != 0:
            step_x = 1 if dx > 0 else -1
            temp_rect.x += step_x * tilemap.free_steps(temp_rect, "x", step_x, int(abs(dx)), who)
        dy = d.y
        if dy != 0:
            step_y = 1 if dy > 0 else -1
            temp_rect.y += step_y * tilemap.free_steps(temp_rect, "y", step_y, int(abs(dy)), who)
        test_rect = temp_rect

        # Si toujours collision (cas extreme), on annule le mouvement
        if tilemap.colliderect(test_rect, who):
            test_rect = hitbox.rect.copy()

    # Now that collisions are resolved we check for boundary collisions
    touching = tilemap.touch(test_rect, who)
    for direction in ["left", "right", "top", "bottom"]:
        setattr(col, direction, touching[direction])

    # We update next_pos with adjusted value
    next_pos.value = Vector2(test_rect.center)

    # We update entity state according to collisions
    if col.right:
        vel.x = 0
        _wall_contact(body, 1.0, dt)
    elif col.left:
        vel.x = 0
        _wall_contact(body, -1.0, dt)
    else:
        state.remove_flag("WALL_SLIDING", "WALL_STICKING")

    if col.bottom:
        vel.y = 0
        state.add_flag("ON_GROUND")
    else:
        state.remove_flag("ON_GROUND")

    if col.top:
        vel.y = 60.0 if body.fly is None else 0.0


def sync(body: Body) -> None:
    """
    Move the hitbox to the resolved next position
    """
    body.hitbox.pos = body.next_pos.value


# ----- Whole tick ----- #
def step(body: Body, keys: dict[str, KeyState], tilemap: TilemapData, dt: float,
         sound: bool = False) -> None:
    """
    Replay one physics tick of a controlled body, in config.SYSTEM_PRIORITY order
    (entity collisions excluded)
    """
    body.keys = keys
    control(body, sound)
    if body.mass is not None:
        drag(body, dt)
    gravity(body, dt)
    if body.jump is not None and body.mass is not None:
        jump(body, dt)
    if body.walk is not None and body.xdir is not None:
        move(body, dt)
    predict(body, dt)
    if body.col is not None and body.xdir is not None:
        map_collide(body, tilemap, dt)
    sync(body)


__all__ = ["Body", "key_states", "control", "drag", "gravity", "jump", "move", "predict",
           "map_collide", "sync", "step"]
