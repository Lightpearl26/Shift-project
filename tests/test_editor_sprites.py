# -*- coding: utf-8 -*-

"""
tests.test_editor_sprites
___________________________________________________________________________________________________
Description:
    Importing the image of an entity: still, or animated from a sheet.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from pathlib import Path
import json

# import external modules
import cv2
import numpy as np
import pytest
from pyvkgame import keys

# import editor
from editor.storage import StorageError, sheet_problem

from .helpers_editor import snapshot

BLOCK = 1           # entity of the level "Tests"


def _sheet(width: int, height: int, count: int = 1) -> dict:
    return {"frame_width": width, "frame_height": height, "animation_nb_frames": count}


def test_sheet_problem() -> None:
    assert sheet_problem(192, 96, _sheet(48, 48, 4)) is None
    assert sheet_problem(192, 96, _sheet(192, 96)) is None
    assert "192" in sheet_problem(192, 96, _sheet(200, 48))
    assert "96" in sheet_problem(192, 96, _sheet(48, 97))
    assert sheet_problem(192, 96, _sheet(48, 48, 5))
    assert sheet_problem(192, 96, _sheet(0, 48)) and sheet_problem(192, 96, _sheet(48, 48, 0))


@pytest.fixture
def level(app):
    """The level "Tests", with a block selected."""
    app.open_level("Tests")
    app.drive.frame()
    app.select_entity(BLOCK)
    app.drive.frame()
    return app


def _disk(folder: str, width: int, height: int, *colors) -> Path:
    """An image "mob.png" outside the project, with one column per colour (blue, green, red)."""
    path = Path(folder).absolute() / "mob.png"
    path.parent.mkdir(exist_ok=True)
    image = np.zeros((height, width, 3), np.uint8)
    for i, color in enumerate(colors):
        image[:, width * i // len(colors):] = color
    path.write_bytes(cv2.imencode(".png", image)[1].tobytes())
    return path


def _import(app, path: Path | None) -> None:
    app.ask_file = lambda title, extensions: path
    app.drive.click_on(f"entity:{BLOCK}:import")
    app.drive.frame()


def _fill(app, id: str, text: str) -> None:
    app.drive.click_on(id)
    app.drive.ctrl("a")
    app.drive.type(text)
    app.drive.key(keys.TAB)


@pytest.mark.gpu
def test_still_image(level) -> None:
    _import(level, _disk("a", 64, 96, (0, 0, 255)))
    level.drive.click_on("dialog:0")
    level.drive.frame()
    assert level.dialog is None and level.model.sprite(BLOCK) == "mob"
    assert json.loads(Path("assets/sprites/mob.json").read_text(encoding="utf-8")) == {
        "name": "mob", "image": "mob.png", "frame_width": 64, "frame_height": 96,
        "animation_nb_frames": 1, "frame_duration": 0.15}
    assert "mob" in level.sprites


@pytest.mark.gpu
def test_sheet(level) -> None:
    red, green = (0, 0, 255), (0, 255, 0)
    _import(level, _disk("a", 192, 96, red, green, green, green))
    level.drive.click_on("sprite:animated")
    level.drive.frame()
    for name, value in (("frame_width", "48"), ("frame_height", "48"), ("animation_nb_frames", "4"),
                        ("frame_duration", "0,2")):
        _fill(level, f"sprite:{name}", value)
    level.drive.click_on("dialog:0")
    level.drive.frame()
    data = json.loads(Path("assets/sprites/mob.json").read_text(encoding="utf-8"))
    assert (data["frame_width"], data["animation_nb_frames"], data["frame_duration"]) == (48, 4, 0.2)
    level.viewport.zoom = 1
    level.viewport.center_on(*level.model.hitbox(BLOCK)[:2])
    level.drive.move(5, 5)
    x, y = (round(n) for n in level.drive.screen(*level.model.hitbox(BLOCK)[:2]))
    assert tuple(level.drive.image()[y, x]) == (255, 0, 0)      # only the first image


@pytest.mark.gpu
def test_impossible_sheet_is_refused(level) -> None:
    before = snapshot(Path("assets"))
    _import(level, _disk("a", 192, 96, (0, 0, 255)))
    level.drive.click_on("sprite:animated")
    level.drive.frame()
    _fill(level, "sprite:frame_width", "100")
    _fill(level, "sprite:animation_nb_frames", "4")
    level.drive.click_on("dialog:0")
    level.drive.frame()
    assert level.dialog is not None and level.dialog.error and snapshot(Path("assets")) == before


@pytest.mark.gpu
def test_same_name_twice(level) -> None:
    for folder, color in (("a", (0, 0, 255)), ("b", (255, 0, 0))):
        _import(level, _disk(folder, 48, 48, color))
        level.drive.click_on("dialog:0")
        level.drive.frame()
    assert level.model.sprite(BLOCK) == "mob-2"
    data = json.loads(Path("assets/sprites/mob-2.json").read_text(encoding="utf-8"))
    assert data["name"] == "mob-2" and data["image"] == "mob-2.png"
    assert Path("assets/sprites/mob.png").read_bytes() == Path("a/mob.png").read_bytes()


@pytest.mark.gpu
def test_not_an_image(level) -> None:
    before = snapshot(Path("assets"))
    path = Path("faux.png").absolute()
    path.write_text("pas une image", encoding="utf-8")
    _import(level, path)
    assert level.dialog is None and "faux.png" in level.message
    _import(level, None)
    assert level.dialog is None and snapshot(Path("assets")) == before


@pytest.mark.gpu
def test_cancel_copies_nothing(level) -> None:
    before = snapshot(Path("assets"))
    _import(level, _disk("a", 48, 48, (0, 0, 255)))
    level.drive.click_on("dialog:1")
    level.drive.frame()
    assert level.dialog is None and snapshot(Path("assets")) == before and not level.model.dirty


@pytest.mark.gpu
def test_failed_sheet_leaves_no_image(level, monkeypatch) -> None:
    before = snapshot(Path("assets"))

    def full(*args, **kwargs):
        raise StorageError("Disque plein.")

    monkeypatch.setattr(level.model.storage, "write", full)
    _import(level, _disk("a", 48, 48, (0, 0, 255)))
    level.drive.click_on("dialog:0")
    level.drive.frame()
    assert level.dialog.error == "Disque plein." and snapshot(Path("assets")) == before


@pytest.mark.gpu
def test_image_of_a_type(level) -> None:
    level.ask_file = lambda title, extensions: _disk("a", 48, 48, (0, 0, 255))
    level.select_type("TestAI")
    level.drive.frame()
    level.drive.click_on("type:TestAI:import")
    level.drive.frame()
    level.drive.click_on("dialog:0")
    level.drive.frame()
    assert level.model.blueprint("TestAI")["sprite"] == "mob" and level.model.sprite(2) == "mob"
