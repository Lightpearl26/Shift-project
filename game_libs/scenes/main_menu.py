# -*- coding: utf-8 -*-

"""
game_libs.scenes.main_menu
___________________________________________________________________________________________________
File infos:

    - Author: Justine Roux
    - Version: 2.0
___________________________________________________________________________________________________
Description:
    This module defines the MainMenu class.
    Displaying the main menu of the game before playing.
___________________________________________________________________________________________________
@copyright: Justine Roux 2026
"""

# import needed built-in modules
from __future__ import annotations

# import game_libs
from ..managers.display import DisplayManager
from ..transitions import FadeIn, FadeOut
from .base import MenuScene

# entry -> scene it opens (None: quit the game)
TARGETS: dict[str, str | None] = {
    "Nouvelle partie": "Game",
    "Lancer le test": "Tests",
    "Charger une partie": "LoadGame",
    "Options": "Options",
    "Credits": "Credits",
    "Quitter": None,
}


# ----- MainMenuScene class ----- #
class MainMenuScene(MenuScene):
    """
    MainMenuScene object
    """
    def __init__(self) -> None:
        super().__init__("MainMenu", "SHIFT PROJECT", list(TARGETS), centered=False)

    def on_select(self, option: str) -> None:
        if TARGETS[option] is None:
            DisplayManager.request_quit()
        else:
            self.scene_manager.change_scene(TARGETS[option], transition_in=FadeIn(500),
                                            transition_out=FadeOut(500))
