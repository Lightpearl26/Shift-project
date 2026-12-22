# -*- coding : utf-8 -*-
#pylint: disable=broad-except, invalid-name

"""
game_libs.managers.event
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 2.0
___________________________________________________________________________________________________
Description:
    This module manages event functionalities for the game,
    it reads the pyvkgame keyboard and first gamepad, translates them into game actions
    and runs the game timers.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import needed built-in modules
from __future__ import annotations
from enum import IntFlag, auto

# import external modules
import pyvkgame as pv
from pyvkgame import keys

# import config
from .. import config

# import logger
from .. import logger

GB = pv.GamepadButton
STICK_THRESHOLD: float = 0.5
_STICK = {"LEFT": (0, -1), "RIGHT": (0, 1), "UP": (1, -1), "DOWN": (1, 1)}  # axis, sign
_KEY_LABELS: dict[int, str] = {
    keys.UP: "Fleche haut", keys.DOWN: "Fleche bas", keys.LEFT: "Fleche gauche",
    keys.RIGHT: "Fleche droite", keys.ESCAPE: "Echap", keys.SPACE: "Espace",
    keys.ENTER: "Entree", keys.TAB: "Tab", keys.BACKSPACE: "Retour arriere",
    keys.DELETE: "Suppr", keys.LEFT_SHIFT: "Maj gauche", keys.RIGHT_SHIFT: "Maj droite",
    keys.LEFT_CONTROL: "Ctrl gauche", keys.RIGHT_CONTROL: "Ctrl droite",
    keys.LEFT_ALT: "Alt", keys.RIGHT_ALT: "Alt Gr", keys.INSERT: "Inser",
    keys.PAGE_UP: "Page haut", keys.PAGE_DOWN: "Page bas", keys.HOME: "Debut", keys.END: "Fin",
    **{getattr(keys, f"F{i}"): f"F{i}" for i in range(1, 13)},
}
_BUTTON_LABELS: dict[str, str] = {
    "LEFT_BUMPER": "LB", "RIGHT_BUMPER": "RB", "LEFT_THUMB": "L3", "RIGHT_THUMB": "R3",
    "DPAD_UP": "Croix haut", "DPAD_DOWN": "Croix bas", "DPAD_LEFT": "Croix gauche",
    "DPAD_RIGHT": "Croix droite", "START": "Start", "BACK": "Select", "GUIDE": "Guide",
}


# ------ KeyState enum ----- #
class KeyState(IntFlag):
    """
    KeyState enum to handle key states.
    """
    RELEASED = 0
    PRESSED = auto()
    HELD = auto()


# ----- EventManager class ----- #
class EventManager:
    """
    EventManager class to handle events.

    An action is PRESSED on the first update() where one of its keys, buttons or stick
    directions is down, HELD while one stays down and RELEASED otherwise: update() may run
    several times per frame (logic substeps) without repeating PRESSED.
    """
    KEY_DELETE: int = keys.DELETE  # removes a binding during a key capture
    KEY_SWAP: int = keys.F2        # directs Sora or Kael, when testing alone
    KEY_VALID: int = keys.ENTER    # these three: while typing a text, where the actions are letters
    KEY_BACK: int = keys.ESCAPE
    KEY_ERASE: int = keys.BACKSPACE
    window: pv.Window | None = None
    key_states: dict[str, KeyState] = {}
    _keys: dict[str, tuple[int, ...]] = {}
    _buttons: dict[str, tuple[GB, ...]] = {}
    _down: set[str] = set()
    pad_in_use: bool = False       # the gamepad was used last, and not the keyboard

    # name: (time_left, duration, repeat, paused)
    _timers: dict[str, tuple[float, float, bool, bool]] = {}
    _triggered: set[str] = set()  # timers triggered this frame
    _paused: bool = False  # pause all timers

    # - mapping methods
    @classmethod
    def bind(cls, window: pv.Window) -> None:
        """Read input from this window."""
        cls.window = window

    @classmethod
    def set_key_mapping(cls, mapping: dict[str, list[int]]) -> None:
        """
        Set the keyboard mapping.

        Args:
            - mapping (dict[str, list[int]]): Action name -> pyvkgame key codes.
        """
        if any(not isinstance(k, int) or k < 0 for ks in mapping.values() for k in ks):
            raise KeyError("Invalid key codes in key mapping")
        cls._keys = {action: tuple(ks) for action, ks in mapping.items()}
        logger.info("[EventManager] Key mapping updated")

    @classmethod
    def use(cls, keys: dict[str, list[int]], buttons: dict[str, list[str]]) -> None:
        """Change both mappings during a game: what is already held is not a new press."""
        cls.set_key_mapping(keys)
        cls.set_gamepad_mapping(buttons)
        if cls.window is not None:
            cls._down = cls._read()

    @classmethod
    def set_gamepad_mapping(cls, mapping: dict[str, list[str]]) -> None:
        """
        Set the gamepad mapping.

        Args:
            - mapping (dict[str, list[str]]): Action name -> GamepadButton names.
        """
        cls._buttons = {action: tuple(GB[b] for b in btns if b in GB.__members__)
                        for action, btns in mapping.items()}
        logger.info("[EventManager] Gamepad mapping updated")

    # - labels and capture (remapping screen)
    @staticmethod
    def key_label(code: int) -> str:
        """Printable name of a key, as written on the player's keyboard."""
        return _KEY_LABELS.get(code) or pv.key_name(code).upper() or f"#{code}"

    @staticmethod
    def button_label(name: str) -> str:
        """Printable name of a gamepad button."""
        return _BUTTON_LABELS.get(name, name)

    @classmethod
    def label_of(cls, action: str, pad: bool | None = None) -> str:
        """What the player presses for an action: a button when pad is True or a gamepad is plugged in, else a key."""
        buttons, codes = cls._buttons.get(action), cls._keys.get(action)
        if buttons and (cls.window.gamepad(0).connected if pad is None else pad):
            return cls.button_label(buttons[0].name)
        return cls.key_label(codes[0]) if codes else "?"

    @classmethod
    def last_key_pressed(cls) -> int | None:
        """First key that went down this frame, if any."""
        return next((e.key for e in cls.window.events if e.type == pv.EventType.KEY_DOWN), None)

    @classmethod
    def last_button_pressed(cls) -> str | None:
        """Name of a gamepad button that went down this frame, if any."""
        pad = cls.window.gamepad(0)
        if pad.connected:
            return next((b.name for b in GB if pad.pressed(b)), None)
        return None

    # - texts
    @classmethod
    def typed(cls) -> str:
        """What was typed this frame, or pasted with Ctrl + V."""
        board = cls.window.keyboard
        if board.pressed(keys.V) and (board.down(keys.LEFT_CONTROL) or board.down(keys.RIGHT_CONTROL)):
            return cls.window.clipboard or ""
        return "".join(e.text for e in cls.window.events if e.type == pv.EventType.TEXT)

    @classmethod
    def keys_down(cls) -> list[int]:
        """The keys that went down this frame, or repeat."""
        return [e.key for e in cls.window.events if e.type in (pv.EventType.KEY_DOWN, pv.EventType.KEY_REPEAT)]

    @classmethod
    def nothing_held(cls) -> bool:
        """No key of the keyboard is down."""
        return not cls.window.keyboard.down_keys

    @classmethod
    def copy(cls, text: str) -> None:
        """Put a text in the clipboard."""
        cls.window.clipboard = text

    # - timer IO methods
    @classmethod
    def add_timer(cls, name: str, duration: float, repeat: bool = False) -> None:
        """
        Add a new timer.

        Args:
            - name (str): Name of the timer.
            - duration (float): Duration of the timer in seconds.
            - repeat (bool): Whether the timer should repeat.
        """
        cls._timers[name] = (duration, duration, repeat, False)
        logger.info(f"[EventManager] Timer '{name}' added: duration {duration}s, repeat={repeat}")

    @classmethod
    def kill_timer(cls, name: str) -> None:
        """Kill a timer."""
        if cls._timers.pop(name, None) is None:
            logger.warning(f"[EventManager] Timer '{name}' not found to kill")

    @classmethod
    def has_timer(cls, name: str) -> bool:
        """Check if a timer exists."""
        return name in cls._timers

    @classmethod
    def pause_timers(cls) -> None:
        """Pause all timers."""
        cls._paused = True

    @classmethod
    def resume_timers(cls) -> None:
        """Resume all timers."""
        cls._paused = False

    @classmethod
    def _set_timer_paused(cls, name: str, paused: bool) -> None:
        if name in cls._timers:
            cls._timers[name] = (*cls._timers[name][:3], paused)
        else:
            logger.warning(f"[EventManager] Timer '{name}' not found")

    @classmethod
    def pause_timer(cls, name: str) -> None:
        """Pause a specific timer by name."""
        cls._set_timer_paused(name, True)

    @classmethod
    def resume_timer(cls, name: str) -> None:
        """Resume a specific paused timer."""
        cls._set_timer_paused(name, False)

    # - update method
    @classmethod
    def _read(cls) -> set[str]:
        """The actions whose key, button or stick direction is down."""
        kb, pad = cls.window.keyboard, cls.window.gamepad(0)
        stick = pad.left_stick if pad.connected else (0.0, 0.0)
        down: set[str] = set()
        for action, codes in cls._keys.items():
            btns = cls._buttons.get(action, ()) if pad.connected else ()
            axis = _STICK.get(action)
            if (any(kb.down(k) for k in codes) or any(pad.down(b) for b in btns)
                    or (axis is not None and stick[axis[0]] * axis[1] > STICK_THRESHOLD)):
                down.add(action)
        return down

    @classmethod
    def update(cls, dt: float) -> None:
        """Update the action states and the timers."""
        down = cls._read()
        states = {action: (KeyState.HELD if action in cls._down else KeyState.PRESSED)
                  if action in down else KeyState.RELEASED for action in cls._keys}
        cls._down, cls.key_states = down, states
        if cls.last_key_pressed() is not None:
            cls.pad_in_use = False
        elif cls.last_button_pressed() is not None or KeyState.PRESSED in states.values():
            cls.pad_in_use = cls.window.gamepad(0).connected

        cls._triggered.clear()
        for name, (left, duration, repeat, paused) in list(cls._timers.items()):
            if not cls._paused and not paused:
                left -= dt
            if left > 0:
                cls._timers[name] = (left, duration, repeat, paused)
                continue
            cls._triggered.add(name)
            if repeat:
                cls._timers[name] = (duration, duration, repeat, paused)
            else:
                del cls._timers[name]

    # - state access methods
    @classmethod
    def get_keys(cls) -> dict[str, KeyState]:
        """Get the current action states."""
        return cls.key_states

    @classmethod
    def get_timer(cls, name: str) -> bool:
        """Check if a timer was triggered this frame."""
        return name in cls._triggered

    @classmethod
    def get_timer_remaining(cls, name: str) -> float | None:
        """Remaining time of a timer in seconds, or None if it does not exist."""
        timer = cls._timers.get(name)
        return timer[0] if timer else None

    # - reset method
    @classmethod
    def reset(cls) -> None:
        """Reset the EventManager to its initial state."""
        cls.key_states = {}
        cls._down.clear()
        cls._timers.clear()
        cls._triggered.clear()
        cls._paused = False
        logger.info("[EventManager] Reset to initial state")


EventManager.set_key_mapping(config.DEFAULT_KEY_BINDINGS)
EventManager.set_gamepad_mapping(config.DEFAULT_GAMEPAD_BINDINGS)
