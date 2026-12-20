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
