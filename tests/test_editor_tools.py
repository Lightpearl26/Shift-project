# -*- coding: utf-8 -*-

"""
tests.test_editor_tools
___________________________________________________________________________________________________
Description:
    Drawing tools of the editor, alone then through the mouse and the keyboard.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from copy import deepcopy
from statistics import median
from time import perf_counter

# import external modules
import pytest
from pyvkgame import keys

# import editor
from editor.model import EditorModel
from editor.storage import Storage
from editor.tools import ToolBox
from game_libs.managers.display import DisplayManager

from .helpers_editor import copy_project

gpu = pytest.mark.gpu
WORLD = (0, 0)


@pytest.fixture
def model(tmp_path) -> EditorModel:
    model = EditorModel(Storage(copy_project(tmp_path)))
    model.new_level("Essai", 30, 20, "Outside")
    return model


@pytest.fixture
def box(model) -> ToolBox:
    box = ToolBox(model)
    box.tile = 3
    return box


def _grid(model) -> list[list[int]]:
    return model.map.data["tiles"]


def _painted(model) -> dict:
    return {(x, y): t for y, row in enumerate(_grid(model)) for x, t in enumerate(row) if t != -1}


def _stroke(box, *cells) -> None:
    box.press(cells[0], WORLD)
    for cell in cells[1:]:
        box.drag(cell, WORLD)
    box.release()


# ----- Brush ----- #
def test_stroke_is_one_undo(model, box) -> None:
    _stroke(box, *[(i % 20, i // 4) for i in range(41)])
    assert len(_painted(model)) > 20
    model.undo()
    assert _painted(model) == {} and not model.history.can_undo


def test_fast_drag_leaves_no_gap(model, box) -> None:
    _stroke(box, (0, 0), (20, 7))
    cells = sorted(_painted(model))
    assert {x for x, _ in cells} == set(range(21))
    assert all(abs(y1 - y0) <= 1 for (_, y0), (_, y1) in zip(cells, cells[1:]))


def test_drag_outside_map(model, box) -> None:
    _stroke(box, (28, 2), (40, 2), (40, -9), (-5, -9))
    assert {(28, 2), (29, 2)} <= set(_painted(model))


def test_brush_size(model, box) -> None:
    box.size = 3
    _stroke(box, (5, 5))
    assert set(_painted(model)) == {(x, y) for x in (4, 5, 6) for y in (4, 5, 6)}
    box.size = 2
    model.undo()
    _stroke(box, (5, 5))
    assert len(_painted(model)) == 4 and (5, 5) in _painted(model)


def test_eraser(model, box) -> None:
    _stroke(box, (2, 2), (6, 2))
    box.tool = "eraser"
    _stroke(box, (3, 2), (4, 2))
    assert set(_painted(model)) == {(2, 2), (5, 2), (6, 2)}


def test_cancel_restores(model, box) -> None:
    _stroke(box, (1, 1))
    before = deepcopy(_grid(model))
    box.press((2, 2), WORLD)
    box.drag((9, 9), WORLD)
    box.cancel()
    assert _grid(model) == before
    box.drag((9, 2), WORLD)         # the button is still down
    box.release()
    assert _grid(model) == before and not model.history.can_redo
    model.undo()
    assert not model.history.can_undo


def test_undo_during_a_stroke_ends_it(model, box) -> None:
    box.press((2, 2), WORLD)
    box.finish()
    model.undo()
    box.drag((9, 9), WORLD)
    box.release()
    assert _painted(model) == {}


# ----- Rectangle, fill ----- #
def test_rectangle_preview_then_commit(model, box) -> None:
    box.tool = "rectangle"
    box.press((5, 5), WORLD)
    box.drag((3, 2), WORLD)
    assert _painted(model) == {} and len(box.preview) == 12
    box.release()
    assert len(_painted(model)) == 12 and box.preview == {}
    model.undo()
    assert _painted(model) == {}


def test_fill(model, box) -> None:
    box.tool = "rectangle"
    _stroke(box, (0, 10), (29, 10))
    box.tool, box.tile = "fill", 5
    _stroke(box, (3, 3))
    assert list(_painted(model).values()).count(5) == 300 and _grid(model)[11][0] == -1


# ----- Picker ----- #
def test_picker_returns_to_brush(model, box) -> None:
    _stroke(box, (2, 2))
    box.tile, box.tool = 0, "picker"
    _stroke(box, (2, 2))
    assert (box.tool, box.tile) == ("brush", 3)


def test_picker_on_empty_selects_eraser(box) -> None:
    box.tool = "picker"
    _stroke(box, (9, 9))
    assert (box.tool, box.tile) == ("eraser", 3)
    box.tool = "picker"
    _stroke(box, (99, 9))           # outside: nothing to pick
    assert box.tool == "picker"


# ----- Selection ----- #
def test_select_move_copy_paste(model, box) -> None:
    box.tool = "rectangle"
    _stroke(box, (2, 2), (3, 3))
    box.tool = "select"
    _stroke(box, (3, 3), (2, 2))
    assert box.selection == ((2, 2), (3, 3))
    _stroke(box, (3, 3), (7, 4), (8, 5))
    moved = {(x, y): 3 for x in (7, 8) for y in (4, 5)}
    assert _painted(model) == moved and box.selection == ((7, 4), (8, 5))
    box.copy()
    box.paste((10, 10))
    assert _painted(model) == moved | {(x, y): 3 for x in (10, 11) for y in (10, 11)}
    assert box.selection == ((10, 10), (11, 11))
    box.copy()
    box.delete()
    assert _painted(model) == moved
    box.paste((0, 0))
    assert len(_painted(model)) == 8
    model.undo()
    model.undo()
    model.undo()
    assert _painted(model) == moved
    model.undo()
    assert set(_painted(model)) == {(2, 2), (3, 2), (2, 3), (3, 3)}


def test_overlapping_move(model, box) -> None:
    box.tool = "rectangle"
    _stroke(box, (2, 2), (4, 2))
    box.tool = "select"
    _stroke(box, (2, 2), (4, 2))
    _stroke(box, (3, 2), (4, 2))
    assert set(_painted(model)) == {(3, 2), (4, 2), (5, 2)}


def test_select_delete_and_unselect(model, box) -> None:
    _stroke(box, (2, 2), (4, 2))
    box.tool = "select"
    _stroke(box, (2, 2), (3, 2))
    box.delete()
    assert set(_painted(model)) == {(4, 2)}
    box.cancel()
    assert box.selection is None
    box.copy(), box.delete(), box.paste((0, 0))      # nothing selected nor copied
    assert set(_painted(model)) == {(4, 2)}


def test_gesture_is_dropped_when_the_map_changes(model, box) -> None:
    box.tool = "select"
    _stroke(box, (2, 2), (3, 2))
    model.resize(0, 0, 1, 0)
    assert box.selection is None


# ----- Player ----- #
def test_player_tool_snaps_to_grid(model, box) -> None:
    box.tool = "player"
    box.press((4, 5), (4 * 48 + 3, 5 * 48 + 7))
    box.drag((6, 7), (6 * 48 + 3, 7 * 48 + 7))
    assert model.level.data["player"]["Hitbox"] == {"x": 72, "y": 72}      # not before the release
    assert box.player == (6 * 48 + 24, 8 * 48 - 24)
    box.release()
    assert model.level.data["player"]["Hitbox"] == {"x": 312, "y": 360} and box.player is None
    box.free = True
    _press = (4 * 48 + 3, 5 * 48 + 7)
    box.press((4, 5), _press)
    box.release()
    assert model.level.data["player"]["Hitbox"] == {"x": 195, "y": 247}
    model.undo()
    model.undo()
    assert model.level.data["player"]["Hitbox"] == {"x": 72, "y": 72}


# ----- Through the window ----- #
def _new(app, width: int = 40, height: int = 23) -> None:
    app.model.new_level("Essai", width, height, "Outside")
    app.drive.frame()


@gpu
def test_paint_with_the_mouse(app) -> None:
    _new(app)
    app.drive.key("b")
    app.tools.tile = 2
    app.drive.press(*app.drive.cell(3, 3))
    app.drive.move(*app.drive.cell(8, 3))
    app.drive.release()
    assert set(_painted(app.model)) == {(x, 3) for x in range(3, 9)}
    app.drive.click(*app.drive.cell(5, 3), 1)       # right button: picker
    assert (app.tools.tool, app.tools.tile) == ("brush", 2)
    app.drive.ctrl("z")
    assert _painted(app.model) == {}


@gpu
def test_release_outside_window_ends_stroke(app, window) -> None:
    _new(app)
    app.drive.press(*app.drive.cell(3, 3))
    window.inject_mouse_button(0, down=False)
    window.inject_mouse_move(-500, -500)
    app.drive.frame()
    done = _painted(app.model)
    app.drive.move(*app.drive.cell(9, 9))
    assert _painted(app.model) == done and app.model.history.undo() and not app.model.history.can_undo


@gpu
def test_panels_do_not_paint(app) -> None:
    _new(app)
    app.drive.click(100, 800)
    app.drive.click(1800, 500)
    app.drive.window.inject_key(keys.SPACE)
    app.drive.press(*app.drive.cell(3, 3))          # moves the view
    app.drive.move(900, 300)
    app.drive.release()
    app.drive.window.inject_key(keys.SPACE, down=False)
    assert _painted(app.model) == {}


@gpu
def test_tool_shortcuts(app) -> None:
    _new(app)
    for char, tool in (("r", "rectangle"), ("f", "fill"), ("e", "eraser"), ("i", "picker"),
                       ("s", "select"), ("j", "player"), ("b", "brush")):
        app.drive.key(char)
        assert app.tools.tool == tool


@gpu
def test_selection_shortcuts(app) -> None:
    _new(app)
    app.model.paint({(3, 3): 1})
    app.drive.key("s")
    app.drive.press(*app.drive.cell(3, 3))
    app.drive.release()
    app.drive.ctrl("c")
    app.drive.move(*app.drive.cell(6, 6))
    app.drive.ctrl("v")
    assert set(_painted(app.model)) == {(3, 3), (6, 6)}
    app.drive.key(keys.DELETE)
    assert set(_painted(app.model)) == {(3, 3)}
    app.drive.key(keys.ESCAPE)
    assert app.tools.selection is None


@gpu
def test_palette_selects_and_marks_solid_tiles(app) -> None:
    _new(app)
    tiles = app.level.tilemap.tileset.tiles
    solid = next(i for i, tile in enumerate(tiles) if tile.hitbox)
    empty = next(i for i, tile in enumerate(tiles) if not tile.hitbox)
    app.tools.tool, app.tools.tile = "eraser", empty
    app.drive.frame()
    app.drive.move(1000, 700)
    image = app.drive.image()
    borders = {i: tuple(image[app.drive.rects[f"tile:{i}"].y + 20, app.drive.rects[f"tile:{i}"].x])
               for i in (solid, empty)}
    assert borders[solid] != borders[empty]
    app.drive.click_on(f"tile:{solid}")
    assert (app.tools.tool, app.tools.tile) == ("brush", solid)
    tips = []
    note = app.ui._draw_note
    app.ui._draw_note = lambda text: (tips.append(text), note(text))
    app.drive.move(*app.drive.rects[f"tile:{solid}"].center)
    app.ui._hover = (app.ui._hover[0], 10.0)
    app.drive.frame()
    assert "Solide" in tips[-1]


@gpu
def test_paint_frame_budget(app) -> None:
    _new(app, 300, 100)
    app.tools.size = 5
    app.viewport.zoom = 0.5
    app.viewport.center_on(3000, 1500)
    DisplayManager.set_vsync(False)
    try:
        app.drive.press(*app.drive.cell(50, 20))
        times = []
        for i in range(40):
            app.drive.window.inject_mouse_move(*app.drive.cell(50 + i, 20 + i % 10))
            start = perf_counter()
            app.drive.frame()
            times.append(perf_counter() - start)
        app.drive.release()
    finally:
        DisplayManager.set_vsync(True)
    assert len(_painted(app.model)) > 200 and median(times) < 0.016
