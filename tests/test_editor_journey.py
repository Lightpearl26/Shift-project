# -*- coding: utf-8 -*-

"""
tests.test_editor_journey
___________________________________________________________________________________________________
Description:
    A whole session in the editor, only with the mouse and the keyboard.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import json
from pathlib import Path

# import external modules
import cv2
import numpy as np
import pytest
from pyvkgame import keys

# import game_libs
from game_libs import config
from game_libs.ecs_core.ai.vocabulary import COMMANDS

# import editor
from editor.entity_settings import behaviours

pytestmark = pytest.mark.gpu


def test_journey(app, window) -> None:
    drive = app.drive
    drive.frame()

    # a new level
    drive.click_on("new")
    drive.frame()
    drive.type("Essai")
    drive.click_on("new:tileset")
    drive.frame()
    tilesets = app.model.storage.names("tileset")
    drive.click_on(f"new:tileset:list:{tilesets.index('Cave')}")
    drive.frame(2)
    drive.click_on("dialog:0")
    drive.frame()
    assert app.model.level.name == "Essai" and app.model.map.data["size"] == [40, 23]

    # a floor
    drive.key("r")
    drive.click_on("tile:0")
    drive.press(*drive.cell(0, 12))
    drive.move(*drive.cell(39, 13))
    drive.release()

    # an image behind it
    image = Path("ciel \u00e9t\u00e9.png").absolute()
    image.write_bytes(cv2.imencode(".png", np.full((1104, 1920, 3), 90, np.uint8))[1].tobytes())
    app.ask_file = lambda title, extensions: image          # the window of Windows
    drive.click_on("tab:backgrounds")
    drive.frame()
    drive.click_on("add_image")

    # the player above the floor
    drive.key("j")
    drive.click(*drive.cell(8, 9))
    drive.ctrl("s")
    assert not app.model.dirty

    # close, open again
    drive.click_on("open")
    drive.frame()
    names = app.model.storage.names("level")
    drive.click_on(f"levels:{names.index('Tuto-1')}")
    drive.click_on("dialog:0")
    assert app.model.level.name == "Tuto-1"
    drive.frame()
    drive.ctrl("o")
    drive.frame()
    drive.click_on(f"levels:{names.index('Essai')}")
    drive.click_on("dialog:0")
    drive.frame()
    data = json.loads(Path("assets/tilemaps/Essai.json").read_text(encoding="utf-8"))
    assert data["tiles"][12] == [0] * 40 and data["parallax"][0]["path"] == "assets/parallax/ciel \u00e9t\u00e9.png"

    # play: the player falls and stands on the floor
    drive.key(keys.F5)
    while app.play.session is None:
        drive.frame()
    session = app.play.session
    for _ in range(60):
        session.update(1.0 / config.TPS_MAX + 1e-9)
    hitbox = session.engine.get_component(session.level.player.eid, "Hitbox")
    assert abs(hitbox.pos[0] - 8.5 * 48) <= 1
    assert abs(hitbox.pos[1] + app.model.player_size()[1] / 2 - 12 * 48) <= 1
    drive.key(keys.ESCAPE)
    window.close()
    drive.frame()
    assert app.should_close() and not app.failed


def _type_in(drive, id: str, text: str) -> None:
    drive.click_on(id)
    drive.ctrl("a")
    drive.type(text)
    drive.key(keys.ENTER)
    drive.frame()


def _choose(drive, id: str, row: int) -> None:
    drive.click_on(id)
    drive.frame()
    drive.click_on(f"{id}:list:{row}")
    drive.frame(2)


def test_journey_entities(app) -> None:
    """A new kind of entity walks between two points shown on the map."""
    drive = app.drive
    app.model.new_level("Essai", 40, 23, "Cave")
    app.model.paint({(x, 12): 0 for x in range(40)})
    drive.frame()
    drive.click_on("tab:entities")
    drive.frame()

    # a new type, with its image
    drive.click_on("type:TestAI")
    drive.frame()
    drive.scroll(-1)
    drive.move(*drive.rects["type:TestAI:script"].center)
    drive.scroll(-50)
    drive.frame()
    drive.click_on("type:TestAI:copy")
    drive.frame()
    drive.ctrl("a")
    drive.type("Garde")
    drive.click_on("dialog:0")
    drive.frame()
    image = Path("garde.png").absolute()
    image.write_bytes(cv2.imencode(".png", np.full((96, 48, 3), 200, np.uint8))[1].tobytes())
    app.ask_file = lambda title, extensions: image
    drive.move(*app._layout()[2].center)
    drive.scroll(50)
    drive.frame()
    drive.click_on("type:Garde:import")
    drive.frame()
    drive.click_on("dialog:0")
    drive.frame(2)
    drive.click_on("type:Garde:fit")
    drive.frame()
    assert app.model.blueprint("Garde")["overrides"]["Hitbox"] == {"width": 48, "height": 96}

    # on the map, faster, walking between two points
    drive.press(*drive.rects["type:Garde"].center)
    drive.move(*drive.screen(500, 500))
    drive.move(*drive.screen(500, 526))
    drive.release()
    drive.frame()
    assert app.model.hitbox(0) == (504, 528, 48, 96)
    _type_in(drive, "entity:0:speed", "120")
    for name, x in (("target1_x", 696), ("target2_x", 312)):
        drive.move(*app._layout()[2].center)
        drive.scroll(-50)
        drive.frame()
        drive.click_on(f"entity:0:point:{name}")
        drive.click(*drive.screen(x + 4, 520))
        drive.frame()
    script, args = app.model.behaviour(0)
    assert script == "patrol" and [args[k] for k in ("target1_x", "target1_y", "target2_x", "target2_y")] == [
        696, 528, 312, 528]
    drive.ctrl("s")
    assert not app.model.dirty and app.problems == []
    app.open_level("Tuto-1")
    drive.frame()
    app.open_level("Essai")
    drive.frame()
    assert app.model.hitbox(0) == (504, 528, 48, 96) and app.model.speed(0) == pytest.approx(120, abs=0.1)

    # play: it reaches both points
    drive.key(keys.F5)
    while app.play.session is None:
        drive.frame()
    session, xs = app.play.session, []
    for _ in range(round(9 * config.TPS_MAX)):
        session.update(1.0 / config.TPS_MAX + 1e-9)
        xs.append(session.engine.get_component(session.level.entities[0].eid, "Hitbox").pos[0])
    assert max(xs) >= 696 - 48 and min(xs) <= 312 + 48 and session.level.ai_errors == {}
    drive.key(keys.ESCAPE)


def test_opening_and_saving_changes_nothing(app) -> None:
    before = {p: p.read_bytes() for p in Path("assets").rglob("*.json")}
    app.open_level("Tests")
    app.drive.frame()
    app.drive.click_on("tab:entities")
    app.drive.frame()
    app.model.move_entities({1: (300, 300)})
    app.model.set_type_weight("TestAI", 30)
    app.undo()
    app.undo()
    app.save()
    assert {p: p.read_bytes() for p in Path("assets").rglob("*.json")} == before


def test_journey_behaviour(app) -> None:
    """A guard: a template with its points, one more action, a dialog, then the game."""
    drive = app.drive
    app.model.new_level("Essai", 40, 23, "Cave")
    app.model.paint({(x, 12): 0 for x in range(40)})
    drive.frame()
    drive.click_on("tab:entities")
    drive.frame()
    drive.click_on("type:TestAI")
    drive.frame()
    drive.press(*drive.rects["type:TestAI"].center)
    drive.move(*drive.screen(900, 500))
    drive.move(*drive.screen(900, 526))
    drive.release()
    drive.frame()

    def panel_end() -> None:
        drive.move(*app._layout()[2].center)
        drive.scroll(-50)
        drive.frame()

    # the template and its two points
    panel_end()
    names = [name for name, _ in behaviours(app)]
    _choose(drive, "entity:0:script", names.index("templates/garde"))
    assert app.problems and app.problems[0].blocking or app.check_in is not None
    for name, x in (("point_a_x", 1104), ("point_b_x", 744)):
        panel_end()
        drive.click_on(f"entity:0:point:{name}")
        drive.click(*drive.screen(x + 4, 520))
        drive.frame()

    # its actions, in a copy
    panel_end()
    drive.click_on("entity:0:edit")
    drive.frame()
    drive.ctrl("a")
    drive.type("Garde du pont")
    drive.click_on("dialog:0")
    drive.frame(2)
    assert app.blocks.name == "Garde du pont" and app.blocks.shown
    say = next(i for i, phrase in enumerate(COMMANDS) if phrase.name == "dialog")
    place = drive.rects["situation:0"]
    drive.press(*drive.rects[f"add:{say}"].center)
    drive.move(place.x + 60, place.bottom)
    drive.move(place.x + 60, place.bottom + 2)
    drive.release()
    drive.frame()
    assert [block.cmd for block in app.blocks.script.situations[0].blocks] == ["dialog", "move_to"]

    # what it says, written on the spot
    drive.click_on("block:0.0:name")
    drive.frame()
    drive.click_on(f"block:0.0:name:list:{len(app.dialogs)}")
    drive.frame(2)
    drive.type("halte")
    drive.click_on("dialog:0")
    drive.frame(2)
    drive.click_on("block:0.0:name:open")
    drive.frame()
    drive.click_on("speech:halte:halte:0")
    drive.type("Halte !")
    drive.key(keys.ENTER)
    drive.type("On ne passe pas.")
    drive.ctrl("s")
    drive.frame()
    assert not app.model.dirty and "On ne passe pas." in Path("assets/dialogs/halte.dlg").read_text(encoding="utf-8")

    app.open_level("Tuto-1")
    drive.frame()
    app.open_level("Essai")
    app.check_in = 0.0
    drive.frame(2)
    assert app.model.behaviour(0)[0] == "Garde du pont" and app.problems == []

    # it walks between its points, then speaks and runs after the player who comes close
    drive.key(keys.F5)
    while app.play.session is None:
        drive.frame()
    session, xs, said = app.play.session, [], []
    guard = session.engine.get_component(session.level.entities[0].eid, "Hitbox")
    player = session.engine.get_component(session.level.player.eid, "Hitbox")

    def run(seconds: float) -> None:
        for _ in range(round(seconds * config.TPS_MAX)):
            session.update(1.0 / config.TPS_MAX + 1e-9)
            xs.append(guard.pos[0])
            if session._dialog and session._dialog.active and session._dialog._lines:
                said.append(tuple(session._dialog._lines))

    run(10)
    assert max(xs) >= 1104 - 48 and min(xs) <= 744 + 48 and not said
    side = -150 if guard.pos[0] > 900 else 150
    player.pos = type(player.pos)(guard.pos[0] + side, 12 * 48 - app.model.player_size()[1] / 2)
    before = abs(guard.pos[0] - player.pos[0])
    run(5)
    assert set(said) == {("Halte !", "On ne passe pas.")} and session.level.ai_errors == {}
    assert abs(guard.pos[0] - player.pos[0]) < before - 50
    drive.key(keys.ESCAPE)


def test_every_script_and_dialog_comes_back_intact(app) -> None:
    files = [p for p in Path("assets").rglob("*") if p.suffix in (".ai", ".dlg")]
    before = {p: p.read_bytes() for p in files}
    app.open_level("Tests")
    app.dialog = None
    for name in app.scripts:
        app.open_script(name)
        app.drive.frame()
        if app.blocks.script is not None:
            app.blocks.add_situation()
            app.undo()
    for file, name in app.speech.rows:
        app.open_speech(file, name)
        app.drive.frame()
        if app.speech.speech is not None and app.speech.speech.blocks is None:
            app.speech.add_paragraph()
            app.undo()
    app.drive.frame()
    app.save()
    assert {p: p.read_bytes() for p in files} == before
