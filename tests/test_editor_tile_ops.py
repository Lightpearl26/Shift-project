# -*- coding: utf-8 -*-

"""
tests.test_editor_tile_ops
___________________________________________________________________________________________________
Description:
    Cells of the drawing tools of the editor.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import editor
from editor.tile_ops import clip, copy_block, flood, line, paste, rectangle, resized

GRID = [[0, 0, 1],
        [2, 0, 1],
        [2, 2, 0]]


@pytest.mark.parametrize("a, b", [((0, 0), (7, 3)), ((5, 9), (1, -4)), ((2, 2), (-3, 2)),
                                  ((0, 0), (4, 4)), ((3, 3), (3, 3))])
def test_line_no_gap(a, b) -> None:
    cells = line(a, b)
    assert cells[0] == a and cells[-1] == b and len(set(cells)) == len(cells)
    assert all(max(abs(x1 - x0), abs(y1 - y0)) == 1
               for (x0, y0), (x1, y1) in zip(cells, cells[1:]))


def test_rectangle_any_corner() -> None:
    wanted = {(x, y) for x in (1, 2, 3) for y in (4, 5)}
    for a, b in (((1, 4), (3, 5)), ((3, 5), (1, 4)), ((3, 4), (1, 5)), ((1, 5), (3, 4))):
        cells = rectangle(a, b)
        assert set(cells) == wanted and len(cells) == 6


def test_flood_300x100_no_recursion() -> None:
    assert len(flood([[0] * 300 for _ in range(100)], (150, 50))) == 30000


def test_flood_stops_at_other_tile() -> None:
    assert set(flood(GRID, (0, 0))) == {(0, 0), (1, 0), (1, 1)}     # not (2, 2): diagonal
    assert flood(GRID, (9, 9)) == []


def test_copy_paste_round_trip() -> None:
    block = copy_block(GRID, (2, 1), (1, 0))
    assert block == [[0, 1], [0, 1]]
    assert paste(block, (5, 6)) == {(5, 6): 0, (6, 6): 1, (5, 7): 0, (6, 7): 1}
    assert copy_block(GRID, (1, 1), (9, 9)) == [[0, 1], [2, 0]]     # what lies in the map


def test_paste_clipped() -> None:
    assert clip(paste([[1, 2], [3, 4]], (-1, 2)), 3, 3) == {(0, 2): 2}


def test_resized_add_and_remove() -> None:
    assert resized([[1, 2]], 1, 1, 0, 0) == [[-1, -1, -1], [-1, 1, 2]]
    assert resized(GRID, -1, 0, 1, -1) == [[0, 1, -1], [0, 1, -1]]
    grid = resized(GRID, 0, 0, 0, 0)
    assert grid == GRID and all(new is not old for new, old in zip(grid, GRID))


def test_flood_on_rows_of_different_lengths() -> None:
    assert set(flood([[0, 0, 0], [0]], (2, 0))) == {(0, 0), (1, 0), (2, 0), (0, 1)}
