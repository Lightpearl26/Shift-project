#-*- coding: utf-8 -*-

"""
SHIFT PROJECT game_libs
____________________________________________________________________________________________________
Level lib
version : 1.0
____________________________________________________________________________________________________
This Lib contains all Level system of the game
____________________________________________________________________________________________________
(c) Lafiteau Franck
"""

# import external modules
from __future__ import annotations
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional

# import submodules of the package
from .entity import EntityData, Player
from .tilemap import TilemapData
from .components import Camera
from ..ecs_core.ai.action import ActionKey
from ..geometry import Rect
from ..signals import Signals

if TYPE_CHECKING:
    from ..ecs_core.engine import Engine
    from ..navigation.service import NavService
    from ..reading import Reading
    from ..spawning import Birth


# ----- Level ----- #
@dataclass
class Level:
    """
    Instance of a Level
    """
    name: str
    engine: Engine
    tilemap: TilemapData
    camera: Camera
    player: Player
    systems: list[str]
    entities: list[EntityData]
    nav: Optional[NavService] = None     # pathfinding graphs of the level's AI entities
    ai_errors: dict[int, str] = field(default_factory=dict)     # eid -> why its AI was stopped
    cinematic: str = ""                  # scene played when the level starts
    camera_held: bool = False            # a scene moves the camera
    loaded: int = 0                      # how many entities come from its file
    watched: Optional[int] = None        # who the camera follows instead of the player
    stunned: float = 0.0                 # seconds before Sora wakes up
    recharge: dict[str, float] = field(default_factory=dict)    # ability -> seconds before it is ready
    ring: Optional[tuple[float, float, float]] = None           # the last impulse: where, and its age
    launched: dict[int, list] = field(default_factory=dict)     # eid -> speed, seconds left, just now
    struck: dict[int, int] = field(default_factory=dict)        # during the last tick: who, by which danger
    crushed: set[int] = field(default_factory=set)              # during the last tick
    items: list[tuple[str, str]] = field(default_factory=list)  # what the hero has: image, look
    reading: Optional[Reading] = None                           # the text in front of Kael
    gazing: Optional[Reading] = None                            # the one Sora looks at alone
    signs: Optional[tuple[int, int, str]] = None                # what she sees of a text: its mark, her hint
    glance: Optional[int] = None                                # the text she could look at
    found: list[tuple[str, str]] = field(default_factory=list)  # story objects: title, text
    sent: Optional[tuple[str, Optional[tuple[float, float]]]] = None    # level the hero is sent to, and where
    action: ActionKey = field(default_factory=ActionKey)        # who answers the Action key
    births: list[Birth] = field(default_factory=list)           # entities that scripts ask for
    crowded: bool = False                                       # there were too many: said once
    signals: Signals = field(default_factory=Signals)           # what the entities say to one another

    def find(self, id: str) -> EntityData | None:
        """
        The entity a scene calls id ("player": the player), or None.
        """
        if not id:
            return None
        return next((e for e in (self.player, *self.entities) if e is not None and e.id == id), None)

    def solid_rects(self) -> list[Rect]:
        """
        Colliding tiles merged into horizontal runs, in world pixels (occluders for lighting).
        """
        tm, rects = self.tilemap, []
        ts = tm.tileset.tile_size
        for y, row in enumerate(tm.grid):
            start = None
            for x, tid in enumerate((*row, -1)):
                solid = tid != -1 and tm.tileset.tiles[tid].hitbox
                if solid and start is None:
                    start = x
                elif not solid and start is not None:
                    rects.append(Rect(start * ts, y * ts, (x - start) * ts, ts))
                    start = None
        return rects
