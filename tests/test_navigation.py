# -*- coding: utf-8 -*-

"""
tests.test_navigation
___________________________________________________________________________________________________
Description:
    Entity pathfinding: walkable segments, simulated edges, cache, A*, prediction, path following.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import game_libs
from game_libs.ecs_core import physics
from game_libs.ecs_core.engine import Engine
from game_libs.geometry import Vector2
from game_libs.header import ComponentTypes as C
from game_libs.navigation.build import build_navgraph
from game_libs.navigation.graph import find_segments, make_points, NavGraph
from tests.helpers_ecs import TILE, _tilemap, _body

DT = 1.0 / 20.0
# s per graph on a 70x40 map without cache: a level with two AI profiles loads in under 5 s
BUILD_BUDGET = 2.5
EMPTY_ROW = "." * 20


def _rows(**solid) -> list[str]:
    """10x20 map with a full floor on row 8; solid={'r5': (6, 10)} adds tiles on row 5, cols 6..10."""
    rows = [EMPTY_ROW] * 8 + ["#" * 20, EMPTY_ROW]
    for key, (c0, c1) in solid.items():
        r = int(key[1:])
        rows[r] = rows[r][:c0] + "#" * (c1 - c0 + 1) + rows[r][c1 + 1:]
    return rows


def _template(mass: float = 60.0) -> physics.Body:
    """Physics body of a 48x48 entity (mass 60 jumps about 160 px high)."""
    engine = Engine()
    eid = _body(engine, 0, 0, controlled=True)
    engine.get_component(eid, C.MASS).value = mass
    return physics.Body.from_engine(engine, eid)


def _seg(graph: NavGraph, row: int):
    return next(s for s in graph.segments if s.row == row)


def _graph(rows: list[str]) -> NavGraph:
    segments = find_segments(_tilemap(rows), (48, 48))
    return NavGraph(TILE, (48, 48), segments, make_points(segments, TILE), {}, 300.0)


# ----- Segments ----- #
def test_find_segments_floor_and_platform() -> None:
    segments = find_segments(_tilemap(_rows(r5=(6, 10))), (48, 48))
    spans = sorted((s.row, s.x0, s.x1) for s in segments)
    assert spans == [(5, 6, 10), (8, 0, 19)]
    floor = next(s for s in segments if s.row == 8)
    assert floor.y == 8 * TILE - 24


def test_segment_needs_headroom() -> None:
    segments = find_segments(_tilemap(_rows(r7=(3, 4))), (48, 48))
    floor = sorted((s.x0, s.x1) for s in segments if s.row == 8)
    assert floor == [(0, 2), (5, 19)]


def test_tall_body_needs_more_headroom() -> None:
    segments = find_segments(_tilemap(_rows(r6=(3, 4))), (48, 96))
    assert sorted((s.x0, s.x1) for s in segments if s.row == 8) == [(0, 2), (5, 19)]


def test_points_are_tile_centers() -> None:
    graph = _graph(_rows(r5=(6, 10)))
    plat = next(s for s in graph.segments if s.row == 5)
    xs = [x for seg, x in graph.points if seg == plat.id]
    assert xs == [c * TILE + TILE / 2 for c in range(6, 11)]


# ----- Localisation ----- #
def test_segment_at_standing_body() -> None:
    graph = _graph(_rows(r5=(6, 10)))
    plat = next(s for s in graph.segments if s.row == 5)
    assert graph.segment_at(Vector2(8 * TILE, plat.y)) == plat.id
    assert graph.segment_at(Vector2(8 * TILE, plat.y - 30)) is None


def test_segment_at_body_overhanging_an_edge() -> None:
    graph = _graph(_rows(r5=(6, 10)))
    plat = next(s for s in graph.segments if s.row == 5)
    assert graph.segment_at(Vector2(11 * TILE + 10, plat.y)) == plat.id


def test_project_point_in_air_lands_on_segment_below() -> None:
    graph = _graph(_rows(r5=(6, 10)))
    plat = next(s for s in graph.segments if s.row == 5)
    floor = next(s for s in graph.segments if s.row == 8)
    assert graph.project(Vector2(8 * TILE, 2 * TILE)) == plat.id
    assert graph.project(Vector2(2 * TILE, 2 * TILE)) == floor.id
    assert graph.project(Vector2(8 * TILE, 7 * TILE)) == floor.id


def test_project_falls_back_to_nearest_segment() -> None:
    rows = [EMPTY_ROW] * 10
    rows[5] = "......#####........."
    graph = _graph(rows)
    assert graph.project(Vector2(17 * TILE, 8 * TILE)) == graph.segments[0].id


def test_nearest_point_and_point_pos() -> None:
    graph = _graph(_rows(r5=(6, 10)))
    plat = next(s for s in graph.segments if s.row == 5)
    pid = graph.nearest_point(plat.id, 9 * TILE + 3)
    assert graph.point_pos(pid) == Vector2(9 * TILE + TILE / 2, plat.y)


# ----- Simulated edges ----- #
def _links(graph: NavGraph, kind: str) -> set[tuple[int, int]]:
    """(src segment, dst segment) pairs linked by an edge of this kind."""
    return {(graph.points[e.src][0], graph.points[e.dst][0])
            for edges in graph.edges.values() for e in edges if e.kind == kind}


def test_jump_edge_reaches_reachable_platform() -> None:
    graph = build_navgraph(_tilemap(_rows(r6=(8, 12))), _template(), DT)
    assert (_seg(graph, 8).id, _seg(graph, 6).id) in _links(graph, "jump")


def test_no_edge_to_platform_too_high() -> None:
    graph = build_navgraph(_tilemap(_rows(r1=(8, 12))), _template(), DT)
    plat = _seg(graph, 1).id
    assert not any(dst == plat for _, dst in _links(graph, "jump") | _links(graph, "fall"))


def test_fall_edge_from_platform_to_floor() -> None:
    graph = build_navgraph(_tilemap(_rows(r6=(8, 12))), _template(), DT)
    assert (_seg(graph, 6).id, _seg(graph, 8).id) in _links(graph, "fall")


def test_ceiling_blocks_jump() -> None:
    graph = build_navgraph(_tilemap(_rows(r6=(0, 19))), _template(), DT)
    assert (_seg(graph, 8).id, _seg(graph, 6).id) not in _links(graph, "jump")


def test_walk_edges_link_neighbour_points() -> None:
    graph = build_navgraph(_tilemap(_rows()), _template(), DT)
    walks = [e for e in graph.edges[0] if e.kind == "walk"]
    seg = graph.points[0][0]
    assert all(graph.points[e.dst][0] == seg for e in walks) and all(e.cost > 0 for e in walks)
    assert {e.dst for e in walks if e.speed_in == 0} == {1}     # one tile, from standing
    # from standing, holding RIGHT walks there; a full run gets there faster than a start
    starts = {(e.speed_in, tuple(sorted(e.action))): e for e in walks}
    assert starts[(0, ("RIGHT",))].cost > starts[(2, ("RIGHT",))].cost


def test_edges_replay_exactly() -> None:
    tilemap = _tilemap(_rows(r6=(8, 12), r4=(14, 17)))
    template = _template()
    graph = build_navgraph(tilemap, template, DT)
    jumps = [e for edges in graph.edges.values() for e in edges if e.kind != "walk"]
    assert jumps
    for edge in jumps:
        body, prev = _edge_start(graph, template, edge)
        for cur in edge.inputs:
            physics.step(body, physics.key_states(prev, cur), tilemap, DT)
            prev = cur
        assert graph.segment_at(body.hitbox.pos) == graph.points[edge.dst][0]


def _edge_start(graph, template, edge, dx: float = 0.0, dvx: float = 0.0):
    """Body on edge's start point at its speed class (nudged by dx, dvx), and the keys held
    on the tick before."""
    from game_libs.navigation.build import place
    from game_libs.navigation.graph import nominal_speed
    body = template.copy()
    body = place(template, graph.point_pos(edge.src) + Vector2(edge.offset + dx, 0))
    body.vel.x = nominal_speed(edge.speed_in, graph.run_speed) + dvx
    if edge.speed_in:
        body.xdir.value = 1.0 if edge.speed_in > 0 else -1.0
        return body, frozenset({"RIGHT" if edge.speed_in > 0 else "LEFT"})
    return body, frozenset()


# ----- Cache and build budget ----- #
def _tilemap_from_assets(name: str):
    """Tilemap read from its JSON without loading any texture."""
    import json
    from os.path import join
    from game_libs import config
    from game_libs.level.tilemap import TileData, TilesetData, TilemapData
    with open(join("tests", "data", "assets", "tilemaps", f"{name}.json"), encoding="utf-8") as file:
        data = json.load(file)
    with open(join(config.TILESET_DATA_FOLDER, f"{data['tileset']}.json"), encoding="utf-8") as file:
        tileset = json.load(file)
    tiles = [TileData(graphics=(), hitbox=t.get("hitbox")) for t in tileset["tiles"]]
    width, height = data["size"]
    return TilemapData(name, width, height, TilesetData(data["tileset"], tiles, tileset.get("tile_size", 48)),
                       "", "", data["tiles"], [])


def test_cache_roundtrip(tmp_path, monkeypatch) -> None:
    from game_libs.navigation import cache
    tilemap, template = _tilemap(_rows(r6=(8, 12))), _template()
    first = cache.load_or_build(tilemap, template, DT, folder=str(tmp_path))
    monkeypatch.setattr(cache, "build_navgraph", lambda *a: pytest.fail("rebuilt instead of cached"))
    second = cache.load_or_build(tilemap, template, DT, folder=str(tmp_path))
    assert second.edges == first.edges and second.segments == first.segments


def test_map_key_changes_with_grid() -> None:
    from game_libs.navigation.cache import map_key
    assert map_key(_tilemap(_rows())) != map_key(_tilemap(_rows(r6=(8, 12))))
    assert map_key(_tilemap(_rows())) == map_key(_tilemap(_rows()))


def test_profile_key_changes_with_physics() -> None:
    from game_libs.navigation.cache import profile_key
    assert profile_key(_template(60), DT) != profile_key(_template(100), DT)
    assert profile_key(_template(60), DT) != profile_key(_template(60), 1 / 60)


def test_corrupt_cache_file_is_rebuilt(tmp_path) -> None:
    from game_libs.navigation import cache
    tilemap, template = _tilemap(_rows()), _template()
    cache.load_or_build(tilemap, template, DT, folder=str(tmp_path))
    for f in tmp_path.iterdir():
        f.write_bytes(b"garbage")
    assert cache.load_or_build(tilemap, template, DT, folder=str(tmp_path)).segments


@pytest.mark.parametrize("mass", [60.0, 100.0])
def test_build_budget_tests_map(mass) -> None:
    import time
    tilemap = _tilemap_from_assets("tests")
    from game_libs.navigation.build import warm_up
    warm_up()      # the game starts the worker processes ahead of the first level load
    start = time.perf_counter()
    graph = build_navgraph(tilemap, _template(mass), DT)
    elapsed = time.perf_counter() - start
    assert graph.segments
    assert elapsed <= BUILD_BUDGET, f"build took {elapsed:.2f} s"


def test_build_budget_tests_map_with_wall_jumps() -> None:
    """TestAI_ifelse's profile: wall sticking adds the wall nodes and their wall jumps."""
    import time
    tilemap = _tilemap_from_assets("tests")
    template = _wall_template()
    template.walk.walk_speed, template.walk.run_speed = 150, 600
    from game_libs.navigation.build import warm_up
    warm_up()      # the game starts the worker processes ahead of the first level load
    start = time.perf_counter()
    graph = build_navgraph(tilemap, template, DT)
    elapsed = time.perf_counter() - start
    assert graph.walls
    assert elapsed <= BUILD_BUDGET, f"build took {elapsed:.2f} s"


