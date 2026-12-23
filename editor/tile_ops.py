# -*- coding: utf-8 -*-

"""
editor.tile_ops
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Cells of the drawing tools, on plain grids of tile numbers.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations

Cell = tuple[int, int]
Changes = dict[Cell, int]
Grid = list[list[int]]


def line(a: Cell, b: Cell) -> list[Cell]:
    """Cells from a to b, each one touching the next."""
    (x0, y0), (x1, y1) = a, b
    steps = max(abs(x1 - x0), abs(y1 - y0))
    return [(x0 + round((x1 - x0) * i / steps), y0 + round((y1 - y0) * i / steps))
            for i in range(steps + 1)] if steps else [a]


def rectangle(a: Cell, b: Cell) -> list[Cell]:
    """Cells of the filled rectangle between two opposite corners."""
    (x0, x1), (y0, y1) = sorted((a[0], b[0])), sorted((a[1], b[1]))
    return [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)]


def flood(grid: Grid, start: Cell) -> list[Cell]:
    """Cells holding the same tile as start and connected to it by their sides."""
    height = len(grid)
    if not (0 <= start[1] < height and 0 <= start[0] < len(grid[start[1]])):
        return []
    tile = grid[start[1]][start[0]]
    seen, stack = {start}, [start]
    while stack:
        x, y = stack.pop()
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if (0 <= ny < height and 0 <= nx < len(grid[ny]) and (nx, ny) not in seen
                    and grid[ny][nx] == tile):
                seen.add((nx, ny))
                stack.append((nx, ny))
    return list(seen)


def copy_block(grid: Grid, a: Cell, b: Cell) -> Grid:
    """Tiles between two opposite corners, without what lies outside the grid."""
    (x0, x1), (y0, y1) = sorted((a[0], b[0])), sorted((a[1], b[1]))
    return [row[max(0, x0):max(0, x1 + 1)] for row in grid[max(0, y0):max(0, y1 + 1)]]


def paste(block: Grid, at: Cell) -> Changes:
    """Changes putting the top-left tile of block at a cell."""
    return {(at[0] + x, at[1] + y): tile
            for y, row in enumerate(block) for x, tile in enumerate(row)}


def clip(changes: Changes, width: int, height: int) -> Changes:
    """Changes inside a grid of this size."""
    return {(x, y): tile for (x, y), tile in changes.items() if 0 <= x < width and 0 <= y < height}


def resized(grid: Grid, left: int, top: int, right: int, bottom: int, fill: int = -1) -> Grid:
    """New grid with tiles added on each side, or removed when negative."""
    width, height = len(grid[0]) if grid else 0, len(grid)
    return [[grid[y][x] if 0 <= x < width and 0 <= y < height else fill
             for x in range(-left, width + right)]
            for y in range(-top, height + bottom)]
