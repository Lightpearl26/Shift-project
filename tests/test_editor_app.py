# -*- coding: utf-8 -*-

"""
tests.test_editor_app
___________________________________________________________________________________________________
Description:
    Window of the editor: view of the map, shortcuts, dialogs, errors, closing.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import json
from pathlib import Path

# import external modules
import numpy as np
import pytest

# import game_libs and editor
from editor.viewport import ZOOMS, Viewport
from game_libs import logger
from game_libs.assets_registry import AssetsRegistry
from game_libs.ecs_core.engine import Engine
from game_libs.geometry import Rect, Vector2
from game_libs.managers.display import DisplayManager
from game_libs.managers.options import OptionsManager
from game_libs.rendering.level_renderer import LevelRenderer
from game_libs.rendering.tilemap_renderer import TileBatch

gpu = pytest.mark.gpu


def _open(app, name: str) -> None:
    """Open a level and answer nothing to what the editor asks about it."""
    app.open_level(name)
    app.dialog = None
    app.drive.frame()


def _zone(app, image):
    """The part of an image showing the map."""
    rect = app.viewport.rect
    return image[rect.y:rect.bottom, rect.x:rect.right]


# ----- Viewport ----- #
def test_zoom_keeps_point_under_cursor() -> None:
    for zoom in ZOOMS:
        for steps in (1, -1):
            view = Viewport()
            view.rect, view.x, view.y, view.zoom = Rect(300, 44, 900, 600), 960, 480, zoom
            point = (811, 333)
            before = view.world_at(point)
            view.zoom_at(point, steps)
            after = view.world_at(point)
            assert view.zoom in ZOOMS
            assert max(abs(a - b) for a, b in zip(before, after)) <= 1 / view.zoom


def test_cells_left_of_the_map_are_negative() -> None:
    view = Viewport()
    view.rect, view.x, view.y, view.zoom = Rect(300, 44, 900, 600), -96, -96, 1
    assert view.cell_at((301, 45)) == (-2, -2) and view.cell_at((300 + 96, 44 + 96)) == (0, 0)


# ----- Drawing ----- #
@gpu
def test_open_level_draws_map(app) -> None:
    _open(app, "Tuto-1")
    app.viewport.zoom = 1
    app.viewport.center_on(960, 560)
    app.message = ""
    app.drive.move(5, 5)
    got = app.drive.image()
    view = app.viewport
    rect, x, y = view.rect, int(view.x), int(view.y)
    assert rect.w > 900 and rect.h > 600

    AssetsRegistry.clear_memory()
    level = AssetsRegistry.load_level("Tuto-1", Engine(), nav=False)
    level.camera.pos = Vector2(960, 560)                # what the editor shows, as the game would
    LevelRenderer.update(level)
    assert DisplayManager.begin_frame()
    LevelRenderer.render(DisplayManager.gfx, level, 1.0)
    DisplayManager.gfx.end()
    game = DisplayManager.renderer.end_frame(capture=True)[..., :3]
    top = 560 - 540
    # the window is not as high as the canvas of the game
    height = min(rect.h, game.shape[0] - (y - top))
    zone = got[rect.y:rect.y + height, rect.x:rect.right]
    assert height > 500 and zone.any()
    assert np.array_equal(zone, game[y - top:y - top + height, x:x + rect.w])


@gpu
def test_paint_updates_engine_level(app, monkeypatch) -> None:
    _open(app, "temp")
    app.message = ""
    before = _zone(app, app.drive.image())
    built = []
    init = TileBatch.__init__
    monkeypatch.setattr(TileBatch, "__init__", lambda self, tm: (built.append(tm), init(self, tm))[1])
    solid = 1 if app.model.map.data["tiles"][8][10] != 1 else 2
    app.model.paint({(10, 8): solid, (11, 8): solid})
    assert app.level.tilemap.grid[8][10:12] == [solid, solid]
    assert not np.array_equal(_zone(app, app.drive.image()), before) and built == []
    app.model.undo()
    assert np.array_equal(_zone(app, app.drive.image()), before) and built == []


@gpu
def test_every_shipped_level_is_shown(app) -> None:
    for name in app.model.storage.names("level"):
        app.open_level(name)
        app.dialog = None
        app.drive.frame()
        assert app.level is not None and app.model.level.name == name


@gpu
def test_damaged_map_is_shown(app) -> None:
    """Rows of the wrong length, tiles and backgrounds that do not exist, unknown entity."""
    path = Path("assets/tilemaps/tests.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    data["tiles"][3], data["tiles"][4][4] = [1, 2, 3], 999
    data["tiles"].pop()
    data["parallax"] = [{"type": "img", "path": "assets/x.png"}, {"type": "tilemap", "name": "x"},
                        {"type": "tilemap", "name": "tests"}, {"type": "smoke"}]
    path.write_text(json.dumps(data), encoding="utf-8")
    path = Path("assets/levels/Tests.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    data["entities"][0]["name"] = "ghost"
    path.write_text(json.dumps(data), encoding="utf-8")
    app.open_level("Tests")
    assert app.level is not None and len(app.level.entities) == 3
    assert app.drive.image().any()
    app.model.paint({(20, 3): 5, (2, 3): 5})
    app.drive.frame()


# ----- Shortcuts ----- #
@gpu
def test_undo_shortcut(app) -> None:
    _open(app, "temp")
    old = app.model.map.data["tiles"][8][10]
    app.model.paint({(10, 8): old + 1})
    app.drive.ctrl("z")
    assert app.model.map.data["tiles"][8][10] == old
    app.drive.ctrl("y")
    assert app.model.map.data["tiles"][8][10] == old + 1
    app.drive.ctrl("s")
    assert not app.model.dirty


@gpu
def test_shortcut_ignored_in_text_field(app) -> None:
    _open(app, "temp")
    app.model.paint({(10, 8): 3})
    app.drive.frame()
    app.drive.click_on("save_as")
    app.drive.frame()
    app.drive.type("abc")
    app.drive.ctrl("z")
    assert app.dialog is not None and app.model.history.can_undo


@gpu
def test_shortcut_ignored_from_the_frame_a_dialog_opens(app) -> None:
    _open(app, "temp")
    app.model.paint({(10, 8): 3})
    app.open_level("Caves")                         # asks about its shared map
    app.model.paint({(10, 8): 3})
    app.drive.ctrl("z")
    assert app.dialog is not None and app.model.history.can_undo


# ----- Dialogs ----- #
@gpu
def test_new_level_dialog(app) -> None:
    app.drive.ctrl("n")
    app.drive.frame()
    app.drive.type("Tuto-1")
    app.drive.click_on("dialog:0")
    assert app.model.level is None and app.dialog.error       # name already taken
    app.drive.frame()                   # the window grows to show the error
    app.drive.click_on("new:name")
    app.drive.ctrl("a")
    app.drive.type("Foret")
    app.drive.click_on("dialog:0")
    assert app.dialog is None and app.model.level.name == "Foret" and app.model.dirty


@gpu
def test_open_dialog(app) -> None:
    app.drive.ctrl("o")
    app.drive.frame()
    names = app.model.storage.names("level")
    app.drive.click_on(f"levels:{names.index('Tests')}")
    app.drive.click_on("dialog:0")
    assert app.model.level.name == "Tests"


@gpu
def test_save_as_dialog(app) -> None:
    _open(app, "temp")
    app.drive.frame()
    app.drive.click_on("save_as")
    app.drive.frame()
    app.drive.ctrl("a")
    app.drive.type("Copie")
    app.drive.key(257)                  # Enter
    assert app.model.level.name == "Copie" and Path("assets/levels/Copie.json").exists()


@gpu
def test_shared_map_is_announced(app) -> None:
    app.open_level("Caves")
    app.drive.frame()
    assert "temp" in app.dialog.text
    app.drive.click_on("dialog:0")      # make a copy
    app.drive.frame()
    app.drive.key(257)
    assert app.dialog is None and app.model.shared_with() == []


@gpu
def test_open_broken_level_shows_message(app) -> None:
    app.open_level("Tuto-1")
    Path("assets/levels/temp.json").write_text("{", encoding="utf-8")
    path = Path("assets/tilemaps/tests.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**data, "tileset": "nowhere"}), encoding="utf-8")
    for name, word in (("temp", "temp"), ("Tests", "nowhere")):
        app.message = ""
        app.open_level(name)
        app.drive.frame()
        assert word in app.message and app.message_error
        assert app.model.level.name == "Tuto-1" and app.level.tilemap.name == "Tuto-1"


# ----- Errors ----- #
@gpu
def test_exception_in_frame_keeps_running(app, monkeypatch) -> None:
    app.open_level("Tuto-1")
    calls, errors = [], []
    render = app.viewport.render

    def once(*args, **kwargs):
        calls.append(1)
        if len(calls) == 1:
            raise KeyError("something")
        return render(*args, **kwargs)

    monkeypatch.setattr(app.viewport, "render", once)
    monkeypatch.setattr(type(logger), "error", lambda self, message: errors.append(message))
    app.drive.frame()
    assert app.message_error and app.message
    assert any("KeyError" in e and "Traceback" in e for e in errors)
    app.drive.frame()
    assert len(calls) == 2 and not app.should_close() and not app.failed


@gpu
def test_repeated_exception_stops_the_editor(app, monkeypatch) -> None:
    app.open_level("Tuto-1")

    def always(*args, **kwargs):
        raise KeyError("something")

    monkeypatch.setattr(app.viewport, "render", always)
    app.drive.frame(2)
    assert not app.should_close()
    app.drive.frame()
    assert app.should_close() and app.failed


# ----- Closing ----- #
@gpu
def test_close_with_changes_asks(app, window) -> None:
    _open(app, "temp")
    app.model.paint({(10, 8): 3})
    window.close()
    app.drive.frame(2)
    assert app.dialog is not None and not app.should_close()
    app.drive.click_on("dialog:2")                  # cancel
    assert app.dialog is None and not app.should_close() and app.model.dirty
    window.close()
    app.drive.frame(2)
    app.drive.click_on("dialog:0")                  # save
    assert app.should_close() and not app.model.dirty


@gpu
def test_close_without_saving(app, window) -> None:
    _open(app, "temp")
    before = Path("assets/tilemaps/temp.json").read_bytes()
    app.model.paint({(10, 8): 3})
    window.close()
    app.drive.frame(2)
    app.drive.click_on("dialog:1")
    assert app.should_close() and Path("assets/tilemaps/temp.json").read_bytes() == before


@gpu
def test_close_without_changes(app, window) -> None:
    app.open_level("Tuto-1")
    window.close()
    app.drive.frame()
    assert app.should_close()


@gpu
def test_failed_save_does_not_close(app, window, monkeypatch) -> None:
    from editor import storage
    _open(app, "temp")
    app.model.paint({(10, 8): 3})
    window.close()
    app.drive.frame(2)

    def refuse(*_):
        raise PermissionError(13, "denied")

    monkeypatch.setattr(storage.os, "replace", refuse)
    app.drive.click_on("dialog:0")
    assert not app.should_close() and app.model.dirty and app.message_error


@gpu
@pytest.mark.parametrize("button, tile", [(0, 7), (1, 3), (2, 7)])
def test_external_change_dialog(app, button, tile) -> None:
    """Reload, overwrite, cancel."""
    _open(app, "temp")
    path = Path("assets/tilemaps/temp.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    data["tiles"][8][10] = 7
    app.model.paint({(10, 8): 3})
    path.write_text(json.dumps(data), encoding="utf-8")
    app.drive.ctrl("s")
    app.drive.frame()
    app.drive.click_on(f"dialog:{button}")
    assert json.loads(path.read_text(encoding="utf-8"))["tiles"][8][10] == tile
    assert app.model.map.data["tiles"][8][10] == (7 if button == 0 else 3)
    assert app.model.dirty == (button == 2)


# ----- Window ----- #
@gpu
def test_resize_window_relayout(app, monkeypatch) -> None:
    app.open_level("Tuto-1")
    for size in ((1280, 720), (2560, 1440)):
        monkeypatch.setattr(app, "canvas_size", lambda size=size: size)
        app.drive.frame()
        assert app.ui.gfx.size == size
        assert tuple(app.viewport.rect) == (300, 44, size[0] - 620, size[1] - 72)


@gpu
@pytest.mark.parametrize("window_size, canvas", [((1600, 900), (1600, 900)), ((640, 360), (1280, 720)),
                                                 ((1280, 360), (2560, 720))])
def test_small_window_is_scaled(app, monkeypatch, window_size, canvas) -> None:
    from editor import app as module
    assert module.canvas_size(window_size) == canvas


@gpu
def test_view_moves_with_middle_button_and_wheel(app) -> None:
    _open(app, "Tuto-1")
    app.viewport.zoom = 1
    x, y = app.viewport.x, app.viewport.y
    app.drive.press(800, 400, 2)
    app.drive.move(750, 420)
    app.drive.release(2)
    assert (app.viewport.x, app.viewport.y) == (x + 50, y - 20)
    app.drive.scroll(1)
    assert app.viewport.zoom == 2


@gpu
def test_settings_file_untouched(app, monkeypatch) -> None:
    saved = []
    monkeypatch.setattr(OptionsManager, "save", classmethod(lambda cls: saved.append(1)))
    app.open_level("Tuto-1")
    app.drive.frame(3)
    app.shutdown_editor()
    assert saved == [] and not Path("cache/settings.json").exists()


def test_painted_tiles_stay_when_the_level_is_drawn_again(app) -> None:
    app.open_level("Tests")
    app.dialog = None
    old = app.model.map.data["tiles"][3][3]
    new = 0 if old == -1 else -1
    app.model.paint({(3, 3): new})
    app.model.move_player(300, 300)
    assert app.level.tilemap.grid[3][3] == new
    app.model.undo()
    app.model.undo()
    app.model.move_player(300, 300)
    assert app.level.tilemap.grid[3][3] == old
