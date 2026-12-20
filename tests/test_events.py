# -*- coding: utf-8 -*-

"""
tests.test_events
___________________________________________________________________________________________________
Description:
    EventManager on pyvkgame input: keyboard by key position, gamepad by standard buttons,
    French key labels and key / button capture for the remapping screen.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest
import pyvkgame as pv
from pyvkgame import keys

# import game_libs
from game_libs import config
from game_libs.managers.event import EventManager, KeyState

pytestmark = pytest.mark.gpu
GB = pv.GamepadButton


@pytest.fixture
def em(window):
    EventManager.bind(window)
    EventManager.set_key_mapping(config.DEFAULT_KEY_BINDINGS)
    EventManager.set_gamepad_mapping(config.DEFAULT_GAMEPAD_BINDINGS)
    window.clear_virtual_gamepad(0)
    window.poll_events()
    EventManager.update(0.0)
    yield EventManager
    window.clear_virtual_gamepad(0)
    for key in window.keyboard.down_keys:
        window.inject_key(key, down=False)
    window.poll_events()
    EventManager.reset()


def step(window, *inject) -> dict:
    for call in inject:
        call()
    window.poll_events()
    EventManager.update(1 / 60)
    return EventManager.get_keys()


def test_azerty_position_defaults() -> None:
    assert keys.W in config.DEFAULT_KEY_BINDINGS["UP"] and keys.UP in config.DEFAULT_KEY_BINDINGS["UP"]
    assert keys.A in config.DEFAULT_KEY_BINDINGS["LEFT"] and keys.Q in config.DEFAULT_KEY_BINDINGS["GRAB"]


def test_key_pressed_then_held_then_released(em, window) -> None:
    assert step(window, lambda: window.inject_key(keys.W))["UP"] == KeyState.PRESSED
    assert step(window)["UP"] == KeyState.HELD
    assert step(window, lambda: window.inject_key(keys.W, down=False))["UP"] == KeyState.RELEASED


def test_substeps_do_not_repeat_pressed(em, window) -> None:
    assert step(window, lambda: window.inject_key(keys.SPACE))["JUMP"] == KeyState.PRESSED
    EventManager.update(1 / 60)
    assert EventManager.get_keys()["JUMP"] == KeyState.HELD


def test_virtual_gamepad_actions(em, window) -> None:
    state = step(window, lambda: window.set_virtual_gamepad(0, buttons=[GB.A, GB.START]))
    assert state["JUMP"] == state["ACTION"] == state["PAUSE"] == KeyState.PRESSED
    assert step(window)["JUMP"] == KeyState.HELD


def test_left_stick_moves(em, window) -> None:
    state = step(window, lambda: window.set_virtual_gamepad(0, axes=[-1.0, 0.0]))
    assert state["LEFT"] == KeyState.PRESSED and state["RIGHT"] == KeyState.RELEASED


def test_gamepad_absent_or_disconnected(em, window) -> None:
    step(window, lambda: window.set_virtual_gamepad(0, buttons=[GB.A]))
    assert step(window, lambda: window.clear_virtual_gamepad(0))["JUMP"] == KeyState.RELEASED
    state = step(window, lambda: window.inject_key(keys.SPACE))
    assert state["JUMP"] == KeyState.PRESSED and state["ACTION"] == KeyState.RELEASED


def test_key_label_arrows_and_escape() -> None:
    assert EventManager.key_label(keys.UP) == "Flèche haut"
    assert EventManager.key_label(keys.ESCAPE) == "Échap"
    assert EventManager.key_label(keys.SPACE) == "Espace"


def test_last_key_pressed(em, window) -> None:
    step(window, lambda: window.inject_key(keys.E))
    assert EventManager.last_key_pressed() == keys.E
    step(window)
    assert EventManager.last_key_pressed() is None


def test_last_button_pressed(em, window) -> None:
    step(window, lambda: window.set_virtual_gamepad(0, buttons=[GB.RIGHT_BUMPER]))
    assert EventManager.last_button_pressed() == "RIGHT_BUMPER"
    assert EventManager.button_label("RIGHT_BUMPER") == "RB"
