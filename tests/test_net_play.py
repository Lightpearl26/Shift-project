# -*- coding: utf-8 -*-

"""
tests.test_net_play
___________________________________________________________________________________________________
Description:
    Two games linked on this computer: that of Kael, and the screen of Sora, which has to tell the
    same story whatever happens.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from time import monotonic, sleep

# import external modules
import pyaudiogame as pa
import pytest

# import game_libs
from game_libs import config, devices, partner
from game_libs.assets_registry import AssetsRegistry
from game_libs.dialog.runtime import DialogRuntime
from game_libs.geometry import Vector2
from game_libs.managers.audio import AudioManager
from game_libs.managers.cinematic import CinematicManager
from game_libs.managers.dialog import DialogManager
from game_libs.managers.display import DisplayManager
from game_libs.managers.options import OptionsManager
from game_libs.managers.event import KeyState
from game_libs.navigation import service
from game_libs.net.hosted import HostedSession
from game_libs.net.link import Listener, connect
from game_libs.net.mirror import MirrorSession
from game_libs.net.state import capture

from .helpers_scene import (BARS, CAVE_HERO, DT, FLOOR_Y, Hands, actor, choice_scene, entity, forget_prison, listen, pos, run,
                            scene, write_cave, write_prison)
from .test_net_link import soon

pytestmark = pytest.mark.gpu


class Duo:
    """The two games; keys: what the player of Sora holds."""

    def __init__(self, level: str = "Prison") -> None:
        self.listener = Listener(0, local=True)
        self.host = HostedSession(level, self.listener)
        self.host.load()
        self.host.enter()
        self.guest, self.keys, self._last = None, set(), set()

    def join(self, delay: float = 0.0, loss: float = 0.0) -> None:
        self.link = connect("127.0.0.1", self.listener.port, delay, loss)
        soon(lambda: self.link.alive, 4)
        self.guest = MirrorSession(self.link)
        self.guest.load()
        self.guest.keys = self._read
        self.guest.enter()
        run(self.host, DT)

    def _read(self, dt: float) -> dict:
        states = {key: KeyState.HELD if key in self._last else KeyState.PRESSED for key in self.keys}
        self._last = set(self.keys)
        return states

    def tick(self) -> None:
        """One tick of each, and all that is said arrives."""
        run(self.guest, DT)
        if self.host.joined:
            soon(lambda: not self.link._session._sure or not self.link.alive)
        run(self.host, DT)
        if self.host.joined and self.link.alive:
            seen = self.said()
            soon(lambda: self.seen() >= seen or not self.link.alive)
        self.guest._late = self.host._late = False

    def said(self) -> int:
        """The last picture the host has sent, once it has left."""
        session = self.host._link._session
        soon(lambda: session._state is None or not self.host._link.alive)
        return session._states

    def seen(self) -> int:
        """The last picture that has come to the guest."""
        with self.link._lock:
            return self.link._session._seen

    def together(self, seconds: float) -> None:
        for _ in range(round(seconds / DT)):
            self.tick()

    def until(self, test, limit: float = 10.0) -> None:
        for _ in range(round(limit / DT)):
            if test():
                return
            self.tick()
        raise AssertionError("it never happens")

    def settle(self) -> None:
        """The screen of Sora shows the last picture of the host."""
        for _ in range(10):
            run(self.guest, DT)

    def same(self) -> bool:
        self.settle()
        mine, theirs = capture(self.guest), capture(self.host)
        return all(mine[key] == theirs[key] for key in ("level", "made", "entities", "tiles", "dialog", "bgm", "bgs"))

    def close(self) -> None:
        if self.guest is not None:
            self.guest.close()
        self.host.close()


@pytest.fixture
def world(dm, monkeypatch, tmp_path):
    """Opens the two games, on the prison or another level."""
    AudioManager.init(pa.AudioSession.offline())
    monkeypatch.setattr(service, "DEFAULT_FOLDER", str(tmp_path))
    monkeypatch.setattr(OptionsManager, "play_as", lambda player: None)     # both games share the keyboard here
    hands, opened = Hands(monkeypatch), []

    def open_duo(*entities: dict, joined: bool = True, level: str = "Prison", cave=None, **options) -> Duo:
        write_prison(*(entities or [sora()]), **options)
        if cave is not None:
            write_cave(**cave)
        duo = Duo(level)
        opened.append(duo)
        if joined:
            duo.join()
        return duo

    open_duo.hands = hands
    yield open_duo
    for duo in opened:
        duo.close()
    AudioManager.on_effect = None
    DialogManager.clear()
    CinematicManager.clear()
    forget_prison()
    AudioManager.shutdown()


def sora(x: float = 1000, y: float = FLOOR_Y - 200) -> dict:
    return entity(x, y, "sora", kind="Acolyte")


# ----- Playing ----- #
def test_the_same_places_on_both_sides(world) -> None:
    duo = world(sora(), hero=CAVE_HERO)
    world.hands.down = {"RIGHT"}
    duo.together(1)
    assert pos(duo.host, "player")[0] > CAVE_HERO[0] + 100
    assert duo.same()


def test_sora_flies_from_the_other_side(world) -> None:
    duo = world(sora(), hero=CAVE_HERO)
    duo.together(0.2)
    before = pos(duo.host, "sora")
    duo.keys = {"RIGHT", "UP"}
    duo.together(0.6)
    after = pos(duo.host, "sora")
    assert after[0] > before[0] + 60 and after[1] < before[1] - 60
    assert duo.same() and pos(duo.host, "player") == pytest.approx(CAVE_HERO, abs=2)


def test_a_short_press_is_not_lost_on_a_bad_network(world, monkeypatch) -> None:
    duo = world(joined=False)
    duo.join(delay=0.1, loss=0.2)
    end = monotonic() + 5
    while duo.host._fresh or duo.host.travel is not None:       # the level begins once both have it
        assert monotonic() < end
        run(duo.guest, DT)
        run(duo.host, DT)
        sleep(0.02)
    pressed = []
    monkeypatch.setattr(duo.host, "_tell", lambda: pressed.append(duo.host.partner_keys.get("FUSION")))
    for i in range(40):
        duo.keys = {"FUSION"} if i in (5, 15, 25) else set()
        run(duo.guest, DT)
        run(duo.host, DT)
        sleep(0.02)
    end = monotonic() + 1
    while monotonic() < end and pressed.count(KeyState.PRESSED) < 3:
        run(duo.host, DT)
        sleep(0.02)
    assert pressed.count(KeyState.PRESSED) == 3


def test_nothing_is_computed_by_the_mirror(world, monkeypatch) -> None:
    duo = world()
    duo.together(0.2)
    monkeypatch.setattr(duo.guest.engine, "update", lambda *a: pytest.fail("computed"))
    assert duo.guest.level.nav is None
    duo.together(0.3)
    assert duo.same()


def test_a_level_without_sora_has_it_on_both_sides(world) -> None:
    duo = world(entity(1200, FLOOR_Y, "e1"))
    duo.together(0.3)
    assert len(duo.guest.level.entities) == 2 and partner.find(duo.guest.level) and duo.same()


def test_the_picture_is_drawn(world) -> None:
    duo = world(start="evasion")
    for _ in range(3):
        duo.together(0.5)
        duo.settle()
        shots = []
        for one in (duo.host, duo.guest):
            DisplayManager.tick()
            assert DisplayManager.begin_frame()
            one.render(DisplayManager.gfx)
            DisplayManager.gfx.end()
            shots.append(DisplayManager.renderer.end_frame(capture=True)[..., :3].astype(int))
        assert abs(shots[0] - shots[1]).mean() < 3


# ----- The view of Sora ----- #
def test_sora_has_its_own_view(world) -> None:
    duo = world(sora(1700), hero=CAVE_HERO)
    duo.together(0.3)
    kept = Vector2(duo.host.level.camera.pos)
    duo.keys = {"RIGHT"}
    for _ in range(80):
        duo.tick()
        duo.settle()
        assert _sees_sora(duo.guest)
    assert duo.host.level.camera.pos == kept and not _sees_sora(duo.host)
    assert duo.guest.level.camera.pos.x > kept.x + 400


def test_the_view_of_sora_does_not_follow_kael(world) -> None:
    duo = world(sora(2400), hero=CAVE_HERO)
    duo.together(0.3)
    duo.settle()
    kept = Vector2(duo.guest.level.camera.pos)
    world.hands.down = {"RIGHT"}
    duo.together(3)
    duo.settle()
    assert duo.guest.level.camera.pos == kept


def test_a_scene_is_seen_by_both_then_sora_is_found_again(world) -> None:
    duo = world(entity(1200, FLOOR_Y, "e1"), sora(2500), hero=CAVE_HERO, start="evasion")
    shown = False
    for _ in range(400):
        duo.tick()
        duo.settle()
        if duo.host.dialog:
            world.hands.down ^= {"ACTION"}
        if duo.host.cinematic is None:
            break
        shown = True
        assert duo.guest.level.camera.pos.distance_to(duo.host.level.camera.pos) < 0.01
    assert shown and duo.host.cinematic is None
    world.hands.down = set()
    duo.together(0.2)
    duo.settle()
    assert _sees_sora(duo.guest) and not _sees_sora(duo.host)
    assert duo.guest.level.camera.zoom == 1 and duo.guest.level.camera.shake == 0


def _sees_sora(session) -> bool:
    return partner.in_view(session.level, partner.find(session.level).eid)


# ----- Failing ----- #
def test_both_start_again(world) -> None:
    spikes = {"name": "Pics_sol", "overrides": {"Hitbox": {"x": 900, "y": FLOOR_Y}}}
    duo = world(sora(), spikes, hero=CAVE_HERO)
    world.hands.down = {"RIGHT"}
    duo.until(lambda: duo.host.travel is not None)
    world.hands.down = set()
    shown = duo.guest._shown_serial
    duo.until(lambda: duo.host.travel is None and duo.guest._shown_serial != shown)
    assert duo.same() and pos(duo.guest, "player") == pytest.approx(CAVE_HERO, abs=2)
    duo.keys = {"RIGHT"}
    before = pos(duo.host, "sora")[0]
    duo.together(0.5)
    assert pos(duo.host, "sora")[0] > before + 50


def test_sora_is_stunned_on_both_sides(world) -> None:
    spikes = {"name": "Pics_sol", "overrides": {"Hitbox": {"x": 1000, "y": FLOOR_Y}}}
    duo = world(sora(1000, FLOOR_Y), spikes, hero=CAVE_HERO)
    duo.together(0.4)
    duo.settle()
    eid = partner.find(duo.guest.level).eid
    assert duo.guest.engine.get_component(eid, "State").has_flag("FREEZED")
    duo.together(2.2)
    duo.settle()
    assert not duo.guest.engine.get_component(eid, "State").has_flag("FREEZED") and duo.same()


# ----- The impulse ----- #
def test_the_impulse_is_seen_on_both_sides(world) -> None:
    crate = {"name": "Caisse_fissuree", "id": "crate", "overrides": {"Hitbox": {"x": 1080, "y": FLOOR_Y}}}
    block = {"name": "Gros_bloc", "id": "gros", "overrides": {"Hitbox": {"x": 900, "y": FLOOR_Y - 24}}}
    duo = world(sora(1000, FLOOR_Y), crate, block, hero=CAVE_HERO)
    duo.together(0.3)
    duo.keys = {"PULSE"}
    seen = []
    for _ in range(12):
        duo.together(0.05)
        seen.append(duo.guest.level.ring)
    duo.keys = set()
    assert any(seen) and duo.guest.level.recharge["pulse"] > config.PULSE_RECHARGE - 1
    duo.together(1.5)
    duo.settle()
    guest = duo.guest
    assert guest.level.find("crate").eid in guest.engine.absent and guest.level.ring is None
    assert pos(guest, "gros")[0] == pytest.approx(804, abs=2) and duo.same()


# ----- Mechanisms ----- #
def test_the_same_doors_and_keys_on_both_sides(world) -> None:
    def one(kind: str, x: float, y: float, id: str, **more) -> dict:
        return {"name": kind, "id": id, "overrides": {"Hitbox": {"x": x, "y": y}, **more}}
    duo = world(sora(1500), one("Levier_minute", 600, FLOOR_Y, "l"), one("Porte", 900, FLOOR_Y - 24, "d", AI={"args": {"mecanismes": "l"}}),
                one("Cle", 600, FLOOR_Y, "k", AI={"args": {"couleur": "bleu"}}), one("Plaque", 600, FLOOR_Y + 18, "p"), hero=CAVE_HERO)
    duo.together(0.1)
    world.hands.down = {"ACTION"}
    duo.together(0.25)
    world.hands.down = set()
    duo.settle()
    guest = duo.guest
    lever = guest.level.find("l").eid
    assert devices.is_on(guest.level, "l") and 4 < guest.engine.timers[lever][0] < 5 and devices.is_on(guest.level, "p")
    assert guest.level.items == [("cle", "bleu")] and duo.same()
    box = guest.engine.get_component(guest.level.find("d").eid, "Hitbox")
    assert 6 < box.rect.h < 96 and box.rect.top == FLOOR_Y - 72
    for _ in range(56):
        duo.together(0.1)
        listen()
    assert duo.same() and box.rect.h == 96 and not devices.is_on(guest.level, "l") and not guest.engine.timers


@pytest.mark.parametrize("to, place", [("here", (2400, FLOOR_Y)), ("Grotte", (2000, FLOOR_Y))])
def test_both_see_a_teleportation(world, to, place) -> None:
    write_cave()
    script = f"page:\n    condition: action_pressed(96)\n    commands:\n        teleport player {to} {place[0]} {place[1]}\n"
    AssetsRegistry.set_memory("ai_script", "porteur", script)
    duo = world(sora(700), entity(620, FLOOR_Y, "e1", "porteur"), hero=CAVE_HERO)
    duo.together(0.3)
    world.hands.down = {"ACTION"}
    duo.together(0.1)
    world.hands.down = set()
    duo.until(lambda: pos(duo.guest, "player")[0] > 1500 and duo.host.travel is None)
    duo.together(0.5)
    duo.settle()
    assert duo.same() and pos(duo.guest, "player") == pytest.approx(place, abs=2)
    assert abs(partner_x(duo.guest) - place[0]) < 100


def partner_x(session) -> float:
    return session.engine.get_component(partner.find(session.level).eid, "Hitbox").pos.x


# ----- Scenes ----- #
def test_the_bars_open_on_both_sides(world) -> None:
    duo = world(entity(1200, FLOOR_Y, "e1"), sora(), start="evasion")
    talked = False
    for _ in range(400):
        duo.tick()
        duo.settle()
        if duo.host.dialog:
            talked = True
            assert duo.guest.dialog.picture() == duo.host.dialog.picture()
            world.hands.down ^= {"ACTION"}
        assert duo.guest._veils["black"] == pytest.approx(duo.host.cinematic.black if duo.host.cinematic else 0, abs=0.01)
        if duo.host.cinematic is None:
            break
    assert talked and duo.host.cinematic is None and duo.same()
    assert all(duo.guest.level.tilemap.grid[y][x] == -1 for x, y, _ in BARS) and duo.guest.bgm == "run"


def test_the_question_is_the_same(world) -> None:
    duo = world(entity(1200, FLOOR_Y, "e1"), sora(), start="choix", scenes={"choix": choice_scene()})
    for _ in range(200):
        world.hands.down = set() if world.hands.down else {"ACTION"} if (
            duo.host.dialog and duo.host.dialog.waiting and not duo.host.dialog.choosing) else set()
        duo.tick()
        if duo.host.dialog and duo.host.dialog.choosing:
            break
    duo.settle()
    assert duo.guest.dialog.choosing and duo.guest.dialog.options == ["Oui", "Non"]
    world.hands.down = {"DOWN"}
    duo.tick()
    duo.settle()
    assert duo.guest.dialog.selected == duo.host.dialog.selected == 1


def test_sounds_are_heard_once(world, monkeypatch) -> None:
    duo = world()
    heard = []
    duo.together(0.2)
    monkeypatch.setattr(duo.guest, "_play", lambda sound: heard.append((sound["name"], sound["volume"], sound["place"])))
    AudioManager.play_se("gate", 0.5, (100.0, 200.0))
    duo.together(0.5)
    assert heard == [("gate", 0.5, [100, 200])]


def test_a_scene_elsewhere_and_back(world) -> None:
    there = scene(actor("player", {"t": 0, "pos": [700, FLOOR_Y]}), level="Grotte", length=1)
    duo = world(sora(), joined=False, cave={"scenes": {"ailleurs": there}})
    duo.join()
    duo.host.level.tilemap.grid[5][20] = 0
    duo.together(0.2)
    CinematicManager.request("ailleurs")
    duo.until(lambda: duo.guest.level.name == "Grotte")
    assert duo.guest.bgm == "cave"
    duo.until(lambda: duo.guest.level.name == "Prison")
    duo.until(lambda: duo.host.travel is None and duo.host.cinematic is None)
    assert duo.guest.level.tilemap.grid[5][20] == 0 and duo.same()
    assert partner.directed(duo.host.level) is not None


def test_a_level_changed_twice_quickly(world) -> None:
    duo = world(sora(), cave={})
    duo.together(0.2)
    for name in ("Grotte", "Prison", "Grotte"):
        duo.host.go_to(name)
        for _ in range(12):                     # the guest is still loading: nothing is shown meanwhile
            run(duo.host, DT)
        duo.host._late = False
        for _ in range(12):
            run(duo.host, DT)
    soon(lambda: duo.seen() >= duo.host._link._session._states)
    duo.together(0.5)
    assert duo.guest.level.name == duo.host.level.name == "Grotte" and duo.same()


# ----- Coming, leaving ----- #
def test_joining_later_shows_everything(world) -> None:
    duo = world(entity(1200, FLOOR_Y, "e1"), start="evasion", joined=False)
    for _ in range(300):
        world.hands.down ^= {"ACTION"}
        run(duo.host, DT)
    assert duo.host.cinematic is None
    world.hands.down = set()
    duo.join()
    duo.together(0.3)
    assert duo.same() and capture(duo.guest)["tiles"]


def test_joining_during_a_scene(world) -> None:
    duo = world(entity(1200, FLOOR_Y, "e1"), sora(), start="evasion", joined=False)
    run(duo.host, 1)
    duo.join()
    for _ in range(300):
        world.hands.down ^= {"ACTION"}
        duo.tick()
    world.hands.down = set()
    assert duo.host.cinematic is None and duo.same()
    before = pos(duo.host, "sora")[0]
    duo.keys = {"RIGHT"}
    duo.together(0.5)
    assert pos(duo.host, "sora")[0] > before + 50


def test_leaving_gives_sora_back(world) -> None:
    duo = world()
    duo.keys = {"RIGHT"}
    duo.together(0.3)
    duo.guest.close()
    soon(lambda: not duo.host._link.alive)
    run(duo.host, 0.2)
    assert not duo.host.joined and partner.directed(duo.host.level) is None and duo.host.swap()
    duo.join()                                  # and back again
    duo.together(0.3)
    assert partner.directed(duo.host.level) is not None and duo.host.level.watched is None and not duo.host.swap()


def test_the_end_is_told(world) -> None:
    duo = world()
    duo.together(0.2)
    duo.host.close()
    soon(lambda: duo.link.reason)
    run(duo.guest, DT)
    assert duo.guest.ended == "La partie est terminee"


@pytest.mark.parametrize("message", [{"kind": "keys", "held": 3}, {"kind": "state"}])
def test_a_bad_message_only_ends_the_link(world, message) -> None:
    duo = world()
    duo.together(0.2)
    duo.link.send(message)
    soon(lambda: duo.host._link._inbox)
    run(duo.host, 0.5)
    assert not duo.host.joined and partner.directed(duo.host.level) is None


@pytest.mark.parametrize("change", [
    {"level": "../../secret"}, {"level": "\\\\ailleurs\\x"}, {"level": "Absent"}, {"serial": 99, "level": 3}, {"entities": []},
    {"entities": 3}, {"made": ["TestAI"]}, {"tiles": [[-1, 0, 0]]}, {"tiles": [[1, 1, 9999]]}, {"camera": [1]}, {"staged": None, "camera": 3},
    {"camera": [0, 0, 0, 0, 0, 0]}, {"dialog": {"lines": 3}}, {"dialog": 3}, {"black": "a"}, {"camera": [1e300, 0, 1, 0, 0, 0]}])
def test_a_bad_state_ends_the_game_of_sora(world, change) -> None:
    duo = world()
    duo.together(0.2)
    duo.host._link.send({**capture(duo.host), **change}, sure=False)
    soon(lambda: run(duo.guest, DT) or duo.guest.ended)         # good pictures may still be on their way before it
    assert duo.guest.ended == "La connexion est perdue"


def test_a_late_screen_catches_up(world, monkeypatch) -> None:
    duo = world(sora(), hero=CAVE_HERO)
    duo.together(0.2)
    world.hands.down = {"RIGHT"}
    for _ in range(60):
        run(duo.host, DT)
        sleep(0.002)
    soon(lambda: duo.seen() >= duo.host._link._session._states)
    run(duo.guest, DT)
    assert pos(duo.guest, "player") == pytest.approx(pos(duo.host, "player"), abs=0.02)


def test_a_paused_guest_holds_nothing(world) -> None:
    duo = world()
    duo.keys = {"RIGHT"}
    duo.together(0.3)
    duo.guest.leave()
    soon(lambda: not duo.link._session._sure)
    run(duo.host, 1)
    here = pos(duo.host, "sora")
    run(duo.host, 0.5)
    assert pos(duo.host, "sora") == here


def test_a_pause_does_not_store_sounds(world, monkeypatch) -> None:
    duo = world()
    duo.together(0.2)
    heard = []
    monkeypatch.setattr(duo.guest, "_play", lambda sound: heard.append(sound["name"]))
    for _ in range(40):                         # the screen of Sora is paused
        AudioManager.play_se("gate")
        run(duo.host, DT)
        sleep(0.003)
    seen = duo.said()
    soon(lambda: duo.seen() >= seen and not duo.host._link._session._sure)
    run(duo.guest, DT)
    assert heard == []


def test_presses_during_the_pause_of_kael_do_not_count(world) -> None:
    duo = world()
    duo.together(0.2)
    duo.host.leave()
    for down in (True, False, True, False):
        duo.keys = {"FUSION"} if down else set()
        run(duo.guest, DT)
    soon(lambda: not duo.link._session._sure)
    duo.host.enter()
    pressed = []
    for _ in range(6):
        run(duo.host, DT)
        pressed.append(duo.host.partner_keys.get("FUSION"))
    assert KeyState.PRESSED not in pressed


@pytest.mark.parametrize("place", [[float("inf"), 0], [1], 3, ["a", 0]])
def test_a_bad_sound_ends_the_game_of_sora(world, place) -> None:
    duo = world()
    duo.together(0.2)
    duo.link._inbox.append({"kind": "sound", "category": "se", "name": "gate", "volume": 1, "place": place})
    duo.settle()
    assert duo.guest.ended == "La connexion est perdue"


def test_a_dialog_is_copied(world) -> None:
    copy, talk = DialogRuntime.for_game(), DialogRuntime.for_game()
    write_prison()
    talk.start("question")
    for _ in range(200):
        talk.update(DT)
        copy.mirror(talk.picture())
        assert copy.picture() == talk.picture()
    assert copy.choosing
    copy.mirror(None)
    assert not copy.active and copy.picture() is None


def test_the_introduction_from_the_other_side(world) -> None:
    duo = world(level="Introduction")
    for i in range(1500):
        world.hands.down = {"ACTION"} if i % 6 == 0 else set()
        duo.tick()
        if duo.host.cinematic is None and i > 100:
            break
    assert duo.host.cinematic is None and duo.host.failed == [] and duo.same()
    world.hands.down = set()
    duo.keys = {"UP"}
    before = pos(duo.host, partner.find(duo.host.level).id)[1]
    duo.together(0.5)
    assert pos(duo.host, partner.find(duo.host.level).id)[1] < before and duo.same()
