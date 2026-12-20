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

from .cache import DEFAULT_FOLDER, load_or_build, profile_key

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
        self._graphs: dict[str, NavGraph] = {}
        self._budget = True

    def graph_for(self, template: Body) -> NavGraph:
        """Graph for bodies with template's physics profile (memory, then disk cache)."""
        key = profile_key(template, self.dt)
        if key not in self._graphs:
            self._graphs[key] = load_or_build(self.tilemap, template, self.dt, self.cache_folder)
        return self._graphs[key]

    def new_tick(self) -> None:
        """Start a physics tick: one A* search becomes available."""
        self._budget = True

    def try_search(self) -> bool:
        """Take this tick's search if nobody did yet."""
        if not self._budget:
            return False
        self._budget = False
        self.searches += 1
        return True
