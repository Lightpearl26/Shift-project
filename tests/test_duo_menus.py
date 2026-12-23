# -*- coding: utf-8 -*-

"""
tests.test_duo_menus
___________________________________________________________________________________________________
Description:
    From the main menu to a game of two: the code given on one side, typed on the other, and what is
    said when it does not work.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import json

# import external modules
import pytest
from pyvkgame import keys

# import game_libs
import game
from game_libs.header import ComponentTypes as C
from game_libs.managers.event import EventManager
from game_libs.managers.options import OptionsManager
from game_libs.managers.scene import SceneManager, SceneState
from game_libs.net import doorway, link
from game_libs.net.hosted import HostedSession
from game_libs.net.link import Listener, connect, join
from game_libs.net.share import make, pretty
from game_libs.scenes import new_game

from .test_net_link import soon
from .test_net_relay import relay            # noqa: F401 (fixture)
from .test_scenes_smoke import game_ready, loop, run         # noqa: F401 (fixtures)

pytestmark = pytest.mark.gpu


def here() -> str:
    return SceneManager.get_current_scene().name


@pytest.fixture
def menu(loop, monkeypatch):                    # noqa: F811
    """The main menu, with games on a free port of this computer."""
    monkeypatch.setattr(new_game.NewGameScene.open, "__defaults__", ("Introduction", False, 0))
    monkeypatch.setattr(doorway, "own_address", lambda family=None: "192.168.1.24")
    SceneManager.change_scene("MainMenu")
    run(loop, 3)
    yield loop
    for name in ("Game", "Joined"):
        SceneManager.get_scene(name).quit()
    SceneManager.change_scene("MainMenu")


def host_menu(window) -> str:
    """Open « Lancer la partie », and give its code."""
    SceneManager.get_scene("MainMenu").on_select("Lancer la partie")
    arrive(window, "Host")
    return soon(lambda: SceneManager.get_scene("Game").code)


def arrive(window, name: str) -> None:
    """Let the frames go until a scene is there, and its transition over."""
    def there() -> bool:
        run(window, 1)
        return here() == name and SceneManager._state == SceneState.NORMAL
    soon(there, 15)


def tap(window, key: int) -> None:
    run(window, 3, {0: key})


def test_the_main_menu_has_both(menu) -> None:
    assert SceneManager.get_scene("MainMenu").options[:2] == ["Lancer la partie", "Rejoindre la partie"]


def test_launching_gives_a_code_and_starts_when_sora_comes(menu) -> None:
    code = host_menu(menu)
    scene, played = SceneManager.get_scene("Host"), SceneManager.get_scene("Game")
    assert len(code) == 6 and any("chez vous" in line for line in scene.notes())
    scene.on_select("Copier le code")
    assert menu.clipboard == pretty(code)
    guest = connect("127.0.0.1", played._listener.port, code=code)
    soon(lambda: guest.alive)
    arrive(menu, "Game")
    assert played.session.joined and played.session.level.name == "Introduction"
    SceneManager.change_scene("MainMenu")
    run(menu, 3)
    soon(lambda: guest.reason)
    assert guest.reason == "La partie est terminee" and played.session is None


def test_through_our_server_nothing_is_asked_of_the_player(menu, relay, monkeypatch) -> None:   # noqa: F811
    code = host_menu(menu)
    assert len(code) == 9 and SceneManager.get_scene("Host").notes() == ["Donnez ce code a l'autre joueur"]
    guest = join(code)
    soon(lambda: guest.alive)
    arrive(menu, "Game")
    assert SceneManager.get_scene("Game").session.joined
    run(menu, 30)
    assert soon(guest.poll)
    guest.close()


def test_the_code_is_in_the_pause_menu(menu) -> None:
    code = host_menu(menu)
    SceneManager.get_scene("Host").on_select("Commencer sans attendre")
    arrive(menu, "Game")
    pause = SceneManager.get_scene("PauseMenu")
    pause.paused = "Game"
    SceneManager.change_scene("PauseMenu")
    assert run(menu, 3)[..., :3].std() > 0
    assert SceneManager.get_scene("Game").code == code      # the game still waits for Sora


def test_the_level_starts_again_from_the_pause(menu) -> None:
    host_menu(menu)
    SceneManager.get_scene("Host").on_select("Commencer sans attendre")
    arrive(menu, "Game")
    session, pause = SceneManager.get_scene("Game").session, SceneManager.get_scene("PauseMenu")
    pause.paused = "Game"
    SceneManager.change_scene("PauseMenu")
    arrive(menu, "PauseMenu")
    before = session.serial
    pause.on_select("Recommencer le niveau")
    assert pause.options == ["Continuer sans recommencer", "Oui, tout recommencer"] and pause.cursor == 0
    assert run(menu, 2)[..., :3].std() > 0
    pause.on_select("Oui, tout recommencer")
    arrive(menu, "Game")
    soon(lambda: run(menu, 1) is not None and session.serial > before, 15)
    pause.paused = "Joined"
    pause.on_enter()
    assert "Recommencer le niveau" not in pause.options         # Sora does not decide it


def test_the_last_way_out_leads_to_the_menu(menu) -> None:
    host_menu(menu)
    SceneManager.get_scene("Host").on_select("Commencer sans attendre")
    arrive(menu, "Game")
    SceneManager.get_scene("Game").session.finished = True
    arrive(menu, "MainMenu")
    assert SceneManager.get_scene("Game").session is None


def test_a_busy_port_is_said(menu, monkeypatch) -> None:
    other = Listener(0, local=True)
    monkeypatch.setattr(new_game.NewGameScene.open, "__defaults__", ("Introduction", False, other.port))
    SceneManager.get_scene("MainMenu").on_select("Lancer la partie")
    arrive(menu, "Host")
    scene = SceneManager.get_scene("Host")
    assert scene.message == new_game.TAKEN
    scene.on_select("Commencer sans attendre")
    run(menu, 5)
    assert here() == "Host"
    scene.on_select("Retour")
    arrive(menu, "MainMenu")
    other.close()


def test_typing_the_code_gives_sora(menu, monkeypatch) -> None:
    listener = Listener(0, local=True)
    listener.allow(make("192.168.1.24"))
    monkeypatch.setattr(link, "read_code", lambda code: ("127.0.0.1", listener.port))
    session = HostedSession("Introduction", listener)
    session.load()
    try:
        SceneManager.get_scene("MainMenu").on_select("Rejoindre la partie")
        arrive(menu, "Join")
        scene = SceneManager.get_scene("Join")
        for letter in pretty(listener.code).lower() + "0!":
            menu.inject_text(letter)
            run(menu, 1)
        assert scene.code == listener.code
        tap(menu, keys.ENTER)
        soon(lambda: listener.waiting)
        for _ in range(150):
            run(menu, 1)
            session.update(0.05)
            if here() == "Joined" and SceneManager.get_scene("Joined").session.level:
                break
        shown = SceneManager.get_scene("Joined").session
        assert here() == "Joined" and shown.level.name == "Introduction" and session.joined
        session.close()
        soon(lambda: shown._link.reason)
        arrive(menu, "Join")
        assert scene.message == "La partie est terminee" and scene.code
    finally:
        session.close()


def test_what_goes_wrong_is_said(menu, monkeypatch) -> None:
    monkeypatch.setattr(link, "ARRIVAL", 0.3)
    monkeypatch.setattr(link, "read_code", lambda code: ("127.0.0.1", 9))
    SceneManager.change_scene("Join")
    scene = SceneManager.get_scene("Join")
    scene.code = ""
    tap(menu, keys.ENTER)
    assert scene._link is None                  # nothing was typed
    scene.write("ABCDEF")
    tap(menu, keys.ENTER)
    assert soon(lambda: run(menu, 1) is not None and scene.message) == "Aucune partie ne repond"
    monkeypatch.undo()
    scene.code = "ABC"
    tap(menu, keys.ENTER)
    assert scene.message == "Ce code est mal recopie"
    tap(menu, keys.BACKSPACE)
    assert scene.code == "AB"
    tap(menu, keys.ESCAPE)
    arrive(menu, "MainMenu")


def test_pasting_replaces(menu) -> None:
    SceneManager.change_scene("Join")
    scene = SceneManager.get_scene("Join")
    run(menu, 1)
    scene.write("ABC")
    menu.clipboard = " k7m-4qx\n"
    menu.inject_key(keys.LEFT_CONTROL)
    tap(menu, keys.V)
    menu.inject_key(keys.LEFT_CONTROL, down=False)
    assert scene.code == "K7M4QX"


def test_what_was_held_in_the_game_is_not_typed(menu) -> None:
    menu.inject_key(keys.D)
    SceneManager.change_scene("Join")
    scene = SceneManager.get_scene("Join")
    scene.code = "K7M4QX"
    for _ in range(3):
        menu.inject_text("d")
        run(menu, 1)
    assert scene.code == "K7M4QX"
    menu.inject_key(keys.D, down=False)
    run(menu, 2)
    menu.inject_text("d")
    run(menu, 1)
    assert scene.code == "K7M4QXD"


def test_a_key_held_when_the_window_is_left_does_not_block(menu) -> None:
    menu.inject_key(keys.D)
    SceneManager.change_scene("Join")
    SceneManager.get_scene("Join").code = ""
    run(menu, 1)
    menu.inject_focus(False)
    run(menu, 1)
    menu.inject_focus(True)
    run(menu, 1)
    menu.inject_text("k")
    run(menu, 1)
    assert SceneManager.get_scene("Join").code == "K"


def test_without_a_network_it_is_said(menu, monkeypatch) -> None:
    monkeypatch.setattr(doorway, "own_address", lambda family=None: None)
    SceneManager.get_scene("MainMenu").on_select("Lancer la partie")
    arrive(menu, "Host")
    soon(lambda: "Aucun reseau" in SceneManager.get_scene("Host").notes()[0])
    assert SceneManager.get_scene("Game").code == ""


# ----- Options ----- #
def test_options_are_written_whole(tmp_path, monkeypatch) -> None:
    file = tmp_path / "settings.json"
    file.write_text('{"kept": 1}', "utf-8")
    monkeypatch.setattr(OptionsManager, "_OPTIONS_FILE", file)
    monkeypatch.setattr(OptionsManager, "_options", {"bad": object()})
    OptionsManager.save()
    assert json.loads(file.read_text("utf-8")) == {"kept": 1}
    monkeypatch.setattr(OptionsManager, "_options", {"good": 1})
    OptionsManager.save()
    assert json.loads(file.read_text("utf-8")) == {"good": 1} and len(list(tmp_path.iterdir())) == 1
    monkeypatch.setattr(OptionsManager, "_apart", True)
    monkeypatch.setattr(OptionsManager, "_options", {"other": 1})
    OptionsManager.save()
    assert json.loads(file.read_text("utf-8")) == {"good": 1}


# ----- Command line ----- #
@pytest.mark.parametrize("arguments", [["--heberger", "Absent"], ["--heberger", "Tests", "--rejoindre", "ABCDEF"],
                                       ["--rejoindre", "ABC"], ["--local"]])
def test_wrong_arguments_are_refused(arguments, capsys) -> None:
    with pytest.raises(SystemExit):
        game.read_arguments(arguments)
    assert capsys.readouterr().err


def test_right_arguments() -> None:
    assert game.read_arguments([]).heberger is None
    asked = game.read_arguments(["--heberger", "Tests", "--local"])
    assert asked.heberger == "Tests" and asked.local
    assert game.read_arguments(["--rejoindre", "127.0.0.1"]).rejoindre == "127.0.0.1"
