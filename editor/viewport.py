# -*- coding: utf-8 -*-

"""
editor.viewport
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    View of the map in the editor: position, zoom, and its drawing by the renderers of the game,
    with the marks of the editor on top.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from dataclasses import dataclass
from contextlib import nullcontext
from math import ceil, floor
from typing import TYPE_CHECKING, Callable

# import external modules
import numpy as np
from pyvkgame import Region

# import game_libs
from game_libs import config
from game_libs.geometry import Rect, Vector2
from game_libs.level.components import Camera, clamp_camera
from game_libs.rendering.entity_renderer import EntityRenderer
from game_libs.rendering.level_renderer import cameras, on_screen
from game_libs.rendering.scenery import scenery
from game_libs.rendering.tilemap_renderer import TilemapRenderer
from game_libs.ui import contains, theme

if TYPE_CHECKING:
    from pyvkgame import Texture
    from game_libs.level.tilemap import TileData
    from game_libs.level.level import Level
    from game_libs.level.tilemap import TilemapData
    from game_libs.rendering.gfx import Gfx
    from .tile_ops import Cell

ZOOMS: tuple[float, ...] = (0.125, 0.25, 0.5, 1, 2, 4)
GRID_ZOOM: float = 0.5          # below, the lines would hide the map
GRID_COLOR = (255, 255, 255, 50)
SOLID_COLOR = (255, 60, 60, 90)
FRAME_COLOR = (255, 200, 80)


@dataclass
class Overlays:
    """Marks shown over the map."""
    grid: bool = False
    collisions: bool = False
    game_frame: bool = False


def thumbnail(tile: TileData) -> Region:
    """One tile standing for all the shapes this kind of tile takes on a map."""
    region = tile.graphics[0]
    return Region(region.texture, (*tuple(region.rect)[:2], tile.size, tile.size))


# ----- Viewport class ----- #
class Viewport:
    """
    Viewport object

    Attributes:
        - x, y (float): Point of the level at the top-left of the view.
        - zoom (float): Screen pixels per level pixel, one of ZOOMS.
        - rect (Rect): Place of the view in the window.
    """

    def __init__(self) -> None:
        self.x: float = 0.0
        self.y: float = 0.0
        self.zoom: float = 1
        self.rect: Rect = Rect(0, 0, 1, 1)
        self.tile_size: int = 48
        self._target: Texture | None = None
        self._game: Texture | None = None       # what the player would see

    # ----- Coordinates ----- #
    def world_at(self, screen: tuple[float, float]) -> tuple[float, float]:
        """Point of the level under a point of the window."""
        return (self.x + (screen[0] - self.rect.x) / self.zoom,
                self.y + (screen[1] - self.rect.y) / self.zoom)

    def cell_at(self, screen: tuple[float, float]) -> Cell:
        """Tile under a point of the window; it may lie outside the map."""
        x, y = self.world_at(screen)
        return floor(x / self.tile_size), floor(y / self.tile_size)

    @property
    def center(self) -> tuple[float, float]:
        """Point of the level in the middle of the view."""
        return self.x + self.rect.w / self.zoom / 2, self.y + self.rect.h / self.zoom / 2

    # ----- Moves ----- #
    def move_to(self, x: float, y: float) -> None:
        """Put a point of the level at the top-left, on a whole screen pixel."""
        self.x, self.y = round(x * self.zoom) / self.zoom, round(y * self.zoom) / self.zoom

    def center_on(self, x: float, y: float) -> None:
        """Put a point of the level in the middle."""
        self.move_to(x - self.rect.w / self.zoom / 2, y - self.rect.h / self.zoom / 2)

    def zoom_at(self, screen: tuple[float, float], steps: int) -> None:
        """Zoom in (steps > 0) or out, keeping what is under a point of the window."""
        x, y = self.world_at(screen)
        index = max(0, min(len(ZOOMS) - 1, ZOOMS.index(self.zoom) + steps))
        self.zoom = ZOOMS[index]
        self.move_to(x - (screen[0] - self.rect.x) / self.zoom,
                     y - (screen[1] - self.rect.y) / self.zoom)

    def fit(self, width: float, height: float) -> None:
        """Show a whole map of this size, without enlarging it."""
        fitting = [z for z in ZOOMS if z <= 1 and width * z <= self.rect.w and height * z <= self.rect.h]
        self.zoom = max(fitting, default=ZOOMS[0])
        self.center_on(width / 2, height / 2)

    # ----- Drawing ----- #
    def render(self, gfx: Gfx, level: Level, overlays: Overlays, tilemap: TilemapData | None = None,
               marks: Callable[[Gfx], None] | None = None) -> None:
        """
        Draw the level in self.rect. tilemap: draw this background map alone instead. marks:
        draws more, in level coordinates.
        """
        if self._target is None or self._target.size != self.rect.size:
            self._target = gfx.renderer.create_render_target(*self.rect.size)
        shown = tilemap or level.tilemap
        self.tile_size = shown.tileset.tile_size
        map_w, map_h = shown.width * self.tile_size, shown.height * self.tile_size
        with gfx.view(self._target, self.x, self.y, self.zoom):
            view = (self.x, self.y, self.rect.w / self.zoom, self.rect.h / self.zoom)
            with nullcontext() if tilemap else scenery(gfx, level, view):
                TilemapRenderer.render(shown, gfx, self._camera(), parallax_camera=self._game_camera(shown))
                self._hide_outside(gfx, map_w, map_h)
                if tilemap is None:
                    EntityRenderer.render(level, gfx, 1.0, bare=True)
            if overlays.collisions:
                self._draw_solid(gfx, shown)
            if overlays.grid and self.zoom >= GRID_ZOOM:
                self._draw_grid(gfx, shown)
            if overlays.game_frame:
                size = config.CAMERA_SIZE
                center = clamp_camera(Vector2(self.center), size, shown)
                gfx.draw_rect((center.x - size[0] / 2, center.y - size[1] / 2, *size), FRAME_COLOR,
                              thickness=2 / self.zoom)
            if marks is not None:
                marks(gfx)
        gfx.draw_image(self._target, self.rect.x, self.rect.y)

    def render_game(self, gfx: Gfx, level: Level, above: Callable[[Gfx, tuple[int, int]], None]) -> None:
        """Draw in self.rect what the camera of the level sees. above: draws over it, as over the game."""
        size = config.CAMERA_SIZE
        if self._game is None:
            self._game = gfx.renderer.create_render_target(*size)
        center, scale = on_screen(level.camera)
        camera, far = cameras(center, scale, size, level)
        view = (center.x - size[0] / 2 / scale, center.y - size[1] / 2 / scale, size[0] / scale, size[1] / scale)
        with gfx.view(self._game, *view[:2], scale):
            with scenery(gfx, level, view):
                TilemapRenderer.render(level.tilemap, gfx, camera, parallax_camera=far)
                EntityRenderer.render(level, gfx, 1.0)
            with gfx.ui():
                above(gfx, size)
        gfx.draw_rect(tuple(self.rect), theme.PANEL_DARK)
        place = self.game_place()
        gfx.draw_image(self._game, place.x, place.y, size=place.size, smooth=True)

    def game_place(self) -> Rect:
        """Where render_game() draws, as large as it fits."""
        width, height = config.CAMERA_SIZE
        scale = min(self.rect.w / width, self.rect.h / height)
        w, h = round(width * scale), round(height * scale)
        return Rect(self.rect.x + (self.rect.w - w) // 2, self.rect.y + (self.rect.h - h) // 2, w, h)

    def game_pixel(self, screen: tuple[float, float]) -> tuple[float, float] | None:
        """Point of the screen of the game under a point of what render_game() draws, or None beside it."""
        place = self.game_place()
        if not contains(place, screen):
            return None
        return ((screen[0] - place.x) * config.CAMERA_SIZE[0] / place.w,
                (screen[1] - place.y) * config.CAMERA_SIZE[1] / place.h)

    def game_point(self, screen: tuple[float, float], level: Level) -> tuple[float, float] | None:
        """Point of the level under a point of what render_game() draws, or None beside it."""
        pixel, (center, scale) = self.game_pixel(screen), on_screen(level.camera)
        if pixel is None:
            return None
        width, height = config.CAMERA_SIZE
        return center.x + (pixel[0] - width / 2) / scale, center.y + (pixel[1] - height / 2) / scale

    def _camera(self) -> Camera:
        """Camera covering the view, on whole even pixels so that its rect is exact."""
        left, top = floor(self.x), floor(self.y)
        half_w = ceil(self.rect.w / self.zoom / 2) + 1
        half_h = ceil(self.rect.h / self.zoom / 2) + 1
        return Camera(Vector2(left + half_w, top + half_h), (half_w * 2, half_h * 2))

    def _game_camera(self, tilemap: TilemapData) -> Camera:
        """
        Camera placing the backgrounds: the one of the game in the middle of the view, or a
        camera as large as the view when it shows more than the game would.
        """
        size = config.CAMERA_SIZE if self.zoom >= 1 else self._camera().size
        pos = clamp_camera(Vector2(self.center), size, tilemap)
        return Camera(Vector2(round(pos.x), round(pos.y)), size)

    def _hide_outside(self, gfx: Gfx, map_w: int, map_h: int) -> None:
        """Backgrounds may be larger than the map: the game never shows that part."""
        left, top = self.x - 1, self.y - 1
        right = self.x + self.rect.w / self.zoom + 1
        bottom = self.y + self.rect.h / self.zoom + 1
        for x0, y0, x1, y1 in ((left, top, right, 0), (left, map_h, right, bottom),
                               (left, 0, 0, map_h), (map_w, 0, right, map_h)):
            if x1 > x0 and y1 > y0:
                gfx.draw_rect((x0, y0, x1 - x0, y1 - y0), theme.PANEL_DARK)

    def _visible_cells(self, tilemap: TilemapData) -> tuple[int, int, int, int]:
        """(first column, first row, last column + 1, last row + 1) shown."""
        ts = self.tile_size
        return (max(0, floor(self.x / ts)), max(0, floor(self.y / ts)),
                min(tilemap.width, ceil((self.x + self.rect.w / self.zoom) / ts)),
                min(tilemap.height, ceil((self.y + self.rect.h / self.zoom) / ts)))

    def _draw_solid(self, gfx: Gfx, tilemap: TilemapData) -> None:
        x0, y0, x1, y1 = self._visible_cells(tilemap)
        if x0 >= x1 or y0 >= y1:
            return
        tiles = np.array([row[x0:x1] for row in tilemap.grid[y0:y1]], np.intp)
        solid = np.array([bool(tile.hitbox) for tile in tilemap.tileset.tiles] + [False])
        known = (tiles >= 0) & (tiles < len(solid) - 1)
        ys, xs = np.nonzero(solid[np.where(known, tiles, -1)])
        if len(xs):
            pos = np.stack((xs + x0, ys + y0), axis=1) * self.tile_size
            gfx.draw_rects(pos, self.tile_size, np.full(len(xs), gfx.pack_color(SOLID_COLOR)))

    def _draw_grid(self, gfx: Gfx, tilemap: TilemapData) -> None:
        x0, y0, x1, y1 = self._visible_cells(tilemap)
        ts, line = self.tile_size, 1 / self.zoom
        for x in range(x0, x1 + 1):
            gfx.draw_rect((x * ts, y0 * ts, line, (y1 - y0) * ts), GRID_COLOR)
        for y in range(y0, y1 + 1):
            gfx.draw_rect((x0 * ts, y * ts, (x1 - x0) * ts, line), GRID_COLOR)
