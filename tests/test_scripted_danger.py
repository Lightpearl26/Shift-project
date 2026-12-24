# -*- coding: utf-8 -*-

"""
tests.test_scripted_danger
___________________________________________________________________________________________________
Description:
    An entity that its script makes dangerous, or harmless.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import game_libs
from game_libs.cinematic.stage import move
from game_libs.header import ComponentTypes as C

from .helpers_scene import DT, FLOOR_Y, entity, run
from .test_entity_image import able, go, opened, steps
from .test_perils import begun_again, hands, shared, sora       # noqa: F401 (hands: fixture)

pytestmark = pytest.mark.gpu


def put(session, id: str, x: float, y: float = FLOOR_Y) -> None:
    move(session.level, session.level.find(id).eid, (x, y))


def failed(session) -> bool:
    return session.travel is not None


def test_dangerous_then_harmless(hands) -> None:
    session, _ = opened("idle", "set_danger True", "set_danger False", kind="Levier")
    put(session, "player", 900)
    run(session, 0.2)
    assert not failed(session)
    go(session, 1)
    assert failed(session)
    begun_again(session)
    go(session, 1)
    go(session, 2)
    put(session, "player", 900)
    run(session, 0.3)
    assert not failed(session)


def test_a_solid_danger_hurts_from_above_and_from_its_side(hands) -> None:
    for place in ((900, FLOOR_Y - 60), (900 - 24 - 60, FLOOR_Y)):
        session, _ = opened("set_danger True", kind="Caisse_fissuree")
        put(session, "player", *place)
        hands.down = {"RIGHT"} if place[1] == FLOOR_Y else set()
        run(session, 0.05)
        assert not failed(session)
        run(session, 0.5)
        hands.down = set()
        assert failed(session)


def test_spikes_keep_their_edges(hands) -> None:
    able("Pics_sol")
    session, one = opened("set_danger False", "set_danger True", kind="Pics_sol")
    assert not session.engine.has_component(one.eid, C.DANGER)
    go(session, 1)
    danger = session.engine.get_component(one.eid, C.DANGER)
    assert (danger.left, danger.top, danger.right, danger.bottom) == (6, 30, 6, 6)


def test_a_hidden_danger_is_seen_when_it_hurts(hands) -> None:
    session, one = opened("set_danger True; set_hidden True", kind="Levier")
    assert one.eid in session.engine.hidden
    put(session, "player", 900)
    run(session, 2 * DT)
    assert failed(session) and one.eid not in session.engine.hidden


def test_sora_is_stunned_by_it(hands) -> None:
    session = shared(entity(900, FLOOR_Y, "e1", "does", "Levier"), sora(1300), scripts={"does": steps("set_danger True")})
    go(session, 0)
    put(session, "sora", 900)
    run(session, 2 * DT)
    assert session.level.stunned > 0 and not failed(session)


def test_solid_spikes_hurt_on_every_side(hands) -> None:
    for place in ((900, FLOOR_Y - 60), (900 - 24 - 60, FLOOR_Y)):
        able("Pics_sol")
        session, _ = opened("set_property PHASABLE False", kind="Pics_sol")
        put(session, "player", *place)
        hands.down = {"RIGHT"} if place[1] == FLOOR_Y else set()
        run(session, 0.6)
        hands.down = set()
        assert failed(session), place
