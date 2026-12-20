# -*- coding: utf-8 -*-

"""navigation.build
___________________________________________________________________________________________________
Builds a navigation graph by simulating, with the game's own physics step, falls and jumps from
standing points and recording where the body lands.
___________________________________________________________________________________________________
(c) Lafiteau Franck 2026
"""

from __future__ import annotations
from copy import copy
from math import ceil
from typing import TYPE_CHECKING

from ..ecs_core import physics
from ..ecs_core.components import EntityState
from ..geometry import Vector2
from .graph import WALL_SNAP, Edge, NavGraph, find_segments, make_points

if TYPE_CHECKING:
    from ..ecs_core.physics import Body
    from ..level.tilemap import TilemapData

# longest airtime (s) an edge may take before landing
MAX_EDGE_TIME = 3.0
# longest run-up (ticks) before a jump
MAX_RUNUP_TICKS = 10
# safety cap on wall nodes (they chain: a wall jump can stick to another wall)
MAX_WALL_NODES = 400

Inputs = tuple[frozenset[str], ...]


def _copy(template: Body) -> Body:
    """Copy of the template for one simulation: its components hold scalars, except the vectors
    place() replaces, so shallow copies do (a deepcopy per simulation costs 15% of the build)."""
    body = copy(template)
    for name in ("hitbox", "vel", "next_pos", "state", "props", "xdir", "walk", "jump", "mass",
                 "col", "wstick"):
        component = getattr(template, name)
        if component is not None:
            setattr(body, name, copy(component))
    return body


def place(template: Body, pos: Vector2) -> Body:
    """Copy of the template standing still on the ground at pos."""
    body = _copy(template)
    body.hitbox.pos = Vector2(pos)
    body.next_pos.value = Vector2(pos)
    body.vel.value = Vector2(0, 0)
    body.state.flags = int(EntityState.ON_GROUND)
    body.keys = {}
    if body.jump is not None:
        body.jump.time_left = 0.0
        body.jump.forced = False
    if body.wstick is not None:
        body.wstick.time_left = 0.0
    return body


# How loosely the follower may start an edge; every air edge must still land from there.
START_DISTANCE = 4.0    # px from the edge's start point
START_SPEED = 8.0       # px/s of horizontal speed
# start shifts tried (px along the segment) when a jump only just lands from the point itself
_SHIFTS = (8.0, -8.0, 16.0, -16.0)
_SLACK = ((-START_DISTANCE, -START_SPEED, 0.0), (START_DISTANCE, START_SPEED, 0.0),
          (-START_DISTANCE, START_SPEED, 0.0), (START_DISTANCE, -START_SPEED, 0.0))
# from a wall node the body may hang anywhere within WALL_SNAP of it
_WALL_SLACK = ((0.0, 0.0, -WALL_SNAP), (0.0, 0.0, WALL_SNAP))


def _flat_ground(tile_size: int) -> TilemapData:
    """Tilemap with a long floor, used to measure run-up and ground speed."""
    from ..level.tilemap import TilemapData
    width = 400
    grid = [[-1] * width for _ in range(4)] + [[0] * width]
    tileset = _solid_tileset(tile_size)
    return TilemapData("flat", width, len(grid), tileset, "", "", grid, [])


def _solid_tileset(tile_size: int):
    from ..level.tilemap import TileData, TilesetData
    return TilesetData("solid", [TileData(graphics=(), hitbox=1)], tile_size)


def measure_ground_run(template: Body, tile_size: int, dt: float) -> tuple[int, float]:
    """Ticks to reach 90% of the ground running speed (capped), and that speed (px/s)."""
    tilemap = _flat_ground(tile_size)
    body = place(template, Vector2(10 * tile_size, 4 * tile_size - template.hitbox.size[1] / 2))
    speeds, prev, held = [], frozenset(), frozenset({"RIGHT"})
    for _ in range(int(5.0 / dt)):
        physics.step(body, physics.key_states(prev, held), tilemap, dt)
        prev = held
        speeds.append(abs(body.vel.x))
    top = max(speeds) or 1.0
    ticks = next(i + 1 for i, v in enumerate(speeds) if v >= 0.9 * top)
    return min(ticks, MAX_RUNUP_TICKS), top


def measure_full_hold(template: Body, tile_size: int, dt: float) -> int:
    """
    Ticks the jump key keeps pushing when held from the ground (the highest jump). Measured
    rather than computed: duration / dt is not an exact tick count in floating point.
    """
    if template.jump is None:
        return 0
    tilemap = _flat_ground(tile_size)
    body = place(template, Vector2(10 * tile_size, 4 * tile_size - template.hitbox.size[1] / 2))
    prev, held, ticks = frozenset(), frozenset({"JUMP"}), 0
    for _ in range(int(5.0 / dt)):
        physics.step(body, physics.key_states(prev, held), tilemap, dt)
        prev = held
        if not body.state.has_flag("JUMPING"):
            break
        ticks += 1
    return ticks


