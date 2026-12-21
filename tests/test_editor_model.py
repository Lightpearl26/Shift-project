# -*- coding: utf-8 -*-

"""
tests.test_editor_model
___________________________________________________________________________________________________
Description:
    Documents opened in the editor and every action on them.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import json
from copy import deepcopy
from pathlib import Path

# import external modules
import pytest

# import game_libs and editor
from editor import storage as storage_module
from editor.model import Change, EditorModel, fixed_positions, position_args
from editor.storage import ExternalChange, Storage, StorageError
from game_libs import config

from .helpers_editor import copy_project, snapshot

PATROL = Path("assets/ai_scripts/patrol.ai").read_text(encoding="utf-8")
IMAGE = {"type": "img", "path": "assets/parallax/a.png"}


@pytest.fixture
def root(tmp_path) -> Path:
    return copy_project(tmp_path)


@pytest.fixture
def model(root) -> EditorModel:
    return EditorModel(Storage(root))


def _json(root, kind: str, name: str) -> dict:
    return json.loads((root / "assets" / kind / f"{name}.json").read_text(encoding="utf-8"))


def _everything(model) -> dict:
    return deepcopy({key: doc.data for key, doc in model.documents.items()})


# ----- New, open ----- #
def test_new_level_files(model, root) -> None:
    model.new_level("Forêt 2", 30, 20, "Outside")
    assert model.dirty and model.save() == ["Forêt 2", "Forêt 2"]
    level, tilemap = _json(root, "levels", "Forêt 2"), _json(root, "tilemaps", "Forêt 2")
    assert level["tilemap"] == "Forêt 2" and level["systems"] == config.SYSTEM_PRIORITY
    assert level["player"]["Hitbox"] == {"x": 72, "y": 72}      # centre of the cell (1, 1)
    assert level["camera"] == {"x": 720, "y": 480} and level["entities"] == []
    assert tilemap["size"] == [30, 20] and tilemap["tileset"] == "Outside"
    assert tilemap["tiles"] == [[-1] * 30 for _ in range(20)]
    assert not model.dirty


def test_new_level_writes_nothing_before_save(model, root) -> None:
    before = snapshot(root)
    model.new_level("Neuf", 10, 10, "Cave")
    assert snapshot(root) == before


@pytest.mark.parametrize("name", ["TUTO-1", "falls_test", "a/b", ""])
def test_new_level_refuses_name(model, name) -> None:
    """Name of a level, name of a map alone, invalid names."""
    model.open_level("temp")
    with pytest.raises(StorageError):
        model.new_level(name, 10, 10, "Cave")
    assert model.level.name == "temp"


@pytest.mark.parametrize("size", [(0, 10), (10, 0), (1001, 10)])
def test_new_level_refuses_size(model, size) -> None:
    with pytest.raises(StorageError):
        model.new_level("Neuf", *size, "Cave")


def test_failed_open_keeps_the_current_level(model, root) -> None:
    model.open_level("temp")
    (root / "assets/levels/Caves.json").write_text('{"tilemap": "nowhere"}', encoding="utf-8")
    (root / "assets/levels/empty.json").write_text('{"name": "no map"}', encoding="utf-8")
    for name in ("Caves", "empty", "missing"):
        with pytest.raises(StorageError):
            model.open_level(name)
    assert model.level.name == "temp" and model.active_map == "temp"


@pytest.mark.parametrize("damage", [{"tiles": 3}, {"tiles": [[0, "a"]]}, {"size": [2]}, {"size": "x"},
                                    {"size": [0, 4]}, {"tileset": None}])
def test_open_refuses_a_damaged_map(model, root, damage) -> None:
    path = root / "assets/tilemaps/temp.json"
    path.write_text(json.dumps({**_json(root, "tilemaps", "temp"), **damage}), encoding="utf-8")
    with pytest.raises(StorageError, match="temp"):
        model.open_level("temp")


@pytest.mark.parametrize("damage", [{"entities": 3}, {"entities": [3]}, {"entities": [{"overrides": 1}]},
                                    {"entities": [{"overrides": {"Hitbox": {"x": "a"}}}]},
                                    {"player": {"Hitbox": 5}}, {"camera": {"x": "a"}},
                                    {"entities": [{"overrides": {"AI": {"args": 3}}}]}])
def test_open_refuses_a_damaged_level(model, root, damage) -> None:
    path = root / "assets/levels/Tests.json"
    path.write_text(json.dumps({**_json(root, "levels", "Tests"), **damage}), encoding="utf-8")
    with pytest.raises(StorageError, match="Tests"):
        model.open_level("Tests")


def test_open_repairs_missing_level_parts(model, root) -> None:
    """Optional parts left out of the file can be edited all the same."""
    (root / "assets/levels/temp.json").write_text('{"tilemap": "temp", "camera": null}',
                                                  encoding="utf-8")
    model.open_level("temp")
    assert not model.dirty
    model.move_player(10, 20)
    model.set_camera(30, 40)
    model.save()
    level = _json(root, "levels", "temp")
    assert level["player"]["Hitbox"] == {"x": 10, "y": 20} and level["camera"] == {"x": 30, "y": 40}


# ----- Save ----- #
def test_only_dirty_documents_written(model) -> None:
    model.open_level("Tuto-1")
    assert model.save() == []
    model.paint({(3, 3): 5})
    assert model.save() == ["Tuto-1"]
    assert model.save() == []


def test_undo_after_save_is_dirty_again(model) -> None:
    model.open_level("temp")
    model.paint({(3, 3): 5})
    model.save()
    model.undo()
    assert model.dirty
    model.redo()
    assert not model.dirty


def test_failed_save_stays_dirty(model, monkeypatch) -> None:
    model.open_level("temp")
    model.paint({(3, 3): 5})

    def refuse(*_):
        raise PermissionError(13, "denied")

    with monkeypatch.context() as patch:
        patch.setattr(storage_module.os, "replace", refuse)
        with pytest.raises(StorageError):
            model.save()
    assert model.dirty and model.save() == ["temp"]


def test_save_over_external_change(model, root) -> None:
    model.open_level("temp")
    model.paint({(3, 3): 5})
    path = root / "assets/tilemaps/temp.json"
    path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(ExternalChange):
        model.save()
    assert model.dirty and model.save(force=True) == ["temp"]


def test_save_as_copies_level_and_map(model, root) -> None:
    before = snapshot(root)
    model.open_level("Tests")
    model.paint({(3, 3): 5})
    model.save_as("Copie")
    assert model.level.name == "Copie" and model.active_map == "Copie" and not model.dirty
    after = snapshot(root)
    assert {k: after[k] for k in before} == before
    assert _json(root, "levels", "Copie") == {**_json(root, "levels", "Tests"), "tilemap": "Copie"}
    assert _json(root, "tilemaps", "Copie")["tiles"][3][3] == 5
    model.undo()                        # the history goes on
    assert model.dirty and model.save() == ["Copie"]
    assert snapshot(root)["assets/tilemaps/tests.json"] == before["assets/tilemaps/tests.json"]


def test_save_as_refuses_existing_name(model, root) -> None:
    before = snapshot(root)
    model.open_level("Tests")
    with pytest.raises(StorageError):
        model.save_as("caves")
    assert model.level.name == "Tests" and snapshot(root) == before


def test_duplicate_keeps_original_open(model, root) -> None:
    model.open_level("temp")
    model.paint({(3, 3): 5})
    model.duplicate_level("Double")
    assert model.level.name == "temp" and model.dirty
    assert _json(root, "levels", "Double")["tilemap"] == "Double"
    assert _json(root, "tilemaps", "Double")["tiles"][3][3] == 5
    assert _json(root, "tilemaps", "temp")["tiles"][3][3] != 5


# ----- Shared map ----- #
def test_shared_map_and_detach(model, root) -> None:
    model.open_level("Caves")
    before = (root / "assets/tilemaps/temp.json").read_bytes()
    assert model.shared_with() == ["temp"]
    model.detach_map("Caves 2")
    assert model.shared_with() == [] and model.active_map == "Caves 2"
    model.paint({(3, 3): 5})
    model.save()
    assert (root / "assets/tilemaps/temp.json").read_bytes() == before
    assert _json(root, "levels", "Caves")["tilemap"] == "Caves 2"
    assert _json(root, "tilemaps", "Caves 2")["tiles"][3][3] == 5


def test_detach_refuses_existing_map(model) -> None:
    model.open_level("Caves")
    with pytest.raises(StorageError):
        model.detach_map("TEMP")


# ----- Paint ----- #
def test_paint_same_value_no_step(model) -> None:
    model.open_level("temp")
    tile = model.map.data["tiles"][2][2]
    model.paint({(2, 2): tile, (-1, 0): 4, (999, 0): 4})
    assert not model.history.can_undo and not model.dirty


def test_changes_notified_with_cells(model) -> None:
    model.open_level("temp")
    seen: list[Change] = []
    model.listeners.append(seen.append)
    wanted = Change("tiles", "temp", frozenset({(1, 1), (2, 1)}))
    model.paint({(1, 1): 7, (2, 1): 7, (-5, 0): 7})
    model.undo()
    model.redo()
    assert seen == [wanted] * 3


# ----- Size ----- #
def _own_tests_level(model) -> None:
    """The level "Tests", which has entities, with a player and a camera away from 0."""
    model.open_level("Tests")
    model.set_camera(500, 400)
    model.save_as("Agrandi")


def test_resize_left_top_shifts_everything(model) -> None:
    _own_tests_level(model)
    before = _everything(model)
    level = model.level.data
    old = deepcopy(level)
    tiles = deepcopy(model.map.data["tiles"])
    model.resize(2, 1, 0, 0)
    assert model.map.data["size"] == [72, 41]
    assert [row[2:] for row in model.map.data["tiles"][1:]] == tiles

    def moved(now: dict, then: dict) -> bool:
        return (now["x"], now["y"]) == (then["x"] + 96, then["y"] + 48)

    assert moved(level["player"]["Hitbox"], old["player"]["Hitbox"])
    assert moved(level["camera"], old["camera"])
    for now, then in zip(level["entities"], old["entities"]):
        assert moved(now["overrides"]["Hitbox"], then["overrides"]["Hitbox"])
    args = level["entities"][2]["overrides"]["AI"]["args"]      # patrol
    assert args == {"target1_x": 648, "target1_y": 456, "target2_x": 456, "target2_y": 456,
                    "wait_time": 0.5}
    model.undo()
    assert _everything(model) == before and not model.dirty


def test_resize_left_refused_when_shared(model) -> None:
    model.open_level("Caves")
    before = _everything(model)
    with pytest.raises(StorageError, match="copie"):
        model.resize(1, 0, 0, 0)
    with pytest.raises(StorageError, match="copie"):
        model.resize(0, -1, 0, 0)
    assert _everything(model) == before
    model.resize(0, 0, 3, 2)
    assert model.map.data["size"] == [24, 19]


def test_resize_refuses_empty(model) -> None:
    model.open_level("Tuto-1")
    for sides in ((0, 0, -40, 0), (0, -10, 0, -13), (0, 0, 5000, 0)):
        with pytest.raises(StorageError):
            model.resize(*sides)


def test_resize_repairs_a_map_that_does_not_match_its_size(model, root) -> None:
    path = root / "assets/tilemaps/temp.json"
    data = _json(root, "tilemaps", "temp")
    data["tiles"] = [[4] * 5, [4] * 40]
    path.write_text(json.dumps(data), encoding="utf-8")
    model.open_level("temp")
    model.paint({(20, 0): 3, (0, 10): 3})       # cells the file does not have
    assert not model.dirty
    model.resize(0, 0, 0, 0)
    tiles = model.map.data["tiles"]
    assert [len(row) for row in tiles] == [21] * 17
    assert tiles[0] == [4] * 5 + [-1] * 16


def test_tiles_cut(model) -> None:
    model.new_level("Neuf", 5, 4, "Outside")
    model.paint({(0, 0): 1, (4, 3): 1, (2, 2): 1})
    assert model.tiles_cut(0, 0, 3, 3) == 0 and model.tiles_cut(-1, 0, 0, -1) == 2
    assert model.tiles_cut(-5, 0, 5, 0) == 3


def test_fixed_entities(model, root) -> None:
    model.open_level("Tests")
    model.level.data["entities"][2]["overrides"]["AI"]["args"].pop("target1_x")
    assert "TestAI" in model.fixed_entities() and "pushable_block" not in model.fixed_entities()


# ----- Settings ----- #
def test_set_tileset_clears_missing_tiles(model) -> None:
    model.open_level("Tuto-1")
    counts = {name: len(model.storage.read("tileset", name)["tiles"]) for name in ("Cave", "Outside")}
    small, large = sorted(counts, key=counts.get)
    model.set_tileset(large)
    model.paint({(1, 1): counts[large] - 1, (2, 1): counts[large] - 1, (3, 1): 0})
    lost = model.tiles_lost(small)
    before = _everything(model)
    assert lost >= 2 and model.tiles_lost(large) == 0
    model.set_tileset(small)
    after, old = model.map.data["tiles"], before[("tilemap", "Tuto-1")]["tiles"]
    changed = [new for row, then in zip(after, old) for new, was in zip(row, then) if new != was]
    assert changed == [-1] * lost and model.map.data["tileset"] == small
    model.undo()
    assert _everything(model) == before


def test_map_fields(model) -> None:
    model.open_level("temp")
    model.set_map_field("bgm", "theme")
    model.set_map_field("bgm", "theme")
    assert model.map.data["bgm"] == "theme"
    model.undo()
    assert model.map.data["bgm"] == "" and not model.history.can_undo


def test_entities_untouched(model, root) -> None:
    before = _json(root, "levels", "Tests")
    model.open_level("Tests")
    model.paint({(1, 1): 5})
    model.move_player(100.4, 50)
    model.save()
    after = _json(root, "levels", "Tests")
    assert after["player"]["Hitbox"] == {"x": 100, "y": 50}
    assert after["entities"] == before["entities"] and after["systems"] == before["systems"]


# ----- Backgrounds ----- #
def test_backgrounds_order_and_undo(model) -> None:
    model.open_level("Tuto-1")
    other = {"type": "tilemap", "name": "Falls_test"}
    model.add_background(IMAGE)
    model.add_background(other)
    layers = model.map.data["parallax"]
    assert layers == [other, IMAGE]             # the first one is the closest
    model.move_background(0, 1)
    assert layers == [IMAGE, other]
    model.remove_background(0)
    assert layers == [other]
    model.undo()
    model.undo()
    assert layers == [other, IMAGE]
    model.undo()
    model.undo()
    assert layers == [] and not model.dirty


def test_background_map_can_be_painted(model, root) -> None:
    model.open_level("Tuto-1")
    model.add_background({"type": "tilemap", "name": "Falls_test"})
    model.active_map = "Falls_test"
    model.paint({(0, 0): 9})
    assert model.save() == ["Tuto-1", "Falls_test"]
    assert _json(root, "tilemaps", "Falls_test")["tiles"][0][0] == 9
    model.open_level("Tuto-1")
    assert ("tilemap", "Falls_test") in model.documents


def test_background_cannot_be_the_map_itself(model, root) -> None:
    path = root / "assets/tilemaps/Falls_test.json"
    data = _json(root, "tilemaps", "Falls_test")
    path.write_text(json.dumps({**data, "parallax": [{"type": "tilemap", "name": "tuto-1"}]}),
                    encoding="utf-8")
    model.open_level("Tuto-1")
    for name in ("Tuto-1", "TUTO-1", "Falls_test", "nowhere"):
        with pytest.raises(StorageError):
            model.add_background({"type": "tilemap", "name": name})
    assert model.map.data["parallax"] == [] and not model.dirty


def test_missing_background_does_not_prevent_opening(model, root) -> None:
    path = root / "assets/tilemaps/Tuto-1.json"
    data = _json(root, "tilemaps", "Tuto-1")
    path.write_text(json.dumps({**data, "parallax": [{"type": "tilemap", "name": "nowhere"}]}),
                    encoding="utf-8")
    model.open_level("Tuto-1")
    model.remove_background(0)
    assert model.map.data["parallax"] == []


# ----- Scripts ----- #
def test_position_args() -> None:
    assert position_args(PATROL) == [("target1_x", "target1_y"), ("target2_x", "target2_y")]
    assert position_args("args:\n    a_x: str = b\n    a_y: int = 1\n    b_x: int = 1\n") == []


def test_fixed_positions() -> None:
    assert fixed_positions("page:\n    condition: True\n    commands:\n        move_to 10 -20.5\n", {})
    assert not fixed_positions("        move_to player\n        # move_to 1 2\n", {})
    assert fixed_positions(PATROL, {})
    assert not fixed_positions(PATROL, {f"target{i}_{a}": 0 for i in (1, 2) for a in "xy"})
