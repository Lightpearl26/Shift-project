# -*- coding: utf-8 -*-

"""
game_libs.rendering.menu_motion
___________________________________________________________________________________________________
Description:
    How the entries of a menu move: they come one after the other, breathe, and the chosen one
    stands out little by little. Nothing is drawn here: menu_view.draw_entry() does it.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from math import exp, pi, sin
from typing import NamedTuple

# import game_libs
from ..transitions.easing import ease_out_cubic

STEP, COMING = 0.05, 0.3        # s between two entries that come, and what each one takes
WAVES: int = 10                 # entries after which they all come together
QUICK: float = 14.0             # how fast an entry is chosen, or let go
FLASH, SHAKE = 0.35, 0.4        # s
BREATH: float = 3.2             # s


class Look(NamedTuple):
    """How an entry is at this moment. All go from 0 to 1, but the last two."""
    focus: float = 0.0          # it is the chosen one
    shown: float = 1.0          # it has come
    flash: float = 0.0          # it has just been taken
    breath: float = 0.0         # from -1 to 1
    shift: float = 0.0          # px to the right, of a refusal
    time: float = 0.0           # s, for what turns around it


class MenuMotion:
    """
    MenuMotion object
    update() once a frame with the chosen entry, then look() for each one.
    """

    def __init__(self) -> None:
        self.time: float = 0.0
        self._focus: list[float] = []
        self._flash: tuple[int, float] = (-1, 0.0)      # which entry, and when
        self._shake: tuple[int, float] = (-1, 0.0)

    def restart(self) -> None:
        """The entries come again."""
        self.time, self._focus = 0.0, []
        self._flash = self._shake = (-1, 0.0)

    def update(self, dt: float, chosen: int, count: int) -> None:
        """
        Advance.

        Args:
            - dt (float): Seconds since the last time.
            - chosen (int): The entry under the cursor, -1 for none.
            - count (int): How many entries there are.
        """
        if len(self._focus) != count:
            self._focus = [0.0] * count
        self.time += dt
        part = 1.0 - exp(-QUICK * dt)
        self._focus = [now + ((i == chosen) - now) * part for i, now in enumerate(self._focus)]

    def flash(self, entry: int) -> None:
        """An entry has been taken."""
        self._flash = (entry, self.time)

    def shake(self, entry: int) -> None:
        """An entry leads nowhere."""
        self._shake = (entry, self.time)

    def coming(self, rank: int) -> float:
        """How much of what comes at this rank is there, from 0 to 1."""
        return ease_out_cubic(max(0.0, min(1.0, (self.time - min(rank, WAVES) * STEP) / COMING)))

    def _left(self, mark: tuple[int, float], entry: int, during: float) -> float:
        """What is left of something that started at a time, from 1 to 0."""
        return max(0.0, 1.0 - (self.time - mark[1]) / during) if mark[0] == entry else 0.0

    def look(self, entry: int) -> Look:
        """How to draw an entry."""
        return Look(focus=self._focus[entry] if entry < len(self._focus) else 0.0,
                    shown=self.coming(entry + 1),
                    flash=self._left(self._flash, entry, FLASH),
                    breath=sin(2 * pi * self.time / BREATH - entry * 0.7),
                    shift=sin(self.time * 60) * 9 * self._left(self._shake, entry, SHAKE),
                    time=self.time)
