# -*- coding: utf-8 -*-

"""
tests.test_editor_scripts
___________________________________________________________________________________________________
Description:
    What the editor reads in a behaviour: its settings, its points and what it asks of an entity.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from pathlib import Path

# import external modules
import pytest

# import editor
from editor.scripts import ScriptError, Setting, fixed_positions, needs, points, settings

PATROL = Path("assets/ai_scripts/patrol.ai").read_text(encoding="utf-8")
PAGE = "page:\n    condition: {}\n    commands:\n"


def script(*commands: str, condition: str = "True") -> str:
    return PAGE.format(condition) + "".join(f"        {line}\n" for line in commands)


def test_settings_of_patrol() -> None:
    found = settings(PATROL)
    assert [s.name for s in found] == ["target1_x", "target1_y", "target2_x", "target2_y", "wait_time"]
    assert found[4] == Setting("wait_time", "float", 1.0, "Duree d'attente entre les deplacements")
    assert found[0].default == 552


def test_settings_without_text_nor_value() -> None:
    assert settings("args:\n    a: str\n    b: bool = true\n") == [
        Setting("a", "str", None, "a"), Setting("b", "bool", True, "b")]
    assert settings(script("idle")) == []


def test_setting_with_a_damaged_default() -> None:
    assert settings("args:\n    a: int = beaucoup\n")[0].default is None


def test_points_of_patrol() -> None:
    assert points(PATROL) == [("target1_x", "target1_y", "Position premiere cible"),
                              ("target2_x", "target2_y", "Position deuxieme cible")]
    assert points("args:\n    home_x: int = 1\n    home_y: int = 1\n") == [("home_x", "home_y", "home")]
    assert points("args:\n    a_x: str = b\n    a_y: int = 1\n    b_x: int = 1\n") == []


def test_fixed_positions() -> None:
    assert fixed_positions("page:\n    condition: True\n    commands:\n        move_to 10 -20.5\n", {})
    assert not fixed_positions("        move_to player\n        # move_to 1 2\n", {})
    assert fixed_positions(PATROL, {})
    assert not fixed_positions(PATROL.replace(" = 552", "").replace(" = 408", "").replace(" = 360", ""), {})
    assert not fixed_positions(PATROL, {f"target{i}_{a}": 0 for i in (1, 2) for a in "xy"})


def test_needs_look_inside_conditions() -> None:
    text = script("if foo(1):", "    dialog Lorem", "else:", "    if True:", "        jump",
                  "play_sound JUMP", "bar 1", condition="not(baz())")
    found = needs(text, {})
    assert found.capabilities == {"jump"}
    assert found.dialogs == {"Lorem"} and found.sounds == {"JUMP"}
    assert found.unknown == {"foo", "bar", "baz"}


@pytest.mark.parametrize("command", ["move_to player", "move_to_player", "move_left 48", "move_right 48"])
def test_moving_needs_walking(command) -> None:
    assert needs(script(command), {}).capabilities == {"walk"}


def test_needs_use_the_values_given() -> None:
    assert needs(PATROL, {}).destinations == ((552.0, 408.0), (360.0, 408.0))
    assert needs(PATROL, {"target1_x": 10, "target1_y": 20}).destinations[0] == (10.0, 20.0)
    assert needs(script("move_to 1 2"), {}).destinations == ((1.0, 2.0),)
    assert needs(script("move_to player"), {}).destinations == ()


@pytest.mark.parametrize("text", ["page:\n", "page:\n    condition: ((\n", script("if ((:", "    idle"),
                                  "args:\n    a: int = x\n" + script("wait $a")])
def test_unreadable_script(text) -> None:
    with pytest.raises(ScriptError):
        needs(text, {})


def test_scripts_of_the_project() -> None:
    for path in Path("assets/ai_scripts").glob("*.ai"):
        assert not needs(path.read_text(encoding="utf-8"), {}).unknown
