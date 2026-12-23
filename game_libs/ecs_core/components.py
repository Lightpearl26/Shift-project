# -*- coding: utf-8 -*-

"""
SHIFT PROJECT libs
____________________________________________________________________________________________________
ECS libs Components
version : 1.1
____________________________________________________________________________________________________
Contains components of our game ecs
____________________________________________________________________________________________________
(c) Lafiteau Franck
"""

# importing external modules
from __future__ import annotations
from typing import Any, Optional
from enum import IntFlag, auto
from dataclasses import dataclass, field
from ..geometry import Rect, Vector2

# import configs
from .. import config

# import ai structures
from .ai import components as ai
from .actions import ENTITY_ACTIONS


# ----- Base class ----- #
class Component:
    """
    Base Instance for all ecs components
    """
    @classmethod
    def from_dict(cls, data: dict) -> "Component":
        """
        Create a new component from a dict
        """
        return cls(**data)


# ----- Enums ----- #
class EntityProperty(IntFlag):
    """
    Flag of all entity current properties
    """
    NONE: int = 0
    PHASABLE: int = auto()
    FLOATING: int = auto()


class EntityState(IntFlag):
    """
    Flag of all entity current states
    """
    NONE: int = 0

    # positionnal states
    ON_GROUND: int = auto()
    WALL_STICKING: int = auto()
    CROUCHING: int = auto()
    HANGING: int = auto()

    # movement states
    WALKING: int = auto()
    RUNNING: int = auto()
    JUMPING: int = auto()
    DASHING: int = auto()
    CLIMBING: int = auto()
    FALLING: int = auto()
    WALL_SLIDING: int = auto()

    # status states
    FREEZED: int = auto()
    SLOWED: int = auto()
    SHIELDED: int = auto()
    HURTED: int = auto()
    INVISIBLE: int = auto()

    # combined states
    IGNORE_GRAVITY: int = ON_GROUND | WALL_STICKING | FREEZED | DASHING | HANGING
    CAN_JUMP: int = ON_GROUND | WALL_STICKING | WALL_SLIDING | HANGING | CLIMBING
    CAN_MOVE: int = ON_GROUND | FALLING | HANGING | CLIMBING | JUMPING
    MOVING: int = WALKING | RUNNING | JUMPING | DASHING | FALLING | WALL_SLIDING | CLIMBING
    NO_DRAG: int = CROUCHING | WALL_STICKING | DASHING | HANGING | FREEZED | CLIMBING


# ----- Physic Components ----- #
@dataclass
class Velocity(Component):
    """
    Velocity of the Entity
    """
    value: Vector2

    @classmethod
    def from_dict(cls, data: dict[str, float]) -> Velocity:
        x = data.get("x", 0.0)
        y = data.get("y", 0.0)
        return cls(Vector2(x, y))

    @property
    def x(self: Velocity) -> float:
        """
        X coordinate
        """
        return self.value.x

    @x.setter
    def x(self: Velocity, value: float) -> None:
        self.value.x = value

    @property
    def y(self: Velocity) -> float:
        """
        Y coordinate
        """
        return self.value.y

    @y.setter
    def y(self: Velocity, value: float) -> None:
        self.value.y = value


@dataclass
class Mass(Component):
    """
    Mass of the Entity
    """
    value: float = 1.0


@dataclass
class XDirection(Component):
    """
    The direction the Entity is facing (-1.0 for left and 1.0 for right)
    """
    value: float = 1.0


