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
from typing import TYPE_CHECKING

# import game components
from ..geometry import Vector2
from ..level.components import Camera
from .entity_renderer import EntityRenderer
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
    """
    _last_camera_pos: Vector2 | None = None

    @classmethod
    def update(cls, level: Level) -> None:
        """Remember the camera and entity positions after a logic tick."""
        cls._last_camera_pos = Vector2(level.camera.pos)
        EntityRenderer.update(level)

    @classmethod
    def render(cls, gfx: Gfx, level: Level, alpha: float) -> None:
        """Render the level, alpha being the progress towards the next logic tick."""
        pos = level.camera.pos
        if cls._last_camera_pos is not None:
            pos = cls._last_camera_pos.lerp(pos, alpha)
        camera = Camera(Vector2(round(pos.x), round(pos.y)), level.camera.size)
        gfx.set_world_camera(*camera.rect.topleft)
        with gfx.world():
            TilemapRenderer.render(level.tilemap, gfx, camera)
            EntityRenderer.render(level, gfx, alpha)
            if config.DEBUG_NAVGRAPH:
                NavDebugRenderer.render(gfx, level)
