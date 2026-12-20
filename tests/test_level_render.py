# -*- coding: utf-8 -*-

"""
tests.test_level_render
___________________________________________________________________________________________________
Description:
    Assets as textures / atlas regions and the world renderers on real levels.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from time import perf_counter

# import external modules
import numpy as np
import pyvkgame as pv
import pytest

# import game_libs
from game_libs import config
from game_libs.assets_registry import AssetsRegistry
from game_libs.ecs_core.engine import Engine
from game_libs.level.sprite import SpriteSheet
from game_libs.managers.display import DisplayManager
from game_libs.rendering.level_renderer import LevelRenderer
from game_libs.rendering.tilemap_renderer import TilemapRenderer

pytestmark = pytest.mark.gpu


@pytest.fixture(scope="module")
def dm(window, renderer):
    DisplayManager.init(window, renderer)
    renderer.post_effects = []
    return DisplayManager


@pytest.fixture
def level(dm):
    lvl = AssetsRegistry.load_level("Tuto-1", Engine())
    TilemapRenderer.clear_cache()
    LevelRenderer.update(lvl)
    return lvl


def test_tileset_regions(dm) -> None:
    tileset = AssetsRegistry.load_tileset("Cave")
    for tile in tileset.tiles:
        w, h = config.AUTOTILING_SHAPES[tile.autotilebitmask]
        assert tile.graphics and all(isinstance(r, pv.Region) for r in tile.graphics)
        assert all(r.size == (w * tileset.tile_size, h * tileset.tile_size) for r in tile.graphics)


class _State:
    def has_any_flags(self, *flags) -> bool:
        return "MOVING" in flags


class _Engine:
    def get_component(self, eid, name):
        return _State()


def test_spritesheet_src() -> None:
    sheet = SpriteSheet("s", None, 32, 48, 4)
    sheet.current_frame[7] = 2
    assert sheet.get_frame(7, _Engine()) == (64, 48, 32, 48)


def test_tuto1_renders_nonblank(dm, level) -> None:
    assert dm.begin_frame()
    LevelRenderer.render(dm.gfx, level, 0.0)
    dm.gfx.end()
    img = dm.renderer.end_frame(capture=True)
    assert np.mean(np.any(img[..., :3] != 0, axis=-1)) > 0.10


def test_solid_rects_nonempty(level) -> None:
    rects = level.solid_rects()
    assert rects and all(r.w > 0 and r.h > 0 for r in rects)


def test_render_budget(dm, level) -> None:
    times = []
    for _ in range(60):
        assert dm.begin_frame()
        start = perf_counter()
        LevelRenderer.render(dm.gfx, level, 0.5)
        times.append(perf_counter() - start)
        dm.end_frame()
    assert sum(times) / len(times) < 0.004
