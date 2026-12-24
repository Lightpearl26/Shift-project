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
from typing import TYPE_CHECKING, Iterable
import numpy as np
import pyvkgame as pv

# import tilemap components
from ..header import BOTH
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
CORNERS: tuple[str, ...] = ("TL", "TR", "BL", "BR")
# same order as TilemapData.get_tile_neighbors
NEIGHBOR_OFFSETS: tuple[tuple[int, int], ...] = ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0),
                                                 (-1, 1), (0, 1), (1, 1))
OUTSIDE: int = -2       # cell beyond the map: connects to every tile
NEAREST = pv.sprite_sampler(pv.Filter.NEAREST)


# ----- TileBatch class ----- #
class TileBatch:
    """
    Every tile quarter of a tilemap, four per cell in row order: sprite records, their uv for
    each animation frame and the tile each one belongs to (-1: nothing to draw).
    """
    __slots__ = ("source", "size", "grid", "table", "textures", "sprites", "uvs", "tids",
                 "animated")

    def __init__(self, tm: TilemapData) -> None:
        self.source: TilemapData = tm
        self.size: tuple[int, int] = (tm.width, tm.height)
        self.table, self.textures = _corner_uvs(tm)
        count, half = tm.width * tm.height, tm.tileset.tile_size // 2
        # tile ids with a border of OUTSIDE cells
        self.grid = np.full((tm.height + 2, tm.width + 2), OUTSIDE, np.intp)
        self.grid[1:-1, 1:-1] = np.asarray(tm.grid, np.intp).reshape(tm.height, tm.width)
        self.sprites = pv.sprite_array(count * 4)
        self.sprites["size"], self.sprites["sampler"] = half, NEAREST
        ys, xs = np.divmod(np.arange(count), tm.width)
        corners = np.arange(4)
        self.sprites["pos"][:, 0] = (xs[:, None] * half * 2 + corners % 2 * half).ravel()
        self.sprites["pos"][:, 1] = (ys[:, None] * half * 2 + corners // 2 * half).ravel()
        self.uvs = np.zeros((count * 4, self.table.shape[3], 4), np.float32)
        self.tids = np.full(count * 4, -1, np.intp)
        self.animated = self.table.shape[3] > 1
        self._fill(np.arange(count))

    def update(self, tm: TilemapData, cells: Iterable[tuple[int, int]]) -> None:
        """Read again these cells of the grid; their neighbours reconnect to them."""
        width, height = self.size
        touched = set()
        for x, y in cells:
            self.grid[y + 1, x + 1] = tm.grid[y][x]
            touched.update(ny * width + nx
                           for ny in range(max(0, y - 1), min(height, y + 2))
                           for nx in range(max(0, x - 1), min(width, x + 2)))
        if touched:
            self._fill(np.fromiter(touched, np.intp, len(touched)))

    def _fill(self, cells: np.ndarray) -> None:
        """Compute the quarters of these cells (indices in row order)."""
        ys, xs = np.divmod(cells, self.size[0])
        tids = self.grid[ys + 1, xs + 1]
        neighbors = []
        for dx, dy in NEIGHBOR_OFFSETS:
            other = self.grid[ys + 1 + dy, xs + 1 + dx]
            neighbors.append((other == tids) | (other == OUTSIDE))
        known = np.where((tids >= 0) & (tids < len(self.textures)), tids, -1)
        for i, corner in enumerate(CORNERS):
            bits = sum(neighbors[b].astype(np.intp) << j
                       for j, b in enumerate(CORNER_NEIGHBORS[corner]))
            rows = cells * 4 + i
            self.tids[rows] = known
            self.uvs[rows] = self.table[known, i, bits]
            self.sprites["uv"][rows] = self.uvs[rows, 0]
            self.sprites["texture"][rows] = self.textures[known]

    def draw(self, gfx: Gfx, tm: TilemapData, origin: tuple[float, float],
             view: tuple[float, float, float, float], viewer: str | None = None) -> None:
        """
        Draw the quarters inside view (local x0, y0, x1, y1) with the tilemap at origin; without the
        tiles that the viewer, KAEL or SORA, does not see.
        """
        pos = self.sprites["pos"]
        half = tm.tileset.tile_size // 2
        x0, y0, x1, y1 = view
        rows = np.flatnonzero((self.tids >= 0) & (pos[:, 0] > x0 - half) & (pos[:, 0] < x1)
                              & (pos[:, 1] > y0 - half) & (pos[:, 1] < y1))
        if viewer is not None and any(t.seen_by not in (BOTH, viewer) for t in tm.tileset.tiles):
            seen = np.fromiter((t.seen_by in (BOTH, viewer) for t in tm.tileset.tiles), bool)
            rows = rows[seen[self.tids[rows]]]
        if not len(rows):
            return
        sel = self.sprites[rows]
        if self.animated:
            frames = np.fromiter((t.animation_frame for t in tm.tileset.tiles), np.intp)
            sel["uv"] = self.uvs[rows, frames[self.tids[rows]]]
        if origin != (0, 0):
            sel["pos"] += origin
        gfx.renderer.draw_sprites(sel)


def _corner_uvs(tm: TilemapData) -> tuple[np.ndarray, np.ndarray]:
    """
    uv of every (tile, corner, neighbour bits, animation frame) of a tileset, and the texture
    index of each tile.
    """
    tiles, ts = tm.tileset.tiles, tm.tileset.tile_size
    half = ts // 2
    frames = max((len(t.graphics) for t in tiles), default=1)
    table = np.zeros((max(1, len(tiles)), 4, 8, frames, 4), np.float32)
    for tid, tile in enumerate(tiles):
        for i, corner in enumerate(CORNERS):
            for bits in range(8):
                cx, cy = AUTOTILEBITMASKS[tile.autotilebitmask][corner][CORNER_BITMASK[bits]]
                sx, sy = cx * ts + half * (i % 2), cy * ts + half * (i // 2)
                for f in range(frames):
                    region = tile.graphics[f % len(tile.graphics)]
                    table[tid, i, bits, f] = _uv(region, sx, sy, half)
    return table, np.array([t.graphics[0].texture.index for t in tiles] or [0])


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
    def batch(cls, tm: TilemapData) -> TileBatch:
        """The tiles of a map, ready to be drawn."""
        batch = cls._batches.get(tm.name)
        if batch is None or batch.source is not tm or batch.size != (tm.width, tm.height):
            batch = cls._batches[tm.name] = TileBatch(tm)
        return batch

    @classmethod
    def update_tiles(cls, tilemap: TilemapData, cells: Iterable[tuple[int, int]]) -> None:
        """Show the new tiles of these cells (tilemap.grid was modified in place)."""
        batch = cls._batches.get(tilemap.name)
        if batch is not None and batch.source is tilemap:
            batch.update(tilemap, cells)

    @classmethod
    def render(cls, tilemap: TilemapData, gfx: Gfx, camera: Camera,
               parallax_camera: Camera | None = None, viewer: str | None = None) -> None:
        """
        Render the parallax layers then the tilemap, inside gfx.world() with the world camera
        placed at camera.rect.topleft. parallax_camera: place the parallax layers as this
        other camera would see them (the editor shows what the game camera shows). viewer: KAEL
        or SORA, who does not see all the tiles; None sees them all.
        """
        shown = camera.rect
        cam = (parallax_camera or camera).rect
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
                view = (shown.x - ox, shown.y - oy, shown.right - ox, shown.bottom - oy)
                area = None
            if isinstance(parallax, FixedParallaxData):
                if area:
                    gfx.draw_image(parallax.img, ox + area[0], oy + area[1], src=area)
                else:
                    gfx.draw_image(parallax.img, ox, oy)
            else:
                cls.batch(parallax.tm).draw(gfx, parallax.tm, (ox, oy), view, viewer)
        cls.batch(tilemap).draw(gfx, tilemap, (0, 0), (shown.left, shown.top, shown.right, shown.bottom), viewer)


def _parallax_offset(cam_pos: int, cam_size: int, map_size: int, p_size: int) -> float:
    """Screen offset of a parallax layer along one axis."""
    if map_size > cam_size:
        return -(p_size - cam_size) * (cam_pos / (map_size - cam_size))
    return (map_size - p_size) / 2 + (cam_size - map_size) / 2
