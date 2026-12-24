# -*- coding: utf-8 -*-

"""
tests.test_entity_properties
___________________________________________________________________________________________________
Description:
    What a script changes of its entity: whether the others go through it, whether it floats, and
    its states.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import game_libs
from game_libs import perils
from game_libs.cinematic.stage import move
from game_libs.ecs_core import pushes
from game_libs.geometry import Vector2
from game_libs.header import ComponentTypes as C
from game_libs.rendering import scenery

from .helpers_scene import DT, FLOOR_Y, HALF, entity, open_prison, pos, run
from .test_entity_image import able, go, opened, steps
from .test_labels import mirror
from .test_perils import hands, shared, sora        # noqa: F401 (hands: fixture)
from .test_pulse import named, press, there

pytestmark = pytest.mark.gpu
SOLID, GHOST = "set_property PHASABLE False", "set_property PHASABLE True"


def put(session, id: str, x: float, y: float = FLOOR_Y) -> None:
    move(session.level, session.level.find(id).eid, (x, y))


def solid(session, id: str = "e1") -> bool:
    return pushes.is_solid(session.engine, session.level.find(id).eid)


def test_kael_goes_through_then_not(hands) -> None:
    session, _ = opened(GHOST, SOLID, kind="Caisse_fissuree")
    assert not solid(session)
    put(session, "player", 800)
    hands.down = {"RIGHT"}
    run(session, 1)
    assert pos(session, "player")[0] > 960
    hands.down = set()
    go(session, 1)
    assert solid(session)
    put(session, "player", 800)
    hands.down = {"RIGHT"}
    run(session, 1)
    assert pos(session, "player")[0] <= 900 - 24 - HALF + 1


def test_solid_again_only_once_kael_is_out(hands) -> None:
    session, _ = opened(GHOST, SOLID + "; set_variable fait True", kind="Caisse_fissuree")
    put(session, "player", 900)
    go(session, 1, 1)
    state = session.engine.get_component(session.level.find("e1").eid, C.AI)._ai_state
    assert not solid(session) and "fait" not in state and pos(session, "player")[0] == pytest.approx(900, abs=1)
    put(session, "player", 700)
    run(session, 3 * DT)
    assert solid(session) and state["fait"] is True


def test_solid_again_waits_for_sora_and_for_a_block(hands) -> None:
    does = {"does": steps(GHOST, SOLID)}
    able("Caisse_fissuree")
    for other in (sora(900, FLOOR_Y), named("pushable_block", 900, id="sora")):
        session = shared(entity(900, FLOOR_Y, "e1", "does", "Caisse_fissuree"), other, scripts=does)
        go(session, 0)
        go(session, 1, 0.5)
        assert not solid(session)
        put(session, "sora", 1300)
        run(session, 3 * DT)
        assert solid(session)


def test_a_door_to_go_through_lets_sora_and_the_impulse_pass(hands) -> None:
    session = shared(entity(900, FLOOR_Y - 24, "e1", "does", "Porte"), sora(800, FLOOR_Y),
                     named("Caisse_fissuree", 1000), scripts={"does": steps("idle", GHOST)})
    go(session, 0)
    door = session.engine.get_component(session.level.find("e1").eid, C.HITBOX).rect
    assert perils.shut(session.level, door) and door.size in [one.size for one in scenery.bodies(session.level, 1.0)[0]]
    press(session)
    assert there(session)
    go(session, 1)
    assert not perils.shut(session.level, door)
    assert door.size not in [one.size for one in scenery.bodies(session.level, 1.0)[0]]
    assert door.size not in [one.size for one in scenery.bodies(mirror(session), 1.0)[0]]       # on the other computer too
    session.level.recharge.clear()
    press(session)
    assert not there(session)


def test_a_door_to_go_through_crushes_nobody(hands) -> None:
    session, one = opened(GHOST + "; slide True", "slide False", kind="Porte")
    run(session, 1)
    put(session, "player", 900)
    run(session, 0.2)
    go(session, 1, 1)
    assert session.level.crushed == set() and session.travel is None and pos(session, "player")[0] == pytest.approx(900, abs=1)
    assert session.engine.get_component(one.eid, C.HITBOX).rect.h == 96


def test_floating_neither_falls_nor_slows_down(hands) -> None:
    session = open_prison(entity(900, 500, "e1", "does", "TestAI"),
                          scripts={"does": steps("set_property FLOATING True", "set_property FLOATING False")})
    go(session, 0)
    speed = session.engine.get_component(session.level.find("e1").eid, C.VELOCITY)
    speed.value, high = Vector2(100, 0), pos(session, "e1")[1]
    run(session, 1)
    assert pos(session, "e1")[1] == high and speed.x == pytest.approx(100)
    go(session, 1, 1)
    assert pos(session, "e1")[1] > high


def test_it_knows_its_properties(hands) -> None:
    script = ("page:\n    condition: and(has_property(PHASABLE), not(has_property(FLOATING)))\n    commands:\n"
              "        set_variable su True\n\npage:\n    condition: True\n    commands:\n        idle\n")
    session = open_prison(entity(900, FLOOR_Y, "e1", "does", "Levier"), scripts={"does": script})
    run(session, 0.3)
    assert session.engine.get_component(session.level.find("e1").eid, C.AI)._ai_state["su"] is True


def test_an_old_script_with_hurted_still_runs(hands) -> None:
    session, one = opened("change_state HURTED add", kind="TestAI")
    assert session.level.ai_errors == {} and session.engine.get_component(one.eid, C.STATE).has_flag("HURTED")
