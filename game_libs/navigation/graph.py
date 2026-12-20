# -*- coding: utf-8 -*-

"""navigation.graph
___________________________________________________________________________________________________
Navigation graph: walkable segments of the tilemap, standing points on them and the edges
linking points (walk inside a segment, fall or jump between segments).
___________________________________________________________________________________________________
(c) Lafiteau Franck 2026
"""

from __future__ import annotations
from dataclasses import dataclass, field
from math import ceil, hypot
from typing import TYPE_CHECKING

from ..geometry import Vector2

if TYPE_CHECKING:
    from ..level.tilemap import TilemapData

# distance (px) under which a body's center counts as standing on a segment
STAND_TOLERANCE = 2.0


@dataclass(frozen=True)
class Segment:
    """Maximal horizontal run of tiles a body can stand on."""
    id: int
    row: int        # tile row of the floor
    x0: int         # first tile column (inclusive)
    x1: int         # last tile column (inclusive)
    y: float        # body center y when standing on it


@dataclass(frozen=True)
class Edge:
    """Move from point src to point dst."""
    src: int
    dst: int
    kind: str                               # "walk" | "fall" | "jump"
    cost: float                             # seconds
    inputs: tuple[frozenset[str], ...] = () # held keys per tick, empty for "walk"
    trace: tuple[tuple[float, float], ...] = ()  # simulated offset from the start after each tick
    offset: float = 0.0                     # px, the edge starts this far from src's position
    speed_in: int = 0                       # speed class at the start (see SPEEDS)
    speed_out: int = 0                      # speed class at the end
    action: frozenset[str] = frozenset()    # "walk": key held while walking it


# Speed classes of a body on the ground: sign = direction (1 right, -1 left), 1 = half run,
# 2 = full run, 0 = standing. A graph state is (point, speed class).
SPEEDS = (-2, -1, 0, 1, 2)


def state_id(pid: int, speed: int) -> int:
    return pid * len(SPEEDS) + speed + 2


# px: wall nodes sit on a vertical grid of this step; a body stuck to a wall is on the node of
# its grid cell (within half a step)
WALL_STEP = 48.0
WALL_SNAP = WALL_STEP / 2


@dataclass
class WallNode:
    """Where a body hangs stuck to a wall (wall sticking), ready to wall jump."""
    id: int
    x: float            # body center while stuck
    y: float
    facing: float       # 1.0: the wall is on the right, -1.0: on the left


