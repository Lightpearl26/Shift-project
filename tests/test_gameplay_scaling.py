# -*- coding: utf-8 -*-

"""
tests.test_gameplay_scaling
___________________________________________________________________________________________________
Description:
    Gameplay rendering: native 1920x1080 canvas, sharp pixel art; with DLSS on, the same
    canvas goes through DLSS and the interface is drawn in a full-resolution UI layer.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import numpy as np
import pytest
import pyvkgame as pv

# import game_libs
from game_libs.assets_registry import AssetsRegistry
from game_libs.ecs_core.engine import Engine
from game_libs.managers.display import DisplayManager
from game_libs.rendering.level_renderer import LevelRenderer

pytestmark = pytest.mark.gpu


@pytest.fixture
def dm(window, renderer):
    DisplayManager.init(window, renderer)
    renderer.post_effects = []
    yield DisplayManager
    DisplayManager.leave_gameplay()
    DisplayManager.set_dlss(False)


def test_enter_gameplay_without_dlss_is_native(dm, monkeypatch) -> None:
    dm.set_dlss(True)
    monkeypatch.setattr(DisplayManager, "dlss_available", classmethod(lambda cls: False))
    dm.enter_gameplay()
    assert dm.renderer.scale_mode == pv.ScaleMode.FIT
    assert dm.renderer.logical_size == (1920, 1080) and dm.renderer.ui_layer is None


def test_dlss_keeps_full_canvas(dm, monkeypatch) -> None:
    """Never a reduced canvas: pixel art stays sharp and any window aspect is letterboxed."""
    dm.set_dlss(True)
    monkeypatch.setattr(DisplayManager, "dlss_available", classmethod(lambda cls: True))
    dm.enter_gameplay()
    assert dm.renderer.scale_mode == pv.ScaleMode.DLSS
    assert dm.renderer.logical_size == (1920, 1080) and dm.renderer.ui_layer is not None


def test_leave_gameplay_restores_fit(dm) -> None:
    dm.enter_gameplay()
    dm.leave_gameplay()
    assert dm.renderer.scale_mode == pv.ScaleMode.FIT
    assert dm.renderer.logical_size == (1920, 1080)
    assert dm.renderer.ui_layer is None


def _frame(dm, draw):
    assert dm.begin_frame()
    draw(dm.gfx)
    dm.gfx.end()
    return dm.renderer.end_frame(capture=True)


def test_world_units_preserved(dm) -> None:
    dm.enter_gameplay()

    def draw(gfx):
        gfx.set_world_camera(0, 0)
        with gfx.world():
            gfx.draw_rect((940, 520, 40, 40), (255, 0, 0))
    img = _frame(dm, draw)
    ys, xs = np.nonzero(img[..., 0] > 128)
    x, y, w, h = dm.renderer.viewport
    assert abs((xs.mean() - x) / w - 0.5) < 0.02 and abs((ys.mean() - y) / h - 0.5) < 0.02


def test_ui_layer_crisp_size(dm, monkeypatch) -> None:
    dm.set_dlss(True)
    monkeypatch.setattr(DisplayManager, "dlss_available", classmethod(lambda cls: True))
    dm.enter_gameplay()
    assert dm.renderer.ui_layer is not None
    assert dm.renderer.ui_layer.size == dm.window.framebuffer_size

    def draw(gfx):
        with gfx.ui():
            gfx.draw_rect((0, 0, 960, 1080), (0, 255, 0))
    img = _frame(dm, draw)
    x, y, w, h = dm.renderer.viewport
    assert img[y + h // 2, x + w // 4, 1] > 200 and img[y + h // 2, x + 3 * w // 4, 1] < 50


def test_dlss_reset_on_level_load(dm, monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(DisplayManager, "reset_history", classmethod(lambda cls: calls.append(1)))
    AssetsRegistry.load_level("Tuto-1", Engine())
    assert calls == [1]


# ----- DLSS motion vectors ----- #
@pytest.fixture
def dlss(dm, monkeypatch):
    dm.set_dlss(True)
    monkeypatch.setattr(DisplayManager, "dlss_available", classmethod(lambda cls: True))
    dm.enter_gameplay()
    return dm


def _motion_frame(dm, camera, things=()):
    """One frame with the world camera at camera, and things: (key, x, y, w, h)."""
    def draw(gfx):
        gfx.set_world_camera(*camera)
        with gfx.world():
            for thing in things:
                gfx.track_motion(*thing)
    _frame(dm, draw)


def _records(dm) -> np.ndarray:
    buffer, count = dm.renderer.motion_sprites
    return np.frombuffer(buffer.read(count * 32), np.float32).reshape(count, 8)


def _to_canvas(matrix, x, y) -> np.ndarray:
    clip = matrix @ np.array([x, y, 0, 1])
    return (clip[:2] / clip[3] * 0.5 + 0.5) * (1920, 1080)


def test_dlss_motion_follows_the_moving_camera(dlss) -> None:
    """The motion camera must be the one of each frame, not the one of the gameplay entry."""
    for x in (0, 8, 300):
        _motion_frame(dlss, (x, 5))
        assert np.allclose(_to_canvas(dlss.renderer.motion_view_proj, 500, 105),
                           (500 - x, 100), atol=0.01)
    _motion_frame(dlss, (100, 0, 2.0))      # zoomed around the centre of the canvas
    assert np.allclose(_to_canvas(dlss.renderer.motion_view_proj, 100 + 960 + 10, 540),
                       (980, 540), atol=0.01)
    assert dlss.renderer.motion_depth.size == (1920, 1080)


def test_dlss_motion_of_entities(dlss) -> None:
    """An entity followed by the camera does not move on screen; one standing still does."""
    _motion_frame(dlss, (0, 0), [("player", 900, 400, 50, 80), ("block", 300, 500, 64, 64)])
    _motion_frame(dlss, (8, 0), [("player", 908, 400, 50, 80), ("block", 300, 500, 64, 64)])
    records = {tuple(r[:4]): tuple(r[6:]) for r in _records(dlss)}
    assert records == {(900, 400, 950, 480): (0, 0), (292, 500, 356, 564): (8, 0)}


def test_dlss_motion_only_of_what_is_drawn(dlss) -> None:
    """The wall seen around a flying thing does not move with it: it was wiped in a square."""
    parts = ((10, 0, 20, 5), (0, 5, 40, 30))
    _motion_frame(dlss, (0, 0), [("sora", 100, 200, 48, 48, parts)])
    _motion_frame(dlss, (0, 0), [("sora", 106, 200, 48, 48, parts)])
    records = {tuple(r[:4]): tuple(r[6:]) for r in _records(dlss)}
    assert records == {(116, 200, 136, 205): (-6, 0), (106, 205, 146, 235): (-6, 0)}


def test_dlss_motion_of_a_still_thing_is_whole_unless_something_moves_there(dlss) -> None:
    """Nothing is lost by one rectangle for what stands still, but around it others are seen."""
    parts = ((0, 0, 48, 10), (20, 10, 8, 38))
    for x in (0, 6):
        _motion_frame(dlss, (0, 0), [("sora", 100 + x, 200, 48, 48), ("sign", 120, 200, 48, 48, parts),
                                     ("far", 500, 200, 48, 48, parts)])
    assert {tuple(r[:4]) for r in _records(dlss)} == {
        (106, 200, 154, 248), (120, 200, 168, 210), (140, 210, 148, 248), (500, 200, 548, 248)}


def test_the_parts_of_a_picture_cover_what_is_drawn(dm) -> None:
    sheet = AssetsRegistry.load_spritesheet("acolyte")
    for flipped in (False, True):
        seen = np.zeros((48, 48), int)
        for x, y, w, h in sheet.drawn((48, 0, 48, 48), flipped):
            seen[y:y + h, x:x + w] += 1
        drawn = sheet.alpha[0:48, 48:96] >= 128
        assert drawn.any() and not drawn.all()
        assert (seen == (drawn[:, ::-1] if flipped else drawn)).all()


def test_dlss_motion_forgets_absent_entities(dlss) -> None:
    """No vector for an entity seen for the first time or coming back."""
    _motion_frame(dlss, (0, 0), [("a", 10, 10, 5, 5)])
    assert dlss.renderer.motion_sprites is None
    _motion_frame(dlss, (0, 0))
    _motion_frame(dlss, (0, 0), [("a", 900, 10, 5, 5)])
    assert dlss.renderer.motion_sprites is None


def test_no_motion_data_without_dlss(dlss) -> None:
    _motion_frame(dlss, (0, 0), [("a", 10, 10, 5, 5)])
    _motion_frame(dlss, (0, 0), [("a", 12, 10, 5, 5)])
    dlss.leave_gameplay()
    r = dlss.renderer
    assert r.motion_view_proj is None and r.motion_depth is None and r.motion_sprites is None
    _motion_frame(dlss, (0, 0), [("a", 14, 10, 5, 5)])
    assert r.motion_view_proj is None and r.motion_sprites is None


def test_level_entities_are_tracked(dlss) -> None:
    """The level renderer gives the player's motion."""
    level = AssetsRegistry.load_level("Tests", Engine())
    for entity in level.entities:           # one without an image is not drawn
        entity.sprite = level.player.sprite
    for _ in range(2):
        _frame(dlss, lambda gfx: LevelRenderer.render(gfx, level, 1.0))
    assert len(_records(dlss)) == len(level.entities) + 1
