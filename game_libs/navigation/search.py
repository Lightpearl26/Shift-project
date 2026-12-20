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


def find_path(graph: NavGraph, start: int, goal_seg: int, goal_x: float) -> list[Edge] | None:
    """
    Fastest edges from point start to segment goal_seg (ending near goal_x).
    [] when start already is on goal_seg, None when goal_seg cannot be reached.
    """
    if graph.points[start][0] == goal_seg:
        return []
    speed = max(graph.max_speed, 1e-6)
    goal_y = graph.segments[goal_seg].y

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
        if seg == goal_seg:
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
                finish = abs(dx - goal_x) / speed if dseg == goal_seg else heuristic(edge.dst)
                heappush(frontier, (cost + finish, next(tie), edge.dst))
    return None
