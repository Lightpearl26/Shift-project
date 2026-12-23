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
from time import monotonic, sleep

# import external modules
import pytest

# import game_libs
from game_libs import logger
from game_libs.net import link as net
from game_libs.net import session
from game_libs.net.link import Link, Listener, connect, join
from game_libs.net.share import CodeError, make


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


def pair(listener: Listener, delay: float = 0.0, loss: float = 0.0) -> tuple[Link, Link]:
    """(that of the host, that of the guest)"""
    guest = connect("127.0.0.1", listener.port, delay, loss)
    host = soon(listener.accept, 4)
    soon(lambda: guest.alive, 4)
    return host, guest


def received(link: Link, count: int, limit: float = 2.0) -> list[dict]:
    got = []
    soon(lambda: got.extend(link.poll()) or len(got) >= count, limit)
    return got


def test_both_ways_in_order(listener) -> None:
    host, guest = pair(listener)
    sent = [{"kind": "x", "n": n} for n in range(200)]
    for message in sent:
        host.send(message)
        guest.send(message)
    assert received(host, 200) == received(guest, 200) == sent


def test_a_bad_network_loses_nothing_sure(listener) -> None:
    host, guest = pair(listener, delay=0.05, loss=0.2)
    for n in range(40):
        guest.send({"kind": "x", "n": n})
        host.send({"kind": "state", "n": n}, sure=False)
        sleep(0.02)
    assert [m["n"] for m in received(host, 40, 4)] == list(range(40))
    states = [m["n"] for m in guest.poll()]
    assert states == sorted(set(states)) and len(states) > 10


def test_a_second_player_is_refused(listener, monkeypatch) -> None:
    host, guest = pair(listener)
    monkeypatch.setattr(net, "SILENCE", 2.5)            # it hopes the first one is only a link that was cut
    late = connect("127.0.0.1", listener.port)
    soon(lambda: late.reason, 8)
    assert late.reason == "La partie est deja complete" and not late.alive and not late.connecting
    assert host.alive and guest.alive and listener.accept() is None


def test_another_version_is_refused(listener) -> None:
    listener.files = "other"
    guest = connect("127.0.0.1", listener.port)
    soon(lambda: guest.reason)
    assert guest.reason == "Les deux jeux n'ont pas la meme version" and listener.accept() is None


def test_nobody_there(monkeypatch) -> None:
    monkeypatch.setattr(net, "ARRIVAL", 0.6)
    guest = connect("127.0.0.1", 9)
    assert guest.connecting and not guest.alive
    soon(lambda: guest.reason)
    assert guest.reason == "Aucune partie ne repond" and not guest.connecting


def test_an_address_that_is_none() -> None:
    guest = connect("pas une adresse", 1)
    soon(lambda: guest.reason, 5)
    assert guest.reason == "Aucune partie ne repond"


def test_giving_up_while_calling() -> None:
    guest = connect("127.0.0.1", 9)
    guest.close()
    guest.wait(1)
    assert guest.reason and not guest.connecting


def test_closing_says_why(listener) -> None:
    host, guest = pair(listener)
    host.close("La partie est terminee")
    assert not host.alive
    soon(lambda: guest.reason)
    assert guest.reason == "La partie est terminee" and not guest.alive
    guest.send({"kind": "x"})                   # nobody is there: nothing happens


def test_the_end_is_said_whenever_it_comes(listener, monkeypatch) -> None:
    """close() while the thread is sending something else."""
    host, guest = pair(listener)
    send = host._session.datagrams

    def interrupted(now: float) -> list[bytes]:
        monkeypatch.setattr(host._session, "datagrams", send)
        host.close("La partie est terminee")
        return send(now)

    monkeypatch.setattr(host._session, "datagrams", interrupted)
    host._ring()
    soon(lambda: guest.reason)
    assert guest.reason == "La partie est terminee"


def test_what_was_sent_before_closing_arrives(listener) -> None:
    host, guest = pair(listener, delay=0.05)
    for n in range(20):
        guest.send({"kind": "x", "n": n})
    guest.close()
    assert len(received(host, 20)) == 20
    soon(lambda: not host.alive)


def test_silence_is_a_cut(listener, monkeypatch) -> None:
    host, guest = pair(listener)
    monkeypatch.setattr(session, "PING", 60.0)
    monkeypatch.setattr(net, "SILENCE", 0.3)
    host.send({"kind": "x"})                    # both threads see the new times
    guest.send({"kind": "x"})
    soon(lambda: host.reason and guest.reason)
    assert host.reason == guest.reason == "La connexion est perdue"


def test_a_quiet_link_lives(listener, monkeypatch) -> None:
    monkeypatch.setattr(session, "PING", 0.05)
    host, guest = pair(listener)
    sleep(0.1)
    monkeypatch.setattr(net, "SILENCE", 0.4)
    sleep(0.8)
    assert host.alive and guest.alive and host.poll() == [] == guest.poll()


def test_strangers_change_nothing(listener) -> None:
    host, guest = pair(listener)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as stranger:
        for data in (b"", b"GET / HTTP/1.1", b"ShM1234" + b"\0" * 40, b"ShM" + host._session.id + b"\0" * 40,
                     b"ShA{}", b"ShH[1]", b'ShA{"nonce":"a","question":"b"}', b"\xff" * 1500, b'ShB' + host._session.id):
            stranger.sendto(data, ("127.0.0.1", listener.port))
        stranger.settimeout(0.2)
        with pytest.raises(OSError):            # not a word
            stranger.recv(2000)
    guest.send({"kind": "x"})
    assert received(host, 1) and host.alive and guest.alive