# ----- A* ----- #
def _manual_graph(edges: list[tuple[int, int, float]]) -> NavGraph:
    """Three one-point segments on the same row; edges given as (src, dst, cost)."""
    from game_libs.navigation.graph import Edge, Segment
    segments = [Segment(i, 8, c, c, 360.0) for i, c in enumerate((0, 5, 10))]
    graph = NavGraph(TILE, (48, 48), segments, make_points(segments, TILE), {0: [], 1: [], 2: []}, 1000.0)
    for src, dst, cost in edges:
        graph.edges[src].append(Edge(src, dst, "jump", cost, (frozenset(),)))
    return graph


def test_path_prefers_fastest() -> None:
    from game_libs.navigation.search import find_path
    graph = _manual_graph([(0, 2, 10.0), (0, 1, 1.0), (1, 2, 1.0)])
    path = find_path(graph, 0, 2, graph.point_pos(2).x)
    assert [(e.src, e.dst) for e in path] == [(0, 1), (1, 2)]


def test_no_path_to_island() -> None:
    from game_libs.navigation.search import find_path
    graph = _manual_graph([(0, 1, 1.0), (1, 0, 1.0)])
    assert find_path(graph, 0, 2, graph.point_pos(2).x) is None


def test_same_segment_returns_empty() -> None:
    from game_libs.navigation.search import find_path
    graph = _manual_graph([])
    assert find_path(graph, 1, 1, 0.0) == []


