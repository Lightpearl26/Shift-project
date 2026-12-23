# -*- coding: utf-8 -*-

"""
game_libs.scenes.pause_menu
___________________________________________________________________________________________________
File infos:

    - Author: Justine Roux
    - Version: 2.0
___________________________________________________________________________________________________
Description:
    This module defines the PauseMenuScene class,
    which enables the game to be paused and select various options.
___________________________________________________________________________________________________
@copyright: Justine Roux 2026
"""

# import needed built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING

# import game_libs
from ..net.share import pretty
from ..rendering.menu_view import TEAL
from .base import MenuScene

if TYPE_CHECKING:
    from ..rendering.gfx import Gfx

# entry -> scene it opens, None for the one paused
TARGETS: dict[str, str | None] = {
    "Reprendre": None,
    "Carnet": "Notebook",
    "Sauvegarder": "SaveSelect",
    "Options": "Options",
    "Retour au menu principal": "MainMenu",
}

AGAIN: str = "Recommencer le niveau"
SURE: tuple[str, str] = ("Continuer sans recommencer", "Oui, tout recommencer")


# ----- PauseMenuScene class ----- #
class PauseMenuScene(MenuScene):
    """
    PauseMenuScene object
    This is the pause menu scene for the game.
    """
    way_back = "Reprendre"

    def __init__(self) -> None:
        super().__init__("PauseMenu", "SHIFT PROJECT", list(TARGETS), centered=True)
        self.paused: str = "Tests"         # scene of the game to resume

    def on_enter(self) -> None:
        super().on_enter()
        self.options = list(TARGETS)
        if self.paused != "Joined":             # the level is that of Kael
            self.options.insert(1, AGAIN)

    def render(self, gfx: Gfx) -> None:
        super().render(gfx)
        code = getattr(self.scene_manager.get_scene(self.paused), "code", "")
        if code:                                # who was cut may come back with it
            gfx.draw_text(self._options_font, f"Code de la partie : {pretty(code)}", gfx.size[0] // 2,
                          880, TEAL, center=True)

    def enabled(self, option: str) -> bool:
        scene = TARGETS.get(option)
        return scene is None or self.scene_manager.get_scene(scene) is not None

    def on_select(self, option: str) -> None:
        if option == AGAIN:                     # everything found in the level is lost: asked twice
            self.options, self.cursor = list(SURE), 0
            self.motion.restart()
            return
        if option == SURE[1]:
            self.scene_manager.get_scene(self.paused).session.restart()
        self.scene_manager.change_scene(TARGETS.get(option) or self.paused, **self.light())