@dataclass
class Hitbox(Component):
    """
    Hitbox of the Entity
    """
    pos: Vector2
    size: tuple[int, int]

    @classmethod
    def from_dict(cls, data: dict[str, float | int]) -> Hitbox:
        x = data.get("x", 0.0)
        y = data.get("y", 0.0)
        width = data.get("width", 0)
        height = data.get("height", 0)
        return cls(Vector2(x, y), (width, height))

    @property
    def rect(self: Hitbox) -> Rect:
        """
        Get the Rect of the hitbox
        """
        topleft = self.pos - Vector2(self.size[0]/2, self.size[1]/2)
        return Rect(topleft, self.size)

    @rect.setter
    def rect(self: Hitbox, value: Rect) -> None:
        self.pos = Vector2(value.center)
        self.size = value.size

    def _get_prop(self: Hitbox, prop: str) -> float | Vector2:
        """
        Get a rect property of the Hitbox and convert it
        """
        p = getattr(self.rect, prop, None)
        if p and isinstance(p, int | float):
            return float(p)
        if p and isinstance(p, tuple):
            return Vector2(p)
        raise AttributeError(f"Attribut {prop} doesn't exists")

    def _set_prop(self: Hitbox, prop: str, value: float | Vector2) -> None:
        """
        Set a Rect property of the Hitbox
        """
        rect = self.rect
        setattr(rect, prop, value)
        self.pos = Vector2(rect.center)
        self.size = rect.size

    top = property(lambda obj, p="top": Hitbox._get_prop(obj, p),
                   lambda obj, value, p="top": Hitbox._set_prop(obj, p, value),
                   doc="Hitbox Rect top property")
    bottom = property(lambda obj, p="bottom": Hitbox._get_prop(obj, p),
                      lambda obj, value, p="bottom": Hitbox._set_prop(obj, p, value),
                      doc="Hitboc Rect bottom property")
    left = property(lambda obj, p="left": Hitbox._get_prop(obj, p),
                    lambda obj, value, p="left": Hitbox._set_prop(obj, p, value),
                    doc="Hitbox Rect left property")
    right = property(lambda obj, p="right": Hitbox._get_prop(obj, p),
                     lambda obj, value, p="right": Hitbox._set_prop(obj, p, value),
                     doc="Hitbox rect right property")
    center = property(lambda obj, p="center": Hitbox._get_prop(obj, p),
                      lambda obj, value, p="center": Hitbox._set_prop(obj, p, value),
                      doc="Hitbox Rect center property")
    centerx = property(lambda obj, p="centerx": Hitbox._get_prop(obj, p),
                       lambda obj, value, p="centerx": Hitbox._set_prop(obj, p, value),
                       doc="Hitbox rect centerx property")
    centery = property(lambda obj, p="centery": Hitbox._get_prop(obj, p),
                       lambda obj, value, p="centery": Hitbox._set_prop(obj, p, value),
                       doc="Hitbox rect centery property")
    topleft = property(lambda obj, p="topleft": Hitbox._get_prop(obj, p),
                       lambda obj, value, p="topleft": Hitbox._set_prop(obj, p, value),
                       doc="Hitbox rect topleft property")
    topright = property(lambda obj, p="topright": Hitbox._get_prop(obj, p),
                        lambda obj, value, p="topright": Hitbox._set_prop(obj, p, value),
                        doc="=Hitbox rect topright property")
    bottomleft = property(lambda obj, p="bottomleft": Hitbox._get_prop(obj, p),
                          lambda obj, value, p="bottomleft": Hitbox._set_prop(obj, p, value),
                          doc="Hitbox Rect bottomleft property")
    bottomright = property(lambda obj, p="bottomright": Hitbox._get_prop(obj, p),
                           lambda obj, value, p="bottomright": Hitbox._set_prop(obj, p, value),
                           doc="Hitbox Rect bottomright property")
    width = property(lambda obj, p="width": Hitbox._get_prop(obj, p),
                     lambda obj, value, p="width": Hitbox._set_prop(obj, p, value),
                     doc="Hitbox Rect width property")
    height = property(lambda obj, p="height": Hitbox._get_prop(obj, p),
                      lambda obj, value, p="height": Hitbox._set_prop(obj, p, value),
                      doc="Hitbox Rect height property")


@dataclass
class NextPosition(Component):
    """
    Estimated position of the Entity after applying velocity
    """
    value: Vector2

    @classmethod
    def from_dict(cls, data: dict[str, float]) -> NextPosition:
        x = data.get("x", 0.0)
        y = data.get("y", 0.0)
        return cls(Vector2(x, y))

    @property
    def x(self: NextPosition) -> float:
        """
        X coordinate
        """
        return self.value.x

    @x.setter
    def x(self: NextPosition, value: float) -> None:
        self.value.x = value

    @property
    def y(self: NextPosition) -> float:
        """
        Y coordinate
        """
        return self.value.y

    @y.setter
    def y(self: NextPosition, value: float) -> None:
        self.value.y = value


# ----- Flags Components ----- #
# flag name -> int value (plain int operations are far cheaper than IntFlag ones)
_STATE_VALUES: dict[str, int] = {name: member.value for name, member in EntityState.__members__.items()}



def _state_value(flag: str) -> int:
    try:
        return _STATE_VALUES[flag]
    except KeyError:
        raise AttributeError(f"Unknown entity state {flag!r}") from None