def test_path_on_built_graph_reaches_platform() -> None:
    from game_libs.navigation.search import find_path
    graph = build_navgraph(_tilemap(_rows(r6=(8, 12), r4=(14, 17))), _template(), DT)
    start = graph.nearest_point(_seg(graph, 8).id, 2 * TILE)
    goal = _seg(graph, 4)
    path = find_path(graph, start, goal.id, 15 * TILE)
    assert path and graph.points[path[-1].dst][0] == goal.id
    assert all(a.dst == b.src for a, b in zip(path, path[1:]))


# ----- Prediction ----- #
def _standing(template, x_tile: float, row: int = 8):
    from game_libs.navigation.build import place
    return place(template, Vector2(x_tile * TILE, row * TILE - 24))


def test_predict_landing_of_jumping_body() -> None:
    from game_libs.managers.event import KeyState
    from game_libs.navigation.predict import predict_landing
    tilemap = _tilemap(_rows())
    body = _standing(_template(), 4)
    held = frozenset({"RIGHT", "JUMP"})
    prev = frozenset()
    for _ in range(3):                      # the jump is under way
        physics.step(body, physics.key_states(prev, held), tilemap, DT)
        prev = held
    assert not body.state.has_flag("ON_GROUND")
    predicted = predict_landing(body, tilemap, DT)
    real = body.copy()
    while not real.state.has_flag("ON_GROUND"):
        physics.step(real, {"RIGHT": KeyState.HELD, "JUMP": KeyState.HELD}, tilemap, DT)
    assert predicted == pytest.approx((real.hitbox.pos.x, real.hitbox.pos.y))
    assert body.state.has_flag("ON_GROUND") is False      # input body untouched


def test_predict_landing_gives_up_when_falling_forever() -> None:
    from game_libs.navigation.predict import predict_landing
    tilemap = _tilemap([EMPTY_ROW] * 10)
    body = _standing(_template(), 4)
    body.state.flags = 0
    assert predict_landing(body, tilemap, DT) is None


def test_stop_x_is_ahead_when_running() -> None:
    from game_libs.navigation.predict import stop_x
    tilemap = _tilemap(_rows())
    body = _standing(_template(), 4)
    held = frozenset({"RIGHT"})
    for i in range(6):
        physics.step(body, physics.key_states(frozenset() if i == 0 else held, held), tilemap, DT)
    assert body.vel.x > 50
    assert stop_x(body, tilemap, DT) > body.hitbox.pos.x + 5
    assert stop_x(_standing(_template(), 4), tilemap, DT) == pytest.approx(4 * TILE)


