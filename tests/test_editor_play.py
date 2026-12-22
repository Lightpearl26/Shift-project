# -*- coding: utf-8 -*-

"""
tests.test_editor_play
___________________________________________________________________________________________________
Description:
    Playing the level being edited, and coming back to the editor.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from copy import deepcopy
from pathlib import Path

# import external modules
import pytest
import pyvkgame as pv
from pyvkgame import keys

# import game_libs
from game_libs import config, logger
from game_libs.ecs_core.engine import Engine
from game_libs.assets_registry import AssetsRegistry
from game_libs.ecs_core.ai.vocabulary import COMMANDS
from game_libs.level_session import LevelSession
from game_libs.managers.display import DisplayManager

pytestmark = pytest.mark.gpu
DT = 1.0 / config.TPS_MAX


def _open(app, name: str) -> None:
    app.open_level(name)
    app.dialog = None
    app.drive.frame()


def _play(app, at=None):
    """Start playing; returns the session, loaded but with no tick done."""
    assert app.play.start(at)
    app.drive.frame()                           # "Preparation du niveau…"
    assert app.mode == "play" and app.play.session is None
    app.drive.frame()
    return app.play.session


def _run(session, ticks: int) -> list:
    """Positions of every entity after each tick."""
    path = []
    for _ in range(ticks):
        session.update(DT + 1e-9)
        level = session.level
        path.append([tuple(session.engine.get_component(e.eid, "Hitbox").pos)
                     for e in (level.player, *level.entities)])
    return path


def _new(app) -> None:
    """An empty level with a floor, not saved."""
    app.model.new_level("Essai", 40, 23, "Cave")
    app.model.paint({(x, 10): 0 for x in range(40)})
    app.drive.frame()


def test_play_uses_unsaved_edits(app) -> None:
    _new(app)
    session = _play(app)
    path = _run(session, 100)
    assert path[0][0][1] < path[-1][0][1]
    height = app.model.player_size()[1]
    assert abs(path[-1][0][1] + height / 2 - 480) <= 1      # stands on the floor
    assert not Path("assets/levels/Essai.json").exists()


def test_play_never_changes_the_document(app) -> None:
    _open(app, "Tests")
    before = deepcopy({key: doc.data for key, doc in app.model.documents.items()})
    _run(_play(app), 120)
    app.play.stop()
    app.drive.frame()
    assert {key: doc.data for key, doc in app.model.documents.items()} == before
    assert not app.model.dirty and not app.model.history.can_undo


def test_play_matches_game(app) -> None:
    alone = LevelSession("Tests")
    alone.load()
    expected = _run(alone, 200)
    _open(app, "Tests")
    assert _run(_play(app), 200) == expected
    assert expected[0] != expected[-1]


def test_same_run_in_the_game_and_in_play(app) -> None:
    """A behaviour changed in blocks does the same before and after being saved."""
    _open(app, "Tests")
    app.model.create_text("ai_script", "essai", "page:\n    condition: True\n    commands:\n        wait 0.2\n")
    app.model.set_behaviour(2, "essai")
    app.open_script("essai")
    app.blocks.add(next(i for i, phrase in enumerate(COMMANDS) if phrase.name == "move_left"))
    path = _run(_play(app), 200)
    app.play.stop()
    app.drive.frame()
    app.save()
    AssetsRegistry.clear_memory()
    AssetsRegistry.clear_cache()
    alone = LevelSession("Tests")
    alone.load()
    assert _run(alone, 200) == path and path[0][3] != path[-1][3]


def test_escape_restores_view(app, window) -> None:
    _open(app, "Tests")
    app.tools.tool, app.tools.selection = "select", ((1, 1), (2, 2))
    app.viewport.zoom = 1
    app.viewport.center_on(1000, 900)
    before = app.viewport.x, app.viewport.y, app.viewport.zoom, tuple(app.viewport.rect)
    canvas = DisplayManager.gfx.size
    _play(app)
    app.drive.frame(3)
    assert DisplayManager.gfx.size == tuple(config.WINDOW_SIZE)
    assert window.cursor_mode == pv.CursorMode.HIDDEN
    app.drive.key(keys.ESCAPE)
    assert app.mode == "edit" and DisplayManager.gfx.size == canvas
    assert window.cursor_mode == pv.CursorMode.NORMAL
    assert (app.viewport.x, app.viewport.y, app.viewport.zoom, tuple(app.viewport.rect)) == before
    assert app.tools.tool == "select" and app.level is not None


def test_escape_does_not_leak_to_editor(app) -> None:
    _open(app, "Tests")
    app.tools.tool, app.tools.selection = "select", ((1, 1), (2, 2))
    _play(app)
    app.drive.key(keys.ESCAPE)
    assert app.mode == "edit" and app.tools.selection == ((1, 1), (2, 2))


def test_play_from_cursor(app) -> None:
    _new(app)
    app.drive.move(*app.drive.screen(1000, 300))
    x, y = app.viewport.world_at(app.ui.frame.mouse)
    app.drive.window.inject_key(keys.F5, mods=pv.MOD_SHIFT)
    app.drive.frame()
    app.drive.window.inject_key(keys.F5, down=False)
    while app.play.session is None:
        app.drive.frame()
    level = app.play.session.level
    pos = app.play.session.engine.get_component(level.player.eid, "Hitbox").pos
    assert abs(pos[0] - x) <= 1 and abs(pos[1] - y) <= 1
    assert abs(level.camera.pos.x - x) <= 1
    assert app.model.level.data["player"]["Hitbox"] == {"x": 72, "y": 72}


def test_f5_and_button_play(app) -> None:
    _new(app)
    app.drive.key(keys.F5)
    assert app.mode == "play"
    app.drive.key(keys.ESCAPE)
    assert app.mode == "edit"
    app.drive.frame()
    app.drive.click_on("play")
    assert app.mode == "play"


def test_blocking_problem_refuses(app) -> None:
    _open(app, "Tests")
    app.model.level.data["entities"][0]["name"] = "ghost"
    assert app.play.start() is False
    app.drive.frame()
    assert app.mode == "edit" and app.message_error and app.show_problems
    assert app.problems[0].blocking and "ghost" in app.problems[0].message


@pytest.mark.parametrize("where", ["load", "update", "render"])
def test_exception_returns_to_editor(app, monkeypatch, where) -> None:
    _open(app, "Tests")
    errors = []
    monkeypatch.setattr(type(logger), "error", lambda self, message: errors.append(message))

    def broken(*args, **kwargs):
        raise KeyError("something")

    monkeypatch.setattr(LevelSession, where, broken)
    assert app.play.start()
    app.drive.frame(6)
    assert app.mode == "edit" and app.message_error and app.level is not None
    assert "partie" in app.message and any("Traceback" in e and "KeyError" in e for e in errors)
    assert not app.should_close() and app.drive.image().any()


def test_play_twice(app) -> None:
    _open(app, "Tests")
    first = _run(_play(app), 60)
    app.play.stop()
    app.drive.frame()
    assert _run(_play(app), 60) == first


def test_play_reads_scripts_again(app) -> None:
    """A script modified with a text editor since the last run is the one that runs."""
    _open(app, "Tests")
    _play(app)
    app.play.stop()
    Path("assets/ai_scripts/patrol.ai").write_text(
        "page:\n    condition: True\n    commands:\n        wait 1000\n", encoding="utf-8")
    path = _run(_play(app), 60)
    assert path[30][3][0] == path[-1][3][0]


def test_closing_while_playing_asks(app, window) -> None:
    _new(app)
    _play(app)
    window.close()
    app.drive.frame(2)
    assert app.mode == "edit" and app.dialog is not None and not app.should_close()


def test_play_stops_the_sound_listened_to(app) -> None:
    _new(app)
    app.listening = ("bgm", "JUMP")
    _play(app)
    assert app.listening is None


def test_ai_error_is_listed_after_play(app) -> None:
    """An entity whose behaviour fails is named on the way back, until the next change."""
    app.open_level("Tests")
    app.drive.frame()
    session = _play(app)
    eid = session.level.entities[0].eid

    def broken(*args) -> None:
        raise RuntimeError("casse")

    session.engine.get_component(eid, "AI").logic = broken
    _run(session, 3)
    app.play.stop()
    app.drive.frame()
    message = "« Poursuivant » s'est arrete pendant la partie a cause d'une erreur."
    found = [p for p in app.problems if p.message == message]
    assert len(found) == 1 and not found[0].blocking and found[0].entity == 0
    app.show_problem(found[0])
    assert app.tools.entities.chosen == [0]
    app.drive.frame(3)
    assert found[0] in app.problems
    app.model.move_entities({1: (130, 275)})
    app.check_in = 0
    app.drive.frame()
    assert found[0] not in app.problems


# ----- Sora ----- #
def test_f2_reaches_the_game(app, monkeypatch) -> None:
    _open(app, "Tests")
    session, asked = _play(app), []
    monkeypatch.setattr(session, "swap", lambda: asked.append(True))
    app.drive.key(keys.F2)
    assert asked == [True]


def test_an_entity_made_while_playing_is_not_reported(app) -> None:
    _open(app, "Tests")
    session = _play(app)
    made = AssetsRegistry.new_entity(session.engine, {"name": "TestAI"})
    session.level.entities.append(made)
    session.level.ai_errors[made.eid] = "ValueError: x"
    app.play.stop()
    app.drive.frame()
    assert app.mode == "edit" and app.play_problems == []
