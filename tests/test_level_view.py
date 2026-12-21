# -*- coding: utf-8 -*-

"""
tests.test_level_view
___________________________________________________________________________________________________
Description:
    Vectorised tile batches, tiles modified in place, and the level drawn in a zoomed view.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from random import Random
from statistics import median
from time import perf_counter

# import external modules
import numpy as np
import pytest

# import game_libs
from game_libs.assets_registry import AssetsRegistry
from game_libs.ecs_core.engine import Engine
from game_libs.geometry import Vector2
from game_libs.level.components import Camera, clamp_camera
from game_libs.level.tilemap import TilemapData
from game_libs.rendering import tilemap_renderer as tr
from game_libs.rendering.entity_renderer import EntityRenderer
from game_libs.rendering.level_renderer import LevelRenderer
from game_libs.rendering.tilemap_renderer import TileBatch, TilemapRenderer

from .helpers_ecs import _tilemap

gpu = pytest.mark.gpu


@pytest.fixture(autouse=True)
def forget():
    TilemapRenderer.clear_cache()
    yield
    AssetsRegistry.clear_memory()
    TilemapRenderer.clear_cache()


@pytest.fixture
def exact(dm):
    """Canvas following the window: Windows caps its height, a fixed canvas would be scaled."""
    dm.set_canvas(None)
    yield dm
    dm.set_canvas((1920, 1080))


def _reference_batch(tm):
    """The tile by tile construction the vectorised one replaced: (pos, uvs, tids, textures)."""
    ts = tm.tileset.tile_size
    half = ts // 2
    frames = max(len(t.graphics) for t in tm.tileset.tiles)
    pos, uvs, tids, textures = [], [], [], []
    for y, row in enumerate(tm.grid):
        for x, tid in enumerate(row):
            if tid == -1:
                continue
            tile = tm.tileset.tiles[tid]
            neighbors = tm.get_tile_neighbors(x, y)
            for i, corner in enumerate(("TL", "TR", "BL", "BR")):
                ox, oy = half * (i % 2), half * (i // 2)
                bits = sum(neighbors[b] << j for j, b in enumerate(tr.CORNER_NEIGHBORS[corner]))
                cx, cy = tr.AUTOTILEBITMASKS[tile.autotilebitmask][corner][tr.CORNER_BITMASK[bits]]
                sx, sy = cx * ts + ox, cy * ts + oy
                regions = [tile.graphics[f % len(tile.graphics)] for f in range(frames)]
                uvs.append([tr._uv(r, sx, sy, half) for r in regions])
                pos.append((x * ts + ox, y * ts + oy))
                tids.append(tid)
                textures.append(tile.graphics[0].texture.index)
    return (np.array(pos, np.float32), np.array(uvs, np.float32), np.array(tids),
            np.array(textures))


def _own_map(name: str) -> TilemapData:
    """A tilemap whose grid can be modified freely."""
    tm = AssetsRegistry.load_tilemap(name)
    return TilemapData("own", tm.width, tm.height, tm.tileset, "", "", [list(r) for r in tm.grid],
                       [])


@gpu
@pytest.mark.parametrize("name", ["tests", "Tuto-1", "Caves_parallax_falls"])
def test_vectorised_batch_matches_reference(dm, name) -> None:
    tm = AssetsRegistry.load_tilemap(name)
    pos, uvs, tids, textures = _reference_batch(tm)
    batch = TileBatch(tm)
    used = batch.tids >= 0
    assert np.array_equal(batch.sprites["pos"][used], pos)
    assert np.array_equal(batch.uvs[used], uvs)
    assert np.array_equal(batch.tids[used], tids)
    assert np.array_equal(batch.sprites["texture"][used], textures)


@gpu
def test_update_tiles_equals_rebuild(dm) -> None:
    tm = _own_map("Tuto-1")
    batch, rng = TileBatch(tm), Random(1)
    cells = [(0, 0), (tm.width - 1, tm.height - 1), (0, tm.height - 1)]
    cells += [(rng.randrange(tm.width), rng.randrange(tm.height)) for _ in range(200)]
    for x, y in cells:
        tm.grid[y][x] = rng.randrange(-1, len(tm.tileset.tiles))
        batch.update(tm, [(x, y)])
    fresh = TileBatch(tm)
    assert np.array_equal(batch.tids, fresh.tids)
    used = fresh.tids >= 0
    assert np.array_equal(batch.sprites[used], fresh.sprites[used])
    assert np.array_equal(batch.uvs[used], fresh.uvs[used])


def _draw(dm, tm) -> np.ndarray:
    assert dm.begin_frame()
    with dm.gfx.world():
        TilemapRenderer.render(tm, dm.gfx, Camera(Vector2(960, 540), (1920, 1080)))
    dm.gfx.end()
    return dm.renderer.end_frame(capture=True)[..., :3].copy()


@gpu
def test_update_tiles_changes_pixels(exact, dm) -> None:
    dm.gfx.set_world_camera(0, 0)
    tm = _own_map("tests")
    before = _draw(dm, tm)
    tm.grid[1][5] = -1
    assert np.array_equal(_draw(dm, tm), before)        # nothing said the grid changed
    TilemapRenderer.update_tiles(tm, [(5, 1)])
    after = _draw(dm, tm)
    TilemapRenderer.clear_cache()
    assert not np.array_equal(after, before)
    assert np.array_equal(after, _draw(dm, tm))


@gpu
def test_update_large_map_under_budget(dm) -> None:
    tileset = AssetsRegistry.load_tileset("Outside")
    tm = TilemapData("large", 300, 100, tileset, "", "", [[1] * 300 for _ in range(100)], [])
    dm.set_vsync(False)
    try:
        _draw(dm, tm)
        times = []
        for i in range(30):
            cells = [(20 + i + dx, 10 + dy) for dx in range(5) for dy in range(5)]
            assert dm.begin_frame()
            start = perf_counter()
            for x, y in cells:
                tm.grid[y][x] = 3
            TilemapRenderer.update_tiles(tm, cells)
            with dm.gfx.world():
                TilemapRenderer.render(tm, dm.gfx, Camera(Vector2(960, 540), (1920, 1080)))
            times.append(perf_counter() - start)
            dm.end_frame()
    finally:
        dm.set_vsync(True)
    assert median(times) < 0.016


@gpu
def test_same_name_other_object_rebuilds(dm) -> None:
    dm.gfx.set_world_camera(0, 0)
    tm = _own_map("tests")
    full = _draw(dm, tm)
    other = TilemapData("own", tm.width, tm.height, tm.tileset, "", "",
                        [[-1] * tm.width for _ in range(tm.height)], [])
    assert full.any() and not _draw(dm, other).any()


@gpu
def test_unknown_tile_is_not_drawn(dm) -> None:
    dm.gfx.set_world_camera(0, 0)
    tm = _own_map("tests")
    tm.grid = [[99] * tm.width for _ in range(tm.height)]
    assert not _draw(dm, tm).any()


@gpu
def test_view_matches_game_pixels(exact, dm) -> None:
    raw = AssetsRegistry._read("tilemap", "Tuto-1")
    AssetsRegistry.set_memory("tilemap", "Tuto-1", {**raw, "parallax": [
        {"type": "img", "path": "assets/wallpaperflare.com_wallpaper.jpg"}]})
    level = AssetsRegistry.load_level("Tuto-1", Engine(), nav=False)
    level.camera.pos = clamp_camera(Vector2(960, 700), level.camera.size, level.tilemap)
    LevelRenderer.update(level)
    assert dm.begin_frame()
    LevelRenderer.render(dm.gfx, level, 1.0)
    dm.gfx.end()
    game = dm.renderer.end_frame(capture=True)[..., :3].copy()

    target = dm.renderer.create_render_target(1000, 600)
    x, y = 300, 200
    view = Camera(Vector2(x + 500, y + 300), (1000, 600))
    assert dm.begin_frame()
    with dm.gfx.view(target, x, y, 1.0):
        TilemapRenderer.render(level.tilemap, dm.gfx, view, parallax_camera=level.camera)
        EntityRenderer.render(level, dm.gfx, 1.0)
    dm.gfx.draw_image(target, 0, 0)
    dm.gfx.end()
    got = dm.renderer.end_frame(capture=True)[:600, :1000, :3]
    top = int(level.camera.rect.y)
    assert np.array_equal(got, game[y - top:y - top + 600, x:x + 1000])


@gpu
@pytest.mark.parametrize("zoom, side", [(1.0, 10), (2.0, 20), (0.5, 5)])
def test_view_zoom_keeps_top_left(exact, dm, zoom, side) -> None:
    target = dm.renderer.create_render_target(400, 300)
    assert dm.begin_frame()
    with dm.gfx.view(target, 100, 50, zoom):
        dm.gfx.draw_rect((100, 50, 10, 10), (255, 255, 255))
    dm.gfx.draw_image(target, 0, 0)
    dm.gfx.end()
    lit = dm.renderer.end_frame(capture=True)[:300, :400, :3].any(-1)
    assert lit[:side, :side].all() and lit.sum() == side * side


@gpu
def test_view_restores_after_error(exact, dm) -> None:
    target = dm.renderer.create_render_target(64, 64)
    assert dm.begin_frame()
    with pytest.raises(RuntimeError):
        with dm.gfx.view(target, 0, 0, 1.0):
            raise RuntimeError
    dm.gfx.draw_rect((500, 500, 10, 10), (255, 255, 255))
    dm.gfx.end()
    assert dm.renderer.end_frame(capture=True)[505, 505, 0] == 255


def test_clamp_camera_small_map() -> None:
    tm = _tilemap(["." * 10] * 10)
    assert tuple(clamp_camera(Vector2(-5, 9999), (1920, 1080), tm)) == (240, 240)


def test_clamp_camera_inside_large_map() -> None:
    tm = _tilemap(["." * 100] * 50)
    assert tuple(clamp_camera(Vector2(0, 9999), (1920, 1080), tm)) == (960, 2400 - 540)
    assert tuple(clamp_camera(Vector2(2000, 1000), (1920, 1080), tm)) == (2000, 1000)


@gpu
def test_canvas_size_follows(dm) -> None:
    try:
        dm.set_canvas(None)
        assert dm.gfx.size == dm.renderer.logical_size == dm.window.framebuffer_size
        dm.set_canvas((1280, 720))
        assert dm.gfx.size == (1280, 720)
        assert dm.begin_frame()
        dm.end_frame()
        assert dm.gfx.size == (1280, 720)
    finally:
        dm.set_canvas((1920, 1080))
    assert dm.gfx.size == (1920, 1080)


@gpu
def test_cursor_can_stay_visible(dm, window, renderer) -> None:
    import pyvkgame as pv
    window.cursor_mode = pv.CursorMode.NORMAL
    dm.init(window, renderer, show_cursor=True)
    assert window.cursor_mode == pv.CursorMode.NORMAL
    dm.init(window, renderer)
    renderer.post_effects = []
    assert window.cursor_mode == pv.CursorMode.HIDDEN