# ----- Path following ----- #
@pytest.fixture
def mute_audio(monkeypatch):
    from game_libs.managers.audio import AudioManager
    monkeypatch.setattr(AudioManager, "play_se", classmethod(lambda cls, *a, **kw: None))


def _chase_setup(tmp_path, rows, entity_tile=2, player_tile=17):
    from tests.helpers_ecs import _level
    from game_libs.navigation.service import NavService
    engine = Engine()
    level = _level(engine, rows, player_pos=(player_tile * TILE, 8 * TILE - 24))
    eid = _body(engine, entity_tile * TILE + 24, 8 * TILE - 24, controlled=True)
    engine.get_component(eid, C.MASS).value = 60.0
    engine.get_component(eid, C.CONTROLLED).source = "ai"
    engine.get_component(eid, C.STATE).add_flag("ON_GROUND")
    level.nav = NavService(level.tilemap, DT, str(tmp_path))
    return engine, level, eid


def _run(engine, level, followers, seconds=10.0, each_tick=None) -> list[str]:
    """Tick followers then physics until every follower is done; returns their statuses."""
    statuses = ["running"] * len(followers)
    for tick in range(int(seconds / DT)):
        if each_tick:
            each_tick(tick)
        level.nav.new_tick()
        for i, (follower, eid, target) in enumerate(followers):
            if statuses[i] == "running":
                statuses[i] = follower.update(engine, eid, level, target, DT)
        if all(s != "running" for s in statuses):
            break
        engine.update(level, DT)
    return statuses


def test_follower_reaches_point_on_platform(tmp_path, mute_audio) -> None:
    from game_libs.navigation.follower import PathFollower, Target
    engine, level, eid = _chase_setup(tmp_path, _rows(r6=(8, 12)))
    graph = level.nav.graph_for(physics.Body.from_engine(engine, eid))
    plat = _seg(graph, 6)
    target = Target("point", Vector2(10 * TILE + 24, plat.y))
    follower = PathFollower(graph, level.nav)
    assert _run(engine, level, [(follower, eid, target)]) == ["arrived"]
    pos = engine.get_component(eid, C.HITBOX).pos
    assert graph.segment_at(pos) == plat.id and abs(pos.x - target.pos.x) <= 8


def test_follower_chases_player_changing_platform(tmp_path, mute_audio) -> None:
    from game_libs.navigation.follower import PathFollower, Target
    engine, level, eid = _chase_setup(tmp_path, _rows(r6=(8, 12)), player_tile=15)
    graph = level.nav.graph_for(physics.Body.from_engine(engine, eid))
    plat = _seg(graph, 6)
    player = level.player.eid

    def move_player(tick):
        if tick == 10:
            engine.get_component(player, C.HITBOX).pos = Vector2(10 * TILE + 24, plat.y)
            engine.get_component(player, C.NEXTPOSITION).value = Vector2(10 * TILE + 24, plat.y)

    target = Target("player", Vector2(0, 0), player)
    follower = PathFollower(graph, level.nav)
    assert _run(engine, level, [(follower, eid, target)], each_tick=move_player) == ["arrived"]
    assert level.nav.searches >= 2


def test_follower_recovers_when_knocked_off(tmp_path, mute_audio) -> None:
    from game_libs.navigation.follower import PathFollower, Target
    engine, level, eid = _chase_setup(tmp_path, _rows(r6=(8, 12)))
    graph = level.nav.graph_for(physics.Body.from_engine(engine, eid))
    plat = _seg(graph, 6)

    def knock(tick):
        if tick == 8:
            for comp in (C.HITBOX, C.NEXTPOSITION):
                c = engine.get_component(eid, comp)
                setattr(c, "pos" if comp == C.HITBOX else "value", Vector2(17 * TILE + 24, 8 * TILE - 24))
            engine.get_component(eid, C.VELOCITY).value = Vector2(0, 0)

    target = Target("point", Vector2(10 * TILE + 24, plat.y))
    follower = PathFollower(graph, level.nav)
    assert _run(engine, level, [(follower, eid, target)], seconds=15, each_tick=knock) == ["arrived"]


def test_follower_fails_on_unreachable_target(tmp_path, mute_audio) -> None:
    from game_libs.navigation.follower import PathFollower, Target
    engine, level, eid = _chase_setup(tmp_path, _rows(r1=(8, 12)))
    graph = level.nav.graph_for(physics.Body.from_engine(engine, eid))
    target = Target("point", Vector2(10 * TILE, _seg(graph, 1).y))
    follower = PathFollower(graph, level.nav)
    assert _run(engine, level, [(follower, eid, target)], seconds=2) == ["failed"]


