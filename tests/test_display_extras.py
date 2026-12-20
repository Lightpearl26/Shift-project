# -*- coding: utf-8 -*-

"""
tests.test_display_extras
___________________________________________________________________________________________________
Description:
    GPU post-process settings, screenshots and the FPS cap of the DisplayManager.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from time import perf_counter

# import external modules
import cv2
import pytest

# import game_libs
from game_libs import config
from game_libs.managers.display import DisplayManager

pytestmark = pytest.mark.gpu


@pytest.fixture
def dm(window, renderer):
    DisplayManager.init(window, renderer)
    yield DisplayManager
    DisplayManager.set_vsync(True)
    DisplayManager.set_fps_cap(0)


def test_screenshot_written(dm, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(config, "SCREENSHOTS_FOLDER", str(tmp_path))
    path = dm.screenshot()
    assert dm.begin_frame()
    dm.gfx.fill((255, 0, 0))
    dm.end_frame()
    img = cv2.imread(str(path))
    assert img is not None and img.shape[:2] == dm.window.framebuffer_size[::-1]


def _ticks(dm, n: int = 30) -> float:
    dm.tick()
    start = perf_counter()
    for _ in range(n):
        dm.tick()
    return perf_counter() - start


def test_fps_cap_when_vsync_off(dm) -> None:
    dm.set_vsync(False)
    dm.set_fps_cap(60)
    assert _ticks(dm) >= 0.45


def test_no_cap_when_vsync_on(dm) -> None:
    dm.set_vsync(True)
    dm.set_fps_cap(60)
    assert _ticks(dm) < 0.1


def test_colorblind_setting_applied(dm) -> None:
    dm.set_colorblind_mode("tritanopia")
    assert dm.gfx.color_grade["colorblind_mode"] == 3
    dm.set_colorblind_mode("none")
