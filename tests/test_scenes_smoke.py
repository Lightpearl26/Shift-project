# -*- coding: utf-8 -*-

"""
tests.test_scenes_smoke
___________________________________________________________________________________________________
Description:
    Every scene and every transition runs the real main loop in a hidden window with
    injected keys, without exception, and draws something.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pyaudiogame as pa
import pytest
from pyvkgame import keys

# import game_libs
import game
from game_libs import transitions as T
from game_libs.assets_registry import AssetsRegistry
from game_libs.managers.audio import AudioManager
from game_libs.managers.display import DisplayManager
from game_libs.managers.event import EventManager, KeyState
from game_libs.managers.options import OptionsManager
from game_libs.managers.scene import SceneManager

pytestmark = pytest.mark.gpu
SCENES = ["Welcome", "MainMenu", "Tests", "PauseMenu", "Options", "Host", "Join"]
TRANSITIONS = {
    "fade": lambda: (T.FadeOut(200), T.FadeIn(200)),
    "particles_right": lambda: (T.DisintegrateRight(200), T.IntegrateRight(200)),
    "particles_up": lambda: (T.DisintegrateUp(200), T.IntegrateDown(200)),
    "light": lambda: tuple(T.light((300, 400)).values()),
    "hexagons": lambda: (T.LeftHexagonTransition(200), None),
    "video": lambda: (T.VideoTransition("assets/video/Shift Intro.mp4"), None),
}


@pytest.fixture(scope="module")
def game_ready(window, renderer):
    DisplayManager.init(window, renderer)
    AudioManager.init(pa.AudioSession.offline())
    AssetsRegistry.load_all_assets()
    OptionsManager._options = OptionsManager.defaults()
    SceneManager.init()
    return window


@pytest.fixture
def loop(game_ready, monkeypatch):
    monkeypatch.setattr(OptionsManager, "save", classmethod(lambda cls: None))
    yield game_ready
    for key in game_ready.keyboard.down_keys:
        game_ready.inject_key(key, down=False)
    game_ready.cancel_close()


def run(window, frames: int = 30, presses: dict[int, int] | None = None):
    """Run the main loop, pressing presses[frame] for one frame; return the last capture."""
    presses = presses or {}
    for i in range(frames):
        if i in presses:
            window.inject_key(presses[i])
        if i - 1 in presses:
            window.inject_key(presses[i - 1], down=False)
        game.run_frame()
    DisplayManager.tick()
    assert DisplayManager.begin_frame()
    SceneManager.render(DisplayManager.gfx)
    DisplayManager.gfx.end()
    return DisplayManager.renderer.end_frame(capture=True)


@pytest.mark.parametrize("scene", SCENES)
def test_every_scene_renders(loop, scene) -> None:
    SceneManager.change_scene(scene)
    img = run(loop, presses={5: keys.S, 15: keys.E})
    assert img[..., :3].std() > 0


@pytest.mark.parametrize("name", TRANSITIONS)
def test_every_transition_renders(loop, name) -> None:
    SceneManager.change_scene("MainMenu")
    out, into = TRANSITIONS[name]()
    SceneManager.change_scene("Welcome", transition_out=out, transition_in=into)
    img = run(loop, frames=50 if name == "video" else 8)  # the intro opens on black frames
    assert img[..., :3].std() > 0


def test_options_capture_key(loop) -> None:
    SceneManager.change_scene("Options")
    scene = SceneManager.get_current_scene()
    # page of Kael, keyboard, first action (UP), second slot, then capture
    run(loop, frames=8, presses={1: keys.TAB, 3: keys.D, 5: keys.E})
    assert scene.capturing
    run(loop, frames=3, presses={0: keys.K})
    assert OptionsManager.get_action_keys("UP")[1] == keys.K
    assert EventManager.key_label(keys.K) == "K"


# ----- New game ----- #
def _go(window, name: str) -> None:
    SceneManager.change_scene(name)
    run(window, 3)
    assert SceneManager.get_current_scene().name == name


def test_a_new_game_starts_with_the_introduction(loop) -> None:
    _go(loop, "MainMenu")
    SceneManager.get_scene("MainMenu").on_select("Lancer la partie")
    run(loop, 90)
    assert SceneManager.get_current_scene().name == "Host"
    SceneManager.get_scene("Host").on_select("Commencer sans attendre")
    run(loop, 90)
    session = SceneManager.get_current_scene().session
    assert session.level.name == "Introduction" and session.cinematic.name == "introduction" and not session.failed
    for _ in range(80):                 # it starts in the dark
        session.update(0.05)
    assert run(loop, 1)[..., :3].std() > 0


@pytest.mark.parametrize("name", ["Game", "Tests"])
def test_the_pause_goes_back_to_the_game_it_stopped(loop, monkeypatch, name) -> None:
    _go(loop, "MainMenu")
    _go(loop, name)
    session = SceneManager.get_current_scene().session
    level = session.level
    monkeypatch.setattr(EventManager, "get_keys", classmethod(lambda cls: {"PAUSE": KeyState.PRESSED}))
    SceneManager.get_current_scene().handle_events()
    monkeypatch.undo()
    run(loop, 90)
    assert SceneManager.get_current_scene().name == "PauseMenu"
    _go(loop, "Options")
    _go(loop, "PauseMenu")
    SceneManager.get_scene("PauseMenu").on_select("Reprendre")
    run(loop, 90)
    assert SceneManager.get_current_scene().name == name and session.level is level


def test_a_new_game_forgets_the_last_one(loop) -> None:
    _go(loop, "MainMenu")
    _go(loop, "Game")
    level = SceneManager.get_current_scene().session.level
    _go(loop, "PauseMenu")
    _go(loop, "MainMenu")
    _go(loop, "Game")
    assert SceneManager.get_current_scene().session.level is not level
