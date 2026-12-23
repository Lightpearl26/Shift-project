# -*- coding: utf-8 -*-

"""
tests.test_action_key
___________________________________________________________________________________________________
Description:
    Entities answering the Action key: which one does, how long, and the sign above it.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import numpy as np
import pyaudiogame as pa
import pytest

# import game_libs
from game_libs.geometry import Vector2
from game_libs.header import ComponentTypes as C
from game_libs.managers.audio import AudioManager
from game_libs.managers.cinematic import CinematicManager
from game_libs.managers.dialog import DialogManager
from game_libs.managers.event import EventManager
from game_libs.navigation import service
from game_libs.rendering.action_prompt import prompt_place
from game_libs.rendering.level_renderer import LevelRenderer

from .helpers_scene import (FLOOR_Y, HERO, LEVER, Hands, actor, entity, forget_prison, memory, open_prison, pos, run,
                            scene)

pytestmark = pytest.mark.gpu


@pytest.fixture(autouse=True)
def setup(dm, monkeypatch, tmp_path):
    AudioManager.init(pa.AudioSession.offline())
    monkeypatch.setattr(service, "DEFAULT_FOLDER", str(tmp_path))
    yield
    DialogManager.clear()
    CinematicManager.clear()
    forget_prison()
    AudioManager.shutdown()


@pytest.fixture
def hands(monkeypatch) -> Hands:
    return Hands(monkeypatch)


def lever(x: float = HERO[0] + 60, id: str = "e1", script: str = "lever") -> dict:
    return entity(x, FLOOR_Y, id, script)


def near(session) -> str | None:
    """Who shows the sign."""
    eid = session.level.action.near
    return next((one.id for one in session.level.entities if one.eid == eid), None)


# ----- Who answers ----- #
def test_action_plays_the_whole_situation(hands) -> None:
    session = open_prison(lever(), scripts={"lever": LEVER})
    run(session, 0.2)
    assert near(session) == "e1"
    hands.tap(session, "ACTION")
    assert memory(session, "e1") == {"debut": True} and near(session) is None      # it answers already
    run(session, 1.2)
    assert memory(session, "e1")["tire"] is True and not session.level.action.answering


def test_nothing_to_answer_no_sign(hands) -> None:
    """The lever is pulled: Action does nothing there any more, and says so."""
    session = open_prison(lever(), scripts={"lever": LEVER})
    hands.tap(session, "ACTION")
    run(session, 1.5)
    assert near(session) is None


def test_too_far(hands) -> None:
    session = open_prison(lever(HERO[0] + 150), scripts={"lever": LEVER})
    hands.tap(session, "ACTION")
    assert near(session) is None and memory(session, "e1") == {}


def test_only_the_nearest_answers(hands) -> None:
    session = open_prison(lever(HERO[0] + 80, "e1"), lever(HERO[0] - 60, "e2"), scripts={"lever": LEVER})
    hands.tap(session, "ACTION")
    assert memory(session, "e2") == {"debut": True} and memory(session, "e1") == {}


def test_a_more_urgent_situation_takes_over(hands) -> None:
    """A situation placed before it becomes true: the answer is dropped, not kept for later."""
    script = "page:\n    condition: variable(stop==True)\n    commands:\n        idle\n\n" + LEVER
    session = open_prison(lever(), scripts={"lever": script})
    hands.tap(session, "ACTION")
    assert session.level.action.answering
    memory(session, "e1")["stop"] = True
    run(session, 0.2)
    assert not session.level.action.answering


def test_no_sign_during_a_scene_nor_for_who_it_holds(hands) -> None:
    held = scene(actor("e1", {"t": 0, "pos": None}), length=2)
    session = open_prison(lever(), scripts={"lever": LEVER}, start="s", scenes={"s": held})
    run(session, 0.5)
    hands.tap(session, "ACTION")
    assert near(session) is None and memory(session, "e1") == {}


def test_a_scene_started_with_action(hands) -> None:
    """The press that starts a scene does not skip it; the situation ends after it."""
    script = "page:\n    condition: action_pressed(96)\n    commands:\n        cinematic s\n        set_variable vu True\n"
    session = open_prison(lever(script="talk"), scripts={"talk": script}, scenes={"s": scene(length=3)})
    run(session, 0.5)
    hands.down.add("ACTION")
    run(session, 2)
    assert session.cinematic is not None and session.cinematic.skip == 0
    hands.down.clear()
    run(session, 2.5)
    assert memory(session, "e1") == {"vu": True} and session.cinematic is None


def test_a_scene_of_another_forgets_the_answer(hands) -> None:
    """Who a scene holds starts its script again, without the press it was answering."""
    session = open_prison(lever(), scripts={"lever": LEVER}, scenes={"s": scene(actor("e1", {"t": 0, "pos": None}), length=1)})
    hands.tap(session, "ACTION")
    CinematicManager.request("s")
    run(session, 2)
    assert not session.level.action.answering and near(session) == "e1"


def test_inside_an_if_it_never_starts(hands) -> None:
    script = "page:\n    condition: True\n    commands:\n        if action_pressed(96):\n            set_variable a True\n"
    session = open_prison(lever(script="si"), scripts={"si": script})
    for _ in range(3):
        hands.tap(session, "ACTION")
    assert near(session) is None and memory(session, "e1") == {}


def test_a_damaged_script_does_not_stop_the_game(hands) -> None:
    script = "page:\n    condition: and(action_pressed(96), nothing_known(3))\n    commands:\n        idle\n"
    session = open_prison(lever(script="bad"), scripts={"bad": script})
    hands.tap(session, "ACTION")
    run(session, 0.5)
    assert near(session) is None and memory(session, "e1") == {}


# ----- Action and Jump on the same button ----- #
def test_a_does_not_jump_near_a_lever(hands) -> None:
    session = open_prison(lever(), scripts={"lever": LEVER})
    run(session, 0.5)
    ground = pos(session, "player")
    hands.pad("A")
    for _ in range(12):                                 # held after the answer has begun
        run(session, 0.05)
        assert pos(session, "player")[1] == ground[1]
    assert memory(session, "e1")["debut"] is True
    hands.pad()
    run(session, 1)
    hands.pad("A")                                      # pulled: A jumps again
    run(session, 0.2)
    assert pos(session, "player")[1] < ground[1]


def test_space_still_jumps_near_a_lever(hands) -> None:
    session = open_prison(lever(), scripts={"lever": LEVER})
    run(session, 0.5)
    ground = pos(session, "player")
    hands.down.add("SPACE")
    run(session, 0.2)
    assert pos(session, "player")[1] < ground[1] and memory(session, "e1") == {}


# ----- The sign ----- #
def draw(dm, session) -> np.ndarray:
    """The pixels of a frame of the game."""
    assert dm.begin_frame()
    session.render(dm.gfx)
    dm.gfx.end()
    return dm.renderer.end_frame(capture=True)[..., :3].copy()


def test_the_sign_is_above_who_answers(dm, hands) -> None:
    session = open_prison(lever(), scripts={"lever": LEVER})
    run(session, 0.5)
    box = session.engine.get_component(session.level.find("e1").eid, C.HITBOX).rect
    draw(dm, session)
    center, _ = LevelRenderer.shown
    x, y = prompt_place((1920, 1080), session.level, session.level.action.near, 1.0)
    assert (x, y) == pytest.approx((box.centerx - center.x + 960, box.top - center.y + 540 - 14), abs=1)


def test_the_sign_stays_on_the_screen(dm, hands) -> None:
    session = open_prison(lever(), scripts={"lever": LEVER})
    session.engine.get_component(session.level.find("e1").eid, C.HITBOX).pos = Vector2(-50, -50)
    LevelRenderer.forget()
    LevelRenderer.shown = (Vector2(960, 540), 1.0)
    x, y = prompt_place((1920, 1080), session.level, session.level.find("e1").eid, 1.0)
    assert x > 20 and y > 40


def test_the_sign_is_drawn_only_when_it_answers(dm, hands) -> None:
    session = open_prison(lever(), scripts={"lever": LEVER})
    run(session, 0.5)
    shown = draw(dm, session)
    session.level.action.near = None
    changed = np.argwhere((shown != draw(dm, session)).any(axis=2))
    assert 300 < len(changed) < 6000


def test_label_of_an_action(hands) -> None:
    assert EventManager.label_of("ACTION") == "E"
    hands.pad()
    assert EventManager.label_of("ACTION") == "A"
    assert EventManager.label_of("nothing") == "?"


def test_no_sign_when_the_key_stops_everything(hands) -> None:
    """« ne … pas » about the key: no situation answers it."""
    session = open_prison(lever(), scripts={"lever": "page:\n    condition: not(action_pressed(96))\n"
                                                     "    commands:\n        idle\n"})
    run(session, 0.3)
    assert near(session) is None
