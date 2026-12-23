# -*- coding: utf-8 -*-

"""
tests.test_gfx
___________________________________________________________________________________________________
Description:
    Gfx drawing checked on captured frames (hidden window, 1920x1080 logical canvas).
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import game_libs
from game_libs.rendering.gfx import Gfx

pytestmark = pytest.mark.gpu
BLACK, RED, GREEN = (0, 0, 0), (255, 0, 0), (0, 255, 0)


@pytest.fixture
def gfx(renderer):
    renderer.post_effects = []
    return Gfx(renderer, (1920, 1080))


def frame(gfx, draw):
    """Draw one frame and return a pixel getter in logical coordinates."""
    rend = gfx.renderer
    assert rend.begin_frame()
    gfx.begin()
    gfx.fill(BLACK)
    draw()
    gfx.end()
    img = rend.end_frame(capture=True)
    vx, vy, vw, vh = rend.viewport
    return lambda x, y: tuple(img[int(vy + y * vh / 1080), int(vx + x * vw / 1920), :3])


def near(a, b, tol=3) -> bool:
    return all(abs(int(i) - int(j)) <= tol for i, j in zip(a, b))


def test_fill_and_rect(gfx) -> None:
    px = frame(gfx, lambda: gfx.draw_rect((100, 100, 200, 100), RED))
    assert near(px(200, 150), RED) and near(px(50, 50), BLACK)


def test_rect_outline(gfx) -> None:
    px = frame(gfx, lambda: gfx.draw_rect((100, 100, 200, 100), RED, thickness=4))
    assert near(px(101, 150), RED) and near(px(200, 150), BLACK)


def test_polygon_texture_triangle(gfx) -> None:
    tex, (ox, oy) = gfx.polygon_texture(((0, 0), (200, 0), (0, 200)), GREEN)
    px = frame(gfx, lambda: gfx.draw_image(tex, 500 + ox, 500 + oy))
    assert near(px(530, 530), GREEN) and near(px(690, 690), BLACK)


def test_text_returns_size(gfx, renderer) -> None:
    font = renderer.load_font("assets/fonts/Pixel Game.otf", 32)
    assert all(v > 0 for v in gfx.measure_text(font, "Shift"))
    sizes = []
    frame(gfx, lambda: sizes.append(gfx.draw_text(font, "Shift", 10, 10)))
    assert sizes[0][0] > 0 and sizes[0][1] > 0


def test_world_camera_offsets(gfx) -> None:
    def draw():
        gfx.set_world_camera(100, 100)
        with gfx.world():
            gfx.draw_rect((100, 100, 20, 20), RED)
    px = frame(gfx, draw)
    assert near(px(5, 5), RED) and near(px(105, 105), BLACK)


def test_ui_pass_not_affected_by_camera(gfx) -> None:
    def draw():
        gfx.set_world_camera(100, 100)
        with gfx.ui():
            gfx.draw_rect((100, 100, 20, 20), RED)
    px = frame(gfx, draw)
    assert near(px(105, 105), RED) and near(px(5, 5), BLACK)


def test_color_grade_identity(gfx, renderer) -> None:
    gfx.load_color_grade()
    renderer.post_effects = [gfx.color_grade]
    px = frame(gfx, lambda: gfx.draw_rect((0, 0, 400, 400), (120, 60, 200)))
    assert near(px(200, 200), (120, 60, 200))


def test_color_grade_luminosity(gfx, renderer) -> None:
    gfx.load_color_grade()
    gfx.color_grade["luminosity"] = 0.5
    renderer.post_effects = [gfx.color_grade]
    px = frame(gfx, lambda: gfx.draw_rect((0, 0, 400, 400), (200, 200, 200)))
    assert near(px(200, 200), (100, 100, 100))
