# -*- coding: utf-8 -*-

"""
tests.test_net_share
___________________________________________________________________________________________________
Description:
    The code to join a game: what it holds, how short it is, and what is not a code.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import game_libs
from game_libs.net.share import LETTERS, PORTS, CodeError, make, make_room, pretty, prove, read, read_room


@pytest.mark.parametrize("address, letters", [
    ("192.168.1.24", 6), ("192.168.255.255", 6), ("10.0.0.1", 8), ("10.255.255.255", 8), ("172.16.0.1", 8),
    ("172.31.255.255", 8), ("82.64.12.9", 10), ("255.255.255.255", 10), ("172.32.0.1", 10), ("127.0.0.1", 10),
    ("2a01:e0a:1:2:3:4:5:6", 26), ("2000::", 26), ("3fff:ffff:ffff:ffff:ffff:ffff:ffff:ffff", 26)])
def test_a_code_leads_to_its_address(address, letters) -> None:
    for _ in range(50):
        code = make(address)
        assert len(code) == letters and set(code) <= set(LETTERS)
        assert read(code) == (address, 50505)


@pytest.mark.parametrize("room", [0, 1, 123456, (1 << 20) - 1])
def test_a_code_leads_to_its_room(room) -> None:
    codes = {make_room(room) for _ in range(50)}
    assert len(codes) > 40 and all(len(code) == 9 and read_room(code) == room for code in codes)
    assert pretty("ABCDEFGHJ") == "ABC-DEF-GHJ" and read_room(make("192.168.1.24")) is None


def test_a_room_mistyped_is_no_code() -> None:
    code, wrong = make_room(77), 0
    for letter in LETTERS:
        try:
            read_room(letter + code[1:])
        except CodeError:
            wrong += 1
    assert wrong > 20


@pytest.mark.parametrize("port", PORTS)
def test_the_port_of_the_router_is_in_it(port) -> None:
    assert read(make("82.64.12.9", port)) == ("82.64.12.9", port)


def test_it_may_be_typed_in_any_way() -> None:
    code = make("82.64.12.9")
    assert pretty(code) == f"{code[:5]}-{code[5:]}" and len(pretty(make("192.168.0.1"))) == 7
    assert read(f"  {pretty(code).lower()} \n") == read(code)


def test_two_codes_of_a_place_look_different() -> None:
    codes = {make("82.64.12.9") for _ in range(200)}
    assert len(codes) > 150
    assert all(len({code[i] for code in codes}) > 15 for i in range(10))      # no letter gives anything away


def test_a_wrong_letter_is_nearly_always_seen() -> None:
    wrong = tries = 0
    for _ in range(20):
        code = make("82.64.12.9")
        for i in range(10):
            for letter in LETTERS:
                if letter != code[i]:
                    tries += 1
                    try:
                        read(code[:i] + letter + code[i + 1:])
                        wrong += 1
                    except CodeError:
                        pass
    assert wrong / tries < 0.1


@pytest.mark.parametrize("text", ["", "ABC", "ABCDEFG", "ABCDE1", "ABCDEO", "\u00e9\u00e9\u00e9\u00e9\u00e9\u00e9", "192.168.1.24", "A" * 1000])
def test_this_is_not_a_code(text) -> None:
    with pytest.raises(CodeError):
        read(text)


@pytest.mark.parametrize("address, port", [("fe80::1%12", 50505), ("::1", 50505), ("82.64.12.9", 80)])
def test_what_no_code_can_hold(address, port) -> None:
    with pytest.raises(CodeError):
        make(address, port)


def test_a_proof_needs_the_code() -> None:
    assert prove("ABC", "question") == prove("ABC", "question") != prove("ABD", "question")
    assert prove("ABC", "question") != prove("ABC", "other")
