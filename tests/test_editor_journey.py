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
