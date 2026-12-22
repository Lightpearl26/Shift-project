# -*- coding: utf-8 -*-

"""
tests.test_editor_timeline
___________________________________________________________________________________________________
Description:
    The timeline of a scene, used with the mouse and the keyboard.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest
import pyvkgame as pv
from pyvkgame import keys

# import game_libs
from game_libs.ui import theme

# import editor
from editor import scene_edits as edits
from editor.timeline import MARGIN, NAMES, ROW_H

from .helpers_scene import BARS, FLOOR_Y, actor, entity, scene
from .test_editor_entity_panels import _click, _pick
from .test_editor_scene import stage            # noqa: F401 (fixture)

pytestmark = pytest.mark.gpu

CAMERA, ACTOR, DIALOG = 0, 1, 2


def small(**more) -> dict:
    """Camera at 0 and 2 s; e1 at 0, 1 and 3 s; a dialog at 2 s."""
    return scene({"kind": "camera", "keys": [{"t": 0, "pos": [900, 600]}, {"t": 2, "pos": [1500, 700]}]},
                 actor("e1", {"t": 0, "pos": None}, {"t": 1, "pos": [500, FLOOR_Y]}, {"t": 3, "pos": [900, FLOOR_Y]}),
                 {"kind": "dialog", "keys": [{"t": 2, "dialog": "evasion"}]}, **more)


@pytest.fixture
def line(stage):                                # noqa: F811
    """line(data): the scene opened, without its first message."""
    def run(data: dict | None = None, *entities):
        app = stage(*entities, scenes={"evasion": data or small()})
        app.drive.frame()
        return app
    return run


def spot(app, t: float, row: int | None = None) -> tuple[float, float]:
    """Point of the window of an instant, on a track or on the ruler."""
    area = app.drive.rects["timeline:keys" if row is not None else "timeline:ruler"]
    return app.scene.timeline.x_at(t), area.y + (row * ROW_H + ROW_H // 2 if row is not None else area.h // 2)


def times(app, row: int) -> list[float]:
    return [key["t"] for key in edits.tracks(app.model.cinematic("evasion")["passages"][0])[row]["keys"]]


def drag(app, start, end, alt: bool = False) -> None:
    app.drive.press(*start)
    app.drive.move((start[0] + end[0]) / 2, end[1])
    if alt:
        app.drive.window.inject_key(keys.LEFT_ALT, mods=pv.MOD_ALT)
    app.drive.move(*end)
    app.drive.release()
    if alt:
        app.drive.window.inject_key(keys.LEFT_ALT, down=False)


# ----- Place ----- #
def test_only_under_a_scene_that_can_be_changed(line) -> None:
    app = line()
    assert app.drive.rects["timeline:keys"].x >= NAMES and app.viewport.rect.bottom <= app.drive.rects["timeline:ruler"].y
    app.open_tab("scenery")
    app.drive.frame()
    assert "timeline:keys" not in app.drive.rects


# ----- Cursor ----- #
def test_click_and_drag_the_ruler(line) -> None:
    app = line()
    app.drive.click(*spot(app, 1.23))
    assert app.scene.cursor == 1.2
    drag(app, spot(app, 1.2), spot(app, 2.68))
    assert app.scene.cursor == 2.7
    drag(app, spot(app, 1), (0, spot(app, 1)[1]))
    assert app.scene.cursor == 0
    drag(app, spot(app, 1), spot(app, 2.5371), alt=True)
    assert app.scene.cursor == pytest.approx(2.537, abs=0.02) and app.scene.cursor != round(app.scene.cursor, 1)
    assert not app.model.dirty


def test_keys_of_the_keyboard_move_the_cursor(line) -> None:
    app = line()
    app.drive.key(keys.RIGHT)
    app.drive.key(keys.RIGHT)
    assert app.scene.cursor == 0.2
    app.drive.key(keys.LEFT)
    assert app.scene.cursor == 0.1
    app.drive.key(keys.END)
    assert app.scene.cursor == 4
    app.drive.key(keys.HOME)
    assert app.scene.cursor == 0


# ----- Keys ----- #
def test_drag_a_key(line) -> None:
    app = line()
    drag(app, spot(app, 1, ACTOR), spot(app, 1.52, ACTOR))
    assert times(app, ACTOR) == [0, 1.5, 3]
    assert app.scene.chosen == {(ACTOR, 1.5)} and app.scene.track == ACTOR and app.scene.cursor == 1.5
    app.undo()
    app.drive.frame()
    assert times(app, ACTOR) == [0, 1, 3] and not app.model.dirty


def test_escape_drops_the_drag(line) -> None:
    app = line()
    app.drive.press(*spot(app, 1, ACTOR))
    app.drive.move(*spot(app, 2, ACTOR))
    assert {key["t"] for key in edits.tracks(app.scene.data)[ACTOR]["keys"]} == {0, 2, 3}
    app.drive.key(keys.ESCAPE)
    app.drive.move(*spot(app, 2.5, ACTOR))
    app.drive.release()
    assert times(app, ACTOR) == [0, 1, 3] and not app.model.dirty and app.scene.whole == edits.tidy(small())
    assert app.scene.cursor == 1 and app.scene.chosen == {(ACTOR, 1)}


@pytest.mark.parametrize("remove", [lambda drive: drive.key(keys.DELETE), lambda drive: drive.ctrl("x")])
def test_removing_during_a_drag_removes_the_key_dragged(line, remove) -> None:
    app = line()
    app.drive.press(*spot(app, 1, ACTOR))
    app.drive.move(*spot(app, 3, ACTOR))
    remove(app.drive)
    app.drive.release()
    assert times(app, ACTOR) == [0, 3]


def test_click_a_key(line) -> None:
    app = line()
    app.drive.click(*spot(app, 1, ACTOR))
    assert app.scene.chosen == {(ACTOR, 1)} and app.scene.cursor == 1 and not app.model.dirty
    app.drive.click(*spot(app, 3.5, CAMERA))
    assert app.scene.chosen == set() and app.scene.track == CAMERA and app.scene.cursor == 3.5


def test_select_several_and_drag_them(line) -> None:
    app = line()
    app.drive.click(*spot(app, 1, ACTOR))
    app.drive.window.inject_key(keys.LEFT_CONTROL, mods=pv.MOD_CONTROL)
    app.drive.click(*spot(app, 2, CAMERA))
    app.drive.window.inject_key(keys.LEFT_CONTROL, down=False)
    app.drive.frame()
    assert app.scene.chosen == {(ACTOR, 1), (CAMERA, 2)}
    drag(app, spot(app, 2, CAMERA), spot(app, 2.5, CAMERA))
    assert times(app, ACTOR) == [0, 1.5, 3] and times(app, CAMERA) == [0, 2.5]
    x, y = spot(app, 0.5, CAMERA)
    drag(app, (x, y - 8), spot(app, 3.6, DIALOG))
    assert app.scene.chosen == {(CAMERA, 2.5), (ACTOR, 1.5), (ACTOR, 3), (DIALOG, 2)}


def test_copy_paste_delete(line) -> None:
    app = line()
    app.drive.click(*spot(app, 1, ACTOR))
    app.drive.ctrl("c")
    app.drive.click(*spot(app, 2))
    app.drive.ctrl("v")
    assert times(app, ACTOR) == [0, 1, 2, 3] and app.scene.chosen == {(ACTOR, 2)}
    app.drive.key(keys.DELETE)
    assert times(app, ACTOR) == [0, 1, 3] and app.scene.chosen == set()
    app.drive.click(*spot(app, 3, ACTOR))
    app.drive.ctrl("x")
    assert times(app, ACTOR) == [0, 1]
    app.undo()
    app.undo()
    app.undo()
    assert not app.model.dirty


def test_undo_during_a_drag_moves_nothing_else(line) -> None:
    app = line()
    drag(app, spot(app, 1, ACTOR), spot(app, 1.5, ACTOR))
    app.drive.press(*spot(app, 3, ACTOR))
    app.drive.move(*spot(app, 3.5, ACTOR))
    app.drive.ctrl("z")
    app.drive.move(*spot(app, 3.8, ACTOR))
    app.drive.release()
    assert times(app, ACTOR) == [0, 1, 3] and not app.model.dirty


# ----- View ----- #
def test_wheel_zooms_and_middle_button_moves(line) -> None:
    app = line()
    timeline, x = app.scene.timeline, spot(app, 2, ACTOR)[0]
    app.drive.move(*spot(app, 2, ACTOR))
    scale = timeline.scale
    app.drive.scroll(1)
    assert timeline.scale > scale and timeline.x_at(2) == pytest.approx(x, abs=1)
    app.drive.press(*spot(app, 2, ACTOR), button=2)
    app.drive.move(x - 60, spot(app, 2, ACTOR)[1])
    app.drive.release(button=2)
    assert timeline.x_at(2) == pytest.approx(x - 60, abs=1)
    for _ in range(60):
        app.drive.scroll(-1)
    assert timeline.x_at(0) >= app.drive.rects["timeline:keys"].x


def test_many_tracks_scroll(line) -> None:
    crowd = [entity(300 + 40 * i, 600, f"e{i}") for i in range(1, 13)]
    app = line(scene(*(actor(f"e{i}", {"t": 1, "visible": True}) for i in range(1, 13))), *crowd)
    names = app.drive.rects["timeline:names"]
    assert "timeline:track:0" in app.drive.rects
    app.drive.move(*names.center)
    for _ in range(20):
        app.drive.scroll(-1)
    assert "timeline:track:11" in app.drive.rects and "timeline:track:0" not in app.drive.rects
    app.drive.click_on("timeline:track:11")
    assert app.scene.track == 11
    area = app.drive.rects["timeline:keys"]
    row = app.drive.rects["timeline:track:11"]
    app.drive.click(app.scene.timeline.x_at(1), row.center[1])
    assert app.scene.chosen == {(11, 1)} and area.y <= row.y


# ----- Length ----- #
def test_the_end_can_be_dragged(line) -> None:
    app = line()
    x, y = spot(app, 4)
    drag(app, (x + 5, y), (x + 5 + 1.02 * app.scene.timeline.scale, y))
    assert app.scene.length == 5
    x, y = spot(app, 5)
    drag(app, (x + 5, y), spot(app, 1))
    assert app.scene.length == 3                # the last key
    app.undo()
    app.undo()
    assert app.scene.length == 4 and not app.model.dirty


# ----- Tracks ----- #
def test_add_a_track(line) -> None:
    app = line(scene())
    app.drive.frame()
    options = app.scene.timeline.additions()
    assert [label for label, _ in options] == ["Caméra", "Dialogues", "Sons", "Image", "Décor", "Personnages", "Joueur",
                                               app.scene.who(0)]
    for label in ("Caméra", "Décor", "Joueur", app.scene.who(0)):
        _pick(app, "timeline:add", [name for name, _ in app.scene.timeline.additions()].index(label))
    found = [(track["kind"], edits.target_of(track)) for track in edits.tracks(app.model.cinematic("evasion")["passages"][0])]
    assert found == [("camera", ""), ("tiles", "Décor 1"), ("entity", "player"), ("entity", "e1")]
    assert app.scene.track == 3
    _pick(app, "timeline:add", 0)
    assert len(edits.tracks(app.model.cinematic("evasion")["passages"][0])) == 4 and app.scene.track == 0


def test_add_the_track_of_a_character_without_id(line) -> None:
    app = line(scene(), entity(600, 600))
    _pick(app, "timeline:add", len(app.scene.timeline.additions()) - 1)
    assert app.model.id_of(0) == "e1" and edits.tracks(app.scene.data)[0]["entity"] == "e1"
    app.undo()
    assert app.model.id_of(0) == "" and not app.model.dirty


def test_tracks_say_who_they_move(line) -> None:
    app = line(scene(actor("e1", {"t": 0, "visible": True}), actor("e9", {"t": 0, "visible": True}),
                     {"kind": "tiles", "name": "Barreaux", "keys": [{"t": 1, "cells": BARS}]}))
    timeline = app.scene.timeline
    assert [timeline.label(i) for i in range(3)] == [app.scene.who(0), "Personnage absent", "Barreaux"]
    assert theme.ROW > ROW_H and MARGIN > 0
    _click(app, "timeline:track:2")
    assert app.scene.track == 2 and app.scene.chosen == set()
