# -*- coding: utf-8 -*-

"""
tests.test_editor_entities
___________________________________________________________________________________________________
Description:
    Actions of the editor on the entities of a level and on their types.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import json
from copy import deepcopy

# import external modules
import pytest

# import editor
from editor.entity_rules import capabilities, speed_of
from editor.model import PLAYER, EditorModel
from editor.recovery import Recovery
from editor.storage import ExternalChange, Storage, StorageError, dump

from .helpers_editor import copy_project, snapshot

BLOCK, PATROL, TALKER = 1, 2, 3         # entities of the level "Tests"


@pytest.fixture
def model(tmp_path) -> EditorModel:
    model = EditorModel(Storage(copy_project(tmp_path)))
    model.open_level("Tests")
    return model


def _speed(model, index: int) -> float:
    return speed_of(model.value(index, "Walk")["run_speed"], model.value(index, "Mass")["value"])


def _type_file(model, name: str) -> dict:
    return json.loads(model.storage.path("blueprint", name).read_text(encoding="utf-8"))


# ----- Entities ----- #
def test_add_then_undo(model) -> None:
    before = deepcopy(model.level.data)
    assert model.add_entity("TestAI", 72, 120) == 4
    assert model.entity(4) == {"name": "TestAI", "overrides": {"Hitbox": {"x": 72, "y": 120}}}
    model.undo()
    assert model.level.data == before and not model.dirty


def test_only_differences_are_stored(model) -> None:
    index = model.add_entity("TestAI", 72, 120)
    model.set_values(index, {"Hitbox": {"width": 96}}, "Changer la largeur")
    assert model.entity(index)["overrides"] == {"Hitbox": {"x": 72, "y": 120, "width": 96}}
    assert model.hitbox(index) == (72, 120, 96, 48)
    model.set_values(index, {"Hitbox": {"width": 48}, "Mass": {"value": 60}}, "Changer la largeur")
    assert model.entity(index)["overrides"] == {"Hitbox": {"x": 72, "y": 120}}
    model.set_values(index, {"Mass": {"value": 80}}, "Changer le poids")
    model.set_values(index, {"Mass": {"value": None}}, "Revenir au type")
    assert model.entity(index)["overrides"] == {"Hitbox": {"x": 72, "y": 120}}


@pytest.mark.parametrize("index", [PATROL, PLAYER])
def test_weight_keeps_the_speed(model, index) -> None:
    before, states = _speed(model, index), deepcopy(model.level.data)
    model.set_weight(index, 30)
    assert model.value(index, "Mass")["value"] == 30
    assert _speed(model, index) == pytest.approx(before)
    model.undo()
    assert model.level.data == states


def test_weight_without_walking(model) -> None:
    model.set_weight(BLOCK, 90)
    assert model.entity(BLOCK)["overrides"] == {"Hitbox": {"x": 120, "y": 275}, "Mass": {"value": 90}}


def test_speed(model) -> None:
    model.set_speed(PATROL, 120)
    assert model.entity(PATROL)["overrides"]["Walk"] == {"run_speed": 360}
    model.set_speed(PATROL, 80)
    assert "Walk" not in model.entity(PATROL)["overrides"]


@pytest.mark.parametrize("index", [BLOCK, PLAYER])
def test_size_keeps_the_feet(model, index) -> None:
    x, y, _, height = model.hitbox(index)
    model.set_size(index, 64, 96)
    assert model.hitbox(index) == (x, y + height / 2 - 48, 64, 96)
    model.set_size(index, None, None)
    assert model.hitbox(index) == (x, y, 48, 48)


def test_move_several_with_the_player(model) -> None:
    before = deepcopy(model.level.data)
    model.move_entities({BLOCK: (10.6, 20.9), PLAYER: (30, 40)})
    assert model.hitbox(BLOCK)[:2] == (11, 20) and model.hitbox(PLAYER)[:2] == (30, 40)
    model.undo()
    assert model.level.data == before


def test_player_is_never_removed_nor_copied(model) -> None:
    before = deepcopy(model.level.data)
    model.remove_entities([PLAYER])
    assert model.level.data == before and model.copy_entities([PLAYER]) == []
    model.remove_entities([PLAYER, BLOCK, TALKER])
    assert [e["name"] for e in model.entities()] == ["TestAI_ifelse", "TestAI"]


def test_paste_is_independent(model) -> None:
    copied = model.copy_entities([PATROL, BLOCK])
    assert model.paste_entities(copied, 48, -10) == [4, 5]
    assert model.hitbox(4)[:2] == (168, 265) and model.hitbox(5)[:2] == (409, 382)
    model.set_values(5, {"AI": {"script": "example"}}, "Changer")
    assert model.entity(PATROL)["overrides"]["AI"]["script"] == "patrol"
    assert model.paste_entities(copied, 0, 0) == [6, 7]
    assert model.entity(7) == model.entity(PATROL)


def test_unknown_parts_survive(model) -> None:
    index = model.add_entity("TestAI", 72, 120)
    entity = model.level.data["entities"][index]
    entity["note"], entity["overrides"]["Foo"] = 1, {"a": 1}
    model.move_entities({index: (200, 200)})
    model.set_weight(index, 10)
    model.save()
    again = EditorModel(model.storage)
    again.open_level("Tests")
    assert again.entity(index)["note"] == 1 and again.entity(index)["overrides"]["Foo"] == {"a": 1}


def test_missing_type_can_be_moved_and_removed(model) -> None:
    index = model.add_entity("Fantôme", 72, 120)
    assert model.hitbox(index) == (72, 120, 48, 48)
    model.move_entities({index: (100, 100)})
    model.set_entity_type(index, "TestAI")
    assert model.entity(index)["name"] == "TestAI"
    model.remove_entities([index])
    assert len(model.entities()) == 4


def test_sprite(model) -> None:
    model.set_sprite(BLOCK, None)
    assert model.entity(BLOCK)["sprite"] is None and model.sprite(BLOCK) is None
    model.reset_sprite(BLOCK)
    assert "sprite" not in model.entity(BLOCK) and model.sprite(BLOCK) == "cave_bricks"
    model.set_sprite(BLOCK, "cave_bricks")          # the one of its type: nothing to store
    assert "sprite" not in model.entity(BLOCK)
    model.set_sprite(BLOCK, "player")
    assert model.sprite(BLOCK) == "player" and model.sprite(PLAYER) == "player"


# ----- Types ----- #
def test_type_change_is_saved_with_the_level(model) -> None:
    before = snapshot(model.storage.root / "assets")
    model.set_type_values("TestAI", {"Hitbox": {"width": 96}}, "Changer la largeur")
    assert model.dirty
    index = model.add_entity("TestAI", 0, 0)
    assert model.hitbox(index)[2] == 96
    model.undo()
    assert model.save() == ["TestAI"]
    after = snapshot(model.storage.root / "assets")
    assert [name for name in before if before[name] != after[name]] == ["blueprints/TestAI.json"]
    model.undo()
    model.save()
    assert _type_file(model, "TestAI")["overrides"]["Hitbox"]["width"] == 48


def test_type_weight_and_speed(model) -> None:
    model.set_type_weight("TestAI", 30)
    data = model.blueprint("TestAI")["overrides"]
    assert speed_of(data["Walk"]["run_speed"], data["Mass"]["value"]) == pytest.approx(80)
    assert data["Walk"]["walk_speed"] == 120
    model.set_type_speed("TestAI", 160)
    data = model.blueprint("TestAI")["overrides"]
    assert speed_of(data["Walk"]["run_speed"], 30) == pytest.approx(160)


def test_uses_count_every_level(model) -> None:
    assert model.type_uses("TestAI") == {"Tests": 2}
    model.add_entity("TestAI", 0, 0)
    assert model.type_uses("TestAI") == {"Tests": 3}
    model.duplicate_level("Copie")
    assert model.type_uses("TestAI") == {"Copie": 3, "Tests": 3}
    model.remove_entities([PATROL, TALKER, 4])
    assert model.type_uses("TestAI") == {"Copie": 3}


def test_used_type_cannot_be_deleted(model) -> None:
    with pytest.raises(StorageError, match="Tests"):
        model.delete_type("TestAI")
    with pytest.raises(StorageError):
        model.delete_type("player")
    model.delete_type("idle")
    assert "idle" not in model.storage.names("blueprint")


def test_create_type_copies_what_is_shown(model) -> None:
    model.set_type_values("pushable_block", {"Hitbox": {"width": 96}}, "Changer la largeur")
    model.create_type("pushable_block", "Gros bloc", behaviour=True)
    data = _type_file(model, "Gros bloc")
    assert data["overrides"]["Hitbox"]["width"] == 96 and data["label"] == "Gros bloc"
    assert capabilities(data) == {"push", "behaviour"}
    assert _type_file(model, "pushable_block")["overrides"]["Hitbox"]["width"] == 48
    for name in ("Gros bloc", "gros BLOC", "a/b", ""):
        with pytest.raises(StorageError):
            model.create_type("TestAI", name)


def test_copy_of_the_player_is_not_played(model) -> None:
    model.create_type("player", "Double")
    data = _type_file(model, "Double")
    assert not {"Controlled", "CameraFollow"} & set(data["components"])
    assert "Walk" in data["components"]


def test_player_keeps_its_parts(model) -> None:
    model.set_type_weight("player", 40)
    model.set_capability("player", "stick", False)
    model.save()
    data = _type_file(model, "player")
    assert {"Controlled", "CameraFollow"} <= set(data["components"])
    assert "WallSticking" not in data["components"]
    assert data["overrides"]["CameraFollow"] == {"deadzone": [336, 192]}


def test_type_modified_elsewhere(model) -> None:
    model.set_type_weight("TestAI", 30)
    path = model.storage.path("blueprint", "TestAI")
    path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(ExternalChange, match="Le type d'entité « TestAI »"):
        model.save()


def test_type_modified_elsewhere_before_being_edited(model) -> None:
    """The file changes after the editor has shown the type, before the first change here."""
    model.hitbox(PATROL)
    path = model.storage.path("blueprint", "TestAI")
    path.write_text(path.read_text(encoding="utf-8").replace("120", "121"), encoding="utf-8")
    model.hitbox(PATROL)
    model.set_type_weight("TestAI", 30)
    with pytest.raises(ExternalChange):
        model.save()


def test_types_come_back_after_a_crash(model, tmp_path) -> None:
    recovery = Recovery(tmp_path / "copies")
    model.set_type_values("TestAI", {"Hitbox": {"width": 96}}, "Changer la largeur")
    recovery.write(model)
    recovery.release()
    other, again = Recovery(tmp_path / "copies"), EditorModel(model.storage)
    assert other.pending() is not None
    other.restore(again)
    assert again.hitbox(again.add_entity("TestAI", 0, 0))[2] == 96 and again.dirty
    again.undo()
    assert again.save() == ["TestAI"]


@pytest.mark.parametrize("name", ["player", "pushable_block", "idle"])
def test_type_file_keeps_its_layout(model, name) -> None:
    text = model.storage.path("blueprint", name).read_text(encoding="utf-8")
    assert dump("blueprint", json.loads(text)) == text.rstrip()


def test_damaged_type(model) -> None:
    path = model.storage.path("blueprint", "TestAI")
    for data in ({"components": "Hitbox"}, {"components": [], "overrides": {"Hitbox": 3}},
                 {"components": ["Mass"], "overrides": {"Mass": {"value": "lourd"}}}):
        path.write_text(json.dumps(data), encoding="utf-8")
        model.open_level("Tests")
        with pytest.raises(StorageError, match="abîmé"):
            model.blueprint("TestAI")
        assert model.hitbox(PATROL)[2:] == (48, 48)


def test_level_with_a_weight_that_is_not_a_number(model) -> None:
    path = model.storage.path("level", "Tests")
    data = json.loads(path.read_text(encoding="utf-8"))
    data["entities"][0]["overrides"]["Mass"] = {"value": "lourd"}
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(StorageError, match="abîmé"):
        model.open_level("Tests")


# ----- Found by the review ----- #
def test_type_of_the_saved_level_cannot_be_deleted(model) -> None:
    """The level on the disk still needs it, whatever was removed here since."""
    model.add_entity("idle", 100, 100)
    model.save()
    model.remove_entities([4])
    with pytest.raises(StorageError, match="[Ee]nregistrez"):
        model.delete_type("idle")
    model.save()
    model.delete_type("idle")


def test_weight_of_a_type_keeps_speeds_set_apart(model) -> None:
    index = model.add_entity("TestAI", 100, 100)
    model.set_speed(index, 200)
    before = deepcopy(model.level.data)
    model.set_type_weight("TestAI", 120)
    assert _speed(model, index) == pytest.approx(200) and _speed(model, PATROL) == pytest.approx(80)
    model.undo()
    assert model.level.data == before and model.blueprint("TestAI")["overrides"]["Mass"] == {"value": 60}


def test_speed_of_a_type_reaches_entities_with_their_own_weight(model) -> None:
    index = model.add_entity("TestAI", 100, 100)
    model.set_weight(index, 30)
    model.set_type_speed("TestAI", 160)
    assert _speed(model, index) == pytest.approx(160) and _speed(model, PATROL) == pytest.approx(160)


def test_damaged_component_of_an_entity(model) -> None:
    path = model.storage.path("level", "Tests")
    data = json.loads(path.read_text(encoding="utf-8"))
    data["entities"][0]["overrides"]["Truc"] = 5
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(StorageError, match="abîmé"):
        model.open_level("Tests")


def test_weight_of_zero(model) -> None:
    model.set_values(PATROL, {"Mass": {"value": 0}}, "")
    assert _speed(model, PATROL) > 0
    model.set_weight(PATROL, 60)
