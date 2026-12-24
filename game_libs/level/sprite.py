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
from typing import TYPE_CHECKING

import numpy as np

from ..header import ComponentTypes as C

if TYPE_CHECKING:
    from pyvkgame import Texture
    from ..ecs_core.engine import Engine
    from ..ecs_core.components import State

Part = tuple[int, int, int, int]        # x, y, w, h in a frame


# ----- SpriteSheet ----- #
# (state flags, sheet row) by priority: the first state the entity has picks the row
STATE_ROWS: tuple[tuple[tuple[str, ...], int], ...] = (
    (("DASHING",), 8),
    (("CLIMBING",), 7),
    (("WALL_STICKING", "WALL_SLIDING"), 6),
    (("HANGING",), 5),
    (("CROUCHING",), 4),
    (("JUMPING",), 3),
    (("FALLING",), 2),
    (("MOVING",), 1),
)


@dataclass
class SpriteSheet:
    """
    Instance of a SpriteSheet: one row per animation state, one column per frame
    """
    name: str
    image: Texture
    frame_width: int
    frame_height: int
    animation_nb_frames: int
    frame_duration: float = 0.15
    centered: bool = False                                          # on the entity, else from its top-left corner
    standing: bool = False                                          # in the middle, its feet at the bottom
    touching: tuple[int, ...] = ()                                  # rows whose front edge is that of the entity
    looks: tuple[str, ...] = ()                                     # names of its rows, for the scripts
    light_boxes: tuple[tuple[int, int, int, int], ...] = ()         # by row, x y w h in the frame: only for the shadow
    light: dict | None = None                                       # it shines: see rendering.scenery
    alpha: np.ndarray | None = field(default=None, repr=False, compare=False)       # of the image, 0 to 255
    current_frame: dict[int, int] = field(default_factory=dict)     # eid -> column
    frame_timer: dict[int, float] = field(default_factory=dict)     # eid -> time in this frame
    _drawn: dict[tuple, tuple[Part, ...]] = field(default_factory=dict, repr=False, compare=False)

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
            frame_duration=data.get("frame_duration", 0.15),
            centered=bool(data.get("centered", False)),
            standing=bool(data.get("standing", False)),
            touching=tuple(data.get("touching", ())),
            looks=tuple(str(look) for look in data.get("looks", ())),
            light_boxes=tuple(tuple(box) for box in data.get("light_boxes", ())),
            light=data.get("light"),
            alpha=data.get("alpha")
        )

    def row_of(self, look: object) -> int:
        """Row of a look, given by its name or its number. ValueError when the image does not have it."""
        if str(look) in self.looks:
            return self.looks.index(str(look))
        if str(look).isdecimal() and (int(look) + 1) * self.frame_height <= self.image.size[1]:
            return int(look)
        raise ValueError(f"the image {self.name} has no look {look}")

    def offset(self, eid: int, engine: Engine, size: tuple[float, float], flipped: bool) -> tuple[int, int]:
        """From the top-left corner of an entity of this size to that of its picture."""
        if not self.centered and not self.standing:
            return 0, 0
        across, down = round(size[0]) - self.frame_width, round(size[1]) - self.frame_height
        if self.get_frame(eid, engine)[1] // self.frame_height in self.touching:        # a hand on the wall
            across = 0 if flipped else across
        else:
            across //= 2
        return across, down if self.standing else down // 2

    def light_box(self, eid: int, engine: Engine, flipped: bool) -> tuple[int, int, int, int] | None:
        """What stops the light in the frame shown (x, y, w, h). None: the whole hitbox does."""
        row = self.get_frame(eid, engine)[1] // self.frame_height
        if row >= len(self.light_boxes):
            return None
        x, y, w, h = self.light_boxes[row]
        return (self.frame_width - x - w if flipped else x, y, w, h)

    def drawn(self, frame: tuple[int, int, int, int], flipped: bool) -> tuple[Part, ...]:
        """The rectangles that make up what is drawn of a frame, without what is seen through it."""
        key = (frame, flipped)
        if key not in self._drawn:
            x, y, w, h = frame
            solid = np.full((h, w), True) if self.alpha is None else self.alpha[y:y + h, x:x + w] >= 128
            self._drawn[key] = _parts(solid[:, ::-1] if flipped else solid)
        return self._drawn[key]

    def update(self, eid: int, dt: float) -> None:
        """
        Update the sprite animation based on the elapsed time.
        """
        timer = self.frame_timer.get(eid, 0.0) + dt
        if timer >= self.frame_duration:
            timer -= self.frame_duration
            self.current_frame[eid] = (self.current_frame.get(eid, 0) + 1) % self.animation_nb_frames
        self.frame_timer[eid] = timer

    def forget(self, eid: int) -> None:
        """An entity is no more."""
        self.current_frame.pop(eid, None)
        self.frame_timer.pop(eid, None)

    def get_frame(self, eid: int, engine: Engine) -> tuple[int, int, int, int]:
        """
        Source rect (x, y, w, h) of the frame matching the entity state (IDLE row by default,
        and when the image has no row for this state). One without states shows its second row while
        it is active. show_look, in a script, chooses for all.
        """
        state: State = engine.get_component(eid, C.STATE)
        row = 0
        if state is not None:
            row = next((r for flags, r in STATE_ROWS if state.has_any_flags(*flags)), 0)
        else:
            row = int(eid in engine.switched)
        row = engine.looks.get(eid, row)
        w, h = self.frame_width, self.frame_height
        if self.image is not None and (row + 1) * h > self.image.size[1]:
            row = 0
        return (self.current_frame.get(eid, 0) * w, row * h, w, h)


def _parts(solid: np.ndarray) -> tuple[Part, ...]:
    """Cover the pixels of a mask: the runs of each row, those that go on below in one rectangle."""
    found, running = [], {}             # (left, right) -> first row
    for y in range(len(solid) + 1):
        edges = np.flatnonzero(np.diff(solid[y].astype(np.int8), prepend=0, append=0)).tolist() if y < len(solid) else []
        runs = set(zip(edges[::2], edges[1::2]))
        for run in [run for run in running if run not in runs]:
            top = running.pop(run)
            found.append((run[0], top, run[1] - run[0], y - top))
        for run in runs:
            running.setdefault(run, y)
    return tuple(found)