def _variants(direction: str | None, holds: list[int], runup: int) -> list[Inputs]:
    """Input prefixes of the jumps from one point in one direction (the rest keeps direction held)."""
    base = frozenset({direction}) if direction else frozenset()
    jump = base | {"JUMP"}
    runups = [0, runup] if direction else [0]
    return [(base,) * r + (jump,) * n for n in holds for r in runups]


def simulate(template: Body, start: Vector2, prefix: Inputs, tail: frozenset[str],
             tilemap: TilemapData, dt: float,
             slack: tuple[float, ...] = (0.0, 0.0)) -> tuple[Body, Inputs, float, tuple] | None:
    """
    From standing at start, play prefix then hold tail until the body lands (or sticks to a
    wall). Returns the final body, the inputs played, the highest speed seen and the trace
    (offset from start after each tick), or None. slack shifts the start (px) and gives the
    body an initial horizontal speed (px/s).
    """
    body = place(template, start + Vector2(slack[0], 0))
    body.vel.x = slack[1] * 0.99
    return play(body, start, prefix, tail, tilemap, dt)


def stuck_at(template: Body, pos: Vector2, facing: float) -> Body:
    """Copy of the template hanging stuck to a wall at pos."""
    body = place(template, pos)
    body.state.flags = int(EntityState.WALL_STICKING)
    body.wstick.time_left = body.wstick.duration
    body.xdir.value = facing
    return body


def play(body: Body, start: Vector2, prefix: Inputs, tail: frozenset[str],
         tilemap: TilemapData, dt: float) -> tuple[Body, Inputs, float, tuple] | None:
    """Simulation loop of simulate(), from any starting body (standing or stuck to a wall)."""
    played: list[frozenset[str]] = []
    trace: list[tuple[float, float]] = []
    on_wall = body.state.has_any_flags("WALL_STICKING", "WALL_SLIDING")
    prev, airborne, off_wall, top = frozenset(), on_wall, not on_wall, 0.0
    sticks = body.wstick is not None
    for i in range(ceil(MAX_EDGE_TIME / dt)):
        cur = prefix[i] if i < len(prefix) else tail
        physics.step(body, physics.key_states(prev, cur), tilemap, dt)
        prev = cur
        played.append(cur)
        trace.append((body.hitbox.pos.x - start.x, body.hitbox.pos.y - start.y))
        top = max(top, body.vel.value.length())
        state = body.state
        if state.has_flag("ON_GROUND"):
            if airborne:
                return body, tuple(played), top, tuple(trace)
            continue
        airborne = True
        if not state.has_any_flags("WALL_STICKING", "WALL_SLIDING"):
            off_wall = True
        elif sticks and off_wall and state.has_flag("WALL_STICKING"):
            return body, tuple(played), top, tuple(trace)
    return None


