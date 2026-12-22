# -*- coding: utf-8 -*-

"""
tests.test_editor_scene_model
___________________________________________________________________________________________________
Description:
    Scenes opened like the other documents: undo, saving, recovery, entities they name, uses.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import json

# import external modules
import pytest

# import editor
from editor.entity_model import PLAYER
from editor.model import EditorModel
from editor.recovery import Recovery
from editor.scene_edits import add_track, new_scene, put
from editor.storage import ExternalChange, Storage, StorageError

from .helpers_editor import copy_project, snapshot

PAGE = "page:\n    condition: True\n    commands:\n"


@pytest.fixture
def model(tmp_path) -> EditorModel:
    model = EditorModel(Storage(copy_project(tmp_path)))
    model.open_level("Tests")
    model.create_cinematic("evasion")
    return model


def change(model, name: str = "evasion", label: str = "Bouger", **values) -> None:
    data = json.loads(json.dumps(model.cinematic(name)))
    start = data["passages"][0]
    put(start, add_track(start, "camera"), 1, values or {"pos": [100, 200]})
    model.set_cinematic(name, data, label)


def scene_file(model, name: str = "evasion"):
    return model.storage.path("cinematic", name)


def test_create_change_undo_save_open(model, tmp_path) -> None:
    assert scene_file(model) == tmp_path / "assets/cinematics/evasion.json"
    seen = []
    model.listeners.append(lambda change: seen.append(change.kind))
    before = model.cinematic("evasion")
    assert before == new_scene("Tests")
    data = {**before, "note": "à moi"}
    model.set_cinematic("evasion", data, "Noter")
    change(model)
    assert seen == ["cinematic"] * 2 and model.dirty
    after = model.cinematic("evasion")
    model.undo()
    assert model.cinematic("evasion") == data
    model.redo()
    assert model.save() == ["evasion"]
    text = scene_file(model).read_text(encoding="utf-8")
    assert '                {"t": 0, "pos": null},\n' in text and json.loads(text) == after
    model.open_level("Tests")
    assert model.cinematic("evasion") == after and after["note"] == "à moi"


def test_names(model) -> None:
    for name in ("evasion", "deux mots", "", "a/b"):
        with pytest.raises(StorageError):
            model.create_cinematic(name)


def test_nothing_changed_nothing_written(model) -> None:
    before = snapshot(model.storage.root)
    model.set_cinematic("evasion", new_scene("Tests"), "Rien")
    assert not model.dirty and not model.history.can_undo
    model.save()
    assert snapshot(model.storage.root) == before


def test_a_scene_that_cannot_be_read_is_refused(model) -> None:
    with pytest.raises(StorageError, match="abîmée"):
        model.set_cinematic("evasion", {"level": "Tests", "passages": []}, "Casser")
    scene_file(model).write_text('{"level": 3}', encoding="utf-8")
    with pytest.raises(StorageError, match="abîmée"):
        model.cinematic("evasion")


# ----- Entities ----- #
def test_a_tracked_entity_gets_one_id(model) -> None:
    first = model.track_entity(0)
    assert first == "e1" == model.track_entity(0) and model.track_entity(1) == "e2"
    assert model.track_entity(PLAYER) == "player"
    assert (model.rank_of("e1"), model.rank_of("e2"), model.rank_of("player")) == (0, 1, PLAYER)
    assert model.rank_of("e9") is None and model.rank_of("") is None
    model.undo()
    assert model.rank_of("e2") is None


def test_an_id_named_by_a_scene_is_not_given_again(model) -> None:
    data = new_scene("Tests")
    add_track(data["passages"][0], "entity", model.track_entity(0))
    model.set_cinematic("evasion", data, "Ajouter")
    assert model.scenes_of_entity(0) == ["evasion"] and model.scenes_of_entity(1) == []
    model.remove_entities([0])
    assert model.track_entity(0) == "e2"


def test_followed_by_the_camera(model) -> None:
    model.track_entity(0)
    change(model, follow="e1")
    assert model.scenes_of_entity(0) == ["evasion"]


def test_copies_have_no_id(model) -> None:
    model.track_entity(0)
    assert "id" not in model.copy_entities([0])[0]
    new = model.paste_entities([{**model.entity(0)}], 10, 0)
    assert "id" not in model.entity(new[0]) and model.entity(0)["id"] == "e1"


# ----- Level ----- #
def test_enlarging_the_map_moves_its_scenes(model) -> None:
    model.create_cinematic("ailleurs")
    model.set_cinematic("ailleurs", {**new_scene("Caves"), "passages": change_all()}, "Bouger")
    model.set_cinematic("evasion", {**new_scene("Tests"), "passages": change_all()}, "Bouger")
    model.save()
    model.open_level("Tests")                   # not opened: read from the files
    model.resize(2, 1, 0, 0)
    keys = [track["keys"] for track in model.cinematic("evasion")["passages"][0]["tracks"]]
    assert keys == [[{"t": 0, "pos": None}, {"t": 1, "pos": [196, 248]}], [{"t": 0, "cells": [[5, 5, -1]]}]]
    assert model.cinematic("ailleurs")["passages"] == change_all()
    model.undo()
    assert model.cinematic("evasion")["passages"] == change_all() and not model.dirty
    model.resize(0, 0, 3, 0)
    assert model.cinematic("evasion")["passages"] == change_all()


def change_all() -> list[dict]:
    return [{"name": "Début", "length": 5, "tracks": [
        {"kind": "camera", "keys": [{"t": 0, "pos": None}, {"t": 1, "pos": [100, 200]}]},
        {"kind": "tiles", "name": "Barreaux", "keys": [{"t": 0, "cells": [[3, 4, -1]]}]}]}]


def test_a_copy_of_the_level_has_no_start_scene(model) -> None:
    model.set_start_cinematic("evasion")
    assert model.level.data["cinematic"] == "evasion"
    model.duplicate_level("Copie")
    assert not model.storage.read("level", "Copie").get("cinematic")
    model.save()
    model.save_as("Autre")
    assert not model.level.data["cinematic"] and not model.dirty
    assert model.storage.read("level", "Tests")["cinematic"] == "evasion"
    model.undo()                                # the choice of the scene
    assert "cinematic" not in model.level.data


def test_scenes_here(model) -> None:
    model.create_cinematic("ailleurs")
    model.set_cinematic("ailleurs", new_scene("Caves"), "Bouger")
    assert model.scenes_here() == ["evasion"]


# ----- Uses ----- #
def test_used_scenes_and_dialogs_cannot_be_deleted(model) -> None:
    model.set_start_cinematic("evasion")
    assert model.cinematic_uses("evasion") == ["le niveau « Tests »"]
    with pytest.raises(StorageError, match="Tests"):
        model.delete_cinematic("evasion")
    model.set_start_cinematic(None)
    model.create_text("ai_script", "lanceur", PAGE + "        cinematic evasion\n")
    model.create_text("ai_script", "choisi", "args:\n    what: cinematic = evasion\n" + PAGE + "        cinematic $what\n")
    assert model.cinematic_uses("evasion") == ["le comportement « choisi »", "le comportement « lanceur »"]
    model.delete_text("ai_script", "lanceur")
    model.delete_text("ai_script", "choisi")
    model.delete_cinematic("evasion")
    assert not scene_file(model).exists()


def test_a_dialog_said_by_a_scene_is_used(model) -> None:
    data = new_scene("Tests")
    start = data["passages"][0]
    put(start, add_track(start, "dialog"), 1, {"dialog": "Main"})
    model.set_cinematic("evasion", data, "Dire")
    assert "la cinématique « evasion »" in model.dialog_uses("Main")


# ----- Files ----- #
def test_changed_outside(model) -> None:
    base = model.cinematic("evasion")
    outside = json.dumps({**new_scene("Tests"), "replay": True})
    scene_file(model).write_text(outside, encoding="utf-8")
    with pytest.raises(ExternalChange):
        model.set_cinematic("evasion", {**base, "note": 1}, "Noter", base)
    change(model)
    scene_file(model).write_text(outside + " ", encoding="utf-8")
    with pytest.raises(ExternalChange):
        model.save()
    assert scene_file(model).read_text(encoding="utf-8") == outside + " "


def test_recovered_after_a_crash(model, tmp_path) -> None:
    change(model)
    after = model.cinematic("evasion")
    crashed = Recovery(tmp_path / "cache", 0)
    crashed.write(model)
    crashed.release()
    again, model = Recovery(tmp_path / "cache", 0), EditorModel(model.storage)
    assert again.pending() is not None
    again.restore(model)
    assert model.cinematic("evasion") == after and model.dirty
    model.documents[("cinematic", "evasion")].data["passages"] = []
    with pytest.raises(StorageError, match="abîmée"):
        EditorModel.check_documents(list(model.documents.values()))


def test_save_as_leaves_the_scenes_of_the_original(model) -> None:
    change(model)
    model.save()
    before = scene_file(model).read_bytes()
    change(model, pos=[300, 300])
    model.save_as("Copie")
    assert scene_file(model).read_bytes() == before
    while model.history.can_undo:
        model.undo()
    model.save()
    assert scene_file(model).read_bytes() == before
