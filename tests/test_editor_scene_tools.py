# -*- coding: utf-8 -*-

"""
tests.test_editor_scene_tools
___________________________________________________________________________________________________
Description:
    Keys of a scene put on the map with the mouse, and the panel of a track.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import numpy as np
import pytest
import pyvkgame as pv
from pyvkgame import keys

# import game_libs
from game_libs.header import ComponentTypes as C

# import editor
from editor import scene_edits as edits

from .helpers_scene import BARS, COMPANION, FLOOR_Y, HERO, actor, entity, scene
from .test_editor_entity_panels import _click, _fill, _pick
from .test_editor_scene import stage            # noqa: F401 (fixture)

pytestmark = pytest.mark.gpu


@pytest.fixture
def play(stage):                                # noqa: F811
    """play(data, *entities): the scene opened, the whole map shown at half its size."""
    def run(data: dict | None = None, *entities, **options):
        app = stage(*entities, scenes={"evasion": data or scene()}, **options)
        app.viewport.zoom = 0.5
        app.viewport.move_to(0, 700)
        app.drive.frame(2)
        return app
    return run


def tracks(app) -> list[dict]:
    return edits.tracks(app.model.cinematic("evasion")["passages"][0])


def at(app, t: float) -> None:
    app.scene.move_cursor(t)
    app.drive.frame()


def drag(app, start, end) -> None:
    """Drag between two points of the level."""
    app.drive.press(*app.drive.screen(*start))
    app.drive.move(*app.drive.screen((start[0] + end[0]) / 2, end[1]))
    app.drive.move(*app.drive.screen(*end))
    app.drive.release()
    app.drive.frame()


def place(app, id: str) -> tuple[float, float]:
    level = app.scene.level
    return tuple(level.engine.get_component(level.find(id).eid, C.HITBOX).pos)


# ----- Characters ----- #
def test_dragging_a_character_puts_a_key(play) -> None:
    app = play(None, entity(*COMPANION))
    at(app, 1)
    drag(app, COMPANION, (605, FLOOR_Y + 5))
    assert app.model.id_of(0) == "e1"
    assert tracks(app) == [actor("e1", {"t": 0, "pos": None}, {"t": 1, "pos": [600, FLOOR_Y]})]
    assert app.scene.chosen == {(0, 1)} and app.scene.track == 0 and place(app, "e1") == (600, FLOOR_Y)
    assert app.model.hitbox(0)[:2] == COMPANION
    app.undo()
    assert tracks(app) == [] and app.model.id_of(0) == "" and not app.model.dirty


def test_dragging_again_changes_the_key(play) -> None:
    app = play()
    at(app, 1)
    drag(app, COMPANION, (600, FLOOR_Y))
    drag(app, (600, FLOOR_Y), (696, FLOOR_Y))
    assert tracks(app) == [actor("e1", {"t": 0, "pos": None}, {"t": 1, "pos": [696, FLOOR_Y]})]
    at(app, 0)
    drag(app, HERO, (HERO[0] + 96, FLOOR_Y))
    assert tracks(app)[1] == actor("player", {"t": 0, "pos": [216, FLOOR_Y]})      # in the middle of a tile


def test_alt_leaves_the_grid(play) -> None:
    app = play()
    app.drive.window.inject_key(keys.LEFT_ALT, mods=pv.MOD_ALT)
    drag(app, COMPANION, (611, FLOOR_Y - 37))
    app.drive.window.inject_key(keys.LEFT_ALT, down=False)
    app.drive.frame()
    assert tracks(app) == [actor("e1", {"t": 0, "pos": [612, FLOOR_Y - 38]})] or tracks(app) == [
        actor("e1", {"t": 0, "pos": [611, FLOOR_Y - 37]})]


def test_a_click_chooses_without_changing(play) -> None:
    app = play(scene(actor("e1", {"t": 0, "facing": 1})))
    app.drive.click(*app.drive.screen(*COMPANION))
    assert app.scene.track == 0 and not app.model.dirty
    app.drive.click(*app.drive.screen(*HERO))
    app.drive.frame()
    assert app.scene.track is None and app.scene.tool.person == -1 and "track:start" in app.drive.rects
    _click(app, "track:start")
    assert tracks(app)[1]["entity"] == "player" and app.scene.track == 1


def test_the_path_is_drawn(play) -> None:
    app = play(scene(actor("e1", {"t": 0, "pos": None}, {"t": 2, "pos": [600, FLOOR_Y]},
                           {"t": 3, "pos": [900, 900], "ease": "jump"})))
    before = app.drive.image()
    app.scene.track = 0
    after = app.drive.image()
    x, y = (round(n) for n in app.drive.screen(800, FLOOR_Y))
    assert np.any(before[y - 4:y + 4, x - 20:x + 20] != after[y - 4:y + 4, x - 20:x + 20])
    at(app, 1)
    drag(app, (900, 900), (888, 840))                 # the point of 3 s, seen from 1 s
    assert tracks(app)[0]["keys"][2] == {"t": 3, "pos": [888, 840], "ease": "jump"}
    assert app.scene.cursor == 3 and app.scene.chosen == {(0, 3)}


def test_settings_of_a_character(play) -> None:
    app = play(scene(actor("e1", {"t": 0, "pos": None}, {"t": 2, "pos": [600, FLOOR_Y]})))
    app.scene.track = 0
    at(app, 2)
    _fill(app, "track:x", "700")
    _pick(app, "track:facing", 1)
    _pick(app, "track:anim", 5)
    _pick(app, "track:visible", 1)
    _pick(app, "track:ease", 1)
    _pick(app, "track:sprite", app.sprites.index("player"))
    assert tracks(app)[0]["keys"][1] == {"t": 2, "pos": [700, FLOOR_Y], "facing": -1, "anim": "crouch",
                                         "visible": False, "ease": "smooth", "sprite": "player"}
    for name in ("facing", "anim", "visible", "sprite"):
        _click(app, f"track:{name}:none")
    assert tracks(app)[0]["keys"][1] == {"t": 2, "pos": [700, FLOOR_Y], "ease": "smooth"}
    _click(app, "track:pos:none")
    assert len(tracks(app)[0]["keys"]) == 1
    _click(app, "track:remove")
    assert tracks(app) == []


def test_back_to_the_place_of_the_start(play) -> None:
    app = play(scene(actor("e1", {"t": 0, "pos": [600, FLOOR_Y]})))
    app.scene.track = 0
    app.drive.frame()
    _click(app, "track:here")
    assert tracks(app)[0]["keys"] == [{"t": 0, "pos": None}] and place(app, "e1") == COMPANION


# ----- Camera ----- #
def test_the_camera(play) -> None:
    app = play()
    _pick(app, "timeline:add", 0)
    start = tuple(app.scene.level.camera.pos)
    at(app, 1)
    drag(app, (start[0], start[1] + 200), (start[0] + 300, start[1] + 200))
    assert tracks(app)[0] == {"kind": "camera", "keys": [{"t": 0, "pos": None}, {
        "t": 1, "pos": [round(start[0]) + 300, round(start[1])], "ease": "smooth"}]}
    at(app, 3)
    who = [app.scene.who(rank) for rank in (-1, 0)]
    _pick(app, "track:follow", 1 + who.index(app.scene.who(0)))
    assert tracks(app)[0]["keys"][-1] == {"t": 3, "follow": "e1"}
    _pick(app, "track:follow", 0)
    assert "follow" not in tracks(app)[0]["keys"][-1] and tracks(app)[0]["keys"][-1]["t"] == 3
    app.scene.stop()
    drag(app, app.scene.level.camera.pos, (0, 0))
    x, y = tracks(app)[0]["keys"][-1]["pos"]
    assert (x, y) == (960, 540)                 # it never leaves the map


def test_follow_a_character_without_id(play) -> None:
    app = play(scene({"kind": "camera", "keys": []}), entity(*COMPANION))
    app.scene.track = 0
    app.drive.frame()
    _pick(app, "track:follow", 2)
    assert app.model.id_of(0) == "e1" and tracks(app)[0]["keys"] == [{"t": 0, "follow": "e1"}]
    app.undo()
    assert app.model.id_of(0) == "" and not app.model.dirty


# ----- Tiles ----- #
def cell(x: int, y: int) -> tuple[float, float]:
    return x * 48 + 24, y * 48 + 24


def test_change_tiles_at_this_instant(play) -> None:
    app = play()
    at(app, 3)
    drag(app, cell(8, 20), cell(9, 22))
    assert app.scene.tool.cells == (8, 20, 9, 22) and not app.model.dirty
    _click(app, "tile:none")
    track = tracks(app)[0]
    assert (track["kind"], track["name"]) == ("tiles", "Decor 1")
    assert track["keys"] == [{"t": 3, "cells": [[x, y, -1] for y in (20, 21, 22) for x in (8, 9)]}]
    assert app.scene.level.tilemap.grid[21][8] == -1 and app.level.tilemap.grid[21][8] == 0
    _click(app, "tile:0")
    assert track["keys"] != tracks(app)[0]["keys"][0]["cells"] and tracks(app)[0]["keys"][0]["cells"][0] == [8, 20, 0]
    app.drive.click_on("track:name")
    app.drive.ctrl("a")
    app.drive.type("Barreaux")
    app.drive.key(keys.ENTER)
    app.drive.frame()
    assert tracks(app)[0]["name"] == "Barreaux" and app.scene.timeline.label(0) == "Barreaux"
    drag(app, cell(8, 20), cell(8, 20))
    app.drive.click(*app.drive.screen(*cell(8, 20)))
    app.drive.frame()
    _click(app, "tile:keep")
    assert [8, 20, 0] not in tracks(app)[0]["keys"][0]["cells"]


def test_two_groups_of_tiles_have_two_names(play) -> None:
    app = play(scene({"kind": "tiles", "name": "Barreaux", "keys": [{"t": 1, "cells": BARS}]},
                     {"kind": "tiles", "name": "Porte", "keys": [{"t": 1, "cells": [[20, 20, 0]]}]}))
    app.scene.track = 1
    app.drive.frame()
    app.drive.click_on("track:name")
    app.drive.ctrl("a")
    app.drive.type("Barreaux")
    app.drive.key(keys.ENTER)
    app.drive.frame()
    assert tracks(app)[1]["name"] == "Porte" and app.message_error


# ----- Dialogs, sounds, image ----- #
def test_dialog_sound_and_screen(play) -> None:
    app = play()
    for folder in ("se", "bgm"):
        path = app.model.storage.root / "assets/sounds" / folder
        path.mkdir(parents=True, exist_ok=True)
    app.sounds["se"], app.sounds["bgm"] = ["gate"], ["calm", "run"]
    at(app, 2)
    _pick(app, "timeline:add", 1)
    _pick(app, "track:dialog", app.dialogs.index("evasion"))
    _pick(app, "timeline:add", 2)
    _pick(app, "track:se", 0)
    _pick(app, "track:bgm", 1)
    _pick(app, "timeline:add", 3)
    _fill(app, "track:black", "50")
    _fill(app, "track:bars", "100")
    assert [track["keys"] for track in tracks(app)] == [
        [{"t": 2, "dialog": "evasion"}], [{"t": 2, "se": "gate", "bgm": "run"}], [{"t": 2, "black": 0.5, "bars": 1}]]
    assert app.scene.frame.black == 0.5
    _click(app, "track:black:none")
    assert tracks(app)[2]["keys"] == [{"t": 2, "bars": 1}]


def test_rare_values_survive(play) -> None:
    app = play(scene({**actor("e1", {"t": 1, "pos": [600, 936], "futur": [1]}), "plus": 2}, auteur="Franck"))
    at(app, 1)
    drag(app, (600, 936), (696, 936))
    data = app.model.cinematic("evasion")
    assert data["auteur"] == "Franck" and tracks(app)[0]["plus"] == 2
    key = tracks(app)[0]["keys"][-1]
    assert key["futur"] == [1] and key["pos"][0] == 696


# ----- Giving up ----- #
def test_escape_and_tab_change_drop_the_gesture(play) -> None:
    app = play()
    app.drive.press(*app.drive.screen(*COMPANION))
    app.drive.move(*app.drive.screen(600, FLOOR_Y))
    app.drive.frame()
    assert place(app, "player") == HERO and app.scene.data["tracks"]
    app.drive.key(keys.ESCAPE)
    app.drive.move(*app.drive.screen(700, FLOOR_Y))
    app.drive.release()
    assert tracks(app) == [] and app.scene.data["tracks"] == [] and not app.model.dirty
    app.drive.press(*app.drive.screen(*COMPANION))
    app.drive.move(*app.drive.screen(600, FLOOR_Y))
    app.open_tab("scenery")
    app.drive.release()
    app.open_tab("scenes")
    app.drive.frame()
    assert tracks(app) == [] and app.scene.data["tracks"] == []


def test_a_gesture_over_a_problem_of_the_scene(play) -> None:
    app = play(scene(actor("e9", {"t": 0, "pos": [600, 600]})))
    app.scene.track = 0
    app.drive.frame()
    assert "track:x" not in app.drive.rects
    _click(app, "track:remove")
    assert tracks(app) == []


def test_several_keys_are_removed_together(play) -> None:
    app = play(scene(actor("e1", {"t": 0, "pos": None}, {"t": 2, "pos": [600, FLOOR_Y]})))
    app.scene.chosen = {(0, 0), (0, 2)}
    app.drive.frame()
    _click(app, "track:keys:remove")
    assert tracks(app)[0]["keys"] == []


# ----- Zoom and shake ----- #
def test_setting_the_zoom(play) -> None:
    app = play()
    _pick(app, "timeline:add", 0)
    at(app, 1)
    before = tracks(app)
    _fill(app, "track:zoom", "200")
    assert tracks(app)[0]["keys"][-1] == {"t": 1, "zoom": 2} and app.scene.level.camera.zoom == 2
    app.drive.ctrl("z")
    assert tracks(app) == before and app.scene.level.camera.zoom == 1
    _fill(app, "track:shake", "50")
    assert tracks(app)[0]["keys"][-1] == {"t": 1, "shake": 0.5} and app.scene.level.camera.shake == 0.5
    app.drive.click_on("track:shake:none")
    app.drive.frame()
    assert not any(key.get("shake") for key in tracks(app)[0]["keys"])


def test_the_first_zoom_glides_from_what_was_seen(play) -> None:
    app = play(scene({"kind": "camera", "keys": [{"t": 0, "pos": [1440, 624]}]}))
    app.scene.choose(0)
    at(app, 2)
    _fill(app, "track:zoom", "200")
    assert tracks(app)[0]["keys"] == [{"t": 0, "pos": [1440, 624], "zoom": 1}, {"t": 2, "zoom": 2}]
    at(app, 1)
    assert app.scene.level.camera.zoom == pytest.approx(1.5)
    _fill(app, "track:zoom", "300")
    assert [key.get("zoom") for key in tracks(app)[0]["keys"]] == [1, 3, 2]


def test_the_frame_is_what_is_seen(play) -> None:
    """At 200 %, the frame is half as large, and held by its new border."""
    app = play(scene({"kind": "camera", "keys": [{"t": 0, "pos": [1440, 624], "zoom": 2}]}))
    assert app.scene.tool._frame() == (1440, 624, 960, 540)
    drag(app, (1440, 624 + 270), (1540, 624 + 270))
    assert tracks(app)[0]["keys"] == [{"t": 0, "pos": [1540, 624], "zoom": 2}]


def test_dragging_a_zoomed_camera_to_the_corner(play) -> None:
    app = play(scene({"kind": "camera", "keys": [{"t": 0, "pos": [1440, 624], "zoom": 2}]}))
    drag(app, (1440, 624 + 270), (-500, -500))
    assert tracks(app)[0]["keys"][0]["pos"] == [480, 270]


def test_a_zoom_that_glides_is_shown_without_a_way(play) -> None:
    app = play(scene({"kind": "camera", "keys": [{"t": 0, "pos": [1440, 624]}, {"t": 1, "zoom": 1}, {"t": 3, "zoom": 2}]}))
    app.scene.choose(0)
    at(app, 3)
    assert app.scene.level.camera.zoom == 2 and app.scene.tool._find_ways() == []
    app.drive.click_on("track:ease")                    # how the zoom arrives can be chosen
