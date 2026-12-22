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
from .. import transitions as T
from ..net.share import pretty
from ..rendering.menu_view import TEAL
from .base import MenuScene

if TYPE_CHECKING:
    from ..rendering.gfx import Gfx

# entry -> (scene it opens, or None for the one paused, transition out, transition in)
TARGETS = {
    "Reprendre": (None, lambda: T.FadeOut(500), lambda: T.FadeIn(500)),
    "Carnet": ("Notebook", lambda: T.FadeOut(300), lambda: T.FadeIn(300)),
    "Sauvegarder": ("SaveSelect", lambda: T.DisintegrateUp(1500), lambda: T.IntegrateUp(1500)),
    "Options": ("Options", lambda: T.DisintegrateDown(1500), lambda: T.IntegrateDown(1500)),
    "Retour au menu principal": ("MainMenu", lambda: T.DisintegrateRight(1500),
                                 lambda: T.IntegrateRight(1500)),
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
        scene = TARGETS[option][0] if option in TARGETS else None
        return scene is None or self.scene_manager.get_scene(scene) is not None

    def on_select(self, option: str) -> None:
        if option == AGAIN:                     # everything found in the level is lost: asked twice
            self.options, self.cursor = list(SURE), 0
            return
        if option == SURE[1]:
            self.scene_manager.get_scene(self.paused).session.restart()
        scene, out, into = TARGETS.get(option, TARGETS["Reprendre"])
        self.scene_manager.change_scene(scene or self.paused, transition_out=out(), transition_in=into())
