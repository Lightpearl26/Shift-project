# -*- coding: utf-8 -*-

"""
game_libs.managers.display
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 3.0
___________________________________________________________________________________________________
Description:
    This module exposes the `DisplayManager` class which owns the pyvkgame window and
    renderer, the frame timing (delta time, FPS cap when vsync is off) and the GPU
    post-process (luminosity, contrast, gamma, colorblind simulation).
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import needed built-in modules
from __future__ import annotations
from datetime import datetime
from pathlib import Path
from time import perf_counter, sleep

# import external modules
import cv2
import pyvkgame as pv

# import config
from .. import config

# import logger
from .. import logger

# import game_libs
from ..assets_cache import AssetsCache
from ..rendering.gfx import Gfx
from ..rendering.scenery import load_shaders
from .event import EventManager

COLORBLIND_MODES: tuple[str, ...] = ("none", "protanopia", "deuteranopia", "tritanopia")


# ----- DisplayManager class ----- #
class DisplayManager:
    """
    DisplayManager object

    Class-level singleton: init() once, then tick() at the start of every frame and
    begin_frame() / end_frame() around the drawing (skipped when begin_frame() is False).
    """
    window: pv.Window | None = None
    renderer: pv.Renderer | None = None
    gfx: Gfx | None = None
    _vsync: bool = True
    _fps_cap: int = 0
    _dt: float = 0.0
    _last: float = 0.0
    _screenshot: Path | None = None
    _dlss: bool = False
    _reflex: bool = False

    @classmethod
    def init(cls, window: pv.Window | None = None, renderer: pv.Renderer | None = None,
             show_cursor: bool = config.SHOW_CURSOR) -> None:
        """
        Create the window and the renderer (or adopt existing ones, as tests do).

        Args:
            - window (pv.Window | None): Window to use.
            - renderer (pv.Renderer | None): Renderer to use (only one may exist per process).
            - show_cursor (bool): Keep the mouse cursor visible over the window.
        """
        cls.window = window or pv.Window(config.WINDOW_CAPTION, *config.WINDOW_SIZE,
                                         decorated=False)
        cls.renderer = renderer or pv.Renderer(
            cls.window, vsync=cls._vsync, app_name="Shift", logical_size=config.WINDOW_SIZE,
            streamline=True)
        cls.renderer.clear_color = cls.renderer.letterbox_color = (0, 0, 0)
        cls.show_cursor(show_cursor)
        cls.gfx = Gfx(cls.renderer, config.WINDOW_SIZE)
        cls.renderer.post_effects = [cls.gfx.load_color_grade()]
        cls.gfx.load_shockwave()
        load_shaders(cls.gfx)
        EventManager.bind(cls.window)
        AssetsCache.bind(cls.renderer)
        cls._last = perf_counter()
        logger.info(f"[DisplayManager] Renderer ready ({cls.renderer.present_mode})")

    # ----- Frame ----- #
    @classmethod
    def tick(cls) -> None:
        """Wait for the FPS cap (vsync off only), measure the delta time and poll input."""
        if cls._fps_cap and not cls._vsync:
            target = cls._last + 1.0 / cls._fps_cap
            spare = target - perf_counter() - 0.002     # read once: time goes on between two readings
            if spare > 0:
                sleep(spare)
            while perf_counter() < target:
                pass
        now = perf_counter()
        cls._dt, cls._last = now - cls._last, now
        cls.window.poll_events()

    @classmethod
    def get_delta_time(cls) -> float:
        """Seconds elapsed between the last two ticks."""
        return cls._dt

    @classmethod
    def begin_frame(cls) -> bool:
        """Start drawing; False when nothing can be drawn (minimised window)."""
        if not cls.renderer.begin_frame():
            return False
        cls.gfx.begin()
        return True

    @classmethod
    def end_frame(cls) -> None:
        """Submit and present the frame."""
        cls.gfx.end()
        if cls._screenshot is None:
            cls.renderer.end_frame()
            return
        image = cls.renderer.end_frame(capture=True)
        cls._screenshot.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(cls._screenshot), cv2.cvtColor(image, cv2.COLOR_RGBA2BGR))
        logger.info(f"[DisplayManager] Screenshot saved to: {cls._screenshot}")
        cls._screenshot = None

    @classmethod
    def screenshot(cls) -> Path:
        """Save the next presented frame as a timestamped PNG; returns its path."""
        name = f"screenshot_{datetime.now():%Y%m%d_%H%M%S_%f}.png"
        cls._screenshot = Path(config.SCREENSHOTS_FOLDER) / name
        return cls._screenshot

    @classmethod
    def should_close(cls) -> bool:
        """The player asked to quit (close button, Alt+F4 or request_quit())."""
        return cls.window.should_close

    @classmethod
    def request_quit(cls) -> None:
        """Ask the main loop to stop."""
        cls.window.close()

    # ----- Window ----- #
    @classmethod
    def is_fullscreen(cls) -> bool:
        """Check if the window is fullscreen."""
        return cls.window.mode != pv.WindowMode.WINDOWED

    @classmethod
    def toggle_fullscreen(cls) -> None:
        """Switch between borderless fullscreen and a window."""
        cls.window.mode = (pv.WindowMode.WINDOWED if cls.is_fullscreen()
                           else pv.WindowMode.BORDERLESS)

    @classmethod
    def show_cursor(cls, visible: bool) -> None:
        """Show or hide the mouse cursor over the window."""
        cls.window.cursor_mode = pv.CursorMode.NORMAL if visible else pv.CursorMode.HIDDEN

    @classmethod
    def set_canvas(cls, size: tuple[int, int] | None) -> None:
        """Draw in a canvas of this size fitted to the window, or None: the window itself."""
        cls.renderer.logical_size = size
        cls.gfx.size = cls.renderer.logical_size

    @classmethod
    def set_vsync(cls, enabled: bool) -> None:
        """Enable or disable vertical sync."""
        cls._vsync = enabled
        if cls.renderer is not None:
            cls.renderer.vsync = enabled

    @classmethod
    def set_fps_cap(cls, fps: int) -> None:
        """FPS cap applied when vsync is off (0 = unlimited)."""
        cls._fps_cap = max(0, fps)

    # ----- Gameplay scaling ----- #
    @classmethod
    def set_dlss(cls, enabled: bool) -> None:
        """Use DLSS in gameplay when available (applied on the next enter_gameplay())."""
        cls._dlss = enabled

    @classmethod
    def set_reflex(cls, enabled: bool) -> None:
        """Use NVIDIA Reflex low latency when available."""
        cls._reflex = enabled
        if cls.renderer is not None and cls.reflex_available():
            cls.renderer.reflex_mode = (pv.ReflexMode.LOW_LATENCY if enabled
                                        else pv.ReflexMode.OFF)

    @classmethod
    def dlss_available(cls) -> bool:
        """DLSS can run on this machine."""
        return cls.renderer.dlss_available

    @classmethod
    def reflex_available(cls) -> bool:
        """NVIDIA Reflex low latency can run on this machine."""
        return cls.renderer.reflex_low_latency_available

    @classmethod
    def enter_gameplay(cls) -> None:
        """
        Gameplay keeps the native 1920x1080 canvas (sharp pixel art). With DLSS on, the canvas
        goes through DLSS (DLAA at 1080p) and the interface moves to a full-resolution layer
        drawn after it.
        """
        r = cls.renderer
        dlss = cls._dlss and cls.dlss_available()
        r.scale_mode = pv.ScaleMode.DLSS if dlss else pv.ScaleMode.FIT
        cls.gfx.use_motion(dlss)
        cls.gfx.use_ui_layer(dlss)
        cls.reset_history()
        logger.info(f"[DisplayManager] Gameplay: {r.scale_mode.name} at {r.logical_size}")

    @classmethod
    def leave_gameplay(cls) -> None:
        """Back to the canvas fitted to the window, without DLSS."""
        cls.renderer.scale_mode = pv.ScaleMode.FIT
        cls.gfx.use_motion(False)
        cls.gfx.use_ui_layer(False)

    @classmethod
    def reset_history(cls) -> None:
        """Drop the DLSS history (scene cut, level load)."""
        if cls.renderer is not None:
            cls.renderer.dlss_reset()

    # ----- Post-process ----- #
    @classmethod
    def set_luminosity(cls, value: float) -> None:
        """Set the luminosity multiplier."""
        cls.gfx.color_grade["luminosity"] = value

    @classmethod
    def set_contrast(cls, value: float) -> None:
        """Set the contrast multiplier."""
        cls.gfx.color_grade["contrast"] = value

    @classmethod
    def set_gamma(cls, value: float) -> None:
        """Set the gamma value."""
        cls.gfx.color_grade["gamma"] = value

    @classmethod
    def set_colorblind_mode(cls, mode: str) -> None:
        """Set the colorblind simulation (one of COLORBLIND_MODES)."""
        cls.gfx.color_grade["colorblind_mode"] = COLORBLIND_MODES.index(mode)

    @classmethod
    def shutdown(cls) -> None:
        """Free the GPU resources and close the window."""
        if cls.renderer is not None:
            cls.renderer.close()
        logger.info("[DisplayManager] Display shutdown complete")
