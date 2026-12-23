# -*- coding: utf-8 -*-

"""
tests.test_net_relay
___________________________________________________________________________________________________
Description:
    Two players who meet through our server, and what the server does with strangers.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import socket
from threading import Thread
from time import monotonic

# import external modules
import pytest

# import game_libs
from game_libs.net import link as net
from game_libs.net import relay as tunnels
from game_libs.net.doorway import Doorway
from game_libs.net.link import Listener, join
from game_libs.net.share import make_room, read_room
from server import relay as server
from server.relay import Relay

from .test_net_link import received, soon


def started(port: int = 0) -> tuple[Relay, Thread]:
    one = Relay(port, address="127.0.0.1")
    thread = Thread(target=one.run, daemon=True)
    thread.start()
    return one, thread


@pytest.fixture
def relay(monkeypatch):
    one, thread = started()
    monkeypatch.setattr(tunnels, "RELAY_ADDRESS", "127.0.0.1")
    monkeypatch.setattr(tunnels, "RELAY_PORT", one.port)
    monkeypatch.setattr(net, "PORT", 9)                 # nobody in the house: only the relay is left
    yield one
    one.close()
    thread.join(3)


@pytest.fixture
def game(relay):
    """(listener, doorway) of a game that waits on the relay."""
    listener = Listener(0, local=True)
    listener.code = None
    way = Doorway(listener.port, listener.allow, None, listener.add)
    soon(lambda: way.code, 5)
    yield listener, way
    way.close()
    listener.close()


def test_both_ways_through_the_relay(relay, game) -> None:
    listener, way = game
    assert len(way.code) == 9 and way.outside and way.relayed and [*relay.rooms] == [read_room(way.code)]
    guest = join(way.code)
    host = soon(listener.accept, 4)
    soon(lambda: guest.alive)
    for i in range(50):
        host.send({"kind": "a", "i": i})
        guest.send({"kind": "b", "i": i})
    host.send({"kind": "big", "text": "".join(chr(33 + i * i % 90) for i in range(20000))}, sure=False)
    assert [m["i"] for m in received(guest, 51) if m["kind"] == "a"] == [*range(50)]
    assert [m["i"] for m in received(host, 50)] == [*range(50)]


def test_the_last_words_pass_and_the_room_closes(relay, game) -> None:
    listener, way = game
    guest = join(way.code)
    soon(listener.accept, 4)
    soon(lambda: guest.alive)
    way.close()
    listener.close()
    soon(lambda: guest.reason)
    assert guest.reason == net.OVER
    soon(lambda: not relay.rooms)


def test_the_server_may_start_again_during_a_game(relay, game) -> None:
    listener, way = game
    guest = join(way.code)
    host = soon(listener.accept, 4)
    soon(lambda: guest.alive)
    room = relay.rooms.pop(read_room(way.code))         # it has forgotten everything
    relay._tokens.clear()
    relay._hosts.clear()
    soon(lambda: room.number in relay.rooms, 4)
    host.send({"kind": "a"})
    guest.send({"kind": "b"})
    assert received(guest, 1, 4) and received(host, 1, 4) and guest.alive and host.alive


def test_the_right_room_without_the_secret(relay, game) -> None:
    listener, way = game
    other = way.code
    while other == way.code:
        other = make_room(read_room(way.code))
    guest = join(other)
    soon(lambda: guest.reason, 5)
    assert guest.reason == net.WRONG_CODE and listener.accept() is None


def test_what_goes_wrong_is_told_apart(relay, monkeypatch) -> None:
    monkeypatch.setattr(net, "ARRIVAL", 0.8)
    gone = join(make_room(5))
    soon(lambda: gone.reason)
    monkeypatch.setattr(tunnels, "RELAY_PORT", 9)
    silent = join(make_room(5))
    soon(lambda: silent.reason)
    monkeypatch.setattr(tunnels, "RELAY_ADDRESS", "")
    none = join(make_room(5))
    soon(lambda: none.reason)
    assert (gone.reason, silent.reason, none.reason) == (net.WRONG_CODE, net.NO_RELAY, net.NO_RELAY)


def test_without_the_server_the_box_is_asked(relay, monkeypatch) -> None:
    monkeypatch.setattr(tunnels, "RELAY_PORT", 9)
    monkeypatch.setattr(tunnels, "PATIENCE", 0.3)
    monkeypatch.setattr("game_libs.net.doorway.own_address", lambda family=None: "192.168.1.24")
    way = Doorway(1234, six=None, carry=lambda tunnel: pytest.fail("a tunnel"))
    soon(lambda: way.code, 5)
    assert len(way.code) == 6 and not way.relayed
    way.close()


def test_a_tunnel_that_comes_too_late_is_closed(relay, game) -> None:
    listener, way = game
    way.close()
    listener.close()
    soon(lambda: listener._wire._closed)
    late = tunnels.HostTunnel()
    listener.add(late)
    assert late.fileno() == -1


# ----- Strangers ----- #
class Net:
    """A place that keeps what it is sent."""

    def __init__(self, name: str = "82.64.12.9", port: int = 4000) -> None:
        self.got, self.place = [], (self, (name, port))

    def sendto(self, data, _) -> None:
        self.got.append(data)


def opening(who: Net, token: bytes, relay: Relay, now: float = 0.0, wish: int = server.ANY) -> bytes:
    """Open a room as a host does; the last answer."""
    cookie = bytes(16)
    for _ in range(2):
        relay.take((server.MAGIC + b"O" + token + cookie + wish.to_bytes(3)).ljust(64, b"\0"), who.place, now)
        cookie = who.got[-1][4:]
    return who.got[-1]


@pytest.fixture
def alone():
    one = Relay(0, most=5, by_address=2, address="127.0.0.1")
    yield one
    one.close()
    one.run()


def test_never_more_is_answered_than_was_asked(alone) -> None:
    who = Net()
    for data in (b"", b"SR1", b"SR1O", b"SR1Oabc", b"SR1G\0\0", b"SR1G\0\0\5", b"SR1H\0\0\0\1", b"SR1Z" + b"a" * 90,
                 b"SR1B" + b"a" * 16, b"GET / HTTP/1.1"):
        alone.take(data, who.place, 0.0)
    assert who.got == []
    for data in (b"SR1G\0\0\5x", (b"SR1O").ljust(64, b"\0"), b"SR1H\0\0\0\1x"):
        alone.take(data, who.place, 0.0)
        assert len(who.got.pop()) <= len(data)
    assert not alone.rooms                              # it has not proved where it is


def test_a_cookie_is_only_good_for_its_place(alone) -> None:
    one, other = Net(), Net("9.9.9.9")
    alone.take(b"SR1O".ljust(64, b"\0"), one.place, 0.0)
    alone.take(b"SR1O" + b"t" * 16 + one.got[-1][4:] + bytes(28), other.place, 0.0)
    assert other.got[-1][3:4] == b"C" and not alone.rooms


def test_rooms_are_counted(alone) -> None:
    for i in range(3):
        opening(Net(port=4000 + i), bytes([i]) * 16, alone)
    assert len(alone.rooms) == 2                        # by one Internet connection
    for i in range(9):
        opening(Net(f"8.8.8.{i}"), bytes([i + 9]) * 16, alone)
    assert len(alone.rooms) == 5


def test_silent_ones_are_forgotten(alone) -> None:
    host, guest = Net(), Net("9.9.9.9")
    room = opening(host, b"t" * 16, alone)[-3:]
    alone.take(b"SR1G" + room + b"hello", guest.place, 0.0)
    assert host.got[-1][:4] == b"SR1F" and host.got[-1][8:] == b"hello"
    alone._cleaned = -9.0
    alone.clean(40.0)
    assert len(alone.rooms) == 1 and not next(iter(alone.rooms.values())).guests
    alone.clean(50.0)
    assert not alone.rooms and not alone._tokens and not alone._hosts


def test_guests_neither_pile_up_nor_flood(alone) -> None:
    host = Net()
    room = opening(host, b"t" * 16, alone)[-3:]
    for i in range(100):
        alone.take(b"SR1G" + room + b"x", Net(port=i + 1).place, i / 100)
    assert len(next(iter(alone.rooms.values())).guests) == server.GUESTS
    host.got.clear()
    loud = Net("7.7.7.7")
    for _ in range(3000):
        alone.take(b"SR1G" + room + b"x" * 1000, loud.place, 1.0)
    assert len(host.got) == server.BURST // 1000
    alone.take(b"SR1G" + room + b"x", Net("6.6.6.6").place, 1.0)       # another one is still heard
    assert len(host.got) == server.BURST // 1000 + 1


def test_a_host_moved_by_its_router_keeps_its_room(alone) -> None:
    before, after = Net(), Net(port=5000)
    room = opening(before, b"t" * 16, alone)
    assert opening(after, b"t" * 16, alone) == room and len(alone.rooms) == 1
    alone.take(b"SR1G" + room[-3:] + b"x", Net("9.9.9.9").place, 0.0)
    assert after.got[-1][3:4] == b"F"


def test_the_check(relay) -> None:
    assert server.check("127.0.0.1", relay.port)
    start = monotonic()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as nobody:
        nobody.bind(("127.0.0.1", 0))
        assert not server.check("127.0.0.1", nobody.getsockname()[1]) and monotonic() - start < 5


def test_both_sides_speak_alike() -> None:
    assert (tunnels.MAGIC, tunnels.ANY, tunnels.TOKEN, tunnels.COOKIE, tunnels.CALL) == (
        server.MAGIC, server.ANY, server.TOKEN, server.COOKIE, server.CALL)
