# -*- coding: utf-8 -*-

"""
game_libs.scene.game_test
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 2.0
___________________________________________________________________________________________________
Description:
    This module defines the GameTestScene class,
    which is a test scene for the game.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .. import logger
from ..level_session import LevelSession, apply_player_controls
from ..managers.event import KeyState
from ..notebook import FILE, Notebook
from .base import BaseScene
from ..transitions import FadeIn, FadeOut
from ..config import LEVEL_TEST_NAME

if TYPE_CHECKING:
    from ..rendering.gfx import Gfx

__all__ = ["GameTestScene", "apply_player_controls"]


class GameTestScene(BaseScene):
    """Scene playing a level: the test one."""

    def __init__(self, name: str = "Tests", level: str = LEVEL_TEST_NAME) -> None:
        super().__init__(name)
        self.session: LevelSession = LevelSession(level, notebook=Notebook(FILE))

    def init(self) -> None:
        """Preload the level."""
        self.session.load()

    def on_enter(self) -> None:
        """Start, or resume, the level."""
        if self.session.finished:
            self.session.load()
        self.session.enter()
        logger.info(f"[GameTestScene] Entered scene '{self.name}'.")

    def on_exit(self) -> None:
        """Leave the level where it is."""
        self.session.leave()
        logger.info(f"[GameTestScene] Exited scene '{self.name}'.")

    def update(self, dt: float) -> None:
        """Advance the level."""
        self.session.update(dt)

    def render(self, gfx: Gfx) -> None:
        """Draw the level."""
        self.session.render(gfx)

    def handle_events(self) -> None:
        """Handle scene-specific events (inputs are applied during update)."""
        if self.session.finished:
            self.scene_manager.change_scene("MainMenu", transition_in=FadeIn(500), transition_out=FadeOut(500))
            return
        if self.event_manager.window.keyboard.pressed(self.event_manager.KEY_SWAP):
            self.session.swap()
        if self.event_manager.get_keys().get("PAUSE") == KeyState.PRESSED:
            self.scene_manager.get_scene("PauseMenu").paused = self.name
            self.scene_manager.change_scene('PauseMenu',
                                            transition_in=FadeIn(500),
                                            transition_out=FadeOut(500))
