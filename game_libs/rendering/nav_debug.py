# -*- coding: utf-8 -*-

"""rendering.nav_debug
___________________________________________________________________________________________________
Debug overlay of the navigation graphs (config.DEBUG_NAVGRAPH): walkable segments in green,
fall / jump edges in grey and each AI's current path in yellow. Drawn in world space.
___________________________________________________________________________________________________
(c) Lafiteau Franck 2026
"""

from __future__ import annotations
from typing import TYPE_CHECKING

from ..header import ComponentTypes as C

if TYPE_CHECKING:
    from ..level.level import Level
    from .gfx import Gfx

SEGMENT_COLOR = (60, 220, 90)
EDGE_COLOR = (150, 150, 150)
PATH_COLOR = (255, 220, 40)


class NavDebugRenderer:
    """Draws the level's navigation graphs and the AIs' current paths."""

    @classmethod
    def render(cls, gfx: Gfx, level: Level) -> None:
        nav = getattr(level, "nav", None)
        if nav is None:
            return
        for graph in nav._graphs.values():
            half = graph.body_size[1] / 2
            ts = graph.tile_size
            for seg in graph.segments:
                y = seg.y + half
                gfx.draw_line((seg.x0 * ts, y), ((seg.x1 + 1) * ts, y), SEGMENT_COLOR, 2)
            for edges in graph.edges.values():
                for edge in edges:
                    if edge.kind != "walk":
                        gfx.draw_line(graph.point_pos(edge.src), graph.point_pos(edge.dst), EDGE_COLOR, 1)

        engine = level.engine
        for eid in engine.get_entities_with(C.AI):
            follower = engine.get_component(eid, C.AI)._cmd_state.get("follower")
            if follower is None:
                continue
            graph = follower.graph
            for edge in follower.path:
                gfx.draw_line(graph.point_pos(edge.src), graph.point_pos(edge.dst), PATH_COLOR, 3)
