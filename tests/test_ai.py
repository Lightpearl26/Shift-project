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
from types import SimpleNamespace
import textwrap
import pytest

# import game_libs
from game_libs import config
from game_libs.ecs_core.engine import Engine
from game_libs.ecs_core.ai import runtime
from game_libs.ecs_core.ai.components import AIPageLogic, decode_ai_script, parse_condition, AICondition
from game_libs.header import ComponentTypes as C
from game_libs.level.tilemap import TileData, TilesetData, TilemapData

DT = 1.0 / 60.0
TILE = 48


def _tilemap(rows: list[str]) -> TilemapData:
    """Build a tilemap from text rows: '#' is a solid tile, '.' is empty."""
    tileset = TilesetData("test", [TileData(graphics=(), hitbox=1)], TILE)
    grid = [[0 if c == "#" else -1 for c in row] for row in rows]
    return TilemapData("test", len(rows[0]), len(rows), tileset, "", "", grid, [])


EMPTY = ["." * 20] * 10
FLOOR = ["." * 20] * 8 + ["#" * 20] + ["." * 20]


def _level(engine: Engine, rows: list[str] = EMPTY, player_pos=(900, 100)) -> SimpleNamespace:
    player = _body(engine, *player_pos)
    return SimpleNamespace(
        player=SimpleNamespace(eid=player),
        tilemap=_tilemap(rows),
        systems=list(config.SYSTEM_PRIORITY),
    )


def _body(engine: Engine, x: float, y: float) -> int:
    eid = engine.new_entity()
    for ctype, overrides in (
        (C.HITBOX, {"x": x, "y": y, "width": 48, "height": 48}),
        (C.VELOCITY, {}), (C.XDIRECTION, {"value": 1}), (C.WALK, {}), (C.STATE, {}),
        (C.PROPERTIES, {}), (C.JUMP, {}), (C.NEXTPOSITION, {"x": x, "y": y}),
        (C.MAPCOLLISION, {}), (C.MASS, {"value": 100}),
    ):
        engine.add_component(eid, ctype, overrides)
    return eid


def _ai(engine: Engine, x: float, y: float, script: str, **args) -> int:
    eid = _body(engine, x, y)
    engine.add_component(eid, C.AI, {})
    engine.get_component(eid, C.AI).logic = AIPageLogic(decode_ai_script(textwrap.dedent(script), **args))
    return eid


def _tick(engine: Engine, level, eid: int, n: int = 1) -> None:
    ai = engine.get_component(eid, C.AI)
    for _ in range(n):
        ai.logic(eid, engine, level, DT, ai.runtime)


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


def test_move_right_is_relative_to_the_entity() -> None:
    engine = Engine()
    level = _level(engine, player_pos=(900, 100))
    eid = _ai(engine, 100, 100, """
        page:
            condition: True
            commands:
                move_right
                set_variable arrived True
                wait 100
    """)
    hitbox = engine.get_component(eid, C.HITBOX)
    vel = engine.get_component(eid, C.VELOCITY)
    for _ in range(600):
        _tick(engine, level, eid)
        hitbox.pos = hitbox.pos + vel.value * DT
        if engine.get_component(eid, C.AI)._ai_state.get("arrived"):
            break
    assert engine.get_component(eid, C.AI)._ai_state.get("arrived")
    assert hitbox.pos.x == pytest.approx(148, abs=2)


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


def test_jump_command_waits_for_the_landing(sounds) -> None:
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
    hitbox = engine.get_component(eid, C.HITBOX)
    start_y, top_y = hitbox.pos.y, hitbox.pos.y
    for _ in range(600):
        engine.update(level, DT)
        top_y = min(top_y, hitbox.pos.y)
        if engine.get_component(eid, C.AI)._ai_state.get("landed"):
            break
    assert start_y - top_y > 20
    assert hitbox.pos.y == pytest.approx(start_y, abs=1)
