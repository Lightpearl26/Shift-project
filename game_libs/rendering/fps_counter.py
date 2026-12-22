# -*- coding: utf-8 -*-

"""
game_libs.rendering.fps_counter
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Frames shown per second, in the top-left corner of the screen.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING

# import game_libs
from ..ui import theme

if TYPE_CHECKING:
    from .gfx import Gfx

PERIOD: float = 0.5         # seconds each value is measured on: a new one every frame is unreadable


class FpsCounter:
    """
    FpsCounter object

    Attributes:
        - shown (bool): It is on the screen.
        - fps (int): Average of the last period.
    """

    def __init__(self) -> None:
        self.shown: bool = False
        self.fps: int = 0
        self._time: float = 0.0
        self._frames: int = 0

    def toggle(self) -> None:
        """Show it, or hide it."""
        self.shown = not self.shown

    def update(self, dt: float) -> None:
        """Count a frame that lasted dt seconds."""
        self._time += dt
        self._frames += 1
        if self._time >= PERIOD:
            self.fps = round(self._frames / self._time)
            self._time, self._frames = 0.0, 0

    def render(self, gfx: Gfx) -> None:
        """Draw it above everything, when it is shown."""
        if not self.shown:
            return
        font, text = theme.text_font(), f"{self.fps} FPS"
        width, height = font.measure(text)
        with gfx.ui():
            gfx.draw_rect((8, 8, width + 16, height + 8), (0, 0, 0, 180))
            gfx.draw_text(font, text, 16, 12)
