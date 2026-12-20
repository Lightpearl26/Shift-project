# -*- coding: utf-8 -*-

"""
tests.test_display
___________________________________________________________________________________________________
Description:
    DisplayManager on pyvkgame and the main loop of game.py.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import game_libs
import game
from game_libs.managers.audio import AudioManager
from game_libs.managers.display import DisplayManager
from game_libs.managers.scene import SceneManager

pytestmark = pytest.mark.gpu


@pytest.fixture
def dm(window, renderer):
    DisplayManager.init(window, renderer)
    yield DisplayManager
    window.cancel_close()


def test_request_quit(dm) -> None:
    dm.request_quit()
    assert dm.should_close()


def test_tick_measures_dt(dm) -> None:
    dm.tick()
    dm.tick()
    assert 0.0 <= dm.get_delta_time() < 0.5


def test_minimized_skips_render(dm, monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(DisplayManager, "begin_frame", classmethod(lambda cls: False))
    monkeypatch.setattr(SceneManager, "render", classmethod(lambda cls, gfx: calls.append("render")))
    monkeypatch.setattr(SceneManager, "update", classmethod(lambda cls, dt: None))
    monkeypatch.setattr(SceneManager, "handle_events", classmethod(lambda cls: None))
    monkeypatch.setattr(AudioManager, "update", classmethod(lambda cls: calls.append("audio")))
    sleeps = []
    monkeypatch.setattr(game, "sleep", sleeps.append)
    game.run_frame()
    assert calls == ["audio"] and sleeps  # idles instead of spinning a CPU core


def test_frame_renders_scene(dm, monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(SceneManager, "render", classmethod(lambda cls, gfx: calls.append(gfx)))
    monkeypatch.setattr(SceneManager, "update", classmethod(lambda cls, dt: None))
    monkeypatch.setattr(SceneManager, "handle_events", classmethod(lambda cls: None))
    monkeypatch.setattr(AudioManager, "update", classmethod(lambda cls: None))
    game.run_frame()
    assert calls == [dm.gfx]
