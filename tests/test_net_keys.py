# -*- coding: utf-8 -*-

"""
tests.test_net_keys
___________________________________________________________________________________________________
Description:
    The keys of Sora from one computer to the other: no press is lost, and none counts twice.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import game_libs
from game_libs.managers.event import KeyState
from game_libs.net.keys import STALE, RemoteKeys, pack
from game_libs.net.protocol import ProtocolError

PRESSED, HELD, RELEASED = KeyState.PRESSED, KeyState.HELD, KeyState.RELEASED


def follow(*messages: list[dict]) -> list[KeyState]:
    """State of JUMP at each tick, given what arrives before it."""
    keys, states = RemoteKeys(), []
    for arrived in messages:
        for one in arrived:
            keys.feed(pack(one))
        states.append(keys.tick().get("JUMP", RELEASED))
    return states


DOWN, HOLD, UP = {"JUMP": PRESSED}, {"JUMP": HELD}, {"JUMP": RELEASED}


def test_pressed_then_held_then_released() -> None:
    assert follow([DOWN], [HOLD], [HOLD], [UP]) == [PRESSED, HELD, HELD, RELEASED]


def test_a_short_press_between_two_ticks_counts_once() -> None:
    assert follow([DOWN, UP], [], []) == [PRESSED, RELEASED, RELEASED]


def test_two_presses_in_one_tick_count_twice() -> None:
    assert follow([DOWN, UP, DOWN, UP], [], [], []) == [PRESSED, RELEASED, PRESSED, RELEASED]


def test_let_go_and_pressed_again_at_once() -> None:
    assert follow([DOWN], [UP, DOWN], [HOLD], [HOLD]) == [PRESSED, RELEASED, PRESSED, HELD]


def test_a_late_message_does_not_press_again() -> None:
    assert follow([DOWN], [], [HOLD]) == [PRESSED, HELD, HELD]


def test_a_held_key_is_not_a_new_press() -> None:
    assert follow([HOLD], [HOLD]) == [HELD, HELD]
    states = follow([DOWN], *[[]] * (STALE + 2), [HOLD], [HOLD])        # the network stops for a while
    assert states.count(PRESSED) == 1 and states[-1] == HELD


def test_silence_releases_everything() -> None:
    states = follow([DOWN], *[[]] * (STALE + 2))
    assert states[STALE - 1] == HELD and states[-1] == RELEASED


def test_hammering_does_not_last() -> None:
    keys = RemoteKeys()
    for _ in range(100):
        keys.feed(pack(DOWN))
        keys.feed(pack(UP))
    states = [keys.tick().get("JUMP") for _ in range(20)]
    assert not any(states[8:])


def test_clear() -> None:
    keys = RemoteKeys()
    keys.feed(pack(DOWN))
    keys.clear()
    assert not any(keys.tick().values())


@pytest.mark.parametrize("message", [
    {"kind": "keys"}, {"kind": "keys", "held": 3, "pressed": []}, {"kind": "keys", "held": ["HACK"], "pressed": []},
    {"kind": "keys", "held": [["UP"]], "pressed": []}, {"kind": "keys", "held": [], "pressed": {"UP": 1}}])
def test_a_bad_message_is_refused(message) -> None:
    with pytest.raises(ProtocolError):
        RemoteKeys().feed(message)
