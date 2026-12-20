# -*- coding: utf-8 -*-

"""navigation.build
___________________________________________________________________________________________________
Builds a navigation graph by simulating, with the game's own physics step, falls and jumps from
standing points and recording where the body lands.
___________________________________________________________________________________________________
(c) Lafiteau Franck 2026
"""

from __future__ import annotations
from math import ceil
from typing import TYPE_CHECKING

from ..ecs_core import physics
from ..ecs_core.components import EntityState
from ..geometry import Vector2
from .graph import Edge, NavGraph, find_segments, make_points

if TYPE_CHECKING:
    from ..ecs_core.physics import Body
    from ..level.tilemap import TilemapData

# longest airtime (s) an edge may take before landing
MAX_EDGE_TIME = 3.0
# longest run-up (ticks) before a jump
MAX_RUNUP_TICKS = 10

Inputs = tuple[frozenset[str], ...]


def place(template: Body, pos: Vector2) -> Body:
    """Copy of the template standing still on the ground at pos."""
    body = template.copy()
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
_SLACK = ((-START_DISTANCE, -START_SPEED), (START_DISTANCE, START_SPEED),
          (-START_DISTANCE, START_SPEED), (START_DISTANCE, -START_SPEED))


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
             slack: tuple[float, float] = (0.0, 0.0)) -> tuple[Body, Inputs, float, tuple] | None:
    """
    Play prefix then hold tail until the body lands after being airborne.
    Returns the landed body, the inputs played, the highest speed seen and the trace
    (offset from start after each tick), or None. slack shifts the start (px) and gives the
    body an initial horizontal speed (px/s).
    """
    body = place(template, start + Vector2(slack[0], 0))
    body.vel.x = slack[1] * 0.99
    played: list[frozenset[str]] = []
    trace: list[tuple[float, float]] = []
    prev, airborne, top = frozenset(), False, 0.0
    for i in range(ceil(MAX_EDGE_TIME / dt)):
        cur = prefix[i] if i < len(prefix) else tail
        physics.step(body, physics.key_states(prev, cur), tilemap, dt)
        prev = cur
        played.append(cur)
        trace.append((body.hitbox.pos.x - start.x, body.hitbox.pos.y - start.y))
        top = max(top, body.vel.value.length())
        on_ground = body.state.has_flag("ON_GROUND")
        if not on_ground:
            airborne = True
        elif airborne:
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

    def lands_on(seg: int, start: Vector2, prefix: Inputs, tail: frozenset[str]) -> bool:
        for slack in _SLACK:
            result = simulate(template, start, prefix, tail, tilemap, dt, slack)
            if result is None or graph.segment_at(result[0].hitbox.pos) != seg:
                return False
        return True

    def record(src: int, kind: str, prefix: Inputs, tail: frozenset[str]) -> None:
        nonlocal max_speed
        home = graph.points[src][0]
        for shift in (0.0,) + _SHIFTS:
            start = graph.point_pos(src) + Vector2(shift, 0)
            if shift and graph.segment_at(start) != home:
                continue
            result = simulate(template, start, prefix, tail, tilemap, dt)
            if result is None:
                if shift:
                    continue
                return
            body, inputs, top, trace = result
            max_speed = max(max_speed, top)
            seg = graph.segment_at(body.hitbox.pos)
            if seg is None or seg == home:
                if shift:
                    continue
                return
            dst = graph.nearest_point(seg, body.hitbox.pos.x)
            edge = Edge(src, dst, kind, len(inputs) * dt, inputs, trace, shift)
            if (src, dst) in best and edge.cost >= best[(src, dst)].cost:
                return
            if lands_on(seg, start, prefix, tail):  # a near miss would fail in play
                best[(src, dst)] = edge
                return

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
