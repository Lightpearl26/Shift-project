# -*- coding: utf-8 -*-

"""
game_libs.scenes.studio
___________________________________________________________________________________________________
Description:
    The video of the studio, when the game starts. Any key or button passes it.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING

# import game_libs
from .. import logger
from ..transitions import FadeOut, LightIn, VideoTransition
from .base import BaseScene

if TYPE_CHECKING:
    from ..rendering.gfx import Gfx

VIDEO: str = "assets/video/Shift Intro.mp4"
LONGEST: float = 0.1        # s of a frame: the first one lasts as long as the game took to load


class StudioScene(BaseScene):
    """The video, then the title screen. A video that cannot be read is passed."""

    def __init__(self) -> None:
        super().__init__("Studio")
        self._video: VideoTransition | None = None

    def init(self) -> None:
        return

    def on_enter(self) -> None:
        self._video = VideoTransition(VIDEO)
        try:
            self._video.start()
        except RuntimeError as e:
            logger.error(f"[StudioScene] {e}")
            self._video = None

    def on_exit(self) -> None:
        self._video = None

    def update(self, dt: float) -> None:
        self.event_manager.update(dt)
        if self._video is not None and not self._video.is_complete:
            self._video.update(min(dt, LONGEST))

    def handle_events(self) -> None:
        events = self.event_manager
        if (self._video is None or self._video.is_complete or events.last_key_pressed() is not None
                or events.last_button_pressed() is not None):
            self.scene_manager.change_scene("Welcome", transition_out=FadeOut(200), transition_in=LightIn(700))

    def render(self, gfx: Gfx) -> None:
        gfx.fill((0, 0, 0, 255))
        if self._video is not None:
            self._video.render(gfx)
