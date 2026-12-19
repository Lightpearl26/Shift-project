#-*- coding: utf-8 -*-

"""
SHIFT PROJECT game_libs
____________________________________________________________________________________________________
Sprite lib
version : 1.0
____________________________________________________________________________________________________
This Lib contains all Sprite system of the game
____________________________________________________________________________________________________
(c) Lafiteau Franck
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Dict

from ..header import ComponentTypes as C
from .. import logger

if TYPE_CHECKING:
    from pygame import Surface
    from ..ecs_core.engine import Engine
    from ..ecs_core.components import State


# ----- SpriteSheet ----- #

ANIMATION_STATES = [
    "IDLE",      # 0
    "RUNNING",   # 1
    "FALLING",   # 2
    "JUMPING",   # 3
    "CROUCHING", # 4
    "HANGING",   # 5
    "WALL",      # 6
    "CLIMBING",  # 7
    "DASHING"    # 8
]

@dataclass
class SpriteSheet:
    """
    Instance of a SpriteSheet
    """
    name: str
    image: Surface
    frame_width: int
    frame_height: int
    animation_nb_frames: int
    frame_duration: float = 0.15
    frame_timer: float = 0.0
    current_frame: dict[int, int] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict) -> SpriteSheet:
        """
        Create a SpriteSheet instance from a dictionary.
        """
        return cls(
            name=data["name"],
            image=data["image"],
            frame_width=data["frame_width"],
            frame_height=data["frame_height"],
            animation_nb_frames=data["animation_nb_frames"],
            frame_duration=data.get("frame_duration", 0.15)
        )

    def update(self, eid: int, dt: float) -> None:
        """
        Update the sprite animation based on the elapsed time.
        """
        self.frame_timer += dt
        if self.frame_timer >= self.frame_duration:
            self.frame_timer -= self.frame_duration
            if eid not in self.current_frame:
                self.current_frame[eid] = 0
            self.current_frame[eid] = (self.current_frame[eid] + 1) % self.animation_nb_frames
            logger.debug(f"Updated animation frame for entity {eid} to {self.current_frame[eid]}")

    def get_frame(self, eid: int, engine: Engine) -> Surface:
        """
        Returns the frame corresponding to the current entity state.
        Fallback to IDLE if no recognized state is found.
        """
        entity_state: State = engine.get_component(eid, C.STATE)
        # State name to row index mapping
        state_to_line: Dict[str, int] = {
            "IDLE": 0,
            "RUNNING": 1,
            "FALLING": 2,
            "JUMPING": 3,
            "CROUCHING": 4,
            "HANGING": 5,
            "WALL": 6,
            "CLIMBING": 7,
            "DASHING": 8
        }
        # State priority detection (order of importance)
        state_priority = [
            ("DASHING", ["DASHING"]),
            ("CLIMBING", ["CLIMBING"]),
            ("WALL", ["WALL_STICKING", "WALL_SLIDING"]),
            ("HANGING", ["HANGING"]),
            ("CROUCHING", ["CROUCHING"]),
            ("JUMPING", ["JUMPING"]),
            ("FALLING", ["FALLING"]),
            ("RUNNING", ["MOVING"]),
            ("IDLE", ["ON_GROUND", "NONE"])
        ]
        line = 0  # fallback to IDLE
        if entity_state is not None:
            for anim, flags in state_priority:
                if entity_state.has_any_flags(*flags):
                    line = state_to_line[anim]
                    break
        column = self.current_frame.get(eid, 0)
        return self.image.subsurface(
            (column * self.frame_width, line * self.frame_height, self.frame_width, self.frame_height)
        )