@dataclass
class NavGraph:
    """Walkable segments, standing points and edges for one body profile on one map."""
    tile_size: int
    body_size: tuple[int, int]
    segments: list[Segment]
    points: list[tuple[int, float]]         # (segment id, body center x); wall nodes: (-1 - wall id, x)
    edges: dict[int, list[Edge]]            # by src point
    max_speed: float                        # px/s, bound used by the A* heuristic
    run_speed: float = 0.0                  # px/s, full ground run speed (speed class 2)
    seg_points: dict[int, list[int]] = field(init=False, repr=False)
    walls: list[WallNode] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.seg_points = {s.id: [] for s in self.segments}
        for pid, (seg, _) in enumerate(self.points):
            if seg >= 0:
                self.seg_points[seg].append(pid)

    def point_pos(self, pid: int) -> Vector2:
        """Body center when standing on point pid (or stuck to its wall)."""
        seg, x = self.points[pid]
        if seg < 0:
            return Vector2(x, self.walls[-1 - seg].y)
        return Vector2(x, self.segments[seg].y)

    def speed_class(self, vx: float) -> int:
        """Nearest speed class of a horizontal speed."""
        half = abs(vx) / max(self.run_speed, 1e-6) * 2       # 0, 1 or 2 at the nominal speeds
        size = min(2, int(half + 0.5))
        return 0 if size == 0 else (size if vx > 0 else -size)

    def in_class(self, vx: float, speed: int) -> bool:
        """vx is close enough to speed class `speed` to start an edge simulated from it."""
        lo, hi = speed_band(speed, self.run_speed)
        return lo <= vx <= hi

    def is_wall(self, pid: int) -> bool:
        return self.points[pid][0] < 0

    def wall_of(self, pid: int) -> WallNode:
        return self.walls[-1 - self.points[pid][0]]

    def add_wall(self, x: float, y: float, facing: float) -> int:
        """New wall node at the grid cell of y; returns its point id."""
        wall = WallNode(len(self.walls), x, round(y / WALL_STEP) * WALL_STEP, facing)
        self.walls.append(wall)
        self.points.append((-1 - wall.id, x))
        return len(self.points) - 1

    def wall_at(self, pos: Vector2, facing: float) -> int | None:
        """Point id of the wall node a body stuck at pos (facing the wall) is on, if any."""
        cell = round(pos.y / WALL_STEP) * WALL_STEP
        for pid in range(len(self.points) - len(self.walls), len(self.points)):
            seg, x = self.points[pid]
            wall = self.walls[-1 - seg]
            if wall.facing == facing and wall.y == cell and abs(x - pos.x) <= 2.0:
                return pid
        return None

    def wall_near(self, pos: Vector2, facing: float) -> int | None:
        """Wall node closest to a body stuck (or sliding) at pos, on the same wall face, within
        a grid step: where to go to reach someone hanging there."""
        best, best_dy = None, WALL_STEP
        for pid in range(len(self.points) - len(self.walls), len(self.points)):
            wall = self.walls[-1 - self.points[pid][0]]
            dy = abs(wall.y - pos.y)
            if wall.facing == facing and abs(wall.x - pos.x) <= 2.0 and dy <= best_dy:
                best, best_dy = pid, dy
        return best

    def same_face(self, pid: int, pos: Vector2, facing: float) -> bool:
        """A body stuck at pos (facing the wall) hangs on the wall face of node pid."""
        wall = self.wall_of(pid)
        return wall.facing == facing and abs(wall.x - pos.x) <= 2.0

    def _span(self, seg: Segment) -> tuple[float, float]:
        ts = self.tile_size
        return seg.x0 * ts, (seg.x1 + 1) * ts

    def segment_at(self, pos: Vector2) -> int | None:
        """Segment the body centered at pos stands on (its feet overlap the segment)."""
        half = self.body_size[0] / 2
        best, best_dx = None, None
        for seg in self.segments:
            if abs(pos.y - seg.y) > STAND_TOLERANCE:
                continue
            left, right = self._span(seg)
            if pos.x + half <= left or pos.x - half >= right:
                continue
            dx = 0.0 if left <= pos.x < right else min(abs(pos.x - left), abs(pos.x - right))
            if best is None or dx < best_dx:
                best, best_dx = seg.id, dx
        return best

    def project(self, pos: Vector2) -> int | None:
        """First segment straight below pos (or under it), else the nearest segment."""
        below = [s for s in self.segments
                 if self._span(s)[0] <= pos.x < self._span(s)[1] and s.y >= pos.y - STAND_TOLERANCE]
        if below:
            return min(below, key=lambda s: s.y).id
        if not self.segments:
            return None

        def distance(seg: Segment) -> float:
            left, right = self._span(seg)
            return hypot(min(max(pos.x, left), right) - pos.x, seg.y - pos.y)
        return min(self.segments, key=distance).id

    def nearest_point(self, seg: int, x: float) -> int:
        """Point of segment seg closest to x."""
        return min(self.seg_points[seg], key=lambda pid: abs(self.points[pid][1] - x))


# speed bands (fractions of the full run speed) an edge from each speed class must tolerate
STAND_SPEED = 8.0       # px/s: below this a body counts as standing
HALF_BAND = (0.4, 0.6)
FULL_BAND = (0.9, 1.0)


def speed_band(speed: int, run_speed: float) -> tuple[float, float]:
    """Horizontal speeds (px/s, signed) belonging to speed class `speed`."""
    if speed == 0:
        return -STAND_SPEED, STAND_SPEED
    lo, hi = HALF_BAND if abs(speed) == 1 else FULL_BAND
    if speed > 0:
        return lo * run_speed, hi * run_speed
    return -hi * run_speed, -lo * run_speed


def nominal_speed(speed: int, run_speed: float) -> float:
    """Typical horizontal speed of class `speed`."""
    if speed == 0:
        return 0.0
    lo, hi = HALF_BAND if abs(speed) == 1 else FULL_BAND
    return (lo + hi) / 2 * run_speed * (1 if speed > 0 else -1)


def find_segments(tilemap: TilemapData, body_size: tuple[int, int]) -> list[Segment]:
    """Runs of solid tiles with enough free tiles above for a body of body_size."""
    ts = tilemap.tileset.tile_size
    h = ceil(body_size[1] / ts)

    def solid(x: int, y: int) -> bool:
        return tilemap._hitbox_at(x, y)

    segments: list[Segment] = []
    for row in range(1, tilemap.height):
        start = None
        for x in range(tilemap.width + 1):
            ok = x < tilemap.width and solid(x, row) and not any(
                solid(x, row - k) for k in range(1, h + 1)) and row - h >= 0
            if ok and start is None:
                start = x
            elif not ok and start is not None:
                segments.append(Segment(len(segments), row, start, x - 1, row * ts - body_size[1] / 2))
                start = None
    return segments


def make_points(segments: list[Segment], tile_size: int) -> list[tuple[int, float]]:
    """One standing point per tile column, at the tile center."""
    return [(seg.id, c * tile_size + tile_size / 2) for seg in segments for c in range(seg.x0, seg.x1 + 1)]
