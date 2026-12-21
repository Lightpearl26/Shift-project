# -*- coding: utf-8 -*-

"""
tests.test_ai
___________________________________________________________________________________________________
Description:
    AI scripting: page logic, commands and conditions run against a headless engine and a
    hand-made tilemap (no window, no audio device).
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import game_libs
from game_libs.ecs_core.engine import Engine
from game_libs.ecs_core.ai import runtime
from game_libs.ecs_core.ai.components import parse_ai_script, parse_command, parse_condition, AICondition
from game_libs.header import ComponentTypes as C
from tests.helpers_ecs import DT, TILE, FLOOR, _level, _ai, _tick

@pytest.fixture
def sounds(monkeypatch) -> list:
    played = []
    monkeypatch.setattr(runtime.AudioManager, "play_se", classmethod(lambda cls, name, **kw: played.append(name)))
    return played


def test_jump_to_goes_to_the_given_line() -> None:
    engine = Engine()
    level = _level(engine)
    eid = _ai(engine, 100, 100, """
        page:
            condition: True
            commands:
                set_variable step 1
                jump_to 3
                set_variable skipped True
                set_variable step 2
                wait 100
    """)
    _tick(engine, level, eid, 6)
    state = engine.get_component(eid, C.AI)._ai_state
    assert state.get("step") == 2
    assert "skipped" not in state


def test_variable_condition_matches_falsy_values() -> None:
    engine = Engine()
    level = _level(engine)
    eid = _ai(engine, 100, 100, "page:\n    condition: True\n    commands:\n        idle\n")
    engine.get_component(eid, C.AI)._ai_state.update(flag=False, count=0)
    assert runtime.ai_condition_variable(eid, engine, level, "flag", "==", "False")
    assert runtime.ai_condition_variable(eid, engine, level, "count", "==", 0)
    assert not runtime.ai_condition_variable(eid, engine, level, "missing", "==", 0)


def test_if_runs_its_commands_once_in_sequence(sounds) -> None:
    engine = Engine()
    level = _level(engine)
    eid = _ai(engine, 100, 100, """
        page:
            condition: True
            commands:
                if True:
                    play_sound HIT
                    wait 0.5
                wait 100
    """)
    _tick(engine, level, eid, 60)
    assert sounds == ["HIT"]


def test_if_keeps_its_branch_until_the_branch_ends() -> None:
    engine = Engine()
    level = _level(engine)
    eid = _ai(engine, 100, 100, """
        page:
            condition: True
            commands:
                if variable(go==True):
                    set_variable go False
                    wait 0.2
                    set_variable done True
                wait 100
    """)
    engine.get_component(eid, C.AI)._ai_state["go"] = True
    _tick(engine, level, eid, 30)
    assert engine.get_component(eid, C.AI)._ai_state.get("done") is True


def test_page_switch_resets_command_progress() -> None:
    engine = Engine()
    level = _level(engine)
    eid = _ai(engine, 100, 100, """
        page:
            condition: variable(page==1)
            commands:
                wait 1.0
        page:
            condition: True
            commands:
                wait 1.0
                set_variable finished True
    """)
    state = engine.get_component(eid, C.AI)._ai_state
    state["page"] = 1
    _tick(engine, level, eid, 48)          # 0.8 s into the first page's wait
    state["page"] = 0
    _tick(engine, level, eid, 30)          # 0.5 s into the second page
    assert "finished" not in state


GROUND_Y = 8 * TILE - 24


def _run_until(engine, level, eid, var: str, seconds: float) -> bool:
    """Run the whole engine until the AI variable var is set (or time runs out)."""
    ai = engine.get_component(eid, C.AI)
    for _ in range(int(seconds / DT)):
        engine.update(level, DT)
        if ai._ai_state.get(var):
            return True
    return False


def test_move_right_is_relative_to_the_entity(tmp_path, sounds) -> None:
    engine = Engine()
    level = _level(engine, FLOOR, player_pos=(900, GROUND_Y), nav_folder=tmp_path)
    eid = _ai(engine, 100, GROUND_Y, """
        page:
            condition: True
            commands:
                move_right
                set_variable arrived True
                wait 100
    """)
    assert _run_until(engine, level, eid, "arrived", 10)
    assert engine.get_component(eid, C.HITBOX).pos.x == pytest.approx(148, abs=8)


def test_move_to_player_script_reaches_player(tmp_path, sounds) -> None:
    engine = Engine()
    level = _level(engine, FLOOR, player_pos=(600, GROUND_Y), nav_folder=tmp_path)
    eid = _ai(engine, 100, GROUND_Y, """
        args:
            dest: str = player
        page:
            condition: True
            commands:
                move_to $dest
                set_variable arrived True
                wait 100
    """)
    assert _run_until(engine, level, eid, "arrived", 20)
    me = engine.get_component(eid, C.HITBOX).rect.inflate(2, 2)
    assert me.colliderect(engine.get_component(level.player.eid, C.HITBOX).rect)


def test_move_to_unreachable_sets_move_failed(tmp_path, sounds) -> None:
    engine = Engine()
    rows = list(FLOOR)
    rows[1] = "........#####......."
    level = _level(engine, rows, player_pos=(900, GROUND_Y), nav_folder=tmp_path)
    eid = _ai(engine, 100, GROUND_Y, """
        page:
            condition: True
            commands:
                move_to 480 24
                set_variable done True
                wait 100
    """)
    assert _run_until(engine, level, eid, "done", 2)
    assert engine.get_component(eid, C.AI)._ai_state["move_failed"] is True


def test_move_to_resets_move_failed_on_start(tmp_path, sounds) -> None:
    engine = Engine()
    level = _level(engine, FLOOR, player_pos=(900, GROUND_Y), nav_folder=tmp_path)
    eid = _ai(engine, 100, GROUND_Y, """
        page:
            condition: True
            commands:
                move_to 400 360
                wait 100
    """)
    engine.get_component(eid, C.AI)._ai_state["move_failed"] = True
    engine.update(level, DT)
    assert engine.get_component(eid, C.AI)._ai_state["move_failed"] is False


def test_line_of_sight() -> None:
    engine = Engine()
    rows = ["." * 20] * 10
    rows = rows[:4] + ["." * 10 + "#" + "." * 9] + rows[5:]
    level = _level(engine, rows, player_pos=(900, 4 * TILE + 24))
    eid = _ai(engine, 100, 4 * TILE + 24, "page:\n    condition: True\n    commands:\n        idle\n")
    assert not runtime.ai_condition_line_of_sight(eid, engine, level)
    engine.get_component(level.player.eid, C.HITBOX).pos.x = 400
    assert runtime.ai_condition_line_of_sight(eid, engine, level)


def test_logical_conditions_parse_and_resolve() -> None:
    engine = Engine()
    level = _level(engine)
    eid = _ai(engine, 100, 100, "page:\n    condition: True\n    commands:\n        idle\n")
    ai = engine.get_component(eid, C.AI)
    ai._ai_state.update(a=1, b=2)
    cond = AICondition.from_dict(parse_condition("and(variable(a==1), not(variable(b==1)))"))
    assert cond.resolve(ai.runtime, eid, engine, level)
    cond = AICondition.from_dict(parse_condition("or(variable(a==2), variable(b==1))"))
    assert not cond.resolve(ai.runtime, eid, engine, level)


@pytest.mark.parametrize("controlled", [False, True], ids=["plain", "after_move_to"])
def test_jump_command_waits_for_the_landing(sounds, controlled) -> None:
    engine = Engine()
    level = _level(engine, FLOOR)
    eid = _ai(engine, 200, 8 * TILE - 24, """
        page:
            condition: True
            commands:
                jump
                set_variable landed True
                wait 100
    """)
    engine.get_component(eid, C.STATE).add_flag("ON_GROUND")
    if controlled:      # move_to gives AI entities a Controlled component
        engine.add_component(eid, C.CONTROLLED, {"source": "ai"})
    hitbox = engine.get_component(eid, C.HITBOX)
    start_y, top_y = hitbox.pos.y, hitbox.pos.y
    for _ in range(600):
        engine.update(level, DT)
        top_y = min(top_y, hitbox.pos.y)
        if engine.get_component(eid, C.AI)._ai_state.get("landed"):
            break
    assert start_y - top_y > 20
    assert hitbox.pos.y == pytest.approx(start_y, abs=1)


def test_apply_controls_only_feeds_player_sources() -> None:
    from game_libs.scenes.game_test import apply_player_controls
    engine = Engine()
    player = engine.new_entity()
    engine.add_component(player, C.CONTROLLED, {})
    bot = engine.new_entity()
    engine.add_component(bot, C.CONTROLLED, {"source": "ai"})
    apply_player_controls(engine, {"RIGHT": "held"})
    assert engine.get_component(player, C.CONTROLLED).key_state == {"RIGHT": "held"}
    assert engine.get_component(bot, C.CONTROLLED).key_state == {}


def test_set_ai_keys_presses_then_holds() -> None:
    from game_libs.ecs_core.ai_input import set_ai_keys, release_ai_keys
    from game_libs.managers.event import KeyState
    engine = Engine()
    eid = engine.new_entity()
    set_ai_keys(engine, eid, frozenset({"JUMP"}))
    controlled = engine.get_component(eid, C.CONTROLLED)
    assert controlled.source == "ai" and controlled.key_state == {"JUMP": KeyState.PRESSED}
    set_ai_keys(engine, eid, frozenset({"JUMP"}))
    assert controlled.key_state == {"JUMP": KeyState.HELD}
    release_ai_keys(engine, eid)
    assert controlled.key_state == {}


def test_page_switch_releases_ai_keys() -> None:
    from game_libs.ecs_core.ai.registry import ai_command
    from game_libs.ecs_core.ai_input import set_ai_keys

    @ai_command("_test_hold_right")
    def _hold_right(eid, engine, level, dt):
        set_ai_keys(engine, eid, frozenset({"RIGHT"}))
        return 0

    engine = Engine()
    level = _level(engine)
    eid = _ai(engine, 100, 100, """
        page:
            condition: variable(page==1)
            commands:
                _test_hold_right
        page:
            condition: True
            commands:
                wait 100
    """)
    state = engine.get_component(eid, C.AI)._ai_state
    state["page"] = 1
    _tick(engine, level, eid, 3)
    assert engine.get_component(eid, C.CONTROLLED).key_state
    state["page"] = 0
    _tick(engine, level, eid)
    assert engine.get_component(eid, C.CONTROLLED).key_state == {}


def test_unknown_state_flag_is_an_attribute_error() -> None:
    from game_libs.ecs_core.components import State
    with pytest.raises(AttributeError):
        State().add_flag("WALKIN")
    with pytest.raises(AttributeError):
        State().has_flag("FOO")


def test_move_to_with_a_bad_target_fails_cleanly(tmp_path, sounds) -> None:
    engine = Engine()
    level = _level(engine, FLOOR, player_pos=(900, GROUND_Y), nav_folder=tmp_path)
    eid = _ai(engine, 100, GROUND_Y, """
        page:
            condition: True
            commands:
                move_to plaer
                set_variable done True
                wait 100
    """)
    assert _run_until(engine, level, eid, "done", 1)
    assert engine.get_component(eid, C.AI)._ai_state["move_failed"] is True


# ----- Reading scripts ----- #
HEAD = "page:\n    condition: True\n    commands:\n"
JUMP, IDLE = {"cmd": "jump", "kargs": {}}, {"cmd": "idle", "kargs": {}}


def _commands(*lines: str) -> list[dict]:
    return parse_ai_script(HEAD + "".join(f"        {line}\n" for line in lines))["pages"][0]["commands"]


def test_else_belongs_to_the_if_of_its_column() -> None:
    outer, = _commands("if line_of_sight():", "    if True:", "        jump", "else:", "    idle")
    then, = outer["kargs"]["then"]
    assert then["kargs"]["then"] == [JUMP] and then["kargs"]["otherwise"] == []
    assert outer["kargs"]["otherwise"] == [IDLE]


def test_else_of_the_inner_if() -> None:
    outer, = _commands("if line_of_sight():", "    if True:", "        jump", "    else:", "        idle")
    then, = outer["kargs"]["then"]
    assert then["kargs"]["otherwise"] == [IDLE] and outer["kargs"]["otherwise"] == []


def test_comment_at_the_end_of_a_line() -> None:
    assert parse_command("wait 1.0  # note") == {"cmd": "wait", "kargs": {"duration": 1.0}}
    block, last = _commands("if distance_to_player(<200):  # close", "    jump  # hop", "idle # x")
    assert block["kargs"]["condition"]["params"] == {"operator": "<", "distance": 200}
    assert block["kargs"]["then"] == [JUMP] and last == IDLE
    text = "page:  # a\n    condition: True  # b\n    commands:  # c\n        idle\n"
    assert parse_ai_script(text)["pages"] == [{"condition": {"type": "True", "params": {}}, "commands": [IDLE]}]


def test_comments_between_the_parts_of_a_page() -> None:
    text = "page:\n    # one\n\n    condition: True\n    # two\n    commands:\n        idle\n"
    assert parse_ai_script(text)["pages"] == [{"condition": {"type": "True", "params": {}}, "commands": [IDLE]}]


@pytest.mark.parametrize("text, value", [("x==-5", -5), ("x == -1.5", -1.5), ("x, ==, -5", -5), ("x==2", 2)])
def test_negative_value_in_a_condition(text, value) -> None:
    assert parse_condition(f"variable({text})")["params"] == {"name": "x", "operator": "==", "value": value}


def test_scripts_of_the_project_mean_the_same() -> None:
    def read(name: str) -> dict:
        with open(f"assets/ai_scripts/{name}.ai", encoding="utf-8") as file:
            return parse_ai_script(file.read())

    patrol, trigger = read("patrol"), read("dialog_trigger")
    assert [c["cmd"] for c in patrol["pages"][0]["commands"]] == ["move_to", "wait", "move_to", "wait"]
    assert patrol["args"]["wait_time"] == {"type": "float", "default": "1.0",
                                           "doc": "Durée d'attente entre les déplacements"}
    outer, = trigger["pages"][0]["commands"]
    inner, = outer["kargs"]["then"]
    assert inner["kargs"]["then"] == [IDLE]
    assert [c["cmd"] for c in inner["kargs"]["otherwise"]] == ["set_variable", "dialog"]
    assert [c["cmd"] for c in outer["kargs"]["otherwise"]] == ["wait", "set_variable"]