def test_one_search_per_tick(tmp_path, mute_audio) -> None:
    from game_libs.navigation.follower import PathFollower, Target
    engine, level, eid = _chase_setup(tmp_path, _rows(r6=(8, 12)))
    other = _body(engine, 4 * TILE + 24, 8 * TILE - 24, controlled=True)
    engine.get_component(other, C.MASS).value = 60.0
    engine.get_component(other, C.STATE).add_flag("ON_GROUND")
    graph = level.nav.graph_for(physics.Body.from_engine(engine, eid))
    target = Target("point", Vector2(10 * TILE + 24, _seg(graph, 6).y))
    a, b = PathFollower(graph, level.nav), PathFollower(graph, level.nav)
    level.nav.new_tick()
    a.update(engine, eid, level, target, DT)
    b.update(engine, other, level, target, DT)
    assert level.nav.searches == 1
    level.nav.new_tick()
    a.update(engine, eid, level, target, DT)
    b.update(engine, other, level, target, DT)
    assert level.nav.searches == 2


def test_follower_fails_when_falling_out_of_the_map(tmp_path, mute_audio) -> None:
    from game_libs.navigation.follower import PathFollower, Target
    engine, level, eid = _chase_setup(tmp_path, _rows(r6=(8, 12)))
    graph = level.nav.graph_for(physics.Body.from_engine(engine, eid))
    target = Target("point", Vector2(10 * TILE + 24, _seg(graph, 6).y))
    follower = PathFollower(graph, level.nav)
    for comp, attr in ((C.HITBOX, "pos"), (C.NEXTPOSITION, "value")):
        setattr(engine.get_component(eid, comp), attr, Vector2(25 * TILE, 4 * TILE))
    engine.get_component(eid, C.STATE).flags = 0
    assert _run(engine, level, [(follower, eid, target)], seconds=5) == ["failed"]


# ----- Full jump ----- #
def test_full_hold_matches_holding_the_key() -> None:
    from game_libs.navigation.build import measure_full_hold, place
    template = _template(100.0)
    tilemap = _tilemap(_rows())
    full = measure_full_hold(template, TILE, DT)

    def apex(hold_ticks: int) -> float:
        body = place(template, Vector2(4 * TILE, 8 * TILE - 24))
        prev, top = frozenset(), body.hitbox.pos.y
        for i in range(40):
            cur = frozenset({"JUMP"}) if i < hold_ticks else frozenset()
            physics.step(body, physics.key_states(prev, cur), tilemap, DT)
            prev, top = cur, min(top, body.hitbox.pos.y)
        return top

    assert apex(full) == apex(40)
    assert apex(full - 1) > apex(40)


def test_full_jump_reaches_four_tiles_up() -> None:
    """A mass-60 body rises 161 px with 4 ticks of jump key, 223 px with the full 5."""
    graph = build_navgraph(_tilemap(_rows(r4=(8, 12))), _template(60.0), DT)
    assert (_seg(graph, 8).id, _seg(graph, 4).id) in _links(graph, "jump")


# ----- Final review fixes ----- #
def test_template_caught_mid_scripted_jump_still_gets_jump_edges() -> None:
    template = _template()
    template.jump.forced = True
    template.jump.time_left = 0.1
    graph = build_navgraph(_tilemap(_rows(r6=(8, 12))), template, DT)
    assert (_seg(graph, 8).id, _seg(graph, 6).id) in _links(graph, "jump")


def test_follower_standing_on_an_entity_above_the_target_ends(tmp_path, mute_audio) -> None:
    from game_libs.navigation.follower import PathFollower, Target
    from tests.helpers_ecs import _level
    from game_libs.navigation.service import NavService
    engine = Engine()
    level = _level(engine, _rows(), player_pos=(17 * TILE, 8 * TILE - 24))
    level.nav = NavService(level.tilemap, DT, str(tmp_path))
    block = engine.new_entity()
    engine.add_component(block, C.HITBOX, {"x": 10 * TILE + 24, "y": 8 * TILE - 24, "width": 48, "height": 48})
    engine.add_component(block, C.PROPERTIES, {})
    eid = _body(engine, 10 * TILE + 24, 7 * TILE - 24, controlled=True)
    engine.add_component(eid, C.ENTITYCOLLISION, {})
    engine.get_component(eid, C.MASS).value = 60.0
    for _ in range(5):
        engine.update(level, DT)
    graph = level.nav.graph_for(physics.Body.from_engine(engine, eid))
    target = Target("point", Vector2(10 * TILE + 24, 8 * TILE - 24))
    assert _run(engine, level, [(PathFollower(graph, level.nav), eid, target)], seconds=5) != ["running"]


def test_follower_gives_up_on_an_edge_that_keeps_failing(tmp_path, mute_audio) -> None:
    """Graph built without the low ceiling that now stops every jump (stale graph)."""
    from game_libs.navigation.follower import PathFollower, Target
    from game_libs.navigation.service import NavService
    engine, level, eid = _chase_setup(tmp_path, _rows(r6=(8, 12)))
    graph = NavService(level.tilemap, DT, str(tmp_path)).graph_for(physics.Body.from_engine(engine, eid))
    level.tilemap = _tilemap(_rows(r6=(8, 12), r7=(0, 7)))
    target = Target("point", Vector2(10 * TILE + 24, _seg(graph, 6).y))
    assert _run(engine, level, [(PathFollower(graph, level.nav), eid, target)], seconds=30) == ["failed"]


