# -*- coding: utf-8 -*-

"""
game_libs.scenes.welcome
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 2.0
___________________________________________________________________________________________________
Description:
    Welcome Scene of the game. Rendering the title of the game and a blinking prompt to start.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import needed built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING

# import game_libs
from ..assets_cache import AssetsCache
from ..managers.audio import AudioManager
from ..managers.event import KeyState
from ..transitions import DisintegrateUp, IntegrateDown
from ..transitions.easing import ease_in_out_expo
from ..rendering.menu_view import AMBER, WHITE, draw_backdrop, draw_pair
from .base import BaseScene, FONT_PATH

if TYPE_CHECKING:
    from ..rendering.gfx import Gfx


# ----- WelcomeScene class ----- #
class WelcomeScene(BaseScene):
    """
    WelcomeScene object
    """
    BLINK_INTERVAL: float = 1.0  # s, the prompt is shown 70 % of it

    def __init__(self) -> None:
        super().__init__("Welcome")
        self.title = "SHIFT PROJECT"
        self._title_font = self._prompt_font = None
        self._elapsed_time: float = 0.0

    def init(self) -> None:
        self._title_font = AssetsCache.load_font(FONT_PATH, 64)
        self._prompt_font = AssetsCache.load_font(FONT_PATH, 32)

    def on_enter(self) -> None:
        self._elapsed_time = 0.0
        AudioManager.play_bgm("welcome_theme", loops=-1, fadein_ms=1000)

    def on_exit(self) -> None:
        AudioManager.stop_bgm(fadeout_ms=500)

    def handle_events(self) -> None:
        if self.event_manager.get_keys().get("ACTION") == KeyState.PRESSED:
            AudioManager.play_menu("Decision")
            self.scene_manager.change_scene(
                "MainMenu",
                transition_in=IntegrateDown(1500, easing_func=ease_in_out_expo),
                transition_out=DisintegrateUp(1500, easing_func=ease_in_out_expo)
            )

    def update(self, dt: float) -> None:
        self.event_manager.update(dt)
        self._elapsed_time += dt

    def render(self, gfx: Gfx) -> None:
        width, height = gfx.size
        draw_backdrop(gfx)
        draw_pair(gfx, width // 2 - 230, 288)
        gfx.draw_text(self._title_font, self.title, width // 2, height // 5, WHITE, center=True)
        if self._elapsed_time % self.BLINK_INTERVAL < 0.7 * self.BLINK_INTERVAL:
            label = self.event_manager.label_of("ACTION", self.event_manager.pad_in_use)
            gfx.draw_text(self._prompt_font, f"{label} pour commencer", width // 2, 880, AMBER, center=True)
