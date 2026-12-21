# -*- coding: utf-8 -*-

"""
tests.test_assets_memory
___________________________________________________________________________________________________
Description:
    Assets built from data in memory (unsaved editor documents) instead of the files.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from copy import deepcopy

# import external modules
import pytest

# import game_libs
from game_libs.assets_registry import AssetsRegistry
from game_libs.ecs_core.engine import Engine

RAW = {"size": [2, 1], "bgm": "", "bgs": "", "tileset": "Cave", "tiles": [[0, -1]], "parallax": []}
IDLE = "page:\n    condition: True\n    commands:\n        idle\n"
BONJOUR = '<dialog "Lorem">\n<paragraph>\nBonjour\n</paragraph>\n</dialog>'


@pytest.fixture(autouse=True)
def forget_memory():
    yield
    AssetsRegistry.clear_memory()


@pytest.mark.gpu
def test_memory_replaces_file(dm) -> None:
    raw = deepcopy(RAW)
    AssetsRegistry.set_memory("tilemap", "tests", raw)
    tm = AssetsRegistry.load_tilemap("tests")
    assert (tm.width, tm.height) == (2, 1)
    tm.grid[0][0] = -1
    assert raw == RAW               # play never edits the document
    AssetsRegistry.clear_memory()
    assert AssetsRegistry.load_tilemap("tests").width == 70


@pytest.mark.gpu
def test_set_again_replaces_loaded(dm) -> None:
    AssetsRegistry.set_memory("tilemap", "tests", RAW)
    AssetsRegistry.load_tilemap("tests")
    AssetsRegistry.set_memory("tilemap", "tests", {**RAW, "size": [1, 1], "tiles": [[0]]})
    assert AssetsRegistry.load_tilemap("tests").width == 1


@pytest.mark.gpu
def test_memory_level_uses_memory_tilemap(dm) -> None:
    AssetsRegistry.load_level("Tests", Engine(), nav=False)     # cached with the file's map
    AssetsRegistry.set_memory("tilemap", "tests", RAW)
    assert AssetsRegistry.load_level("Tests", Engine(), nav=False).tilemap.width == 2


@pytest.mark.gpu
def test_level_uses_the_given_engine(dm) -> None:
    AssetsRegistry.load_level("Tests", Engine(), nav=False)
    engine = Engine()
    assert AssetsRegistry.load_level("Tests", engine, nav=False).engine is engine


def test_memory_ai_script() -> None:
    AssetsRegistry.set_memory("ai_script", "patrol", IDLE)
    assert AssetsRegistry.load_ai_script("patrol")["pages"][0]["commands"][0]["cmd"] == "idle"


def test_memory_dialog() -> None:
    AssetsRegistry.set_memory("dialog", "Lorem", BONJOUR)
    assert AssetsRegistry.load_dialog("Lorem").node.lines == ["Bonjour"]
    AssetsRegistry.clear_memory()
    assert AssetsRegistry.load_dialog("Lorem").node.lines != ["Bonjour"]


@pytest.mark.gpu
def test_level_without_nav(dm) -> None:
    assert AssetsRegistry.load_level("Tests", Engine(), nav=False).nav is None


@pytest.mark.gpu
def test_clear_cache_drops_spritesheets(dm) -> None:
    AssetsRegistry.load_spritesheet("player")
    AssetsRegistry.clear_cache()
    assert AssetsRegistry._spritesheets == {}
