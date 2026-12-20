# -*- coding: utf-8 -*-

"""
game_libs.transitions.particles
___________________________________________________________________________________________________
File infos:

    - Author: Justine Roux
    - Version: 3.0
___________________________________________________________________________________________________
Description:
    Particle transitions: the screen is cut into small squares coloured from a fixed palette
    per direction. "out" brings them in to cover the screen, "in" sends them away to
    uncover the new scene. All squares are moved with numpy and drawn in one call.
___________________________________________________________________________________________________
@copyright: Justine Roux 2026 (patch by Franck Lafiteau)
"""

# Import built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING, Callable
from enum import Enum
import numpy as np

# Import Basetransition
from .base import BaseTransition

# import config
from .. import config

if TYPE_CHECKING:
    from ..rendering.gfx import Gfx


# ----- Enums & Constants ----- #
class Direction(Enum):
    """
    Direction Enum for particle movement.
    """
    RIGHT = (1, 0)
    LEFT = (-1, 0)
    DOWN = (0, 1)
    UP = (0, -1)


TILE_SIZE_DEFAULT = 10
PALETTES: dict[str, list[tuple[int, int, int]]] = {
    "RIGHT": [(50, 0, 70), (90, 20, 120), (140, 60, 170)],
    "LEFT": [(50, 0, 70), (70, 10, 110), (30, 0, 50)],
    "DOWN": [(20, 30, 80), (50, 0, 70), (90, 60, 150)],
    "UP": [(50, 0, 70), (120, 40, 140), (200, 120, 220)],
}
_EASE_STEPS = np.linspace(0.0, 1.0, 256)


# ----- Particletransition class ----- #
class Particletransition(BaseTransition):
    """
    Base class for particle transitions.
    """
    def __init__(self, direction: Direction = Direction.RIGHT, mode: str = "out",
                 duration: float = 1500, tile_size: int = TILE_SIZE_DEFAULT,
                 easing_func: Callable[[float], float] = lambda t: t) -> None:
        """
        Initialize the particle transition.

        Args:
            - direction (Direction): Direction the squares travel.
            - mode (str): "out" covers the screen, "in" uncovers it.
            - duration (float): Duration in milliseconds.
            - tile_size (int): Side of a square in pixels.
            - easing_func (Callable[[float], float]): Easing of each square's travel.
        """
        super().__init__(duration)
        self.direction = direction
        self.mode = mode
        self.tile_size = tile_size
        self._ease = np.array([easing_func(t) for t in _EASE_STEPS])
        width, height = config.WINDOW_SIZE
        ys, xs = np.mgrid[0:height:tile_size, 0:width:tile_size]
        self._origin = np.stack((xs.ravel(), ys.ravel()), axis=1).astype(np.float32)
        dx, dy = direction.value
        # squares first along the direction move first
        norm = abs(dx) * self._origin[:, 0] / width + abs(dy) * self._origin[:, 1] / height
        self._order = 1.0 - norm if dx < 0 or dy < 0 else norm
        # off-screen point each square comes from ("out") or goes to ("in")
        away = np.array([width if dx > 0 else -tile_size, height if dy > 0 else -tile_size])
        if mode == "out":
            away = np.array([-tile_size if dx > 0 else width, -tile_size if dy > 0 else height])
        self._away = np.where(np.array([dx, dy]) != 0, away, self._origin).astype(np.float32)
        self._delay = np.zeros(len(self._origin))
        self._colors: np.ndarray | None = None

    def start(self) -> None:
        super().start()
        self._delay = self._order * 0.45 + np.random.uniform(0, 0.25, len(self._origin))

    def render(self, gfx: Gfx) -> None:
        if not self._is_playing:
            return
        if self._colors is None:
            palette = np.array([gfx.pack_color(c) for c in PALETTES[self.direction.name]],
                               np.uint32)
            self._colors = palette[np.random.randint(len(palette), size=len(self._origin))]
        t = np.clip((self.progress - self._delay) / (1.0 - self._delay), 0.0, 1.0)
        visible = t > 0.0 if self.mode == "out" else t < 1.0
        t = np.interp(t[visible], _EASE_STEPS, self._ease)[:, None]
        start, end = self._away[visible], self._origin[visible]
        if self.mode == "in":
            start, end = end, start
        gfx.draw_rects(start + (end - start) * t, self.tile_size, self._colors[visible])


# ----- Convenience subclasses ----- #
def _particle_class(name: str, direction: Direction, mode: str) -> type[Particletransition]:
    def __init__(self, duration: float = 1500,
                 easing_func: Callable[[float], float] = lambda t: t) -> None:
        Particletransition.__init__(self, direction, mode, duration, TILE_SIZE_DEFAULT,
                                    easing_func)
    return type(name, (Particletransition,), {
        "__init__": __init__,
        "__doc__": f"Particle transition moving {direction.name.lower()}, '{mode}' mode."})


DisintegrateRight = _particle_class("DisintegrateRight", Direction.RIGHT, "out")
IntegrateRight = _particle_class("IntegrateRight", Direction.RIGHT, "in")
DisintegrateLeft = _particle_class("DisintegrateLeft", Direction.LEFT, "out")
IntegrateLeft = _particle_class("IntegrateLeft", Direction.LEFT, "in")
DisintegrateDown = _particle_class("DisintegrateDown", Direction.DOWN, "out")
IntegrateDown = _particle_class("IntegrateDown", Direction.DOWN, "in")
DisintegrateUp = _particle_class("DisintegrateUp", Direction.UP, "out")
IntegrateUp = _particle_class("IntegrateUp", Direction.UP, "in")