def test_never_more_is_answered_than_was_asked(listener) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as stranger:
        stranger.settimeout(1)
        hello = net._write(net.HELLO, nonce="a" * 32)
        stranger.sendto(hello, ("127.0.0.1", listener.port))
        assert len(stranger.recv(2000)) <= len(hello)


def test_a_guest_can_come_back(listener) -> None:
    host, guest = pair(listener)
    guest.close()
    soon(lambda: host.reason)
    again, back = pair(listener)
    assert again is not host and again.alive and back.alive


def test_coming_back_before_the_cut_is_seen(listener, monkeypatch) -> None:
    host, guest = pair(listener)
    monkeypatch.setattr(guest, "_speak", lambda wire: 9.0)      # as when its computer stops
    monkeypatch.setattr(net, "SILENCE", 1.0)
    back = connect("127.0.0.1", listener.port)
    soon(lambda: back.alive, 5)
    assert not host.alive


def test_a_stranger_fills_nothing(listener) -> None:
    known = len(logger.logs)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as stranger:
        stranger.settimeout(0.3)
        for nonce in ("\\ud800", "\\ud800" * 5, "zz", "a" * 33):
            where = ("127.0.0.1", listener.port)
            stranger.sendto((b'ShH{"nonce":"' + nonce.encode() + b'"}').ljust(net.CALL), where)
            try:
                question = net._read(stranger.recv(2000))[1]["question"]
                stranger.sendto(b'ShA{"nonce":"' + nonce.encode() + b'","question":"' + question.encode() + b'"}', where)
            except TimeoutError:
                pass
    pair(listener)
    assert len(logger.logs) == known


def test_closing_while_somebody_is_welcomed(listener, monkeypatch) -> None:
    welcome = listener._welcome
    monkeypatch.setattr(listener, "_welcome", lambda *about: (setattr(listener, "_open", False), welcome(*about)))
    guest = connect("127.0.0.1", listener.port)
    soon(lambda: guest.reason)
    assert guest.reason == "La partie est terminee"


def test_sending_never_waits(listener) -> None:
    host, _ = pair(listener)
    start = monotonic()
    for n in range(200):
        host.send({"kind": "state", "text": "a" * 1000}, sure=False)
    assert monotonic() - start < 0.5


def test_what_nobody_reads_does_not_pile_up(listener) -> None:
    host, guest = pair(listener)
    for n in range(net.WAITING + 100):
        guest.send({"kind": "x", "n": n})
    soon(lambda: host._inbox and host._inbox[-1]["n"] == net.WAITING + 99, 4)
    kept = host.poll()
    assert len(kept) == net.WAITING and kept[-1]["n"] == net.WAITING + 99


# ----- With a code ----- #
def test_the_code_opens_the_game(listener, monkeypatch) -> None:
    listener.code = make("127.0.0.1")
    monkeypatch.setattr(net, "read_code", lambda code: ("127.0.0.1", listener.port))
    monkeypatch.setattr(net, "EVERYONE", "127.0.0.1")
    guest = join(listener.code.lower())
    assert soon(listener.accept).alive and soon(lambda: guest.alive)
    guest.send({"kind": "x"})
    assert received(listener._player, 1)


def test_a_neighbour_is_found_without_the_router(listener, monkeypatch) -> None:
    listener.code = make("82.64.12.9")
    monkeypatch.setattr(net, "read_code", lambda code: ("192.0.2.1", 40505))    # nobody there
    monkeypatch.setattr(net, "PORT", listener.port)     # in the house, the one of the router does not count
    monkeypatch.setattr(net, "EVERYONE", "127.0.0.1")
    guest = join(listener.code)
    assert soon(listener.accept) and soon(lambda: guest.alive)


@pytest.mark.parametrize("asked", ["ABCDEF", None])
def test_without_the_code_nobody_comes(listener, asked) -> None:
    listener.code = asked
    guest = connect("127.0.0.1", listener.port)
    soon(lambda: guest.reason)
    assert guest.reason == "Ce code n'est plus valable" and listener.accept() is None


def test_guessing_takes_time(listener, monkeypatch) -> None:
    monkeypatch.setattr(net, "ARRIVAL", 0.8)
    listener.code = "ABCDEF"
    guests = [connect("127.0.0.1", listener.port) for _ in range(12)]
    soon(lambda: all(guest.reason for guest in guests), 4)
    assert sum(guest.reason == "Ce code n'est plus valable" for guest in guests) <= net.GUESSES + 2


def test_what_is_not_a_code_is_said_at_once() -> None:
    with pytest.raises(CodeError):
        join("ABC")


def test_ipv6_comes_too(monkeypatch) -> None:
    monkeypatch.setattr(net, "ANYWHERE", ("127.0.0.1", "::1"))
    host = Listener(0)
    try:
        host.code = ""
        guest = connect("::1", host.port)
        assert soon(host.accept) and soon(lambda: guest.alive)
    finally:
        host.close()


def test_a_busy_port_is_said(listener) -> None:
    with pytest.raises(OSError):
        Listener(listener.port, local=True)
