# -*- coding: utf-8 -*-

"""
tests.test_limits_level
___________________________________________________________________________________________________
Description:
    « Limites », the level that takes each mechanic as far as it goes: what its posters say is true.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import game_libs
from game_libs import config, partner, teleport
from game_libs.cinematic.stage import move
from game_libs.header import ComponentTypes as C
from game_libs.level_session import LevelSession
from game_libs.rendering.reading_view import pages

from .helpers_scene import DT, HALF, TALL, listen, pos, run
from .test_perils import hands          # noqa: F401 (fixture)
from .test_pulse import press

pytestmark = pytest.mark.gpu
TILE, WIDE, HIGH, LOW = 48, 44, 22, 17      # a room, and the row of its floor


class Room:
    """A room of the level just begun, with Kael in it; everything is said in tiles of the room."""

    def __init__(self, hands, number: int, x: float = 3) -> None:
        self.hands, self.left, self.top = hands, number % 3 * WIDE, number // 3 * HIGH
        self.session = LevelSession("Limites", shared=True)
        self.session.load()
        self.session.enter()
        run(self.session, DT)
        self.level, self.serial = self.session.level, self.session.serial
        self.kael = self.level.player.eid
        self.sora = partner.find(self.level).eid
        teleport.at_once(self.level, self.kael, self.point(x, LOW))
        self.wait(0.2)

    def point(self, x: float, y: float) -> tuple[float, float]:
        return (self.left + x) * TILE + 24, (self.top + y) * TILE + 24

    def where(self, eid: int | None = None) -> tuple[float, float]:
        x, y = self.level.engine.get_component(self.kael if eid is None else eid, C.HITBOX).pos
        return (x - 24) / TILE - self.left, (y - 24) / TILE - self.top

    def wait(self, seconds: float) -> None:
        run(self.session, seconds)
        listen()

    def hold(self, seconds: float, *names: str) -> None:
        self.hands.down = set(names)
        self.wait(seconds)
        self.hands.down = set()

    def run_to(self, x: float, *names: str, seconds: float = 8) -> bool:
        """Kael goes on until he is at x, or cannot."""
        side = 1 if x > self.where()[0] else -1
        self.hands.down = {"RIGHT" if side > 0 else "LEFT", *names}
        for _ in range(round(seconds / DT)):
            if (self.where()[0] - x) * side >= 0 or not self.fine:
                break
            run(self.session, DT)
        listen()
        self.hands.down = set()
        return self.fine and (self.where()[0] - x) * side >= -0.1

    def rise(self) -> float:
        """Until he goes no higher; where that is."""
        high = LOW + 1.0
        for _ in range(round(3 / DT)):
            if self.where()[1] >= high:
                break
            high = self.where()[1]
            run(self.session, DT)
        return high

    def pulse(self, x: float, y: float) -> None:
        """Sora does it from there, at once."""
        self.level.recharge.clear()
        move(self.level, self.sora, self.point(x, y))
        press(self.session)

    def act(self) -> None:
        self.hands.tap(self.session, "ACTION")

    @property
    def fine(self) -> bool:
        """Nobody failed since the beginning."""
        return self.session.serial == self.serial and self.session.travel is None

    def around(self, kind: str) -> list[tuple[float, float]]:
        """Where the entities of a type of the room are, those that are gone left out."""
        found = [self.where(one.eid) for one in self.level.entities
                 if one.kind == kind and one.eid not in self.level.engine.absent]
        return sorted((round(x, 2), round(y, 2)) for x, y in found if 0 <= x < WIDE and 0 <= y < HIGH)

    def is_open(self, x: int) -> bool:
        door = self.level.find(f"porte_{self.top // HIGH * 3 + self.left // WIDE}_{x}").eid
        return self.level.engine.get_component(door, C.HITBOX).size[1] < 10


def fly(room: Room, *points: tuple[float, float], seconds: float = 6) -> bool:
    """The player of Sora takes her from point to point."""
    from game_libs.managers.event import KeyState
    for x, y in points:
        for _ in range(round(seconds / DT)):
            at = room.where(room.sora)
            keys = [name for name, asked in (("LEFT", x - at[0] < -0.1), ("RIGHT", x - at[0] > 0.1),
                                             ("UP", y - at[1] < -0.06), ("DOWN", y - at[1] > 0.06)) if asked]
            if not keys:
                break
            room.session.partner_keys = {name: KeyState.HELD for name in keys}
            run(room.session, DT)
            if room.level.stunned > 0:
                return False
        else:
            return False
    room.session.partner_keys = {}
    return True


# ----- From one room to another ----- #
def test_every_lever_leads_to_its_room_and_back(hands) -> None:
    room = Room(hands, 0)
    for number in range(1, 12):
        teleport.at_once(room.level, room.kael, ((5 + 3 * number) * TILE + 24, LOW * TILE + 24))
        room.wait(0.1)
        room.act()
        room.wait(0.2)
        x, y = room.where()
        assert (x // WIDE, y // HIGH) == (number % 3, number // 3)
        light = room.where(room.sora)
        assert (light[0] // WIDE, light[1] // HIGH) == (number % 3, number // 3)
        teleport.at_once(room.level, room.kael, (x // WIDE * WIDE * TILE + 96, (y // HIGH * HIGH + LOW) * TILE + 24))
        room.wait(0.1)
        room.act()
        room.wait(0.2)
        assert room.where() == pytest.approx((3, LOW), abs=0.1)
    assert room.fine and room.level.ai_errors == {} and room.session.failed == []


def test_a_failure_leads_back_to_the_first_room(hands) -> None:
    room = Room(hands, 3, x=8)
    room.hold(1, "RIGHT")
    assert not room.fine
    room.wait(2.5)
    assert room.session.serial > room.serial and pos(room.session, "player") == pytest.approx((120, 840), abs=2)


# ----- Kael ----- #
@pytest.mark.parametrize("start, edge, far, done", [(3, 7, 15, True), (15, 18, 27, False)])
def test_seven_tiles_and_not_eight(hands, start, edge, far, done) -> None:
    room = Room(hands, 1, x=start)
    room.run_to(edge + 0.35)
    assert (room.run_to(far, "JUMP", seconds=1.6) and room.where()[1] <= LOW + 0.1) is done


def test_eight_tiles_with_sora(hands) -> None:
    room = Room(hands, 1, x=15)
    room.run_to(18.3)
    room.hold(0.3, "RIGHT", "JUMP")
    x, y = room.where()
    room.hands.down = {"RIGHT"}
    room.pulse(x - 1.3, y + 1)
    room.hands.down = {"RIGHT"}
    room.run_to(27.5)
    assert room.where()[1] <= LOW + 0.1


def climb_between(room: Room, seconds: float = 8) -> float:
    """From wall to wall, as long as it lasts; how high he gets."""
    held, side, best = set(), "RIGHT", LOW
    for tick in range(round(seconds / DT)):
        state = room.level.engine.get_component(room.kael, C.STATE)
        stuck, keys = state.has_any_flags("WALL_STICKING", "WALL_SLIDING"), set()
        if (stuck or state.has_flag("ON_GROUND")) and "JUMP" not in held:
            keys.add("JUMP")
            if stuck:
                side = "LEFT" if side == "RIGHT" else "RIGHT"
        elif "JUMP" in held and state.has_flag("JUMPING"):
            keys.add("JUMP")
        room.hands.down = held = keys | {side}
        run(room.session, DT)
        best = min(best, room.where()[1])
        if tick % 20 == 0:
            listen()
    room.hands.down = set()
    return best


@pytest.mark.parametrize("left, right", [(11, 14), (14, 18), (18, 24), (24, 33)])
def test_two_walls_are_climbed(hands, left, right) -> None:
    room = Room(hands, 2, x=right - 1)
    assert climb_between(room) < 5


def test_spikes_can_all_be_crossed(hands) -> None:
    room = Room(hands, 3, x=5)
    room.run_to(7.4)
    assert room.run_to(14.2, "JUMP", seconds=2)
    room.wait(0.6)
    room.run_to(14.5)                               # a run up is needed
    room.run_to(16.4)
    room.hold(0.15, "RIGHT", "JUMP")
    room.run_to(20.2, seconds=1.5)
    room.wait(0.7)
    assert room.fine and 20.9 < room.where()[0] < 23.1
    if room.where()[0] > 21.8:
        room.run_to(21.7)
        room.wait(0.3)
    room.run_to(22.6)
    room.hold(0.3, "RIGHT", "JUMP")
    assert room.run_to(26.3, seconds=2)
    room.wait(0.7)
    assert room.fine


def test_a_small_jump_under_the_low_ceiling_and_not_a_big_one(hands) -> None:
    for held, done in ((0.1, True), (0.4, False)):
        room = Room(hands, 3, x=28)
        room.run_to(29.8)
        room.hold(held, "RIGHT", "JUMP")
        assert room.run_to(34, seconds=2) is done


def test_the_block_covers_the_spikes(hands) -> None:
    room = Room(hands, 3, x=35.5)
    room.run_to(38, seconds=9)
    block = room.around("pushable_block")[0]
    assert 38.6 < block[0] and block[1] == LOW and room.fine


# ----- The impulse ----- #
def test_nine_tiles_from_the_ground(hands) -> None:
    room = Room(hands, 4, x=34)
    room.pulse(room.where()[0], LOW + 0.2)
    room.wait(0.3)
    room.hold(1.5, "RIGHT")
    assert room.where()[0] > 35.5 and room.where()[1] == pytest.approx(8, abs=0.1)


def test_fourteen_tiles_from_the_top_of_a_jump(hands) -> None:
    room = Room(hands, 4, x=25.5 + HALF / TILE)         # against the edge of what is up there
    room.hands.down = {"JUMP"}
    high = room.rise()
    room.hands.down = set()
    room.pulse(room.where()[0], high + 1.2)
    assert room.rise() < 3
    room.hold(1.2, "LEFT")
    assert room.where()[1] == pytest.approx(3.5 - TALL / 2 / TILE, abs=0.1)


def test_what_the_impulse_breaks_and_what_stops_it(hands) -> None:
    room = Room(hands, 5)
    reach = config.PULSE_REACH / TILE
    room.pulse(12 - 0.5 - reach - 0.1, LOW)         # a step too far
    assert len(room.around("Mur_fissure")) == 3
    move(room.level, room.sora, room.point(11, LOW - 2))
    assert fly(room, (10.5, 13), (15, 13))          # through the hole
    room.pulse(14, LOW)
    assert len(room.around("Mur_fissure")) == 2
    room.pulse(18.5, LOW)
    assert room.around("Mur_fissure") == []
    room.pulse(26, LOW - 1)
    assert room.around("Caisse_fissuree") == [(37, LOW)]
    room.pulse(35, LOW)                             # the door is shut
    assert len(room.around("Caisse_fissuree")) == 1
    teleport.at_once(room.level, room.kael, room.point(33, LOW))
    room.act()
    room.wait(1)
    room.pulse(35, LOW)
    assert room.around("Caisse_fissuree") == []


# ----- Blocks, doors, plates, keys ----- #
def test_a_big_block_goes_over_a_small_hole_and_falls_in_its_own(hands) -> None:
    room = Room(hands, 6)
    for _ in range(4):
        x = room.around("Gros_bloc")[0][0]
        room.pulse(x - 2, LOW)
        room.wait(1.5)
    assert room.around("Gros_bloc")[0] == (26.5, LOW + 1.5)


def test_a_pile_holds(hands) -> None:
    room = Room(hands, 6)
    before = room.around("pushable_block")
    room.wait(3)
    assert room.around("pushable_block") == before and (38, 14) in before and (31, 15) in before


def test_the_time_to_reach_the_door(hands) -> None:
    room = Room(hands, 7, x=8)
    room.act()
    assert room.run_to(16.2, seconds=3) and room.fine


def test_a_moment_late_is_too_late(hands) -> None:
    room = Room(hands, 7, x=8)
    room.act()
    room.wait(1)
    assert not room.run_to(16.2, seconds=3)


def test_a_block_holds_the_door_open(hands) -> None:
    room = Room(hands, 7, x=18)
    room.act()
    room.wait(0.7)
    room.run_to(22, seconds=9)
    assert room.around("pushable_block")[0][0] == pytest.approx(23, abs=0.6)
    room.run_to(18)
    room.act()
    room.wait(1.5)
    door = room.level.engine.get_component(room.level.find("porte_7_23").eid, C.HITBOX)
    assert 40 <= door.size[1] <= 50


def test_two_levers_in_time(hands) -> None:
    room = Room(hands, 7, x=27)
    room.act()
    room.run_to(35)
    room.act()
    assert room.run_to(39.2, seconds=3) and room.fine


def test_each_key_opens_one_door(hands) -> None:
    room = Room(hands, 8)
    room.run_to(15.9)
    assert sorted(look for _, look in room.level.items) == ["bleu", "rouge", "rouge"]
    room.act()
    room.wait(0.7)
    room.run_to(20.9)
    room.act()
    room.wait(0.7)
    assert room.run_to(28, seconds=4) and room.level.items == [("cle", "bleu")]
    room.wait(0.5)
    teleport.at_once(room.level, room.kael, room.point(28, LOW))
    room.pulse(28, LOW + 0.2)
    room.wait(2)
    assert ("cle", "vert") in room.level.items
    for near, after in ((31.9, 34), (36.9, 39.5)):
        room.run_to(near)
        room.act()
        room.wait(0.7)
        assert room.run_to(after, seconds=3)
    assert room.level.items == []


def test_the_plates(hands) -> None:
    room = Room(hands, 9)
    room.pulse(9, LOW)
    room.wait(2)
    assert room.is_open(17)
    room.pulse(20, LOW)
    room.wait(2)
    assert room.is_open(29)
    teleport.at_once(room.level, room.kael, room.point(33, LOW))
    room.wait(1)
    assert room.is_open(39)
    teleport.at_once(room.level, room.kael, room.point(35, LOW))
    room.wait(1)
    assert not room.is_open(39)
    room.act()
    room.wait(1)
    assert room.is_open(39)


# ----- Dangers, crowd, reading ----- #
def test_the_passage_of_sora(hands) -> None:
    room = Room(hands, 10)
    move(room.level, room.sora, room.point(7, 6))
    assert fly(room, (7.5, 5.76), (31, 5.76))
    x = room.where(room.sora)[0]
    move(room.level, room.sora, room.point(10, 6.2))
    assert not fly(room, (31, 6.2)) and x > 30


def test_the_big_block_falls_on_who_is_under(hands) -> None:
    room = Room(hands, 10, x=15.5)
    room.pulse(12, 11.5)
    room.wait(1.5)
    assert not room.fine


def test_only_sora_goes_through_the_last_door(hands) -> None:
    room = Room(hands, 10, x=34)
    room.wait(1)
    assert room.is_open(38)
    assert fly(room, (35.5, LOW - 0.3), (41, LOW - 0.3))
    assert not room.run_to(40, seconds=2) or not room.fine


def test_the_long_text_to_its_end(hands) -> None:
    room = Room(hands, 11, x=5)
    room.act()
    count = len(pages(room.level.reading.text))
    assert count > 6
    for _ in range(count):
        assert room.level.reading is not None
        room.act()
    assert room.level.reading is None


def test_the_crowd_stays_where_it_is(hands) -> None:
    room = Room(hands, 11)
    blocks = room.around("pushable_block")
    room.wait(2)
    assert room.around("pushable_block") == blocks and len(blocks) == 30
    room.pulse(23, LOW - 1)
    room.wait(2)
    assert room.fine and len(room.around("Caisse_fissuree")) < 32
