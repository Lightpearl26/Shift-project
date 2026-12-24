# -*- coding: utf-8 -*-

"""
tests.test_editor_entity_rules
___________________________________________________________________________________________________
Description:
    Rules of the editor about entities: speed, grid, capabilities, values in use.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from copy import deepcopy
from json import loads
from pathlib import Path

# import external modules
import pytest

# import game_libs
from game_libs import config
from game_libs.ecs_core import physics
from game_libs.ecs_core.engine import Engine
from game_libs.ecs_core.physics import Body
from game_libs.header import ComponentTypes as C

# import editor
from editor.entity_rules import (advanced, capabilities, display_name, effective, run_speed_for, snap,
                                 speed_of, with_capability)


def blueprint(name: str) -> dict:
    return loads(Path(f"assets/blueprints/{name}.json").read_text(encoding="utf-8"))


# ----- Speed ----- #
@pytest.mark.parametrize("run, mass, speed", [(240, 60, 80), (600, 60, 200), (240, 200, 24),
                                              (240, 400, 12), (240, 1000, 12)])
def test_speed(run, mass, speed) -> None:
    assert speed_of(run, mass) == pytest.approx(speed)
    assert run_speed_for(speed, mass) == pytest.approx(run)


@pytest.mark.parametrize("run, mass", [(240, 60), (1000, 5), (300, 800)])
def test_speed_is_the_one_of_the_game(run, mass) -> None:
    engine = Engine()
    eid = engine.new_entity()
    data = blueprint("TestAI")
    values = {**data["overrides"], "Walk": {"run_speed": run}, "Mass": {"value": mass}}
    for name in data["components"]:
        if name != "AI":
            engine.add_component(eid, C.from_str(name), values.get(name, {}))
    body = Body.view(engine, eid)
    body.state.add_flag("ON_GROUND", "RUNNING")
    for _ in range(2000):
        physics.drag(body, 1 / config.TPS_MAX)
        physics.move(body, 1 / config.TPS_MAX)
    assert body.vel.x == pytest.approx(speed_of(run, mass), abs=0.1)


# ----- Grid ----- #
def test_snap() -> None:
    assert snap((70, 100), (48, 48), 48) == (72, 120)
    assert snap((70, 100), (96, 48), 48) == (48, 120)       # left side on the grid
    assert snap((70, 100), (20, 30), 48) == (72, 81)        # narrower than a tile: in its middle


# ----- Capabilities ----- #
def test_capabilities_of_existing_types() -> None:
    assert capabilities(blueprint("pushable_block")) == {"push"}
    assert capabilities(blueprint("TestAI")) == {"walk", "jump", "behaviour"}
    assert capabilities(blueprint("TestAI_ifelse")) == {"walk", "jump", "behaviour", "stick"}


@pytest.mark.parametrize("name", ["walk", "jump", "stick", "behaviour", "push"])
def test_capability_round_trip(name) -> None:
    data = blueprint("TestAI")
    before = deepcopy(data)
    had = name in capabilities(data)
    changed = with_capability(data, name, not had)
    assert (name in capabilities(changed)) is not had
    back = with_capability(changed, name, had)
    assert sorted(back["components"]) == sorted(before["components"])
    assert capabilities(back) == capabilities(before)
    assert all(back["overrides"][key] == value for key, value in before["overrides"].items())
    assert data == before


def test_other_action_is_not_replaced() -> None:
    data = {"components": ["EntityAction"], "overrides": {"EntityAction": {"action_name": "burn"}}}
    assert capabilities(data) == set()
    assert with_capability(data, "push", False) == data
    assert with_capability(data, "push", True) == data


# ----- Values ----- #
def test_effective() -> None:
    data = blueprint("TestAI")
    assert effective(data, {"Hitbox": {"x": 5, "width": 96}}, "Hitbox") == {"width": 96, "height": 48, "x": 5}
    assert effective(blueprint("idle"), {}, "Walk")["run_speed"] == config.RUN_SPEED
    assert effective({"components": []}, {}, "Mass") == {"value": 1.0}


def test_display_name() -> None:
    assert display_name("TestAI", blueprint("TestAI")) == "Patrouilleur"
    assert display_name("x", {}) == "x"


def test_advanced() -> None:
    data = blueprint("player")
    lines = advanced(data, {"Foo": {"a": 1}, "Hitbox": {"x": 1, "width": 2, "depth": 3}})
    assert "CameraFollow : deadzone = [336, 192]" in lines
    assert "Foo : a = 1" in lines and "Hitbox : depth = 3" in lines
    assert not any("width" in line or line.startswith("Mass") for line in lines)


def test_the_two_properties_are_shown_apart() -> None:
    assert effective(blueprint("Levier"), {}, "Properties") == {"flags": 1}
    assert effective(blueprint("TestAI"), {}, "Properties") == {"flags": 0}
    assert not any("Properties" in line for line in advanced(blueprint("Levier"), {}))
