# -*- coding: utf-8 -*-

"""
game_libs.net.addresses
___________________________________________________________________________________________________
Description:
    The addresses of this computer, and the IPv6 one that does not change. Windows goes out with another one, new
    every day: a rule of the router made for it would soon open nothing.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
import ctypes
from ipaddress import IPv6Address
import socket
import sys

OUTSIDE: dict[int, str] = {socket.AF_INET: "192.0.2.1", socket.AF_INET6: "2001:db8::1"}    # nobody: nothing is sent
TOO_SHORT: int = 111            # ERROR_BUFFER_OVERFLOW
SKIPPED: int = 0x2 | 0x4 | 0x8  # what GetAdaptersAddresses need not tell
RANDOM, PREFERRED = 5, 4        # IpSuffixOriginRandom, IpDadStatePreferred


class _SocketAddress(ctypes.Structure):
    _fields_ = [("place", ctypes.c_void_p), ("length", ctypes.c_int)]


class _Unicast(ctypes.Structure):
    pass


_Unicast._fields_ = [("length", ctypes.c_ulong), ("flags", ctypes.c_ulong), ("next", ctypes.POINTER(_Unicast)),
                     ("address", _SocketAddress), ("prefix", ctypes.c_int), ("suffix", ctypes.c_int),
                     ("state", ctypes.c_int)]


class _Adapter(ctypes.Structure):
    pass


_Adapter._fields_ = [("length", ctypes.c_ulong), ("index", ctypes.c_ulong), ("next", ctypes.POINTER(_Adapter)),
                     ("name", ctypes.c_char_p), ("unicast", ctypes.POINTER(_Unicast))]


def _known() -> list[tuple[str, int, bool]]:
    """The good IPv6 addresses of this computer: (address, number of its network card, not of the day)."""
    ask = ctypes.WinDLL("iphlpapi").GetAdaptersAddresses
    size = ctypes.c_ulong(1 << 15)
    for _ in range(3):
        room = ctypes.create_string_buffer(size.value)
        answer = ask(int(socket.AF_INET6), SKIPPED, None, room, ctypes.byref(size))
        if answer != TOO_SHORT:
            break
    if answer != 0:
        raise OSError(answer, "GetAdaptersAddresses")
    found, adapter = [], ctypes.cast(room, ctypes.POINTER(_Adapter))
    while adapter:
        one = adapter.contents.unicast
        while one:
            if one.contents.state == PREFERRED:
                address = str(IPv6Address(ctypes.string_at(one.contents.address.place + 8, 16)))
                found.append((address, adapter.contents.index, one.contents.suffix != RANDOM))
            one = one.contents.next
        adapter = adapter.contents.next
    return found


def own_address(family: int = socket.AF_INET) -> str | None:
    """The address this computer goes out with, or None."""
    try:
        with socket.socket(family, socket.SOCK_DGRAM) as sock:
            sock.connect((OUTSIDE[family], 9))
            return sock.getsockname()[0].partition("%")[0]
    except OSError:
        return None


def steady(address: str | None) -> str | None:
    """The lasting address on the same network as the one this computer goes out with; that one without any."""
    if address is None or sys.platform != "win32":
        return address
    try:
        network = int(IPv6Address(address)) >> 64
        return next((one for one, _, lasting in _known() if lasting and int(IPv6Address(one)) >> 64 == network), address)
    except (OSError, ValueError, AttributeError):
        return address


def card(address: str) -> int:
    """Number of the network card that has an IPv6 address; 0 lets the system choose."""
    try:
        return next((number for one, number, _ in _known() if one == address), 0) if sys.platform == "win32" else 0
    except (OSError, ValueError, AttributeError):
        return 0
