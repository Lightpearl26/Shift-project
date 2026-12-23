# -*- coding: utf-8 -*-

"""navigation.search
___________________________________________________________________________________________________
A* over the standing points of a navigation graph, minimising travel time.
___________________________________________________________________________________________________
(c) Lafiteau Franck 2026
"""

from __future__ import annotations
from heapq import heappush, heappop
from itertools import count

from .graph import Edge, NavGraph, state_id


def find_path(graph: NavGraph, start: int, goal_seg: int | None, goal_x: float,
              goal_point: int | None = None, speed: int = 0) -> list[Edge] | None:
    """
    Fastest edges from point start, moving at speed class `speed`, to segment goal_seg (ending
    near goal_x), or to the point goal_point when given (a wall node). States are
    (point, speed class): an edge leaves a state when it starts at that speed.
    [] when start already is there, None when unreachable.
    """
    if goal_point is not None:
        goal_seg = None
        if start == goal_point:
            return []
        goal_x, goal_y = graph.point_pos(goal_point)
    else:
        if graph.points[start][0] == goal_seg:
            return []
        goal_y = graph.segments[goal_seg].y
    top = max(graph.max_speed, 1e-6)

    def heuristic(pid: int) -> float:
        pos = graph.point_pos(pid)
        return ((pos.x - goal_x) ** 2 + (pos.y - goal_y) ** 2) ** 0.5 / top

    def reached(pid: int) -> bool:
        return pid == goal_point or (goal_seg is not None and graph.points[pid][0] == goal_seg)

    if graph.is_wall(start):
        speed = 0
    tie = count()
    origin = state_id(start, speed)
    best = {origin: 0.0}
    came: dict[int, tuple[int, Edge]] = {}
    frontier = [(heuristic(start), next(tie), start, speed)]
    while frontier:
        _, _, pid, spd = heappop(frontier)
        sid = state_id(pid, spd)
        if reached(pid):
            # goal entries are queued with their finishing walk included, so the first popped is best
            path = []
            while sid != origin:
                prev, edge = came[sid]
                path.append(edge)
                sid = prev
            return path[::-1]
        for edge in graph.edges.get(pid, ()):
            if edge.speed_in != spd:
                continue
            cost = best[sid] + edge.cost
            nxt = state_id(edge.dst, edge.speed_out)
            if cost < best.get(nxt, float("inf")):
                best[nxt] = cost
                came[nxt] = (sid, edge)
                dx = graph.points[edge.dst][1]
                finish = abs(dx - goal_x) / top if goal_seg is not None and reached(edge.dst) \
                    else heuristic(edge.dst)
                heappush(frontier, (cost + finish, next(tie), edge.dst, edge.speed_out))
    return None
