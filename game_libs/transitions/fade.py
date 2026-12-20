# -*- coding: utf-8 -*-

"""
game_libs.transitions.fade
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 2.0
___________________________________________________________________________________________________
Description:
    Fade transitions: a full-screen colour whose opacity follows the eased progress.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import needed built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING, Callable

# import base transition
from .base import BaseTransition

if TYPE_CHECKING:
    from ..rendering.gfx import Gfx


# ----- FadeOut transition class ----- #
class FadeOut(BaseTransition):
    """
    Fade Out Transition: the colour covers the screen.
    """
    def __init__(self, duration: float = 1000.0, color: tuple[int, int, int] = (0, 0, 0),
                 ease_func: Callable[[float], float] = lambda t: t) -> None:
        """
        Initialize the fade.

        Args:
            - duration (float): Duration of the transition in milliseconds.
            - color (tuple[int, int, int]): RGB color of the fade effect.
            - ease_func (Callable[[float], float]): Easing of the progress.
        """
        super().__init__(duration)
        self._color = color
        self._ease_func = ease_func

    def _opacity(self) -> float:
        return self._ease_func(self.progress)

    def render(self, gfx: Gfx) -> None:
        gfx.fill((*self._color, int(self._opacity() * 255)))


# ----- FadeIn transition class ----- #
class FadeIn(FadeOut):
    """
    Fade In Transition: the colour uncovers the screen.
    """
    def _opacity(self) -> float:
        return 1.0 - self._ease_func(self.progress)