@dataclass
class State(Component):
    """
    Current State of the Entity (flags stored as a plain int of EntityState values)
    """
    flags: int = 0

    def __post_init__(self: State) -> None:
        self.flags = int(self.flags)

    def add_flag(self: State, *flags: str) -> None:
        """
        Add states to the current flags
        """
        for flag in flags:
            self.flags |= _state_value(flag)

    def remove_flag(self: State, *flags: str) -> None:
        """
        Remove states from the current flags
        """
        for flag in flags:
            self.flags &= ~_state_value(flag)

    def has_flag(self: State, *flags: str) -> bool:
        """
        Do same as has_all_flags but with str reference of flags
        """
        current = self.flags
        try:
            for flag in flags:
                if not current & _STATE_VALUES[flag]:
                    return False
        except KeyError:
            _state_value(flag)      # raises the AttributeError
        return True

    def has_all_flags(self: State, *flags: EntityState) -> bool:
        """
        Test if Entity has all states listed
        """
        return all(self.flags & int(flag) for flag in flags)

    def has_any_flags(self: State, *flags: str) -> bool:
        """
        Test if Entity has any of the states listed
        """
        return any(self.flags & _state_value(flag) for flag in flags)


@dataclass
class Properties(Component):
    """
    Current Properties of the Entity
    """
    flags: int = 0

    def __post_init__(self: Properties) -> None:
        self.flags = int(self.flags)

    def add_flag(self: Properties, *flags: EntityProperty) -> None:
        """
        Add properties to the current flags
        """
        for flag in flags:
            self.flags |= int(flag)

    def remove_flag(self: Properties, *flags: EntityProperty) -> None:
        """
        Remove properties from the current flags
        """
        for flag in flags:
            self.flags &= ~int(flag)

    def has_all_flags(self: Properties, *flags: EntityProperty) -> bool:
        """
        Test if Entity has all properties listed
        """
        return all(self.flags & int(flag) for flag in flags)

    def has_any_flags(self: Properties, *flags: EntityProperty) -> bool:
        """
        Test if Entity has any of the properties listed
        """
        return any(self.flags & int(flag) for flag in flags)


# ----- Control Components ----- #
@dataclass
class Controlled(Component):
    """
    Entity is controlled by a player
    """
    key_state: dict[str, dict[str, bool]]
    source: str = "player"                      # "player" (input devices), "partner" (second player) or "ai"
    prev_held: frozenset = frozenset()          # keys the AI held on the previous tick

    @classmethod
    def from_dict(cls, data: dict) -> Controlled:
        key_state = data.get("key_state", {})
        return cls(key_state, data.get("source", "player"))


@dataclass
class AI(Component):
    """
    Ai of the Entity
    """
    _ai_state: dict[str, any]
    logic: ai.Logic = ai.Idle()
    runtime: any = None
    # progress of running commands (timers, latched targets); cleared on page change
    _cmd_state: dict[Any, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict) -> AI:
        from .ai.runtime import AIRuntime
        logic_name = data.get("name", "Idle")
        args = data.get("args", {})
        runtime = AIRuntime()
        
        # Support pour les scripts AI via {"name": "AIPageLogic", "script": "script_name", "args": {...}}
        if logic_name == "AIPageLogic" and "script" in data:
            from ..assets_registry import AssetsRegistry
            script_name = data["script"]
            # Charge le script depuis l'assets_registry
            parsed_script = AssetsRegistry.load_ai_script(script_name)
            # Decode en AIPageLogic avec substitution des arguments
            pages = ai.decode_ai_script_dict(parsed_script, args)
            logic = ai.AIPageLogic(pages=pages)
            return cls(logic=logic, _ai_state={}, runtime=runtime)
        
        # Fallback: methode originale (pour AIPageLogic direct ou autres Logic)
        logic_cls = getattr(ai, logic_name)
        logic = logic_cls(**args)
        return cls(logic=logic, _ai_state={}, runtime=runtime)


# ----- Action timers Components ----- #
@dataclass
class Jump(Component):
    """
    Jumping timer informations
    """
    direction: float = 0.0 # °
    strength: float = config.JUMP_STRENGTH
    duration: float = config.JUMP_DURATION
    time_left: float = 0.0
    forced: bool = False    # started by a script command: full jump, not cut by the jump key


@dataclass
class WallSticking(Component):
    """
    Wallsticking timer informations
    """
    time_left: float = 0.0
    duration: float = config.WALLSTICK_DURATION


@dataclass
class Walk(Component):
    """
    Movement informations
    """
    walk_speed: float = config.WALK_SPEED
    run_speed: float = config.RUN_SPEED


@dataclass
class Fly(Component):
    """
    Entity that flies: no gravity, and the four directions instead of walking and jumping
    """
    speed: float = 420.0            # px/s
    response: float = 8.0           # how fast it takes the speed asked: part of the way in 1 / response s
    rejoin: bool = False            # following the player, it comes back beside them when left behind
    aim: Optional[Vector2] = None   # asked by a script for the next tick, 1 being the full speed


# ----- Place Components ----- #
@dataclass
class Danger(Component):
    """
    Entity that hurts who touches it, except along its edges: pixels where it does not
    """
    left: int = 0
    top: int = 0
    right: int = 0
    bottom: int = 0


