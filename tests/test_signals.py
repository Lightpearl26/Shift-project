# -*- coding: utf-8 -*-

"""
tests.test_signals
___________________________________________________________________________________________________
Description:
    The signals between the entities of a level.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import game_libs
from game_libs.header import ComponentTypes as C

from .helpers_scene import DT, FLOOR_Y, actor, entity, memory, open_prison, run, scene, until
from .test_perils import begun_again, hands         # noqa: F401 (hands: fixture)

pytestmark = pytest.mark.gpu
SAYS = ("page:\n    condition: variable(go==True)\n    commands:\n        send_signal ouvre\n        set_variable go False\n\n"
        "page:\n    condition: True\n    commands:\n        idle\n")


def when(condition: str, *lines: str) -> str:
    return f"page:\n    condition: {condition}\n    commands:\n" + "".join(f"        {line}\n" for line in lines) + "\n"


HEARS = when("signal(ouvre)", "set_active True") + when("True", "idle")


def opened(*scripts: str, **options):
    """A game whose entities e0, e1… have these scripts."""
    names = {f"s{i}": text for i, text in enumerate(scripts)}
    session = open_prison(*(entity(900 + 60 * i, FLOOR_Y, f"e{i}", f"s{i}", "Levier") for i in range(len(scripts))),
                          scripts=names, **options)
    run(session, 2 * DT)
    return session


def on(session, rank: int) -> bool:
    return session.level.find(f"e{rank}").eid in session.engine.switched


def say(session, rank: int) -> None:
    memory(session, f"e{rank}")["go"] = True


def test_everybody_hears_at_the_same_tick(hands) -> None:
    session = opened(HEARS, SAYS, HEARS)
    say(session, 1)
    seen = []
    for _ in range(5):
        run(session, DT)
        seen.append((on(session, 0), on(session, 2)))
    assert seen[-1] == (True, True) and seen[0] == (False, False) and set(seen) == {(False, False), (True, True)}


def test_the_sender_does_not_hear_itself(hands) -> None:
    session = opened(when("signal(ouvre)", "set_active True") + SAYS)
    say(session, 0)
    run(session, 0.5)
    assert not on(session, 0) and memory(session, "e0")["go"] is False


def test_the_situation_goes_on_to_its_end(hands) -> None:
    session = opened(SAYS, when("signal(ouvre)", "wait 1.0", "set_active True") + when("True", "idle"))
    say(session, 0)
    run(session, 0.8)
    assert not on(session, 1)
    run(session, 0.5)
    assert on(session, 1) and session.level.signals.answering == {} and session.level.signals.heard == {}


def test_the_same_signal_does_not_start_it_again(hands) -> None:
    session = opened(SAYS, when("signal(ouvre)", "wait 1.0", "set_active True", "wait 5") + when("True", "idle"))
    say(session, 0)
    run(session, 0.6)
    say(session, 0)
    run(session, 0.6)
    assert on(session, 1)


def test_a_signal_after_the_last_action_starts_it_again(hands) -> None:
    session = opened(SAYS, when("signal(ouvre)", "set_active True") + when("True", "set_active False"))
    for _ in range(6):                          # whatever the tick it comes at
        for _ in range(3):
            say(session, 0)
            run(session, DT)
        until(session, lambda: on(session, 1), 0.5)
        run(session, 0.3)
        assert not on(session, 1)


def test_a_situation_above_loses_the_signal(hands) -> None:
    session = opened(SAYS, when("variable(busy==True)", "idle") + HEARS)
    memory(session, "e1")["busy"] = True
    say(session, 0)
    run(session, 0.3)
    memory(session, "e1")["busy"] = False
    run(session, 0.5)
    assert not on(session, 1)


def test_two_signals_at_once_the_highest_wins(hands) -> None:
    both = when("variable(go==True)", "if True:", "    send_signal b", "    send_signal a", "set_variable go False") \
        + when("True", "idle")
    session = opened(both, when("signal(a)", "wait 0.3", "set_variable a True") + when("signal(b)", "set_variable b True")
                     + when("True", "idle"))
    say(session, 0)
    run(session, 1)
    assert memory(session, "e1") == {"a": True}


def test_a_higher_signal_ends_the_situation_of_another(hands) -> None:
    two = when("variable(go==True)", "send_signal b", "wait 0.3", "send_signal a", "set_variable go False") \
        + when("True", "idle")
    session = opened(two, when("signal(a)", "set_variable a True") + when("signal(b)", "wait 1", "set_variable b True")
                     + when("True", "idle"))
    say(session, 0)
    run(session, 2)
    assert memory(session, "e1") == {"a": True}


def test_held_by_a_scene_it_hears_afterwards(hands) -> None:
    held = scene(actor("e1", {"t": 0, "pos": None}), length=1)
    session = opened(SAYS, HEARS, start="s", scenes={"s": held})
    say(session, 0)
    run(session, 0.5)
    assert session.cinematic is not None and not on(session, 1)
    until(session, lambda: session.cinematic is None)
    run(session, 0.2)
    assert on(session, 1)


def test_never_true_in_an_if(hands) -> None:
    session = opened(SAYS, when("True", "if signal(ouvre):", "    set_active True"))
    say(session, 0)
    run(session, 0.5)
    assert not on(session, 1) and session.level.signals.muted is False


def test_the_name_may_be_a_setting(hands) -> None:
    says = "args:\n    nom: signal  # Signal\n\n" + when("variable(go==True)", "send_signal $nom", "set_variable go False") \
        + when("True", "idle")
    hears = "args:\n    nom: signal  # Signal\n\n" + when("signal($nom)", "set_active True") + when("True", "idle")

    def one(x: float, id: str, script: str, name: str) -> dict:
        data = entity(x, FLOOR_Y, id, script, "Levier")
        data["overrides"]["AI"]["args"] = {"nom": name}
        return data

    session = open_prison(one(800, "e0", "says", "01"), one(860, "e1", "says", "b"), one(920, "e2", "hears", "01"),
                          one(980, "e3", "hears", "b"), scripts={"says": says, "hears": hears})
    run(session, 0.1)
    say(session, 0)
    run(session, 0.3)
    assert on(session, 2) and not on(session, 3)
    say(session, 1)
    run(session, 0.3)
    assert on(session, 3)


def test_starting_again_forgets_the_signals(hands) -> None:
    session = opened(SAYS, when("signal(ouvre)", "wait 100") + when("True", "idle"))
    say(session, 0)
    run(session, 0.3)
    assert session.level.signals.answering
    session._fail()
    begun_again(session)
    one = session.level.signals
    assert (one.sent, one.heard, one.answering) == ([], {}, {})


def test_who_is_gone_hears_nothing(hands) -> None:
    session = opened(SAYS, HEARS)
    session.engine.absent.add(session.level.find("e1").eid)
    say(session, 0)
    run(session, 0.3)
    session.engine.absent.clear()
    run(session, 0.3)
    assert not on(session, 1) and session.engine.get_component(session.level.find("e1").eid, C.AI) is not None
