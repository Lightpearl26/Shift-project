# -*- coding: utf-8 -*-

"""
tests.test_reappear
___________________________________________________________________________________________________
Description:
    An entity that its script takes out of the level, and brings back.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import game_libs
from game_libs.cinematic.stage import move
from game_libs.header import ComponentTypes as C

from .helpers_scene import DT, FLOOR_Y, actor, entity, memory, open_prison, run, scene, until
from .test_entity_image import able
from .test_perils import begun_again, hands         # noqa: F401 (hands: fixture)
from .test_pulse import named, press, there
from .test_perils import shared, sora
from .test_signals import SAYS, say, when

pytestmark = pytest.mark.gpu
IDLE = when("True", "idle")
BACK = when("signal(ouvre)", "reappear", "set_variable revenu True")


def opened(script: str, kind: str = "Levier", **options):
    """A game with an entity e1 that has this script at 900, and e0 that sends « ouvre » far away."""
    able(kind)
    session = open_prison(entity(1400, FLOOR_Y, "e0", "says", "Levier"), entity(900, FLOOR_Y, "e1", "does", kind),
                          scripts={"says": SAYS, "does": script}, **options)
    run(session, 2 * DT)
    return session


def gone(session, id: str = "e1") -> bool:
    return session.level.find(id).eid in session.engine.absent


def put(session, id: str, x: float) -> None:
    move(session.level, session.level.find(id).eid, (x, FLOOR_Y))


def test_vanish_wait_and_reappear_in_one_situation(hands) -> None:
    session = opened(when("touches_player()", "vanish", "wait 3", "reappear", "wait 0.2", "set_variable fini True") + IDLE)
    put(session, "player", 900)
    run(session, 0.3)
    assert gone(session)
    put(session, "player", 700)
    run(session, 2.4)
    assert gone(session)
    run(session, 0.6)
    assert not gone(session)
    run(session, 0.3)                           # what follows is done too, though nobody touches it any more
    assert memory(session, "e1") == {"fini": True} and session.engine.vanished == {}


def test_a_more_urgent_situation_wins_once_back(hands) -> None:
    session = opened(when("variable(presse==True)", "set_variable vu True", "idle")
                     + when("touches_player()", "vanish", "wait 0.5", "reappear", "wait 5", "set_variable fini True") + IDLE)
    put(session, "player", 900)
    run(session, 0.2)
    memory(session, "e1")["presse"] = True
    put(session, "player", 700)
    run(session, 0.2)
    assert gone(session) and "vu" not in memory(session, "e1")
    run(session, 0.8)
    assert not gone(session) and memory(session, "e1")["vu"] is True


def test_a_signal_brings_it_back(hands) -> None:
    session = opened(when("variable(revenu==True)", "idle") + BACK + when("True", "vanish"))
    assert gone(session)
    run(session, 1)
    assert gone(session)
    say(session, 0)
    run(session, 0.2)
    assert not gone(session) and memory(session, "e1")["revenu"] is True


def test_a_signal_interrupts_what_it_was_finishing(hands) -> None:
    session = opened(when("touches_player()", "vanish", "wait 1", "set_variable fini True") + BACK + IDLE)
    put(session, "player", 900)
    run(session, 0.2)
    assert gone(session)
    put(session, "player", 700)
    say(session, 0)
    run(session, 0.2)
    assert not gone(session)
    run(session, 2)
    assert memory(session, "e1") == {"revenu": True}


def test_the_same_signal_does_not_start_it_again_while_gone(hands) -> None:
    session = opened(when("signal(ouvre)", "vanish", "wait 1", "reappear") + IDLE)
    say(session, 0)
    run(session, 0.6)
    assert gone(session)
    say(session, 0)
    run(session, 0.6)
    assert not gone(session)


def test_nothing_else_wakes_it(hands) -> None:
    session = opened(when("variable(go==True)", "set_variable vu True", "reappear") + when("True", "vanish", "wait 0.1"))
    run(session, 0.5)
    memory(session, "e1")["go"] = True
    run(session, 1)
    assert gone(session) and "vu" not in memory(session, "e1")
    assert session.engine.vanished == {session.level.find("e1").eid: False}


def test_it_waits_for_a_free_place(hands) -> None:
    session = opened(when("variable(fini==True)", "idle") + when("True", "vanish", "wait 0.3", "reappear", "set_variable fini True"),
                     "Caisse_fissuree")
    put(session, "player", 900)
    run(session, 1)
    assert gone(session) and memory(session, "e1") == {}
    put(session, "player", 700)
    run(session, 0.2)
    assert not gone(session) and memory(session, "e1") == {"fini": True}


def test_walking_while_gone_does_not_block(hands) -> None:
    session = opened(when("variable(fini==True)", "idle")
                     + when("True", "vanish", "move_right 100", "move_to 1200 500", "move_to player", "jump",
                            "initiate_jump", "reappear", "set_variable fini True"), "TestAI")
    run(session, 0.5)
    assert not gone(session) and memory(session, "e1").get("fini") is True
    assert session.engine.get_component(session.level.find("e1").eid, C.HITBOX).pos.x == pytest.approx(900, abs=1)
    door = opened(when("variable(fini==True)", "idle")
                  + when("True", "vanish", "slide True", "reappear", "set_variable fini True"), "Porte")
    run(door, 0.5)
    assert memory(door, "e1") == {"fini": True}
    assert door.engine.get_component(door.level.find("e1").eid, C.SLIDE).open is False


def test_what_the_impulse_broke_hears_nothing(hands) -> None:
    able("Caisse_fissuree")
    crate = named("Caisse_fissuree", 1000)
    crate["overrides"].setdefault("AI", {"name": "AIPageLogic", "args": {}})["script"] = "back"
    session = shared(entity(1400, FLOOR_Y, "e0", "says", "Levier"), crate, sora(900, FLOOR_Y),
                     scripts={"says": SAYS, "back": BACK + IDLE})
    run(session, 2 * DT)
    press(session)
    assert not there(session)
    say(session, 0)
    run(session, 0.3)
    assert not there(session) and session.engine.vanished == {}


def test_what_a_scene_hides_hears_nothing_and_what_it_shows_is_back(hands) -> None:
    hide = scene(actor("e1", {"t": 0, "visible": False}), length=0.5)
    session = opened(BACK + IDLE, start="s", scenes={"s": hide})
    until(session, lambda: session.cinematic is None)
    if gone(session):
        say(session, 0)
        run(session, 0.3)
        assert gone(session)
    show = scene(actor("e1", {"t": 0, "visible": True}), length=0.5)
    session = opened(when("True", "vanish", "wait 100"), start="s", scenes={"s": show})
    until(session, lambda: session.cinematic is not None)
    run(session, 0.2)
    assert not gone(session) and session.engine.vanished == {}


def test_a_scene_that_does_not_show_it_leaves_it_to_its_script(hands) -> None:
    """One the scene names without saying whether it is seen: it comes back when its script says so."""
    turn = scene(actor("e1", {"t": 0, "facing": -1}), length=2)
    session = opened(when("variable(fini==True)", "idle") + when("True", "vanish", "wait 0.5", "reappear", "set_variable fini True"),
                     start="s", scenes={"s": turn})
    run(session, 0.2)
    assert session.cinematic is not None and gone(session)
    run(session, 0.6)
    assert session.cinematic is not None and not gone(session)
    until(session, lambda: session.cinematic is None)
    assert not gone(session)


def test_a_key_is_still_picked_up_once(hands) -> None:
    session = open_prison(entity(900, FLOOR_Y, "cle", "templates/cle", "Cle"))
    put(session, "player", 900)
    run(session, 1)
    assert gone(session, "cle") and len(session.level.items) == 1
    run(session, 1)
    assert len(session.level.items) == 1


def test_starting_again_brings_it_back(hands) -> None:
    session = opened(when("touches_player()", "vanish") + IDLE)
    put(session, "player", 900)
    run(session, 0.3)
    assert gone(session) and session.engine.vanished
    session._fail()
    begun_again(session)
    assert not gone(session) and session.engine.vanished == {}


def test_reappear_when_it_is_there_does_nothing(hands) -> None:
    session = opened(when("True", "reappear", "set_variable fini True", "idle"))
    assert memory(session, "e1") == {"fini": True}


def test_a_countdown_goes_on_while_gone(hands) -> None:
    session = opened(when("variable(fini==True)", "idle")
                     + when("True", "vanish", "countdown 1", "reappear", "set_variable fini True"))
    run(session, 0.7)
    assert gone(session)
    run(session, 0.5)
    assert not gone(session) and session.engine.timers == {}
