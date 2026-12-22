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
from game_libs.cinematic.script import wave
from game_libs.ecs_core.engine import Engine
from game_libs.geometry import Vector2
from game_libs.level.components import Camera, clamp_camera
from game_libs.level.sprite import SpriteSheet
from game_libs.rendering.level_renderer import LevelRenderer
from game_libs.rendering.entity_renderer import EntityRenderer
from game_libs.rendering.tilemap_renderer import TilemapRenderer

from .helpers_ecs import _tilemap

pytestmark = pytest.mark.gpu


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
    looks = {}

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


# ----- Zoom and shake ----- #
@pytest.mark.parametrize("zoom", [1, 1.7, 3])
@pytest.mark.parametrize("corner", [(0, 0), (99999, 99999)])
def test_a_shake_never_shows_outside_the_map(zoom, corner) -> None:
    tilemap = _tilemap(["." * 50] * 30)        # 2400 x 1440
    camera = Camera(Vector2(corner), (1920, 1080), zoom, 1.0)
    camera.pos = clamp_camera(camera.pos, camera.view_size(), tilemap)
    for t in range(200):
        camera.wave = wave(t / 20)
        center, scale = camera.shown()
        w, h = 960 / scale, 540 / scale
        assert center.x - w >= -1e-6 and center.y - h >= -1e-6
        assert center.x + w <= 2400 + 1e-6 and center.y + h <= 1440 + 1e-6


def test_a_still_camera_shows_what_it_did() -> None:
    center, scale = Camera(Vector2(960, 700), (1920, 1080)).shown()
    assert tuple(center) == (960, 700) and scale == 1


@pytest.fixture
def big(level):
    """The largest level, looked at from a place that is not whole."""
    LevelRenderer._last_camera = None
    level.camera.pos = clamp_camera(Vector2(1500.4, 700.6), level.camera.size, level.tilemap)
    yield level
    LevelRenderer._last_camera = None


def picture(dm, draw) -> np.ndarray:
    assert dm.begin_frame()
    draw(dm.gfx)
    dm.gfx.end()
    return dm.renderer.end_frame(capture=True)[..., :3].astype(int)


def test_without_zoom_the_picture_is_the_same(dm, big) -> None:
    def before(gfx) -> None:
        pos = big.camera.pos
        camera = Camera(Vector2(round(pos.x), round(pos.y)), big.camera.size)
        gfx.set_world_camera(*camera.rect.topleft)
        with gfx.world():
            TilemapRenderer.render(big.tilemap, gfx, camera)
            EntityRenderer.render(big, gfx, 1.0)

    assert np.array_equal(picture(dm, before), picture(dm, lambda gfx: LevelRenderer.render(gfx, big, 1.0)))


def test_the_middle_of_the_picture_is_enlarged(dm, big) -> None:
    """A mark in the middle is twice as large."""
    big.tilemap.grid = [[-1] * big.tilemap.width for _ in range(big.tilemap.height)]
    big.tilemap.parallax = []
    ts, x, y = big.tilemap.tileset.tile_size, big.tilemap.width // 2, big.tilemap.height // 2
    big.tilemap.grid[y][x] = 0
    TilemapRenderer.clear_cache()
    big.entities, big.player.sprite = [], None
    big.engine.absent.add(big.player.eid)
    big.camera.pos = Vector2((x + 0.5) * ts, (y + 0.5) * ts)
    widths = []
    for zoom in (1, 2):
        big.camera.zoom = zoom
        lit = np.nonzero(picture(dm, lambda gfx: LevelRenderer.render(gfx, big, 1.0)).sum(axis=2).max(axis=0) > 30)[0]
        widths.append(lit[-1] - lit[0] + 1)
        assert abs((lit[-1] + lit[0]) / 2 - 959.5) <= 2
    assert abs(widths[1] - 2 * widths[0]) <= 3 and widths[0] > 30
    assert LevelRenderer.shown[1] == 2
