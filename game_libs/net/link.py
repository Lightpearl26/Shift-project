# -*- coding: utf-8 -*-

"""
game_libs.net.link
___________________________________________________________________________________________________
Description:
    The link between two games, over UDP. Each side has a thread of its own, so that neither the
    picture nor the loading of a level ever waits for the network, nor stops it.

    Before anything else, the guest says hello, the host answers with a question that only who has
    the code can answer, and which proves the guest is where it says. The host keeps nothing about
    a stranger until then.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from collections import deque
from hashlib import sha256
import hmac
from hmac import compare_digest
from random import random
import re
import select
from secrets import token_bytes, token_hex
import socket
from threading import Event, Lock, RLock, Thread
from time import monotonic
import traceback
from typing import Callable

# import game_libs
from .. import logger
from .addresses import own_address, steady
from .protocol import PORT, VERSION, ProtocolError, fingerprint, read, write
from .relay import GuestTunnel, Tunnel
from .session import HEADER, MAGIC, Session
from .share import WIDE, clean, prove, read_room
from .share import read as read_code

SILENCE: float = 5.0        # seconds without news after which the other game is lost
ARRIVAL: float = 4.0        # seconds given to the host to answer
RETRY: float = 0.25         # seconds between two calls of the guest
WAITING: int = 400          # messages kept until poll(), the last ones
GUESSES: float = 5.0        # codes that may be tried in a row; then one a second
COOKIE: float = 10.0        # seconds a question is good for, at least
HOSTS: int = 4              # that may answer a guest calling the whole house
CALL: int = 200             # bytes of a hello: the host never answers with more than it was sent
ANYWHERE: tuple[str, str] = ("", "::")      # where a game open to others listens
EVERYONE: str = "255.255.255.255"

HELLO, QUESTION, ANSWER, WELCOME, REFUSED = b"H", b"Q", b"A", b"W", b"R"        # kinds of datagram
FULL: str = "La partie est deja complete"
OTHER_VERSION: str = "Les deux jeux n'ont pas la meme version"
LOST: str = "La connexion est perdue"
OVER: str = "La partie est terminee"
NOBODY: str = "Aucune partie ne repond"
WRONG_CODE: str = "Ce code n'est plus valable"
NO_RELAY: str = "Le serveur du jeu ne repond pas"

Place = tuple[socket.socket | Tunnel, tuple]         # the socket to use, and the address of the other game


# ----- Wire class ----- #
class Wire:
    """Wire object: some sockets, and a network as bad as asked, to test."""

    def __init__(self, sockets: list[socket.socket], delay: float = 0.0, loss: float = 0.0) -> None:
        """
        Args:
            - sockets (list): Those to listen to.
            - delay (float): Seconds each datagram is kept, both ways.
            - loss (float): Share of the datagrams that never arrive, both ways.
        """
        self._sockets, self._delay, self._loss = sockets, delay, loss
        self._late: deque[tuple[float, bool, bytes, Place]] = deque()       # (when, it leaves, data, place)
        self._closed, self._door = False, Lock()
        self._bell, self._ear = socket.socketpair()
        for one in (*sockets, self._bell, self._ear):
            one.setblocking(False)

    def add(self, one: Tunnel) -> None:
        """Listen to one more, from any thread; it is closed with the others, at once when they already are."""
        one.setblocking(False)
        with self._door:
            if not self._closed:
                self._sockets.append(one)
                self.ring()
                return
        one.close()

    def ring(self) -> None:
        """Have receive() return at once, from any thread."""
        try:
            self._bell.send(b"!")
        except OSError:                     # already ringing, or over
            pass

    def send(self, data: bytes, place: Place) -> None:
        """Send a datagram; nobody knows whether it arrives."""
        self._carry(True, data, place, [])

    def _carry(self, leaves: bool, data: bytes, place: Place, arrived: list) -> None:
        if self._loss and random() < self._loss:
            return
        if self._delay:
            self._late.append((monotonic() + self._delay, leaves, data, place))
        elif leaves:
            self._leave(data, place)
        else:
            arrived.append((data, place))

    @staticmethod
    def _leave(data: bytes, place: Place) -> None:
        try:
            place[0].sendto(data, place[1])
        except OSError:                     # no way there now: as if it was lost
            pass

    def receive(self, wait: float) -> list[tuple[bytes, Place]]:
        """What comes within some seconds, or before ring()."""
        if self._late:
            wait = min(wait, self._late[0][0] - monotonic())
        arrived: list[tuple[bytes, Place]] = []
        for one in select.select([*self._sockets, self._ear], [], [], max(0.0, wait))[0]:
            if one is self._ear:
                one.recv(4096)
                continue
            for _ in range(100):
                try:
                    data, sender = one.recvfrom(2048)
                except BlockingIOError:
                    break
                except OSError:             # Windows says here that an earlier one found nobody
                    continue
                self._carry(False, data, (one, sender), arrived)
        while self._late and self._late[0][0] <= monotonic():
            _, leaves, data, place = self._late.popleft()
            if leaves:
                self._leave(data, place)
            else:
                arrived.append((data, place))
        return arrived

    def close(self) -> None:
        """Nothing passes any more."""
        while self._late:
            _, leaves, data, place = self._late.popleft()
            if leaves:
                self._leave(data, place)
        with self._door:
            self._closed = True
        for one in (*self._sockets, self._bell, self._ear):
            one.close()


# ----- Handshake ----- #
def _write(kind: bytes, **values: object) -> bytes:
    data = MAGIC + kind + write(values)
    return data.ljust(CALL) if kind == HELLO else data


def _read(data: bytes) -> tuple[bytes, dict[str, object]]:
    """(kind, values) of a datagram of the handshake; an empty kind when it is not one."""
    kind = data[2:3]
    if data[:2] != MAGIC or kind not in (HELLO, QUESTION, ANSWER, WELCOME, REFUSED):
        return b"", {}
    try:
        values = read(data[3:])
    except ProtocolError:
        return b"", {}
    if not isinstance(values, dict) or any(not isinstance(value, str) or len(value) > 200 for value in values.values()):
        return b"", {}
    return kind, values


def _session(code: str, about: str, host: bool) -> Session:
    """What both games build from the question once they agree."""
    key = hmac.new(b"key" + code.encode("utf-8"), about.encode("utf-8"), sha256).digest()
    return Session(sha256(about.encode("utf-8")).digest()[:4], key, host)


# ----- Link class ----- #
class Link:
    """
    Link object

    send(), poll() and close() never wait. Nothing arrives any more once it is not alive.

    Attributes:
        - alive (bool): Both games have agreed, and hear each other.
        - reason (str): Why it is over, or could not be; empty before.
    """

    def __init__(self) -> None:
        self.alive: bool = False
        self.reason: str = ""
        self._session: Session | None = None
        self._place: Place | None = None
        self._inbox: deque[dict] = deque(maxlen=WAITING)
        self._heard: float = monotonic()
        self._bye: str | None = None            # close() was called
        self._lock: RLock = RLock()
        self._over: Event = Event()
        self._ring: Callable[[], None] = lambda: None

    @property
    def connecting(self) -> bool:
        """Nobody has answered yet."""
        return not self.alive and not self.reason and self._bye is None

    # ----- For the game ----- #
    def send(self, message: dict, sure: bool = True) -> None:
        """Send a message now; one that is not sure may be lost. Nothing happens when the link is not alive."""
        with self._lock:
            if self.alive:
                self._session.send(message, sure)
        self._ring()

    def poll(self) -> list[dict]:
        """The messages that came since the last time, in order."""
        messages = []
        while self._inbox:
            messages.append(self._inbox.popleft())
        return messages

    def close(self, reason: str = "") -> None:
        """End the link, and tell the other game why."""
        with self._lock:
            if self._bye is not None:
                return
            self._bye, self.alive = reason or LOST, False
        self._ring()

    def wait(self, seconds: float) -> None:
        """Before leaving the game: give the last words time to leave."""
        self._over.wait(seconds)

    # ----- For the thread ----- #
    def _start(self, session: Session, place: Place) -> None:
        with self._lock:
            self._session, self._place, self._heard = session, place, monotonic()
            self.alive = self._bye is None

    def _end(self, reason: str) -> None:
        self.reason, self.alive = self.reason or reason, False
        self._over.set()

    def _hear(self, data: bytes, place: Place) -> None:
        """Take a datagram; one that does not come from the other game does not count."""
        try:
            with self._lock:
                messages = self._session.receive(data)
                self._inbox.extend(messages or ())
        except ProtocolError as e:
            logger.warning(f"[Link] {e}")
            self.close()
            return
        if messages is None:
            return
        if self._session.fresh:                 # not an old one, sent again by somebody else
            self._heard, self._place = monotonic(), place       # its router may have moved it
        if self._session.over is not None:
            self._end(self._session.over or LOST)

    def _speak(self, wire: Wire) -> float:
        """Send what has to be; how long nothing else will."""
        now, bye = monotonic(), self._bye       # close() may be called meanwhile: it is for the next time
        if bye is None and now - self._heard >= SILENCE:
            self._end(LOST)
        if self.reason:
            return 0.0
        with self._lock:
            out = self._session.datagrams(now) if bye is None else self._session.farewell(bye)
            wait = min(self._session.due(now), self._heard + SILENCE - now)
        for data in out:
            wire.send(data, self._place)
        if bye is not None:
            self._end(bye)
        return wait


# ----- Guest ----- #
class _Guest(Link):
    """The link on the side of who joins."""

    def __init__(self, target: tuple[str, int] | int, code: str, delay: float, loss: float, patience: float | None) -> None:
        super().__init__()
        self._target, self._code, self._bad = target, code, (delay, loss)
        self._patience: float = ARRIVAL if patience is None else patience
        Thread(target=self._live, name="guest", daemon=True).start()

    def _live(self) -> None:
        wire, reason = None, NOBODY
        try:
            tunnel, family = None, socket.AF_INET
            if isinstance(self._target, int):           # a room of the server
                reason = NO_RELAY
                tunnel = GuestTunnel(self._target)
            else:
                family, _, _, _, address = socket.getaddrinfo(*self._target, type=socket.SOCK_DGRAM)[0]
            sock = socket.socket(family, socket.SOCK_DGRAM)
            wire = Wire([sock] if tunnel is None else [tunnel, sock], *self._bad)
            self._ring = wire.ring
            targets: list[Place] = [(sock, address) if tunnel is None else (tunnel, tunnel.HOST)]
            if tunnel is not None or len(self._code) == WIDE and family == socket.AF_INET:
                # the host may be in this house: shorter, and its router seldom lets its own computers in by the outside
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                targets.append((sock, (EVERYONE, PORT)))        # not the one the router has given
            reason = self._call(wire, targets)
            if reason == NOBODY and tunnel is not None and (tunnel.missing or not tunnel.heard):
                reason = WRONG_CODE if tunnel.missing else NO_RELAY
            while not reason and not self.reason:
                for data, place in wire.receive(self._speak(wire)):
                    if not self.reason:
                        self._hear(data, place)
        except (OSError, ValueError):           # no such address; or no network
            pass
        except Exception:
            logger.error(f"[Link] stopped:\n{traceback.format_exc()}")
        finally:
            self._end(self._bye or reason or LOST)
            if wire is not None:
                wire.close()

    def _call(self, wire: Wire, targets: list[Place]) -> str:
        """Agree with the host; why it was not possible, or an empty text."""
        nonce, files, refused = token_hex(8), fingerprint(), ""
        questions: dict[tuple, tuple[str, Place]] = {}      # who has answered -> its question, and where
        start = monotonic()
        end, again = start + self._patience, 0.0
        while (now := monotonic()) < end and self._bye is None:
            if now >= again:
                again = now + RETRY
                for target in targets:
                    wire.send(_write(HELLO, nonce=nonce), target)
                for question, place in questions.values():
                    self._answer(wire, place, nonce, question, files)
            for data, place in wire.receive(min(end, again) - now):
                kind, values = _read(data)
                host = place[1]
                if values.get("nonce") != nonce:
                    continue
                if kind == QUESTION and host not in questions and len(questions) < HOSTS:
                    questions[host] = values.get("question", ""), place
                    self._answer(wire, place, nonce, questions[host][0], files)
                elif kind == REFUSED:
                    refused = values.get("reason") or LOST
                    if refused == FULL:         # perhaps this player, whose cut has not been seen yet
                        end = max(end, start + SILENCE + ARRIVAL / 2)
                    elif host[0] == targets[0][1][0]:
                        return refused          # another game of the house may refuse too: it is not this one
                elif kind == WELCOME and host in questions:
                    about = nonce + questions[host][0]
                    if compare_digest(values.get("proof", "").encode("utf-8", "replace"),
                                      prove(self._code, "welcome" + about).encode("ascii")):
                        self._start(_session(self._code, about, False), place)
                        return ""
        return self._bye or refused or NOBODY

    def _answer(self, wire: Wire, place: Place, nonce: str, question: str, files: str) -> None:
        wire.send(_write(ANSWER, nonce=nonce, question=question, version=str(VERSION), files=files,
                         proof=prove(self._code, nonce + question)), place)


def connect(address: str, port: int = PORT, delay: float = 0.0, loss: float = 0.0, code: str = "",
            patience: float | None = None) -> Link:
    """
    Join the game at an address; the link comes at once, and is alive once welcomed. patience:
    seconds the host has to answer, ARRIVAL by default.
    """
    return _Guest((address, port), code, delay, loss, patience)


def join(code: str, delay: float = 0.0, loss: float = 0.0) -> Link:
    """Join the game a code leads to. CodeError when it is not one."""
    code = clean(code)
    if (room := read_room(code)) is not None:
        return _Guest(room, code, delay, loss, None)
    return connect(*read_code(code), delay, loss, code)


# ----- Listener class ----- #
class Listener:
    """
    Listener object: waits for the other player, one at a time.

    Attributes:
        - port (int): Where it listens.
        - files (str): Fingerprint of the files of this game.
        - six (str | None): IPv6 address where it listens; empty: all of them, None: nowhere.
        - code (str | None): What the other player must have; empty: anybody comes, None: nobody.
    """

    def __init__(self, port: int = PORT, local: bool = False) -> None:
        """local: from this computer only, without a code. OSError when the port is taken."""
        self.files: str = fingerprint()
        self.code: str | None = "" if local else None
        self.six: str | None = None
        sockets = [self._bind(socket.AF_INET, "127.0.0.1" if local else ANYWHERE[0], port)]
        self.port: int = sockets[0].getsockname()[1]
        if not local and socket.has_ipv6:
            # answers have to leave from the address that was called: Windows would choose the one of the day
            lasting = steady(own_address(socket.AF_INET6)) if ANYWHERE[1] == "::" else None
            for address in filter(None, (lasting, ANYWHERE[1])):
                try:
                    sockets.append(self._bind(socket.AF_INET6, address, self.port))
                    self.six = lasting if address == lasting else ""
                    break
                except OSError as e:
                    logger.info(f"[Listener] not on IPv6 {'(lasting)' if address == lasting else ''}: {e}")
        self._wire: Wire = Wire(sockets)
        self._secret: bytes = token_bytes(16)       # makes the questions
        self._used: set[bytes] = set()              # sessions that have begun
        self._player: Link | None = None            # the last one welcomed
        self._new: Link | None = None               # not given by accept() yet
        self._guesses: float = GUESSES
        self._counted: float = monotonic()
        self._open: bool = True
        self._warned: float = 0.0
        Thread(target=self._live, name="listener", daemon=True).start()

    @staticmethod
    def _bind(family: int, address: str, port: int) -> socket.socket:
        sock = socket.socket(family, socket.SOCK_DGRAM)
        try:
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):      # Windows would let two games listen together
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            if family == socket.AF_INET6:
                sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
            sock.bind((address, port))
        except OSError:
            sock.close()
            raise
        return sock

    def allow(self, code: str) -> None:
        """Let in who has this code."""
        self.code = code

    def add(self, tunnel: Tunnel) -> None:
        """Wait at the end of a tunnel too."""
        self._wire.add(tunnel)

    @property
    def waiting(self) -> bool:
        """accept() has somebody to give."""
        return self._new is not None and self._new.alive

    def accept(self) -> Link | None:
        """The other player, once, when there is a new one."""
        new, self._new = self._new, None
        return new if new is not None and new.alive else None

    def close(self) -> None:
        """Nobody can come any more, and the link already there ends."""
        self._open = False
        if self._player is not None:
            self._player.close(OVER)
        self._wire.ring()

    # ----- Thread ----- #
    def _live(self) -> None:
        try:
            while self._open or self._talking:
                wait = self._player._speak(self._wire) if self._talking else 1.0
                for data, place in self._wire.receive(wait):
                    try:
                        self._take(data, place)
                    except Exception:           # whatever a stranger sends: the game goes on
                        if monotonic() - self._warned > 60:         # they could fill the disk
                            self._warned = monotonic()
                            logger.error(f"[Listener] datagram ignored:\n{traceback.format_exc()}")
                if not self._open and self._talking:                # welcomed while the game was closing
                    self._player.close(OVER)
        except Exception:
            logger.error(f"[Listener] stopped:\n{traceback.format_exc()}")
        finally:
            if self._player is not None:
                self._player._end(LOST)
            self._wire.close()

    @property
    def _talking(self) -> bool:
        return self._player is not None and not self._player.reason

    def _take(self, data: bytes, place: Place) -> None:
        if self._talking and data[3:7] == self._player._session.id and len(data) >= HEADER.size:
            self._player._hear(data, place)
            return
        kind, values = _read(data)
        nonce = values.get("nonce", "")
        if not self._open or not re.fullmatch("[0-9a-f]{1,32}", nonce):
            return
        if kind == HELLO and len(data) >= CALL:
            self._wire.send(_write(QUESTION, nonce=nonce, question=self._question(place[1], nonce, 0)), place)
        elif kind == ANSWER and any(compare_digest(values.get("question", "").encode("utf-8", "replace"),
                                                   self._question(place[1], nonce, age).encode("ascii"))
                                    for age in (0, 1)):         # it is really there
            self._judge(values, place)

    def _question(self, address: tuple, nonce: str, age: int) -> str:
        """The question for who is at an address; nothing has to be remembered."""
        about = f"{address[0]} {address[1]} {nonce} {int(monotonic() / COOKIE) - age}"
        return hmac.new(self._secret, about.encode("utf-8", "replace"), sha256).hexdigest()[:32]

    def _judge(self, values: dict[str, str], place: Place) -> None:
        """Welcome who comes, or tell why not."""
        nonce, code = values["nonce"], self.code
        about = nonce + values["question"]
        session = _session(code or "", about, True)
        if session.id in self._used:            # its welcome was lost, or its answer was late
            if self._talking and session.id == self._player._session.id:
                self._welcome(about, nonce, place)
            return
        reason = ""
        if values.get("version") != str(VERSION) or values.get("files") != self.files:
            reason = OTHER_VERSION
        else:
            now = monotonic()
            self._guesses = min(GUESSES, self._guesses + now - self._counted)
            self._counted = now
            if self._guesses < 1:               # guessing the code takes too long
                return
            self._guesses -= 1
            if code is None or not compare_digest(values.get("proof", "").encode("utf-8", "replace"),
                                                  prove(code, about).encode("ascii")):
                reason = WRONG_CODE
            else:
                self._guesses += 1              # it was not a guess
                if self._talking:
                    reason = FULL
        if reason:
            self._wire.send(_write(REFUSED, nonce=nonce, reason=reason), place)
            return
        self._used.add(session.id)
        player = Link()
        player._ring = self._wire.ring
        player._start(session, place)
        self._player = self._new = player
        self._welcome(about, nonce, place)

    def _welcome(self, about: str, nonce: str, place: Place) -> None:
        self._wire.send(_write(WELCOME, nonce=nonce, proof=prove(self.code or "", "welcome" + about)), place)
