# -*- coding: utf-8 -*-

"""
tests.helpers_ecs
___________________________________________________________________________________________________
Description:
    Headless ECS helpers shared by the AI, physics and navigation tests: hand-made tilemaps,
    bodies with the usual physics components, AI entities and a minimal level.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
from types import SimpleNamespace
import textwrap

# import game_libs
from game_libs import config
from game_libs.ecs_core.engine import Engine
from game_libs.ecs_core.ai.components import AIPageLogic, decode_ai_script
from game_libs.header import ComponentTypes as C
from game_libs.level.tilemap import TileData, TilesetData, TilemapData

DT = 1.0 / 60.0
TILE = 48


def _tilemap(rows: list[str]) -> TilemapData:
    """Build a tilemap from text rows: '#' is a solid tile, '.' is empty."""
    tileset = TilesetData("test", [TileData(graphics=(), hitbox=1)], TILE)
    grid = [[0 if c == "#" else -1 for c in row] for row in rows]
    return TilemapData("test", len(rows[0]), len(rows), tileset, "", "", grid, [])


EMPTY = ["." * 20] * 10
FLOOR = ["." * 20] * 8 + ["#" * 20] + ["." * 20]


def _level(engine: Engine, rows: list[str] = EMPTY, player_pos=(900, 100),
           nav_folder=None, nav_dt: float = DT) -> SimpleNamespace:
    """Minimal level; with nav_folder it gets a navigation service caching graphs there."""
    player = _body(engine, *player_pos)
    level = SimpleNamespace(
        player=SimpleNamespace(eid=player),
        tilemap=_tilemap(rows),
        systems=list(config.SYSTEM_PRIORITY),
        nav=None, ai_errors={},
    )
    if nav_folder is not None:
        from game_libs.navigation.service import NavService
        level.nav = NavService(level.tilemap, nav_dt, str(nav_folder))
    return level


def _body(engine: Engine, x: float, y: float, controlled: bool = False) -> int:
    eid = engine.new_entity()
    for ctype, overrides in (
        (C.HITBOX, {"x": x, "y": y, "width": 48, "height": 48}),
        (C.VELOCITY, {}), (C.XDIRECTION, {"value": 1}), (C.WALK, {}), (C.STATE, {}),
        (C.PROPERTIES, {}), (C.JUMP, {}), (C.NEXTPOSITION, {"x": x, "y": y}),
        (C.MAPCOLLISION, {}), (C.MASS, {"value": 100}),
    ):
        engine.add_component(eid, ctype, overrides)
    if controlled:
        engine.add_component(eid, C.CONTROLLED, {})
    return eid


def _ai(engine: Engine, x: float, y: float, script: str, **args) -> int:
    eid = _body(engine, x, y)
    engine.add_component(eid, C.AI, {})
    engine.get_component(eid, C.AI).logic = AIPageLogic(decode_ai_script(textwrap.dedent(script), **args))
    return eid


def _tick(engine: Engine, level, eid: int, n: int = 1) -> None:
    ai = engine.get_component(eid, C.AI)
    for _ in range(n):
        ai.logic(eid, engine, level, DT, ai.runtime)
