#-*- coding: utf-8 -*-

"""
SHIFT PROJECT libs
____________________________________________________________________________________________________
entity lib
version : 1.0
____________________________________________________________________________________________________
Contains all objects for entities
____________________________________________________________________________________________________
(c) Lafiteau Franck
"""

# import external modules
from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass

# import header
from ..header import ComponentTypes as C

if TYPE_CHECKING:
    from ..ecs_core.engine import Engine
    from ..ecs_core.components import Velocity, State, Jump, Walk, XDirection
    from ..geometry import Vector2
    from .sprite import SpriteSheet


# ----- EntityBlueprint ----- #
@dataclass
class EntityBlueprint:
    """
    Instance linked to blueprint
    """
    name: str
    components: list[str]
    overrides: dict[str, dict]
    sprite: str | None = None       # image of the entities that do not say theirs
    label: str = ""                 # name shown in the editor


# ----- EntityData ----- #
@dataclass
class EntityData:
    """
    Data of an Entity
    """
    eid: int
    engine: Engine
    sprite: SpriteSheet | None
    overrides: dict[str, dict]
    id: str = ""                    # how scenes name it, unique in its level
    kind: str = ""                  # its blueprint
    first_sprite: SpriteSheet | None = None     # before its script changes it
    made: int = 0                   # number of one that a script has made, 0 for the others


# ----- PlayerData ----- #
@dataclass
class Player(EntityData):
    """
    Instance of the player
    """
    eid: int
    engine: Engine
    sprite: SpriteSheet | None
    overrides: dict[str, dict]
    id: str = "player"

    @property
    def pos(self) -> Vector2:
        """
        Position of the player
        """
        return self.engine.get_component(self.eid, C.HITBOX).pos

    @property
    def velocity(self) -> Velocity:
        """
        Velocity of the player
        """
        return self.engine.get_component(self.eid, C.VELOCITY)

    @property
    def state(self) -> State:
        """
        State of the player
        """
        return self.engine.get_component(self.eid, C.STATE)

    @property
    def jump_infos(self) -> Jump:
        """
        Jump infos of the player
        """
        return self.engine.get_component(self.eid, C.JUMP)

    @property
    def walk_infos(self) -> Walk:
        """
        Walk infos of the player
        """
        return self.engine.get_component(self.eid, C.WALK)

    @property
    def xdir(self) -> XDirection:
        """
        X direction of the player
        """
        return self.engine.get_component(self.eid, C.XDIRECTION)
