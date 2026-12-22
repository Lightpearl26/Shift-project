# -*- coding: utf-8 -*-

"""
game_libs.net.session
___________________________________________________________________________________________________
Description:
    What two games that have agreed say to each other, in datagrams that may be lost, doubled or
    late. A message is either sure (a key, a sound), and repeated until the other game has it, or
    not (the state of the game), and the next one replaces it. Nothing here touches the network.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from hashlib import sha256
import hmac
import struct

# import game_libs
from .protocol import ProtocolError, is_message, pack, read, unpack, write

MAGIC: bytes = b"Sh"
HEADER = struct.Struct(">2sc4s8sII")    # magic, kind, session, signature, last sure message received, number
PIECE = struct.Struct(">IBB")           # state, rank of the piece, number of pieces
ROOM: int = 1150                        # bytes after the header: a datagram is never cut on the way
SURE, STATE, BYE = b"M", b"S", b"B"     # kinds of datagram
AGAIN: float = 0.1                      # seconds before repeating what is not acknowledged
PING: float = 1.0                       # seconds without anything to say after which it says so
FAREWELLS: int = 3                      # times the end is said: nobody will repeat it


# ----- Session class ----- #
class Session:
    """
    Session object: send() messages, give what datagrams() returns to the network, and what comes
    from it to receive().

    Attributes:
        - over (str | None): Why the other game has ended it.
        - fresh (bool): The last datagram received is newer than all the others.
    """

    def __init__(self, id: bytes, key: bytes, host: bool) -> None:
        """
        Args:
            - id (bytes): 4 bytes that both games know.
            - key (bytes): Secret of both games.
            - host (bool): The side of this game.
        """
        self.id: bytes = id
        self.over: str | None = None
        self.fresh: bool = False
        self._number: int = 0                   # of the last datagram sent
        self._newest: int = 0                   # of the last one received
        self._key: bytes = key
        self._mine, self._theirs = (b"h", b"g") if host else (b"g", b"h")
        self._sure: list[bytes] = []            # not acknowledged yet
        self._first: int = 1                    # number of the first of them
        self._unsent: bool = False              # some have never left
        self._got: int = 0                      # last one received
        self._owes: bool = False                # an acknowledgement
        self._state: bytes | None = None        # not sent yet
        self._states: int = 0                   # sent
        self._seen: int = 0                     # last state received
        self._pieces: dict[int, dict[int, bytes]] = {}
        self._said: float = -PING
        self._repeated: float = 0.0

    def send(self, message: dict, sure: bool = True) -> None:
        """Have a message leave with the next datagrams. A sure one is small: it fits in a datagram."""
        if not sure:
            self._state = pack(message)
            if len(self._state) > ROOM * 200:
                raise ProtocolError(f"state of {len(self._state)} bytes")
            return
        data = write(message)
        if len(data) > ROOM - 20:
            raise ProtocolError(f"sure message of {len(data)} bytes")
        self._sure.append(data)
        self._unsent = True

    # ----- To the network ----- #
    def datagrams(self, now: float) -> list[bytes]:
        """What has to leave now."""
        out = []
        if self._unsent or self._owes or now - self._said >= PING or self._sure and now - self._repeated >= AGAIN:
            taken, size = [], 20
            for data in self._sure:             # the oldest first: they are read in order
                size += len(data) + 1
                if size > ROOM:
                    break
                taken.append(data)
            out.append(self._sign(SURE, b"[%d,[%s]]" % (self._first, b",".join(taken))))
            self._unsent, self._repeated = False, now
        if self._state is not None:
            self._states += 1
            pieces = [self._state[i:i + ROOM - PIECE.size] for i in range(0, len(self._state), ROOM - PIECE.size)]
            out += [self._sign(STATE, PIECE.pack(self._states, i, len(pieces)) + piece) for i, piece in enumerate(pieces)]
            self._state = None
        if out:
            self._said, self._owes = now, False
        return out

    def due(self, now: float) -> float:
        """Seconds until datagrams() has something, if nothing happens before."""
        if self._unsent or self._owes or self._state is not None:
            return 0.0
        wait = self._said + PING - now
        return max(0.0, min(wait, self._repeated + AGAIN - now) if self._sure else wait)

    def farewell(self, reason: str) -> list[bytes]:
        """The last datagrams, with what had not left."""
        self._unsent = bool(self._sure)
        return self.datagrams(self._said) + [self._sign(BYE, write(reason[:200]))] * FAREWELLS

    def _sign(self, kind: bytes, body: bytes) -> bytes:
        self._number += 1
        ack, number = self._got, self._number
        return HEADER.pack(MAGIC, kind, self.id, self._signature(self._mine, kind, ack, number, body), ack, number) + body

    def _signature(self, side: bytes, kind: bytes, ack: int, number: int, body: bytes) -> bytes:
        about = side + kind + self.id + struct.pack(">II", ack, number)
        return hmac.new(self._key, about + body, sha256).digest()[:8]

    # ----- From the network ----- #
    def receive(self, data: bytes) -> list[dict] | None:
        """
        The messages a datagram completes; None when it does not come from the other game.
        ProtocolError when it does, and makes no sense.
        """
        if len(data) < HEADER.size:
            return None
        magic, kind, id, signature, ack, number = HEADER.unpack_from(data)
        body = data[HEADER.size:]
        if (magic, id) != (MAGIC, self.id) or not hmac.compare_digest(
                signature, self._signature(self._theirs, kind, ack, number, body)):
            return None
        self.fresh = number > self._newest
        self._newest = max(self._newest, number)
        done = ack - self._first + 1
        if 0 < done <= len(self._sure):
            del self._sure[:done]
            self._first += done
        if kind == SURE:
            return self._read_sure(body)
        if kind == STATE:
            return self._read_state(body)
        if kind == BYE:
            reason = read(body)
            self.over = reason if isinstance(reason, str) else ""
        return []

    def _read_sure(self, body: bytes) -> list[dict]:
        content = read(body)
        if (not isinstance(content, list) or len(content) != 2 or type(content[0]) is not int
                or not isinstance(content[1], list)):
            raise ProtocolError("not messages")
        first, messages = content
        self._owes = self._owes or bool(messages)
        new = messages[self._got + 1 - first:] if first <= self._got + 1 else []
        self._got += len(new)
        return [is_message(one) for one in new]

    def _read_state(self, body: bytes) -> list[dict]:
        if len(body) < PIECE.size:
            raise ProtocolError("not a state")
        number, rank, count = PIECE.unpack_from(body)
        if number <= self._seen or rank >= count:
            return []                           # late, or doubled
        pieces = self._pieces.setdefault(number, {})
        pieces[rank] = body[PIECE.size:]
        if len(pieces) < count:
            for old in sorted(self._pieces)[:-4]:       # some of theirs were lost
                del self._pieces[old]
            return []
        self._seen = number
        self._pieces = {n: kept for n, kept in self._pieces.items() if n > number}
        return [unpack(b"".join(pieces[i] for i in range(count)))] if set(pieces) == set(range(count)) else []
