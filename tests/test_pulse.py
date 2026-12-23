# -*- coding: utf-8 -*-

"""
tests.test_pulse
___________________________________________________________________________________________________
Description:
    The impulse of Sora: its reach, its recharge, what it does to the hero, to the blocks and to
    what is cracked; and what a heavy block does to those in its way.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import game_libs
from game_libs import config, partner, pulse
from game_libs.cinematic.stage import move
from game_libs.geometry import Vector2
from game_libs.header import ComponentTypes as C
from game_libs.level_session import LevelSession
from game_libs.managers.cinematic import CinematicManager
from game_libs.managers.display import DisplayManager as D
from game_libs.managers.event import EventManager, KeyState
from game_libs.rendering.level_renderer import LevelRenderer

from .helpers_scene import CAVE_HERO, DT, FLOOR_Y, entity, listen, open_prison, pos, run, until
from .test_perils import begun_again, hands, shared, sora, spikes, thing        # noqa: F401 (hands: fixture)

pytestmark = pytest.mark.gpu
FLOOR = 19 * 48 + 24        # of « Mecaniques »
X = 1200                    # where things happen, far from the hero


def press(session) -> None:
    """The player of Sora presses the key of the impulse for one tick."""
    session.partner_keys = {"PULSE": KeyState.PRESSED}
    run(session, DT)
    session.partner_keys = {}


def named(kind: str, x: float, y: float = FLOOR_Y, id: str = "it", **more) -> dict:
    return {**thing(kind, x, y, **more), "id": id}


def big(x: float, y: float = FLOOR_Y - 24, id: str = "it") -> dict:
    return named("Gros_bloc", x, y, id)


def there(session, id: str = "it") -> bool:
    return session.level.find(id).eid not in session.engine.absent


def climb(session, seconds: float = 2) -> float:
    """How high the hero gets."""
    first = best = pos(session, "player")[1]
    for _ in range(round(seconds / DT)):
        run(session, DT)
        best = min(best, pos(session, "player")[1])
    return first - best


# ----- The key and the recharge ----- #
def test_it_has_to_recharge(hands) -> None:
    session = shared(sora(X), hero=CAVE_HERO)
    press(session)
    assert session.level.ring is not None and session.level.recharge["pulse"] == pytest.approx(config.PULSE_RECHARGE, abs=2 * DT)
    run(session, 1)
    assert session.level.ring is None
    press(session)
    assert session.level.ring is None               # not ready
    run(session, config.PULSE_RECHARGE - 0.9)
    press(session)
    assert session.level.ring is not None


def test_holding_the_key_does_it_once(hands) -> None:
    session = shared(sora(X), hero=CAVE_HERO)
    press(session)
    session.partner_keys = {"PULSE": KeyState.HELD}
    run(session, 9)
    assert session.level.ring is None and session.level.recharge["pulse"] == 0


def test_space_does_it_when_playing_alone(hands) -> None:
    session = open_prison(sora(X), hero=CAVE_HERO)
    hands.tap(session, "SPACE")
    assert session.level.ring is None               # Kael has jumped
    session.swap()
    run(session, 1)
    y = pos(session, "player")[1]
    hands.tap(session, "SPACE")
    assert session.level.ring is not None and pos(session, "player")[1] == y


def test_a_key_held_when_changing_is_not_a_press(hands) -> None:
    session = open_prison(sora(X), hero=CAVE_HERO)
    hands.down = {"SPACE"}                      # Kael jumps
    run(session, 0.2)
    session.swap()
    run(session, 0.5)
    assert session.level.ring is None
    hands.down = set()
    run(session, DT)
    hands.tap(session, "SPACE")
    assert session.level.ring is not None
    session.leave()
    assert "NEXT" in EventManager._keys         # those of the menus


def test_the_recharge_waits_during_a_scene(hands) -> None:
    session = shared(sora(X), entity(1500, FLOOR_Y, "e1"), hero=CAVE_HERO)
    press(session)
    CinematicManager.request("evasion")
    run(session, DT)
    left = session.level.recharge["pulse"]
    session.partner_keys = {"PULSE": KeyState.PRESSED}
    run(session, 1)
    assert session.cinematic.active and session.level.recharge["pulse"] == left


def test_nothing_while_stunned(hands) -> None:
    session = shared(sora(X, FLOOR_Y), spikes(X), hero=CAVE_HERO)
    run(session, 0.2)
    press(session)
    assert session.level.stunned > 0 and session.level.ring is None


def test_starting_again_makes_it_ready(hands) -> None:
    session = shared(sora(X), hero=CAVE_HERO)
    press(session)
    session.restart()
    begun_again(session)
    assert pulse.ready(session.level)


# ----- What is seen ----- #
def picture(session):
    D.tick()
    D.begin_frame()
    session.render(D.gfx)
    D.gfx.end()
    return D.renderer.end_frame(capture=True)[..., :3].astype(int)


def test_the_wave_bends_the_picture_then_leaves_it(hands, monkeypatch) -> None:
    monkeypatch.setattr("game_libs.rendering.scenery.perf_counter", lambda: 0.5)      # the light of Sora breathes
    session = shared(sora(X, FLOOR_Y - 40), hero=CAVE_HERO)
    session.level.camera.pos = Vector2(X, FLOOR_Y - 200)
    run(session, DT)
    before = picture(session)
    session.level.ring = (X, FLOOR_Y - 40, 0.15)
    changed = abs(picture(session) - before).max(axis=2) > 3
    session.level.ring = None
    assert (picture(session) == before).all()
    assert changed.any() and changed.mean() < 0.12              # around the wave only


def test_the_key_is_shown_beside_the_icon(hands, monkeypatch) -> None:
    session, asked = open_prison(sora(X), hero=CAVE_HERO), []
    monkeypatch.setattr(EventManager, "label_of", lambda action: asked.append(action) or "F")
    picture(session)
    assert asked == []                          # Kael has no ability
    session.swap()
    run(session, DT)
    picture(session)
    assert asked == ["PULSE"]


# ----- Reach ----- #
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("more, reached", [(-28, True), (-3, True), (3, False)])
def test_as_far_as_it_goes(hands, side, more, reached) -> None:
    far = config.PULSE_REACH + 24 + more            # 24: half of the crate
    session = shared(sora(X, FLOOR_Y), named("Caisse_fissuree", X + side * far), hero=CAVE_HERO)
    press(session)
    assert there(session) is not reached


def test_a_wall_stops_it(hands) -> None:
    session = shared(sora(X, FLOOR_Y), named("Caisse_fissuree", X + 96), hero=CAVE_HERO)
    for row in session.level.tilemap.grid[-8:-2]:
        row[X // 48 + 1] = 0
    press(session)
    assert there(session) and session.level.ring is not None


# ----- The hero ----- #
def test_from_below_the_hero_goes_twice_as_high_as_a_jump(hands) -> None:
    session = shared(sora(X, FLOOR_Y - 60), hero=(X, FLOOR_Y - 150))
    press(session)
    assert 370 < climb(session) < 520


@pytest.mark.parametrize("side", [-1, 1])
def test_the_hero_goes_away_from_sora(hands, side) -> None:
    session = shared(sora(X - side * 70, FLOOR_Y - 40), hero=(X, FLOOR_Y - 90))
    press(session)
    run(session, 2)
    assert side * (pos(session, "player")[0] - X) > 200


def test_a_ceiling_stops_the_hero(hands) -> None:
    session = shared(sora(X, FLOOR_Y - 60), hero=(X, FLOOR_Y - 150))
    for x in range(X // 48 - 5, X // 48 + 6):
        session.level.tilemap.grid[-9][x] = 0
    press(session)
    assert climb(session) < 100 and pos(session, "player")[1] == FLOOR_Y


def test_a_wall_along_the_way_does_not_hold_the_hero(hands) -> None:
    session = shared(sora(X, FLOOR_Y - 60), hero=(X, FLOOR_Y - 150))
    wall_at(session, X + 48)
    hands.down = {"RIGHT"}
    press(session)
    assert climb(session) > 350


def test_the_hero_does_not_go_through_what_is_cracked(hands) -> None:
    session = shared(sora(X - 60, FLOOR_Y), named("Mur_fissure", X + 260, FLOOR_Y - 24), hero=(X, FLOOR_Y))
    press(session)
    run(session, 1.5)
    assert X + 50 < pos(session, "player")[0] <= X + 260 - 48


def test_the_hero_still_plays_after_it(hands) -> None:
    session = shared(sora(X, FLOOR_Y - 60), hero=(X, FLOOR_Y - 150))
    press(session)
    hands.down = {"RIGHT"}
    run(session, 2.5)
    assert pos(session, "player")[0] > X + 150 and session.level.launched == {}


# ----- Blocks ----- #
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("make, far", [(lambda x: named("pushable_block", x), 192), (big, 96)])
def test_a_block_slides(hands, make, far, side) -> None:
    session = shared(sora(X - side * 80, FLOOR_Y), make(X), hero=CAVE_HERO)
    run(session, DT)
    press(session)
    run(session, 2)
    assert pos(session, "it")[0] - X == pytest.approx(side * far, abs=2)


def test_a_wall_stops_a_block_for_good(hands) -> None:
    session = shared(sora(X - 80, FLOOR_Y), named("pushable_block", X), hero=CAVE_HERO)
    for row in session.level.tilemap.grid:
        row[X // 48 + 2] = 0
    run(session, DT)                            # it touches the floor
    press(session)
    run(session, 2)
    assert pos(session, "it")[0] == (X // 48 + 2) * 48 - 24


@pytest.mark.parametrize("make, wide", [(lambda x: named("pushable_block", x), 1), (big, 2), (big, 4)])
def test_a_block_falls_in_a_hole(hands, make, wide) -> None:
    first = X // 48 + (2 if wide == 1 else 1)
    session = shared(sora(X - 80, FLOOR_Y), make(X), hero=CAVE_HERO)
    for x in range(first, first + wide):
        session.level.tilemap.grid[-2][x] = -1
    run(session, DT)
    press(session)
    run(session, 2)
    size = session.engine.get_component(session.level.find("it").eid, C.HITBOX).rect
    assert size.left == first * 48 and size.bottom == FLOOR_Y + 24 + 48


def test_the_hero_pushes_a_block_but_not_a_big_one(hands) -> None:
    session = shared(sora(X + 400), named("pushable_block", 800), big(1100, id="gros"), hero=CAVE_HERO)
    hands.down = {"RIGHT"}
    run(session, 3)
    assert pos(session, "it")[0] > 810 and pos(session, "gros")[0] == 1100


def test_two_blocks_side_by_side_stay_there(hands) -> None:
    session = shared(sora(300), named("pushable_block", X), named("pushable_block", X + 48, id="b"), hero=CAVE_HERO)
    run(session, 2)
    assert (pos(session, "it")[0], pos(session, "b")[0]) == (X, X + 48)


def test_the_hero_stands_on_a_big_block(hands) -> None:
    session = shared(sora(300), big(X), hero=(X, FLOOR_Y - 160))
    run(session, 1.5)
    assert pos(session, "player")[1] == pytest.approx(FLOOR_Y - 96, abs=2) and session.travel is None


# ----- What is cracked ----- #
def test_what_is_cracked_stops_both(hands) -> None:
    session = shared(sora(700, FLOOR_Y), named("Mur_fissure", 900, FLOOR_Y - 24), hero=CAVE_HERO)
    hands.down, session.partner_keys = {"RIGHT"}, {"RIGHT": KeyState.HELD}
    run(session, 3)
    assert pos(session, "player")[0] <= 853 and pos(session, "sora")[0] <= 865
    press(session)
    assert not there(session)
    session.partner_keys = {"RIGHT": KeyState.HELD}
    run(session, 1)
    assert pos(session, "sora")[0] > 950


def test_it_is_whole_again_after_a_failure(hands) -> None:
    session = shared(sora(X, FLOOR_Y), named("Caisse_fissuree", X + 96), hero=CAVE_HERO)
    run(session, DT)
    press(session)
    session._fail()
    begun_again(session)
    assert there(session)


# ----- Crushed ----- #
def wall_at(session, x: int) -> None:
    for row in session.level.tilemap.grid:
        row[x // 48] = 0


def test_a_big_block_pushes_then_crushes_against_a_wall(hands) -> None:
    session = shared(sora(X - 130, FLOOR_Y - 60), big(X), hero=(X + 74, FLOOR_Y))
    run(session, DT)
    press(session)
    run(session, 1.5)
    assert session.travel is None and pos(session, "player")[0] >= X + 96 + 72       # only pushed
    session = shared(sora(X - 130, FLOOR_Y - 60), big(X), hero=(X + 74, FLOOR_Y))
    wall_at(session, X + 144)
    run(session, DT)
    press(session)
    until(session, lambda: session.travel is not None, 2)
    begun_again(session)


def test_a_big_block_falling_crushes(hands) -> None:
    session = shared(sora(300), big(X, FLOOR_Y - 500), hero=(X, FLOOR_Y))
    until(session, lambda: session.travel is not None, 3)


def test_a_block_falling_does_not(hands) -> None:
    session = shared(sora(300), named("pushable_block", X, FLOOR_Y - 400), hero=(X, FLOOR_Y))
    run(session, 2)
    assert session.travel is None and pos(session, "it")[1] == pytest.approx(FLOOR_Y - 48, abs=2)


def test_sora_is_stunned_under_a_big_block(hands) -> None:
    session = shared(sora(X, FLOOR_Y + 12), big(X, FLOOR_Y - 400), hero=CAVE_HERO)
    until(session, lambda: session.level.stunned > 0, 3)
    run(session, 2.2)
    assert session.travel is None and abs(pos(session, "sora")[0] - CAVE_HERO[0]) < 100


def test_sora_inside_a_big_block_is_not_hurt(hands) -> None:
    session = shared(sora(X - 20, FLOOR_Y), big(X), hero=CAVE_HERO)
    run(session, DT)
    press(session)
    run(session, 1)
    assert session.level.stunned <= 0 and pos(session, "it")[0] == pytest.approx(X + 96, abs=2)


# ----- The level to try them ----- #
def trial(hands, helped: bool) -> LevelSession:
    """« Mecaniques » played by Kael, who runs to the right and jumps where it is needed; Sora helps, or not."""
    session = LevelSession("Mecaniques", shared=True)
    session.load()
    session.enter()
    run(session, DT)
    level, begun, done = session.level, session.serial, set()
    light = partner.find(level).eid
    block, second = (one.eid for one in level.entities if one.kind == "Gros_bloc")

    def help_at(name: str, x: float, y: float) -> None:
        if helped and name not in done:
            done.add(name)
            level.recharge.clear()              # the time it takes is not what is tried
            move(level, light, (x, y))
            press(session)

    help_at("wall", 45 * 48, FLOOR)
    help_at("block", 95 * 48 - 30, FLOOR - 24)
    for _ in range(int(75 / DT)):
        x, y = pos(session, "player")
        top = session.engine.get_component(block, C.HITBOX).rect
        edges = [12, 20, 98 if top.left > 98 * 48 or not helped else 100, 195,
                 session.engine.get_component(second, C.HITBOX).rect.left / 48]
        near, acted = level.action.near, "ACTION" in hands.down
        if level.reading is not None:           # to the last page, then on his way
            done.add(level.reading.eid)
            hands.down = set() if acted else {"ACTION"}
            run(session, DT)
            continue
        rising = "JUMP" in hands.down and session.engine.get_component(level.player.eid, C.STATE).has_flag("JUMPING")
        hands.down = {"RIGHT", "JUMP"} if rising or any(0 < edge * 48 - x < 40 for edge in edges) else {"RIGHT"}
        if x > 63 * 48 and x < 64 * 48 and "ledge" not in done:
            hands.down |= {"JUMP"}
            if y < FLOOR - 100:
                help_at("ledge", x - 20, y + 70)
        if x > 126 * 48:
            help_at("crate", 130 * 48, FLOOR)
        if x > 172 * 48:
            help_at("plate", 176 * 48 - 30, FLOOR - 24)
        if near is not None and not acted:
            if near not in session.engine.switched and near not in done:
                hands.down |= {"ACTION"}
        run(session, DT)
        listen()
        if session.finished or session.serial != begun:
            break
    return session


def test_the_trial_level_can_be_finished_by_two(hands) -> None:
    session = trial(hands, helped=True)
    assert session.finished and session.failed == []
    assert [title for title, _ in session.level.found] == ["Lettre froissee"]
    assert [one[1] for one in session.notebook.notes] == ["Lettre froissee"]


def test_what_is_up_there_needs_sora(hands) -> None:
    session = LevelSession("Mecaniques", shared=True)
    session.load()
    session.enter()
    run(session, DT)
    level, light = session.level, partner.find(session.level).eid
    move(level, level.player.eid, (225 * 48 + 24, FLOOR))
    run(session, 0.5)
    hands.down = {"JUMP"}
    run(session, 1.5)
    hands.down = set()
    run(session, 1)
    assert level.found == []
    move(level, light, (225 * 48 + 24, FLOOR + 10))
    press(session)
    run(session, 1.5)
    assert [title for title, _ in level.found] == ["Medaillon terni"]


def test_a_door_of_the_trial_level_needs_both(hands) -> None:
    session = LevelSession("Mecaniques", shared=True)
    session.load()
    session.enter()
    run(session, DT)
    level = session.level
    door = next(one.eid for one in level.entities if one.overrides.get("AI", {}).get("args", {}).get("mecanismes") == "levier_b plaque")
    session.engine.switched.add(level.find("levier_b").eid)
    move(level, level.player.eid, (179 * 48 + 24, FLOOR))
    run(session, 1)
    assert session.engine.get_component(door, C.HITBOX).rect.h < 10
    hands.down = {"RIGHT"}                      # Kael alone does not get there in time
    run(session, 3)
    assert 184 * 48 < pos(session, "player")[0] < 186 * 48


def test_the_trial_level_cannot_be_finished_without_sora(hands) -> None:
    session = trial(hands, helped=False)
    assert not session.finished and pos(session, "player")[0] < 48 * 48
