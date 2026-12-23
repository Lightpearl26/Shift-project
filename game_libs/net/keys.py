# -*- coding: utf-8 -*-

"""
game_libs.net.keys
___________________________________________________________________________________________________
Description:
    The keys of Sora, held on one computer and used on the other, where the ticks do not fall at
    the same time: several messages may come during one, or none.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations

# import game_libs
from ..managers.event import KeyState
from .protocol import ProtocolError

ACTIONS: tuple[str, ...] = ("UP", "DOWN", "LEFT", "RIGHT", "JUMP", "ACTION", "GRAB", "SPELL", "FUSION", "PAUSE",
                            "PULSE")
STALE: int = 10             # ticks without news after which nothing is held any more
WAITING: int = 2            # presses of a key kept for the next ticks, at most


def pack(states: dict[str, KeyState]) -> dict:
    """The message telling the state of the keys at a tick."""
    return {"kind": "keys", "held": [key for key in ACTIONS if states.get(key)],
            "pressed": [key for key in ACTIONS if states.get(key) == KeyState.PRESSED]}


def asks_pause(message: dict) -> bool:
    """What a message about the pause says: True when it begins, False when it ends."""
    if not isinstance(message.get("on"), bool):
        raise ProtocolError("not a pause")
    return message["on"]


# ----- RemoteKeys class ----- #
class RemoteKeys:
    """RemoteKeys object: feed() the messages as they come, tick() gives the keys of the next tick."""

    def __init__(self) -> None:
        self.clear()

    def clear(self) -> None:
        """Nothing is held any more."""
        self._down: set[str] = set()
        self._presses: dict[str, int] = {}      # not given by tick() yet
        self._shown: set[str] = set()           # down at the last tick
        self._silence: int = 0

    def feed(self, message: dict) -> None:
        """Take a message of pack() into account."""
        held, pressed = (self._read(message.get(name)) for name in ("held", "pressed"))
        self._down, self._silence = held, 0
        for key in pressed:
            self._presses[key] = min(self._presses.get(key, 0) + 1, WAITING)

    @staticmethod
    def _read(names: object) -> set[str]:
        if not isinstance(names, list) or any(name not in ACTIONS for name in names):
            raise ProtocolError("these are not keys")
        return set(names)

    def tick(self) -> dict[str, KeyState]:
        """The keys during a tick. Each press counts once, and is let go before the next one."""
        self._silence += 1
        if self._silence > STALE:
            self.clear()
        return {key: self._tick(key) for key in ACTIONS}

    def _tick(self, key: str) -> KeyState:
        shown, waiting = key in self._shown, self._presses.get(key, 0)      # held without a press: it goes on
        if waiting and shown or not waiting and key not in self._down:
            self._shown.discard(key)
            return KeyState.RELEASED
        self._shown.add(key)
        if not waiting:
            return KeyState.HELD
        self._presses[key] = waiting - 1
        return KeyState.PRESSED
