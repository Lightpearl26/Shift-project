# -*- coding: utf-8 -*-

"""
tests.test_net_together
___________________________________________________________________________________________________
Description:
    Two linked games stop and start together: the pause of one is that of both, and a level begins
    once both have it.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from time import sleep

# import external modules
import pytest

# import game_libs
from game_libs import partner
from game_libs.managers.display import DisplayManager
from game_libs.managers.scene import SceneManager
from game_libs.net import hosted
from game_libs.net.link import Listener, connect
from game_libs.net.mirror import MirrorSession

from .helpers_scene import CAVE_HERO, DT, pos, run
from .test_duo_menus import arrive, here, host_menu, menu           # noqa: F401 (fixture)
from .test_net_link import soon
from .test_net_play import sora, world                              # noqa: F401 (fixture)
from .test_scenes_smoke import game_ready, loop                     # noqa: F401 (fixtures)
from .test_scenes_smoke import run as frames

pytestmark = pytest.mark.gpu
KAEL, SORA = "Kael a mis le jeu en pause", "Sora a mis le jeu en pause"


def said(duo) -> None:
    """All that was said has arrived."""
    soon(lambda: not duo.link._session._sure or not duo.link.alive)
    if duo.host.joined:
        soon(lambda: not duo.host._link._session._sure or not duo.link.alive)


def idle(session, seconds: float) -> None:
    """The game behind a menu."""
    for _ in range(round(seconds / DT)):
        session.idle(DT)
        sleep(0.001)


# ----- Pause ----- #
def test_the_pause_of_sora_stops_kael(world) -> None:            # noqa: F811
    duo = world(sora(), hero=CAVE_HERO)
    duo.together(0.3)
    assert duo.host.notice == duo.guest.notice == ""
    duo.guest.leave()
    said(duo)
    world.hands.down = {"RIGHT"}
    run(duo.host, DT)
    before = pos(duo.host, "player")
    run(duo.host, 0.5)
    assert pos(duo.host, "player") == before and duo.host.notice == SORA
    duo.guest.enter()
    said(duo)
    run(duo.host, 0.5)
    assert pos(duo.host, "player")[0] > before[0] + 20 and duo.host.notice == ""


def test_the_pause_of_kael_is_said_to_sora(world) -> None:       # noqa: F811
    duo = world()
    duo.together(0.3)
    duo.host.leave()
    said(duo)
    idle(duo.host, 0.1)
    run(duo.guest, 0.2)
    assert duo.guest.notice == KAEL
    duo.host.enter()
    duo.together(0.2)
    assert duo.guest.notice == ""


def test_both_paused_go_on_when_both_are_back(world) -> None:    # noqa: F811
    duo = world(sora(), hero=CAVE_HERO)
    duo.together(0.3)
    duo.guest.leave()
    duo.host.leave()
    said(duo)
    idle(duo.host, 0.1)
    idle(duo.guest, 0.1)
    duo.host.enter()
    run(duo.host, 0.1)
    assert duo.host.notice == SORA
    duo.host.leave()
    said(duo)
    duo.guest.enter()
    run(duo.guest, 0.1)
    assert duo.guest.notice == KAEL
    duo.host.enter()
    duo.together(0.2)
    assert duo.host.notice == duo.guest.notice == ""


def test_who_leaves_during_their_pause_does_not_block(world) -> None:        # noqa: F811
    duo = world(sora(), hero=CAVE_HERO)
    duo.together(0.3)
    duo.guest.leave()
    said(duo)
    run(duo.host, 0.1)
    assert duo.host.notice == SORA
    duo.guest.close()
    soon(lambda: not duo.host._link.alive)
    world.hands.down = {"RIGHT"}
    before = pos(duo.host, "player")[0]
    run(duo.host, 0.5)
    assert duo.host.notice == "" and pos(duo.host, "player")[0] > before + 20


def test_leaving_is_seen_behind_the_menu_of_kael(world) -> None:             # noqa: F811
    duo = world()
    duo.together(0.3)
    duo.host.leave()
    duo.guest.close()
    soon(lambda: not duo.host._link.alive)
    idle(duo.host, 0.1)
    assert not duo.host.joined and partner.directed(duo.host.level) is None


def test_joining_during_the_pause_of_kael(world) -> None:        # noqa: F811
    duo = world(joined=False)
    run(duo.host, 0.3)
    duo.host.leave()
    duo.link = connect("127.0.0.1", duo.listener.port)
    soon(lambda: duo.link.alive)
    duo.guest = MirrorSession(duo.link)
    duo.guest.enter()
    for _ in range(40):
        idle(duo.host, DT)
        run(duo.guest, DT)
    assert duo.guest.level is not None and duo.guest.notice == KAEL


def test_no_key_pressed_while_waiting_counts(world) -> None:     # noqa: F811
    duo = world()
    duo.together(0.3)
    duo.host.leave()
    said(duo)
    duo.keys = {"PULSE"}
    run(duo.guest, 0.2)
    duo.keys = set()
    run(duo.guest, DT)
    said(duo)
    idle(duo.host, 0.1)
    duo.host.enter()
    duo.together(0.3)
    assert duo.host.level.ring is None and duo.host.level.recharge.get("pulse", 0) == 0


def test_it_is_written_on_the_screen(world) -> None:             # noqa: F811
    duo = world()
    duo.together(0.3)

    def picture():
        DisplayManager.tick()
        DisplayManager.begin_frame()
        duo.guest.render(DisplayManager.gfx)
        DisplayManager.gfx.end()
        image = DisplayManager.renderer.end_frame(capture=True)[..., :3].astype(int)
        h, w = image.shape[:2]
        return image[h // 2 - 40:h // 2 + 40, w // 2 - 200:w // 2 + 200]     # where it is written
    before = picture()
    duo.host.leave()
    said(duo)
    run(duo.guest, 0.1)
    assert abs(picture() - before).mean() > 10


# ----- Loading ----- #
def test_a_level_waits_for_both(world) -> None:                  # noqa: F811
    duo = world(sora(), cave={})
    duo.together(0.3)
    duo.host.go_to("Grotte")
    run(duo.host, 1.5)                          # Sora still has the other one
    assert duo.host.level.name == "Grotte" and duo.host.travel.black == 1
    assert duo.host.notice == "En attente de Sora..."
    duo.until(lambda: duo.host.travel is None)
    assert duo.guest.level.name == "Grotte" and duo.host.notice == "" and duo.same()


def test_the_first_level_too(world) -> None:                     # noqa: F811
    duo = world(joined=False)
    duo.link = connect("127.0.0.1", duo.listener.port)
    soon(lambda: duo.link.alive)
    run(duo.host, 0.5)
    assert duo.host.travel is not None and duo.host.travel.black == 1


def test_who_comes_later_does_not_stop_kael(world) -> None:      # noqa: F811
    duo = world(sora(), hero=CAVE_HERO, joined=False)
    run(duo.host, 0.3)
    duo.link = connect("127.0.0.1", duo.listener.port)
    soon(lambda: duo.link.alive)
    world.hands.down = {"RIGHT"}
    before = pos(duo.host, "player")[0]
    run(duo.host, 0.5)
    assert duo.host.travel is None and pos(duo.host, "player")[0] > before + 20


def test_who_takes_too_long_is_left(world, monkeypatch) -> None:             # noqa: F811
    monkeypatch.setattr(hosted, "PATIENCE", 1.0)
    duo = world(sora(), cave={})
    duo.together(0.3)
    duo.host.go_to("Grotte")
    run(duo.host, 3.5)
    assert duo.host.level.name == "Grotte" and not duo.host.joined and duo.host.travel is None
    soon(lambda: duo.link.reason)


def test_sora_is_told_when_nothing_comes(world) -> None:         # noqa: F811
    duo = world()
    duo.together(0.3)
    run(duo.guest, 0.5)
    assert duo.guest.notice == ""
    run(duo.guest, 1)
    assert duo.guest.notice == "En attente de Kael..."
    duo.together(0.1)
    assert duo.guest.notice == ""


@pytest.mark.parametrize("message", [{"kind": "pause", "on": 1}, {"kind": "pause"}, {"kind": "ready", "serial": "a"}])
def test_nonsense_ends_the_link(world, message) -> None:         # noqa: F811
    duo = world()
    duo.together(0.2)
    duo.link.send(message)
    said(duo)
    run(duo.host, 0.1)
    assert not duo.host.joined


# ----- In the real menus ----- #
def test_the_end_is_seen_from_the_pause_of_sora(menu) -> None:   # noqa: F811
    listener = Listener(0, local=True)
    session = hosted.HostedSession("Introduction", listener)
    session.load()
    manager = SceneManager
    joined = manager.get_scene("Joined")
    try:
        joined.open(connect("127.0.0.1", listener.port))
        soon(lambda: listener.waiting)
        manager.change_scene("Joined")
        for _ in range(40):
            session.update(DT)
            frames(menu, 1)
        manager.get_scene("PauseMenu").paused = "Joined"
        manager.change_scene("PauseMenu")
        frames(menu, 3)
        soon(lambda: session.update(DT) or session.notice == SORA)
        session.close()
        arrive(menu, "Join")
        assert manager.get_scene("Join").message == "La partie est terminee"
    finally:
        session.close()


def test_sora_leaves_during_the_pause_of_kael(menu) -> None:     # noqa: F811
    host_menu(menu)
    manager = SceneManager
    manager.get_scene("Host").on_select("Commencer sans attendre")
    arrive(menu, "Game")
    played = manager.get_scene("Game")
    guest = connect("127.0.0.1", played._listener.port, code=played.code)
    soon(lambda: frames(menu, 1) is not None and played.session.joined)
    manager.get_scene("PauseMenu").paused = "Game"
    manager.change_scene("PauseMenu")
    frames(menu, 2)
    guest.close()
    soon(lambda: frames(menu, 1) is not None and not played.session.joined)
    assert here() == "PauseMenu"
