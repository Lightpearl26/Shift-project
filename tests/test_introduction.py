# -*- coding: utf-8 -*-

"""
tests.test_introduction
___________________________________________________________________________________________________
Description:
    The introduction of the game: the companion frees the hero, then follows them out of the cell.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import game_libs
from game_libs.assets_registry import AssetsRegistry
from game_libs.header import ComponentTypes as C
from game_libs.level_session import LevelSession
from game_libs.managers.dialog import DialogManager
from game_libs.navigation import service

from editor.model import EditorModel
from editor.storage import Storage
from editor.validation import check

from .helpers_scene import DT, Hands, pos, run

pytestmark = pytest.mark.gpu
BARS_X = 14 * 48


@pytest.fixture
def intro(dm, audio_session, monkeypatch, tmp_path):
    """The game just started, and the keys held."""
    from game_libs.managers.audio import AudioManager
    AudioManager.init(audio_session)
    monkeypatch.setattr(service, "DEFAULT_FOLDER", str(tmp_path))
    hands = Hands(monkeypatch)
    session = LevelSession("Introduction")
    session.load()
    session.enter()
    yield session, hands
    DialogManager.clear()
    AssetsRegistry.clear_cache()
    AudioManager.shutdown()


def _watch(session, hands) -> None:
    """Go through the scene, pressing a key now and then for the dialogs."""
    for i in range(int(90 / DT)):
        hands.down = {"JUMP"} if i % 20 == 19 else set()
        run(session, DT)
        if session.cinematic is None and i > 20:
            break
    hands.down = set()
    run(session, 2 * DT)
    assert session.cinematic is None and session.failed == [] and session.level.ai_errors == {}


def test_nothing_to_fix_in_the_editor(dm) -> None:
    model = EditorModel(Storage())
    model.open_level("Introduction")
    assert check(model) == []


def test_the_bars_open_and_the_two_escape(intro) -> None:
    session, hands = intro
    tiles = session.level.tilemap
    assert tiles._hitbox_at(14, 22) and pos(session, "player")[0] < BARS_X
    _watch(session, hands)
    assert not any(tiles._hitbox_at(14, y) for y in range(18, 22))
    assert tiles._hitbox_at(14, 17)             # the highest one stays shut
    assert pos(session, "player")[0] > BARS_X
    for _ in range(int(12 / DT)):               # to the right, jumping a little before each step
        x = pos(session, "player")[0]
        hands.down = {"RIGHT", "JUMP"} if any(0 < edge - x < 200 for edge in (39 * 48, 47 * 48)) else {"RIGHT"}
        run(session, DT)
    assert pos(session, "player")[0] > 65 * 48
    assert pos(session, "player")[0] - pos(session, "acolyte")[0] < 200
