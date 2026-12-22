# -*- coding: utf-8 -*-

"""
tests.test_perils
___________________________________________________________________________________________________
Description:
    Failing and starting again, Sora stunned, and the way out of a level.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pyaudiogame as pa
import pytest

# import game_libs
from game_libs import partner, perils
from game_libs.header import ComponentTypes as C
from game_libs.level_session import LevelSession
from game_libs.managers.audio import AudioManager
from game_libs.managers.cinematic import CinematicManager
from game_libs.managers.dialog import DialogManager
from game_libs.managers.event import KeyState
from game_libs.navigation import service

from .helpers_scene import (BARS, CAVE_HERO, DT, FLOOR_Y, Hands, entity, forget_prison, open_prison, pos, run, until,
                            write_cave, write_prison)

pytestmark = pytest.mark.gpu


@pytest.fixture
def hands(dm, monkeypatch, tmp_path):
    AudioManager.init(pa.AudioSession.offline())
    monkeypatch.setattr(service, "DEFAULT_FOLDER", str(tmp_path))
    yield Hands(monkeypatch)
    DialogManager.clear()
    CinematicManager.clear()
    forget_prison()
    AudioManager.shutdown()


def thing(kind: str, x: float, y: float, **overrides) -> dict:
    return {"name": kind, "overrides": {"Hitbox": {"x": x, "y": y}, **overrides}}


def spikes(x: float, side: str = "sol", y: float = FLOOR_Y) -> dict:
    return thing(f"Pics_{side}", x, y)


def way_out(x: float, level: str = "") -> dict:
    return thing("Sortie", x, FLOOR_Y - 24, Exit={"level": level})


def sora(x: float, y: float = FLOOR_Y - 200) -> dict:
    return entity(x, y, "sora", kind="Acolyte")


def begun_again(session: LevelSession) -> None:
    """Wait until the level starts again, and the black is gone."""
    before = session.serial
    until(session, lambda: session.serial > before and session.travel is None)


# ----- Failing ----- #
def test_spikes_start_the_level_again(hands) -> None:
    session = open_prison(spikes(900), entity(1300, FLOOR_Y, "e1"), hero=CAVE_HERO)
    hands.down = {"RIGHT"}
    until(session, lambda: session.travel is not None)
    assert 800 < pos(session, "player")[0] < 900
    hands.down = set()
    begun_again(session)
    assert pos(session, "player") == pytest.approx(CAVE_HERO, abs=2) and session.level.name == "Prison"


def test_what_did_it_is_seen_first_and_it_is_quick(hands) -> None:
    session = open_prison(spikes(CAVE_HERO[0]), hero=CAVE_HERO)
    run(session, DT)
    place = pos(session, "player")
    run(session, 0.25)
    assert session.travel.black == 0 and pos(session, "player") == place
    session = open_prison(spikes(900), hero=CAVE_HERO)
    session._fail()
    ticks = 0
    while session.travel is not None:
        run(session, DT)
        ticks += 1
    assert ticks * DT < 2


@pytest.mark.parametrize("side, dx, dy, hurt", [
    ("sol", 0, 0, True), ("sol", 0, -30, False), ("plafond", 0, 30, False), ("plafond", 0, 0, True),
    ("gauche", 30, 0, False), ("gauche", 0, 0, True), ("droite", -30, 0, False), ("droite", 0, 0, True),
    ("sol", 44, 0, False)])
def test_only_the_points_hurt(hands, side, dx, dy, hurt) -> None:
    session = open_prison(spikes(900, side), hero=(900 + dx, FLOOR_Y + dy))
    assert perils.hurt(session.level, session.level.player.eid) is hurt


def test_a_fall_out_of_the_map(hands) -> None:
    session = open_prison(hero=CAVE_HERO)
    run(session, DT)
    for row in session.level.tilemap.grid:
        row[:] = [-1] * len(row)
    begun_again(session)
    assert pos(session, "player") == pytest.approx(CAVE_HERO, abs=2) and session.level.tilemap.grid[-1][5] == 0


def test_a_block_covers_the_spikes(hands) -> None:
    session = open_prison(spikes(900), thing("pushable_block", 900, FLOOR_Y), hero=(900, FLOOR_Y - 60))
    run(session, 1)
    assert session.travel is None and pos(session, "player")[1] == pytest.approx(FLOOR_Y - 48, abs=2)


def test_everything_is_put_back(hands) -> None:
    session = open_prison(thing("pushable_block", 700, FLOOR_Y), spikes(840), hero=CAVE_HERO)
    hands.down = {"RIGHT"}
    until(session, lambda: session.travel is not None, 15)
    assert session.engine.get_component(session.level.entities[0].eid, C.HITBOX).pos.x > 730
    hands.down = set()
    begun_again(session)
    assert session.engine.get_component(session.level.entities[0].eid, C.HITBOX).pos.x == pytest.approx(700, abs=2)


# ----- After the scene of the start ----- #
def test_the_scene_of_the_start_is_not_seen_again(hands) -> None:
    session = open_prison(entity(1200, FLOOR_Y, "e1"), start="evasion")
    for _ in range(400):
        hands.down ^= {"ACTION"}
        run(session, DT)
        if session.cinematic is None:
            break
    hands.down = set()
    left = pos(session, "player"), pos(session, "e1"), session.bgm
    session.restart()
    begun_again(session)
    assert session.cinematic is None and session.bgm == left[2]
    assert all(session.level.tilemap.grid[y][x] == -1 for x, y, _ in BARS)
    assert pos(session, "player") == pytest.approx(left[0], abs=60)
    session.go_to("Prison")                     # another visit is another start
    until(session, lambda: session.cinematic is not None)


def test_starting_again_during_the_scene_of_the_start(hands) -> None:
    session = open_prison(entity(1200, FLOOR_Y, "e1"), start="evasion")
    run(session, 1)
    session.restart()
    before = session.serial
    until(session, lambda: session.serial > before)
    run(session, 2 * DT)
    assert session.cinematic is not None and session.cinematic.active
    assert session.level.tilemap.grid[10][8] != -1


def test_nothing_hurts_during_a_scene(hands) -> None:
    session = open_prison(spikes(144), entity(1200, FLOOR_Y, "e1"), start="evasion")
    run(session, 1)
    assert session.cinematic.active and session.travel is None


# ----- Sora ----- #
def shared(*entities: dict, **options) -> LevelSession:
    write_prison(*entities, **options)
    session = LevelSession("Prison", shared=True)
    session.load()
    session.enter()
    return session


def test_sora_is_stunned_then_comes_back(hands) -> None:
    session = shared(sora(1500, FLOOR_Y), spikes(1500), hero=CAVE_HERO)
    eid = partner.find(session.level).eid
    run(session, 2 * DT)
    state = session.engine.get_component(eid, C.STATE)
    session.partner_keys = {"UP": KeyState.HELD}
    run(session, 1.5)
    assert state.has_flag("FREEZED") and pos(session, "sora") == pytest.approx((1500, FLOOR_Y), abs=1)
    run(session, 0.6)
    assert not state.has_flag("FREEZED") and abs(pos(session, "sora")[0] - CAVE_HERO[0]) < 100
    y = pos(session, "sora")[1]
    run(session, 0.5)
    assert pos(session, "sora")[1] < y - 50 and session.travel is None


def test_sora_does_not_come_back_in_spikes(hands) -> None:
    session = shared(sora(1500, FLOOR_Y), spikes(1500), spikes(CAVE_HERO[0] - 56), hero=CAVE_HERO)
    run(session, 2.3)
    assert pos(session, "sora")[0] < 1000 and not perils.hurt(session.level, partner.find(session.level).eid)


def test_the_void_does_nothing_to_sora(hands) -> None:
    session = shared(sora(700), hero=CAVE_HERO)
    for y, row in enumerate(session.level.tilemap.grid):
        for x in range(20, len(row)):
            row[x] = -1
    session.partner_keys = {"RIGHT": KeyState.HELD, "DOWN": KeyState.HELD}
    run(session, 6)
    assert session.travel is None and not session.level.stunned


def test_a_scene_wakes_sora_up(hands) -> None:
    session = shared(sora(1500, FLOOR_Y), spikes(1500), entity(1200, FLOOR_Y, "e1"), hero=CAVE_HERO)
    run(session, 0.3)
    assert session.level.stunned > 0
    CinematicManager.request("evasion")
    run(session, 2 * DT)
    sprite = partner.find(session.level).eid
    assert session.cinematic is not None and not session.level.stunned
    assert not session.engine.get_component(sprite, C.STATE).has_flag("FREEZED")


def test_both_play_again_after_a_failure(hands) -> None:
    session = shared(sora(1200), spikes(2000), hero=CAVE_HERO)
    run(session, 0.2)
    session._fail()
    begun_again(session)
    x = pos(session, "sora")[0]
    session.partner_keys = {"RIGHT": KeyState.HELD}
    run(session, 0.5)
    assert partner.directed(session.level) is not None and pos(session, "sora")[0] > x + 50


def test_who_is_directed_alone_stays_so(hands) -> None:
    session = open_prison(sora(1200), hero=CAVE_HERO)
    session.swap()
    run(session, DT)
    session._fail()
    begun_again(session)
    assert session.level.watched == partner.find(session.level).eid


# ----- The way out ----- #
def test_the_way_out_leads_to_the_next_level(hands) -> None:
    session = open_prison(way_out(900, "Grotte"), hero=CAVE_HERO)
    write_cave()
    hands.down = {"RIGHT"}
    until(session, lambda: session.level.name == "Grotte")
    session.restart()
    begun_again(session)
    assert session.level.name == "Grotte" and not session.finished


def test_sora_does_not_open_the_way_out(hands) -> None:
    session = shared(sora(900, FLOOR_Y), way_out(900), hero=CAVE_HERO)
    run(session, 1)
    assert not session.finished


def test_the_last_way_out_ends_the_game(hands) -> None:
    session = open_prison(way_out(CAVE_HERO[0]), hero=CAVE_HERO)
    run(session, 2 * DT)
    assert session.finished
    session.load()
    assert not session.finished


def test_a_way_out_to_nowhere_is_said_once(hands) -> None:
    session = open_prison(way_out(CAVE_HERO[0], "Absent"), hero=CAVE_HERO)
    run(session, 1)
    assert session.failed == [("level", "Absent")] and session.travel is None and not session.finished


# ----- The level to try them ----- #
def test_the_trial_level_can_be_finished(hands) -> None:
    session = LevelSession("Mecaniques")
    session.load()
    session.enter()
    begun = session.serial
    for _ in range(int(40 / DT)):
        x = pos(session, "player")[0]
        hands.down = {"RIGHT", "JUMP"} if any(0 < edge * 48 - x < 100 for edge in (12, 20)) else {"RIGHT"}
        run(session, DT)
        if session.finished:
            break
    assert session.finished and session.serial == begun and session.failed == []


def test_the_trial_level_hurts_who_only_runs(hands) -> None:
    session = LevelSession("Mecaniques")
    session.load()
    session.enter()
    hands.down = {"RIGHT"}
    until(session, lambda: session.travel is not None)
    assert pos(session, "player")[0] < 14 * 48
