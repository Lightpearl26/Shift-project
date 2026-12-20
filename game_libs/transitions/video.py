# -*- coding: utf-8 -*-

"""
game_libs.transitions.video
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 2.0
___________________________________________________________________________________________________
Description:
    Video transition: OpenCV decodes the frames, which update one texture drawn full screen.
    The transition lasts as long as the video (or loops until stopped).
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import needed built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING
import cv2

# import base transition
from .base import BaseTransition

if TYPE_CHECKING:
    from pathlib import Path
    from ..rendering.gfx import Gfx


# ----- VideoTransition class ----- #
class VideoTransition(BaseTransition):
    """
    Play a video as a transition between scenes.
    Supports common formats: .mp4, .avi, .mov, .webm
    """
    def __init__(self, video_path: Path | str, loop: bool = False) -> None:
        """
        Initialize the video transition.

        Args:
            - video_path (Path | str): Path to video file.
            - loop (bool): If True, loop the video instead of completing at its end.
        """
        super().__init__(1.0)  # replaced by the video length in start()
        self.video_path = video_path
        self.loop = loop
        self._capture: cv2.VideoCapture | None = None
        self._frame_duration: float = 1 / 30
        self._frame_index: int = -1
        self._texture = None

    def start(self) -> None:
        super().start()
        if self._capture is not None:
            self._capture.release()
        self._capture = cv2.VideoCapture(str(self.video_path))
        if not self._capture.isOpened():
            raise RuntimeError(f"Failed to open video: {self.video_path}")
        self._frame_duration = 1.0 / (self._capture.get(cv2.CAP_PROP_FPS) or 30.0)
        frames = int(self._capture.get(cv2.CAP_PROP_FRAME_COUNT))
        self._duration = float("inf") if self.loop else frames * self._frame_duration
        self._frame_index = -1

    def render(self, gfx: Gfx) -> None:
        if self._capture is None:
            return
        frame = None
        target = int(self._elapsed_time / self._frame_duration)
        while self._frame_index < target:
            ok, read = self._capture.read()
            if not ok:
                if not self.loop:
                    break
                self._capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
                self._elapsed_time = self._frame_index = 0
                ok, read = self._capture.read()
            frame, self._frame_index = read, self._frame_index + 1
        if frame is not None:
            rgba = cv2.cvtColor(frame, cv2.COLOR_BGR2RGBA)
            if self._texture is None:
                self._texture = gfx.renderer.create_texture(rgba)
            else:
                self._texture.update(rgba)
        if self._texture is not None:
            gfx.draw_image(self._texture, 0, 0, size=gfx.size, smooth=True)

    def __del__(self) -> None:
        if self._capture is not None:
            self._capture.release()
