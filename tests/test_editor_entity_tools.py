# -*- coding: utf-8 -*-

"""
tests.test_editor_entity_tools
___________________________________________________________________________________________________
Description:
    Choosing, moving, adding and copying entities, by the tool alone then with the mouse.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from copy import deepcopy
from statistics import median
from time import perf_counter

# import external modules
import pytest
import pyvkgame as pv
from pyvkgame import keys

# import editor
from editor.model import PLAYER, EditorModel
from editor.storage import Storage
from editor.tools import ToolBox

from .helpers_editor import copy_project

gpu = pytest.mark.gpu
CELL = (0, 0)
A, B, C = 0, 1, 2           # three blocks standing side by side


@pytest.fixture
def model(tmp_path) -> EditorModel:
    model = EditorModel(Storage(copy_project(tmp_path)))
    model.new_level("Essai", 30, 20, "Outside")
    for x in (216, 312, 408):
        model.add_entity("pushable_block", x, 312)
    return model


@pytest.fixture
def box(model) -> ToolBox:
    box = ToolBox(model)
    box.tool = "entity"
    return box


def _drag(box, *points) -> None:
    box.press(CELL, points[0])
    for point in points[1:]:
        box.drag(CELL, point)
    box.release()


def _places(model) -> list[tuple]:
    return [model.hitbox(i)[:2] for i in range(len(model.entities()))]


# ----- Choosing ----- #
def test_click_selects_the_front_one(model, box) -> None:
    model.move_entities({B: (226, 312)})
    _drag(box, (230, 312))
    assert box.entities.chosen == [B]
    model.move_player(230, 312)
    _drag(box, (230, 312))
    assert box.entities.chosen == [PLAYER]
    _drag(box, (900, 600))
    assert box.entities.chosen == []


def test_ctrl_click_toggles(model, box) -> None:
    box.entities.toggle = True
    for x in (216, 312, 408, 312):
        _drag(box, (x, 312))
    assert box.entities.chosen == [A, C]
    _drag(box, (900, 600))
    assert box.entities.chosen == [A, C]


def test_click_in_a_selection_keeps_only_that_one(box) -> None:
    box.entities.chosen = [A, B, C]
    _drag(box, (312, 312))
    assert box.entities.chosen == [B]


def test_rectangle_selects_what_it_touches(model, box) -> None:
    _drag(box, (330, 400), (250, 330), (190, 330))
    assert box.entities.chosen == [A, B]
    _drag(box, (0, 0), (1400, 900))
    assert box.entities.chosen == [PLAYER, A, B, C]


def test_small_entity_when_zoomed_out(model, box) -> None:
    box.entities.pixel = 8
    _drag(box, (216 + 40, 312))
    assert box.entities.chosen == [A]       # the closest one


# ----- Moving ----- #
def test_drag_moves_the_whole_selection(model, box) -> None:
    model.move_entities({B: (315, 300)})
    before = _places(model)
    box.entities.chosen = [A, B]
    _drag(box, (220, 310), (260, 320), (270, 355))
    assert _places(model) == [(264, 360), (363, 348), (408, 312)]
    assert box.entities.chosen == [A, B]
    model.undo()
    assert _places(model) == before and box.entities.chosen == [A, B]


def test_dragging_another_one_selects_it(model, box) -> None:
    box.entities.chosen = [A, B]
    _drag(box, (408, 312), (456, 312))
    assert box.entities.chosen == [C] and _places(model)[C] == (456, 312)


def test_alt_is_free(model, box) -> None:
    box.entities.free = True
    _drag(box, (216, 312), (226, 319))
    assert _places(model)[A] == (226, 319)


def test_small_shake_does_not_move(model, box) -> None:
    model.move_entities({A: (220, 300)})            # not on the grid
    _drag(box, (220, 300), (222, 301))
    assert _places(model)[A] == (220, 300) and box.entities.chosen == [A]


def test_escape_gives_the_drag_up(model, box) -> None:
    before = _places(model)
    box.press(CELL, (216, 312))
    box.drag(CELL, (400, 400))
    assert box.entities.moving
    box.cancel()
    box.release()
    assert _places(model) == before and box.entities.moving == {} and box.entities.chosen == [A]
    box.cancel()
    assert box.entities.chosen == []


def test_player_moves_too(model, box) -> None:
    _drag(box, (72, 72), (120, 120))
    assert model.hitbox(PLAYER)[:2] == (120, 120)


# ----- Selection and history ----- #
def test_selection_never_means_another_entity(model, box) -> None:
    box.entities.chosen = [B]
    box.delete()
    assert box.entities.chosen == [] and len(model.entities()) == 2
    model.undo()
    assert box.entities.chosen == [] and len(model.entities()) == 3
    box.entities.chosen = [C]
    model.redo()
    assert box.entities.chosen == []
    box.entities.chosen = [PLAYER]
    model.undo()
    assert box.entities.chosen == [PLAYER]          # the player is always the same


def test_another_level_forgets_the_selection(model, box) -> None:
    box.entities.chosen = [A]
    model.open_level("Tests")
    assert box.entities.chosen == []


# ----- Copying ----- #
def test_copy_paste(model, box) -> None:
    box.entities.chosen = [PLAYER, A, B]
    box.copy()
    box.entities.paste((600, 500))
    assert _places(model)[3:] == [(600, 504), (696, 504)] and box.entities.chosen == [3, 4]
    model.undo()
    assert len(model.entities()) == 3
    box.entities.chosen = [PLAYER]
    box.copy()                                      # nothing that can be copied
    box.entities.paste((600, 500))
    assert len(model.entities()) == 5


def test_cut_then_paste_in_another_level(model, box) -> None:
    box.entities.chosen = [A]
    box.copy()
    box.delete()
    assert len(model.entities()) == 2
    model.open_level("Tuto-1")
    box.entities.paste((216, 312))
    assert [e["name"] for e in model.entities()] == ["pushable_block"]


def test_duplicate(model, box) -> None:
    box.entities.chosen = [C, PLAYER]
    box.entities.duplicate()
    assert _places(model)[3:] == [(456, 312)] and box.entities.chosen == [3]


# ----- In the window ----- #
def _open(app) -> None:
    """A flat level with one block, the entities tab open."""
    app.model.new_level("Essai", 30, 20, "Outside")
    app.model.paint({(x, 19): 3 for x in range(30)})
    app.model.add_entity("pushable_block", 216, 312)
    app.drive.frame()
    app.drive.click_on("tab:entities")
    app.drive.frame()


@gpu
def test_drop_a_type_on_the_map(app) -> None:
    _open(app)
    app.drive.press(*app.drive.rects["type:TestAI"].center)
    app.drive.move(*app.drive.screen(500, 400))
    app.drive.move(*app.drive.screen(610, 400))
    app.drive.release()
    app.drive.frame()
    assert app.model.entity(1) == {"name": "TestAI", "overrides": {"Hitbox": {"x": 600, "y": 408}}}
    assert app.tools.entities.chosen == [1] and len(app.level.entities) == 2


@gpu
def test_drop_elsewhere_adds_nothing(app) -> None:
    _open(app)
    right = app._layout()[2]
    for point in (right.center, app.drive.screen(-30, 100)):
        app.drive.press(*app.drive.rects["type:TestAI"].center)
        app.drive.move(point[0], point[1] + 5)
        app.drive.move(*point)
        app.drive.release()
        app.drive.frame()
        assert len(app.model.entities()) == 1


@gpu
def test_player_type_cannot_be_dropped(app) -> None:
    _open(app)
    app.drive.press(*app.drive.rects["type:player"].center)
    app.drive.move(*app.drive.screen(500, 400))
    app.drive.move(*app.drive.screen(610, 400))
    app.drive.release()
    assert len(app.model.entities()) == 1


@gpu
def test_mouse_and_keyboard(app) -> None:
    _open(app)
    drive, tiles = app.drive, deepcopy(app.model.map.data["tiles"])
    drive.click(*drive.screen(216, 312))
    assert app.tools.entities.chosen == [0]
    drive.ctrl("d")
    assert len(app.model.entities()) == 2 and app.tools.entities.chosen == [1]
    drive.key(keys.DELETE)
    assert len(app.model.entities()) == 1
    drive.click(*drive.screen(216, 312))
    drive.ctrl("c")
    drive.move(*drive.screen(700, 400))
    drive.ctrl("v")
    assert app.model.hitbox(1)[:2] == (696, 408)
    drive.press(*drive.screen(696, 408))
    drive.move(*drive.screen(720, 440))
    drive.move(*drive.screen(796, 460))
    drive.release()
    assert app.model.hitbox(1)[:2] == (792, 456)
    assert app.model.map.data["tiles"] == tiles
    drive.click(*drive.screen(60, 700), button=1)   # right button: no tile is picked
    assert app.tools.tool == "entity"


@gpu
def test_click_when_zoomed_out(app) -> None:
    _open(app)
    app.viewport.zoom = 0.125
    app.viewport.center_on(700, 480)
    x, y = app.drive.screen(216, 312)
    app.drive.click(x + 5, y)
    assert app.tools.entities.chosen == [0]


@gpu
def test_entities_tab(app) -> None:
    _open(app)
    app.model.add_background({"type": "tilemap", "name": "temp"})
    app.edit_background("temp")
    app.drive.frame()
    assert app.tab == "scenery" and app.tools.tool == "brush"
    app.drive.click_on("tab:entities")
    assert app.model.active_map == "Essai" and app.tools.tool == "entity"
    app.drive.key("r")                              # the keys of the scenery bring it back
    assert app.tab == "scenery" and app.tools.tool == "rectangle"
    app.drive.click_on("tab:entities")
    app.drive.frame()
    app.drive.click_on("tab:backgrounds")
    assert app.tools.tool == "rectangle"


@gpu
def test_damaged_type_is_listed(app) -> None:
    path = app.model.storage.path("blueprint", "idle")
    path.write_text("{", encoding="utf-8")
    _open(app)
    assert "type:idle" in app.drive.rects


@gpu
def test_change_among_200_entities_budget(app) -> None:
    app.model.open_level("Tests")
    app.model.paste_entities(app.model.copy_entities(range(4)) * 49, 0, 0)
    times = []
    for width in range(40, 47):
        start = perf_counter()
        app.model.set_values(1, {"Hitbox": {"width": width}}, "")
        times.append(perf_counter() - start)
    assert len(app.level.entities) == 200 and median(times) < 0.050
