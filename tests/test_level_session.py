# -*- coding: utf-8 -*-

"""
tests.test_level_session
___________________________________________________________________________________________________
Description:
    LevelSession, the running game shared by the test scene and the editor: fixed timestep,
    same trajectories as the bare engine, level music.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pyaudiogame as pa
import pytest

# import game_libs
from game_libs import config
from game_libs.assets_registry import AssetsRegistry
from game_libs.ecs_core.engine import Engine
from game_libs.level_session import LevelSession
from game_libs.managers.audio import AudioManager
from game_libs.managers.event import EventManager, KeyState
from game_libs.scenes.game_test import GameTestScene, apply_player_controls

pytestmark = pytest.mark.gpu
DT = 1.0 / config.TPS_MAX
KEYS = {"RIGHT": KeyState.HELD, "LEFT": KeyState.RELEASED, "JUMP": KeyState.RELEASED}


@pytest.fixture(autouse=True)
def setup(dm, monkeypatch):
    AudioManager.init(pa.AudioSession.offline())
    monkeypatch.setattr(EventManager, "update", classmethod(lambda cls, dt: None))
    monkeypatch.setattr(EventManager, "get_keys", classmethod(lambda cls: dict(KEYS)))
    yield
    AssetsRegistry.clear_memory()
    AudioManager.shutdown()


def player_pos(level) -> tuple[float, float]:
    return tuple(level.engine.get_component(level.player.eid, "Hitbox").pos)


def test_session_matches_direct_engine() -> None:
    engine = Engine()
    level = AssetsRegistry.load_level("Tuto-1", engine)
    expected = []
    for _ in range(300):
        apply_player_controls(engine, KEYS)
        engine.update(level, DT)
        expected.append(player_pos(level))
    session = LevelSession("Tuto-1")
    session.load()
    got = []
    for _ in range(300):
        session.update(DT + 1e-9)
        got.append(player_pos(session.level))
    assert got == expected
    assert got[0] != got[-1]


def test_long_frame_runs_at_most_five_steps(monkeypatch) -> None:
    session = LevelSession("Tuto-1")
    session.load()
    steps = []
    monkeypatch.setattr(session.engine, "update", lambda level, dt: steps.append(dt))
    session.update(3.0)
    assert steps == [DT] * 5


def test_scene_uses_session() -> None:
    scene = GameTestScene()
    scene.event_manager = EventManager
    scene.init()
    assert scene.name == "Tests"
    assert isinstance(scene.session, LevelSession) and scene.session.level.name == "Tests"


@pytest.fixture
def played(monkeypatch) -> list:
    calls = []
    for name in ("play_bgm", "play_bgs", "stop_bgm", "stop"):
        monkeypatch.setattr(AudioManager, name, classmethod(
            lambda cls, *args, _n=name, **kw: calls.append((_n, *args))))
    return calls


def _with_music(bgm, bgs) -> None:
    raw = AssetsRegistry._read("tilemap", "tests")
    AssetsRegistry.set_memory("tilemap", "tests", {**raw, "bgm": bgm, "bgs": bgs})


def test_music_follows_level(played) -> None:
    _with_music("theme", "wind")
    session = LevelSession("Tests")
    session.load()
    assert played == []             # loading at startup must stay silent
    session.enter()
    assert played == [("play_bgm", "theme"), ("play_bgs", "wind")]
    played.clear()
    session.leave()
    assert sorted(played) == [("stop", "bgs", "wind"), ("stop_bgm",)]


@pytest.mark.parametrize("silent", ["", None])
def test_no_music_no_call(played, silent) -> None:
    _with_music(silent, silent)
    session = LevelSession("Tests")
    session.load()
    session.enter()
    session.leave()
    assert played == []
