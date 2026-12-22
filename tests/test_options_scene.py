# -*- coding: utf-8 -*-

"""
tests.test_options_scene
___________________________________________________________________________________________________
Description:
    Options screen: gamepad remapping, cancelling a capture, unavailable settings greyed out.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pyaudiogame as pa
import pytest
import pyvkgame as pv
from pyvkgame import keys

# import game_libs
import game
from game_libs.assets_registry import AssetsRegistry
from game_libs.managers.audio import AudioManager
from game_libs.managers.display import DisplayManager
from game_libs.managers.event import EventManager, KeyState
from game_libs.managers.options import OptionsManager
from game_libs.managers.scene import SceneManager

pytestmark = pytest.mark.gpu
GB = pv.GamepadButton


@pytest.fixture
def options(window, renderer, monkeypatch):
    DisplayManager.init(window, renderer)
    if AudioManager.session is None:
        AudioManager.init(pa.AudioSession.offline())
    if not SceneManager.get_scene("Options"):
        AssetsRegistry.load_all_assets()
        SceneManager.init()
    OptionsManager._options = OptionsManager.defaults()
    OptionsManager._sync_with_managers()
    monkeypatch.setattr(OptionsManager, "save", classmethod(lambda cls: None))
    SceneManager.change_scene("Options")
    yield SceneManager.get_current_scene()
    window.set_virtual_gamepad(0)
    for key in window.keyboard.down_keys:
        window.inject_key(key, down=False)
    game.run_frame()


def press(window, key=None, button=None, frames: int = 2) -> None:
    """Press a key or a gamepad button for one frame, then release it."""
    if key is not None:
        window.inject_key(key)
    if button is not None:
        window.set_virtual_gamepad(0, buttons=[button])
    game.run_frame()
    if key is not None:
        window.inject_key(key, down=False)
    window.set_virtual_gamepad(0, buttons=[])
    for _ in range(frames - 1):
        game.run_frame()


def open_row(window, section: int, row: int) -> None:
    """Enter a section and move the cursor to a row."""
    for _ in range(section):
        press(window, keys.D)
    press(window, keys.E)
    for _ in range(row):
        press(window, keys.S)


def test_remap_gamepad_button(options, window) -> None:
    open_row(window, 3, 8)  # Manette, SPELL
    press(window, button=GB.A)
    assert options.capturing
    press(window, button=GB.RIGHT_BUMPER)
    assert OptionsManager.get_gamepad_bindings()["SPELL"] == ["RIGHT_BUMPER"]
    press(window, button=GB.RIGHT_BUMPER, frames=1)
    assert EventManager.get_keys()["SPELL"] == KeyState.PRESSED


def test_each_character_has_its_own_keys(options, window) -> None:
    open_row(window, 4, 4)  # Clavier Sora, PULSE
    press(window, keys.E)
    press(window, keys.G)
    chosen = OptionsManager.get_action_keys("PULSE", "sora")
    assert chosen == [keys.G] and "PULSE" not in OptionsManager.get_key_bindings()
    press(window, keys.S)   # still the keys of Kael in the menus
    assert options.row == 5
    OptionsManager.play_as("sora")
    window.inject_key(keys.G)
    game.run_frame()
    held = EventManager.get_keys()
    OptionsManager.play_as("kael")
    window.inject_key(keys.G, down=False)
    assert held["PULSE"] and "JUMP" not in held


def test_b_and_escape_can_be_bound(options, window) -> None:
    open_row(window, 3, 6)  # Manette, ACTION
    press(window, button=GB.A)
    press(window, button=GB.B)
    assert not options.capturing and OptionsManager.get_gamepad_bindings()["ACTION"] == ["B"]
    press(window, keys.Q)  # GRAB: back to the sections
    press(window, keys.A)
    open_row(window, 0, 6)  # Clavier, ACTION
    press(window, keys.E)
    press(window, keys.ESCAPE)
    assert not options.capturing and OptionsManager.get_action_keys("ACTION") == [keys.ESCAPE]


def test_cancel_remap_keeps_binding(options, window, monkeypatch) -> None:
    open_row(window, 3, 8)  # Manette, SPELL
    press(window, button=GB.A)
    press(window, keys.ESCAPE)  # a key cancels a button capture
    assert not options.capturing and OptionsManager.get_gamepad_bindings()["SPELL"] == ["X"]
    press(window, button=GB.A)
    assert options.capturing
    options.update(5.0)  # nothing pressed for 5 s
    assert not options.capturing and OptionsManager.get_gamepad_bindings()["SPELL"] == ["X"]


def test_back_removes_binding(options, window) -> None:
    open_row(window, 3, 8)
    press(window, button=GB.DPAD_RIGHT)  # empty slot: add Y
    press(window, button=GB.A)
    press(window, button=GB.Y)
    assert OptionsManager.get_gamepad_bindings()["SPELL"] == ["X", "Y"]
    press(window, button=GB.BACK)  # removes the selected binding, no capture
    assert not options.capturing and OptionsManager.get_gamepad_bindings()["SPELL"] == ["X"]


def test_dlss_greyed_when_unavailable(options, window, monkeypatch) -> None:
    monkeypatch.setattr(DisplayManager, "dlss_available", classmethod(lambda cls: False))
    open_row(window, 1, 7)  # Affichage, DLSS
    assert not options.row_enabled(options.current_row)
    press(window, keys.D)
    assert OptionsManager.get("dlss") is False


def test_value_labels_tell_false_from_zero() -> None:
    from game_libs.scenes.options import value_label
    assert (value_label(False), value_label(0), value_label(60)) == ("Non", "illimite", "60")
