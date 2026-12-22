# -*- coding: utf-8 -*-

"""
game_libs.net.share
___________________________________________________________________________________________________
Description:
    The code the player of Kael gives to that of Sora: where the game is, scrambled, in as few
    letters as possible. Its length tells what it holds:

        6   a home network, 192.168.x.x
        8   another private network
        10  the Internet, IPv4
        26  the Internet, IPv6

    The key is in the game: the code hides the address from who reads it, not from who takes the
    game apart. It also proves who comes was invited, without ever crossing the network itself.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from hashlib import sha256
import hmac
from ipaddress import IPv4Address, IPv6Address, ip_address
from secrets import randbits

from .protocol import PORT

LETTERS: str = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"       # none looks like another
PORTS: tuple[int, ...] = (PORT, 40505, 20505, 8505)     # an operator may share an address, a quarter of the ports each
KEY: bytes = b"Shift: Kael et Sora"
ROUNDS: int = 8
CHECK: int = 4              # bits telling a letter is wrong
HOME, PRIVATE, WIDE, SIX = 6, 8, 10, 26                 # letters
SIZES: dict[int, int] = {HOME: 16, PRIVATE: 25, WIDE: 34, SIX: 125}     # letters -> bits of the address
_HOME, _TEN, _TWELVE = (int(IPv4Address(ip)) for ip in ("192.168.0.0", "10.0.0.0", "172.16.0.0"))
_GLOBAL: int = 1 << 125     # every IPv6 address of the Internet starts with 001


class CodeError(ValueError):
    """This is not a code."""


# ----- Making, reading ----- #
def make(address: str, port: int = PORT) -> str:
    """A new code for the game waiting at an address, one of PORTS on the Internet, else PORT."""
    length, value = _place(address, port)
    size = SIZES[length]
    free = length * 5 - size - CHECK
    value = value << free | randbits(free)
    value = value << CHECK | _check(value, length)
    value, letters = _mix(value, length * 5, range(ROUNDS)), ""
    for _ in range(length):
        value, rank = divmod(value, len(LETTERS))
        letters += LETTERS[rank]
    return letters


def read(code: str) -> tuple[str, int]:
    """(address, port) of a code. CodeError when it is not one."""
    letters = clean(code)
    length = len(letters)
    if length not in SIZES or any(letter not in LETTERS for letter in letters):
        raise CodeError(code)
    value = 0
    for letter in reversed(letters):
        value = value * len(LETTERS) + LETTERS.index(letter)
    value = _mix(value, length * 5, reversed(range(ROUNDS)))
    value, check = value >> CHECK, value & (1 << CHECK) - 1
    if check != _check(value, length):
        raise CodeError(code)
    value >>= length * 5 - SIZES[length] - CHECK
    if length == HOME:
        return str(IPv4Address(_HOME + value)), PORT
    if length == PRIVATE:
        base, value = (_TWELVE, value & 0xFFFFF) if value >> 24 else (_TEN, value)
        return str(IPv4Address(base + value)), PORT
    if length == WIDE:
        return str(IPv4Address(value >> 2)), PORTS[value & 3]
    return str(IPv6Address(_GLOBAL + value)), PORT


def clean(code: str) -> str:
    """The letters of a code, however it was typed."""
    return "".join(code.split()).replace("-", "").upper()


def pretty(code: str) -> str:
    """A code easy to read aloud: ABC-DEF."""
    step = 3 if len(code) == HOME else 4 if len(code) == PRIVATE else 5
    return "-".join(code[i:i + step] for i in range(0, len(code), step))


def crosses_internet(code: str) -> bool:
    """The code works from another network."""
    return len(code) in (WIDE, SIX)


def prove(code: str, about: str) -> str:
    """What only who has the code can answer to a question."""
    return hmac.new(b"prove" + code.encode("utf-8"), about.encode("utf-8"), sha256).hexdigest()


# ----- Helpers ----- #
def _place(address: str, port: int) -> tuple[int, int]:
    """(letters of the code, address as a number)"""
    ip = ip_address(address.partition("%")[0])
    value = int(ip)
    if ip.version == 6:
        if value >> 125 != 1:
            raise CodeError(address)
        return SIX, value - _GLOBAL
    if value >> 16 == _HOME >> 16:
        return HOME, value - _HOME
    if value >> 24 == _TEN >> 24:
        return PRIVATE, value - _TEN
    if value >> 20 == _TWELVE >> 20:
        return PRIVATE, 1 << 24 | value - _TWELVE
    if port not in PORTS:
        raise CodeError(f"port {port}")
    return WIDE, value << 2 | PORTS.index(port)


def _digest(text: str, bits: int) -> int:
    return int.from_bytes(sha256(KEY + text.encode("ascii")).digest()) >> 256 - bits


def _check(value: int, length: int) -> int:
    return _digest(f"check {length} {value}", CHECK)


def _mix(value: int, bits: int, rounds) -> int:
    """Scramble a number: each letter of the code depends on all of it. The other way round, it undoes it."""
    half = bits // 2
    left, right = value >> half, value & (1 << half) - 1
    for i in rounds:
        left, right = (left, right ^ _digest(f"{bits} {i} {left}", half)) if i % 2 else (
            left ^ _digest(f"{bits} {i} {right}", half), right)
    return left << half | right
