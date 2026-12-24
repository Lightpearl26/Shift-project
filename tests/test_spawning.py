# -*- coding: utf-8 -*-

"""
tests.test_spawning
___________________________________________________________________________________________________
Description:
    The entities that scripts make: put at a place or launched, seen on both screens, then forgotten.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from copy import deepcopy

# import external modules
import pytest

# import game_libs
from game_libs import devices, spawning
from game_libs.assets_registry import AssetsRegistry
from game_libs.cinematic.stage import move
from game_libs.ecs_core.engine import Engine
from game_libs.header import ComponentTypes as C
from game_libs.net.protocol import ProtocolError
from game_libs.net.state import apply, capture

from .helpers_scene import DT, FLOOR_Y, entity, memory, open_prison, run, until
from .test_entity_image import go, steps
from .test_net_play import sora as other_sora, world        # noqa: F401 (world: fixture)
from .test_perils import begun_again, hands         # noqa: F401 (hands: fixture)
from .test_signals import when

pytestmark = pytest.mark.gpu
GONE = when("blocked()", "vanish") + when("True", "idle")
PARTS = ["Hitbox", "Velocity", "NextPosition", "XDirection", "State", "Properties", "MapCollision", "EntityCollision", "AI"]


@pytest.fixture(autouse=True)
def shot():
    """The type « Tir »: solid, dangerous, it floats, and is gone when something stops it."""
    AssetsRegistry.set_memory("ai_script", "tir", GONE)
    AssetsRegistry.set_memory("blueprint", "Tir", {
        "label": "Tir", "sprite": "cle", "components": [*PARTS, "Danger"],
        "overrides": {"Hitbox": {"width": 24, "height": 24}, "Properties": {"flags": 2},
                      "AI": {"name": "AIPageLogic", "script": "tir", "args": {}}}})


def once(*pages: str) -> str:
    """steps(), each done only once; the first one does nothing."""
    return steps("idle", *(f"{page}; wait 100" for page in pages))


def opened(*pages: str, x: float = 900, y: float = FLOOR_Y, kind: str = "Levier", others=(), **options):
    session = open_prison(entity(x, y, "e1", "does", kind), *others, scripts={"does": once(*pages)}, **options)
    go(session, 0)
    return session


def born(session) -> list:
    return [one for one in session.level.entities if one.made]


def body(session, one):
    return session.engine.get_component(one.eid, C.HITBOX)


def test_made_at_a_place_and_near_it_when_taken(hands) -> None:
    session = opened("create Caisse_fissuree 1200 " + str(FLOOR_Y), "create Caisse_fissuree 1200 " + str(FLOOR_Y))
    go(session, 1)
    first, = born(session)
    assert tuple(body(session, first).pos) == (1200, FLOOR_Y) and first.kind == "Caisse_fissuree" and first.made > 0
    go(session, 2)
    second = born(session)[1]
    assert not body(session, second).rect.colliderect(body(session, first).rect)
    assert (body(session, second).pos - body(session, first).pos).length() < 100


def test_something_solid_is_not_made_in_kael(hands) -> None:
    session = opened("create_here Caisse_fissuree", "create_here Cle")
    move(session.level, session.level.player.eid, (900, FLOOR_Y))
    go(session, 1)
    crate, = born(session)
    assert not body(session, crate).rect.colliderect(session.engine.get_component(session.level.player.eid, C.HITBOX).rect)
    move(session.level, session.level.player.eid, (600, FLOOR_Y))
    go(session, 2)
    assert tuple(body(session, born(session)[1]).pos) == (900, FLOOR_Y)


@pytest.mark.parametrize("way, side", [("left", (-1, 0)), ("right", (1, 0)), ("up", (0, -1)), ("down", (0, 1)), ("ahead", (1, 0))])
def test_launched_each_way(hands, way, side) -> None:
    session = opened(f"launch Tir {way} 240", y=500)
    before = body(session, session.level.find("e1")).pos
    go(session, 1, DT)
    one, = born(session)
    start = body(session, one).pos
    assert abs((start - before).length() - (24 + 12 + spawning.GAP)) < 1
    run(session, 0.5)
    moved = body(session, one).pos - start
    assert (moved.x, moved.y) == pytest.approx((side[0] * 120, side[1] * 120), abs=5)
    assert tuple(session.engine.get_component(one.eid, C.VELOCITY).value) == pytest.approx((side[0] * 240, side[1] * 240))


def test_launched_at_the_player_it_hurts(hands) -> None:
    session = opened("launch Tir player 300", y=FLOOR_Y - 200, hero=(700, FLOOR_Y))
    go(session, 1, DT)
    one, = born(session)
    speed = session.engine.get_component(one.eid, C.VELOCITY).value
    way = session.level.player.pos - body(session, one).pos
    assert speed.length() == pytest.approx(300)
    assert (speed.x * way.x + speed.y * way.y) / (300 * way.length()) > 0.999
    until(session, lambda: session.travel is not None, 5)


def test_a_block_falls_again(hands) -> None:
    session = opened("launch pushable_block right 300", y=500)
    go(session, 1, DT)
    one, = born(session)
    run(session, 2)
    assert body(session, one).pos.y > 500 + 100 and body(session, one).pos.x > 960
    assert not session.engine.get_component(one.eid, C.VELOCITY).x


def test_against_a_wall_nothing_is_made(hands) -> None:
    session = opened("launch Tir down 300", "launch Tir right 300", others=[entity(948, FLOOR_Y, "c", kind="Caisse_fissuree")])
    go(session, 1)
    assert born(session) == []
    go(session, 2)
    assert born(session) == [] and session.level.ai_errors == {}


def test_kael_against_the_launcher_is_hurt(hands) -> None:
    session = opened("launch Tir right 300")
    move(session.level, session.level.player.eid, (945, FLOOR_Y))
    go(session, 1, 2 * DT)
    assert session.travel is not None


def test_what_cannot_be_made_stops_the_script(hands) -> None:
    for line in ("create_here player", "create_here Acolyte", "launch Cle left 300", "create_here Inconnu"):
        session = opened(line)
        go(session, 1)
        assert born(session) == [] and session.level.ai_errors, line


def test_no_more_than_32(hands) -> None:
    session = opened("create_here Cle; jump_to 0")
    go(session, 1, 4)
    assert len(born(session)) == spawning.MOST == 32
    spawning.forget(session.level, born(session)[0])
    run(session, 0.3)
    assert len(born(session)) == 32


def test_gone_once_vanished_or_out_of_the_map(hands) -> None:
    session = opened("launch Tir left 700", "create_here Tir", y=500)
    go(session, 1)
    run(session, 3)
    level = session.level
    assert len(level.entities) == level.loaded
    go(session, 2)
    one, = born(session)
    session.engine.get_component(one.eid, C.VELOCITY).value *= 0
    move(level, one.eid, (level.tilemap.width * 48 + 100, 500))
    run(session, 2 * DT)
    assert len(level.entities) == level.loaded and one.eid not in session.engine._components
    engine = session.engine
    assert not any(one.eid in kept for kept in (engine.absent, engine.vanished, level.signals.heard, level.ai_errors, engine.labels))


def test_one_that_vanishes_finishes_what_it_does(hands) -> None:
    AssetsRegistry.set_memory("ai_script", "tir", when("variable(vu==True)", "idle")
                              + when("True", "vanish", "wait 0.5", "reappear", "set_variable vu True"))
    session = opened("create_here Tir", y=500)
    go(session, 1, 0.3)
    one, = born(session)
    assert one.eid in session.engine.absent
    run(session, 0.5)
    assert born(session) == [one] and one.eid not in session.engine.absent


def test_making_one_does_not_disturb_the_others(hands) -> None:
    counts = when("True", "set_variable c 1", "set_variable c 2", "set_variable c 3")
    session = open_prison(entity(900, FLOOR_Y, "e1", "does", "Levier"), entity(1000, FLOOR_Y, "e2", "counts", "Levier"),
                          scripts={"does": once("create_here Cle"), "counts": counts})
    go(session, 0)
    memory(session, "e1")["n"] = 1
    seen = []
    for _ in range(12):
        run(session, DT)
        seen.append(memory(session, "e2")["c"])
    assert len(born(session)) == 1
    assert max(len(list(group)) for group in _runs(seen)) <= 2      # one more tick when the situation begins again


def _runs(values: list) -> list[list]:
    found: list[list] = []
    for value in values:
        if found and found[-1][0] == value:
            found[-1].append(value)
        else:
            found.append([value])
    return found


def test_what_floats_does_not_weigh_on_a_plate(hands) -> None:
    session = opened("create_here pushable_block", y=FLOOR_Y)
    go(session, 1, 0.5)
    one, = born(session)
    lever = session.level.find("e1").eid
    assert devices.weighed(session.level, lever)
    session.engine.get_component(one.eid, C.PROPERTIES).flags = 2
    assert not devices.weighed(session.level, lever)


def test_blocked_on_its_side_but_not_by_the_ground(hands) -> None:
    script = when("blocked()", "set_variable arrete True") + when("True", "set_variable arrete False")
    session = open_prison(entity(900, FLOOR_Y, "e1", "does", "TestAI"), scripts={"does": script})
    run(session, 0.3)
    assert memory(session, "e1")["arrete"] is False
    session.level.player.engine.get_component(session.level.find("e1").eid, C.PROPERTIES).flags = 2
    run(session, 0.1)
    assert memory(session, "e1")["arrete"] is True


def test_a_text_being_read_waits_to_be_closed(hands) -> None:
    session = opened("create_here Cle")
    go(session, 1)
    one, = born(session)
    session.engine.absent.add(one.eid)
    session.level.gazing = type("Text", (), {"eid": one.eid})()
    spawning.tick(session.level)
    assert born(session) == [one]
    session.level.gazing = None
    spawning.tick(session.level)
    assert born(session) == []


def test_starting_again_forgets_them(hands) -> None:
    session = opened("create_here Cle")
    go(session, 1)
    assert born(session)
    session._fail()
    begun_again(session)
    assert len(session.level.entities) == session.level.loaded and session.level.births == []


def test_images_of_what_may_be_made_are_ready(hands) -> None:
    AssetsRegistry.set_memory("ai_script", "tir", when("True", "show_image numero", "create_here Tir", "create_here Gros_bloc"))
    AssetsRegistry._spritesheets.pop("gros_bloc", None)
    AssetsRegistry._spritesheets.pop("numero", None)
    opened("launch Tir left 300")
    assert {"gros_bloc", "numero", "cle"} <= AssetsRegistry._spritesheets.keys()


# ----- With two players ----- #
def test_sora_joins_after_births_and_deaths(world) -> None:         # noqa: F811
    does = {"does": once("create_here Cle", "launch Tir left 200", "create_here Numero")}
    duo = world(entity(900, 500, "e1", "does", "Levier"), other_sora(), joined=False, scripts=does)
    host = duo.host
    go(host, 0)
    go(host, 1)
    go(host, 2)
    spawning.forget(host.level, born(host)[0])
    go(host, 3)
    duo.join()
    duo.together(0.5)

    def cast(session) -> list:
        return [(one.kind, one.made) for one in session.level.entities[session.level.loaded:]]

    duo.settle()
    assert cast(host) == cast(duo.guest) and "Numero" in [kind for kind, _ in cast(host)] and duo.same()
    kept = {one.made: one.eid for one in duo.guest.level.entities if one.made}
    go_on = born(host)[-1]
    spawning.forget(host.level, born(host)[0])
    memory(host, "e1")["n"] = 1
    duo.together(0.3)
    duo.settle()
    assert cast(host) == cast(duo.guest) and duo.same()
    assert next(one.eid for one in duo.guest.level.entities if one.made == go_on.made) == kept[go_on.made]


def test_what_the_network_says_is_checked(hands) -> None:
    session = opened("create_here Cle")
    go(session, 1)
    picture = capture(session)
    other = AssetsRegistry.load_level("Prison", Engine(), nav=False)
    apply(other, deepcopy(picture))
    assert [one.kind for one in other.entities[other.loaded:]] == ["Cle"]
    line = picture["entities"][-1]
    for made in ([[i + 1, "Cle"] for i in range(34)], [[1, "player"]], [[1, "Acolyte"]], [[1, "Inconnu"]], [[1, "../x"]],
                 [[1, "Cle"], [1, "Cle"]], [[0, "Cle"]], [[-1, "Cle"]], [["1", "Cle"]], ["Cle"], [[1]], 3, None):
        wrong = deepcopy(picture)
        wrong["made"] = made
        wrong["entities"] = [*picture["entities"][:-1], *([line] * len(made) if isinstance(made, list) else [])]
        with pytest.raises(ProtocolError):
            apply(other, wrong)


# ----- What moves meets who moves ----- #
@pytest.mark.parametrize("speed", [100, 300, 500, 700])
@pytest.mark.parametrize("keys", [set(), {"RIGHT"}, {"LEFT"}])
def test_a_shot_that_meets_kael_hurts_him(hands, speed, keys) -> None:
    """Still, fleeing or coming: the shot never disappears on Kael, nor goes through him."""
    AssetsRegistry.set_memory("ai_script", "tir", when("True", "idle"))
    for start in range(0, 48, 12):
        session = opened(f"launch Tir right {speed}")
        hero = session.level.player.eid
        move(session.level, hero, (1100 + start, FLOOR_Y))
        hands.down = keys
        run(session, 0.3)                               # at its own pace
        go(session, 1, DT)
        one, = born(session)
        for _ in range(60):
            if session.travel is not None:
                break
            assert body(session, one).pos.x < session.engine.get_component(hero, C.HITBOX).pos.x, (speed, keys, start)
            assert session.engine.get_component(one.eid, C.VELOCITY).x == speed, (speed, keys, start)
            run(session, DT)
        hands.down = set()
        assert session.travel is not None or keys == {"RIGHT"} and speed <= 500


@pytest.mark.parametrize("keys", [{"RIGHT"}, {"LEFT"}])
def test_a_shot_from_above_hurts_kael_who_walks(hands, keys) -> None:
    AssetsRegistry.set_memory("ai_script", "tir", when("True", "idle"))
    hits = 0
    for start in range(-160, 164, 12):
        session = opened("launch Tir down 300", y=FLOOR_Y - 200)
        hero = session.level.player.eid
        move(session.level, hero, (900 + start, FLOOR_Y))
        hands.down = keys
        go(session, 1, DT)
        one, = born(session)
        for _ in range(12):
            if session.travel is not None:
                hits += 1
                break
            touched = [eid for eid, _ in session.engine.get_component(one.eid, C.ENTITYCOLLISION).collided_entities]
            assert hero not in touched, start           # it did, and he is not hurt
            run(session, DT)
        hands.down = set()
    assert hits


def test_the_fastest_shot_goes_through_nothing(hands) -> None:
    AssetsRegistry.set_memory("ai_script", "tir", when("True", "idle"))
    for x in range(1000, 1048, 8):
        session = opened("launch Tir right 9999", others=[entity(x, FLOOR_Y, "c", kind="Caisse_fissuree")])
        move(session.level, session.level.player.eid, (x + 24 + 16, FLOOR_Y))      # sheltered
        go(session, 1, DT)
        one, = born(session)
        run(session, 1)
        assert body(session, one).pos.x < x and session.travel is None and session.serial == 1, x


def test_sora_who_flies_is_stunned_by_a_fast_shot(hands) -> None:
    for x in range(1100, 1148, 8):
        session = opened("launch Tir right 700", others=[entity(x, FLOOR_Y, "sora", kind="Acolyte")])
        go(session, 1, DT)
        until(session, lambda: session.level.stunned > 0, 2)
