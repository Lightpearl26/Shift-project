# -*- coding: utf-8 -*-

"""
tests.test_level_travel
___________________________________________________________________________________________________
Description:
    From a level to another: for good, or for the time of a scene, with the level left waiting.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pyaudiogame as pa
import pytest

# import game_libs
from game_libs.assets_registry import AssetsRegistry
from game_libs.level_travel import Travel
from game_libs.managers.audio import AudioManager
from game_libs.managers.cinematic import CinematicManager
from game_libs.managers.dialog import DialogManager
from game_libs.navigation import service

from .helpers_scene import (COMPANION, DT, FLOOR_Y, HERO, Hands, actor, entity, forget_prison, hold, memory,
                            open_prison, passage, pos, run, scene, until, write_cave)

pytestmark = pytest.mark.gpu
IDLE = entity(*COMPANION, "e1", None)
TELLS = ("page:\n    condition: True\n    commands:\n        cinematic souvenir\n        set_variable vu True\n"
         "        wait 60\n")
FLASH = scene({"kind": "sound", "keys": [{"t": 0, "bgm": "run"}]}, actor("player", {"t": 0, "pos": [900, FLOOR_Y]}),
              level="Grotte", length=1)
BROKEN = {"size": "?"}


@pytest.fixture(scope="module")
def cache(tmp_path_factory):
    return str(tmp_path_factory.mktemp("navigation"))


@pytest.fixture(autouse=True)
def setup(dm, monkeypatch, cache):
    AudioManager.init(pa.AudioSession.offline())
    monkeypatch.setattr(service, "DEFAULT_FOLDER", cache)
    yield
    DialogManager.clear()
    CinematicManager.clear()
    forget_prison()
    AudioManager.shutdown()


@pytest.fixture
def hands(monkeypatch) -> Hands:
    return Hands(monkeypatch)


def leads(level: str = "Grotte", *tracks: dict, length: float = 1) -> dict:
    """A scene of the prison leading to a level."""
    return scene(passages=[passage("A", *tracks, length=length, next={"level": level})])


def flashback(**options):
    """The prison, where e1 tells the scene « souvenir », that happens in the cave."""
    write_cave(entity(*COMPANION, "c1", None))
    scenes = {"souvenir": FLASH, **options.pop("scenes", {})}
    return open_prison(entity(*COMPANION, "e1", "tells"), scripts={"tells": TELLS}, scenes=scenes, **options)


def the_hero_moves(session, hands: Hands) -> bool:
    x, _ = pos(session, "player")
    hands.down = {"RIGHT"}
    run(session, 0.5)
    hands.down = set()
    return pos(session, "player")[0] > x


# ----- The black ----- #
def test_the_black_is_seen_before_the_game_stops() -> None:
    gone = []
    travel = Travel(lambda: gone.append(travel.black))
    for _ in range(10):
        travel.tick(0.05)
    assert travel.black == pytest.approx(1) and travel.waiting and not gone
    travel.tick(0.05)
    assert gone == [1] and not travel.waiting and not travel.done
    for _ in range(10):
        travel.tick(0.05)
    assert travel.done and travel.black == 0


# ----- To another level ----- #
def test_a_scene_leads_to_a_level(hands) -> None:
    write_cave(entity(*COMPANION, "c1", None))
    session = open_prison(IDLE, start="s", scenes={"s": leads()})
    until(session, lambda: session.level.name == "Grotte")
    assert session.travel.black == 1 and session.bgm == "cave" and session.cinematic is None
    assert session.main is session.level
    until(session, lambda: session.travel is None)
    assert the_hero_moves(session, hands)


def test_the_new_level_plays_its_own_start() -> None:
    write_cave(start="arrivee")
    session = open_prison(IDLE, start="s", scenes={"s": leads(), "arrivee": scene(level="Grotte")})
    until(session, lambda: session.level.name == "Grotte")
    run(session, 0.2)
    assert session.cinematic.name == "arrivee"


def test_skipping_leads_there_too(hands) -> None:
    write_cave()
    session = open_prison(IDLE, start="s", scenes={"s": leads(length=60)})
    run(session, 0.1)
    hold(session, hands, 1.6)
    until(session, lambda: session.level.name == "Grotte", 2)


def test_already_dark_there_is_no_second_fade() -> None:
    write_cave()
    session = open_prison(IDLE, start="s", scenes={
        "s": leads("Grotte", {"kind": "screen", "keys": [{"t": 1, "black": 1}]})})
    until(session, lambda: session.travel is not None)
    assert session.travel.black == 1


@pytest.mark.parametrize("damage", ["missing", "unreadable"])
def test_a_level_that_cannot_be_loaded(damage, hands) -> None:
    if damage == "unreadable":
        write_cave()
        AssetsRegistry.set_memory("tilemap", "Grotte", BROKEN)
    session = open_prison(IDLE, start="s", scenes={"s": leads()})
    run(session, 4)
    assert session.level.name == "Prison" and session.travel is None and session.cinematic is None
    assert not session.level.camera_held and session.bgm == "calm"
    assert the_hero_moves(session, hands)


def test_the_time_spent_loading_is_not_played() -> None:
    write_cave(start="arrivee")
    session = open_prison(IDLE, start="s", scenes={"s": leads(), "arrivee": scene(level="Grotte")})
    until(session, lambda: session.level.name == "Grotte")
    session.update(3.0)                                 # what the clock says after a long loading
    assert session.travel.black == 1 and session.cinematic is None


# ----- A scene somewhere else ----- #
def test_there_and_back(hands) -> None:
    session = flashback()
    run(session, 0.1)
    prison, engine, hero = session.level, session.engine, pos(session, "player")
    until(session, lambda: session.level.name == "Grotte")
    assert session.main is prison and session.bgm == "cave"
    run(session, 0.3)
    assert pos(session, "player") == (900, FLOOR_Y) and session.bgm == "run"
    until(session, lambda: session.level is prison)
    assert session.engine is engine and pos(session, "player") == hero and session.bgm == "calm"
    until(session, lambda: session.travel is None)
    assert memory(session, "e1") == {"vu": True} and session.cinematic is None
    assert the_hero_moves(session, hands)


def test_time_stands_still_in_the_level_left() -> None:
    """A companion on its way is found where it was."""
    write_cave()
    walks = "page:\n    condition: True\n    commands:\n        move_left 600\n"
    session = open_prison(entity(*COMPANION, "e1", "tells"), entity(1900, FLOOR_Y, "e2", "walks"),
                          scripts={"tells": TELLS, "walks": walks}, scenes={"souvenir": FLASH})
    until(session, lambda: session.travel is not None)
    place = pos(session, "e2")
    until(session, lambda: session.level.name == "Grotte")
    until(session, lambda: session.level.name == "Prison")
    assert pos(session, "e2") == place
    run(session, 1)
    assert pos(session, "e2")[0] < place[0]


def test_a_level_may_start_with_a_flashback() -> None:
    session = flashback(start="souvenir")
    run(session, DT)
    assert session.travel.black == 1


def test_what_the_set_asks_for_is_forgotten() -> None:
    noisy = "page:\n    condition: True\n    commands:\n        dialog evasion\n        cinematic evasion\n"
    write_cave(entity(*COMPANION, "c1", "noisy"), entity(*COMPANION, "c2", "asks"))
    session = open_prison(entity(*COMPANION, "e1", "tells"), scenes={"souvenir": FLASH}, scripts={
        "tells": TELLS, "noisy": noisy, "asks": "page:\n    condition: True\n    commands:\n        cinematic evasion\n"})
    until(session, lambda: session.level.name == "Grotte")
    until(session, lambda: session.level.name == "Prison")
    run(session, 1)
    assert session.cinematic is None and session._dialog_name is None and memory(session, "e1") == {"vu": True}


def test_what_waited_is_still_there() -> None:
    """Another script had asked for a scene before the flashback: it is played after."""
    write_cave()
    asks = "page:\n    condition: True\n    commands:\n        cinematic apres\n        wait 60\n"
    session = open_prison(entity(*COMPANION, "e1", "tells"), entity(1500, FLOOR_Y, "e2", "asks"),
                          scripts={"tells": TELLS, "asks": asks}, scenes={"souvenir": FLASH, "apres": scene()})
    until(session, lambda: session.level.name == "Grotte")
    until(session, lambda: session.cinematic is not None and session.cinematic.name == "apres")
    assert session.level.name == "Prison"


def test_scenes_in_several_sets(hands) -> None:
    """Prison, cave, prison: the last one plays in the level left, then gives the hand back."""
    zoomed = {"kind": "camera", "keys": [{"t": 0, "pos": [1500, 700], "zoom": 2}]}
    hidden = actor("player", {"t": 0, "visible": False})
    session = flashback(start="depart", scenes={
        "depart": scene(passages=[passage("A", zoomed, hidden, length=0.5, next={"cinematic": "souvenir"})]),
        "souvenir": scene(level="Grotte", passages=[passage("A", length=0.5, next={"cinematic": "retour"})]),
        "retour": scene(length=0.5)})
    seen = {}                                           # in the order they are met
    for _ in range(160):
        run(session, DT)
        if session.cinematic is not None:
            seen[session.level.name, session.cinematic.name] = True
    assert list(seen) == [("Prison", "depart"), ("Grotte", "souvenir"), ("Prison", "retour")]
    assert session.cinematic is None and session.travel is None and session.main is session.level
    assert not session.level.camera_held and session.level.camera.zoom == 1 and not session.engine.absent
    assert abs(session.level.camera.pos.x - 960) < 1 and the_hero_moves(session, hands)


def test_skipping_a_flashback(hands) -> None:
    long = {**FLASH, "passages": [{**FLASH["passages"][0], "length": 60}]}
    session = flashback(scenes={"souvenir": long})
    until(session, lambda: session.level.name == "Grotte")
    run(session, 0.2)
    hold(session, hands, 1.6)
    until(session, lambda: session.level.name == "Prison" and session.travel is None, 3)
    assert memory(session, "e1") == {"vu": True}


@pytest.mark.parametrize("start", ["", "souvenir"])
@pytest.mark.parametrize("damage", ["level", "scene"])
def test_a_flashback_that_cannot_be_played(damage, start, hands) -> None:
    bad = scene(actor("nobody", {"t": 0, "pos": None}), level="Grotte")
    session = flashback(start=start, scenes={"souvenir": bad} if damage == "scene" else {})
    if damage == "level":
        AssetsRegistry.set_memory("tilemap", "Grotte", BROKEN)
    run(session, 4)
    assert session.level.name == "Prison" and session.travel is None and session.bgm == "calm"
    assert memory(session, "e1") == {"vu": True} and the_hero_moves(session, hands)


def test_a_flashback_may_lead_to_a_level(hands) -> None:
    away = scene(level="Grotte", passages=[passage("A", length=0.5, next={"level": "Grotte"})])
    session = flashback(scenes={"souvenir": away})
    until(session, lambda: session.level.name == "Grotte" and session.main is session.level)
    until(session, lambda: session.travel is None)
    assert session.cinematic is None and the_hero_moves(session, hands)


def test_a_flashback_leading_nowhere_comes_back() -> None:
    away = scene(level="Grotte", passages=[passage("A", length=0.5, next={"level": "Nulle part"})])
    session = flashback(scenes={"souvenir": away})
    until(session, lambda: session.level.name == "Grotte")
    until(session, lambda: session.level.name == "Prison" and session.travel is None)
    assert memory(session, "e1") == {"vu": True}


def test_no_travel_without_scenes() -> None:
    session = flashback()
    session.scenes = False
    run(session, 1)
    assert session.travel is None and memory(session, "e1") == {"vu": True}


def test_starting_again_during_a_flashback() -> None:
    session = flashback()
    until(session, lambda: session.level.name == "Grotte")
    session.load()
    assert session.level.name == "Prison" and session.travel is None and session.main is session.level
    run(session, 0.2)
    assert session.travel is not None                   # it is told again


def test_a_scene_leading_to_a_flashback_that_fails(hands) -> None:
    """What the first scene held is given back: the hero it had hidden, the camera it had moved."""
    hidden = actor("player", {"t": 0, "visible": False})
    zoomed = {"kind": "camera", "keys": [{"t": 0, "pos": [1500, 700], "zoom": 2}]}
    session = flashback(start="depart", scenes={
        "depart": scene(passages=[passage("A", zoomed, hidden, length=0.5, next={"cinematic": "souvenir"})])})
    AssetsRegistry.set_memory("tilemap", "Grotte", BROKEN)
    run(session, 4)
    assert not session.engine.absent and not session.level.camera_held and session.level.camera.zoom == 1
    assert session.cinematic is None and the_hero_moves(session, hands)


# ----- What is seen while the black falls ----- #
HIDDEN = actor("player", {"t": 0, "visible": False})


def hidden_until_black(session, level: str) -> None:
    """The hero that the scene of a level has hidden is not seen before the screen is black."""
    until(session, lambda: session.level.name == level and session.cinematic is not None)
    if session.travel is not None:
        assert session.travel.black == 1
    run(session, 2 * DT)
    hero, engine = session.level.player.eid, session.engine
    while session.engine is engine:
        assert hero in engine.absent and session.cinematic is not None
        run(session, DT)


def test_a_hidden_hero_stays_so_until_the_black_of_the_way_back(hands) -> None:
    session = flashback(scenes={"souvenir": scene(HIDDEN, level="Grotte", length=0.5)})
    hidden_until_black(session, "Grotte")
    until(session, lambda: session.travel is None)
    assert not session.engine.absent and the_hero_moves(session, hands)


def test_a_hidden_hero_stays_so_until_the_next_level(hands) -> None:
    write_cave()
    session = open_prison(IDLE, start="s", scenes={"s": leads("Grotte", HIDDEN, length=0.5)})
    hidden_until_black(session, "Prison")
    until(session, lambda: session.travel is None)
    assert session.level.name == "Grotte" and not session.engine.absent and the_hero_moves(session, hands)


def test_a_hidden_hero_is_given_back_when_there_is_no_next_level(hands) -> None:
    write_cave()
    AssetsRegistry.set_memory("tilemap", "Grotte", BROKEN)
    session = open_prison(IDLE, start="s", scenes={"s": leads("Grotte", HIDDEN, length=0.5)})
    run(session, 4)
    assert session.level.name == "Prison" and session.cinematic is None and session.travel is None
    assert not session.engine.absent and not session.engine.held and the_hero_moves(session, hands)


def test_a_level_starting_with_a_flashback_is_dark_at_once() -> None:
    assert flashback(start="souvenir").travel.black == 1
