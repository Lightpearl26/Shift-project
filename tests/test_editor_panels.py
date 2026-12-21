# -*- coding: utf-8 -*-

"""
tests.test_editor_panels
___________________________________________________________________________________________________
Description:
    Backgrounds, settings of the level, imports and list of problems.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import shutil
from pathlib import Path

# import external modules
import cv2
import numpy as np
import pytest
from pyvkgame import keys

# import game_libs
from game_libs.managers.audio import AudioManager

pytestmark = pytest.mark.gpu


@pytest.fixture
def level(app):
    """The level "Tuto-1", opened."""
    app.open_level("Tuto-1")
    app.drive.frame()
    return app


def _disk(name: str, color=(0, 0, 255)) -> Path:
    """An image outside the folders of the project."""
    path = Path("disk") / name
    path.parent.mkdir(exist_ok=True)
    ok, raw = cv2.imencode(".png", np.full((1104, 1920, 3), color, np.uint8))
    assert ok
    path.write_bytes(raw.tobytes())
    return path.absolute()


def _playing() -> bool:
    """A music is heard; an offline session only moves on when it is rendered."""
    AudioManager.session.render(480)
    return AudioManager.is_bgm_playing()


def _choose(app, path: Path | None) -> None:
    app.ask_file = lambda title, extensions: path


def _tab(app, name: str) -> None:
    app.drive.click_on(f"tab:{name}")
    app.drive.frame()


def _layers(app) -> list[dict]:
    return app.model.map.data["parallax"]


# ----- Backgrounds ----- #
def test_import_background_image(level) -> None:
    level.model.paint({(x, y): -1 for x in range(40) for y in range(23)})
    _choose(level, _disk("forêt.png"))
    _tab(level, "backgrounds")
    level.drive.click_on("add_image")
    assert _layers(level) == [{"type": "img", "path": "assets/parallax/forêt.png"}]
    level.message = ""
    level.drive.move(5, 5)
    image, rect = level.drive.image(), level.viewport.rect
    assert tuple(image[rect.centery, rect.centerx]) == (255, 0, 0)


def test_import_unreadable_image(level) -> None:
    path = Path("bad.png").absolute()
    path.write_text("not an image", encoding="utf-8")
    _choose(level, path)
    _tab(level, "backgrounds")
    level.drive.click_on("add_image")
    assert _layers(level) == [] and "bad.png" in level.message and level.message_error
    assert not Path("assets/parallax").exists()


def test_cancelled_file_dialog(level) -> None:
    _choose(level, None)
    _tab(level, "backgrounds")
    level.drive.click_on("add_image")
    assert _layers(level) == [] and level.message == "" and not level.model.dirty


def test_dropped_image(level) -> None:
    _tab(level, "backgrounds")
    level.drive.move(100, 500)
    level.drop_files([str(_disk("a.png")), str(_disk("b.png"))])
    assert [layer["path"] for layer in _layers(level)] == ["assets/parallax/b.png",
                                                           "assets/parallax/a.png"]


def test_reuse_a_project_image(level) -> None:
    level.model.storage.import_file(_disk("a.png"), "parallax")
    _tab(level, "backgrounds")
    level.drive.click_on("reuse_image")
    level.drive.frame()
    level.drive.click_on("dialog:0")
    assert _layers(level) == [{"type": "img", "path": "assets/parallax/a.png"}]


def test_paint_background_map(level) -> None:
    _tab(level, "backgrounds")
    level.drive.click_on("add_map")
    level.drive.frame()
    maps = level.dialog.names
    assert "Tuto-1" not in maps
    level.drive.click_on(f"choices:{maps.index('Falls_test')}")
    level.drive.click_on("dialog:0")
    assert _layers(level) == [{"type": "tilemap", "name": "Falls_test"}]
    level.drive.frame()
    level.drive.click_on("edit_background:0")
    assert level.model.active_map == "Falls_test"
    level.drive.frame(2)
    _tab(level, "scenery")
    data = level.model.documents[("tilemap", "Falls_test")].data["tiles"]
    own = [list(row) for row in level.model.map.data["tiles"]]
    x, y = level.viewport.cell_at(level.viewport.rect.center)
    level.tools.tile = (data[y][x] + 1) % 5
    level.drive.click(*level.drive.cell(x, y))
    assert data[y][x] == level.tools.tile and level.model.map.data["tiles"] == own
    level.drive.click_on("back_to_level")
    assert level.model.active_map == "Tuto-1"


def test_reorder_and_remove_background(level) -> None:
    for name in ("a.png", "b.png"):
        level.model.add_background({"type": "img", "path": level.model.storage.import_file(
            _disk(name), "parallax")})
    _tab(level, "backgrounds")
    level.drive.click_on("background_down:0")
    assert [layer["path"][-5:] for layer in _layers(level)] == ["a.png", "b.png"]
    level.drive.frame()
    level.drive.click_on("background_up:1")
    assert [layer["path"][-5:] for layer in _layers(level)] == ["b.png", "a.png"]
    level.drive.frame()
    level.drive.click_on("remove_background:1")
    assert [layer["path"][-5:] for layer in _layers(level)] == ["b.png"]


def test_undoing_the_background_being_painted(level) -> None:
    """Undoing the addition of the map being painted goes back to the level."""
    level.model.add_background({"type": "tilemap", "name": "Falls_test"})
    level.edit_map("Falls_test")
    level.drive.frame()
    level.undo()
    level.drive.frame()
    assert level.model.active_map == "Tuto-1" and not level.message_error


# ----- Size ----- #
def _set_field(app, id: str, text: str) -> None:
    app.drive.click_on(id)
    app.drive.type(text)
    app.drive.key(keys.TAB)
    app.drive.frame()


def test_resize_dialog_warns_when_tiles_lost(level) -> None:
    level.drive.click_on("resize")
    level.drive.frame()
    _set_field(level, "resize:right", "-3")
    lost = sum(tile != -1 for row in level.model.map.data["tiles"] for tile in row[-3:])
    assert lost > 0 and level.dialog.lost == lost and str(lost) in level.dialog.warning(level)
    level.drive.click_on("dialog:0")
    assert level.model.map.data["size"] == [37, 23] and level.dialog is None


def test_resize_warns_fixed_positions(app) -> None:
    Path("assets/ai_scripts/patrol.ai").write_text(
        "page:\n    condition: True\n    commands:\n        move_to 10 20\n", encoding="utf-8")
    app.open_level("Tests")
    app.drive.frame()
    app.drive.click_on("resize")
    app.drive.frame()
    assert "TestAI" not in app.dialog.warning(app)
    _set_field(app, "resize:left", "2")
    assert "TestAI" in app.dialog.warning(app)


def test_resize_shared_map_explains(app) -> None:
    app.open_level("Caves")
    app.dialog = None
    app.drive.frame()
    app.drive.click_on("resize")
    app.drive.frame()
    _set_field(app, "resize:top", "1")
    app.drive.click_on("dialog:0")
    assert "copie" in app.dialog.error and app.model.map.data["size"] == [21, 17]


# ----- Settings ----- #
def test_change_tileset_confirms(level) -> None:
    names = level.model.storage.names("tileset")
    level.drive.click_on("tileset")
    level.drive.frame()
    level.drive.click_on(f"tileset:list:{names.index('Cave')}")
    level.drive.frame(2)
    assert level.model.map.data["tileset"] == "Outside"
    assert str(level.model.tiles_lost("Cave")) in level.dialog.text
    level.drive.click_on("dialog:0")
    assert level.model.map.data["tileset"] == "Cave"
    level.drive.frame()


def test_import_and_listen_music(level) -> None:
    shutil.copytree(Path(__file__).parents[1] / "assets/audio", "disk/audio")
    _choose(level, Path("disk/audio/se/JUMP.mp3").absolute())
    level.drive.click_on("import:bgm")
    assert level.model.map.data["bgm"] == "JUMP"
    assert Path("assets/audio/bgm/JUMP.mp3").exists()
    level.drive.frame()
    level.drive.click_on("listen:bgm")
    assert _playing()
    level.drive.frame()
    level.drive.click_on("listen:bgm")
    assert not _playing()
    level.drive.click_on("listen:bgm")
    assert _playing()
    level.open_level("temp")
    assert not _playing()


def test_choose_then_remove_a_sound(level) -> None:
    folder = Path("assets/audio/bgs")
    folder.mkdir(parents=True)
    shutil.copy(Path(__file__).parents[1] / "assets/audio/se/JUMP.mp3", folder / "pluie.mp3")
    AudioManager.register("bgs", "pluie", "assets/audio/bgs/pluie.mp3")
    level.refresh_files()
    for row, expected in ((1, "pluie"), (0, "")):
        level.drive.click_on("sound:bgs")
        level.drive.frame()
        level.drive.click_on(f"sound:bgs:list:{row}")
        level.drive.frame(2)
        assert level.model.map.data["bgs"] == expected


def test_import_unreadable_sound(level) -> None:
    Path("bad.ogg").write_text("not a sound", encoding="utf-8")
    _choose(level, Path("bad.ogg").absolute())
    level.drive.click_on("import:bgm")
    assert level.message_error and "bad.ogg" in level.message
    assert level.model.map.data["bgm"] == "" and not Path("assets/audio/bgm").exists()


def test_starting_view(level) -> None:
    level.viewport.zoom = 1
    level.viewport.center_on(960, 552)
    level.drive.frame()
    level.drive.click_on("use_view")
    camera = level.model.level.data["camera"]
    assert camera == {"x": 960, "y": 552}


# ----- Problems ----- #
def test_problem_click_centers_view(level) -> None:
    level.model.paint({(30, 20): 3})
    level.model.map.data["tiles"][20][30] = 999
    level.model.set_camera(1, 1)
    level.drive.frame(2)
    assert not any(p.blocking for p in level.problems)       # not while the user is working
    level.check_in = 0.0
    level.drive.frame()
    assert level.problems[0].blocking
    level.drive.click_on("problems")
    level.drive.frame()
    level.drive.click_on("problem:0")
    level.drive.frame()
    x, y = level.viewport.center
    assert abs(x - (30.5 * 48)) <= 8 and abs(y - (20.5 * 48)) <= 8


def test_no_level_no_panel(app) -> None:
    app.drive.frame()
    assert "resize" not in app.drive.rects and app.problems == []


def test_clicks_on_the_banner_and_the_list_do_not_paint(level) -> None:
    level.model.add_background({"type": "tilemap", "name": "Falls_test"})
    level.edit_map("Falls_test")
    level.drive.frame()
    level.viewport.zoom, level.viewport.x, level.viewport.y = 1, 0, 0       # map under everything
    level.model.map.data["bgm"] = "absent"
    level.check_in = 0.0
    level.drive.frame()
    level.tools.tile = 2
    state = level.model.documents[("tilemap", "Falls_test")].state
    level.drive.click_on("problems")
    level.drive.frame()
    level.drive.click_on("problem:0")
    level.drive.click_on("back_to_level")
    assert level.model.documents[("tilemap", "Falls_test")].state == state
    assert level.model.active_map == "Tuto-1"


def test_background_without_its_tileset(level) -> None:
    """The level is still shown, without this background."""
    path = Path("assets/tilemaps/Falls_test.json")
    path.write_text(path.read_text(encoding="utf-8").replace('"Outside"', '"nowhere"'), encoding="utf-8")
    level.model.add_background({"type": "tilemap", "name": "Falls_test"})
    level.check_in = 0.0
    level.drive.frame()
    assert level.level is not None and level.level.tilemap.parallax == []
    assert any("nowhere" in p.message for p in level.problems)


def test_problem_click_from_a_background(level) -> None:
    """The view goes back to the level, centred on the problem and not on the whole map."""
    level.model.add_background({"type": "tilemap", "name": "Falls_test"})
    level.model.map.data["tiles"][20][30] = 999
    level.edit_map("Falls_test")
    level.check_in = 0.0
    level.drive.frame()
    level.drive.click_on("problems")
    level.drive.frame()
    level.drive.click_on("problem:0")
    level.drive.frame()
    x, y = level.viewport.center
    assert abs(x - (30.5 * 48)) <= 8 and abs(y - (20.5 * 48)) <= 8
