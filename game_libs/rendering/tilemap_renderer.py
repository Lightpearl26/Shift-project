# -*- coding: utf-8 -*-

"""
game_libs.rendering.tilemap_renderer
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 2.0
___________________________________________________________________________________________________
Description:
    Renders tilemaps and their parallax layers. Each tile is drawn as four autotiled
    quarters: a tilemap is turned once into a numpy sprite batch, then every frame the
    visible quarters are selected, given their animation frame and drawn in one call.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
from __future__ import annotations
from typing import TYPE_CHECKING
import numpy as np
import pyvkgame as pv

# import tilemap components
from ..level.tilemap import FixedParallaxData, TilemapData

if TYPE_CHECKING:
    from ..level.components import Camera
    from .gfx import Gfx

# ----- Constants of the module ----- #
AUTOTILEBITMASKS: dict[str, dict[str, list[tuple[int, int]]]] = {
    "field": {
        "TL": [(0, 0), (0, 2), (1, 1), (1, 0), (1, 2)],
        "TR": [(0, 0), (0, 1), (1, 2), (1, 0), (0, 2)],
        "BR": [(0, 0), (1, 1), (0, 2), (1, 0), (0, 1)],
        "BL": [(0, 0), (1, 2), (0, 1), (1, 0), (1, 1)],
    },
    "wall": {
        "TL": [(0, 0), (0, 1), (1, 0), (1, 1), (1, 1)],
        "TR": [(1, 0), (0, 0), (1, 1), (0, 1), (0, 1)],
        "BR": [(1, 1), (1, 0), (0, 1), (0, 0), (0, 0)],
        "BL": [(0, 1), (1, 1), (0, 0), (1, 0), (1, 0)]
    },
    "fall": {
        "TL": [(0, 0), (0, 0), (1, 0), (1, 0), (1, 0)],
        "TR": [(1, 0), (0, 0), (1, 0), (0, 0), (0, 0)],
        "BR": [(1, 0), (1, 0), (0, 0), (0, 0), (0, 0)],
        "BL": [(0, 0), (1, 0), (0, 0), (1, 0), (1, 0)]
    },
    "unique": dict.fromkeys(("TL", "TR", "BR", "BL"), [(0, 0)] * 5),
}
# neighbors (see TilemapData.get_tile_neighbors) read by each corner: vertical, horizontal, diagonal
CORNER_NEIGHBORS: dict[str, tuple[int, int, int]] = {
    "TL": (1, 3, 0), "TR": (4, 1, 2), "BL": (3, 6, 5), "BR": (6, 4, 7)
}
# bitmask -> 0 none, 1 vertical, 2 horizontal, 3 both, 4 filled
CORNER_BITMASK: tuple[int, ...] = (0, 1, 2, 3, 0, 1, 2, 4)
NEAREST = pv.sprite_sampler(pv.Filter.NEAREST)


# ----- TileBatch class ----- #
class TileBatch:
    """
    Every tile quarter of a tilemap: sprite records, their uv for each animation frame
    and the tile each one belongs to.
    """
    __slots__ = ("sprites", "uvs", "tids", "rows", "animated")

    def __init__(self, tm: TilemapData) -> None:
        ts = tm.tileset.tile_size
        half = ts // 2
        frames = max(len(t.graphics) for t in tm.tileset.tiles)
        pos, uvs, tids, textures = [], [], [], []
        for y, row in enumerate(tm.grid):
            for x, tid in enumerate(row):
                if tid == -1:
                    continue
                tile = tm.tileset.tiles[tid]
                neighbors = tm.get_tile_neighbors(x, y)
                for i, corner in enumerate(("TL", "TR", "BL", "BR")):
                    ox, oy = half * (i % 2), half * (i // 2)
                    bits = sum(neighbors[b] << j for j, b in enumerate(CORNER_NEIGHBORS[corner]))
                    cx, cy = AUTOTILEBITMASKS[tile.autotilebitmask][corner][CORNER_BITMASK[bits]]
                    sx, sy = cx * ts + ox, cy * ts + oy
                    regions = [tile.graphics[f % len(tile.graphics)] for f in range(frames)]
                    uvs.append([_uv(r, sx, sy, half) for r in regions])
                    pos.append((x * ts + ox, y * ts + oy))
                    tids.append(tid)
                    textures.append(tile.graphics[0].texture.index)
        self.uvs = np.array(uvs, np.float32).reshape(len(pos), frames, 4)
        self.tids = np.array(tids, np.intp)
        self.rows = np.arange(len(pos))
        self.animated = frames > 1
        self.sprites = pv.sprite_array(len(pos))
        self.sprites["size"] = half
        self.sprites["sampler"] = NEAREST
        if pos:
            self.sprites["pos"] = pos
            self.sprites["texture"] = textures
            self.sprites["uv"] = self.uvs[:, 0]

    def draw(self, gfx: Gfx, tm: TilemapData, origin: tuple[float, float],
             view: tuple[float, float, float, float]) -> None:
        """
        Draw the quarters inside view (local x0, y0, x1, y1) with the tilemap at origin.
        """
        pos = self.sprites["pos"]
        half = tm.tileset.tile_size // 2
        x0, y0, x1, y1 = view
        mask = ((pos[:, 0] > x0 - half) & (pos[:, 0] < x1)
                & (pos[:, 1] > y0 - half) & (pos[:, 1] < y1))
        sel = self.sprites[mask]
        if not len(sel):
            return
        if self.animated:
            frames = np.fromiter((t.animation_frame for t in tm.tileset.tiles), np.intp)
            idx = self.rows[mask]
            sel["uv"] = self.uvs[idx, frames[self.tids[idx]]]
        if origin != (0, 0):
            sel["pos"] += origin
        gfx.renderer.draw_sprites(sel)


def _uv(region: pv.Region, sx: int, sy: int, size: int) -> tuple[float, float, float, float]:
    """uv of the size x size square at (sx, sy) inside region."""
    tw, th = region.texture.size
    x, y = region.rect[0] + sx, region.rect[1] + sy
    return (x / tw, y / th, (x + size) / tw, (y + size) / th)


# ----- TilemapRenderer class ----- #
class TilemapRenderer:
    """
    Renderer of Tilemap
    """
    _batches: dict[str, TileBatch] = {}

    @classmethod
    def clear_cache(cls) -> None:
        """Forget the tile batches (tilemaps edited or reloaded)."""
        cls._batches.clear()

    @classmethod
    def _batch(cls, tm: TilemapData) -> TileBatch:
        if tm.name not in cls._batches:
            cls._batches[tm.name] = TileBatch(tm)
        return cls._batches[tm.name]

    @classmethod
    def render(cls, tilemap: TilemapData, gfx: Gfx, camera: Camera) -> None:
        """
        Render the parallax layers then the tilemap, inside gfx.world() with the world camera
        placed at camera.rect.topleft.
        """
        cam = camera.rect
        ts = tilemap.tileset.tile_size
        map_w, map_h = tilemap.width * ts, tilemap.height * ts
        for parallax in reversed(tilemap.parallax):
            if isinstance(parallax, FixedParallaxData):
                p_w, p_h = parallax.img.size
            else:
                ptm = parallax.tm
                p_w, p_h = ptm.width * ptm.tileset.tile_size, ptm.height * ptm.tileset.tile_size
            if cam.width >= map_w and cam.height >= map_h:
                # map smaller than the view: the part of the parallax behind the map, centred
                area = ((p_w - map_w) // 2, (p_h - map_h) // 2, map_w, map_h)
                ox = cam.x + (cam.width - map_w) // 2 - area[0]
                oy = cam.y + (cam.height - map_h) // 2 - area[1]
                view = (area[0], area[1], area[0] + map_w, area[1] + map_h)
            else:
                ox = cam.x + _parallax_offset(cam.left, cam.width, map_w, p_w)
                oy = cam.y + _parallax_offset(cam.top, cam.height, map_h, p_h)
                view = (cam.x - ox, cam.y - oy, cam.right - ox, cam.bottom - oy)
                area = None
            if isinstance(parallax, FixedParallaxData):
                if area:
                    gfx.draw_image(parallax.img, ox + area[0], oy + area[1], src=area)
                else:
                    gfx.draw_image(parallax.img, ox, oy)
            else:
                cls._batch(parallax.tm).draw(gfx, parallax.tm, (ox, oy), view)
        cls._batch(tilemap).draw(gfx, tilemap, (0, 0), (cam.left, cam.top, cam.right, cam.bottom))


def _parallax_offset(cam_pos: int, cam_size: int, map_size: int, p_size: int) -> float:
    """Screen offset of a parallax layer along one axis."""
    if map_size > cam_size:
        return -(p_size - cam_size) * (cam_pos / (map_size - cam_size))
    return (map_size - p_size) / 2 + (cam_size - map_size) / 2
