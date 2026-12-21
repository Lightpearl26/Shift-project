# -*- coding: utf-8 -*-

"""
tests.test_editor_validation
___________________________________________________________________________________________________
Description:
    Problems found in the level being edited.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from pathlib import Path
from statistics import median
from time import perf_counter

# import external modules
import pytest

# import editor
from editor.model import EditorModel
from editor.storage import Storage
from editor.validation import Problem, check

from .helpers_editor import copy_project


@pytest.fixture
def root(tmp_path) -> Path:
    return copy_project(tmp_path)


@pytest.fixture
def model(root) -> EditorModel:
    """The level "Tests" with its own map, which has no problem."""
    model = EditorModel(Storage(root))
    model.open_level("Tests")
    return model


def _find(model, word: str) -> Problem:
    """The only problem whose message contains word."""
    found = [p for p in check(model) if word in p.message]
    assert len(found) == 1, [p.message for p in check(model)]
    return found[0]


# ----- Shipped levels ----- #
@pytest.mark.parametrize("name", Storage().names("level"))
def test_shipped_levels_not_blocking(name) -> None:
    model = EditorModel()
    model.open_level(name)
    assert [p.message for p in check(model) if p.blocking] == []


# ----- Maps ----- #
def test_unknown_tile(model) -> None:
    model.map.data["tiles"][2][3] = 999
    problem = _find(model, "tuile")
    assert problem == Problem(True, "Une tuile du décor n'existe pas dans « Cave ».", (168, 120))


def test_size_mismatch(model) -> None:
    model.map.data["tiles"].pop()
    assert _find(model, "taille").blocking


def test_tileset_missing(model) -> None:
    model.map.data["tileset"] = "nowhere"
    assert _find(model, "nowhere").blocking


def test_tileset_image_missing(model, root) -> None:
    file = model.storage.read("tileset", "Cave")["files"][0]
    (root / "assets/tilesets/graphics" / file).unlink()
    assert _find(model, file).blocking


@pytest.mark.parametrize("damage", ["{}", '{"tiles": 3}', "{"])
def test_tileset_damaged(model, root, damage) -> None:
    (root / "assets/tilesets/data/Cave.json").write_text(damage, encoding="utf-8")
    assert _find(model, "Cave").blocking


def test_background_image_missing(model) -> None:
    model.add_background({"type": "img", "path": "assets/parallax/x.png"})
    assert _find(model, "x.png") == Problem(True, "L'image de fond « x.png » est introuvable.")


def test_background_map_missing(model) -> None:
    model.map.data["parallax"].append({"type": "tilemap", "name": "nowhere"})
    assert _find(model, "nowhere").blocking


def test_background_unknown(model) -> None:
    model.map.data["parallax"].append({"type": "smoke"})
    assert _find(model, "fond").blocking


def test_background_loop(model) -> None:
    model.map.data["parallax"].append({"type": "tilemap", "name": "tests"})
    assert _find(model, "boucle").blocking


def test_background_map_is_checked_too(model) -> None:
    model.add_background({"type": "tilemap", "name": "Falls_test"})
    model.documents[("tilemap", "Falls_test")].data["tiles"][0][0] = 999
    problem = _find(model, "Falls_test")
    assert problem.blocking and problem.position is None        # not a place of the level


# ----- Entities ----- #
def test_entity_type_missing(model) -> None:
    model.level.data["entities"][0]["name"] = "ghost"
    problem = _find(model, "ghost")
    assert problem.blocking and problem.position == (487, 393)


def test_entity_image_missing(model, root) -> None:
    block = model.level.data["entities"][1]
    (root / "assets/sprites/cave_bricks.png").unlink()
    assert _find(model, "cave_bricks").blocking
    block["sprite"] = "nowhere"
    assert _find(model, "nowhere").blocking


def test_script_missing(model, root) -> None:
    (root / "assets/ai_scripts/patrol.ai").unlink()
    problem = _find(model, "patrol")
    assert problem.blocking and problem.position == (361, 392)


@pytest.mark.parametrize("text", ["page:\n    condition: ???\n    commands:\n        idle\n",
                                  "page:\n    commands:\n        idle\n"])
def test_script_unreadable(model, root, text) -> None:
    (root / "assets/ai_scripts/patrol.ai").write_text(text, encoding="utf-8")
    assert _find(model, "patrol").blocking


# ----- Warnings ----- #
def _solid_cell(model) -> tuple[int, int]:
    tiles = model.storage.read("tileset", "Cave")["tiles"]
    return next((x, y) for y, row in enumerate(model.map.data["tiles"])
                for x, tile in enumerate(row) if tile >= 0 and tiles[tile]["hitbox"])


def test_player_in_a_wall(model) -> None:
    assert not [p for p in check(model) if "joueur" in p.message]
    x, y = _solid_cell(model)
    model.move_player(x * 48 + 24, y * 48 + 24)
    assert _find(model, "joueur") == Problem(False, "Le joueur est dans un mur.",
                                             (x * 48 + 24, y * 48 + 24))


def test_touching_a_wall_is_not_being_inside(model) -> None:
    """Same rule as the game: edges that touch do not overlap."""
    for y in range(3, 6):
        for x in range(20, 23):
            model.map.data["tiles"][y][x] = -1
    model.move_player(20 * 48 + 24, 4 * 48 + 24)
    assert not [p for p in check(model) if "joueur" in p.message]


def test_outside_the_map(model) -> None:
    model.move_player(-100, 50)
    assert "hors de la carte" in _find(model, "joueur").message
    model.level.data["entities"][0]["overrides"]["Hitbox"]["y"] = 99999
    problem = _find(model, "TestAI_ifelse")
    assert not problem.blocking and "hors de la carte" in problem.message


def test_sounds_missing(model, root) -> None:
    model.set_map_field("bgm", "theme")
    model.set_map_field("bgs", "rain")
    assert not _find(model, "theme").blocking and not _find(model, "rain").blocking
    (root / "assets/audio/bgm").mkdir(parents=True)
    (root / "assets/audio/bgm/theme.ogg").write_bytes(b"")
    assert not [p for p in check(model) if "theme" in p.message]


def test_shared_map(model) -> None:
    model.open_level("Caves")
    problem = _find(model, "« temp »")
    assert not problem.blocking


def test_blocking_first(model) -> None:
    model.move_player(-100, 50)
    model.level.data["entities"][0]["name"] = "ghost"
    kinds = [p.blocking for p in check(model)]
    assert kinds == sorted(kinds, reverse=True) and set(kinds) == {True, False}


def test_check_300x100_under_20ms(model) -> None:
    model.new_level("Grand", 300, 100, "Cave")
    model.level.data["entities"] = [{"name": "TestAI", "overrides": {"Hitbox": {"x": 900, "y": 900}}}
                                    for _ in range(50)]
    model.paint({(x, y): 1 for y in range(60, 100) for x in range(300)})
    check(model)
    times = []
    for _ in range(5):
        start = perf_counter()
        check(model)
        times.append(perf_counter() - start)
    assert median(times) < 0.020
