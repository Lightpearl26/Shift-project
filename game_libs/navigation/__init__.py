# -*- coding: utf-8 -*-

"""navigation package
___________________________________________________________________________________________________
Entity pathfinding: a graph of walkable segments whose fall and jump edges are simulated with the
game's own physics, searched with A* and followed by AI-driven entities.
___________________________________________________________________________________________________
(c) Lafiteau Franck 2026
"""

from .. import config


def nav_dt() -> float:
    """Fixed physics timestep the navigation graphs are simulated with."""
    return 1.0 / config.TPS_MAX if config.TPS_MAX > 0 else 1.0 / 20.0


__all__ = ["nav_dt"]
