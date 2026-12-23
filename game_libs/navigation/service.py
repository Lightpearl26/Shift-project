# -*- coding: utf-8 -*-

"""navigation.service
___________________________________________________________________________________________________
Per-level navigation service: one graph per body profile, and the A* budget shared by every
entity (at most one search per physics tick).
___________________________________________________________________________________________________
(c) Lafiteau Franck 2026
"""

from __future__ import annotations
from typing import TYPE_CHECKING

from .cache import DEFAULT_FOLDER, load_or_build, map_key, profile_key

if TYPE_CHECKING:
    from ..ecs_core.physics import Body
    from ..level.tilemap import TilemapData
    from .graph import NavGraph


class NavService:
    """Navigation graphs and search budget of one level."""

    def __init__(self, tilemap: TilemapData, dt: float, cache_folder: str | None = None) -> None:
        self.tilemap = tilemap
        self.dt = dt
        self.cache_folder = cache_folder or DEFAULT_FOLDER
        self.searches = 0
        self._graphs: dict[str, NavGraph] = {}      # of the map as it is now
        self._layouts: dict[str, dict[str, NavGraph]] = {}       # by map, those already met
        self._budget = True
        self._queue: list[int] = []         # requesters denied a search, served first
        self._asked: set[int] = set()       # requesters seen this tick

    def graph_for(self, template: Body) -> NavGraph:
        """Graph for bodies with template's physics profile (memory, then disk cache)."""
        key = profile_key(template, self.dt)
        if key not in self._graphs:
            self._layouts.setdefault(map_key(self.tilemap), self._graphs)
            self._graphs[key] = load_or_build(self.tilemap, template, self.dt, self.cache_folder)
        return self._graphs[key]

    def prepare(self, template: Body, tilemap: TilemapData) -> None:
        """Have the graph ready for the day the map becomes this one."""
        graphs, key = self._layouts.setdefault(map_key(tilemap), {}), profile_key(template, self.dt)
        if key not in graphs:
            graphs[key] = load_or_build(tilemap, template, self.dt, self.cache_folder)

    def map_changed(self) -> None:
        """Tiles of the map were modified in place: use the graphs of the map it is now."""
        self._graphs = self._layouts.setdefault(map_key(self.tilemap), {})

    def new_tick(self) -> None:
        """Start a physics tick: one A* search becomes available."""
        self._budget = True
        self._queue = [who for who in self._queue if who in self._asked]   # drop the ones who left
        self._asked = set()

    def try_search(self, requester: object = None) -> bool:
        """
        Take this tick's search if nobody did yet. Requesters that were turned down are served
        first, in order, so one entity replanning every tick cannot starve the others.
        """
        who = id(requester)
        self._asked.add(who)
        if not self._budget or (self._queue and self._queue[0] != who):
            if who not in self._queue:
                self._queue.append(who)
            return False
        if self._queue:
            self._queue.pop(0)
        self._budget = False
        self.searches += 1
        return True