def build_navgraph(tilemap: TilemapData, template: Body, dt: float) -> NavGraph:
    """Navigation graph of tilemap for bodies shaped like template."""
    ts = tilemap.tileset.tile_size
    size = tuple(template.hitbox.size)
    segments = find_segments(tilemap, size)
    graph = NavGraph(ts, size, segments, make_points(segments, ts), {}, 1.0)
    runup, ground_speed = measure_ground_run(template, ts, dt)
    max_speed = ground_speed

    full = measure_full_hold(template, ts, dt)
    holds = sorted({h for h in (1, 2, full) if 0 < h <= full})
    best: dict[tuple[int, int], Edge] = {}
    # candidates per (src, dst): (edge, prefix, tail), checked for slack once all are known
    candidates: dict[tuple[int, int], list] = {}

    def start_body(src: int, shift: float, slack: tuple[float, ...]) -> Body:
        pos = graph.point_pos(src)
        if graph.is_wall(src):
            return stuck_at(template, pos + Vector2(0, slack[2]), graph.wall_of(src).facing)
        body = place(template, pos + Vector2(shift + slack[0], 0))
        body.vel.x = slack[1] * 0.99
        return body

    def run(src: int, shift: float, slack: tuple[float, ...], prefix: Inputs, tail: frozenset[str]):
        start = graph.point_pos(src) + Vector2(shift, 0)
        return play(start_body(src, shift, slack), start, prefix, tail, tilemap, dt)

    def arrival(body: Body, create: bool) -> int | None:
        """Segment id (>= 0) or wall node point id encoded as -1 - pid where the body ended."""
        if body.state.has_flag("ON_GROUND"):
            return graph.segment_at(body.hitbox.pos)
        pid = graph.wall_at(body.hitbox.pos, body.xdir.value)
        if pid is None and create and len(graph.walls) < MAX_WALL_NODES:
            pid = graph.add_wall(body.hitbox.pos.x, body.hitbox.pos.y, body.xdir.value)
        return None if pid is None else -1 - pid

    def home(src: int) -> int:
        return -1 - src if graph.is_wall(src) else graph.points[src][0]

    def same_end(where: int, body: Body) -> bool:
        """body ended where the edge does: same segment, or stuck to the same wall face
        (the follower replans from the cell it actually sticks at)."""
        if where >= 0:
            return body.state.has_flag("ON_GROUND") and graph.segment_at(body.hitbox.pos) == where
        return body.state.has_flag("WALL_STICKING") \
            and graph.same_face(-1 - where, body.hitbox.pos, body.xdir.value)

    def lands_on(where: int, src: int, shift: float, prefix: Inputs, tail: frozenset[str]) -> bool:
        for slack in (_WALL_SLACK if graph.is_wall(src) else _SLACK):
            result = run(src, shift, slack, prefix, tail)
            if result is None or not same_end(where, result[0]):
                return False
        return True

    def make_edge(src: int, kind: str, where: int, result, shift: float = 0.0) -> Edge:
        body, inputs, _, trace = result
        dst = -1 - where if where < 0 else graph.nearest_point(where, body.hitbox.pos.x)
        return Edge(src, dst, kind, len(inputs) * dt, inputs, trace, shift)

    def record(src: int, kind: str, prefix: Inputs, tail: frozenset[str]) -> None:
        nonlocal max_speed
        result = run(src, 0.0, (0.0, 0.0, 0.0), prefix, tail)
        if result is None:
            return
        max_speed = max(max_speed, result[2])
        where = arrival(result[0], True)
        if where is None or where == home(src):
            return
        edge = make_edge(src, kind, where, result)
        candidates.setdefault((src, edge.dst), []).append((edge, prefix, tail))

    def robust(edge: Edge, prefix: Inputs, tail: frozenset[str]) -> Edge | None:
        """edge if it still lands from the follower's start slack, else a shifted start that does."""
        where = -1 - edge.dst if graph.is_wall(edge.dst) else graph.points[edge.dst][0]
        if lands_on(where, edge.src, 0.0, prefix, tail):
            return edge
        if graph.is_wall(edge.src):
            return None
        for shift in _SHIFTS:
            if graph.segment_at(graph.point_pos(edge.src) + Vector2(shift, 0)) != home(edge.src):
                continue
            result = run(edge.src, shift, (0.0, 0.0, 0.0), prefix, tail)
            if result is None or not same_end(where, result[0]):
                continue
            if lands_on(where, edge.src, shift, prefix, tail):
                where = arrival(result[0], True)
                return make_edge(edge.src, edge.kind, where, result, shift)
        return None

    def resolve() -> None:
        """Keep, per (src, dst), the fastest candidate that survives the start slack."""
        for options in candidates.values():
            for edge, prefix, tail in sorted(options, key=lambda option: option[0].cost):
                kept = robust(edge, prefix, tail)
                if kept is not None:
                    key = (kept.src, kept.dst)
                    if key not in best or kept.cost < best[key].cost:
                        best[key] = kept
                    break
        candidates.clear()

    for seg in segments:
        pids = graph.seg_points[seg.id]
        ends = {pids[0]: "LEFT", pids[-1]: "RIGHT"}
        for pid, outward in ends.items():
            held = frozenset({outward})
            record(pid, "fall", (), held)
        starts = sorted(set(pids[::2]) | set(ends))
        for pid in starts:
            for direction in ("LEFT", "RIGHT", None):
                tail = frozenset({direction}) if direction else frozenset()
                for prefix in _variants(direction, holds, runup):
                    record(pid, "jump", prefix, tail)
    resolve()

    # wall nodes reached by a kept edge: wall jumps from there, which may reach more wall nodes
    expanded: set[int] = set()
    while True:
        todo = sorted({e.dst for e in best.values() if graph.is_wall(e.dst)} - expanded)
        if not todo:
            break
        for pid in todo:
            expanded.add(pid)
            # full wall jumps, steering away from the wall or back toward it (climbing it)
            for direction in ("LEFT", "RIGHT"):
                tail = frozenset({direction})
                record(pid, "jump", (tail | {"JUMP"},) * full, tail)
        resolve()

    edges: dict[int, list[Edge]] = {pid: [] for pid in range(len(graph.points))}
    for seg in segments:
        pids = graph.seg_points[seg.id]
        for a, b in zip(pids, pids[1:]):
            edges[a].append(Edge(a, b, "walk", ts / ground_speed))
            edges[b].append(Edge(b, a, "walk", ts / ground_speed))
    for edge in best.values():
        edges[edge.src].append(edge)
    graph.edges = edges
    graph.max_speed = max_speed
    return graph
