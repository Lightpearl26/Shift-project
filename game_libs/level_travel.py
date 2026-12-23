# -*- coding: utf-8 -*-

"""
game_libs.level_travel
___________________________________________________________________________________________________
Description:
    The black between two levels: it falls, the other level is loaded behind it, and it rises.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from dataclasses import dataclass
from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:
    from .ecs_core.engine import Engine
    from .level.level import Level

FADE: float = 0.5           # seconds to black, then as many to come back


# ----- Travel class ----- #
class Travel:
    """
    Travel object

    Attributes:
        - black (float): From 0 to 1.
        - waiting (bool): The other level is not there yet: the game must not go on.
        - done (bool): Nothing is left on the screen.
    """

    def __init__(self, go: Callable[[], None], black: float = 0.0, pause: float = 0.0) -> None:
        """
        go: brings the other level, once the black has been on the screen for a frame. pause:
        seconds during which the picture stays still before the black.
        """
        self.black: float = black
        self.waiting: bool = True
        self.done: bool = False
        self._go: Callable[[], None] = go
        self._pause: float = pause

    @classmethod
    def arrived(cls) -> Travel:
        """The level is there, still under the black."""
        travel = cls(lambda: None, 1.0)
        travel.waiting = False
        return travel

    def tick(self, dt: float) -> None:
        """Advance by dt seconds."""
        if not self.waiting:
            self.black -= dt / FADE
            if self.black < 1e-6:
                self.black, self.done = 0.0, True
        elif self._pause > 0:
            self._pause -= dt
        elif self.black < 1 - 1e-6:
            self.black = min(1.0, self.black + dt / FADE)
        else:
            self.black, self.waiting = 1.0, False
            self._go()


@dataclass(frozen=True)
class LeftLevel:
    """A level where time stands still while a scene happens somewhere else."""
    engine: Engine
    level: Level
    bgm: str
    bgs: str
    by: int | None              # the entity that asked for the scene
    scenes: object              # queue of the scenes, then of the dialogs
    dialogs: object