def test_profile_key_tracks_physics_code(tmp_path, monkeypatch) -> None:
    from game_libs.navigation import cache
    fake = tmp_path / "physics_copy.py"
    fake.write_text("A = 1\n")
    monkeypatch.setattr(cache, "CODE_FILES", (str(fake),))
    before = cache.profile_key(_template(), DT)
    fake.write_text("A = 2\n")
    assert cache.profile_key(_template(), DT) != before


def test_profile_key_tracks_wall_stick_duration() -> None:
    from game_libs.navigation.cache import profile_key
    from game_libs.ecs_core.components import WallSticking
    a, b = _template(), _template()
    a.wstick, b.wstick = WallSticking(duration=0.5), WallSticking(duration=0.9)
    assert profile_key(a, DT) != profile_key(b, DT)


def test_search_budget_serves_a_turned_down_requester_first() -> None:
    from game_libs.navigation.service import NavService
    service = NavService(None, DT)
    greedy, patient = object(), object()
    served = []
    for _ in range(4):
        service.new_tick()
        if service.try_search(greedy):      # asks first every tick (replans every tick)
            served.append("greedy")
        if service.try_search(patient):
            served.append("patient")
    assert "patient" in served[:2]
    assert served.count("greedy") >= 1


def test_air_edges_tolerate_the_follower_start_slack() -> None:
    """The follower starts an edge up to START_DISTANCE away and below START_SPEED (standing),
    or anywhere in the speed band within half a tick of travel (running): still lands."""
    from game_libs.navigation.build import START_DISTANCE, START_SPEED
    from game_libs.navigation.graph import nominal_speed, speed_band
    tilemap = _tilemap_from_assets("tests")
    template = _template(60.0)
    template.walk.walk_speed, template.walk.run_speed = 150, 600
    graph = build_navgraph(tilemap, template, DT)
    for edges in graph.edges.values():
        for edge in edges:
            if edge.kind == "walk":
                continue
            if edge.speed_in == 0:
                starts = [(dx * START_DISTANCE, dv * START_SPEED * 0.99)
                          for dx in (-1, 1) for dv in (-1, 1)]
            else:
                lo, hi = speed_band(edge.speed_in, graph.run_speed)
                reach = round(max(abs(lo), abs(hi)) * DT / 2 + 2.0)
                nominal = nominal_speed(edge.speed_in, graph.run_speed)
                starts = [(dx, (v - nominal) * 0.995) for dx in (-reach, reach) for v in (lo, hi)]
            for dx, dvx in starts:
                body, prev = _edge_start(graph, template, edge, dx, dvx)
                airborne = False
                for i in range(200):
                    cur = edge.inputs[i] if i < len(edge.inputs) else edge.inputs[-1]
                    physics.step(body, physics.key_states(prev, cur), tilemap, DT)
                    prev = cur
                    if not body.state.has_flag("ON_GROUND"):
                        airborne = True
                    elif airborne:
                        break
                assert graph.segment_at(body.hitbox.pos) == graph.points[edge.dst][0], (edge.kind, edge.speed_in, graph.point_pos(edge.src), dx, dvx)


def test_tight_jump_gets_a_shifted_start_instead_of_being_dropped() -> None:
    """Tests map, TestAI_ifelse body: the only way up to the left ledge is a run-up jump that
    misses from the grid point itself but lands from a few pixels further."""
    tilemap = _tilemap_from_assets("tests")
    template = _template(60.0)
    template.walk.walk_speed, template.walk.run_speed = 150, 600
    graph = build_navgraph(tilemap, template, DT)
    ledge = graph.segment_at(Vector2(45, 312))
    into = [e for es in graph.edges.values() for e in es
            if e.kind != "walk" and graph.points[e.dst][0] == ledge and graph.points[e.src][0] != ledge]
    assert into
    assert all(graph.segment_at(graph.point_pos(e.src) + Vector2(e.offset, 0)) == graph.points[e.src][0]
               for e in into)


# ----- Wall jumps ----- #
def _chimney() -> list[str]:
    """
    20x16 map: a chimney (cols 6..8) between two solid blocks whose tops (row 3) are 11 tiles
    above the chimney floor (row 14): far too high for a jump, climbable by wall jumps only.
    """
    rows = ["." * 20] * 3
    rows += ["######...###########"] * 11
    rows += ["#" * 20, "." * 20]
    return rows


def _wall_template() -> physics.Body:
    engine = Engine()
    eid = _body(engine, 0, 0, controlled=True)
    engine.get_component(eid, C.MASS).value = 60.0
    engine.add_component(eid, C.WALLSTICKING, {})
    return physics.Body.from_engine(engine, eid)


def test_wall_jumps_chain_up_a_chimney() -> None:
    from game_libs.navigation.search import find_path
    graph = build_navgraph(_tilemap(_chimney()), _wall_template(), DT)
    bottom = next(s for s in graph.segments if s.row == 14)
    top = next(s for s in graph.segments if s.row == 3 and s.x0 >= 9)
    path = find_path(graph, graph.seg_points[bottom.id][0], top.id, 12 * TILE)
    assert path is not None
    walls = [e for e in path if graph.points[e.dst][0] < 0]
    assert len(walls) >= 2          # several wall jumps in a row


def test_no_wall_nodes_without_wall_sticking() -> None:
    graph = build_navgraph(_tilemap(_chimney()), _template(), DT)
    assert graph.walls == []


