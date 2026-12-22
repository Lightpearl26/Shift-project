# -*- coding: utf-8 -*-

"""
game_libs.net.link
___________________________________________________________________________________________________
Description:
    The link between two games. Each lives in a thread of its own, so that neither the picture nor
    the loading of a level ever waits for the network, nor stops it.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from collections import deque
import select
import socket
from threading import Lock, Thread
from time import monotonic
import traceback
from typing import Callable

# import game_libs
from .. import logger
from .protocol import PORT, VERSION, Decoder, ProtocolError, encode, fingerprint

SILENCE: float = 5.0        # seconds without news after which the other game is lost
PING: float = 1.0           # seconds without anything to say after which it says so
ARRIVAL: float = 4.0        # seconds given to reach the other computer
FAREWELL: float = 0.5       # seconds given to the last messages to leave
WAITING: int = 400          # messages kept until poll(): the last ones, each tells everything
TOO_LATE: int = 4 << 20     # bytes waiting to be sent when the other game is too slow
STRANGERS: int = 8          # who has not said who they are yet, at most

FULL: str = "La partie est deja complete"
OTHER_VERSION: str = "Les deux jeux n'ont pas la meme version"
LOST: str = "La connexion est perdue"
OVER: str = "La partie est terminee"
NOBODY: str = "Aucune partie a cette adresse"


# ----- Link class ----- #
class Link:
    """
    Link object

    send() and poll() never wait. Nothing arrives any more once it is not alive.

    Attributes:
        - alive (bool): Both games have agreed, and hear each other.
        - reason (str): Why it is over, or could not be; empty before.
    """

    def __init__(self, sock: socket.socket | None, delay: float = 0.0, judge: Callable[[Link, dict], str] | None = None,
                 address: tuple[str, int] | None = None) -> None:
        """
        Args:
            - sock (socket | None): Already connected, on the side of the host.
            - delay (float): Seconds each message is kept before it leaves, to test.
            - judge (Callable): Side of the host: why who says hello is refused, or an empty text.
            - address (tuple[str, int]): Side of the guest: where the host is.
        """
        self.alive: bool = False
        self.reason: str = ""
        self._socket: socket.socket | None = sock
        self._delay: float = delay
        self._judge, self._address = judge, address
        self._inbox: deque[dict] = deque(maxlen=WAITING)
        self._outbox: deque[tuple[float, bytes]] = deque()      # (when it leaves, message)
        self._waiting: int = 0                                  # bytes of the outbox
        self._bye: str | None = None                            # close() was called
        self._lock: Lock = Lock()
        self._bell, self._ear = socket.socketpair()             # wakes the thread up
        self._bell.setblocking(False)
        self._thread: Thread = Thread(target=self._live, name="link", daemon=True)
        self._thread.start()

    @property
    def connecting(self) -> bool:
        """Nobody has answered yet."""
        return not self.alive and not self.reason

    # ----- For the game ----- #
    def send(self, message: dict) -> None:
        """Send a message as soon as possible; nothing happens when the link is over."""
        if self.reason or self._bye is not None:
            return
        data = encode(message)
        with self._lock:
            self._outbox.append((monotonic() + self._delay, data))
            self._waiting += len(data)
        self._ring()

    def poll(self) -> list[dict]:
        """The messages that came since the last time, in order."""
        messages = []
        while self._inbox:
            messages.append(self._inbox.popleft())
        return messages

    def close(self, reason: str = "") -> None:
        """End the link once what was sent has left, and tell the other game why."""
        if self._bye is None:
            self._bye = reason or LOST
            self._ring()
        self._thread.join(2 * FAREWELL)
        self.alive = False

    def _ring(self) -> None:
        try:
            self._bell.send(b"!")
        except OSError:                     # already ringing, or over
            pass

    # ----- Thread ----- #
    def _live(self) -> None:
        reason = LOST
        try:
            if self._socket is None:
                self._socket = self._reach()
                if self._socket is None:
                    reason = NOBODY
                    return
            self._socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self._socket.setblocking(False)
            reason = self._talk()
        except ProtocolError as e:
            logger.warning(f"[Link] {e}")
        except (OSError, ValueError):       # cut; ValueError: the socket was closed
            pass
        except Exception:
            logger.error(f"[Link] stopped:\n{traceback.format_exc()}")
        finally:
            self.reason, self.alive = self.reason or reason, False
            for one in (self._socket, self._bell, self._ear):
                if one is not None:
                    one.close()

    def _reach(self) -> socket.socket | None:
        try:
            sock = socket.create_connection(self._address, ARRIVAL)
        except (OSError, ValueError, OverflowError):
            return None
        sock.setblocking(True)
        sock.sendall(encode({"kind": "hello", "version": VERSION, "files": fingerprint()}))
        return sock

    def _talk(self) -> str:
        """Send and receive until the end, and give its reason."""
        decoder, out = Decoder(), bytearray()
        heard = said = monotonic()
        while True:
            now = monotonic()
            if self._bye is not None:
                return self._leave(out)
            if now - heard >= SILENCE:
                return LOST
            if self.alive and now - said >= PING:
                out += encode({"kind": "ping"})
                said = now
            with self._lock:
                while self._outbox and self._outbox[0][0] <= now:
                    data = self._outbox.popleft()[1]
                    self._waiting -= len(data)
                    out += data
                    said = now
                due = self._outbox[0][0] - now if self._outbox else PING
                late = self._waiting + len(out) > TOO_LATE
            if late:
                return LOST
            wait = max(0.0, min(due, PING / 2, SILENCE / 2))
            readable, writable, _ = select.select([self._socket, self._ear], [self._socket] if out else [], [], wait)
            if self._ear in readable:
                self._ear.recv(4096)
            if writable:
                del out[:self._socket.send(out)]
            if self._socket in readable:
                data = self._socket.recv(1 << 16)
                if not data:
                    return LOST
                heard = monotonic()
                for message in decoder.feed(data):
                    reason = self._receive(message, out)
                    if reason:
                        return reason

    def _receive(self, message: dict, out: bytearray) -> str:
        """Take a message; why the link is over, or an empty text."""
        kind = message["kind"]
        if kind == "bye":
            reason = message.get("reason")
            return reason[:200] if isinstance(reason, str) and reason else LOST
        if self.alive:
            if kind != "ping":
                self._inbox.append(message)
        elif self._judge is not None and kind == "hello":
            refusal = self._judge(self, message)
            if refusal:
                self._bye = refusal
                return self._leave(out)
            out += encode({"kind": "welcome"})
        elif self._judge is None and kind == "welcome":
            self.alive = True
        else:
            raise ProtocolError(f"{kind} instead of hello")
        return ""

    def _leave(self, out: bytearray) -> str:
        """Send all that is left, then wait for the other game to have read it."""
        end = monotonic() + FAREWELL
        with self._lock:
            for _, data in self._outbox:
                out += data
            self._outbox.clear()
        out += encode({"kind": "bye", "reason": self._bye})
        try:
            while monotonic() < end:
                readable, writable, _ = select.select([self._socket], [self._socket] if out else [], [], 0.05)
                if writable:
                    del out[:self._socket.send(out)]
                    if not out:
                        self._socket.shutdown(socket.SHUT_WR)
                if readable and not self._socket.recv(1 << 16):
                    break
        except OSError:
            pass
        return self._bye


def connect(address: str, port: int = PORT, delay: float = 0.0) -> Link:
    """Join the game of another computer; the link comes at once, and is alive once welcomed."""
    return Link(None, delay, address=(address, port))


# ----- Listener class ----- #
class Listener:
    """
    Listener object: waits for the other player, one at a time.

    Attributes:
        - port (int): Where it listens.
        - files (str): Fingerprint of the files of this game.
    """

    def __init__(self, port: int = PORT, local: bool = False) -> None:
        """local: from this computer only. OSError when the port is taken."""
        self.files: str = fingerprint()
        self._socket: socket.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):      # Windows would let two games listen together
                self._socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            self._socket.bind(("127.0.0.1" if local else "", port))
            self._socket.listen()
        except OSError:
            self._socket.close()
            raise
        self.port: int = self._socket.getsockname()[1]
        self._lock: Lock = Lock()
        self._links: list[Link] = []            # those that have not ended
        self._player: Link | None = None        # the last one welcomed
        self._new: Link | None = None           # not given by accept() yet
        self._open: bool = True
        self._thread: Thread = Thread(target=self._listen, name="listener", daemon=True)
        self._thread.start()

    def accept(self) -> Link | None:
        """The other player, once, when there is a new one."""
        with self._lock:
            new, self._new = self._new, None
        return new if new is not None and new.alive else None

    def close(self) -> None:
        """Nobody can come any more; the link already there stays."""
        self._open = False
        self._socket.close()
        self._thread.join(FAREWELL)
        with self._lock:
            strangers = [link for link in self._links if link is not self._player]
        for link in strangers:
            link.close(OVER)

    def _listen(self) -> None:
        while self._open:
            try:
                if not select.select([self._socket], [], [], 0.2)[0]:
                    continue
                sock = self._socket.accept()[0]
            except (OSError, ValueError):       # closed, or who came has already left
                continue
            with self._lock:
                self._links = [link for link in self._links if not link.reason]
                if len(self._links) > STRANGERS:
                    sock.close()
                    continue
                self._links.append(Link(sock, judge=self._judge))

    def _judge(self, link: Link, hello: dict) -> str:
        """Why who comes is refused, or an empty text; runs in the thread of the link."""
        if hello.get("version") != VERSION or hello.get("files") != self.files:
            return OTHER_VERSION
        with self._lock:
            if self._player is not None and self._player.alive:
                return FULL
            link.alive = True
            self._player = self._new = link
        return ""
