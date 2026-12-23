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
from time import sleep

# import external modules
import pytest

# import game_libs
from game_libs.net import addresses, doorway
from game_libs.net.doorway import Doorway, Router
from game_libs.net.share import read

from .test_net_link import soon

HOME, SIX = "192.168.1.24", "2a01:e0a:1:2:3:4:5:6"


class Box:
    """A router on this computer; ways: what is open now."""

    def __init__(self) -> None:
        self.outside, self.refused, self.lasting, self.services = "82.64.12.9", set(), False, ["WANIPConnection"]
        self.ways, self.asked, self.page, self.location = {}, [], None, None
        self.picky = False                  # opens a way by IPv6 only to who asks for it from there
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
            self.ways.pop(int(values["NewExternalPort"]), None)      # may be asked twice
        elif action == "AddPinhole" and self.picky:
            error = 606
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
    ways, start = [], Doorway.__init__
    monkeypatch.setattr(Doorway, "__init__", lambda self, *args, **options: (ways.append(self), start(self, *args, **options))[1])
    yield one
    for way in ways:                    # the next test would wait for one that a failure has left open
        way.close()
    Doorway.wait_all(20)
    one.close()


def opened(port: int = 50505, **options) -> Doorway:
    told = []
    way = Doorway(port, told.append, **options)
    soon(lambda: told, 20)              # the disk may be slow to take the log
    assert told == [way.code]
    return way


def test_the_router_opens_then_shuts_the_way(box) -> None:
    way = opened(1234)
    assert read(way.code) == ("82.64.12.9", 50505) and len(way.code) == 10 and way.outside
    assert box.ways == {50505: (HOME, 1234)}
    way.close()
    way.wait(20)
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
    way.wait(20)
    assert box.ways == {}


@pytest.mark.parametrize("shared", ["100.64.3.2", "192.168.0.12", "10.1.2.3", "", "oops"])
def test_a_shared_address_goes_through_ipv6(box, shared) -> None:
    box.outside, box.addresses[socket.AF_INET6] = shared, SIX
    box.services.append("WANIPv6FirewallControl")
    way = opened()
    assert read(way.code) == (SIX, 50505) and way.sure and box.ways == {6: (SIX, 50505)}
    way.close()
    way.wait(20)
    assert box.ways == {}


def test_the_way_leads_where_the_game_listens(box) -> None:
    lasting = "2a01:e0a:1:2::7"
    box.outside, box.addresses[socket.AF_INET6] = "100.64.3.2", SIX         # that of the day
    box.services.append("WANIPv6FirewallControl")
    way = opened(six=lasting)
    assert read(way.code) == (lasting, 50505) and box.ways == {6: (lasting, 50505)} and way.sure
    way.close()


def test_a_router_that_only_obeys_the_address_itself(box, monkeypatch) -> None:
    box.outside, box.addresses[socket.AF_INET6], box.picky = "100.64.3.2", SIX, True
    box.services.append("WANIPv6FirewallControl")
    asked = []

    def find_six(address, stop=None):
        asked.append(address)
        box.picky = False                       # it sees now who asks
        return Router(f"http://127.0.0.1:{box.web.server_port}/box.xml", "127.0.0.1")
    monkeypatch.setattr(Router, "find_six", find_six)
    way = opened()
    assert asked == [SIX] and way.sure and box.ways == {6: (SIX, 50505)}
    way.close()
    way.wait(20)
    assert box.ways == {}


def test_the_router_is_asked_on_the_network_of_the_house(box, monkeypatch) -> None:
    asked = []
    monkeypatch.setattr(Router, "find", classmethod(lambda cls, stop=None, home=None: asked.append(home)))
    opened().close()
    assert asked == [HOME]


@pytest.mark.parametrize("known, given", [
    (["fe80::1", "2a01:e0a:1:3::7", "2a01:e0a:1:2::7"], "2a01:e0a:1:2::7"), (["fe80::1"], SIX), ([], SIX)])
def test_the_lasting_address(monkeypatch, known, given) -> None:
    monkeypatch.setattr(addresses.sys, "platform", "win32")
    monkeypatch.setattr(addresses, "_known", lambda: [(SIX, 4, False), *((one, 4, True) for one in known)])
    assert addresses.steady(SIX) == given and addresses.steady(None) is None


def test_ipv6_without_a_word_from_the_router(box) -> None:
    box.outside, box.addresses[socket.AF_INET6] = "100.64.3.2", SIX
    way = opened()
    assert read(way.code) == (SIX, 50505) and not way.sure
    way.close()


def test_no_way_in_stays_at_home(box) -> None:
    box.refused = set(doorway.PORTS)
    way = opened()
    assert read(way.code) == (HOME, 50505) and len(way.code) == 6 and not way.outside
    way.close()


def test_no_router(box, monkeypatch) -> None:
    monkeypatch.setattr(doorway, "SSDP", ("127.0.0.1", 9))
    way = opened()
    assert read(way.code)[0] == HOME
    way.close()


@pytest.mark.parametrize("address", [None, "127.0.0.1", "169.254.10.2"])
def test_without_a_network_there_is_no_code(box, address) -> None:
    box.addresses[socket.AF_INET] = address
    way = Doorway(50505, lambda code: pytest.fail("a code"))
    soon(lambda: way.nowhere, 20)
    assert way.code is None
    way.close()


def test_the_address_of_an_operator_is_not_the_internet(box) -> None:
    box.addresses[socket.AF_INET], box.outside = "100.64.3.4", "100.64.0.1"
    way = opened()
    assert not way.outside
    way.close()


def test_ipv6_only_when_the_game_listens_to_it(box) -> None:
    box.outside, box.addresses[socket.AF_INET6] = "100.64.3.2", SIX
    way = opened(six=None)
    assert read(way.code)[0] == HOME
    way.close()


def test_a_way_whose_answer_is_lost_is_shut(box, monkeypatch) -> None:
    monkeypatch.setattr(doorway, "ANSWER", 0.2)
    answer = box.answer
    monkeypatch.setattr(box, "answer", lambda action, values: (
        answer(action, values), sleep(0.3 if action == "AddPortMapping" else 0))[0])
    way = opened()
    assert not way.outside
    way.close()
    Doorway.wait_all(20)
    soon(lambda: box.ways == {}, 5)
    assert "DeletePortMapping" in box.asked


def test_leaving_at_once_leaves_nothing_open(box, monkeypatch) -> None:
    answer = box.answer
    monkeypatch.setattr(box, "answer", lambda action, values: (sleep(0.2), answer(action, values))[1])
    way = Doorway(50505)
    soon(lambda: box.asked, 20)
    way.close()
    Doorway.wait_all(20)
    assert box.ways == {}


def test_the_last_game_does_not_shut_the_way_of_the_next(box, monkeypatch) -> None:
    answer = box.answer
    monkeypatch.setattr(box, "answer", lambda action, values: (
        sleep(0.4 if action == "DeletePortMapping" else 0), answer(action, values))[1])
    opened().close()
    way = opened()
    sleep(0.6)
    assert 50505 in box.ways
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
