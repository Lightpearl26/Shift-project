# -*- coding: utf-8 -*-

"""navigation.build
___________________________________________________________________________________________________
Builds a navigation graph by simulating, with the game's own physics step, falls and jumps from
ground points (standing or running) and wall nodes, and recording where the body lands; the
simulations run in worker processes.
___________________________________________________________________________________________________
(c) Lafiteau Franck 2026
"""

from __future__ import annotations
import multiprocessing
import os
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from copy import copy
from dataclasses import replace
from math import ceil, floor
from threading import Thread
from time import sleep
from typing import TYPE_CHECKING
from uuid import uuid4

from .. import logger
from ..ecs_core import physics
from ..ecs_core.components import EntityState
from ..geometry import Rect, Vector2
from ..header import KAEL
from .graph import (SPEEDS, STAND_SPEED, WALL_SNAP, Edge, NavGraph, find_segments, make_points,
                    nominal_speed, speed_band)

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
START_SPEED = STAND_SPEED  # px/s of horizontal speed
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
         tilemap: TilemapData, dt: float,
         prev: frozenset[str] = frozenset()) -> tuple[Body, Inputs, float, tuple] | None:
    """Simulation loop of simulate(), from any starting body (standing, running or stuck to a
    wall); prev: keys held on the tick before."""
    on_wall = body.state.has_any_flags("WALL_STICKING", "WALL_SLIDING")
    return _resume(body, start, prefix, tail, tilemap, dt, prev, 0, on_wall, not on_wall, 0.0, [], [])


def _ended(state, airborne: bool, off_wall: bool, sticks: bool) -> tuple[bool, bool, bool]:
    """After a tick: (edge over, airborne, off_wall) — landed, or stuck to a wall."""
    if state.has_flag("ON_GROUND"):
        return airborne, airborne, off_wall
    if not state.has_any_flags("WALL_STICKING", "WALL_SLIDING"):
        return False, True, True
    return sticks and off_wall and state.has_flag("WALL_STICKING"), True, off_wall


def _resume(body: Body, start: Vector2, prefix: Inputs, tail: frozenset[str], tilemap: TilemapData,
            dt: float, prev: frozenset[str], first: int, airborne: bool, off_wall: bool,
            top: float, played: list, trace: list) -> tuple[Body, Inputs, float, tuple] | None:
    """play() from tick `first` on, with what earlier ticks accumulated."""
    sticks = body.wstick is not None
    for i in range(first, ceil(MAX_EDGE_TIME / dt)):
        cur = prefix[i] if i < len(prefix) else tail
        physics.step(body, physics.key_states(prev, cur), tilemap, dt)
        prev = cur
        played.append(cur)
        trace.append((body.hitbox.pos.x - start.x, body.hitbox.pos.y - start.y))
        top = max(top, body.vel.value.length())
        over, airborne, off_wall = _ended(body.state, airborne, off_wall, sticks)
        if over:
            return body, tuple(played), top, tuple(trace)
    return None


class _Recorder:
    """Map stand-in that answers from `world` and logs every question map_collide asks."""
    __slots__ = ("world", "log")

    def __init__(self, world: TilemapData) -> None:
        self.world, self.log = world, []

    def colliderect(self, rect: Rect, who: str = KAEL) -> bool:
        answer = self.world.colliderect(rect, who)
        self.log.append((0, rect.x, rect.y, rect.w, rect.h, answer))
        return answer

    def free_steps(self, rect: Rect, axis: str, sign: int, n: int, who: str = KAEL) -> int:
        answer = self.world.free_steps(rect, axis, sign, n, who)
        self.log.append((1, rect.x, rect.y, rect.w, rect.h, answer, axis, sign, n))
        return answer

    def touch(self, rect: Rect, who: str = KAEL) -> dict:
        answer = self.world.touch(rect, who)
        self.log.append((2, rect.x, rect.y, rect.w, rect.h, _sides(answer)))
        return answer


def _sides(touch: dict) -> tuple:
    return touch["left"], touch["right"], touch["top"], touch["bottom"]


