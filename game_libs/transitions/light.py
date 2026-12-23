# -*- coding: utf-8 -*-

"""
game_libs.transitions.light
___________________________________________________________________________________________________
Description:
    The light of Sora: a circle closes on a place of the screen, then opens on the next scene.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from math import hypot
from typing import TYPE_CHECKING

# import game_libs
from .base import BaseTransition
from .easing import ease_in_out_quad

if TYPE_CHECKING:
    from ..rendering.gfx import Gfx

DARK, LIGHT = (8, 10, 20, 255), (98, 232, 200)
RINGS: int = 7              # of the edge, fainter and fainter
OUT, IN = 380.0, 420.0      # ms


class LightOut(BaseTransition):
    """The circle closes; center: a place of the screen, its middle by default."""

    def __init__(self, duration: float = OUT, center: tuple[float, float] | None = None) -> None:
        super().__init__(duration)
        self._center = center

    def _open(self) -> float:
        """From 0, all is dark, to 1."""
        return 1.0 - ease_in_out_quad(self.progress)

    def render(self, gfx: Gfx) -> None:
        width, height = gfx.size
        x, y = self._center or (width / 2, height / 2)
        far = hypot(max(x, width - x), max(y, height - y)) + 40
        hole = far * self._open()
        if hole < 1:
            gfx.fill(DARK)
            return
        gfx.draw_circle((x, y), 2 * far, DARK, thickness=2 * far - hole)
        for i in range(RINGS):
            gfx.draw_circle((x, y), hole + 2 + i * 5, (*LIGHT, round(230 * (1 - i / RINGS) ** 2)), thickness=6)


class LightIn(LightOut):
    """The circle opens."""

    def __init__(self, duration: float = IN, center: tuple[float, float] | None = None) -> None:
        super().__init__(duration, center)

    def _open(self) -> float:
        return ease_in_out_quad(self.progress)


def light(center: tuple[float, float] | None = None) -> dict[str, BaseTransition]:
    """Both transitions of SceneManager.change_scene()."""
    return {"transition_out": LightOut(center=center), "transition_in": LightIn(center=center)}
