# -*- coding: utf-8 -*-

"""
tests.test_nav_debug
___________________________________________________________________________________________________
Description:
    Navigation debug overlay: segments, edges and current AI paths drawn over the level.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import game_libs
from game_libs import config
from game_libs.assets_registry import AssetsRegistry
from game_libs.ecs_core.engine import Engine
from game_libs.managers.audio import AudioManager
from game_libs.managers.display import DisplayManager
from game_libs.navigation import nav_dt
from game_libs.rendering.level_renderer import LevelRenderer
from game_libs.rendering.tilemap_renderer import TilemapRenderer

pytestmark = pytest.mark.gpu


@pytest.fixture
def level(window, renderer, monkeypatch):
    monkeypatch.setattr(AudioManager, "play_se", classmethod(lambda cls, *a, **kw: None))
    DisplayManager.init(window, renderer)
    renderer.post_effects = []
    engine = Engine()
    lvl = AssetsRegistry.load_level("Tests", engine)
    TilemapRenderer.clear_cache()
    for _ in range(10):                 # let the AIs plan a path
        engine.update(lvl, nav_dt())
    LevelRenderer.update(lvl)
    return lvl


def _count_lines(monkeypatch, level) -> int:
    calls = []
    gfx = DisplayManager.gfx
    original = gfx.draw_line
    monkeypatch.setattr(gfx, "draw_line", lambda *a, **kw: (calls.append(a), original(*a, **kw)))
    assert DisplayManager.begin_frame()
    LevelRenderer.render(gfx, level, 0.0)
    gfx.end()
    DisplayManager.renderer.end_frame()
    monkeypatch.setattr(gfx, "draw_line", original)
    return len(calls)


def test_nav_debug_renders(monkeypatch, level) -> None:
    monkeypatch.setattr(config, "DEBUG_NAVGRAPH", False, raising=False)
    plain = _count_lines(monkeypatch, level)
    monkeypatch.setattr(config, "DEBUG_NAVGRAPH", True)
    with_debug = _count_lines(monkeypatch, level)
    segments = sum(len(g.segments) for g in level.nav._graphs.values())
    assert with_debug - plain >= segments > 0
