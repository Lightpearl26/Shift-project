# -*- coding: utf-8 -*-

"""
game_libs.scenes.new_game
___________________________________________________________________________________________________
Description:
    This module defines the NewGameScene class,
    the game itself, from its introduction.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

from __future__ import annotations

from ..level_session import LevelSession
from .game_test import GameTestScene

FIRST_LEVEL: str = "Introduction"


class NewGameScene(GameTestScene):
    """The game: from its start when coming from the main menu, else where it was paused."""

    def __init__(self) -> None:
        super().__init__("Game", FIRST_LEVEL)
        self._started: bool = False

    def init(self) -> None:
        """Nothing yet: a level loaded asks at once for its scene, which another game would play."""

    def on_enter(self) -> None:
        """Start a new game, or resume the one paused."""
        origin = self.scene_manager.get_current_scene()
        if not self._started or origin is not None and origin.name == "MainMenu":
            self.session = LevelSession(FIRST_LEVEL)        # the last game may have ended in another level
            self.session.load()
        self._started = True
        super().on_enter()
