# -*- coding: utf-8 -*-

"""
game_libs.net.relay
___________________________________________________________________________________________________
Description:
    The way to the other player through our server, server/relay.py, which tells the form of what
    is said to it. Both players call it, so that no router has anything to open.

    HostTunnel and GuestTunnel are used as sockets: the link knows nothing of the server.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from secrets import token_bytes
import select
import socket
from threading import Event
from time import monotonic

# import game_libs
from .. import logger
from ..config import RELAY_ADDRESS, RELAY_PORT

MAGIC: bytes = b"SR1"
ANY: int = 0xFFFFFF
TOKEN, COOKIE, CALL = 16, 16, 64
PATIENCE: float = 3.0           # seconds the server has to give a room
RENEW: float = 10.0             # seconds between two signs of life of the host: its router forgets too
AGAIN: float = 0.3              # seconds before calling again


class Tunnel:
    """What both sides share: a socket that only speaks to the server. OSError when it cannot."""

    def __init__(self) -> None:
        if not RELAY_ADDRESS:
            raise OSError("no relay")
        self._sock: socket.socket | None = None
        found = socket.getaddrinfo(RELAY_ADDRESS, RELAY_PORT, type=socket.SOCK_DGRAM)
        for family, _, _, _, place in sorted(found, key=lambda one: one[0] != socket.AF_INET):
            sock = socket.socket(family, socket.SOCK_DGRAM)
            try:
                sock.connect(place)                 # nothing leaves yet: it tells whether there is a way
            except OSError:
                sock.close()
                continue
            self._sock = sock
            break
        if self._sock is None:
            raise OSError("no way to the relay")
        self._sock.setblocking(False)

    def fileno(self) -> int:
        """For select()."""
        return self._sock.fileno()

    def setblocking(self, flag: bool) -> None:
        """As a socket."""
        self._sock.setblocking(flag)

    def close(self) -> None:
        """As a socket."""
        self._sock.close()

    def _receive(self, size: int) -> tuple[bytes, bytes]:
        """(kind, what follows) of a datagram of the server."""
        data = self._sock.recv(size)
        if data[:3] != MAGIC:
            raise OSError("not from the relay")
        return data[3:4], data[4:]


class HostTunnel(Tunnel):
    """
    HostTunnel object

    Attributes:
        - room (int | None): Number of the room; None while the server has not given it.
    """

    def __init__(self) -> None:
        super().__init__()
        self.room: int | None = None
        self._token, self._cookie = token_bytes(TOKEN), bytes(COOKIE)
        self._renewed: float = 0.0

    @classmethod
    def open(cls, stop: Event) -> HostTunnel | None:
        """A room on the server, or None when it does not answer; stop: gives up once it is set."""
        try:
            tunnel = cls()
        except OSError as e:
            if RELAY_ADDRESS:
                logger.warning(f"[relay] {e}")
            return None
        end, again = monotonic() + PATIENCE, 0.0
        while tunnel.room is None and not stop.is_set() and (now := monotonic()) < end:
            if now >= again:
                again = now + AGAIN
                tunnel.renew()
            if select.select([tunnel], [], [], 0.05)[0]:
                try:
                    tunnel.recvfrom(2048)
                except OSError:                     # that is how what is not for the game ends
                    pass
        if tunnel.room is None:
            if not stop.is_set():
                logger.warning("[relay] no answer")
            tunnel.close()
            return None
        return tunnel

    def renew(self) -> None:
        """Tell the server that the game is still there."""
        self._renewed = monotonic()
        wish = ANY if self.room is None else self.room
        try:
            self._sock.send((MAGIC + b"O" + self._token + self._cookie + wish.to_bytes(3)).ljust(CALL, b"\0"))
        except OSError:                             # over, or no network now: the next one will do
            pass

    def recvfrom(self, size: int) -> tuple[bytes, tuple[str, int]]:
        """(datagram, guest). OSError when it was for the tunnel itself."""
        kind, body = self._receive(size)
        if kind == b"F" and len(body) > 4:
            return body[4:], ("relay", int.from_bytes(body[:4]))
        if kind == b"C" and len(body) == COOKIE and body != self._cookie:
            self._cookie = body
            self.renew()
        elif kind == b"R" and body[:TOKEN] == self._token and len(body) == TOKEN + 3:
            room = int.from_bytes(body[TOKEN:])
            if self.room not in (None, room):
                logger.warning("[relay] the room has changed: the code leads nowhere any more")
            self.room = room
        elif kind == b"N" and monotonic() - self._renewed > AGAIN:      # it has started again
            self.renew()
        raise OSError("for the tunnel")

    def sendto(self, data: bytes, guest: tuple[str, int]) -> None:
        """Send to a guest."""
        self._sock.send(MAGIC + b"H" + guest[1].to_bytes(4) + data)

    def close(self) -> None:
        """The room is over."""
        try:
            self._sock.send(MAGIC + b"B" + self._token)
        except OSError:
            pass
        super().close()


class GuestTunnel(Tunnel):
    """
    GuestTunnel object

    Attributes:
        - heard (bool): The server has answered.
        - missing (bool): It has no such room.
    """
    HOST: tuple[str, int] = ("relay", 0)

    def __init__(self, room: int) -> None:
        super().__init__()
        self._room: bytes = room.to_bytes(3)
        self.heard: bool = False
        self.missing: bool = False

    def recvfrom(self, size: int) -> tuple[bytes, tuple[str, int]]:
        """(datagram, host). OSError when it was for the tunnel itself."""
        kind, body = self._receive(size)
        self.heard, self.missing = True, kind == b"N"
        if kind != b"T":
            raise OSError("for the tunnel")
        return body, self.HOST

    def sendto(self, data: bytes, _: tuple[str, int]) -> None:
        """Send to the host."""
        self._sock.send(MAGIC + b"G" + self._room + data)
