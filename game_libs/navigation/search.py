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

from .graph import Edge, NavGraph


def find_path(graph: NavGraph, start: int, goal_seg: int | None, goal_x: float,
              goal_point: int | None = None) -> list[Edge] | None:
    """
    Fastest edges from point start to segment goal_seg (ending near goal_x), or to the point
    goal_point when given (a wall node). [] when start already is there, None when unreachable.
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
    speed = max(graph.max_speed, 1e-6)

    def heuristic(pid: int) -> float:
        pos = graph.point_pos(pid)
        return ((pos.x - goal_x) ** 2 + (pos.y - goal_y) ** 2) ** 0.5 / speed

    tie = count()
    best = {start: 0.0}
    came: dict[int, Edge] = {}
    frontier = [(heuristic(start), next(tie), start)]
    while frontier:
        _, _, pid = heappop(frontier)
        seg, x = graph.points[pid]
        if pid == goal_point or (goal_seg is not None and seg == goal_seg):
            # goal entries are queued with their finishing walk included, so the first popped is best
            path = []
            while pid != start:
                edge = came[pid]
                path.append(edge)
                pid = edge.src
            return path[::-1]
        for edge in graph.edges.get(pid, ()):
            cost = best[pid] + edge.cost
            if cost < best.get(edge.dst, float("inf")):
                best[edge.dst] = cost
                came[edge.dst] = edge
                dseg, dx = graph.points[edge.dst]
                finish = abs(dx - goal_x) / speed if goal_seg is not None and dseg == goal_seg \
                    else heuristic(edge.dst)
                heappush(frontier, (cost + finish, next(tie), edge.dst))
    return None
