#-*- coding: utf-8 -*-

"""
SHIFT PROJECT libs
____________________________________________________________________________________________________
tileMap lib
version : 1.0
____________________________________________________________________________________________________
Contains all objects for tilmap
____________________________________________________________________________________________________
(c) Lafiteau Franck
"""

# import  external modules
from __future__ import annotations
from typing import Optional, TYPE_CHECKING
from dataclasses import dataclass
from ..geometry import Rect
from ..header import BOTH, KAEL

if TYPE_CHECKING:
    from pyvkgame import Region, Texture

# ----- TileData ----- #
@dataclass
class TileData:
    """
    Data of a tile
    """
    graphics: tuple[Region, ...]
    autotilebitmask: str = "unique"
    hitbox: int = 0
    size: int = 48
    animation_delay: float = 0.333 #s
    animation_frame: int = 0
    animation_time_left: float = 0.0 #s
    blueprint: Optional[dict] = None
    light: Optional[dict] = None    # see rendering.scenery
    see_through: bool = False       # solid, but the light goes through
    stops: str = BOTH               # KAEL: with him, the blocks and who walks; SORA: with her, who flies
    seen_by: str = BOTH

    def is_solid(self, who: str = KAEL) -> bool:
        """The tile stops this one."""
        return bool(self.hitbox) and self.stops in (BOTH, who)

# ----- TilesetData ----- #
@dataclass
class TilesetData:
    """
    Data of a Tileset
    """
    name: str
    tiles: list[TileData]
    tile_size: int

    def update_animation(self, dt: float) -> None:
        """
        update tiles animations
        """
        tile: TileData
        for tile in self.tiles:
            tile.animation_time_left -= dt
            if tile.animation_time_left < 0:
                tile.animation_time_left += tile.animation_delay
                tile.animation_frame = (tile.animation_frame + 1) % len(tile.graphics)


# ----- ParallaxData ----- #
@dataclass
class FixedParallaxData:
    """
    Data of a Parallax
    """
    img: Texture
    blueprint: Optional[dict] = None


@dataclass
class TilemapParallaxData:
    """
    Data of a Parallax
    """
    tm: TilemapData
    blueprint: Optional[dict] = None