def _snapshot(body: Body) -> Body:
    snap = _copy(body)
    snap.hitbox.pos = Vector2(body.hitbox.pos)
    snap.next_pos.value = Vector2(body.next_pos.value)
    snap.vel.value = Vector2(body.vel.value)
    return snap


def _moved(body: Body, dx: int, dy: int) -> Body:
    """Copy of a snapshot translated by (dx, dy)."""
    out = _snapshot(body)
    out.hitbox.pos = Vector2(body.hitbox.pos.x + dx, body.hitbox.pos.y + dy)
    out.next_pos.value = Vector2(body.next_pos.value.x + dx, body.next_pos.value.y + dy)
    return out


def _state(body: Body) -> tuple:
    """Everything a tick reads from a body besides its position."""
    jump, wstick, col = body.jump, body.wstick, body.col
    return (body.vel.x, body.vel.y, body.state.flags, body.xdir.value,
            None if jump is None else (jump.direction, jump.time_left, jump.forced),
            None if wstick is None else wstick.time_left,
            None if col is None else (col.left, col.right, col.top, col.bottom))


class _Ref:
    """
    Reference trajectory, grown on demand: ticks[j] is the body after the tick playing input
    first + j, and the map questions that tick asked (with their answers in the reference world).
    """
    __slots__ = ("ticks", "body", "recorder", "prev", "first", "prefix", "tail", "void")

    def __init__(self, body: Body, world: TilemapData, void: TilemapData, prev: frozenset[str],
                 first: int, prefix: Inputs, tail: frozenset[str]) -> None:
        self.ticks: list[tuple[Body, list, float]] = []
        self.body, self.recorder, self.void = body, _Recorder(world), void
        self.prev, self.first, self.prefix, self.tail = prev, first, prefix, tail

    def tick(self, j: int, dt: float) -> tuple[Body, list, float]:
        ticks, body, recorder = self.ticks, self.body, self.recorder
        while len(ticks) <= j:
            i = self.first + len(ticks)
            cur = self.prefix[i] if i < len(self.prefix) else self.tail
            recorder.log = []
            physics.step(body, physics.key_states(self.prev, cur), recorder, dt)
            self.prev = cur
            ticks.append((_snapshot(body), recorder.log, body.vel.value.length()))
            col = body.col
            if not (col.left or col.right or col.top or col.bottom):
                recorder.world = self.void      # in the open: nothing below the start either
        return ticks[j]


