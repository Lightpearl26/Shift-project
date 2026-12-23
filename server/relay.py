# -*- coding: utf-8 -*-

"""
server.relay
___________________________________________________________________________________________________
Description:
    The server two players meet at: both call it, so no router has anything to open, and it hands
    to one what the other says. It neither plays nor reads anything: it does not know the secret
    half of the code, and keeps nothing on the disk.

    It needs Python 3.11 or later, and nothing else: this file can be copied alone.

        python relay.py                     waits for players
        python relay.py --check address     tells whether the relay there answers

    Datagrams start with b"SR1" and a letter:

        host -> O token cookie room         open a room, or keep it; padded, room 0xFFFFFF: any
        <- C cookie                         come again with this: proves where the host is
        <- R token room                     the room is open
        guest -> G room data                for the host of a room
        <- F guest data                     to the host, from a guest
        host -> H guest data                for a guest
        <- T data                           to the guest
        <- N                                no such room, or a host that has none
        host -> B token                     the room is over
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from argparse import ArgumentParser
from dataclasses import dataclass, field
from hashlib import sha256
import hmac
from ipaddress import ip_address
import os
from secrets import randbelow, token_bytes
import select
import socket
import sys
from time import monotonic

PORT: int = 50506               # UDP
MAGIC: bytes = b"SR1"
TOKEN, COOKIE = 16, 16          # bytes
ANY: int = 0xFFFFFF             # no room in particular
ROOMS: int = 1 << 20            # numbers of the rooms: 4 letters of the code
CALL: int = 64                  # bytes of an opening: what it is answered is never longer
LONGEST: int = 1400             # bytes of a datagram
ROOM_LIFE: float = 45.0         # seconds without news of the host after which a room is over
GUEST_LIFE: float = 30.0        # the same for a guest
FRESH: float = 30.0             # seconds a cookie is good for, at least
GUESTS: int = 32                # by room; the most silent leaves its place
SPEED: float = 256 * 1024       # bytes a second for a guest, both ways together
BURST: float = 1024 * 1024      # bytes at once

Place = tuple[socket.socket, tuple]


@dataclass
class Guest:
    """Somebody who has called a room."""
    number: int
    place: Place
    seen: float
    allowed: float = BURST

    def may_say(self, size: int, now: float) -> bool:
        """False when too much is said for a game."""
        self.allowed = min(BURST, self.allowed + (now - self.seen) * SPEED)
        self.seen = now
        if self.allowed < size:
            return False
        self.allowed -= size
        return True


@dataclass
class Room:
    """Where a host waits."""
    number: int
    token: bytes
    place: Place
    seen: float
    guests: dict[int, Guest] = field(default_factory=dict)          # by number
    places: dict[Place, Guest] = field(default_factory=dict)


# ----- Relay class ----- #
class Relay:
    """Relay object: run() until close()."""

    def __init__(self, port: int = PORT, most: int = 500, by_address: int = 16, address: str = "") -> None:
        """
        Args:
            - port (int): Where to listen; 0: any free one.
            - most (int): Rooms at the same time.
            - by_address (int): Rooms at the same time for one Internet connection.
            - address (str): IPv4 address to listen on, alone; empty: everywhere, IPv6 too.
        """
        self.rooms: dict[int, Room] = {}
        self._tokens: dict[bytes, Room] = {}
        self._hosts: dict[Place, Room] = {}
        self._most, self._by_address = most, by_address
        self._secret: bytes = token_bytes(16)
        self._open: bool = True
        self._cleaned: float = monotonic()
        self._sockets: list[socket.socket] = [self._bind(socket.AF_INET, address, port)]
        self.port: int = self._sockets[0].getsockname()[1]
        if not address and socket.has_ipv6:
            try:
                self._sockets.append(self._bind(socket.AF_INET6, "::", self.port))
            except OSError as e:                    # containers often have none
                print(f"without IPv6: {e}", flush=True)

    @staticmethod
    def _bind(family: int, address: str, port: int) -> socket.socket:
        sock = socket.socket(family, socket.SOCK_DGRAM)
        try:
            if family == socket.AF_INET6:
                sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
            sock.bind((address, port))
            sock.setblocking(False)
        except OSError:
            sock.close()
            raise
        return sock

    def close(self) -> None:
        """Have run() return, within a second."""
        self._open = False

    def run(self) -> None:
        """Hand over what comes."""
        try:
            while self._open:
                for sock in select.select(self._sockets, [], [], 0.5)[0]:
                    for _ in range(200):
                        try:
                            data, address = sock.recvfrom(2048)
                        except BlockingIOError:
                            break
                        except OSError:             # an earlier one found nobody
                            continue
                        self.take(data, (sock, address), monotonic())
                self.clean(monotonic())
        finally:
            for sock in self._sockets:
                sock.close()

    @staticmethod
    def _send(place: Place, kind: bytes, data: bytes = b"") -> None:
        try:
            place[0].sendto(MAGIC + kind + data, place[1])
        except OSError:                             # as if it was lost
            pass

    # ----- What comes ----- #
    def take(self, data: bytes, place: Place, now: float) -> None:
        """Deal with a datagram; what makes no sense is not answered."""
        kind, body = data[3:4], data[4:]
        if data[:3] != MAGIC or len(data) > LONGEST:
            return
        if kind == b"G" and len(body) > 3:
            self._from_guest(int.from_bytes(body[:3]), body[3:], place, now)
        elif kind == b"H" and len(body) > 4:
            self._from_host(int.from_bytes(body[:4]), body[4:], place, now)
        elif kind == b"O" and len(data) >= CALL:
            wish = int.from_bytes(body[TOKEN + COOKIE:TOKEN + COOKIE + 3])
            self._keep(body[:TOKEN], body[TOKEN:TOKEN + COOKIE], wish, place, now)
        elif kind == b"B" and (room := self._tokens.get(body)) is not None:
            self._end(room)

    def _cookie(self, place: Place, now: float, age: int = 0) -> bytes:
        about = f"{place[1][0]} {place[1][1]} {int(now / FRESH) - age}"
        return hmac.new(self._secret, about.encode("utf-8"), sha256).digest()[:COOKIE]

    def _keep(self, token: bytes, cookie: bytes, wish: int, place: Place, now: float) -> None:
        """Open the room of a host, or keep it open."""
        if not any(hmac.compare_digest(cookie, self._cookie(place, now, age)) for age in (0, 1)):
            self._send(place, b"C", self._cookie(place, now))       # it may not be where it says
            return
        room = self._tokens.get(token)
        if room is None:
            room = self._begin(token, wish, place, now)
            if room is None:
                return
        if room.place != place:                     # its router has moved it
            self._hosts.pop(room.place, None)
            room.place = place
        self._hosts[place], room.seen = room, now
        self._send(place, b"R", token + room.number.to_bytes(3))

    def _begin(self, token: bytes, wish: int, place: Place, now: float) -> Room | None:
        home = _home(place[1][0])
        if len(self.rooms) >= self._most or place in self._hosts or sum(
                _home(room.place[1][0]) == home for room in self.rooms.values()) >= self._by_address:
            print("a room was refused: too many", flush=True)
            return None
        number = wish if wish < ROOMS and wish not in self.rooms else randbelow(ROOMS)
        while number in self.rooms:
            number = randbelow(ROOMS)
        room = self.rooms[number] = self._tokens[token] = Room(number, token, place, now)
        print(f"a room opens: {len(self.rooms)}", flush=True)
        return room

    def _from_guest(self, number: int, data: bytes, place: Place, now: float) -> None:
        room = self.rooms.get(number)
        if room is None:
            self._send(place, b"N")
            return
        guest = room.places.get(place)
        if guest is None:
            if len(room.guests) >= GUESTS:
                self._leave(room, min(room.guests.values(), key=lambda one: one.seen))
            rank = randbelow(1 << 32)
            while rank in room.guests:
                rank = randbelow(1 << 32)
            guest = room.guests[rank] = room.places[place] = Guest(rank, place, now)
        if guest.may_say(len(data), now):
            self._send(room.place, b"F", guest.number.to_bytes(4) + data)

    def _from_host(self, number: int, data: bytes, place: Place, now: float) -> None:
        room = self._hosts.get(place)
        if room is None:
            self._send(place, b"N")                 # this server has started again, or its router has moved it
            return
        guest = room.guests.get(number)
        if guest is not None and guest.may_say(len(data), now):
            self._send(guest.place, b"T", data)

    # ----- What ends ----- #
    @staticmethod
    def _leave(room: Room, guest: Guest) -> None:
        del room.guests[guest.number], room.places[guest.place]

    def _end(self, room: Room) -> None:
        del self.rooms[room.number], self._tokens[room.token]
        self._hosts.pop(room.place, None)
        print(f"a room closes: {len(self.rooms)}", flush=True)

    def clean(self, now: float) -> None:
        """Forget those who have left without a word."""
        if now - self._cleaned < 5:
            return
        self._cleaned = now
        for room in [*self.rooms.values()]:
            if now - room.seen > ROOM_LIFE:
                self._end(room)
                continue
            for guest in [*room.guests.values()]:
                if now - guest.seen > GUEST_LIFE:
                    self._leave(room, guest)


def _home(address: str) -> str:
    """What the addresses of one Internet connection have in common."""
    ip = ip_address(address.partition("%")[0])
    return address if ip.version == 4 else str(int(ip) >> 64)


# ----- Program ----- #
def check(address: str, port: int = PORT) -> bool:
    """A relay answers there."""
    call = (MAGIC + b"O" + bytes(TOKEN + COOKIE) + ANY.to_bytes(3)).ljust(CALL, b"\0")
    for family, _, _, _, place in socket.getaddrinfo(address, port, type=socket.SOCK_DGRAM):
        with socket.socket(family, socket.SOCK_DGRAM) as sock:
            sock.settimeout(1)
            for _ in range(3):
                try:
                    sock.connect(place)
                    sock.send(call)
                    if sock.recv(2048)[:4] == MAGIC + b"C":
                        return True
                except OSError:
                    continue
    return False


def main() -> int:
    """The relay, set by RELAY_PORT, RELAY_ROOMS and RELAY_ROOMS_BY_ADDRESS."""
    parser = ArgumentParser(description="Relay between two players of Shift")
    parser.add_argument("--check", metavar="ADDRESS", help="tell whether the relay there answers")
    parser.add_argument("--port", type=int, default=int(os.environ.get("RELAY_PORT", PORT)))
    options = parser.parse_args()
    if options.check:
        try:
            answers = check(options.check, options.port)
        except OSError as e:
            print(f"{options.check}: {e}")
            return 1
        print("the relay answers" if answers else "no answer")
        return 0 if answers else 1
    relay = Relay(options.port, int(os.environ.get("RELAY_ROOMS", 500)),
                  int(os.environ.get("RELAY_ROOMS_BY_ADDRESS", 16)))
    print(f"waiting for players on UDP port {relay.port}", flush=True)
    try:
        relay.run()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
