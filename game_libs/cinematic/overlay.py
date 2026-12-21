# -*- coding: utf-8 -*-

"""
game_libs.cinematic.overlay
___________________________________________________________________________________________________
Description:
    What a scene draws above the level: black, bars, and the circle that fills to skip it.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from math import cos, pi, sin
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..rendering.gfx import Gfx

BARS: float = 0.12          # height of each bar, share of the screen
RADIUS: int = 26
DOTS: int = 24


def draw_overlay(gfx: Gfx, size: tuple[int, int], black: float, bars: float, skip: float) -> None:
    """Draw it on a screen of this size, inside gfx.ui(); every value goes from 0 to 1."""
    width, height = size
    if black > 0:
        gfx.draw_rect((0, 0, width, height), (0, 0, 0, round(255 * min(black, 1))))
    if bars > 0:
        bar = round(height * BARS * min(bars, 1))
        gfx.draw_rect((0, 0, width, bar), (0, 0, 0, 255))
        gfx.draw_rect((0, height - bar, width, bar), (0, 0, 0, 255))
    if skip > 0:
        x, y = width - 2 * RADIUS, 2 * RADIUS
        gfx.draw_circle((x, y), RADIUS + 8, (0, 0, 0, 160))
        for i in range(DOTS):
            angle = 2 * pi * i / DOTS
            color = (255, 255, 255, 255 if i < skip * DOTS else 60)
            gfx.draw_circle((x + RADIUS * sin(angle), y - RADIUS * cos(angle)), 3, color)
