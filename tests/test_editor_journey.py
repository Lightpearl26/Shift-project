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
    image = Path("ciel été.png").absolute()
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
    assert data["tiles"][12] == [0] * 40 and data["parallax"][0]["path"] == "assets/parallax/ciel été.png"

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
