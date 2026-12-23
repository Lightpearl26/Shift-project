# -*- coding: utf-8 -*-

"""
tests.test_scenery
___________________________________________________________________________________________________
Description:
    The light of the torches, that walls and bodies stop, the puddles and what drips in them, in
    the level « Lumiere ».
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from time import perf_counter

# import external modules
import numpy as np
import pytest

# import game_libs
from game_libs.assets_registry import AssetsRegistry
from game_libs.ecs_core.engine import Engine
from game_libs.geometry import Rect, Vector2
from game_libs.header import ComponentTypes as C
from game_libs.rendering import scenery
from game_libs.rendering.level_renderer import LevelRenderer
from game_libs.rendering.tilemap_renderer import TilemapRenderer

pytestmark = pytest.mark.gpu
TORCH = (24 * 48 + 24, 15 * 48 + 16)        # the one above the water
VIEW = (240, 160, 1920, 1080)


@pytest.fixture
def level(dm, monkeypatch):
    monkeypatch.setattr(scenery, "perf_counter", lambda: 0.5)       # the drop still hangs
    level = AssetsRegistry.load_level("Lumiere", Engine())
    TilemapRenderer.clear_cache()
    level.camera.pos = Vector2(1200, 700)
    LevelRenderer.forget()
    yield level
    LevelRenderer.forget()


def seen(dm, level) -> np.ndarray:
    """The picture, its first pixel being the place VIEW of the level."""
    LevelRenderer.forget()
    LevelRenderer.update(level)
    assert dm.begin_frame()
    LevelRenderer.render(dm.gfx, level, 1.0)
    dm.gfx.end()
    return dm.renderer.end_frame(capture=True)[..., :3].astype(float)


def around(img: np.ndarray, x: float, y: float, size: int = 20) -> float:
    """How bright the level is around a place."""
    scale = img.shape[0] / 1080
    left = (img.shape[1] - 1920 * scale) / 2
    px, py = round((x - VIEW[0]) * scale + left), round((y - VIEW[1]) * scale)
    return float(img[py - size:py + size, px - size:px + size].mean())


def move(level, x: float, y: float) -> None:
    level.engine.get_component(level.player.eid, C.HITBOX).pos = Vector2(x, y)


def dark(level, monkeypatch) -> None:
    monkeypatch.setattr(scenery, "torches", lambda *_: [])
    monkeypatch.setattr(scenery, "shining", lambda *_: [])


def sora(level, x: float, y: float) -> int:
    """Put Sora there."""
    eid = level.find("acolyte").eid
    level.engine.get_component(eid, C.HITBOX).pos = Vector2(x, y)
    return eid


def color(img: np.ndarray, x: float, y: float) -> np.ndarray:
    scale = img.shape[0] / 1080
    px, py = round((x - VIEW[0]) * scale + (img.shape[1] - 1920 * scale) / 2), round((y - VIEW[1]) * scale)
    return img[py - 8:py + 8, px - 8:px + 8].mean((0, 1))


def test_a_torch_lights_the_wall_around(dm, level, monkeypatch) -> None:
    lit = seen(dm, level)
    dark(level, monkeypatch)
    unlit = seen(dm, level)
    near, far = ((around(lit, TORCH[0] + dx, TORCH[1]) - around(unlit, TORCH[0] + dx, TORCH[1])) for dx in (80, 250))
    assert near > far > 1
    assert abs(around(lit, TORCH[0], 300) - around(unlit, TORCH[0], 300)) < 1       # inside the ceiling


def test_a_wall_stops_the_light(dm, level, monkeypatch) -> None:
    monkeypatch.setattr(scenery, "torches", lambda *_: [scenery.Torch(700, 600, 460, (1, 0.5, 0.2))])
    lit = seen(dm, level)
    dark(level, monkeypatch)
    unlit = seen(dm, level)
    before, behind = (around(lit, x, 600) - around(unlit, x, 600) for x in (560, 900))     # the pillar is at 768
    assert before > 5 and behind < 1


def test_a_body_leaves_a_shadow_away_from_the_torch(dm, level) -> None:
    move(level, 2600, 888)
    free = seen(dm, level)
    move(level, 1000, 888)
    img = seen(dm, level)
    assert around(img, 970, 896, 8) < around(free, 970, 896, 8) - 2         # behind
    assert abs(around(img, 1080, 888, 8) - around(free, 1080, 888, 8)) < 1   # on the side of the torch


def entity_picture(level) -> tuple[int, int]:
    """Where the picture of the hero starts."""
    engine, eid = level.engine, level.player.eid
    hitbox = engine.get_component(eid, C.HITBOX)
    across, down = level.player.sprite.offset(eid, engine, hitbox.size, engine.get_component(eid, C.XDIRECTION).value < 0)
    return hitbox.rect.left + across, hitbox.rect.top + down


def test_kael_stops_the_light_with_his_silhouette_not_his_hitbox(level) -> None:
    move(level, 1000, 888)
    engine, eid = level.engine, level.player.eid
    size = engine.get_component(eid, C.HITBOX).rect.size
    LevelRenderer.update(level)
    engine.get_component(eid, C.XDIRECTION).value = 1
    kael = scenery.bodies(level, 1.0)[1][-1]
    box = engine.get_component(eid, C.HITBOX).rect
    assert box.left < kael.left and kael.right < box.right and kael.w <= 24 and kael.bottom == box.bottom
    assert abs(kael.centerx - box.centerx) <= 2         # drawn in the middle of it, the feet on the floor
    engine.get_component(eid, C.XDIRECTION).value = -1
    assert scenery.bodies(level, 1.0)[1][-1].left - box.left == box.right - kael.right
    state = engine.get_component(eid, C.STATE)
    assert entity_picture(level) == (box.centerx - 24, box.bottom - 48)
    state.add_flag("WALL_SLIDING")                      # his hand is on the wall, not in it
    assert entity_picture(level)[0] == box.left
    engine.get_component(eid, C.XDIRECTION).value = 1
    assert entity_picture(level)[0] + 48 == box.right
    state.remove_flag("WALL_SLIDING")
    assert engine.get_component(eid, C.HITBOX).rect.size == size        # the game keeps its own
    assert scenery.bodies(level, 1.0)[1][0].w == 96                         # a block is as wide as it looks


def test_sora_lights_in_blue_green(dm, level, monkeypatch) -> None:
    monkeypatch.setattr(scenery, "torches", lambda *_: [])
    eid = sora(level, 1500, 600)
    lit = color(seen(dm, level), 1560, 600)
    level.engine.get_component(eid, C.STATE).add_flag("FREEZED")
    asleep = color(seen(dm, level), 1560, 600)
    dark(level, monkeypatch)
    unlit = color(seen(dm, level), 1560, 600)
    red, green, blue = lit - unlit
    assert green > red + 3 and blue > red + 3
    assert (asleep - unlit).sum() < (lit - unlit).sum() / 2


def test_the_halo_of_sora_is_not_in_her_image(dm, level, monkeypatch) -> None:
    sora(level, 1500, 600)
    halo = color(seen(dm, level), 1524, 600)
    monkeypatch.setattr(scenery, "_draw_halos", lambda *_: None)
    assert color(seen(dm, level), 1524, 600)[1] < halo[1] - 10
    (torch,) = scenery.shining(level, VIEW, 1.0)
    assert torch.halo > 0 and (torch.x, torch.y) == (1500, 600)


def test_the_shadow_of_sora_is_blue_green(dm, level, monkeypatch) -> None:
    torch = scenery.Torch(1176, 736, 460, (1.0, 0.41, 0.1))
    monkeypatch.setattr(scenery, "torches", lambda *_: [torch])
    move(level, 2600, 888)
    sora(level, 1280, 736)
    behind = color(seen(dm, level), 1370, 736)
    monkeypatch.setattr(scenery, "VEIL", 0.0)
    without = color(seen(dm, level), 1370, 736)
    assert behind[0] < without[0] - 2 and behind[2] > without[2]


def test_the_light_goes_through_a_grille(level) -> None:
    tiles = level.tilemap.tileset.tiles
    assert tiles[1].hitbox and tiles[1].see_through and not tiles[0].see_through and tiles[5].light


def test_only_the_torches_that_reach_the_view_count(level) -> None:
    assert len(scenery.torches(level, VIEW)) == 4
    assert len(scenery.torches(level, (0, 160, 800, 1080))) == 2
    assert scenery.torches(level, (0, -3000, 1920, 1080)) == []


def test_nobody_shades_the_flame_they_stand_before(level) -> None:
    torch = scenery.Torch(100, 100, 300, (1, 1, 1))
    assert scenery._shade(torch, [Rect(80, 80, 48, 48)]) == 0
    assert scenery._shade(torch, [Rect(400, 80, 48, 48)]) == scenery.SHADE


def test_the_water_shows_who_stands_over_it(dm, level) -> None:
    move(level, 2600, 888)
    free = seen(dm, level)
    move(level, 1130, 888)
    img = seen(dm, level)
    assert abs(around(img, 1130, 926, 8) - around(free, 1130, 926, 8)) > 5
    assert abs(around(img, 1130, 980, 8) - around(free, 1130, 980, 8)) < 1      # under the water


# ----- Drops ----- #
def test_a_drop_hangs_falls_then_lands() -> None:
    assert scenery.drop(0.5, 2.2, 400)[0] == 0
    gone, landed = scenery.drop(1.2, 2.2, 400)
    assert 0 < gone < 400 and landed < 0
    gone, landed = scenery.drop(2.0, 2.2, 400)
    assert gone == 400 and landed > 0
    assert scenery.drop(2.2 + 1.2, 2.2, 400) == pytest.approx(scenery.drop(1.2, 2.2, 400))


def test_a_drop_falls_to_the_water_or_to_the_ground(level) -> None:
    (_, leak), = scenery._boxes(level, C.LEAK)
    (_, water), = scenery._boxes(level, C.WATER)
    assert scenery.landing(level, leak) == water.top == 19 * 48
    assert scenery.landing(level, Rect(31 * 48, 486, 24, 12)) == 17 * 48         # on the step
    rings = scenery._rings(level, water, 2.1)
    assert rings[0] == leak.centerx - water.left and rings[1] >= 0
    assert rings[2] == pytest.approx(rings[1] + 2.2)


def test_the_scenery_does_not_slow_the_game(dm, level) -> None:
    times = []
    for _ in range(60):
        assert dm.begin_frame()
        start = perf_counter()
        LevelRenderer.render(dm.gfx, level, 0.5)
        times.append(perf_counter() - start)
        dm.end_frame()
    assert sorted(times)[30] < 0.004