def test_follower_climbs_a_chimney_by_wall_jumps(tmp_path, mute_audio) -> None:
    from tests.helpers_ecs import _level
    from game_libs.navigation.follower import PathFollower, Target
    from game_libs.navigation.service import NavService
    engine = Engine()
    rows = _chimney()
    level = _level(engine, rows, player_pos=(17 * TILE, 3 * TILE - 24))
    eid = _body(engine, 7 * TILE + 24, 14 * TILE - 24, controlled=True)
    engine.get_component(eid, C.MASS).value = 60.0
    engine.add_component(eid, C.WALLSTICKING, {})
    engine.get_component(eid, C.CONTROLLED).source = "ai"
    engine.get_component(eid, C.STATE).add_flag("ON_GROUND")
    level.nav = NavService(level.tilemap, DT, str(tmp_path))
    graph = level.nav.graph_for(physics.Body.from_engine(engine, eid))
    target = Target("point", Vector2(12 * TILE + 24, 3 * TILE - 24))
    assert _run(engine, level, [(PathFollower(graph, level.nav), eid, target)], seconds=20) == ["arrived"]


def test_follower_reaches_a_player_hanging_on_a_wall(tmp_path, mute_audio) -> None:
    """The player hangs high in the chimney: the chaser must climb to it, not wait below."""
    from tests.helpers_ecs import _level
    from game_libs.navigation.follower import PathFollower, Target
    from game_libs.navigation.service import NavService
    engine = Engine()
    level = _level(engine, _chimney(), player_pos=(6 * TILE + 24, 7 * TILE))
    player = level.player.eid
    engine.add_component(player, C.WALLSTICKING, {"duration": 1000.0})
    engine.get_component(player, C.XDIRECTION).value = -1.0
    engine.get_component(player, C.STATE).add_flag("WALL_STICKING")
    engine.get_component(player, C.WALLSTICKING).time_left = 1000.0
    eid = _body(engine, 7 * TILE + 24, 14 * TILE - 24, controlled=True)
    engine.get_component(eid, C.MASS).value = 60.0
    engine.add_component(eid, C.WALLSTICKING, {})
    engine.get_component(eid, C.CONTROLLED).source = "ai"
    engine.get_component(eid, C.STATE).add_flag("ON_GROUND")
    level.nav = NavService(level.tilemap, DT, str(tmp_path))
    graph = level.nav.graph_for(physics.Body.from_engine(engine, eid))
    target = Target("player", Vector2(0, 0), player)
    assert _run(engine, level, [(PathFollower(graph, level.nav), eid, target)], seconds=15) == ["arrived"]
    assert engine.get_component(player, C.STATE).has_flag("WALL_STICKING")     # it did stay up there


def test_predict_rest_of_a_body_jumping_onto_a_wall() -> None:
    from game_libs.navigation.build import place
    from game_libs.navigation.predict import predict_rest
    from game_libs.managers.event import KeyState
    tilemap = _tilemap(_chimney())
    body = place(_wall_template(), Vector2(7 * TILE + 24, 14 * TILE - 24))
    physics.step(body, {"RIGHT": KeyState.PRESSED, "JUMP": KeyState.PRESSED}, tilemap, DT)
    body.keys = {"RIGHT": KeyState.HELD, "JUMP": KeyState.HELD}
    pos, facing = predict_rest(body, tilemap, DT)
    assert facing == 1.0 and pos.x == pytest.approx(8 * TILE + 24, abs=2)


# ----- Speed classes ----- #
def _gap_rows() -> list[str]:
    """Floor on row 8 with a 3-tile pit (cols 9..11) running down to the bottom."""
    rows = [EMPTY_ROW] * 8 + ["#########...########", "#########...########"]
    return rows


def test_running_jump_edges_exist() -> None:
    graph = build_navgraph(_tilemap(_gap_rows()), _template(), DT)
    running = [e for es in graph.edges.values() for e in es if e.kind == "jump" and abs(e.speed_in) == 2]
    assert running


def test_path_from_a_running_state_jumps_without_stopping() -> None:
    from game_libs.navigation.search import find_path
    graph = build_navgraph(_tilemap(_gap_rows()), _template(), DT)
    left, right = sorted((s for s in graph.segments if s.row == 8), key=lambda s: s.x0)
    start = graph.seg_points[left.id][1]
    path = find_path(graph, start, right.id, 16 * TILE, speed=2)
    assert path is not None
    air = [e for e in path if e.kind != "walk"]
    assert air and all(e.speed_in != 0 for e in air)


def test_follower_jumps_the_pit_in_its_stride(tmp_path, mute_audio) -> None:
    from game_libs.navigation.follower import PathFollower, Target
    engine, level, eid = _chase_setup(tmp_path, _gap_rows(), entity_tile=1, player_tile=18)
    graph = level.nav.graph_for(physics.Body.from_engine(engine, eid))
    target = Target("point", Vector2(17 * TILE + 24, 8 * TILE - 24))
    follower = PathFollower(graph, level.nav)
    vel, state = engine.get_component(eid, C.VELOCITY), engine.get_component(eid, C.STATE)
    speeds, took_off = [], []

    def watch(tick):
        if state.has_flag("ON_GROUND") and not took_off:
            speeds.append(abs(vel.x))
        elif not state.has_flag("ON_GROUND"):
            took_off.append(tick)
    assert _run(engine, level, [(follower, eid, target)], seconds=10, each_tick=watch) == ["arrived"]
    top = max(speeds)
    after_speedup = speeds[speeds.index(next(v for v in speeds if v >= 0.85 * top)):]
    assert min(after_speedup) >= 0.4 * top      # no braking at the edge of the pit


