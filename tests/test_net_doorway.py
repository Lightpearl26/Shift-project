# -*- coding: utf-8 -*-

"""
tests.test_net_doorway
___________________________________________________________________________________________________
Description:
    The way in from the Internet, with a router that is not one: what it is asked, and the code
    that comes out of it. The real one is never called (see conftest).
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from http.server import BaseHTTPRequestHandler, HTTPServer
import re
import socket
from threading import Thread

# import external modules
import pytest

# import game_libs
from game_libs.net import doorway
from game_libs.net.doorway import Doorway, Router
from game_libs.net.share import read

from .test_net_link import soon

HOME, SIX = "192.168.1.24", "2a01:e0a:1:2:3:4:5:6"


class Box:
    """A router on this computer; ways: what is open now."""

    def __init__(self) -> None:
        self.outside, self.refused, self.lasting, self.services = "82.64.12.9", set(), False, ["WANIPConnection"]
        self.ways, self.asked, self.page, self.location = {}, [], None, None
        box = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.reply(200, box.page or "<root xmlns='urn:x'>" + "".join(
                    f"<service><serviceType>urn:schemas-upnp-org:service:{name}:1</serviceType>"
                    f"<controlURL>/{name}</controlURL></service>" for name in box.services) + "</root>")

            def do_POST(self):
                text = self.rfile.read(int(self.headers["Content-Length"])).decode()
                action = re.search(r"#(\w+)", self.headers["SOAPAction"]).group(1)
                values = dict(re.findall(r"<(\w+)>([^<]*)</\1>", text))
                self.reply(*box.answer(action, values))

            def reply(self, status, text):
                self.send_response(status)
                self.end_headers()
                self.wfile.write(text.encode())

            def log_message(self, *args):
                pass

        self.web = HTTPServer(("127.0.0.1", 0), Handler)
        self.radio = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.radio.bind(("127.0.0.1", 0))
        for work in (self.web.serve_forever, self.show):
            Thread(target=work, daemon=True).start()

    def show(self) -> None:
        while True:
            try:
                _, who = self.radio.recvfrom(4096)
                location = self.location or f"http://127.0.0.1:{self.web.server_port}/box.xml"
                self.radio.sendto(f"HTTP/1.1 200 OK\r\nLOCATION: {location}\r\n\r\n".encode(), who)
            except ConnectionResetError:
                continue
            except OSError:
                return

    def answer(self, action: str, values: dict) -> tuple[int, str]:
        self.asked.append(action)
        error = 0
        if action == "AddPortMapping":
            port = int(values["NewExternalPort"])
            error = 718 if port in self.refused else 725 if self.lasting and values["NewLeaseDuration"] != "0" else 0
            if not error:
                self.ways[port] = (values["NewInternalClient"], int(values["NewInternalPort"]))
        elif action == "DeletePortMapping":
            self.ways.pop(int(values["NewExternalPort"]))
        elif action == "AddPinhole":
            self.ways[6] = (values["InternalClient"], int(values["InternalPort"]))
        elif action == "DeletePinhole":
            self.ways.pop(6)
        if error:
            return 500, f"<e><errorCode>{error}</errorCode></e>"
        return 200, (f"<a><NewExternalIPAddress>{self.outside}</NewExternalIPAddress>"
                     "<UniqueID>7</UniqueID></a>")

    def close(self) -> None:
        self.web.shutdown()
        self.web.server_close()
        self.radio.close()


@pytest.fixture
def box(monkeypatch):
    one = Box()
    monkeypatch.setattr(doorway, "SSDP", one.radio.getsockname())
    monkeypatch.setattr(doorway, "WAIT", 0.4)
    addresses = {socket.AF_INET: HOME, socket.AF_INET6: None}
    monkeypatch.setattr(doorway, "own_address", lambda family=socket.AF_INET: addresses[family])
    one.addresses = addresses
    yield one
    one.close()


def opened(port: int = 50505) -> Doorway:
    told = []
    way = Doorway(port, told.append)
    soon(lambda: told, 5)
    assert told == [way.code]
    return way


def test_the_router_opens_then_shuts_the_way(box) -> None:
    way = opened(1234)
    assert read(way.code) == ("82.64.12.9", 50505) and len(way.code) == 10
    assert box.ways == {50505: (HOME, 1234)}
    way.close()
    way.wait(3)
    assert box.ways == {}


def test_another_port_when_one_is_taken(box) -> None:
    box.refused = {50505, 40505}
    way = opened()
    assert read(way.code) == ("82.64.12.9", 20505) and list(box.ways) == [20505]
    way.close()


def test_a_router_that_only_opens_for_good(box) -> None:
    box.lasting = True
    way = opened()
    assert read(way.code)[1] == 50505
    way.close()
    way.wait(3)
    assert box.ways == {}


@pytest.mark.parametrize("shared", ["100.64.3.2", "192.168.0.12", "10.1.2.3", "", "oops"])
def test_a_shared_address_goes_through_ipv6(box, shared) -> None:
    box.outside, box.addresses[socket.AF_INET6] = shared, SIX
    box.services.append("WANIPv6FirewallControl")
    way = opened()
    assert read(way.code) == (SIX, 50505) and way.sure and box.ways == {6: (SIX, 50505)}
    way.close()
    way.wait(3)
    assert box.ways == {}


def test_ipv6_without_a_word_from_the_router(box) -> None:
    box.outside, box.addresses[socket.AF_INET6] = "100.64.3.2", SIX
    way = opened()
    assert read(way.code) == (SIX, 50505) and not way.sure
    way.close()


def test_no_way_in_stays_at_home(box) -> None:
    box.refused = set(doorway.PORTS)
    way = opened()
    assert read(way.code) == (HOME, 50505) and len(way.code) == 6
    way.close()


def test_no_router(box, monkeypatch) -> None:
    monkeypatch.setattr(doorway, "SSDP", ("127.0.0.1", 9))
    way = opened()
    assert read(way.code)[0] == HOME
    way.close()


def test_the_way_is_kept_open(box, monkeypatch) -> None:
    monkeypatch.setattr(doorway, "LEASE", 0.1)
    way = opened()
    soon(lambda: box.asked.count("AddPortMapping") >= 3)
    way.close()


@pytest.mark.parametrize("page", ["oops", "<!DOCTYPE a [<!ENTITY b 'c'>]><a>&b;</a>", "<a>" + "b" * 300_000 + "</a>",
                                  "<root><service><serviceType>x:x:x:WANIPConnection:1</serviceType>"
                                  "<controlURL>http://10.9.9.9/x</controlURL></service></root>"])
def test_a_strange_router_is_left_alone(box, page) -> None:
    box.page = page
    assert Router.find() is None


def test_nobody_speaks_for_another(box) -> None:
    box.location = f"http://localhost:{box.web.server_port}/box.xml"
    assert Router.find() is None
