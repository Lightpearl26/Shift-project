# -*- coding: utf-8 -*-

"""
tests.test_teleport
___________________________________________________________________________________________________
Description:
    The command teleport of the scripts: a place of the level, or another level.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import game_libs
from game_libs import partner
from game_libs.header import ComponentTypes as C
from game_libs.rendering.entity_renderer import EntityRenderer

from .helpers_scene import CAVE_HERO, DT, FLOOR_Y, entity, open_prison, pos, run, until, write_cave
from .test_perils import begun_again, hands, shared, sora       # noqa: F401 (hands: fixture)

pytestmark = pytest.mark.gpu
FAR_X = 2400


def sends(command: str) -> dict:
    """The script of an entity that does this once."""
    return {"envoi": "page:\n    condition: not(variable(fait==True))\n    commands:\n        if True:\n"
                     f"            {command}\n            set_variable fait True\n"}


def game(command: str, *others: dict, make=open_prison, **more):
    return make(entity(1200, FLOOR_Y, "e1", "envoi"), *others, hero=CAVE_HERO, scripts=sends(command), **more)


def error(session, id: str = "e1") -> str:
    return session.level.ai_errors.get(session.level.find(id).eid, "")


def test_the_hero_is_there_at_once(hands) -> None:
    session = game(f"teleport player here {FAR_X} {FLOOR_Y}")
    run(session, DT)
    assert pos(session, "player") == pytest.approx((FAR_X, FLOOR_Y), abs=2) and session.travel is None
    left = session.level.camera.pos.x - 960
    assert left <= FAR_X <= left + 1920
    assert EntityRenderer._last_pos.get(session.level.player.eid) is None       # nothing is drawn on the way


def test_an_entity_sends_itself(hands) -> None:
    session = game(f"teleport me here {FAR_X} {FLOOR_Y}")
    run(session, 0.1)
    assert pos(session, "e1")[0] == pytest.approx(FAR_X, abs=2) and pos(session, "player")[0] == CAVE_HERO[0]


def test_sora_comes_with_the_hero(hands) -> None:
    session = game(f"teleport player here {FAR_X} {FLOOR_Y}", sora(700), make=shared)
    run(session, DT)
    assert abs(pos(session, "sora")[0] - FAR_X) < 100


def test_a_place_in_a_wall_is_the_nearest_free_one(hands) -> None:
    session = game(f"teleport player here {FAR_X} {FLOOR_Y + 60}")
    run(session, 0.3)
    assert pos(session, "player") == pytest.approx((FAR_X, FLOOR_Y), abs=9) and not error(session)


def test_without_any_room_nothing_moves(hands) -> None:
    session = game("teleport player here 90000 90000")
    run(session, 0.1)
    assert "no room" in error(session) and pos(session, "player") == pytest.approx(CAVE_HERO, abs=2)


@pytest.mark.parametrize("command", ["teleport me Grotte 600 900", "teleport lui here 600 900", "teleport player here ici la",
                                     "teleport player here"])
def test_what_means_nothing_stops_the_script(hands, command) -> None:
    write_cave()
    session = game(command)
    run(session, 0.2)
    assert error(session) and session.travel is None


@pytest.mark.parametrize("where, place", [(f"2000 {FLOOR_Y}", (2000, FLOOR_Y)), ("start", CAVE_HERO)])
def test_another_level(hands, where, place) -> None:
    write_cave()
    session = game(f"teleport player Grotte {where}", sora(700), make=shared)
    until(session, lambda: session.level.name == "Grotte" and session.travel is None)
    assert pos(session, "player") == pytest.approx(place, abs=2) and session.level_name == "Grotte"
    assert partner.directed(session.level) is not None
    assert abs(session.engine.get_component(partner.find(session.level).eid, C.HITBOX).pos.x - place[0]) < 100
    session._fail()                                     # it starts again from where they came
    begun_again(session)
    assert pos(session, "player") == pytest.approx(place, abs=2)


@pytest.mark.parametrize("where, seen", [(f"2000 {FLOOR_Y}", False), ("start", True)])
def test_the_scene_of_the_start_is_for_the_start(hands, where, seen) -> None:
    write_cave(start="arrivee", scenes={"arrivee": {"level": "Grotte", "passages": [
        {"name": "Debut", "length": 1, "tracks": []}]}})
    session = game(f"teleport player Grotte {where}")
    until(session, lambda: session.level.name == "Grotte")
    run(session, 0.1)
    assert (session.cinematic is not None) is seen


def test_an_unknown_level(hands) -> None:
    session = game(f"teleport player Nulle_part 600 {FLOOR_Y}")
    run(session, 0.5)
    assert session.failed == [("level", "Nulle_part")] and session.level.name == "Prison"


def test_not_in_the_middle_of_a_scene(hands) -> None:
    write_cave()
    session = game("wait 0.2", start="evasion")
    until(session, lambda: session.cinematic is not None and session.cinematic.active)
    session.level.sent = "Grotte", None
    run(session, 0.3)
    assert session.level.name == "Prison" and session.travel is None