class Sweeper:
    """
    Plays edges by translating trajectories simulated once in an empty reference world: the
    physics only depends on the map through the questions map_collide asks it, so a translated
    trajectory holds on the real map for as long as the map gives the same answers. From the
    first tick it does not, that tick is simulated on the real map, then a reference trajectory
    from the new state takes over as soon as the body is in the open again.
    """

    def __init__(self, template: Body, tilemap: TilemapData, dt: float) -> None:
        self.tilemap, self.dt = tilemap, dt
        self.cap = ceil(MAX_EDGE_TIME / dt)
        ts = tilemap.tileset.tile_size
        w, h = template.hitbox.size
        self._void = _reference_world(ts, lambda x, y: False)
        self._origin = Vector2(200 * ts, 100 * ts)
        self._worlds = {
            "ground": (_reference_world(ts, lambda x, y: y == 120),
                       Vector2(200 * ts + ts // 2, 120 * ts - h / 2)),
            1.0: (_wall_world(ts, 1.0), Vector2(200 * ts - w / 2, 120 * ts)),
            -1.0: (_wall_world(ts, -1.0), Vector2(201 * ts + w / 2, 120 * ts)),
        }
        self._refs: dict = {}
        self._answers: dict = {}

    def run(self, body: Body, start: Vector2, prefix: Inputs, tail: frozenset[str],
            prev: frozenset[str]) -> tuple[Body, Inputs, float, tuple] | None:
        on_wall = body.state.has_flag("WALL_STICKING")
        place_at = body.xdir.value if on_wall else "ground"
        world, origin = self._worlds[place_at]
        dx, dy = body.hitbox.pos.x - origin.x, body.hitbox.pos.y - origin.y
        if dx != int(dx) or dy != int(dy):
            return play(body, start, prefix, tail, self.tilemap, self.dt, prev)
        dx, dy = int(dx), int(dy)
        key = (place_at, _state(body), prev, 0, prefix, tail)
        ref = self._refs.get(key)
        if ref is None:
            ref = self._refs[key] = _Ref(_moved(body, -dx, -dy), world, self._void, prev, 0,
                                         prefix, tail)
        on_wall = body.state.has_any_flags("WALL_STICKING", "WALL_SLIDING")
        return self._follow(ref, dx, dy, body, start, prefix, tail, prev, on_wall)

    def _open_ref(self, body: Body, prev: frozenset[str], first: int, prefix: Inputs,
                  tail: frozenset[str]) -> tuple[_Ref, int, int]:
        """Reference from body's state in the void world, and its integer offset."""
        x, y = body.hitbox.pos.x, body.hitbox.pos.y
        fx, fy = x - floor(x), y - floor(y)
        dx, dy = int(floor(x) - self._origin.x), int(floor(y) - self._origin.y)
        key = ("open", fx, fy, _state(body), prev, first, prefix, tail)
        ref = self._refs.get(key)
        if ref is None:
            ref = self._refs[key] = _Ref(_moved(body, -dx, -dy), self._void, self._void, prev,
                                         first, prefix, tail)
        return ref, dx, dy

    def _same(self, queries: list, dx: int, dy: int) -> bool:
        """The real map answers the tick's questions, translated by (dx, dy), the same way."""
        tilemap, answers = self.tilemap, self._answers
        for query in queries:
            kind, x, y, w, h, expected = query[:6]
            key = (kind, x + dx, y + dy, w, h) + query[6:]
            answer = answers.get(key)
            if answer is None:
                rect = Rect(x + dx, y + dy, w, h)
                if kind == 0:
                    answer = tilemap.colliderect(rect)
                elif kind == 1:
                    answer = tilemap.free_steps(rect, *query[6:])
                else:
                    answer = _sides(tilemap.touch(rect))
                answers[key] = answer
            if answer != expected:
                return False
        return True

    def _follow(self, ref: _Ref | None, dx: int, dy: int, body: Body, start: Vector2,
                prefix: Inputs, tail: frozenset[str], prev: frozenset[str], on_wall: bool):
        dt, cap = self.dt, self.cap
        airborne, off_wall, sticks = on_wall, not on_wall, body.wstick is not None
        played: list[frozenset[str]] = []
        trace: list[tuple[float, float]] = []
        top = 0.0
        while len(played) < cap:
            if ref is not None:                 # sweep along the reference while it holds
                j, moved = 0, False
                while len(played) < cap:
                    snap, queries, speed = ref.tick(j, dt)
                    if not self._same(queries, dx, dy):
                        break
                    i = len(played)
                    cur = prefix[i] if i < len(prefix) else tail
                    played.append(cur)
                    pos = snap.hitbox.pos
                    trace.append((pos.x + dx - start.x, pos.y + dy - start.y))
                    top = max(top, speed)
                    over, airborne, off_wall = _ended(snap.state, airborne, off_wall, sticks)
                    if over:
                        return _moved(snap, dx, dy), tuple(played), top, tuple(trace)
                    prev, last, moved, j = cur, snap, True, j + 1
                if moved:
                    body = _moved(last, dx, dy)
                ref = None
                if len(played) >= cap:
                    break
            # one tick on the real map
            i = len(played)
            cur = prefix[i] if i < len(prefix) else tail
            physics.step(body, physics.key_states(prev, cur), self.tilemap, dt)
            prev = cur
            played.append(cur)
            trace.append((body.hitbox.pos.x - start.x, body.hitbox.pos.y - start.y))
            top = max(top, body.vel.value.length())
            over, airborne, off_wall = _ended(body.state, airborne, off_wall, sticks)
            if over:
                return body, tuple(played), top, tuple(trace)
            col = body.col
            if not (col.left or col.right or col.top or col.bottom):
                ref, dx, dy = self._open_ref(body, prev, len(played), prefix, tail)
        return None


def _reference_world(tile_size: int, solid) -> TilemapData:
    """402x240-tile reference world whose tile (x, y) is solid when solid(x, y)."""
    from ..level.tilemap import TilemapData
    width, height = 402, 240
    grid = [[0 if solid(x, y) else -1 for x in range(width)] for y in range(height)]
    return TilemapData("reference", width, height, _solid_tileset(tile_size), "", "", grid, [])


def _wall_world(tile_size: int, facing: float) -> TilemapData:
    """Reference world of a body stuck to a wall: one endless solid column at x = 200."""
    return _reference_world(tile_size, lambda x, y: x == 200)


def _direction(speed: int) -> str | None:
    return None if speed == 0 else ("RIGHT" if speed > 0 else "LEFT")


def _prev_keys(speed: int) -> frozenset[str]:
    """Keys held on the tick before an edge starting at speed class `speed`."""
    direction = _direction(speed)
    return frozenset({direction}) if direction else frozenset()


def measure_steps(template: Body, tile_size: int, dt: float, run_speed: float, classify) -> list:
    """
    One tile of walking on flat ground from each speed class with each key (hold LEFT, hold
    RIGHT, release): (speed in, key, direction moved, seconds, speed class out).
    """
    tilemap = _flat_ground(tile_size)
    steps = []
    for speed in SPEEDS:
        for key in ("LEFT", "RIGHT", None):
            held = frozenset({key}) if key else frozenset()
            body = place(template, Vector2(200 * tile_size, 4 * tile_size - template.hitbox.size[1] / 2))
            body.vel.x = nominal_speed(speed, run_speed)
            x0 = body.hitbox.pos.x
            prev = held if key == _direction(speed) else frozenset()
            for tick in range(1, int(3.0 / dt)):
                physics.step(body, physics.key_states(prev, held), tilemap, dt)
                prev = held
                moved = body.hitbox.pos.x - x0
                if abs(moved) >= tile_size:
                    steps.append((speed, held, 1 if moved > 0 else -1, tick * dt, classify(body.vel.x)))
                    break
                if not key and abs(body.vel.x) < 1.0:
                    break
    return steps


class _Builder:
    """
    Graph scaffolding of one (map, body profile) and the simulation of air edges from given
    sources. Kept per process: a build hands batches of sources to worker processes, each
    playing them on its own builder, and merges what they keep.
    """

    def __init__(self, tilemap: TilemapData, template: Body, dt: float) -> None:
        self.tilemap, self.template, self.dt = tilemap, template, dt
        ts = tilemap.tileset.tile_size
        size = tuple(template.hitbox.size)
        segments = find_segments(tilemap, size)
        self.graph = graph = NavGraph(ts, size, segments, make_points(segments, ts), {}, 1.0)
        self.runup, self.ground_speed = measure_ground_run(template, ts, dt)
        graph.run_speed = self.ground_speed
        self.max_speed = self.ground_speed
        self.full = full = measure_full_hold(template, ts, dt)
        self.holds = sorted({h for h in (1, 2, full) if 0 < h <= full})
        self.moving_holds = sorted({h for h in (2, full) if 0 < h <= full})
        self.sweeper = Sweeper(template, tilemap, dt)
        self.best: dict[tuple, Edge] = {}
        # candidates per (src, speed in, dst, speed out): (edge, prefix, tail), checked for
        # slack once all are known
        self.candidates: dict[tuple, list] = {}

    # ----- sources ----- #
    def ground_sources(self) -> list[int]:
        """Ground points edges are tried from: segment ends, and every other point."""
        sources = set()
        for seg in self.graph.segments:
            pids = self.graph.seg_points[seg.id]
            sources |= set(pids[::2]) | {pids[0], pids[-1]}
        return sorted(sources)

    def from_ground(self, pid: int) -> None:
        graph = self.graph
        pids = graph.seg_points[graph.points[pid][0]]
        for end, out in ((pids[0], -1), (pids[-1], 1)):
            if pid == end:                              # walk off the edge, standing or running
                held = frozenset({_direction(out)})
                for size in (0, 1, 2):
                    if size == 0 or self.can_run(pid, size * out):
                        self.record(pid, size * out, "fall", (), held)
        for direction in ("LEFT", "RIGHT", None):       # standing jumps, run-ups included
            tail = frozenset({direction}) if direction else frozenset()
            for prefix in _variants(direction, self.holds, self.runup):
                self.record(pid, 0, "jump", prefix, tail)
        for speed in (-2, -1, 1, 2):                    # jumps in the stride
            if not self.can_run(pid, speed):
                continue
            ahead = frozenset({_direction(speed)})
            for tail in (ahead, frozenset()):
                for n in self.moving_holds:
                    self.record(pid, speed, "jump", ((ahead | {"JUMP"}),) * n, tail)

    def from_wall(self, pid: int) -> None:
        # full wall jumps, steering away from the wall or back toward it (climbing it)
        for direction in ("LEFT", "RIGHT"):
            tail = frozenset({direction})
            self.record(pid, 0, "jump", (tail | {"JUMP"},) * self.full, tail)

    def can_run(self, pid: int, speed: int) -> bool:
        """A body can pass ground point pid at speed class `speed`: the ground stretch it covers
        around the point (a tick of travel behind, the start slack ahead) is free of walls."""
        lo, hi = speed_band(speed, self.ground_speed)
        top = max(abs(lo), abs(hi))
        reach = round(top * self.dt / 2 + 2.0)
        way = 1 if speed > 0 else -1
        pos = self.graph.point_pos(pid)
        w, h = self.template.hitbox.size
        rect = Rect(0, 0, w, h)
        for dx in (-way * (round(top * self.dt) + reach), way * reach):
            rect.center = (pos.x + dx, pos.y - 1)
            if self.tilemap.colliderect(rect):
                return False
        return True

    # ----- simulation ----- #
    def slacks(self, src: int, speed: int) -> tuple:
        """Start offsets the follower may start the edge with: (dx, vx, dy)."""
        if self.graph.is_wall(src):
            return _WALL_SLACK
        if speed == 0:
            return _SLACK
        lo, hi = speed_band(speed, self.ground_speed)
        reach = round((hi if speed > 0 else -lo) * self.dt / 2 + 2.0)  # px in half a tick
        nominal = nominal_speed(speed, self.ground_speed)
        return tuple((dx, v * 0.995 + 0.005 * nominal - nominal, 0.0)
                     for dx in (-reach, reach) for v in (lo, hi))

    def start_body(self, src: int, speed: int, shift: float, slack: tuple[float, ...]) -> Body:
        graph, template = self.graph, self.template
        pos = graph.point_pos(src)
        if graph.is_wall(src):
            return stuck_at(template, pos + Vector2(0, slack[2]), graph.wall_of(src).facing)
        body = place(template, pos + Vector2(shift + slack[0], 0))
        body.vel.x = nominal_speed(speed, self.ground_speed) + slack[1] * (0.99 if speed == 0 else 1.0)
        if speed:
            body.xdir.value = 1.0 if speed > 0 else -1.0
        return body

    def run(self, src: int, speed: int, shift: float, slack: tuple[float, ...], prefix: Inputs,
            tail: frozenset[str]):
        start = self.graph.point_pos(src) + Vector2(shift, 0)
        return self.sweeper.run(self.start_body(src, speed, shift, slack), start, prefix, tail,
                                _prev_keys(speed))

    def arrival(self, body: Body, create: bool) -> int | None:
        """Segment id (>= 0) or wall node point id encoded as -1 - pid where the body ended."""
        graph = self.graph
        if body.state.has_flag("ON_GROUND"):
            return graph.segment_at(body.hitbox.pos)
        pid = graph.wall_at(body.hitbox.pos, body.xdir.value)
        if pid is None and create and len(graph.walls) < MAX_WALL_NODES:
            pid = graph.add_wall(body.hitbox.pos.x, body.hitbox.pos.y, body.xdir.value)
        return None if pid is None else -1 - pid

    def home(self, src: int) -> int:
        return -1 - src if self.graph.is_wall(src) else self.graph.points[src][0]

    def same_end(self, where: int, body: Body) -> bool:
        """body ended where the edge does: same segment, or stuck to the same wall face
        (the follower replans from the cell it actually sticks at)."""
        if where >= 0:
            return body.state.has_flag("ON_GROUND") and self.graph.segment_at(body.hitbox.pos) == where
        return body.state.has_flag("WALL_STICKING") \
            and self.graph.same_face(-1 - where, body.hitbox.pos, body.xdir.value)

    def lands_on(self, where: int, src: int, speed: int, shift: float, prefix: Inputs,
                 tail: frozenset[str]) -> bool:
        for slack in self.slacks(src, speed):
            result = self.run(src, speed, shift, slack, prefix, tail)
            if result is None or not self.same_end(where, result[0]):
                return False
        return True

    def make_edge(self, src: int, speed: int, kind: str, where: int, result,
                  shift: float = 0.0) -> Edge:
        body, inputs, _, trace = result
        if where < 0:
            dst, out = -1 - where, 0
        else:
            dst = self.graph.nearest_point(where, body.hitbox.pos.x)
            out = self.graph.speed_class(body.vel.x)
        return Edge(src, dst, kind, len(inputs) * self.dt, inputs, trace, shift, speed, out)

    def record(self, src: int, speed: int, kind: str, prefix: Inputs, tail: frozenset[str]) -> None:
        result = self.run(src, speed, 0.0, (0.0, 0.0, 0.0), prefix, tail)
        if result is None:
            return
        self.max_speed = max(self.max_speed, result[2])
        where = self.arrival(result[0], True)
        if where is None or where == self.home(src):
            return
        edge = self.make_edge(src, speed, kind, where, result)
        key = (src, speed, edge.dst, edge.speed_out)
        self.candidates.setdefault(key, []).append((edge, prefix, tail))

    def robust(self, edge: Edge, prefix: Inputs, tail: frozenset[str]) -> Edge | None:
        """edge if it still lands from the follower's start slack, else a shifted start that does."""
        graph = self.graph
        where = -1 - edge.dst if graph.is_wall(edge.dst) else graph.points[edge.dst][0]
        if self.lands_on(where, edge.src, edge.speed_in, 0.0, prefix, tail):
            return edge
        if graph.is_wall(edge.src):
            return None
        speed = edge.speed_in
        for shift in _SHIFTS:
            if graph.segment_at(graph.point_pos(edge.src) + Vector2(shift, 0)) != self.home(edge.src):
                continue
            result = self.run(edge.src, speed, shift, (0.0, 0.0, 0.0), prefix, tail)
            if result is None or not self.same_end(where, result[0]):
                continue
            if self.lands_on(where, edge.src, speed, shift, prefix, tail):
                where = self.arrival(result[0], True)
                return self.make_edge(edge.src, speed, edge.kind, where, result, shift)
        return None

    def resolve(self) -> None:
        """Keep, per (src, speed in, dst, speed out), the fastest candidate surviving the slack."""
        for options in self.candidates.values():
            for edge, prefix, tail in sorted(options, key=lambda option: option[0].cost):
                kept = self.robust(edge, prefix, tail)
                if kept is not None:
                    key = (kept.src, kept.speed_in, kept.dst, kept.speed_out)
                    if key not in self.best or kept.cost < self.best[key].cost:
                        self.best[key] = kept
                    break
        self.candidates.clear()

    # ----- exchange between processes ----- #
    def export(self, pid: int):
        """Point id portable to another builder of the same map: ground point ids are the same
        everywhere, wall nodes travel as their position and facing."""
        if not self.graph.is_wall(pid):
            return pid
        wall = self.graph.wall_of(pid)
        return (wall.x, wall.y, wall.facing)

    def adopt(self, point) -> int | None:
        """Point id of an exported point here (the wall node created if new and room is left)."""
        if isinstance(point, int):
            return point
        x, y, facing = point
        pid = self.graph.wall_at(Vector2(x, y), facing)
        if pid is None and len(self.graph.walls) < MAX_WALL_NODES:
            pid = self.graph.add_wall(x, y, facing)
        return pid

    def play_batch(self, ground: list[int], walls: list) -> tuple[list[Edge], float]:
        """Air edges kept from these sources, with their points exported."""
        for point in walls:
            pid = self.adopt(point)
            if pid is not None:
                self.from_wall(pid)
        for pid in ground:
            self.from_ground(pid)
        self.resolve()
        kept = [replace(edge, src=self.export(edge.src), dst=self.export(edge.dst))
                for edge in self.best.values()]
        self.best.clear()
        return kept, self.max_speed


# builder of the current build in this process (worker processes keep theirs between batches)
_BUILDERS: dict = {}


def _play_batch(token: str, tilemap: TilemapData, template: Body, dt: float,
                ground: list[int], walls: list) -> tuple[list[Edge], float]:
    builder = _BUILDERS.get(token)
    if builder is None:
        _BUILDERS.clear()
        builder = _BUILDERS[token] = _Builder(tilemap, template, dt)
    return builder.play_batch(ground, walls)


_POOL = None
_BREAKS = 0         # times the worker processes died: after MAX_BREAKS, builds stay serial
MAX_BREAKS = 2
WORKERS = min(8, (os.cpu_count() or 1) - 1)     # graph build worker processes (< 2: serial)


def _end_with_the_game() -> None:
    """In each worker process: end when the game does, even if it crashes or is killed. Without
    it they wait for ever, each with its half gigabyte."""
    game = multiprocessing.parent_process()

    def watch() -> None:
        game.join()
        os._exit(1)

    if game is not None:
        Thread(target=watch, name="end with the game", daemon=True).start()


def _pool():
    """Worker processes shared by every build (started once), None to build serially."""
    global _POOL
    if WORKERS < 2 or _BREAKS >= MAX_BREAKS \
            or multiprocessing.current_process().name != "MainProcess":
        return None
    if _POOL is None:
        try:
            _POOL = ProcessPoolExecutor(WORKERS, initializer=_end_with_the_game)
        except (OSError, NotImplementedError, ValueError) as error:
            logger.warning(f"[Navigation] no worker processes, building serially: {error}")
            return None
    return _POOL


def _pid_after(delay: float) -> int:
    sleep(delay)
    return os.getpid()


def warm_up(wait: bool = True) -> None:
    """Start the worker processes now (each takes about a second to start), waiting until every
    one of them answers or, with wait False, letting them start in the background."""
    pool = _pool()
    if pool is not None:
        try:
            futures = [pool.submit(_pid_after, 0.0) for _ in range(WORKERS)]
            if wait:
                # tasks that hold a worker a moment, until each worker has run one
                answered = {future.result() for future in futures}
                for _ in range(20):
                    if len(answered) >= WORKERS:
                        break
                    answered |= {f.result() for f in [pool.submit(_pid_after, 0.1)
                                                      for _ in range(WORKERS)]}
        except BrokenProcessPool as error:
            logger.warning(f"[Navigation] worker processes failed to start: {error}")
            shut_down(broken=True)


def shut_down(broken: bool = False) -> None:
    """Stop the worker processes (broken: they died, counted toward giving them up)."""
    global _POOL, _BREAKS
    _BREAKS += broken
    if _POOL is not None:
        pool, _POOL = _POOL, None
        pool.shutdown(wait=False, cancel_futures=True)


def _portable(tilemap: TilemapData) -> TilemapData:
    """The tilemap reduced to what physics reads (no textures): sendable to another process."""
    from ..level.tilemap import TileData, TilemapData, TilesetData
    tiles = [TileData(graphics=(), hitbox=tile.hitbox, size=tile.size, stops=tile.stops)
             for tile in tilemap.tileset.tiles]
    tileset = TilesetData(tilemap.tileset.name, tiles, tilemap.tileset.tile_size)
    return TilemapData(tilemap.name, tilemap.width, tilemap.height, tileset, "", "",
                       [list(row) for row in tilemap.grid], [])


def measure_brakes(template: Body, tile_size: int, dt: float, run_speed: float) -> list:
    """
    Stopping from each moving speed class by holding the opposite key on flat ground:
    (speed in, opposite key, tiles covered before standing, seconds).
    """
    tilemap = _flat_ground(tile_size)
    brakes = []
    for speed in (-2, -1, 1, 2):
        ahead, back = (("RIGHT", "LEFT") if speed > 0 else ("LEFT", "RIGHT"))
        body = place(template, Vector2(200 * tile_size, 4 * tile_size - template.hitbox.size[1] / 2))
        body.vel.x = nominal_speed(speed, run_speed)
        x0, prev, held = body.hitbox.pos.x, frozenset({ahead}), frozenset({back})
        for tick in range(1, int(3.0 / dt)):
            physics.step(body, physics.key_states(prev, held), tilemap, dt)
            prev = held
            if abs(body.vel.x) < STAND_SPEED or body.vel.x * speed < 0:
                moved = abs(body.hitbox.pos.x - x0)
                brakes.append((speed, held, round(moved / tile_size), tick * dt))
                break
    return brakes


def build_navgraph(tilemap: TilemapData, template: Body, dt: float,
                   parallel: bool = True) -> NavGraph:
    """Navigation graph of tilemap for bodies shaped like template (air edges simulated in
    worker processes when parallel and the machine has the cores)."""
    pool = _pool() if parallel else None
    tilemap = _portable(tilemap)
    template = _copy(template)
    template.keys = {}
    builder = _Builder(tilemap, template, dt)
    graph = builder.graph
    token = uuid4().hex
    lanes = 1 if pool is None else 2 * WORKERS
    best: dict[tuple, Edge] = {}

    def play(ground: list[int], walls: list) -> None:
        nonlocal pool
        batches = [(ground[i::lanes], walls[i::lanes]) for i in range(lanes)]
        batches = [batch for batch in batches if batch[0] or batch[1]]
        results = None
        if pool is not None:
            try:
                futures = [pool.submit(_play_batch, token, tilemap, template, dt, g, w)
                           for g, w in batches]
                results = [future.result() for future in futures]
            except BrokenProcessPool as error:
                logger.warning(f"[Navigation] worker processes lost, building serially: {error}")
                shut_down(broken=True)
                pool = None
        if results is None:
            results = [_play_batch(token, tilemap, template, dt, g, w) for g, w in batches]
        for kept, max_speed in results:
            builder.max_speed = max(builder.max_speed, max_speed)
            for edge in kept:
                src, dst = builder.adopt(edge.src), builder.adopt(edge.dst)
                if src is None or dst is None:
                    continue
                edge = replace(edge, src=src, dst=dst)
                key = (src, edge.speed_in, dst, edge.speed_out)
                if key not in best or edge.cost < best[key].cost:
                    best[key] = edge

    play(builder.ground_sources(), [])
    # wall nodes reached by a kept edge: wall jumps from there, which may reach more wall nodes
    expanded: set[int] = set()
    while True:
        todo = sorted({e.dst for e in best.values() if graph.is_wall(e.dst)} - expanded)
        if not todo:
            break
        expanded |= set(todo)
        play([], [builder.export(pid) for pid in todo])
    _BUILDERS.clear()

    ts, ground_speed = graph.tile_size, builder.ground_speed
    edges: dict[int, list[Edge]] = {pid: [] for pid in range(len(graph.points))}
    steps = measure_steps(template, ts, dt, ground_speed, graph.speed_class)
    brakes = measure_brakes(template, ts, dt, ground_speed)
    for seg in graph.segments:
        pids = graph.seg_points[seg.id]
        for a, b in zip(pids, pids[1:]):
            for speed, held, way, cost, out in steps:
                src, dst = (a, b) if way > 0 else (b, a)
                edges[src].append(Edge(src, dst, "walk", cost, speed_in=speed, speed_out=out,
                                       action=held))
        for i, src in enumerate(pids):                  # braking to a stop
            for speed, held, tiles, cost in brakes:
                j = i + (tiles if speed > 0 else -tiles)
                if 0 <= j < len(pids):
                    edges[src].append(Edge(src, pids[j], "walk", cost, speed_in=speed,
                                           speed_out=0, action=held))
    for edge in best.values():
        edges[edge.src].append(edge)
    graph.edges = edges
    graph.max_speed = builder.max_speed
    return graph
