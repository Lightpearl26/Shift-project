# -*- coding: utf-8 -*-

"""
tests.test_editor_safety
___________________________________________________________________________________________________
Description:
    Situations where the user could lose work, or change something without knowing it.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from copy import deepcopy
from pathlib import Path
import json

# import external modules
import pytest

# import editor
from editor import storage as storage_module
from editor.model import EditorModel
from editor.storage import ExternalChange, Storage, StorageError
from editor.tools import ToolBox
from editor.validation import check
from game_libs.ui import theme

from .helpers_editor import copy_project, snapshot

gpu = pytest.mark.gpu
WORLD = (0, 0)


@pytest.fixture
def model(tmp_path) -> EditorModel:
    return EditorModel(Storage(copy_project(tmp_path)))


def _touch(model, kind: str, name: str) -> str:
    """Modify a file as a text editor would; returns its new content."""
    path = model.storage.path(kind, name)
    text = path.read_text(encoding="utf-8") + "\n"
    path.write_text(text, encoding="utf-8")
    return text


def _disk(model, kind: str, name: str) -> str:
    return model.storage.path(kind, name).read_text(encoding="utf-8")


# ----- Selection outside the map ----- #
@pytest.mark.parametrize("corner", [(-8, -8), (-8, 3), (3, -8), (99, 3), (3, 99)])
def test_selection_outside_the_map_holds_nothing(model, corner) -> None:
    model.open_level("Tuto-1")
    before = deepcopy(model.map.data["tiles"])
    box = ToolBox(model)
    box.tool = "select"
    x, y = corner
    box.press((x, y), WORLD)
    box.drag((x + 1, y + 1), WORLD)
    box.release()
    assert box.selection is None
    box.press((x, y), WORLD)
    box.drag((x + 4, y + 4), WORLD)
    box.release()
    box.copy()
    box.copy()
    box.delete()
    assert model.map.data["tiles"] == before


def test_selection_is_cut_at_the_edge(model) -> None:
    model.open_level("Tuto-1")
    box = ToolBox(model)
    box.tool = "select"
    box.press((-3, -2), WORLD)
    box.drag((1, 1), WORLD)
    box.release()
    assert box.selection == ((0, 0), (1, 1))


# ----- Files modified elsewhere ----- #
def test_failed_reload_still_protects_the_file(model) -> None:
    model.open_level("Tests")
    model.move_player(200, 200)
    text = _touch(model, "level", "Tests")
    model.storage.path("tilemap", "tests").write_text("<<<<<<< HEAD", encoding="utf-8")
    with pytest.raises(ExternalChange):
        model.save()
    with pytest.raises(StorageError):
        model.open_level("Tests")
    with pytest.raises(ExternalChange):
        model.save()
    assert _disk(model, "level", "Tests") == text


def test_every_file_modified_elsewhere_is_named(model) -> None:
    model.open_level("Tests")
    model.move_player(200, 200)
    model.paint({(5, 5): 1})
    texts = _touch(model, "level", "Tests"), _touch(model, "tilemap", "tests")
    with pytest.raises(ExternalChange) as error:
        model.save()
    assert "Le niveau « Tests »" in str(error.value) and "La carte « tests »" in str(error.value)
    assert (_disk(model, "level", "Tests"), _disk(model, "tilemap", "tests")) == texts


def test_nothing_is_written_when_one_file_conflicts(model) -> None:
    model.open_level("Tests")
    model.move_player(200, 200)
    model.paint({(5, 5): 1})
    before = _disk(model, "tilemap", "tests")
    _touch(model, "level", "Tests")
    with pytest.raises(ExternalChange):
        model.save()
    assert _disk(model, "tilemap", "tests") == before


# ----- Save as ----- #
@pytest.mark.parametrize("allowed", [0, 1])
def test_failed_save_as_stays_on_the_level(model, monkeypatch, allowed) -> None:
    """The disk is full, for the map or for the level written after it."""
    model.open_level("Tuto-1")
    model.paint({(5, 5): 3})
    assets, writes = model.storage.root / "assets", []
    before = snapshot(assets)
    replace = storage_module.os.replace

    def full(*args) -> None:
        writes.append(1)
        if len(writes) > allowed:
            raise OSError(28, "No space left on device")
        replace(*args)

    monkeypatch.setattr(storage_module.os, "replace", full)
    with pytest.raises(StorageError):
        model.save_as("Copie")
    assert snapshot(assets) == before
    assert model.level.name == "Tuto-1" and model.map.name == model.active_map == "Tuto-1"
    monkeypatch.undo()
    model.save_as("Copie")                      # the name is still free
    assert model.level.name == "Copie" and not model.dirty


def test_save_as_with_a_background_modified_elsewhere(model) -> None:
    model.open_level("Tuto-1")
    model.add_background({"type": "tilemap", "name": "Falls_test"})
    model.active_map = "Falls_test"
    model.paint({(5, 5): 3})
    text = _touch(model, "tilemap", "Falls_test")
    with pytest.raises(ExternalChange):
        model.save_as("Copie")
    assert model.level.name == "Tuto-1" and not model.storage.exists("level", "Copie")
    assert _disk(model, "tilemap", "Falls_test") == text
    model.save_as("Copie", force=True)
    assert model.level.name == "Copie" and not model.dirty
    assert _disk(model, "tilemap", "Falls_test") != text


def test_failed_duplicate_leaves_nothing(model, monkeypatch) -> None:
    model.open_level("Tuto-1")
    before, writes = snapshot(model.storage.root / "assets"), []
    replace = storage_module.os.replace

    def full(*args) -> None:
        writes.append(1)
        if len(writes) > 1:
            raise OSError(28, "No space left on device")
        replace(*args)

    monkeypatch.setattr(storage_module.os, "replace", full)
    with pytest.raises(StorageError):
        model.duplicate_level("Copie")
    assert snapshot(model.storage.root / "assets") == before


# ----- Tiles of another tileset ----- #
def _on_cave_background(model) -> ToolBox:
    """Tile 32 of "Outside" chosen, then a background with the 2 tiles of "Cave" painted."""
    model.open_level("Tuto-1")
    model.add_background({"type": "tilemap", "name": "temp"})
    box = ToolBox(model)
    box.tile = 32
    return box


def test_tile_unknown_to_the_map_is_not_painted(model) -> None:
    box = _on_cave_background(model)
    model.active_map = "temp"
    for tool, cell in (("brush", (5, 5)), ("rectangle", (7, 7)), ("fill", (9, 9))):
        box.tool, box.tile = tool, 32
        box.press(cell, WORLD)
        box.release()
        assert max(max(row) for row in model.painted.data["tiles"]) < 2


def test_paste_leaves_unknown_tiles_out(model) -> None:
    box = _on_cave_background(model)
    model.paint({(0, 0): 30, (1, 0): 1})
    box.selection = (0, 0), (1, 0)
    box.copy()
    model.active_map = "temp"
    old = model.painted.data["tiles"][5][5]
    assert box.paste((5, 5)) == 1
    assert model.painted.data["tiles"][5][5:7] == [old, 1]


# ----- Maps used elsewhere ----- #
def test_background_used_by_other_levels(model) -> None:
    model.open_level("Tuto-1")
    model.add_background({"type": "tilemap", "name": "temp"})
    assert model.other_users("temp") == ["Caves", "temp"]
    assert not any("« temp »" in p.message for p in check(model))       # not modified
    model.active_map = "temp"
    model.paint({(5, 5): 0 if model.painted.data["tiles"][5][5] else 1})
    warning = next(p for p in check(model) if "« temp »" in p.message)
    assert "« Caves »" in warning.message and not warning.blocking


def test_map_shown_behind_another_level(model) -> None:
    path = model.storage.path("tilemap", "tests")
    data = json.loads(path.read_text(encoding="utf-8"))
    data["parallax"] = [{"type": "tilemap", "name": "Tuto-1"}]
    path.write_text(json.dumps(data), encoding="utf-8")
    model.open_level("Tuto-1")
    assert model.shared_with() == ["Tests"]


# ----- In the window ----- #
@gpu
def test_overwrite_dialog_names_every_file(app) -> None:
    app.open_level("Tests")
    app.model.move_player(200, 200)
    app.model.paint({(5, 5): 1})
    _touch(app.model, "level", "Tests"), _touch(app.model, "tilemap", "tests")
    app.drive.ctrl("s")
    app.drive.frame()
    assert "Le niveau « Tests »" in app.dialog.text and "La carte « tests »" in app.dialog.text
    app.drive.click_on("dialog:1")
    assert not app.model.dirty


@gpu
def test_save_as_offers_to_overwrite(app) -> None:
    app.open_level("Tuto-1")
    app.model.add_background({"type": "tilemap", "name": "Falls_test"})
    app.model.active_map = "Falls_test"
    app.model.paint({(5, 5): 3})
    _touch(app.model, "tilemap", "Falls_test")
    app.drive.frame()
    app.drive.click_on("save_as")
    app.drive.frame()
    app.drive.click_on("dialog:0")
    assert "Falls_test" in app.dialog.text and app.model.level.name == "Tuto-1"
    app.drive.frame()
    app.drive.click_on("dialog:1")
    assert app.dialog is None and app.model.level.name == "Tuto-1 2" and not app.model.dirty


@gpu
def test_banner_and_tileset_say_who_else_uses_the_map(app, monkeypatch) -> None:
    app.open_level("Tuto-1")
    app.model.add_background({"type": "tilemap", "name": "temp"})
    app.drive.frame()
    app.drive.click_on("tab:backgrounds")
    app.drive.frame()
    app.drive.click_on("edit_background:0")
    assert app.tab == "scenery"                 # the tiles of this map are shown
    texts = []
    label = app.ui.label
    monkeypatch.setattr(app.ui, "label", lambda rect, text, **k: (texts.append(text), label(rect, text, **k)))
    app.drive.frame()
    assert any("fond « temp »" in text and "« Caves »" in text for text in texts)
    app.ask_tileset("Outside")
    assert "« Caves »" in app.dialog.text


@gpu
def test_long_error_is_shown_whole(app, monkeypatch) -> None:
    from editor.dialogs import Resize
    app.open_level("Caves")
    app.dialog = Resize()
    app.dialog.error = "mot " * 60 + "fin"
    shown = []
    paragraph = app.ui.paragraph
    monkeypatch.setattr(app.ui, "paragraph",
                        lambda rect, text, **k: (shown.append((rect, text)), paragraph(rect, text, **k))[1])
    app.drive.frame()
    rect, text = next(item for item in shown if item[1].endswith("fin"))
    assert theme.text_font().measure(text, rect.w)[1] <= rect.h
    app.dialog = None
    app.notify("mot " * 60 + "fin")
    shown.clear()
    app.drive.frame()
    rect, text = next(item for item in shown if item[1].endswith("fin"))
    assert theme.text_font().measure(text, rect.w)[1] <= rect.h
