# -*- coding: utf-8 -*-

"""
game_libs.net.doorway
___________________________________________________________________________________________________
Description:
    How the other player can come in from the Internet: asks the router to let them through while
    the game lasts (UPnP), and makes the code to give them. A router that shares its address with
    the neighbourhood (CGNAT) cannot: the game is then reached by IPv6, where each computer has an
    address of its own.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
import http.client
from ipaddress import ip_address
import re
import socket
from threading import Event, Thread
from time import monotonic
import traceback
from typing import Callable
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree
from xml.sax.saxutils import escape

# import game_libs
from .. import logger
from .addresses import card, own_address
from .relay import RENEW, HostTunnel, Tunnel
from .share import PORTS, make, make_room

SSDP: tuple[str, int] = ("239.255.255.250", 1900)
SSDP6: tuple[str, int] = ("ff02::c", 1900)
WAIT: float = 2.5           # seconds given to the router to show itself
ANSWER: float = 4.0         # seconds given to each of its answers
TRIES: int = 3              # times it is asked to shut a way, without an answer
LEASE: int = 3600           # seconds the way stays open if the game is killed
LARGEST: int = 1 << 18      # bytes of an answer
NAME: str = "Shift"
SEARCHED: tuple[str, ...] = ("urn:schemas-upnp-org:device:InternetGatewayDevice:1",
                             "urn:schemas-upnp-org:device:InternetGatewayDevice:2")
V4: tuple[str, ...] = ("WANIPConnection", "WANPPPConnection")
V6: str = "WANIPv6FirewallControl"


class RouterError(OSError):
    """The router refuses, or makes no sense."""

    def __init__(self, text: str, code: int = 0) -> None:
        super().__init__(text)
        self.code: int = code


# ----- This computer ----- #
def _is_public(address: str | None) -> bool:
    try:
        return ip_address(address or "").is_global
    except ValueError:
        return False


# ----- Router ----- #
class Router:
    """Router object: the services of the box of the house that open a way in."""

    def __init__(self, location: str, source: str | None = None) -> None:
        """
        location: where it describes itself. source: the address of this computer to ask from. RouterError
        when it makes no sense.
        """
        self._source: str | None = source
        self.services: dict[str, tuple[str, str]] = {}      # short name -> (type, address)
        root = self._parse(self._request(location, "GET", source=source))
        base = root.findtext(".//{*}URLBase") or location
        for service in root.iter():
            if service.tag.rpartition("}")[2] != "service":
                continue
            kind, control = service.findtext("{*}serviceType") or "", service.findtext("{*}controlURL") or ""
            name = kind.split(":")[-2] if kind.count(":") >= 4 else ""
            url = urljoin(base, control)
            if name in (*V4, V6) and control and urlsplit(url).hostname == urlsplit(location).hostname:
                self.services.setdefault(name, (kind, url))
        self.host: str = urlsplit(location).hostname or ""

    @classmethod
    def find(cls, stop: Event | None = None, home: str | None = None) -> Router | None:
        """
        The router of the house, or None. stop: gives up once it is set. home: the address of this computer
        there, else a private network such as Tailscale may be asked instead.
        """
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            try:
                if home is not None:
                    sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(home))
            except OSError as e:
                logger.info(f"[doorway] {home} cannot be chosen: {e}")
            return cls._search(sock, SSDP, f"{SSDP[0]}:{SSDP[1]}", stop, lambda host, sender: host == sender)

    @classmethod
    def find_six(cls, address: str, stop: Event | None = None) -> Router | None:
        """The router again, asked by IPv6 from an address: some only open a way to who asks for it."""
        network = int(ip_address(address)) >> 64

        def is_near(host: str, sender: str) -> bool:
            return host == sender or int(ip_address(host)) >> 64 == network
        try:
            with socket.socket(socket.AF_INET6, socket.SOCK_DGRAM) as sock:
                return cls._search(sock, (*SSDP6, 0, card(address)), f"[{SSDP6[0]}]:{SSDP6[1]}", stop, is_near, address)
        except OSError:                         # no IPv6 here
            return None

    @classmethod
    def _search(cls, sock: socket.socket, place: tuple, name: str, stop: Event | None,
                is_its: Callable[[str, str], bool], source: str | None = None) -> Router | None:
        """Call the routers and take the first that is understood. is_its(host, sender): it speaks for itself only."""
        try:
            for kind in SEARCHED:
                sock.sendto(f'M-SEARCH * HTTP/1.1\r\nHOST: {name}\r\nMAN: "ssdp:discover"\r\n'
                            f"MX: 1\r\nST: {kind}\r\n\r\n".encode("ascii"), place)
        except OSError:
            return None
        end, seen = monotonic() + WAIT, set()
        while (left := end - monotonic()) > 0 and not (stop is not None and stop.is_set()):
            sock.settimeout(min(left, 0.2))
            try:
                data, sender = sock.recvfrom(4096)
            except OSError:
                continue
            found = re.search(rb"^location:\s*(\S+)", data, re.I | re.M)
            location = found.group(1).decode("latin-1") if found else ""
            try:
                if location in seen or not is_its(urlsplit(location).hostname or "", sender[0].partition("%")[0]):
                    continue
                seen.add(location)
                router = cls(location, source)
            except (OSError, ValueError, http.client.HTTPException) as e:
                logger.warning(f"[doorway] router not understood: {type(e).__name__}")
                continue
            if router.services:
                return router
        return None

    def call(self, service: str, action: str, **values: object) -> dict[str, str]:
        """Ask something. RouterError when it refuses, with its code."""
        kind, url = self.services[service]
        arguments = "".join(f"<{name}>{escape(str(value))}</{name}>" for name, value in values.items())
        body = ('<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
                's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body>'
                f'<u:{action} xmlns:u="{escape(kind)}">{arguments}</u:{action}></s:Body></s:Envelope>')
        answer = self._parse(self._request(url, "POST", body.encode("utf-8"), {
            "Content-Type": 'text/xml; charset="utf-8"', "SOAPAction": f'"{kind}#{action}"'}, self._source))
        return {one.tag.rpartition("}")[2]: (one.text or "").strip() for one in answer.iter()}

    @classmethod
    def _request(cls, url: str, method: str, body: bytes | None = None, headers: dict | None = None,
                 source: str | None = None) -> bytes:
        parts = urlsplit(url)
        if parts.scheme != "http" or not parts.hostname:
            raise RouterError("not an address")
        link = http.client.HTTPConnection(parts.hostname, parts.port or 80, timeout=ANSWER,
                                          source_address=(source, 0) if source else None)
        try:
            link.request(method, (parts.path or "/") + (f"?{parts.query}" if parts.query else ""), body, headers or {})
            answer = link.getresponse()
            data = answer.read(LARGEST + 1)
        finally:
            link.close()
        if len(data) > LARGEST:
            raise RouterError("answer too long")
        if answer.status != 200:
            code = re.search(rb"<errorCode>\s*(\d{1,5})", data)
            raise RouterError(f"{method} refused: {answer.status}", int(code.group(1)) if code else 0)
        return data

    @staticmethod
    def _parse(data: bytes) -> ElementTree.Element:
        if b"<!" in data.replace(b"<!--", b""):         # no router needs it, and it can hide a trap
            raise RouterError("unexpected answer")
        try:
            return ElementTree.fromstring(data)
        except ElementTree.ParseError as e:
            raise RouterError("unreadable answer") from e


# ----- Doorway class ----- #
class _Stopped(Exception):
    """The game is over: nothing has to be opened any more."""


class Doorway:
    """
    Doorway object

    Opens the way in a thread of its own, keeps it open, and close() shuts it.

    Attributes:
        - code (str | None): What to give the other player; None while the router is being asked.
        - outside (bool): The code works from the Internet.
        - nowhere (bool): This computer has no network, and there will be no code.
        - relayed (bool): The code leads to our server: nothing has to be opened.
        - sure (bool): Reached by IPv6, the router has not said it lets others in when it is False.
    """

    _all: list[Thread] = []             # those that may still have something to shut

    def __init__(self, port: int, on_code: Callable[[str], None] = lambda code: None, six: str | None = "",
                 carry: Callable[[Tunnel], None] | None = None) -> None:
        """
        Args:
            - port (int): Where the game listens on this computer.
            - on_code (Callable): Called with the code as soon as it is known, in another thread.
            - six (str | None): IPv6 address where the game listens; empty: all of them, None: nowhere.
            - carry (Callable | None): Given the way through our server, to listen to it; None: without it.
        """
        self.code: str | None = None
        self.outside: bool = False
        self.nowhere: bool = False
        self.relayed: bool = False
        self._carry: Callable[[Tunnel], None] | None = carry
        self._every: float = LEASE / 2                      # seconds between two _again()
        self._six: str | None = six
        self.sure: bool = True
        self._port: int = port
        self._on_code: Callable[[str], None] = on_code
        self._router: Router | None = None
        self._undo: list[Callable[[], None]] = []           # shuts what the router was asked, even without its answer
        self._again: Callable[[], None] | None = None       # asks it for some more time
        self._stop: Event = Event()
        self._thread: Thread = Thread(target=self._live, name="doorway", daemon=True)
        Doorway._all = self._last = [one for one in Doorway._all if one.is_alive()]
        Doorway._all = [*self._last, self._thread]
        self._thread.start()

    def close(self) -> None:
        """Shut the way; it may go on for a few seconds after this returns."""
        self._stop.set()

    def wait(self, seconds: float) -> None:
        """Give the router time to shut the way."""
        self._thread.join(seconds)

    @classmethod
    def wait_all(cls, seconds: float) -> None:
        """Before leaving the game: wait() for every one that was closed."""
        end = monotonic() + seconds
        for thread in cls._all:
            thread.join(max(0.0, end - monotonic()))

    def _live(self) -> None:
        try:
            code = self._meet()
            if code is None:
                for last in self._last:         # it would shut this way with its own
                    last.join(3 * ANSWER)
                code = self._open()
        except _Stopped:
            code = None
        except Exception:
            logger.error(f"[doorway] stopped:\n{traceback.format_exc()}")
            home = self._home()
            code = make(home) if home else None
        if code is not None and not self._stop.is_set():
            self.code = code
            self._on_code(code)
        self.nowhere = code is None
        while not self._stop.wait(self._every):
            self._try(self._again)
        for undo in self._undo:
            for _ in range(TRIES):              # it may still be busy with what it was asked before
                if self._try(undo):
                    break

    def _ask(self, service: str, action: str, **values: object) -> dict[str, str]:
        """Ask the router, unless the game is over."""
        if self._stop.is_set():
            raise _Stopped
        return self._router.call(service, action, **values)

    @staticmethod
    def _home() -> str | None:
        """The address of this computer in the house, or None without a network."""
        home = own_address()
        ip = ip_address(home or "127.0.0.1")
        return None if ip.is_loopback or ip.is_link_local else home

    @staticmethod
    def _try(ask: Callable[[], None] | None) -> bool:
        """False when the router has not answered."""
        try:
            if ask is not None:
                ask()
        except _Stopped:
            pass
        except RouterError as e:                # it has answered: asking again changes nothing
            logger.warning(f"[doorway] {e}")
        except (OSError, ValueError, http.client.HTTPException) as e:
            logger.warning(f"[doorway] {e}")
            return False
        return True

    def _meet(self) -> str | None:
        """A code for a room of our server, or None when it does not answer."""
        tunnel = HostTunnel.open(self._stop) if self._carry is not None else None
        if tunnel is None:
            return None
        self.outside = self.relayed = True
        self._again, self._every = tunnel.renew, RENEW
        self._carry(tunnel)                     # closed with the game, once it has said its last words
        return make_room(tunnel.room)

    def _open(self) -> str | None:
        """The shortest code that crosses the Internet, else one for this house; None without a network."""
        home = self._home()
        self._router = Router.find(self._stop, home)
        if self._stop.is_set():
            raise _Stopped
        if _is_public(home):                    # no router in between
            self.outside = True
            return make(home, self._port)
        outside = self._open_v4(home) if home else None
        if outside is not None:
            self.outside = True
            return make(*outside)
        six = own_address(socket.AF_INET6) if self._six == "" else self._six
        if _is_public(six):
            self.outside, self.sure = True, self._open_v6(six)
            return make(six)
        return make(home) if home else None

    def _open_v4(self, home: str) -> tuple[str, int] | None:
        """(address, port) of the way opened by the router, or None."""
        for service in V4:
            if self._router is None or service not in self._router.services:
                continue
            try:
                address = self._ask(service, "GetExternalIPAddress").get("NewExternalIPAddress")
                if not _is_public(address):
                    logger.info("[doorway] the address of the router is shared: no way in by IPv4")
                    continue
                for port in PORTS:
                    if self._map(service, home, port):
                        return address, port
            except (OSError, ValueError, http.client.HTTPException) as e:
                logger.warning(f"[doorway] {service}: {e}")
        return None

    def _map(self, service: str, home: str, port: int) -> bool:
        """Have the router send what comes to a port to this computer. False when it refuses."""
        router, place = self._router, {"NewRemoteHost": "", "NewExternalPort": port, "NewProtocol": "UDP"}

        def ask(lease: int) -> None:
            self._ask(service, "AddPortMapping", **place, NewInternalPort=self._port, NewInternalClient=home,
                        NewEnabled=1, NewPortMappingDescription=NAME, NewLeaseDuration=lease)

        def undo() -> None:
            router.call(service, "DeletePortMapping", **place)

        for lease in (LEASE, 0):                # some routers only open a way for good
            self._undo.append(undo)
            try:
                ask(lease)
            except RouterError as e:            # it may be open for another program
                self._undo.remove(undo)
                logger.info(f"[doorway] port {port} refused ({e.code})")
                if e.code != 725:
                    return False
                continue
            self._again = lambda: ask(lease)
            return True
        return False

    def _open_v6(self, address: str) -> bool:
        """Have the router let others reach this computer. False when it does not say so."""
        if self._pierce(address):
            return True
        self._router = Router.find_six(address, self._stop)
        return self._pierce(address)

    def _pierce(self, address: str) -> bool:
        router = self._router
        if router is None or V6 not in router.services:
            return False
        try:
            way = self._ask(V6, "AddPinhole", RemoteHost="", RemotePort=0, InternalClient=address,
                              InternalPort=self._port, Protocol=17, LeaseTime=LEASE).get("UniqueID")
        except (OSError, ValueError, http.client.HTTPException) as e:
            logger.warning(f"[doorway] IPv6: {e}")
            return False
        self._again = lambda: self._ask(V6, "UpdatePinhole", UniqueID=way, NewLeaseTime=LEASE)
        self._undo.append(lambda: router.call(V6, "DeletePinhole", UniqueID=way))
        return True
