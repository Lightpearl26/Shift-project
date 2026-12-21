# -*- coding: utf-8 -*-

"""
tests.test_editor_behaviour
___________________________________________________________________________________________________
Description:
    Behaviour of the entities: script, settings, and points shown on the map.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import editor
from editor.model import EditorModel
from editor.storage import Storage
from editor.tools import ToolBox
from editor.validation import check

from .helpers_editor import copy_project

SCRIPT = """# Marche vers un point
args:
    but_x: int = 100  # Position X du but
    but_y: int = 200  # Position Y du but
    wait_time: float = 3.0  # Attente
    fort: bool = False
page:
    condition: True
    commands:
        move_to $but_x $but_y
        wait $wait_time
"""
DEFAULTS = {"target1_x": 552, "target1_y": 408, "target2_x": 360, "target2_y": 408, "wait_time": 1.0}
NEW = 4         # rank of the entity added to the level "Tests"


@pytest.fixture
def model(tmp_path) -> EditorModel:
    model = EditorModel(Storage(copy_project(tmp_path)))
    model.storage.path("ai_script", "but").write_text(SCRIPT, encoding="utf-8")
    model.open_level("Tests")
    model.add_entity("TestAI", 361, 392)
    return model


def _own(model, index: int = NEW) -> dict | None:
    return model.entity(index)["overrides"].get("AI")


# ----- Script and settings ----- #
def test_behaviour_with_its_defaults(model) -> None:
    assert model.behaviour(NEW) == ("patrol", DEFAULTS)
    assert model.behaviour(1) == (None, {})                 # the type cannot have one


def test_changing_one_argument_stores_them_all(model) -> None:
    model.set_arguments(NEW, {"wait_time": 2.5})
    assert _own(model) == {"args": {**DEFAULTS, "wait_time": 2.5}}
    model.set_arguments(NEW, {"wait_time": 1.0})
    assert _own(model) is None


def test_no_behaviour(model) -> None:
    model.set_behaviour(NEW, None)
    assert _own(model) == {"name": "Idle"} and model.behaviour(NEW) == (None, {})
    assert not [p for p in check(model) if p.entity == NEW]
    model.set_behaviour(NEW, "patrol")
    assert _own(model) is None
    idle = model.add_entity("idle", 361, 392)
    model.set_behaviour(idle, None)
    assert _own(model, idle) is None
    model.set_behaviour(idle, "patrol")
    assert model.behaviour(idle) == ("patrol", DEFAULTS)
    assert not [p for p in check(model) if p.blocking and p.entity == idle and "patrol" in p.message]


def test_changing_script_keeps_common_values(model) -> None:
    model.set_arguments(NEW, {"wait_time": 2.5, "target1_x": 5})
    model.set_behaviour(NEW, "but")
    assert model.behaviour(NEW) == ("but", {"but_x": 100, "but_y": 200, "wait_time": 2.5, "fort": False})


def test_unknown_argument_is_kept(model) -> None:
    model.set_values(NEW, {"AI": {"args": {"vieux": 3}}}, "")
    model.set_arguments(NEW, {"wait_time": 2.0})
    assert _own(model)["args"]["vieux"] == 3
    model.set_behaviour(NEW, "but")
    assert "vieux" not in _own(model)["args"]


def test_behaviour_of_a_type(model) -> None:
    model.set_type_arguments("TestAI", {"wait_time": 4.0})
    assert model.blueprint("TestAI")["overrides"]["AI"]["args"] == {"wait_time": 4.0}
    assert model.behaviour(NEW)[1]["wait_time"] == 4.0
    model.set_type_behaviour("TestAI", None)
    assert model.type_behaviour("TestAI") == (None, {}) and model.behaviour(NEW) == (None, {})
    model.set_type_behaviour("TestAI", "but")
    assert model.behaviour(NEW)[0] == "but"
    assert model.blueprint("TestAI")["overrides"]["Mass"] == {"value": 60}


# ----- Points on the map ----- #
@pytest.fixture
def tool(model):
    box = ToolBox(model)
    box.tool = "entity"
    box.entities.chosen = [NEW]
    return box


def test_points_of_the_entity_selected(model, tool) -> None:
    assert [(p.label, p.place) for p in tool.entities.points()] == [
        ("Position première cible", (552, 408)), ("Position deuxième cible", (360, 408))]
    tool.entities.chosen = [NEW, 0]
    assert tool.entities.points() == []


def test_drag_a_point(model, tool) -> None:
    before = model.entity(NEW)
    tool.press((0, 0), (554, 405))
    tool.drag((0, 0), (603, 454))
    assert tool.entities.points()[0].place == (600, 456)
    tool.release()
    assert model.behaviour(NEW)[1] == {**DEFAULTS, "target1_x": 600, "target1_y": 456}
    assert isinstance(model.behaviour(NEW)[1]["target1_x"], int) and tool.entities.chosen == [NEW]
    model.undo()
    assert model.entity(NEW) == before


def test_click_on_a_point_changes_nothing(model, tool) -> None:
    tool.press((0, 0), (554, 405))
    tool.release()
    assert _own(model) is None and tool.entities.chosen == [NEW]


def test_pick_a_point(model, tool) -> None:
    tool.entities.pointing = ("target2_x", "target2_y")
    tool.press((0, 0), (700, 300))
    tool.release()
    assert model.behaviour(NEW)[1]["target2_x"] == 696 and model.behaviour(NEW)[1]["target2_y"] == 312
    assert tool.entities.pointing is None and tool.entities.chosen == [NEW]


def test_escape_gives_the_point_up(model, tool) -> None:
    tool.entities.pointing = ("target2_x", "target2_y")
    tool.cancel()
    assert tool.entities.pointing is None and tool.entities.chosen == [NEW]


def test_entity_standing_on_its_point_is_moved(model, tool) -> None:
    """The point under the entity never takes the mouse from it, even zoomed out."""
    tool.entities.pixel = 8
    tool.press((0, 0), (362, 396))
    tool.drag((0, 0), (500, 396))
    tool.release()
    assert model.hitbox(NEW)[0] > 361 and model.behaviour(NEW)[1] == DEFAULTS
