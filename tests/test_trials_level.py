# -*- coding: utf-8 -*-

"""
tests.test_trials_level
___________________________________________________________________________________________________
Description:
    « Essais », the level whose levers lead to all the others.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from pathlib import Path

# import external modules
import pytest

# import game_libs
from game_libs import config, partner, teleport
from game_libs.assets_registry import AssetsRegistry
from game_libs.ecs_core.engine import Engine
from game_libs.geometry import Rect
from game_libs.header import ComponentTypes as C
from game_libs.level_session import LevelSession
from game_libs.rendering.action_prompt import GAP, POINT
from game_libs.rendering.key_cap import SIDE
from game_libs.rendering.label_view import label_place

from .helpers_scene import DT, run, until
from .test_perils import hands          # noqa: F401 (fixture)

pytestmark = pytest.mark.gpu
TRIALS = sorted(path.stem for path in Path(config.LEVELS_FOLDER).glob("*.json") if path.stem != "Essais")


def inside(rect: Rect, view: Rect) -> Rect:
    """The part of a rect that is in the picture."""
    left, top = max(rect.left, view.left), max(rect.top, view.top)
    return Rect(left, top, min(rect.right, view.right) - left, min(rect.bottom, view.bottom) - top)


def started(name: str) -> LevelSession:
    session = LevelSession(name)
    session.load()
    session.enter()
    run(session, 0.1)
    return session


def pull(session: LevelSession, hands, text: str) -> None:
    """Kael goes to the lever that says this, and pulls it."""
    eid = next(eid for eid, label in session.engine.labels.items() if label == text)
    teleport.at_once(session.level, session.level.player.eid, tuple(session.engine.get_component(eid, C.HITBOX).pos))
    run(session, 0.1)
    assert session.level.action.near == eid
    hands.tap(session, "ACTION")


def test_the_game_starts_there() -> None:
    assert config.LEVEL_TEST_NAME == "Essais"


@pytest.mark.parametrize("name", TRIALS)
def test_its_lever_leads_to_the_level(hands, name) -> None:
    session = started("Essais")
    pull(session, hands, name)
    until(session, lambda: session.level.name == name)
    assert session.failed == [] and session.level_name == name


@pytest.mark.parametrize("name", [name for name in TRIALS if name != "Introduction"])
def test_the_way_back(hands, name) -> None:
    session = started(name)
    start = session.level.player.pos.x
    eid = next(eid for eid, label in session.engine.labels.items() if label == "Retour aux essais")
    assert 24 <= abs(session.engine.get_component(eid, C.HITBOX).pos.x - start) <= 3 * 48
    pull(session, hands, "Retour aux essais")
    until(session, lambda: session.level.name == "Essais")
    run(session, 0.5)
    assert session.failed == [] and partner.find(session.level) is not None


def test_names_do_not_overlap_and_are_all_in_the_picture(hands) -> None:
    session = started("Essais")
    frames = []
    for eid, text in session.engine.labels.items():
        rect = session.engine.get_component(eid, C.HITBOX).rect
        frames.append(label_place(text, rect.x, rect.y, rect.w, session.level))
        assert frames[-1].bottom <= rect.top - GAP - POINT - SIDE       # the sign of Action is below
    assert len(frames) == len(TRIALS) and all(tuple(one) == tuple(inside(one, session.level.camera.rect)) for one in frames)
    assert not any(a.colliderect(b) for i, a in enumerate(frames) for b in frames[i + 1:])


@pytest.mark.parametrize("name", ["Limites", "Mecaniques", "Lumiere"])
def test_the_text_of_the_way_back_stays_on_the_map(hands, name) -> None:
    session = started(name)
    eid = next(eid for eid, label in session.engine.labels.items() if label == "Retour aux essais")
    rect = session.engine.get_component(eid, C.HITBOX).rect
    assert label_place("Retour aux essais", rect.x, rect.y, rect.w, session.level).left >= 0


def test_failing_in_a_trial_starts_that_trial_again(hands) -> None:
    session = started("Essais")
    pull(session, hands, "Limites")
    until(session, lambda: session.level.name == "Limites")
    run(session, 1)
    serial = session.serial
    session.level.crushed.add(session.level.player.eid)
    session._see_perils(DT)
    until(session, lambda: session.serial != serial)
    assert session.level.name == "Limites"


def test_limites_comes_back_by_its_way_out() -> None:
    level = AssetsRegistry.load_level("Limites", Engine(), nav=False)
    ways = [level.engine.get_component(eid, C.EXIT).level for eid in level.engine.get_entities_with(C.EXIT)]
    assert ways == ["Essais"]
