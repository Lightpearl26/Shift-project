# -*- coding: utf-8 -*-

"""
tests.test_devices
___________________________________________________________________________________________________
Description:
    Levers, plates, doors and keys: who works them, what they open, and who a door holds or crushes.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from types import SimpleNamespace

# import external modules
import pytest

# import game_libs
from game_libs import devices, partner
from game_libs.cinematic.stage import move
from game_libs.ecs_core.ai.action import look
from game_libs.header import ComponentTypes as C
from game_libs.managers.audio import AudioManager
from game_libs.managers.cinematic import CinematicManager
from game_libs.managers.dialog import DialogManager
from game_libs.managers.event import KeyState

from .helpers_scene import CAVE_HERO, DT, FLOOR_Y, HALF, entity, memory, open_prison, pos, run, until
from .test_pulse import picture
from .test_perils import begun_again, hands, shared, sora, spikes       # noqa: F401 (hands: fixture)
from .test_pulse import big, named, press

pytestmark = pytest.mark.gpu
X = 1200                    # where the door is
HX, HY = CAVE_HERO
GROUND = FLOOR_Y + 24


def lever(x: float = HX, id: str = "l", delay: float = 0) -> dict:
    if delay:
        return named("Levier_minute", x, FLOOR_Y, id, AI={"args": {"delai": delay}})
    return named("Levier", x, FLOOR_Y, id)


def plate(x: float, id: str = "p") -> dict:
    return named("Plaque", x, GROUND - 6, id)


def door(*links: str, x: float = X, id: str = "d", any: bool = False) -> dict:
    return named("Porte", x, FLOOR_Y - 24, id, AI={"args": {"mecanismes": " ".join(links), "un_seul": any}})


def locked(color: str = "rouge", x: float = X, id: str = "d") -> dict:
    return named("Porte_a_cle", x, FLOOR_Y - 24, id, AI={"args": {"couleur": color}})


def key(x: float, color: str = "rouge", id: str = "k") -> dict:
    return named("Cle", x, FLOOR_Y, id, AI={"args": {"couleur": color}})


def switch(session, id: str, on: bool = True) -> None:
    """What a script does with set_active."""
    (session.engine.switched.add if on else session.engine.switched.discard)(session.level.find(id).eid)


def active(session, id: str) -> bool:
    return devices.is_on(session.level, id)


def left(session, id: str) -> float:
    """Seconds left of a countdown."""
    return session.engine.timers[session.level.find(id).eid][0]


def part(session, id: str, component: C):
    return session.engine.get_component(session.level.find(id).eid, component)


def height(session, id: str = "d") -> int:
    return part(session, id, C.HITBOX).rect.h


def put(session, id: str, x: float, y: float) -> None:
    move(session.level, session.level.find(id).eid, (x, y))


def act(session, hands) -> None:
    hands.tap(session, "ACTION")


# ----- Levers ----- #
def test_a_lever_stays_until_it_is_pulled_again(hands) -> None:
    session = open_prison(lever(), door("l"), hero=CAVE_HERO)
    run(session, 0.1)
    assert session.level.action.near == session.level.find("l").eid and height(session) == 96
    act(session, hands)
    run(session, 1)
    assert active(session, "l") and height(session) == devices.LIP
    assert part(session, "d", C.HITBOX).rect.top == GROUND - 96
    act(session, hands)
    run(session, 1)
    assert not active(session, "l") and height(session) == 96


def test_a_lever_too_far_does_not_answer(hands) -> None:
    session = open_prison(lever(HX + 100), hero=CAVE_HERO)
    run(session, 0.1)
    assert session.level.action.near is None


def test_a_lever_that_comes_back(hands, monkeypatch) -> None:
    heard = []
    session = open_prison(lever(delay=3), door("l"), hero=CAVE_HERO)
    run(session, 0.1)
    act(session, hands)
    monkeypatch.setattr(AudioManager, "play_se", lambda name, *a, **k: heard.append((session.level.find("l"), name)))
    run(session, 2)
    assert active(session, "l")
    act(session, hands)                         # its time starts again
    run(session, 2.5)
    assert active(session, "l")
    first = len(heard)
    run(session, 0.7)                           # and the few ticks its script needs
    assert not active(session, "l") and heard[-1][1] in ("Lever", "Bars_Raise") and first > 4
    run(session, 1)
    assert height(session) == 96


def test_sora_pulls_nothing(hands) -> None:
    session = shared(sora(X, FLOOR_Y), lever(X), hero=CAVE_HERO)
    session.partner_keys = {"ACTION": KeyState.PRESSED}
    run(session, 0.2)
    assert not active(session, "l")
    session = open_prison(sora(HX), lever(), hero=CAVE_HERO)
    session.swap()
    act(session, hands)
    assert not active(session, "l")


def test_the_key_of_a_dialog_pulls_nothing(hands) -> None:
    session = open_prison(lever(), hero=CAVE_HERO)
    DialogManager.enqueue("evasion")
    until(session, lambda: session.dialog is not None)
    act(session, hands)
    assert not active(session, "l")


# ----- Plates ----- #
def test_a_plate_weighed_by_the_hero(hands) -> None:
    session = open_prison(plate(HX), door("p"), hero=CAVE_HERO)
    run(session, 0.8)
    assert active(session, "p") and height(session) == devices.LIP
    put(session, "player", HX + 200, HY)
    run(session, 0.8)
    assert not active(session, "p") and height(session) == 96


@pytest.mark.parametrize("make", [lambda x: named("pushable_block", x), big])
def test_a_plate_weighed_by_a_block(hands, make) -> None:
    session = open_prison(make(900), plate(900), door("p"), hero=CAVE_HERO)
    run(session, 0.8)
    assert height(session) == devices.LIP


def test_sora_does_not_weigh(hands) -> None:
    session = shared(sora(900, FLOOR_Y + 10), plate(900), hero=CAVE_HERO)
    run(session, 0.3)
    assert not active(session, "p")


def test_the_impulse_sends_a_block_on_a_plate(hands) -> None:
    session = shared(sora(X - 130, FLOOR_Y - 30), big(X), plate(X + 120), door("p", x=X + 500), hero=CAVE_HERO)
    run(session, DT)
    press(session)
    run(session, 2.5)
    assert height(session) == devices.LIP


# ----- Several mechanisms ----- #
@pytest.mark.parametrize("any, one, both", [(False, False, True), (True, True, True)])
def test_all_of_them_or_only_one(hands, any, one, both) -> None:
    session = open_prison(lever(id="a"), lever(900, id="b"), door("a", "b", any=any), hero=CAVE_HERO)
    switch(session, "a")
    run(session, 0.8)
    assert (height(session) == devices.LIP) is one
    switch(session, "b")
    run(session, 0.8)
    assert (height(session) == devices.LIP) is both


@pytest.mark.parametrize("links", [(), ("nobody",), ("l", "nobody")])
def test_a_door_that_nothing_opens(hands, links) -> None:
    session = open_prison(lever(), door(*links), hero=CAVE_HERO)
    switch(session, "l")
    run(session, 1)
    assert height(session) == 96


# ----- Keys ----- #
def test_a_key_opens_one_door_of_its_colour_for_good(hands) -> None:
    session = open_prison(key(HX + 60), locked(x=HX + 200), locked(x=X, id="e"), hero=CAVE_HERO)
    hands.down = {"RIGHT"}
    run(session, 2)
    assert session.level.items == [("cle", "rouge")] and pos(session, "player")[0] <= HX + 188 - HALF and height(session) == 96
    hands.down = set()
    act(session, hands)
    run(session, 1)
    assert session.level.items == [] and height(session) == devices.LIP and height(session, "e") == 96
    hands.down = {"RIGHT"}
    run(session, 1)
    assert pos(session, "player")[0] > HX + 240 and height(session) == devices.LIP


def test_another_colour_does_not(hands) -> None:
    session = open_prison(key(HX, "bleu"), locked(x=HX + 40), hero=CAVE_HERO)
    run(session, 0.1)
    assert session.level.items == [("cle", "bleu")] and session.level.action.near is None


def test_sora_leaves_the_keys(hands) -> None:
    session = shared(sora(X, FLOOR_Y), key(X), hero=CAVE_HERO)
    run(session, 0.3)
    assert session.level.items == []


def test_starting_again_puts_everything_back(hands) -> None:
    session = open_prison(key(HX), lever(), door("l"), hero=CAVE_HERO)
    run(session, 0.1)
    act(session, hands)
    run(session, 1)
    session._fail()
    begun_again(session)
    assert not active(session, "l") and height(session) == 96
    run(session, 0.1)
    assert session.level.items == [("cle", "rouge")]                      # it was there again


# ----- What a door stops ----- #
def test_a_closed_door_stops_both(hands) -> None:
    session = shared(sora(900, FLOOR_Y), door(), hero=(900, FLOOR_Y))
    hands.down, session.partner_keys = {"RIGHT"}, {"RIGHT": KeyState.HELD}
    run(session, 2)
    assert pos(session, "player")[0] <= X - 12 - HALF and X - 60 < pos(session, "sora")[0] < X


def test_an_open_door_lets_both_go(hands) -> None:
    session = shared(sora(900, FLOOR_Y), lever(), door("l"), hero=(900, FLOOR_Y))
    switch(session, "l")
    hands.down, session.partner_keys = {"RIGHT"}, {"RIGHT": KeyState.HELD}
    run(session, 2)
    assert min(pos(session, "player")[0], pos(session, "sora")[0]) > X + 50


@pytest.mark.parametrize("opened", [False, True])
def test_a_door_stops_the_impulse(hands, opened) -> None:
    session = shared(sora(X - 50, FLOOR_Y), lever(), door("l"), named("Caisse_fissuree", X + 60), hero=CAVE_HERO)
    switch(session, "l", opened)
    run(session, 0.8)
    press(session)
    assert (session.level.find("it").eid in session.engine.absent) is opened


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("gap", [0, 7, 15, 30])
@pytest.mark.parametrize("up", [0, 40])
def test_the_impulse_sends_nobody_through_a_door(hands, side, gap, up) -> None:
    x = X + side * (12 + HALF + gap)
    session = shared(sora(x + side * 60, FLOOR_Y - up / 2), door(), hero=(x, FLOOR_Y - up))
    press(session)
    for _ in range(30):
        run(session, DT)
        assert side * (pos(session, "player")[0] - X) >= 10 + HALF
    session = shared(sora(X - 40, FLOOR_Y), door(), hero=(X - 200, FLOOR_Y))
    session.engine.get_component(session.level.find("sora").eid, C.VELOCITY).value.x = 1500
    run(session, 0.3)
    assert pos(session, "sora")[0] < X


def test_sora_does_not_come_back_in_a_door(hands) -> None:
    session = shared(sora(300), door(x=HX - 40), door(x=HX + 40, id="e"), hero=CAVE_HERO)
    assert tuple(partner.beside_hero(session.level, session.level.find("sora").eid)) == CAVE_HERO


# ----- Under a door ----- #
def closing(session) -> None:
    """The door has been open, and what held it is over."""
    switch(session, "l")
    run(session, 0.8)
    switch(session, "l", False)


def test_a_block_holds_the_door(hands) -> None:
    session = open_prison(lever(), door("l"), named("pushable_block", X - 100), hero=CAVE_HERO)
    closing(session)
    put(session, "it", X, FLOOR_Y)
    run(session, 1)
    assert height(session) == 48 and pos(session, "it") == (X, FLOOR_Y)
    put(session, "it", X - 200, FLOOR_Y)
    run(session, 1)
    assert height(session) == 96


def test_a_door_crushes_the_hero(hands) -> None:
    session = open_prison(lever(), door("l"), hero=CAVE_HERO)
    closing(session)
    put(session, "player", X, FLOOR_Y)
    until(session, lambda: session.travel is not None, 1)
    begun_again(session)
    assert pos(session, "player") == pytest.approx(CAVE_HERO, abs=2)


def test_a_door_stuns_sora(hands) -> None:
    session = shared(sora(300), lever(), door("l"), hero=CAVE_HERO)
    closing(session)
    put(session, "sora", X, FLOOR_Y - 40)
    until(session, lambda: session.level.stunned > 0, 1)
    run(session, 2.3)
    assert session.travel is None and height(session) == 96 and pos(session, "sora")[0] < X - 200


@pytest.mark.parametrize("side", [-1, 1])
def test_the_edge_of_a_door_only_pushes(hands, side) -> None:
    session = open_prison(lever(), door("l"), hero=CAVE_HERO)
    closing(session)
    put(session, "player", X + side * (4 + HALF), FLOOR_Y)
    run(session, 1)
    assert session.travel is None and height(session) == 96
    assert side * (pos(session, "player")[0] - X) >= 12 + HALF


# ----- Scenes and scripts ----- #
def test_nothing_moves_during_a_scene(hands) -> None:
    session = open_prison(entity(1500, FLOOR_Y, "e1"), lever(delay=3), door("l"), hero=CAVE_HERO)
    run(session, 0.1)
    act(session, hands)
    run(session, 0.2)
    CinematicManager.request("evasion")
    run(session, DT)
    before = left(session, "l"), height(session)
    run(session, 1)
    assert session.cinematic.active and (left(session, "l"), height(session)) == before


def test_a_script_knows_when_a_mechanism_is_active(hands) -> None:
    script = "page:\n    condition: device_active(l)\n    commands:\n        set_variable vu True\n"
    session = open_prison(entity(1500, FLOOR_Y, "e1", "guette"), lever(), hero=CAVE_HERO, scripts={"guette": script})
    run(session, 0.2)
    assert "vu" not in memory(session, "e1")
    act(session, hands)
    run(session, 0.2)
    assert memory(session, "e1")["vu"] in (True, "True")


def test_the_nearest_one_answers(hands) -> None:
    session = open_prison(lever(HX - 30, "a"), lever(HX + 10, "b"), hero=CAVE_HERO)
    assert look(session.level) == session.level.find("b").eid


def test_showing_an_object_writes_nothing_in_the_log(hands, monkeypatch) -> None:
    session = open_prison()
    session.level.items.append(("cle", "rouge"))
    picture(session)
    said = []
    monkeypatch.setattr("game_libs.assets_registry.logger", SimpleNamespace(info=said.append, debug=said.append))
    picture(session)
    assert said == []
