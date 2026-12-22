# -*- coding: utf-8 -*-

"""
tests.test_notebook_scene
___________________________________________________________________________________________________
Description:
    « Carnet », opened from the pause of each player.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import game_libs
from game_libs.managers.event import EventManager, KeyState
from game_libs.managers.scene import SceneManager
from game_libs.notebook import Notebook, veiled

from .test_duo_menus import arrive, menu   # noqa: F401
from .test_scenes_smoke import game_ready, loop, run        # noqa: F401

pytestmark = pytest.mark.gpu
LONG = "\n".join(f"Ligne {i}" for i in range(40))


@pytest.fixture
def book(menu, monkeypatch):                                # noqa: F811
    """The scene of the notebook, on a game that found this."""
    assert SceneManager.get_scene("Game").open(local=True, port=0) == ""
    SceneManager.change_scene("Game")
    arrive(menu, "Game")
    session, pause = SceneManager.get_scene("Game").session, SceneManager.get_scene("PauseMenu")
    session.notebook = Notebook()
    session.notebook.keep("A", [(f"Page {i}", LONG) for i in range(20)])
    session.level.found.append(("Lettre", "Mon cher Kael"))
    monkeypatch.setattr("game_libs.notebook.everywhere", lambda: {("A", "Page 1"), ("B", "Autre"), ("B", "Encore")})
    pause.paused = "Game"
    SceneManager.change_scene("PauseMenu")
    arrive(menu, "PauseMenu")
    return SceneManager.get_scene("Notebook")


def press(monkeypatch, scene, key: str) -> None:
    monkeypatch.setattr(EventManager, "get_keys", classmethod(lambda cls: {key: KeyState.PRESSED}))
    scene.handle_events()
    monkeypatch.undo()


def test_from_the_pause_and_back(menu, book) -> None:       # noqa: F811
    pause = SceneManager.get_scene("PauseMenu")
    assert "Carnet" in pause.options and pause.enabled("Carnet")
    pause.on_select("Carnet")
    arrive(menu, "Notebook")
    assert run(menu, 2)[..., :3].std() > 0
    assert len(book.entries) == 21 and book.count() == "21 trouves, 2 manquants"
    assert book.entries[book.cursor] == ("Lettre", "Mon cher Kael", False)      # the last one found
    with pytest.MonkeyPatch.context() as patch:
        press(patch, book, "DOWN")
        assert book.cursor == 0 and book.pages > 1
        press(patch, book, "LEFT")
        assert book.page == 0
        press(patch, book, "RIGHT")
        assert book.page == 1
        press(patch, book, "UP")
        assert (book.cursor, book.page) == (20, 0)
        press(patch, book, "BACK")
    arrive(menu, "PauseMenu")
    assert pause.paused == "Game"


def test_the_one_of_sora_is_in_signs(menu, book, monkeypatch) -> None:      # noqa: F811
    session = SceneManager.get_scene("Game").session
    shown = veiled([("Lettre", "Mon cher Kael", True)])
    monkeypatch.setattr(session, "story", lambda: (shown, 0))
    SceneManager.get_scene("PauseMenu").on_select("Carnet")
    arrive(menu, "Notebook")
    assert run(menu, 2)[..., :3].std() > 0
    assert book.entries == shown and book.count() == "1 trouve, aucun ne manque" and book.pages == 1


def test_an_empty_notebook(menu, book, monkeypatch) -> None:                # noqa: F811
    monkeypatch.setattr(SceneManager.get_scene("Game").session, "story", lambda: ([], 1))
    SceneManager.get_scene("PauseMenu").on_select("Carnet")
    arrive(menu, "Notebook")
    assert run(menu, 2)[..., :3].std() > 0 and book.count() == "Aucun trouve, 1 manquant"
