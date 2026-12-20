# -*- coding: utf-8 -*-

"""navigation.follower
___________________________________________________________________________________________________
Drives an AI entity along a navigation path by holding keys, exactly like a player would, and
replans whenever the target moves to another segment or the entity strays from the plan.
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
            start = self.graph.nearest_point(here, body.hitbox.pos.x)

        if self._needs_replan(goal_key) and self.service.try_search(self):
            path = find_path(self.graph, start, goal_seg, goal.x, goal_wall)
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
            held = self._walk_or_start(engine, eid, body, level, here, goal_seg, goal.x, dt)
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

    def _walk_or_start(self, engine: Engine, eid: int, body: Body, level, here: int,
                       goal_seg: int, goal_x: float, dt: float) -> frozenset[str]:
        """Walk toward the next jump/fall start (or the goal) and start the edge when ready."""
        nxt = next((e for e in self.path if e.kind != "walk"), None)
        if here == goal_seg or nxt is None:
            aim, tolerance = goal_x, min(self.tolerance, START_DISTANCE)
        else:
            aim, tolerance = self.graph.point_pos(nxt.src).x + nxt.offset, START_DISTANCE
        x = body.hitbox.pos.x
        prev = engine.get_component(eid, C.CONTROLLED)
        prev_held = prev.prev_held if prev is not None else NO_KEYS

        if nxt is not None and here != goal_seg and abs(aim - x) <= START_DISTANCE \
                and abs(body.vel.x) < START_SPEED:
            if prev_held:
                return NO_KEYS                  # edges were simulated from released keys
            while self.path and self.path[0] is not nxt:
                self.path.pop(0)
            self._edge, self._edge_tick, self._airborne, self._off_wall = nxt, 0, False, True
            self._edge_start = Vector2(body.hitbox.pos)
            self._reset_stuck()
            return self._play_edge(body, True) or NO_KEYS

        held = self._steer(body, level, aim, tolerance)
        self._watch_stuck(x, held, dt, engine, eid)
        return held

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
