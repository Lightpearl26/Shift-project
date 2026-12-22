# -*- coding: utf-8 -*-

"""
tests.test_net_session
___________________________________________________________________________________________________
Description:
    What two games say to each other through a network that loses, doubles, delays and mixes.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from random import Random

# import external modules
import pytest

# import game_libs
from game_libs.net.protocol import ProtocolError
from game_libs.net.session import AGAIN, FAREWELLS, HEADER, PING, ROOM, SURE, Session


def two(other_key: bytes = b"key") -> tuple[Session, Session]:
    return Session(b"1234", b"key", True), Session(b"1234", other_key, False)


def carry(sender: Session, receiver: Session, now: float = 0.0) -> list[dict]:
    return [one for data in sender.datagrams(now) for one in receiver.receive(data)]


def test_everything_sure_arrives_once_and_in_order() -> None:
    chance, (host, guest) = Random(3), two()
    road, got, back = [], [], []
    for tick in range(600):
        now = tick * 0.05
        if tick < 300:
            host.send({"kind": "x", "n": tick})
            guest.send({"kind": "y", "n": tick})
        for sender, receiver, heard in ((host, guest, got), (guest, host, back)):
            for data in sender.datagrams(now):
                for _ in range(chance.choice((0, 1, 1, 1, 2))):         # lost, or doubled
                    road.append((now + chance.random() * 0.2, data, receiver, heard))      # late, and mixed
        for one in [one for one in road if one[0] <= now]:
            road.remove(one)
            one[3].extend(one[2].receive(one[1]))
    assert [m["n"] for m in got] == [m["n"] for m in back] == list(range(300))


def test_states_only_go_forward() -> None:
    host, guest = two()
    sent = []
    for n in range(3):
        host.send({"kind": "state", "n": n}, sure=False)
        sent.append(host.datagrams(0.0)[-1])
    assert guest.receive(sent[1]) == [{"kind": "state", "n": 1}]
    assert guest.receive(sent[0]) == guest.receive(sent[1]) == []
    assert guest.receive(sent[2]) == [{"kind": "state", "n": 2}]


def test_only_the_last_state_leaves() -> None:
    host, guest = two()
    for n in range(5):
        host.send({"kind": "state", "n": n}, sure=False)
    assert carry(host, guest) == [{"kind": "state", "n": 4}]


def test_a_large_state_is_cut_and_put_together() -> None:
    chance, (host, guest) = Random(1), two()
    message = {"kind": "state", "cells": [chance.random() for _ in range(2000)]}
    host.send(message, sure=False)
    pieces = host.datagrams(0.0)
    assert len(pieces) > 5 and max(map(len, pieces)) <= ROOM + HEADER.size
    chance.shuffle(pieces)
    assert [m for data in pieces for m in guest.receive(data)] == [message]
    host.send(message, sure=False)
    for data in host.datagrams(0.0)[1:]:            # one is lost: the next state replaces it
        assert guest.receive(data) == []
    host.send({"kind": "state"}, sure=False)
    assert carry(host, guest) == [{"kind": "state"}]


def test_what_is_not_acknowledged_is_repeated_then_not() -> None:
    host, guest = two()
    host.send({"kind": "x"})
    assert len(host.datagrams(0.0)) == 1 and host.datagrams(0.01) == [] and 0 < host.due(0.01) <= AGAIN
    again, = host.datagrams(AGAIN)
    assert guest.receive(again) == [{"kind": "x"}] and guest.due(AGAIN) == 0
    carry(guest, host, AGAIN)
    assert host.datagrams(2 * AGAIN) == [] and host.due(2 * AGAIN) > PING / 2


def test_silence_is_broken() -> None:
    host, guest = two()
    host.datagrams(0.0)
    assert carry(host, guest, PING / 2) == [] and len(host.datagrams(PING)) == 1


def test_the_end_is_said() -> None:
    host, guest = two()
    host.send({"kind": "x"})
    last = host.farewell("fini")
    assert len(last) == FAREWELLS + 1
    assert [m for data in last[:-1] for m in guest.receive(data)] == [{"kind": "x"}] and guest.over == "fini"


def test_a_false_datagram_does_not_count() -> None:
    host, guest = two(b"other")
    host.send({"kind": "x"})
    data, = host.datagrams(0.0)
    assert guest.receive(data) is None and host.receive(data) is None       # another key; one's own words
    real = two()[1]
    for changed in (b"", data[:10], data[:-1], data[:-1] + b"!", b"XX" + data[2:], data[:15] + b"\0\0\0\1" + data[19:]):
        assert real.receive(changed) is None
    assert real.receive(data) == [{"kind": "x"}]


@pytest.mark.parametrize("body", [b"oops", b"{}", b"[1]", b"[1,2]", b'["1",[]]', b'[1,[3]]', b'[1,[{"kind":3}]]'])
def test_nonsense_of_the_other_game_is_said(body) -> None:
    host, guest = two()
    with pytest.raises(ProtocolError):
        guest.receive(host._sign(SURE, body))


def test_an_old_datagram_proves_nothing() -> None:
    host, guest = two()
    host.send({"kind": "x"})
    old, = host.datagrams(0.0)
    guest.receive(old)
    assert guest.fresh
    guest.receive(old)
    assert not guest.fresh
    guest.receive(host.datagrams(PING)[0])
    assert guest.fresh


def test_a_sure_message_is_small() -> None:
    with pytest.raises(ProtocolError):
        two()[0].send({"kind": "x", "text": "a" * ROOM})
