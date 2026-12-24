# -*- coding: utf-8 -*-

"""
tests.test_two_worlds_tiles
___________________________________________________________________________________________________
Description:
    Tiles for one of the two characters: they stop only Kael or only Sora, and only one sees them.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from dataclasses import replace

# import external modules
import numpy as np
import pytest

# import game_libs
from game_libs import partner, teleport
from game_libs.assets_registry import AssetsRegistry
from game_libs.geometry import Rect, Vector2
from game_libs.header import BOTH, KAEL, SORA, ComponentTypes as C
from game_libs.level.components import Camera
from game_libs.managers.event import KeyState
from game_libs.navigation.build import _portable
from game_libs.rendering.tilemap_renderer import TilemapRenderer

from .helpers_ecs import _tilemap
from .helpers_scene import CAVE_HERO, FLOOR_Y, HALF, pos, run
from .test_perils import hands, shared, sora        # noqa: F401 (hands: fixture)
from .test_pulse import named

COLUMN = 20                 # of the wall
LEFT = COLUMN * 48
OF_KAEL, OF_SORA = 1, 2     # tiles of small_map()


def small_map():
    """Three walls in the void: of both, of Kael, of Sora."""
    tilemap = _tilemap(["....."] * 3)
    plain = tilemap.tileset.tiles[0]
    tilemap.tileset.tiles = [plain, replace(plain, stops=KAEL), replace(plain, stops=SORA)]
    return tilemap


def with_wall(session, tile: int):
    """A wall across the prison, from the ceiling to the floor."""
    tilemap = session.level.tilemap
    plain = tilemap.tileset.tiles[0]
    tilemap.tileset = replace(tilemap.tileset, tiles=[plain, replace(plain, stops=KAEL), replace(plain, stops=SORA)])
    for row in tilemap.grid[1:-2]:
        row[COLUMN] = tile
    return session


# ----- The map ----- #
@pytest.mark.parametrize("tile, stopped", [(0, {KAEL, SORA}), (OF_KAEL, {KAEL}), (OF_SORA, {SORA})])
def test_every_question_of_the_map_says_for_whom(tile, stopped) -> None:
    tilemap = small_map()
    tilemap.grid[1][2] = tile
    beside = Rect(48, 48, 48, 48)
    for who in (KAEL, SORA):
        stops = who in stopped
        assert tilemap.colliderect(Rect(90, 60, 20, 20), who) == stops
        assert tilemap.free_steps(beside, "x", 1, 10, who) == (0 if stops else 10)
        assert tilemap.touch(beside, who)["right"] == stops
        assert tilemap.line_is_clear((60, 72), (200, 72), who) != stops
    assert tilemap.colliderect(Rect(90, 60, 20, 20)) == (KAEL in stopped)       # nobody named: Kael


def test_a_tile_says_who_it_is_for_in_its_tileset() -> None:
    for tile, stops, seen_by in (({}, BOTH, BOTH), ({"stops": "sora", "seen_by": "kael"}, SORA, KAEL),
                                 ({"stops": "tous", "seen_by": 3}, BOTH, BOTH)):
        assert _read(tile) == (stops, seen_by)


def _read(more: dict) -> tuple[str, str]:
    from game_libs.assets_registry import _who
    return _who(more, "stops"), _who(more, "seen_by")


def test_who_walks_finds_its_way_with_the_walls_of_kael() -> None:
    tilemap = small_map()
    tilemap.grid[2] = [OF_KAEL, OF_KAEL, OF_KAEL, OF_SORA, OF_SORA]
    sent = _portable(tilemap)                       # what another process receives
    assert [tile.stops for tile in sent.tileset.tiles] == [BOTH, KAEL, SORA]
    assert [sent._hitbox_at(x, 2) for x in range(5)] == [True, True, True, False, False]


# ----- In a level ----- #
@pytest.mark.gpu
@pytest.mark.parametrize("tile, kael_goes, sora_goes", [(0, False, False), (OF_KAEL, False, True), (OF_SORA, True, False)])
def test_a_wall_stops_only_its_own(hands, tile, kael_goes, sora_goes) -> None:
    session = with_wall(shared(sora(LEFT - 200), hero=(LEFT - 200, FLOOR_Y)), tile)
    hands.down, session.partner_keys = {"RIGHT"}, {"RIGHT": KeyState.HELD}
    run(session, 2.5)
    assert (pos(session, "player")[0] > LEFT + 48) == kael_goes
    assert (pos(session, "sora")[0] > LEFT + 48) == sora_goes
    assert kael_goes or pos(session, "player")[0] == LEFT - HALF


@pytest.mark.gpu
@pytest.mark.parametrize("tile, goes", [(OF_KAEL, False), (OF_SORA, True)])
def test_a_block_goes_where_kael_does(hands, tile, goes) -> None:
    session = with_wall(shared(sora(300), named("pushable_block", LEFT - 60), hero=(LEFT - 160, FLOOR_Y)), tile)
    hands.down = {"RIGHT"}
    run(session, 4)
    assert (pos(session, "it")[0] > LEFT + 24) == goes
    assert goes or pos(session, "it")[0] == LEFT - 24


@pytest.mark.gpu
def test_sora_comes_back_out_of_her_walls(hands) -> None:
    session = with_wall(shared(sora(300), hero=(LEFT + 24, FLOOR_Y)), OF_SORA)      # Kael stands in one
    for row in session.level.tilemap.grid[1:-2]:
        row[COLUMN - 1] = OF_SORA
    partner.rejoin(session.level, session.level.find("sora").eid)
    rect = session.engine.get_component(session.level.find("sora").eid, C.HITBOX).rect
    assert not session.level.tilemap.colliderect(rect, SORA) and rect.left > LEFT


@pytest.mark.gpu
def test_each_is_teleported_out_of_its_own_walls(hands) -> None:
    session = with_wall(shared(sora(300), hero=CAVE_HERO), OF_SORA)
    middle = (LEFT + 24, FLOOR_Y)
    teleport.place(session.level, session.level.player.eid, middle)
    assert pos(session, "player")[0] == middle[0]
    teleport.place(session.level, session.level.find("sora").eid, middle)
    assert abs(pos(session, "sora")[0] - middle[0]) >= 24 + 12


# ----- Seen ----- #
@pytest.mark.gpu
def test_only_one_sees_it(window, renderer) -> None:
    from game_libs.managers.display import DisplayManager as D
    D.init(window, renderer)
    renderer.post_effects = []
    tileset = AssetsRegistry.load_tileset("Cave")
    plain = tileset.tiles[0]
    tilemap = replace(_tilemap(["....."] * 5), name="two worlds")
    tilemap.tileset = replace(tileset, tiles=[plain, replace(plain, seen_by=KAEL), replace(plain, seen_by=SORA)])

    def drawn(viewer: str | None, row: list[int]) -> np.ndarray:
        tilemap.grid[2] = row
        TilemapRenderer.clear_cache()
        D.gfx.set_world_camera(0, 0)
        assert D.begin_frame()
        with D.gfx.world():
            TilemapRenderer.render(tilemap, D.gfx, Camera(Vector2(960, 540), (1920, 1080)), viewer=viewer)
        D.gfx.end()
        return D.renderer.end_frame(capture=True)[..., :3].copy()

    mixed = [0, -1, 1, -1, 2]
    pictures = {viewer: drawn(viewer, mixed) for viewer in (None, KAEL, SORA)}
    assert np.array_equal(pictures[KAEL], drawn(None, [0, -1, 1, -1, -1]))         # to the pixel: nothing betrays it
    assert np.array_equal(pictures[SORA], drawn(None, [0, -1, -1, -1, 2]))
    assert not np.array_equal(pictures[KAEL], pictures[None])
    TilemapRenderer.clear_cache()
