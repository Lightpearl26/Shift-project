# -*- coding: utf-8 -*-

"""navigation.follower
___________________________________________________________________________________________________
Drives an AI entity along a navigation path by holding keys, exactly like a player would, and
replans whenever the target moves to another segment or the entity strays from the plan. Paths
go through (point, speed class) states: a jump planned from a running state is taken in the
stride, without stopping first.
___________________________________________________________________________________________________
(c) Lafiteau Franck 2026
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import TYPE_CHECKING, Optional

from ..ecs_core.ai_input import set_ai_keys
from ..ecs_core.physics import Body
from ..geometry import Vector2
from ..header import ComponentTypes as C
from .build import START_DISTANCE, START_SPEED
from .graph import nominal_speed, speed_band
from .predict import predict_rest, stop_x
from .search import find_path

if TYPE_CHECKING:
    from ..ecs_core.engine import Engine
    from .graph import Edge, NavGraph
    from .service import NavService

REPLAN_PERIOD = 0.5     # s, replan at least this often
STUCK_TIME = 0.5        # s, holding a direction without moving this long means blocked
STUCK_MOVE = 2.0        # px, movement under which the entity counts as not moving
MAX_STUCK = 3           # successive blocks (or failed jumps) before giving up
NO_KEYS: frozenset[str] = frozenset()


@dataclass
class Target:
    """What a follower moves to: the player (or any entity) or a fixed point."""
    kind: str                       # "player" | "point"
    pos: Vector2
    eid: Optional[int] = None


class PathFollower:
    """Follows (and keeps replanning) a path for one entity."""

    def __init__(self, graph: NavGraph, service: NavService, tolerance: float = 8.0) -> None:
        self.graph = graph
        self.service = service
        self.tolerance = tolerance
        self.status = "running"
        self.path: list[Edge] = []
        self._planned = False
        self._goal_key: int | None = None      # goal segment, or -1 - wall point
        self._since_plan = 0.0
        self._force_replan = False
        self._edge: Edge | None = None      # edge being played
        self._edge_tick = 0
        self._edge_start = Vector2(0, 0)
        self._airborne = False
        self._off_wall = True               # the edge being played has left its starting wall
        self._stuck_time = 0.0
        self._stuck_x: float | None = None
        self._stuck_count = 0
        self._failed_edges = 0

    # ----- public ----- #
    def update(self, engine: Engine, eid: int, level, target: Target, dt: float) -> str:
        """Decide this tick's keys for entity eid; returns "running", "arrived" or "failed"."""
        if self.status != "running":
            return self.status
        self._since_plan += dt
        body = Body.view(engine, eid)
        if target.eid is not None:
            target.pos = Vector2(engine.get_component(target.eid, C.HITBOX).pos)

        if self._arrived(engine, body, target):
            return self._finish(engine, eid, "arrived")
        if body.hitbox.pos.y > (level.tilemap.height + 2) * level.tilemap.tileset.tile_size:
            return self._finish(engine, eid, "failed")      # fell out of the map

        on_ground = body.state.has_flag("ON_GROUND")
        if self._edge is not None:
            held = self._play_edge(body, on_ground)
            if self.status != "running":
                return self._finish(engine, eid, self.status)
            if held is not None:
                set_ai_keys(engine, eid, held)
                return self.status
        wall = None
        if not on_ground and body.state.has_flag("WALL_STICKING"):
            wall = self.graph.wall_at(body.hitbox.pos, body.xdir.value)
        if not on_ground and wall is None:
            set_ai_keys(engine, eid, NO_KEYS)
            return self.status

        goal, goal_wall = self._goal(engine, level, target)
        if goal_wall is not None:
            goal_seg, goal_key = None, -1 - goal_wall
        else:
            goal_seg = self.graph.project(goal)
            if goal_seg is None:
                return self._finish(engine, eid, "failed")
            goal_key = goal_seg
        if wall is not None:
            here, start = None, wall
            if not (self.path and self.path[0].src == wall):
                self._force_replan = True       # stuck to another cell than planned
        else:
            here = self.graph.segment_at(body.hitbox.pos)
            if here is None:
                here = self.graph.project(body.hitbox.pos)
            start = self._start_point(here, body)
        speed = 0 if wall is not None else self.graph.speed_class(body.vel.x)

        if self._needs_replan(goal_key) and self.service.try_search(self):
            path = find_path(self.graph, start, goal_seg, goal.x, goal_wall, speed)
            if path is None:
                return self._finish(engine, eid, "failed")
            self.path, self._planned, self._goal_key = path, True, goal_key
            self._since_plan, self._force_replan = 0.0, False
        if not self._planned:
            set_ai_keys(engine, eid, NO_KEYS)
            return self.status

        if wall is not None:
            held = self._jump_off(engine, eid, body, wall)
        else:
            held = self._walk_or_start(engine, eid, body, level, here, goal_seg, goal.x, dt,
                                       target.eid is not None)
        if self.status == "running":
            set_ai_keys(engine, eid, held)
        return self.status

    # ----- steps ----- #
    def _arrived(self, engine: Engine, body: Body, target: Target) -> bool:
        if target.eid is not None:
            other = engine.get_component(target.eid, C.HITBOX).rect.inflate(2, 2)
            return body.hitbox.rect.colliderect(other)
        if not body.state.has_flag("ON_GROUND") \
                or abs(body.hitbox.pos.x - target.pos.x) > self.tolerance:
            return False
        goal = self.graph.project(target.pos)
        here = self.graph.segment_at(body.hitbox.pos)
        if here is None:        # standing on another entity: as close as it gets if above the goal
            return self.graph.project(body.hitbox.pos) == goal
        return here == goal

    def _goal(self, engine: Engine, level, target: Target) -> tuple[Vector2, int | None]:
        """
        Where to go: the target, or where an airborne target entity will land or stick; with
        the wall node to reach when the target hangs (or will hang) on a wall.
        """
        if target.eid is None:
            return target.pos, None
        other = Body.view(engine, target.eid)
        if other.state.has_any_flags("WALL_STICKING", "WALL_SLIDING"):
            return target.pos, self.graph.wall_near(other.hitbox.pos, other.xdir.value)
        if not other.state.has_flag("ON_GROUND"):
            rest = predict_rest(other, level.tilemap, self.service.dt)
            if rest is not None:
                pos, facing = rest
                return pos, None if facing is None else self.graph.wall_near(pos, facing)
        return target.pos, None

    def _needs_replan(self, goal_key: int) -> bool:
        return (not self._planned or self._force_replan or goal_key != self._goal_key
                or self._since_plan >= REPLAN_PERIOD)

    def _play_edge(self, body: Body, on_ground: bool) -> frozenset[str] | None:
        """Keys of the edge being played, or None once it has landed (edge then closed)."""
        edge = self._edge
        if self._edge_tick > 0 and self._edge_tick <= len(edge.trace):
            dx, dy = edge.trace[self._edge_tick - 1]
            expected = self._edge_start + Vector2(dx, dy)
            if (body.hitbox.pos - expected).length() > self.graph.tile_size / 2:
                self._edge = None                   # knocked off the planned trajectory
                self._edge_failed()
                return NO_KEYS if not on_ground else None
        on_wall = body.state.has_any_flags("WALL_STICKING", "WALL_SLIDING")
        if not on_ground:
            self._airborne = True
        if not on_wall:
            self._off_wall = True
        stuck = self._off_wall and body.state.has_flag("WALL_STICKING")
        landed = (on_ground and self._airborne) or stuck
        if not landed and self._edge_tick < len(edge.inputs):
            held = edge.inputs[self._edge_tick]
            self._edge_tick += 1
            return held
        if not landed:
            return NO_KEYS                      # inputs played, still falling
        # landed (or stuck to a wall): check the plan held
        if self.graph.is_wall(edge.dst):
            held = stuck and self.graph.same_face(edge.dst, body.hitbox.pos, body.xdir.value)
        else:
            held = on_ground and self.graph.segment_at(body.hitbox.pos) == self.graph.points[edge.dst][0]
        if held:
            if self.path and self.path[0] is edge:
                self.path.pop(0)
            self._stuck_count = self._failed_edges = 0
        else:
            self._edge_failed()
        self._edge = None
        return None

    def _edge_failed(self) -> None:
        """A jump or fall did not land where planned: replan, give up after MAX_STUCK in a row."""
        self._force_replan = True
        self._failed_edges += 1
        if self._failed_edges >= MAX_STUCK:
            self.status = "failed"

    def _start_point(self, here: int, body: Body) -> int:
        """Point to plan from: the nearest one standing, the next one ahead when running (a
        point already passed cannot start a jump in the stride)."""
        graph, x, vx = self.graph, body.hitbox.pos.x, body.vel.x
        if graph.speed_class(vx) == 0:
            return graph.nearest_point(here, x)
        way = 1 if vx > 0 else -1
        margin = abs(vx) * self.service.dt / 2
        pids = graph.seg_points[here]
        for pid in (pids if way > 0 else pids[::-1]):
            if (graph.points[pid][1] - x) * way > margin:
                return pid
        return graph.nearest_point(here, x)

    def _walk_or_start(self, engine: Engine, eid: int, body: Body, level, here: int,
                       goal_seg: int, goal_x: float, dt: float, chase: bool) -> frozenset[str]:
        """Walk toward the next jump/fall start (or the goal) and start the edge when ready;
        chase: the goal is an entity, reached on contact, so there is no stopping on it."""
        nxt = next((e for e in self.path if e.kind != "walk"), None)
        x = body.hitbox.pos.x
        prev = engine.get_component(eid, C.CONTROLLED)
        prev_held = prev.prev_held if prev is not None else NO_KEYS
        if (here == goal_seg or nxt is None) and chase and self._stays_on(body, level, here):
            held = frozenset({"RIGHT" if goal_x > x else "LEFT"})
        elif here == goal_seg or nxt is None:
            held = self._steer(body, level, goal_x, min(self.tolerance, START_DISTANCE))
        elif nxt.speed_in != 0:
            held = self._run_in(body, nxt, prev_held)
        else:
            aim = self.graph.point_pos(nxt.src).x + nxt.offset
            if abs(aim - x) <= START_DISTANCE and abs(body.vel.x) < START_SPEED:
                if prev_held:
                    return NO_KEYS              # edges were simulated from released keys
                return self._start_edge(body, nxt)
            held = self._steer(body, level, aim, START_DISTANCE)
        if self._edge is None:
            self._watch_stuck(x, held, dt, engine, eid)
        return held

    def _stays_on(self, body: Body, level, here: int) -> bool:
        """Released now, the body would still come to rest on segment `here`."""
        seg, ts = self.graph.segments[here], self.graph.tile_size
        half = self.graph.body_size[0] / 2
        rest = stop_x(body, level.tilemap, self.service.dt)
        return seg.x0 * ts + half <= rest <= (seg.x1 + 1) * ts - half

    def _start_edge(self, body: Body, edge: Edge) -> frozenset[str]:
        """Start playing ground edge `edge` (the path's walks before it are done)."""
        while self.path and self.path[0] is not edge:
            self.path.pop(0)
        self._edge, self._edge_tick, self._airborne, self._off_wall = edge, 0, False, True
        self._edge_start = Vector2(body.hitbox.pos)
        self._reset_stuck()
        return self._play_edge(body, True) or NO_KEYS

    def _run_in(self, body: Body, edge: Edge, prev_held: frozenset[str]) -> frozenset[str]:
        """
        Run toward the start of `edge`, a jump or fall planned in the stride, and start it on
        the tick nearest to its start point, provided the speed is in the planned class and the
        direction key was already held (as when the edge was simulated); else replan.
        """
        graph, dt = self.graph, self.service.dt
        x, vx = body.hitbox.pos.x, body.vel.x
        way = 1 if edge.speed_in > 0 else -1
        direction = "RIGHT" if way > 0 else "LEFT"
        ahead = (graph.point_pos(edge.src).x + edge.offset - x) * way   # < 0: start point passed
        lo, hi = speed_band(edge.speed_in, graph.run_speed)
        reach = round(max(abs(lo), abs(hi)) * dt / 2 + 2.0)
        stride = abs(vx) * dt
        if ahead <= stride / 2:                 # nearest tick to the start point
            if ahead >= -reach and graph.in_class(vx, edge.speed_in) \
                    and prev_held == frozenset({direction}):
                return self._start_edge(body, edge)
            self._force_replan = True           # came in too slow, too fast or too late
            return frozenset({direction}) if ahead >= -reach else NO_KEYS
        # a planned run-up away from the start point first: follow the path's walks
        while self.path and self.path[0].kind == "walk":
            walk = self.path[0]
            back = graph.point_pos(walk.dst).x - graph.point_pos(walk.src).x
            if (x - graph.point_pos(walk.dst).x) * back >= 0:
                self.path.pop(0)                # walked past its end
                continue
            if back * way < 0:
                return walk.action
            break
        if abs(edge.speed_in) == 2 or ahead <= 2.5 * stride + reach:
            return frozenset({direction})       # full run, or the last ticks: key held
        # half run: hold the key below the class speed, coast above it
        return frozenset({direction}) if abs(vx) < abs(nominal_speed(edge.speed_in, graph.run_speed)) \
            or vx * way < 0 else NO_KEYS

    def _jump_off(self, engine: Engine, eid: int, body: Body, wall: int) -> frozenset[str]:
        """Stuck to wall node `wall`: play the path's next edge, which starts there."""
        if not (self.path and self.path[0].src == wall):
            return NO_KEYS
        prev = engine.get_component(eid, C.CONTROLLED)
        if prev is not None and prev.prev_held:
            return NO_KEYS                      # edges were simulated from released keys
        self._edge, self._edge_tick, self._airborne, self._off_wall = self.path[0], 0, True, False
        self._edge_start = Vector2(body.hitbox.pos)
        return self._play_edge(body, False) or NO_KEYS

    def _steer(self, body: Body, level, aim: float, tolerance: float) -> frozenset[str]:
        """Hold toward aim, releasing once the body would coast to a stop on it, braking if past."""
        rest = stop_x(body, level.tilemap, self.service.dt)
        if abs(aim - rest) <= tolerance:
            return NO_KEYS
        return frozenset({"RIGHT" if aim > rest else "LEFT"})

    def _watch_stuck(self, x: float, held: frozenset[str], dt: float, engine: Engine, eid: int) -> None:
        if not held:
            self._reset_stuck()
            return
        if self._stuck_x is None or abs(x - self._stuck_x) > STUCK_MOVE:
            self._stuck_x, self._stuck_time = x, 0.0
            return
        self._stuck_time += dt
        if self._stuck_time >= STUCK_TIME:
            self._stuck_count += 1
            self._force_replan = True
            self._reset_stuck()
            if self._stuck_count >= MAX_STUCK:
                self._finish(engine, eid, "failed")

    def _reset_stuck(self) -> None:
        self._stuck_x, self._stuck_time = None, 0.0

    def _finish(self, engine: Engine, eid: int, status: str) -> str:
        set_ai_keys(engine, eid, NO_KEYS)
        self.status = status
        self._edge = None
        return status
