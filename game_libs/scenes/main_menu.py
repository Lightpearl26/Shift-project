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
from ..rendering.menu_view import draw_pair
from ..transitions import FadeIn, FadeOut
from .base import MenuScene

# entry -> scene it opens (None: quit the game)
TARGETS: dict[str, str | None] = {
    "Lancer la partie": "Host",
    "Rejoindre la partie": "Join",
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

    def on_enter(self) -> None:
        """Whatever game was going on is over."""
        super().on_enter()
        for name in ("Game", "Joined"):
            self.scene_manager.get_scene(name).quit()

    def enabled(self, option: str) -> bool:
        return TARGETS[option] is None or self.scene_manager.get_scene(TARGETS[option]) is not None

    def render(self, gfx) -> None:
        super().render(gfx)
        draw_pair(gfx, 1040, 432)

    def on_select(self, option: str) -> None:
        if TARGETS[option] is None:
            DisplayManager.request_quit()
        else:
            self.scene_manager.change_scene(TARGETS[option], transition_in=FadeIn(500),
                                            transition_out=FadeOut(500))
