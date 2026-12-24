# -*- coding: utf-8 -*-

"""
game_libs.rendering.level_renderer
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 2.0
___________________________________________________________________________________________________
Description:
    Renders a level in the world pass: places the world camera at the camera position
    interpolated between two logic ticks (snapped to whole pixels), then draws the tilemap
    and the entities.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
from __future__ import annotations
from dataclasses import replace
from typing import TYPE_CHECKING

# import game components
from ..geometry import Vector2
from ..level.components import Camera, clamp_camera
from .abilities import draw_ring, through_wave
from .entity_renderer import EntityRenderer
from .scenery import scenery
from .label_view import draw_labels
from .tilemap_renderer import TilemapRenderer
from .nav_debug import NavDebugRenderer
from .. import config

if TYPE_CHECKING:
    from ..level.level import Level
    from .gfx import Gfx


# ----- LevelRenderer class ----- #
class LevelRenderer:
    """
    Renderer for levels

    Attributes:
        - shown (tuple[Vector2, float]): Centre and enlargement of the last picture drawn.
    """
    shown: tuple[Vector2, float] = (Vector2(0, 0), 1.0)
    _last_camera: Camera | None = None

    @classmethod
    def update(cls, level: Level) -> None:
        """Remember the camera and entity positions after a logic tick."""
        cls._last_camera = replace(level.camera, pos=Vector2(level.camera.pos))
        EntityRenderer.update(level)

    @classmethod
    def forget(cls) -> None:
        """Another level is shown: nothing is drawn on the way from the last one."""
        cls._last_camera = None
        EntityRenderer._last_pos.clear()

    @classmethod
    def render(cls, gfx: Gfx, level: Level, alpha: float) -> None:
        """Render the level, alpha being the progress towards the next logic tick."""
        now = level.camera
        if cls._last_camera is not None:
            now = _between(cls._last_camera, now, alpha)
        center, scale = cls.shown = on_screen(now)
        camera, far = cameras(center, scale, now.size, level)
        gfx.set_world_camera(center.x - now.size[0] / 2, center.y - now.size[1] / 2, scale)
        view = (center.x - now.size[0] / 2 / scale, center.y - now.size[1] / 2 / scale, now.size[0] / scale,
                now.size[1] / scale)
        ahead = alpha / config.TPS_MAX if config.TPS_MAX > 0 else 0.0
        with gfx.world():
            with through_wave(gfx, level, ahead), scenery(gfx, level, view, alpha):
                TilemapRenderer.render(level.tilemap, gfx, camera, parallax_camera=far)
                EntityRenderer.render(level, gfx, alpha)
            draw_ring(gfx, level, ahead)
            draw_labels(gfx, level, alpha)
            if config.DEBUG_NAVGRAPH:
                NavDebugRenderer.render(gfx, level)


# ----- Helpers ----- #
def _between(a: Camera, b: Camera, u: float) -> Camera:
    """The camera on its way from a to b."""
    def mix(x: float, y: float) -> float:
        return x + (y - x) * u

    return Camera(a.pos.lerp(b.pos, u), b.size, mix(a.zoom, b.zoom), mix(a.shake, b.shake),
                  (mix(a.wave[0], b.wave[0]), mix(a.wave[1], b.wave[1])))


def on_screen(camera: Camera) -> tuple[Vector2, float]:
    """Camera.shown(), on whole pixels of the screen."""
    center, scale = camera.shown()
    return Vector2(round(center.x * scale) / scale, round(center.y * scale) / scale), scale


def cameras(center: Vector2, scale: float, size: tuple[int, int], level: Level) -> tuple[Camera, Camera | None]:
    """
    Camera covering what is shown, and the one placing the backgrounds when it is another: they
    are as large as the screen, and must cover it even near the edges of the map.
    """
    camera = Camera(Vector2(round(center.x), round(center.y)), size)
    if scale == 1:
        return camera, None
    scenery = clamp_camera(center, size, level.tilemap)
    return camera, Camera(Vector2(round(scenery.x), round(scenery.y)), size)