def test_running_entity_can_brake_to_a_standing_state() -> None:
    graph = build_navgraph(_tilemap(_rows()), _template(), DT)
    middle = graph.seg_points[_seg(graph, 8).id][5]
    brakes = [e for e in graph.edges[middle] if e.kind == "walk" and e.speed_in == 2 and e.speed_out == 0]
    assert brakes and all(e.action == frozenset({"LEFT"}) for e in brakes)


def test_parallel_build_matches_serial_build() -> None:
    template = _wall_template()
    tilemap = _tilemap(_chimney())

    def signature(graph):
        def point(pid):
            if graph.is_wall(pid):
                wall = graph.wall_of(pid)
                return ("wall", wall.x, wall.y, wall.facing)
            return pid
        return {(point(e.src), point(e.dst), e.kind, e.speed_in, e.speed_out, e.inputs, e.offset)
                for edges in graph.edges.values() for e in edges}
    parallel = build_navgraph(tilemap, template, DT)
    serial = build_navgraph(tilemap, template, DT, parallel=False)
    assert serial.walls and signature(parallel) == signature(serial)


def test_follower_runs_into_a_player_on_its_platform_without_braking(tmp_path, mute_audio) -> None:
    """Same floor, the player walks away: the chaser keeps the key held until contact."""
    from game_libs.navigation.follower import PathFollower, Target
    engine, level, eid = _chase_setup(tmp_path, _rows(), entity_tile=2, player_tile=8)
    graph = level.nav.graph_for(physics.Body.from_engine(engine, eid))
    player = level.player.eid
    if engine.get_component(player, C.CONTROLLED) is None:
        engine.add_component(player, C.CONTROLLED, {"source": "player"})
    engine.get_component(player, C.WALK).run_speed = 300.0     # slower than the chaser
    released = []

    def walk_away(tick):
        engine.get_component(player, C.CONTROLLED).key_state = \
            physics.key_states(frozenset({"RIGHT"}) if tick else frozenset(), frozenset({"RIGHT"}))
        held = engine.get_component(eid, C.CONTROLLED).prev_held
        if tick > 2 and not held:
            released.append(tick)
    target = Target("player", Vector2(0, 0), player)
    assert _run(engine, level, [(PathFollower(graph, level.nav), eid, target)], seconds=6,
                each_tick=walk_away) == ["arrived"]
    assert not released


def test_build_falls_back_to_serial_when_worker_processes_die(monkeypatch) -> None:
    from concurrent.futures import Future
    from concurrent.futures.process import BrokenProcessPool
    from game_libs.navigation import build

    class DeadPool:
        def submit(self, *args, **kwargs):
            future = Future()
            future.set_exception(BrokenProcessPool("a worker died"))
            return future

        def shutdown(self, *args, **kwargs):
            pass
    monkeypatch.setattr(build, "_POOL", DeadPool())
    monkeypatch.setattr(build, "WORKERS", 4)
    monkeypatch.setattr(build, "_BREAKS", 0)
    graph = build_navgraph(_tilemap(_rows(r6=(8, 12))), _template(), DT)
    assert [e for edges in graph.edges.values() for e in edges if e.kind == "jump"]
    assert build._POOL is None          # dropped: the next build starts fresh workers
    build._BREAKS = build.MAX_BREAKS
    assert build._pool() is None        # ...unless they keep dying: builds stay serial


@pytest.mark.skipif("sys.platform != 'win32'", reason="asks Windows for its processes")
def test_worker_processes_end_with_a_game_that_is_killed(tmp_path) -> None:
    """Else each crash of the game would leave them there, with their memory."""
    import os
    import signal
    import subprocess
    import sys
    from time import monotonic, sleep
    script, heard = tmp_path / "killed.py", tmp_path / "workers.txt"
    script.write_text('''
import os, sys
sys.path.insert(0, os.getcwd())
if __name__ == "__main__":
    from game_libs.navigation import build
    build.WORKERS = 2
    build.warm_up()
    with open(sys.argv[1], "w") as file:
        print(*build._POOL._processes, file=file)
    os._exit(9)
''', encoding="utf-8")
    subprocess.run([sys.executable, str(script), str(heard)], timeout=60, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    workers = [int(pid) for pid in heard.read_text().split()]

    def left() -> list[int]:
        said = subprocess.run(["tasklist", "/FI", "IMAGENAME eq python.exe", "/FO", "CSV", "/NH"], capture_output=True,
                              text=True, errors="replace").stdout
        return [pid for pid in workers if f'"{pid}"' in said]

    end = monotonic() + 5
    while left() and monotonic() < end:
        sleep(0.2)
    remaining = left()
    for pid in remaining:
        os.kill(pid, signal.SIGTERM)
    assert len(workers) == 2 and not remaining
