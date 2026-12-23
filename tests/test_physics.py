# -*- coding: utf-8 -*-

"""
tests.test_physics
___________________________________________________________________________________________________
Description:
    The pure physics step replays the ECS physics systems exactly, tick by tick.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import game_libs
from game_libs.ecs_core import physics
from game_libs.ecs_core.engine import Engine
from game_libs.header import ComponentTypes as C
from game_libs.managers.event import KeyState
from tests.helpers_ecs import TILE, FLOOR, _level, _body

DT = 1.0 / 20.0


@pytest.fixture(autouse=True)
def mute(monkeypatch):
    monkeypatch.setattr(physics.AudioManager, "play_se", classmethod(lambda cls, *a, **kw: None))


def test_key_states_pressed_then_held() -> None:
    assert physics.key_states(frozenset(), frozenset({"JUMP"})) == {"JUMP": KeyState.PRESSED}
    assert physics.key_states(frozenset({"JUMP"}), frozenset({"JUMP"})) == {"JUMP": KeyState.HELD}
    assert physics.key_states(frozenset({"JUMP"}), frozenset()) == {}


@pytest.mark.parametrize("dt", [DT, 1.0 / 60.0])
def test_step_matches_engine_tick_by_tick(dt) -> None:
    engine = Engine()
    level = _level(engine, FLOOR, player_pos=(900, 100))
    eid = _body(engine, 200, 8 * TILE - 24, controlled=True)
    engine.get_component(eid, C.STATE).add_flag("ON_GROUND")
    shadow = physics.Body.from_engine(engine, eid)
    held = [frozenset({"RIGHT"})] * 5 + [frozenset({"RIGHT", "JUMP"})] * 4 + [frozenset()] * 30
    prev = frozenset()
    for cur in held:
        keys = physics.key_states(prev, cur)
        prev = cur
        engine.get_component(eid, C.CONTROLLED).key_state = dict(keys)
        engine.update(level, dt)
        physics.step(shadow, keys, level.tilemap, dt)
        live = engine.get_component(eid, C.HITBOX).pos
        assert (shadow.hitbox.pos.x, shadow.hitbox.pos.y) == pytest.approx((live.x, live.y))
        assert shadow.state.flags == engine.get_component(eid, C.STATE).flags


def test_body_view_shares_components_and_copy_does_not() -> None:
    engine = Engine()
    eid = _body(engine, 10, 10)
    view = physics.Body.view(engine, eid)
    copy = physics.Body.from_engine(engine, eid)
    engine.get_component(eid, C.HITBOX).pos.x = 99
    assert view.hitbox.pos.x == 99 and copy.hitbox.pos.x == 10


def test_free_steps_matches_moving_pixel_by_pixel() -> None:
    import random
    from game_libs.geometry import Rect
    from tests.helpers_ecs import _tilemap
    random.seed(7)
    rows = ["".join(random.choice("#....") for _ in range(20)) for _ in range(12)]
    tilemap = _tilemap(rows)

    def brute(rect, axis, sign, n):
        r = rect.copy()
        for k in range(n):
            if axis == "x":
                r.x += sign
            else:
                r.y += sign
            if tilemap.colliderect(r):
                return k
        return n

    for _ in range(20000):
        rect = Rect(random.randint(-60, 20 * 48 + 60), random.randint(-60, 12 * 48 + 60),
                    random.choice([1, 47, 48, 50]), random.choice([1, 48, 60]))
        axis, sign, n = random.choice("xy"), random.choice((-1, 1)), random.randint(0, 120)
        assert tilemap.free_steps(rect, axis, sign, n) == brute(rect, axis, sign, n), (rect, axis, sign, n)
