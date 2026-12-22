# -*- coding: utf-8 -*-

"""
tests.test_net_link
___________________________________________________________________________________________________
Description:
    The link between two games, on this computer: what it carries, who is refused, how it ends.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import socket
import struct
from time import monotonic, sleep

# import external modules
import pytest

# import game_libs
from game_libs.net import link as net
from game_libs.net.link import Link, Listener, connect
from game_libs.net.protocol import encode


def soon(test, limit: float = 2.0):
    """Wait until something is true, and give it back."""
    end = monotonic() + limit
    while not (found := test()):
        assert monotonic() < end, "it never happens"
        sleep(0.005)
    return found


@pytest.fixture
def listener():
    one = Listener(0, local=True)
    yield one
    one.close()


def pair(listener: Listener, delay: float = 0.0) -> tuple[Link, Link]:
    """(that of the host, that of the guest)"""
    guest = connect("127.0.0.1", listener.port, delay)
    host = soon(listener.accept)
    soon(lambda: guest.alive)
    return host, guest


def received(link: Link, count: int) -> list[dict]:
    got = []
    soon(lambda: got.extend(link.poll()) or len(got) >= count)
    return got


def test_both_ways_in_order(listener) -> None:
    host, guest = pair(listener)
    sent = [{"kind": "x", "n": n} for n in range(200)]
    for message in sent:
        host.send(message)
        guest.send(message)
    assert received(host, 200) == received(guest, 200) == sent


def test_a_second_player_is_refused(listener) -> None:
    host, guest = pair(listener)
    late = connect("127.0.0.1", listener.port)
    soon(lambda: late.reason)
    assert late.reason == "La partie est deja complete" and not late.alive and not late.connecting
    assert host.alive and guest.alive and listener.accept() is None


def test_another_version_is_refused(listener) -> None:
    listener.files = "other"
    guest = connect("127.0.0.1", listener.port)
    soon(lambda: guest.reason)
    assert guest.reason == "Les deux jeux n'ont pas la meme version" and listener.accept() is None


def test_nobody_there(listener) -> None:
    port = listener.port
    listener.close()
    guest = connect("127.0.0.1", port)
    assert guest.connecting and not guest.alive
    soon(lambda: guest.reason, 5)
    assert guest.reason == "Aucune partie a cette adresse" and not guest.connecting


def test_an_address_that_is_none() -> None:
    guest = connect("pas une adresse", 1)
    soon(lambda: guest.reason, 5)
    assert guest.reason == "Aucune partie a cette adresse"


def test_closing_says_why(listener) -> None:
    host, guest = pair(listener)
    guest.send({"kind": "x"})                   # not read by the host
    host.close("La partie est terminee")
    soon(lambda: guest.reason)
    assert guest.reason == "La partie est terminee" and not guest.alive and not host.alive
    guest.send({"kind": "x"})                   # nobody is there: nothing happens


def test_what_was_sent_before_closing_arrives(listener) -> None:
    host, guest = pair(listener, delay=0.1)
    for n in range(50):
        guest.send({"kind": "x", "n": n})
    guest.close()
    assert len(received(host, 50)) == 50
    soon(lambda: not host.alive)


def test_a_cut_is_seen(listener) -> None:
    host, guest = pair(listener)
    guest._socket.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("hh", 1, 0))
    guest._socket.close()                       # as when the game is killed
    soon(lambda: not host.alive)
    assert host.reason == "La connexion est perdue"


def test_silence_is_a_cut(listener, monkeypatch) -> None:
    host, guest = pair(listener)
    monkeypatch.setattr(net, "PING", 60.0)
    monkeypatch.setattr(net, "SILENCE", 0.3)
    soon(lambda: not host.alive and not guest.alive)
    assert host.reason == "La connexion est perdue"


def test_a_quiet_link_lives(listener, monkeypatch) -> None:
    monkeypatch.setattr(net, "PING", 0.05)
    host, guest = pair(listener)
    sleep(0.1)
    monkeypatch.setattr(net, "SILENCE", 0.4)
    sleep(1)
    assert host.alive and guest.alive and host.poll() == [] == guest.poll()


@pytest.mark.parametrize("data", [b"GET / HTTP/1.1\r\n\r\n", encode({"kind": "keys"}), encode({"kind": "hello"}),
                                  encode({"kind": "hello", "version": [], "files": {}})])
def test_a_stranger_is_dropped(listener, data) -> None:
    with socket.create_connection(("127.0.0.1", listener.port)) as stranger:
        stranger.settimeout(2)
        stranger.sendall(data)
        try:
            while stranger.recv(1000):
                pass
        except ConnectionError:
            pass
    assert listener.accept() is None
    pair(listener)


def test_a_bad_message_ends_the_link(listener) -> None:
    host, guest = pair(listener)
    guest._socket.sendall(b"\xff" * 8)
    soon(lambda: not host.alive and not guest.alive)
    assert host.reason == "La connexion est perdue"


def test_a_guest_can_come_back(listener) -> None:
    host, guest = pair(listener)
    guest.close()
    soon(lambda: not host.alive)
    again, back = pair(listener)
    assert again is not host and again.alive and back.alive


def test_send_never_waits(listener) -> None:
    raw = socket.create_connection(("127.0.0.1", listener.port))
    raw.sendall(encode({"kind": "hello", "version": net.VERSION, "files": listener.files}))
    host = soon(listener.accept)
    start = monotonic()
    for n in range(2000):
        host.send({"kind": "x", "text": "a" * 1000})
    assert monotonic() - start < 0.5
    raw.close()


def test_what_nobody_reads_does_not_pile_up(listener) -> None:
    host, guest = pair(listener)
    for n in range(net.WAITING + 100):
        guest.send({"kind": "x", "n": n})
    soon(lambda: host._inbox and host._inbox[-1]["n"] == net.WAITING + 99)
    kept = host.poll()
    assert len(kept) == net.WAITING and kept[-1]["n"] == net.WAITING + 99


def test_a_busy_port_is_said(listener) -> None:
    with pytest.raises(OSError):
        Listener(listener.port, local=False)