@dataclass
class Exit(Component):
    """
    Way out of the level. level: the next one; empty when the game ends there
    """
    level: str = ""


@dataclass
class Water(Component):
    """
    Puddle, only seen: it shows what is above it
    """


@dataclass
class Leak(Component):
    """
    Crack that lets a drop fall from time to time, only seen
    """
    every: float = 2.2              # s


# ----- Block Components ----- #
@dataclass
class Pulsed(Component):
    """
    Block that the impulse of Sora sends away: it slides, or is thrown when that comes from below
    """
    distance: float = 192.0         # px
    left: float = 0.0               # still to go, to the left when negative
    goal: Optional[int] = None      # where it should be after the last tick: elsewhere, something stopped it
    flying: bool = False            # thrown, and not back on the ground yet


@dataclass
class Cracked(Component):
    """
    Entity that stops everybody, even those that go through the others, until the impulse breaks it
    """


@dataclass
class Crusher(Component):
    """
    Heavy entity: moving, it pushes the living, and crushes them against what is behind them
    """


@dataclass
class Slide(Component):
    """
    Solid body that goes into its ceiling and comes down again, for doors: it stops everybody, a block
    holds it, and it crushes. Something else, a script, says when it opens.
    """
    open: bool = False
    full: int = 0                   # px it is high once closed, and where its top is: known from the first tick
    top: int = 0
    moving: bool = False


# ----- Collision box Components ----- #
@dataclass
class CameraFollow(Component):
    """
    Tag an entity to be followed by camera
    """
    deadzone: Rect
    damping: float = config.CAMERA_DAMPING

    @classmethod
    def from_dict(cls, data: dict) -> CameraFollow:
        size = data.get("deadzone", (0, 0))
        damping = data.get("damping", config.CAMERA_DAMPING)
        return cls(Rect((0, 0), size), damping)


@dataclass
class EntityCollision(Component):
    """
    Collision box with other entities
    """
    collided_entities: list[tuple[int, tuple[bool, bool, bool, bool]]]
    left: bool = False
    right: bool = False
    top: bool = False
    bottom: bool = False

    @classmethod
    def from_dict(cls, data: dict) -> EntityCollision:
        return cls([], False, False, False, False)

    @property
    def topleft(self: EntityCollision) -> bool:
        """
        State of collision in topleft
        """
        return self.left and self.top

    @property
    def topright(self: EntityCollision) -> bool:
        """
        State of collision in topright
        """
        return self.right and self.top

    @property
    def bottomleft(self: EntityCollision) -> bool:
        """
        State of collision in bottomleft
        """
        return self.left and self.bottom

    @property
    def bottomright(self: EntityCollision) -> bool:
        """
        State of collision in bottomright
        """
        return self.right and self.bottom

    @property
    def colliding(self: EntityCollision) -> bool:
        """
        State of entity collision
        """
        return any((self.left, self.right, self.top, self.bottom))

    def reset(self: EntityCollision) -> None:
        """
        Reset all collisions to False
        """
        self.left = False
        self.right = False
        self.top = False
        self.bottom = False
        self.collided_entities = []


@dataclass
class MapCollision(Component):
    """
    Collision box with Tilemap
    """
    left: bool = False
    right: bool = False
    top: bool = False
    bottom: bool = False

    @property
    def topleft(self) -> bool:
        """
        State of topleft collision
        """
        return self.left and self.top

    @property
    def topright(self) -> bool:
        """
        State of topright collision
        """
        return self.right and self.top

    @property
    def bottomleft(self) -> bool:
        """
        State of bottomleft collision
        """
        return self.left and self.bottom

    @property
    def bottomright(self) -> bool:
        """
        State of bottomright collision
        """
        return self.right and self.bottom

    @property
    def colliding(self) -> bool:
        """
        State of collision
        """
        return any((self.left, self.right, self.top, self.bottom))

    def reset(self) -> None:
        """
        Reset all collisions to False
        """
        self.left = False
        self.right = False
        self.top = False
        self.bottom = False


# ----- EntityAction Component ----- #
@dataclass
class EntityAction(Component):
    """
    Composant d'action d'entite, stocke le nom de l'action et ses parametres
    """
    action_name: str
    params: Optional[dict[str, Any]] = None

    def __call__(self, eid, engine, level, dt):
        action_func = ENTITY_ACTIONS.get(self.action_name, ENTITY_ACTIONS["idle"])
        return action_func(eid, engine, level, dt, **(self.params or {}))

    @classmethod
    def from_dict(cls, data: dict) -> EntityAction:
        action_name = data.get("action_name", "idle")
        params = data.get("params", None)
        return cls(action_name, params)
