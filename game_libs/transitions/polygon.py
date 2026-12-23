# -*- coding: utf-8 -*-

"""
game_libs.transitions.polygon
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 2.0
___________________________________________________________________________________________________
Description:
    Polygon transitions: hexagons pave the screen from the left as the transition progresses.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import needed built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING
import math

# import transition base class
from .base import BaseTransition

if TYPE_CHECKING:
    from ..rendering.gfx import Gfx


# ----- LeftHexagonTransition class ----- #
class LeftHexagonTransition(BaseTransition):
    """
    Transition effect using hexagon shapes to fill screen starting by left.
    """
    RADIUS: int = 50

    def __init__(self, duration: float = 1000.0, color: tuple[int, ...] = (175, 175, 175)) -> None:
        """
        Initialize the LeftHexagonTransition.

        Args:
            - duration (float): Duration of the transition in milliseconds.
            - color (tuple[int, ...]): Color of the hexagons.
        """
        super().__init__(duration)
        self.color = color
        self._points = [(self.RADIUS * math.cos(math.radians(a)),
                         self.RADIUS * math.sin(math.radians(a))) for a in range(30, 360, 60)]

    def render(self, gfx: Gfx) -> None:
        texture, (ox, oy) = gfx.polygon_texture(self._points, self.color, border=2)
        width, height = gfx.size
        step_x, step_y = self.RADIUS * math.sqrt(3), self.RADIUS * 1.5
        for x in range(math.ceil(width / step_x * self.progress) + 1):
            for y in range(math.ceil(height / step_y) + 1):
                cx = x * step_x + (step_x / 2 if y % 2 else 0)
                gfx.draw_image(texture, cx + ox, y * step_y + oy)
