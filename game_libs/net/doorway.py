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
from .share import PORTS, make

SSDP: tuple[str, int] = ("239.255.255.250", 1900)
WAIT: float = 2.5           # seconds given to the router to show itself
ANSWER: float = 4.0         # seconds given to each of its answers
LEASE: int = 3600           # seconds the way stays open if the game is killed
LARGEST: int = 1 << 18      # bytes of an answer
NAME: str = "Shift"
SEARCHED: tuple[str, ...] = ("urn:schemas-upnp-org:device:InternetGatewayDevice:1",
                             "urn:schemas-upnp-org:device:InternetGatewayDevice:2")
V4: tuple[str, ...] = ("WANIPConnection", "WANPPPConnection")
V6: str = "WANIPv6FirewallControl"
OUTSIDE: dict[int, str] = {socket.AF_INET: "192.0.2.1", socket.AF_INET6: "2001:db8::1"}    # nobody: nothing is sent


class RouterError(OSError):
    """The router refuses, or makes no sense."""

    def __init__(self, text: str, code: int = 0) -> None:
        super().__init__(text)
        self.code: int = code


# ----- This computer ----- #
def own_address(family: int = socket.AF_INET) -> str | None:
    """The address this computer goes out with, or None."""
    try:
        with socket.socket(family, socket.SOCK_DGRAM) as sock:
            sock.connect((OUTSIDE[family], 9))
            return sock.getsockname()[0].partition("%")[0]
    except OSError:
        return None


def _is_public(address: str | None) -> bool:
    try:
        return ip_address(address or "").is_global
    except ValueError:
        return False


# ----- Router ----- #
class Router:
    """Router object: the services of the box of the house that open a way in."""

    def __init__(self, location: str) -> None:
        """location: where it describes itself. RouterError when it makes no sense."""
        self.services: dict[str, tuple[str, str]] = {}      # short name -> (type, address)
        root = self._parse(self._request(location, "GET"))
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
    def find(cls) -> Router | None:
        """The router of the house, or None."""
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            try:
                for kind in SEARCHED:
                    sock.sendto(f'M-SEARCH * HTTP/1.1\r\nHOST: {SSDP[0]}:{SSDP[1]}\r\nMAN: "ssdp:discover"\r\n'
                                f"MX: 1\r\nST: {kind}\r\n\r\n".encode("ascii"), SSDP)
            except OSError:
                return None
            end, seen = monotonic() + WAIT, set()
            while (left := end - monotonic()) > 0:
                sock.settimeout(left)
                try:
                    data, sender = sock.recvfrom(4096)
                except OSError:
                    continue
                found = re.search(rb"^location:\s*(\S+)", data, re.I | re.M)
                location = found.group(1).decode("latin-1") if found else ""
                try:
                    if location in seen or urlsplit(location).hostname != sender[0]:    # it speaks for itself only
                        continue
                    seen.add(location)
                    router = cls(location)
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
            "Content-Type": 'text/xml; charset="utf-8"', "SOAPAction": f'"{kind}#{action}"'}))
        return {one.tag.rpartition("}")[2]: (one.text or "").strip() for one in answer.iter()}

    @classmethod
    def _request(cls, url: str, method: str, body: bytes | None = None, headers: dict | None = None) -> bytes:
        parts = urlsplit(url)
        if parts.scheme != "http" or not parts.hostname:
            raise RouterError("not an address")
        link = http.client.HTTPConnection(parts.hostname, parts.port or 80, timeout=ANSWER)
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
class Doorway:
    """
    Doorway object

    Opens the way in a thread of its own, keeps it open, and close() shuts it.

    Attributes:
        - code (str | None): What to give the other player; None while the router is being asked.
        - sure (bool): Reached by IPv6, the router has not said it lets others in when it is False.
    """

    def __init__(self, port: int, on_code: Callable[[str], None] = lambda code: None) -> None:
        """
        Args:
            - port (int): Where the game listens on this computer.
            - on_code (Callable): Called with the code as soon as it is known, in another thread.
        """
        self.code: str | None = None
        self.sure: bool = True
        self._port: int = port
        self._on_code: Callable[[str], None] = on_code
        self._router: Router | None = None
        self._shut: Callable[[], None] | None = None        # undoes what the router was asked
        self._again: Callable[[], None] | None = None       # asks it for some more time
        self._stop: Event = Event()
        self._thread: Thread = Thread(target=self._live, name="doorway", daemon=True)
        self._thread.start()

    def close(self) -> None:
        """Shut the way; it may go on for a few seconds after this returns."""
        self._stop.set()

    def wait(self, seconds: float) -> None:
        """Before leaving the game: give the router time to shut the way."""
        self._thread.join(seconds)

    def _live(self) -> None:
        try:
            code = self._open()
        except Exception:
            logger.error(f"[doorway] stopped:\n{traceback.format_exc()}")
            code = make(own_address() or "127.0.0.1")
        self.code = code
        self._on_code(code)
        while not self._stop.wait(LEASE / 2):
            self._try(self._again)
        self._try(self._shut)

    @staticmethod
    def _try(ask: Callable[[], None] | None) -> None:
        try:
            if ask is not None:
                ask()
        except (OSError, ValueError, http.client.HTTPException) as e:
            logger.warning(f"[doorway] {e}")

    def _open(self) -> str:
        """The shortest code that crosses the Internet, else one for this house."""
        home = own_address() or "127.0.0.1"
        self._router = Router.find()
        if _is_public(home):                    # no router in between
            return make(home) if self._port == PORTS[0] else make(home, self._port)
        outside = self._open_v4(home)
        if outside is not None:
            return make(*outside)
        six = own_address(socket.AF_INET6)
        if _is_public(six):
            self.sure = self._open_v6(six)
            return make(six)
        return make(home)

    def _open_v4(self, home: str) -> tuple[str, int] | None:
        """(address, port) of the way opened by the router, or None."""
        for service in V4:
            if self._router is None or service not in self._router.services:
                continue
            try:
                address = self._router.call(service, "GetExternalIPAddress").get("NewExternalIPAddress")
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
            router.call(service, "AddPortMapping", **place, NewInternalPort=self._port, NewInternalClient=home,
                        NewEnabled=1, NewPortMappingDescription=NAME, NewLeaseDuration=lease)

        for lease in (LEASE, 0):                # some routers only open a way for good
            try:
                ask(lease)
            except RouterError as e:
                logger.info(f"[doorway] port {port} refused ({e.code})")
                if e.code != 725:
                    return False
                continue
            self._again = lambda: ask(lease)
            self._shut = lambda: router.call(service, "DeletePortMapping", **place)
            return True
        return False

    def _open_v6(self, address: str) -> bool:
        """Have the router let others reach this computer. False when it does not say so."""
        router = self._router
        if router is None or V6 not in router.services:
            return False
        try:
            way = router.call(V6, "AddPinhole", RemoteHost="", RemotePort=0, InternalClient=address,
                              InternalPort=self._port, Protocol=17, LeaseTime=LEASE).get("UniqueID")
        except (OSError, ValueError, http.client.HTTPException) as e:
            logger.warning(f"[doorway] IPv6: {e}")
            return False
        self._again = lambda: router.call(V6, "UpdatePinhole", UniqueID=way, NewLeaseTime=LEASE)
        self._shut = lambda: router.call(V6, "DeletePinhole", UniqueID=way)
        return True
