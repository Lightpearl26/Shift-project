# -*- coding: utf-8 -*-

"""
tests.test_script_extras
___________________________________________________________________________________________________
Description:
    What scripts do besides: turning to the player, another speed, random numbers and the variables
    that all the entities of a level read.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import game_libs
from game_libs.cinematic.stage import move
from game_libs.header import ComponentTypes as C
from game_libs.navigation import service

from .helpers_scene import DT, FLOOR_Y, entity, memory, open_prison, run
from .test_entity_image import go, opened, steps
from .test_perils import begun_again, hands         # noqa: F401 (hands: fixture)
from .test_signals import when

pytestmark = pytest.mark.gpu


def test_it_turns_to_the_player(hands) -> None:
    session, one = opened("face_player", "face_player", kind="TestAI")
    side = session.engine.get_component(one.eid, C.XDIRECTION)
    assert side.value == -1
    move(session.level, session.level.player.eid, (1300, FLOOR_Y))
    go(session, 1)
    assert side.value == 1


def test_a_lever_that_should_turn_goes_on(hands) -> None:
    session, one = opened("face_player; set_pace 50; set_variable fini True", kind="Levier")
    assert memory(session, "e1")["fini"] is True and session.level.ai_errors == {}


@pytest.mark.parametrize("kind", ["TestAI", "Acolyte"])
def test_half_speed_then_full_speed_again(hands, kind) -> None:
    session, one = opened("set_pace 50", "set_pace 50", "set_pace 100", "set_pace 1000", "set_pace 1", kind=kind)
    walk, fly = (session.engine.get_component(one.eid, part) for part in (C.WALK, C.FLY))

    def speed() -> float:
        return walk.run_speed if walk else fly.speed

    slow = speed()
    go(session, 1)
    assert speed() == slow
    go(session, 2)
    full = speed()
    assert full == pytest.approx(2 * slow)
    go(session, 3)
    assert speed() == pytest.approx(3 * full)
    go(session, 4)
    assert speed() == pytest.approx(full / 10)


def test_random_numbers_reach_both_ends(hands) -> None:
    session = open_prison(entity(900, FLOOR_Y, "e1", "does", "Levier"),
                          scripts={"does": when("True", "set_random de 3 1", "set_variable tire True")})
    seen = set()
    for _ in range(200):
        run(session, 3 * DT)
        seen.add(memory(session, "e1")["de"])
    assert seen == {1, 2, 3}


def test_a_shared_variable_is_read_by_another(hands) -> None:
    reads = when("shared(cles, >=, 2)", "set_variable ouvert True", "idle") + when("True", "idle")
    session = open_prison(entity(900, FLOOR_Y, "e1", "does", "Levier"), entity(960, FLOOR_Y, "e2", "reads", "Levier"),
                          scripts={"does": steps("idle", "share cles 1", "share cles 2"), "reads": reads})
    for page, known in ((0, {}), (1, {}), (2, {"ouvert": True})):
        go(session, page)
        run(session, 0.1)
        assert memory(session, "e2") == known
    session._fail()
    begun_again(session)
    assert session.engine.shared == {} and memory(session, "e2") == {}


def test_no_graph_is_built_while_playing(hands, monkeypatch) -> None:
    built = []
    real = service.load_or_build

    def spy(tilemap, template, dt, folder):
        built.append(template.walk.run_speed)
        return real(tilemap, template, dt, folder)

    monkeypatch.setattr(service, "load_or_build", spy)
    session = open_prison(entity(900, FLOOR_Y, "e1", "does", "TestAI"),
                          scripts={"does": when("True", "set_pace 50", "move_right 48", "set_pace 100", "move_left 48")})
    ready = list(built)
    assert len(set(ready)) == 2 and max(ready) == pytest.approx(2 * min(ready))
    assert session.engine.get_component(session.level.find("e1").eid, C.WALK).run_speed == max(ready)
    run(session, 3)
    assert built == ready and session.level.ai_errors == {}
