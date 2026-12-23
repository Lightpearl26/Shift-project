# -*- coding: utf-8 -*-

"""
game_libs.scenes.welcome
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 2.0
___________________________________________________________________________________________________
Description:
    Welcome Scene of the game. Rendering the title of the game and a prompt that beats to start.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import needed built-in modules
from __future__ import annotations
from math import cos, pi, sin
from typing import TYPE_CHECKING

# import game_libs
from ..assets_cache import AssetsCache
from ..managers.audio import AudioManager
from ..managers.event import KeyState
from ..transitions import light
from ..transitions.easing import ease_out_cubic
from ..rendering.menu_scene import CENTERED, draw_hall
from ..rendering.menu_view import AMBER, INK, draw_title
from .base import BaseScene, FONT_PATH

if TYPE_CHECKING:
    from ..rendering.gfx import Gfx


# ----- WelcomeScene class ----- #
class WelcomeScene(BaseScene):
    """
    WelcomeScene object
    """
    BEAT: float = 1.8       # s, of the prompt
    COMING: float = 0.9     # s, of the title

    def __init__(self) -> None:
        super().__init__("Welcome")
        self.title = "SHIFT PROJECT"
        self._title_font = self._prompt_font = None
        self._elapsed_time: float = 0.0

    def init(self) -> None:
        self._title_font = AssetsCache.load_font(FONT_PATH, 128)
        self._prompt_font = AssetsCache.load_font(FONT_PATH, 32)

    def on_enter(self) -> None:
        self._elapsed_time = 0.0
        AudioManager.play_bgm("welcome_theme", loops=-1, fadein_ms=1000)

    def on_exit(self) -> None:
        AudioManager.stop_bgm(fadeout_ms=500)

    def handle_events(self) -> None:
        if self.event_manager.get_keys().get("ACTION") == KeyState.PRESSED:
            AudioManager.play_menu("Decision")
            self.scene_manager.change_scene("MainMenu", **light())

    def update(self, dt: float) -> None:
        self.event_manager.update(dt)
        self._elapsed_time += dt

    def render(self, gfx: Gfx) -> None:
        middle, time = gfx.size[0] // 2, self._elapsed_time
        draw_hall(gfx, time, CENTERED)
        come = ease_out_cubic(min(1.0, time / self.COMING))
        draw_title(gfx, self._title_font, self.title, middle, 230 - 90 * (1 - come) + 5 * sin(time * 1.3), come, center=True)
        label = self.event_manager.label_of("ACTION", self.event_manager.pad_in_use)
        seen = come * (0.65 - 0.35 * cos(2 * pi * time / self.BEAT))
        gfx.draw_text(self._prompt_font, f"{label} pour commencer", middle + 3, 963, (*INK, 255 * seen), center=True)
        gfx.draw_text(self._prompt_font, f"{label} pour commencer", middle, 960, (*AMBER, 255 * seen), center=True)
