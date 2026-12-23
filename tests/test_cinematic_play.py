# -*- coding: utf-8 -*-

"""
tests.test_cinematic_play
___________________________________________________________________________________________________
Description:
    Scenes played in a game: time, dialogs, skipping, pause, errors, and the hand given back.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pyaudiogame as pa
import pytest

# import game_libs
from game_libs import logger
from game_libs.assets_registry import AssetsRegistry
from game_libs.header import ComponentTypes as C
from game_libs.managers.audio import AudioManager
from game_libs.managers.cinematic import CinematicManager
from game_libs.managers.dialog import DialogManager
from game_libs.navigation import service

from .helpers_scene import (BARS, COMPANION, DT, FLOOR_Y, HERO, STANDING, Hands, actor, answer, asks, choice_scene,
                            entity, evasion, forget_prison, hold, open_prison, passage, run, scene, to_choice)

pytestmark = pytest.mark.gpu
IDLE = entity(*COMPANION, "e1", None)
ZOOMED = {"kind": "camera", "keys": [{"t": 0, "pos": [1500, 700], "zoom": 2, "shake": 1}]}


@pytest.fixture(scope="module")
def cache(tmp_path_factory):
    return str(tmp_path_factory.mktemp("navigation"))


@pytest.fixture(autouse=True)
def heard(dm, monkeypatch, cache):
    """Sound effects played."""
    AudioManager.init(pa.AudioSession.offline())
    monkeypatch.setattr(service, "DEFAULT_FOLDER", cache)
    played = []
    monkeypatch.setattr(AudioManager, "play_se", lambda name, *a, **k: played.append(name))
    yield played
    DialogManager.clear()
    CinematicManager.clear()
    forget_prison()
    AudioManager.shutdown()


@pytest.fixture
def hands(monkeypatch) -> Hands:
    return Hands(monkeypatch)


def pos(session, id: str) -> tuple[float, float]:
    return tuple(session.engine.get_component(session.level.find(id).eid, C.HITBOX).pos)


def talk(session, hands: Hands) -> None:
    """Go to the end of the dialog being said."""
    while session.cinematic and session.cinematic.dialog.active:
        hands.tap(session, "ACTION")


def to_dialog(session) -> None:
    for _ in range(200):
        if session.cinematic and session.cinematic.dialog and session.cinematic.dialog.active:
            return
        run(session, DT)
    raise AssertionError("no dialog")


def finish(session, hands: Hands) -> None:
    """Watch the scene to the return of the camera."""
    run(session, DT)
    for _ in range(400):
        if session.cinematic is None:
            return
        if session.cinematic.dialog and session.cinematic.dialog.active:
            hands.tap(session, "ACTION")
        else:
            run(session, DT)
    raise AssertionError("endless scene")


def opened(session) -> bool:
    return all(session.level.tilemap.grid[y][x] == -1 for x, y, _ in BARS)


def test_the_scene_of_the_level_starts_with_it(hands) -> None:
    session = open_prison(IDLE, start="evasion")
    hands.down = {"RIGHT"}
    run(session, DT)
    assert session.cinematic.t == 0 and session.cinematic.black == 1
    run(session, 0.5)
    assert pos(session, "player") == (HERO[0], STANDING) and pos(session, "e1")[0] < COMPANION[0]


def test_without_scenes(hands) -> None:
    session = open_prison(IDLE, start="evasion")
    session.scenes = False
    run(session, 0.5)
    assert session.cinematic is None and CinematicManager.finished("evasion") == 1


def test_the_cursor_waits_for_the_dialog(hands, heard) -> None:
    session = open_prison(IDLE, start="evasion")
    run(session, 12)
    assert session.cinematic.t == 2 and session.cinematic.dialog.waiting
    assert pos(session, "e1") == (500, FLOOR_Y) and not opened(session) and heard == []
    talk(session, hands)
    run(session, 1.2)
    assert opened(session) and heard == ["gate"] and session.bgm == "run"


def test_a_held_key_counts_once(hands) -> None:
    session = open_prison(IDLE, start="evasion")
    to_dialog(session)
    hands.down = {"JUMP"}
    run(session, 3)
    assert session.cinematic.dialog._lines == ["Te voila enfin !"]


def test_others_live_their_script(hands) -> None:
    session = open_prison(IDLE, entity(1500, FLOOR_Y, "e2", "walk"), start="evasion",
                          scripts={"walk": "page:\n    condition: True\n    commands:\n        move_right 200\n"
                                           "        move_left 200\n"})
    to_dialog(session)
    places = set()
    for _ in range(20):
        run(session, 0.1)
        places.add(pos(session, "e2")[0])
    assert session.cinematic.t == 2 and len(places) > 10


def test_the_hero_lands_first(hands) -> None:
    session = open_prison(IDLE, hero=(144, 900))
    CinematicManager.request("evasion", 99)
    run(session, 0.1)
    assert session.cinematic.t < 0 and session.cinematic.active
    run(session, 1.8)
    assert session.cinematic.t >= 0 and pos(session, "player")[1] == STANDING


def test_the_hero_is_not_waited_for_ever(hands) -> None:
    session = open_prison(IDLE, hero=(144, 100))
    session.engine.held.add(session.level.player.eid)
    CinematicManager.request("evasion", 99)
    run(session, 1.8)
    assert session.cinematic.t < 0
    run(session, 0.4)
    assert session.cinematic.t >= 0


def test_hand_is_given_back(hands) -> None:
    session = open_prison(IDLE, start="evasion")
    to_dialog(session)
    talk(session, hands)
    while session.cinematic.active:
        run(session, DT)
    camera = session.level.camera
    before, steps = camera.pos.x, []
    assert before == 1500 and session.cinematic.bars == 1
    hands.down = {"RIGHT"}
    while session.cinematic is not None:
        run(session, DT)
        steps.append(before - camera.pos.x)
        before = camera.pos.x
    assert len(steps) in (10, 11) and max(steps) < 100      # 540 pixels in half a second, no jump
    run(session, 0.2)
    assert abs(camera.pos.x - before) < 5 and pos(session, "player")[0] > HERO[0] + 40
    assert not session.level.camera_held and not session.engine.held


def test_the_last_press_does_not_jump(hands) -> None:
    session = open_prison(IDLE, start="evasion", scenes={"evasion": scene(
        {"kind": "dialog", "keys": [{"t": 1, "dialog": "evasion"}]}, length=1)})
    to_dialog(session)
    for _ in range(3):
        hands.tap(session, "JUMP")
    hands.down = {"JUMP"}
    while session.cinematic is not None:
        run(session, DT)
    run(session, 0.5)
    assert pos(session, "player") == (HERO[0], STANDING)
    hands.down = set()
    run(session, 0.1)
    hands.down = {"JUMP"}
    run(session, 0.2)
    assert pos(session, "player")[1] < FLOOR_Y


def end_state(session) -> tuple:
    level = session.level
    eid = level.find("e1").eid
    return ([row[:] for row in level.tilemap.grid], pos(session, "e1"), pos(session, "player"),
            level.find("e1").sprite and level.find("e1").sprite.name, eid in session.engine.absent, session.bgm, session.bgs,
            tuple(round(value) for value in level.camera.pos), set(session.engine.held))


def long_scene() -> dict:
    data = evasion()
    data["passages"][0]["length"] = 6
    data["passages"][0]["tracks"][2]["keys"] += [{"t": 4, "sprite": "player"}, {"t": 5, "visible": False}]
    return data


@pytest.mark.parametrize("when", [0.1, 1.0, "dialog", 3.5])
def test_skipping_ends_in_the_same_state(hands, heard, when) -> None:
    session = open_prison(IDLE, start="evasion", scenes={"evasion": long_scene()})
    finish(session, hands)
    run(session, 0.5)
    watched = end_state(session)
    session = open_prison(IDLE, start="evasion", scenes={"evasion": long_scene()})
    to_dialog(session) if when == "dialog" else run(session, min(when, 2.1))
    if when == 3.5:
        to_dialog(session)
        talk(session, hands)
        run(session, 1.4)
    heard.clear()
    hands.down = {"ACTION"}
    run(session, 1.6)
    assert not session.cinematic.active
    run(session, 1)
    assert end_state(session) == watched and heard == []


def test_a_short_press_does_not_skip(hands) -> None:
    session = open_prison(IDLE, start="evasion")
    to_dialog(session)
    for _ in range(3):
        hands.down = {"ACTION"}
        run(session, 1.4)
        assert 0.9 < session.cinematic.skip < 1
        hands.down = set()
        run(session, DT)
        assert session.cinematic is None or session.cinematic.skip == 0
    assert session.cinematic.active or session.cinematic.t >= 2


def test_action_held_since_before_the_scene_does_not_skip(hands) -> None:
    session = open_prison(IDLE, scenes={"evasion": scene(length=6)})
    hands.down = {"ACTION"}
    run(session, 0.5)
    CinematicManager.request("evasion")
    run(session, 2)
    assert session.cinematic.active and session.cinematic.skip == 0
    hands.down = set()
    run(session, DT)
    hands.down = {"ACTION"}
    run(session, 1.6)
    assert not session.cinematic or not session.cinematic.active


@pytest.mark.parametrize("replay", [False, True])
def test_once_only_unless_replay(hands, replay) -> None:
    session = open_prison(IDLE, scenes={"evasion": scene(length=1, replay=replay)})
    for i in range(1, 3):
        CinematicManager.request("evasion")
        run(session, DT)
        assert (session.cinematic is not None) == (i == 1 or replay)
        run(session, 2)
        assert CinematicManager.finished("evasion") == i


def test_scenes_wait_for_their_turn(hands) -> None:
    session = open_prison(IDLE, scenes={"a": scene(length=1), "b": scene(length=1)})
    for name in ("a", "b", "a", "b"):
        CinematicManager.request(name)
    seen = []
    for _ in range(80):
        run(session, DT)
        if session.cinematic and session.cinematic.name not in seen:
            seen.append(session.cinematic.name)
    assert seen == ["a", "b"] and session.cinematic is None


def test_dialogs_of_scripts_wait_for_the_end(hands) -> None:
    session = open_prison(IDLE, scenes={"a": scene(length=1)},
                          dialogs={"one": '<dialog "one">\n<paragraph>\nUn.\n</paragraph>\n</dialog>\n'})
    DialogManager.enqueue("one")
    run(session, 0.2)
    assert session._dialog.active
    CinematicManager.request("a")
    run(session, DT)
    assert not session._dialog.active and DialogManager.finished("one") == 1
    DialogManager.enqueue("one")
    run(session, 0.8)
    assert not session._dialog.active
    run(session, 0.4)
    assert session._dialog.active


def test_pause_keeps_the_scene(hands) -> None:
    session = open_prison(IDLE, start="evasion")
    to_dialog(session)
    run(session, 0.1)
    before = session.cinematic, session.cinematic.t, session.cinematic.dialog._char_index
    session.leave()
    session.enter()
    assert (session.cinematic, session.cinematic.t, session.cinematic.dialog._char_index) == before
    finish(session, hands)
    assert opened(session)


def test_a_level_loaded_again_starts_fresh(hands) -> None:
    session = open_prison(IDLE, start="evasion")
    finish(session, hands)
    assert opened(session) and session.bgm == "run"
    session.load()
    assert not opened(session) and session.bgm == "calm" and not session.level.camera_held
    run(session, DT)
    assert session.cinematic.t == 0


DIALOG = {"kind": "dialog", "keys": [{"t": 0.2, "dialog": "absent"}]}
DARK = {"kind": "screen", "keys": [{"t": 0, "black": 1, "bars": 1}]}
MOVES = actor("e1", {"t": 0, "pos": [600, 200]})


@pytest.mark.parametrize("broken", [{"level": "Prison"}, scene(DARK, MOVES, DIALOG), scene(DARK, actor("e9")),
                                    scene(DARK, level="Ailleurs"), scene(DARK, actor("e1", {"t": 0, "sprite": "?"}))],
                         ids=["file", "dialog", "actor", "level", "sprite"])
def test_a_broken_scene_gives_the_hand_back(hands, monkeypatch, broken) -> None:
    said = []
    monkeypatch.setattr(type(logger), "error", lambda self, message: said.append(message))
    session = open_prison(IDLE, start="evasion", scenes={"evasion": broken})
    run(session, 0.3)
    assert len(said) == 1 and "evasion" in said[0]
    assert session.cinematic is None or not session.cinematic.active and session.cinematic.black == 0
    assert not session.engine.held and CinematicManager.finished("evasion") == 1
    hands.down = {"RIGHT"}
    run(session, 3)                             # e1 falls to the ground
    assert session.cinematic is None and pos(session, "player")[0] > HERO[0]
    assert pos(session, "e1")[1] == FLOOR_Y


def test_a_scene_ending_in_black_cuts(hands) -> None:
    session = open_prison(IDLE, start="evasion", scenes={"evasion": scene(
        {"kind": "camera", "keys": [{"t": 0, "pos": [1500, 700]}]},
        {"kind": "screen", "keys": [{"t": 0, "black": 0}, {"t": 1, "black": 1}]}, length=1)})
    while session.cinematic is None or session.cinematic.active:
        run(session, DT)
    assert session.cinematic.black == 1 and session.level.camera.pos.x == 960
    run(session, 0.25)
    assert 0 < session.cinematic.black < 1
    run(session, 0.4)
    assert session.cinematic is None


def test_the_scene_is_drawn(dm, hands) -> None:
    def image(session):
        dm.begin_frame()
        session.render(dm.gfx)
        dm.gfx.end()
        return dm.renderer.end_frame(capture=True)[..., :3]

    session = open_prison(IDLE, start="evasion")
    run(session, 2 * DT)
    assert image(session)[300:700].max() < 60
    run(session, 1)
    shown = image(session)
    assert not shown[:100].any() and not shown[-100:].any() and shown[300:700].max() > 60
    hands.down = {"ACTION"}
    run(session, 0.7)
    assert image(session)[:100, -150:].any()


# ----- Asked by a script ----- #
def begin(*lines: str) -> dict:
    return {"start": "page:\n    condition: True\n    commands:\n"
                     + "".join(f"        {line}\n" for line in lines)}


def memory(session, id: str = "e1") -> dict:
    return session.engine.get_component(session.level.find(id).eid, C.AI)._ai_state


def test_a_script_starts_a_scene_and_goes_on(hands) -> None:
    session = open_prison(entity(*COMPANION, "e1", "start"), scripts=begin(
        "wait 0.2", "cinematic evasion", "set_variable after True", "wait 100"))
    run(session, 0.5)
    assert session.cinematic is not None and "after" not in memory(session)
    finish(session, hands)
    run(session, 0.2)
    assert memory(session)["after"] is True and CinematicManager.finished("evasion") == 1


def test_a_replayed_scene_does_not_loop(hands) -> None:
    short = scene(actor("e1", {"t": 0, "pos": [900, FLOOR_Y]}), length=0.5, replay=True)
    session = open_prison(entity(*COMPANION, "e1", "start"), scenes={"short": short}, scripts=begin(
        "cinematic short", "set_variable after True", "wait 100"))
    run(session, 5)
    assert CinematicManager.finished("short") == 1 and memory(session)["after"] is True


def test_already_played_goes_on_at_once(hands) -> None:
    session = open_prison(entity(*COMPANION, "e1", "start"), scenes={"short": scene(length=0.5)}, scripts=begin(
        "cinematic short", "set_variable times 1", "cinematic short", "set_variable times 2", "wait 100"))
    run(session, 2)
    assert memory(session)["times"] == 2 and session.cinematic is None


def test_two_scripts_ask_for_the_same_scene(hands) -> None:
    ask = begin("cinematic short", "set_variable after True", "wait 100")
    session = open_prison(entity(900, FLOOR_Y, "e1", "start"), entity(*COMPANION, "e2", "start"), scripts=ask,
                          scenes={"short": scene(length=0.5, replay=True)})
    run(session, 3)
    assert memory(session)["after"] and memory(session, "e2")["after"]
    assert CinematicManager.finished("short") == 1


# ----- Answers ----- #
def asking(hands, name: str = "evasion", **scenes):
    """The game, a choice showing."""
    session = open_prison(IDLE, start=name, scenes={"evasion": choice_scene(), **scenes})
    to_choice(session, hands)
    return session


def played(hands, reply: str) -> tuple:
    """What the scene leaves when it is watched to its end."""
    session = asking(hands)
    answer(session, hands, reply)
    run(session, 6)
    assert session.cinematic is None
    return end_state(session)


def two_choices():
    """« deux » asks twice: a or rien, then b or rien."""
    def choice(name: str, inside: str) -> str:
        return (f'<choice>\n<paragraph>\n?\n</paragraph>\n<option "{name}">\n</option>\n<option "rien">\n</option>\n'
                f'</choice>\n{inside}')

    text = f'<dialog "deux">\n{choice("a", choice("b", ""))}</dialog>\n'
    data = scene(passages=[passage("Debut", asks(0, "deux", a="A", b="B")), passage("A"), passage("B")])
    return open_prison(IDLE, start="evasion", scenes={"evasion": data}, dialogs={"deux": text})


def again_scene() -> dict:
    return scene(passages=[passage("Debut", asks(1, Oui="Fin", Non="Debut")), passage("Fin", length=1)])


def missing_dialog_then_bars() -> dict:
    return scene(asks(3, "absent"), {"kind": "tiles", "name": "b", "keys": [{"t": 3.5, "cells": BARS}]})


def test_an_answer_leads_to_its_passage(hands) -> None:
    session = open_prison(IDLE, start="evasion", scenes={"evasion": choice_scene()})
    answer(session, hands, "Oui")
    run(session, 0.2)
    assert session.cinematic.passage.name == "Aider" and session.cinematic.t < 0.5
    run(session, 1.2)
    assert opened(session) and pos(session, "e1")[0] == 900 and session.bgm == "run"


def test_an_answer_without_passage_goes_on(hands) -> None:
    session = open_prison(IDLE, start="evasion", scenes={"evasion": choice_scene()})
    answer(session, hands, "Non")
    run(session, 1.2)
    assert session.cinematic.passage.name == "Debut" and pos(session, "e1")[0] == 700 and not opened(session)


def test_jump_does_not_answer_but_up_chooses(hands) -> None:
    """Up is a jump key too."""
    session = asking(hands)                     # the choice shows, past the delay
    hands.tap(session, "SPACE")
    assert session.cinematic.dialog.answers == []
    hands.press(session, "UP", "JUMP")
    assert session.cinematic.dialog.selected == 1 and session.cinematic.dialog.answers == []


@pytest.mark.parametrize("reply", ["Oui", "Non"])
@pytest.mark.parametrize("when", ["start", "after"])
def test_skipping_waits_for_the_answer_and_ends_the_same(hands, reply, when) -> None:
    watched = played(hands, reply)              # end_state() of the scene watched to its end
    session = open_prison(IDLE, start="evasion", scenes={"evasion": choice_scene()})
    if when == "start":
        hold(session, hands, 1.6)
        assert session.cinematic.active and session.cinematic.dialog.choosing and session.cinematic.skip == 0
        run(session, 2)                         # still held: neither answers nor skips
        assert session.cinematic.dialog.answers == []
    answer(session, hands, reply)
    hold(session, hands, 1.6)
    run(session, 1)
    assert end_state(session) == watched


def test_the_last_answer_with_a_passage_wins(hands) -> None:
    """Two choices in one dialog: the first leads to « A », the second to « B », then to nothing."""
    for replies, expected in ((("a", "b"), "B"), (("a", "rien"), "A"), (("rien", "rien"), "Debut")):
        session = two_choices()
        for reply in replies:
            answer(session, hands, reply)
        run(session, 0.1)
        assert session.cinematic.passage.name == expected


def test_asking_again(hands) -> None:
    """« Non » leads back to « Debut »."""
    session = open_prison(IDLE, start="evasion", scenes={"evasion": again_scene()})
    for _ in range(3):
        answer(session, hands, "Non")
        run(session, DT)
        assert session.cinematic.passage.name == "Debut" and session.cinematic.t < 0.2
    answer(session, hands, "Oui")
    finish(session, hands)
    assert session.cinematic is None and not session.engine.held


def test_skipping_passages_going_round_ends(hands) -> None:
    loop = scene(passages=[passage("A", next={"passage": "B"}), passage("B", next={"passage": "A"})])
    session = open_prison(IDLE, start="evasion", scenes={"evasion": loop})
    hold(session, hands, 1.7)
    assert session.cinematic is None or not session.cinematic.active


@pytest.mark.parametrize("skipping", [False, True])
def test_the_question_comes_again_when_its_end_is_skipped(hands, skipping) -> None:
    """« Non » lets « Debut » end, « Attendre » leads back to the question."""
    data = scene(passages=[passage("Debut", asks(1, Oui="Fin"), next={"passage": "Attendre"}),
                           passage("Attendre", next={"passage": "Debut"}), passage("Fin", length=1)])
    session = open_prison(IDLE, start="evasion", scenes={"evasion": data})
    answer(session, hands, "Non")
    run(session, 0.5)
    if skipping:
        hold(session, hands, 1.6)
    else:
        to_choice(session, hands)
    assert session.cinematic.passage.name == "Debut" and session.cinematic.dialog.choosing


def test_a_dialog_that_cannot_be_read_is_skipped(hands) -> None:
    session = open_prison(IDLE, start="evasion", scenes={"evasion": missing_dialog_then_bars()})
    hold(session, hands, 1.6)
    assert opened(session)


def test_another_scene_follows(hands) -> None:
    first = scene({"kind": "screen", "keys": [{"t": 0, "black": 1}]}, length=1)
    first["passages"][0]["next"] = {"cinematic": "suite"}
    session = open_prison(IDLE, start="evasion", scenes={"evasion": first, "suite": scene(length=2)})
    seen = []
    for _ in range(30):
        run(session, DT)
        seen.append((session.cinematic.name, session.cinematic.active, session.cinematic.black))
    assert [name for name, *_ in seen] == sorted(name for name, *_ in seen) and seen[-1][0] == "suite"
    assert all(active and black == 1 for _, active, black in seen)      # never a flash of the game


@pytest.mark.parametrize("name", ["absente", "evasion"])
def test_a_scene_that_cannot_follow_gives_the_hand_back(hands, name) -> None:
    first = scene(length=1)
    first["passages"][0]["next"] = {"cinematic": name}
    session = open_prison(IDLE, start="evasion", scenes={"evasion": first})
    run(session, 3)
    assert session.cinematic is None and not session.engine.held


@pytest.mark.parametrize("skipping", [False, True])
def test_a_hidden_hero_stays_hidden_in_the_next_scene(hands, skipping) -> None:
    first = scene(actor("player", {"t": 0, "visible": False}), length=1)
    first["passages"][0]["next"] = {"cinematic": "suite"}
    session = open_prison(IDLE, start="evasion", scenes={"evasion": first, "suite": scene(asks(1), length=2)})
    hero = session.level.player.eid
    if skipping:
        hold(session, hands, 1.6)
    else:
        run(session, 1.5)
    assert session.cinematic.name == "suite" and hero in session.engine.absent
    answer(session, hands, "Oui")
    run(session, 4)
    assert session.cinematic is None and hero not in session.engine.absent


def test_skipping_three_scenes_that_follow(hands) -> None:
    scenes = {name: scene({"kind": "camera", "keys": [{"t": 0, "pos": [1500, 700]}]}, length=4)
              for name in ("evasion", "deux")}
    scenes["evasion"]["passages"][0]["next"] = {"cinematic": "deux"}
    scenes["deux"]["passages"][0]["next"] = {"cinematic": "trois"}
    scenes["trois"] = scene({"kind": "tiles", "name": "b", "keys": [{"t": 1, "cells": BARS}]})
    session = open_prison(IDLE, start="evasion", scenes={**scenes, "plus": scene(length=9)})
    hold(session, hands, 1.6)
    run(session, 1)
    assert opened(session) and session.cinematic is None
    assert not session.level.camera_held and not session.engine.held
    CinematicManager.request("plus", None)
    run(session, 0.2)
    assert session.cinematic is not None and session.cinematic.name == "plus"


def test_scenes_going_round_end_when_skipped(hands) -> None:
    """Each of two scenes that can be played again leads to the other."""
    pair = {}
    for name, other in (("evasion", "suite"), ("suite", "evasion")):
        pair[name] = scene(length=2, replay=True)
        pair[name]["passages"][0]["next"] = {"cinematic": other}
    session = open_prison(IDLE, start="evasion", scenes=pair)
    run(session, 5)
    assert session.cinematic.active
    hold(session, hands, 1.6)                   # longer than what is left of the one being played
    run(session, 1)
    assert session.cinematic is None


def test_the_camera_stays_from_scene_to_scene(hands) -> None:
    first = scene({"kind": "camera", "keys": [{"t": 0, "pos": [1500, 700]}]}, length=1)
    first["passages"][0]["next"] = {"cinematic": "suite"}
    session = open_prison(IDLE, start="evasion", scenes={"evasion": first, "suite": scene(length=2)})
    run(session, 2)
    assert session.cinematic.name == "suite" and round(session.level.camera.pos.x) == 1500


# ----- Zoom and shake ----- #
def test_the_zoom_goes_back_with_the_camera() -> None:
    session = open_prison(IDLE, start="s", scenes={"s": scene(ZOOMED, length=1)})
    while session.cinematic is None or session.cinematic.active:
        run(session, DT)
    zooms = []
    while session.cinematic is not None:
        zooms.append(session.level.camera.zoom)
        run(session, DT)
    assert len(zooms) in (10, 11) and zooms == sorted(zooms, reverse=True) and zooms[0] > 1.5
    assert (session.level.camera.zoom, session.level.camera.shake) == (1, 0)


@pytest.mark.parametrize("more", [[{"kind": "screen", "keys": [{"t": 1, "black": 1}]}], []])
def test_no_zoom_is_left(more, hands) -> None:
    """Whether the scene ends in the dark or is skipped."""
    session = open_prison(IDLE, start="s", scenes={"s": scene(ZOOMED, *more, length=3)})
    run(session, 0.2)
    hold(session, hands, 1.6)
    run(session, 0.7)
    assert session.cinematic is None and (session.level.camera.zoom, session.level.camera.shake) == (1, 0)


def test_the_next_scene_starts_from_the_zoom() -> None:
    first = scene(passages=[passage("A", ZOOMED, length=1, next={"cinematic": "b"})])
    session = open_prison(IDLE, start="a", scenes={"a": first, "b": scene(length=1)})
    run(session, 1.5)
    assert session.cinematic.name == "b" and session.level.camera.zoom == 2