# ----- TilemapData ----- #
@dataclass
class TilemapData:
    """
    Data of a Tilemap
    """
    name: str
    width: int
    height: int
    tileset: TilesetData
    bgm: str
    bgs: str
    grid: list[list[int]]
    parallax: list[ParallaxData]

    def _hitbox_at(self, x: int, y: int, who: str = KAEL) -> bool:
        """
        Test if the tile (x, y) stops this one
        """
        if 0 <= x < self.width and 0 <= y < self.height:
            tid = self.grid[y][x]
            return tid != -1 and self.tileset.tiles[tid].is_solid(who)
        return False

    def get_tile_neighbors(self, x: int, y: int) -> list[bool]:
        """
        Return a list of the neighbors connections to the tile in (x, y)
        the order of tiles are:
        (-1, -1), (0, -1), (1, -1),
        (-1,  0),          (1,  0),
        (-1,  1), (0,  1), (1,  1)
        If we are in border it return True by default
        """
        offset = [(-1, -1), (0, -1), (1, -1),
                  (-1,  0),          (1,  0),
                  (-1,  1), (0,  1), (1,  1)]
        neighbors = []
        for dx, dy in offset:
            tx, ty = x+dx, y+dy
            if 0 <= tx < self.width and 0 <= ty < self.height:
                neighbors.append(self.grid[ty][tx] == self.grid[y][x])
            else:
                neighbors.append(True)
        return neighbors

    def colliderect(self, rect: Rect, who: str = KAEL) -> bool:
        """
        Check if a Rect overlap a tile that stops this one
        """
        if rect.w <= 0 or rect.h <= 0:
            return False
        tile_size = self.tileset.tile_size
        tiles, grid = self.tileset.tiles, self.grid
        # tiles overlapping the rect (touching edges do not count)
        x0, x1 = max(0, rect.left // tile_size), min((rect.right - 1) // tile_size, self.width - 1)
        y0, y1 = max(0, rect.top // tile_size), min((rect.bottom - 1) // tile_size, self.height - 1)
        for y in range(y0, y1 + 1):
            row = grid[y]
            for x in range(x0, x1 + 1):
                tid = row[x]
                if tid != -1 and tiles[tid].hitbox and tiles[tid].stops in (BOTH, who):
                    return True
        return False

    def free_steps(self, rect: Rect, axis: str, sign: int, n: int, who: str = KAEL) -> int:
        """
        How many 1 px steps (at most n) rect can move along axis ("x" or "y", sign +1 or -1)
        before overlapping a colliding tile: the same as stepping pixel by pixel.
        """
        if n <= 0 or rect.w <= 0 or rect.h <= 0:
            return 0 if n <= 0 else n
        ts = self.tileset.tile_size
        if axis == "x":
            lo, hi, a0, a1 = rect.top, rect.bottom, rect.left, rect.right
        else:
            lo, hi, a0, a1 = rect.left, rect.right, rect.top, rect.bottom
        # tiles across the moving direction that the rect spans
        c0, c1 = lo // ts, (hi - 1) // ts
        # tiles along the moving direction that the swept rect can reach
        if sign > 0:
            t0, t1 = (a0 + 1) // ts, (a1 + n - 1) // ts
        else:
            t0, t1 = (a0 - n) // ts, (a1 - 2) // ts
        first = n + 1
        for t in range(t0, t1 + 1):
            # smallest step k >= 1 at which the rect overlaps tile index t along the axis
            k = (t * ts - a1 + 1) if sign > 0 else (a0 - (t + 1) * ts + 1)
            k = max(1, k)
            if k >= first:
                continue
            # the tile still overlaps at step k (the rect has not passed it)
            if sign > 0 and not (a0 + k < (t + 1) * ts):
                continue
            if sign < 0 and not (a1 - k > t * ts):
                continue
            if any(self._hitbox_at(t, c, who) if axis == "x" else self._hitbox_at(c, t, who)
                   for c in range(c0, c1 + 1)):
                first = k
        return min(n, first - 1)

    def line_is_clear(self, start: tuple[float, float], end: tuple[float, float], who: str = KAEL) -> bool:
        """
        Test if the segment start -> end (pixels) crosses no colliding tile
        (sampled every quarter tile)
        """
        tile_size = self.tileset.tile_size
        (x0, y0), (x1, y1) = start, end
        steps = max(1, int(max(abs(x1 - x0), abs(y1 - y0)) / (tile_size / 4)))
        for i in range(steps + 1):
            t = i / steps
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            if self._hitbox_at(int(x // tile_size), int(y // tile_size), who):
                return False
        return True

    def touch(self, rect: Rect, who: str = KAEL) -> dict[str, bool]:
        """
        Test if a rect is touching a colliding tile in all 4 directions
        """
        ts = self.tileset.tile_size
        width, height, grid, tiles = self.width, self.height, self.grid, self.tileset.tiles

        def solid(x: int, y: int) -> bool:
            if 0 <= x < width and 0 <= y < height:
                tid = grid[y][x]
                return tid != -1 and tiles[tid].is_solid(who)
            return False

        xs = range(max(0, rect.left // ts), min((rect.right - 1) // ts + 1, width))
        ys = range(max(0, rect.top // ts), min((rect.bottom - 1) // ts + 1, height))
        left, right = (rect.left - 1) // ts, rect.right // ts
        top, bottom = (rect.top - 1) // ts, rect.bottom // ts
        touching = {"top": False, "bottom": False, "left": False, "right": False}
        for y in ys:
            if solid(left, y):
                touching["left"] = True
                break
        for y in ys:
            if solid(right, y):
                touching["right"] = True
                break
        for x in xs:
            if solid(x, top):
                touching["top"] = True
                break
        for x in xs:
            if solid(x, bottom):
                touching["bottom"] = True
                break
        return touching


# ----- Type Aliases ----- #
ParallaxData = FixedParallaxData | TilemapParallaxData
