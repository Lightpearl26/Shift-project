# -*- coding: utf-8 -*-

"""
tests.test_held_entities
___________________________________________________________________________________________________
Description:
    Entities held by a scene (nothing moves them, they still stop the others) or absent from the
    level, their ids, and the map each level has for itself.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import json
from pathlib import Path

# import external modules
import numpy as np
import pytest

# import game_libs
from game_libs import config
from game_libs.assets_registry import AssetsRegistry
from game_libs.ecs_core.engine import Engine
from game_libs.geometry import Vector2
from game_libs.header import ComponentTypes as C
from game_libs.managers.event import KeyState
from game_libs.rendering.entity_renderer import EntityRenderer

from .helpers_ecs import DT, FLOOR, _ai, _body, _level
from .helpers_editor import FROZEN

gpu = pytest.mark.gpu
LEVELS = FROZEN / "levels"
WALK = "page:\n    condition: True\n    commands:\n        move_right 400\n"


def pos(engine: Engine, eid: int) -> tuple[float, float]:
    return tuple(engine.get_component(eid, C.HITBOX).pos)


def run(engine: Engine, level, ticks: int = 60) -> None:
    for _ in range(ticks):
        engine.update(level, DT)


def test_a_held_entity_does_not_move() -> None:
    engine = Engine()
    level = _level(engine)
    walker, flyer = _ai(engine, 200, 100, WALK), _body(engine, 500, 100, controlled=True)
    engine.get_component(flyer, C.CONTROLLED).key_state = {"RIGHT": KeyState.HELD, "JUMP": KeyState.PRESSED}
    engine.held |= {walker, flyer}
    level.systems.remove("animation_system")
    run(engine, level)
    assert pos(engine, walker) == (200, 100) and pos(engine, flyer) == (500, 100)
    engine.held.clear()
    run(engine, level, 5)
    assert pos(engine, flyer)[1] > 100


def falling_on(engine: Engine, level) -> tuple[int, int]:
    """(entity falling, entity below it)"""
    low, high = _body(engine, 300, 300), _body(engine, 300, 200)
    for eid in (low, high):
        engine.add_component(eid, C.ENTITYCOLLISION, {})
    level.systems.remove("animation_system")
    return high, low


def test_a_held_entity_is_still_an_obstacle() -> None:
    engine = Engine()
    level = _level(engine, FLOOR)
    high, low = falling_on(engine, level)
    engine.held.add(low)
    run(engine, level, 40)
    assert pos(engine, low) == (300, 300)
    assert 245 <= pos(engine, high)[1] <= 255


def test_an_absent_entity_is_crossed() -> None:
    engine = Engine()
    level = _level(engine, FLOOR)
    high, low = falling_on(engine, level)
    engine.absent.add(low)
    run(engine, level, 60)
    assert pos(engine, low) == (300, 300)
    assert pos(engine, high)[1] == 8 * 48 - 24


def test_reset_forgets_who_is_held() -> None:
    engine = Engine()
    engine.held.add(3)
    engine.absent.add(4)
    engine.reset()
    assert not engine.held and not engine.absent


def test_a_held_camera_does_not_follow() -> None:
    from game_libs.ecs_core.systems import camera_system
    from game_libs.level.components import Camera
    engine = Engine()
    level = _level(engine, ["." * 100] * 60, player_pos=(2000, 1500))
    engine.add_component(level.player.eid, C.CAMERAFOLLOW, {})
    level.camera = Camera(Vector2(1200, 1000), (640, 480))
    level.camera_held = True
    camera_system(engine, level, DT)
    assert tuple(level.camera.pos) == (1200, 1000)
    level.camera_held = False
    camera_system(engine, level, DT)
    assert tuple(level.camera.pos) != (1200, 1000)


# ----- Loaded levels ----- #
@pytest.fixture
def loaded(dm):
    """load(entities) builds the level "Tests" with these entities."""
    raw = AssetsRegistry._read("level", "Tests")

    def load(*entities: dict, **more):
        AssetsRegistry.set_memory("level", "Tests", {**raw, "entities": list(entities), **more})
        return AssetsRegistry.load_level("Tests", Engine(), nav=False)

    yield load
    AssetsRegistry.clear_memory()
    AssetsRegistry.clear_cache()


@gpu
def test_entities_are_found_by_id(loaded) -> None:
    level = loaded({"name": "pushable_block", "id": "e7"}, {"name": "pushable_block"}, cinematic="intro")
    assert level.find("e7") is level.entities[0]
    assert level.find("player") is level.player
    assert level.find("e8") is None and level.find("") is None
    assert level.entities[1].id == ""
    assert level.cinematic == "intro"


@gpu
def test_the_map_of_a_level_is_its_own(loaded) -> None:
    level = loaded()
    grid, before = level.tilemap.grid, [row[:] for row in level.tilemap.grid]
    grid[0][0] = 0 if grid[0][0] == -1 else -1
    assert loaded().tilemap.grid == before
    assert AssetsRegistry.load_tilemap("tests").grid == before


@gpu
@pytest.mark.parametrize("name", sorted(p.stem for p in LEVELS.glob("*.json")))
def test_levels_without_ids_load_as_before(loaded, name) -> None:
    AssetsRegistry.set_memory("level", name, json.loads((LEVELS / f"{name}.json").read_text(encoding="utf-8")))
    level = AssetsRegistry.load_level(name, Engine(), nav=False)
    assert level.player.id == "player" and level.cinematic == ""
    assert all(entity.id == "" for entity in level.entities)


@gpu
def test_an_absent_entity_is_not_drawn(dm, loaded) -> None:
    def image(level) -> np.ndarray:
        dm.begin_frame()
        with dm.gfx.world():
            dm.gfx.set_world_camera(0, 0)
            EntityRenderer.render(level, dm.gfx, 1.0, bare=True)
        dm.gfx.end()
        return dm.renderer.end_frame(capture=True)[..., :3]

    box = {"name": "pushable_block", "sprite": None,
           "overrides": {"Hitbox": {"x": 500, "y": 400, "width": 90, "height": 90}}}
    empty, level = image(loaded()), loaded(box)
    EntityRenderer._last_pos.clear()
    assert (image(level) != empty).any()
    level.engine.absent.add(level.entities[0].eid)
    assert (image(level) == empty).all()
