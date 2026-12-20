# -*- coding: utf-8 -*-

"""navigation.cache
___________________________________________________________________________________________________
Disk cache of navigation graphs, keyed by the map content and the body's physics profile.
___________________________________________________________________________________________________
(c) Lafiteau Franck 2026
"""

from __future__ import annotations
from hashlib import sha1
from os import makedirs
from os.path import dirname, join
import pickle
from typing import TYPE_CHECKING

from .. import config, logger
from .build import build_navgraph

if TYPE_CHECKING:
    from ..ecs_core.physics import Body
    from ..level.tilemap import TilemapData
    from .graph import NavGraph

DEFAULT_FOLDER = join("cache", "navgraphs")
# bump when the graph format changes
FORMAT_VERSION = 5
# source files whose code shapes trajectories: editing one rebuilds every graph
CODE_FILES = (join(dirname(dirname(__file__)), "ecs_core", "physics.py"), join(dirname(__file__), "build.py"),
              join(dirname(__file__), "graph.py"))


def _code_hash() -> str:
    digest = sha1()
    for path in CODE_FILES:
        with open(path, "rb") as file:
            digest.update(file.read())
    return digest.hexdigest()


def profile_key(template: Body, dt: float) -> str:
    """Hash of everything in the body and the physics that shapes its trajectories."""
    jump = template.jump
    walk = template.walk
    parts = (
        FORMAT_VERSION, tuple(template.hitbox.size),
        template.mass.value if template.mass else None,
        (walk.walk_speed, walk.run_speed) if walk else None,
        (jump.strength, jump.duration) if jump else None,
        template.wstick.duration if template.wstick is not None else None,
        config.GRAVITY, config.DRAG_BASE, round(dt, 9), _code_hash(),
    )
    return sha1(repr(parts).encode()).hexdigest()[:16]


def map_key(tilemap: TilemapData) -> str:
    """Hash of the map's collision layout."""
    hitboxes = tuple(bool(t.hitbox) for t in tilemap.tileset.tiles)
    parts = (tilemap.name, tilemap.width, tilemap.height, tilemap.tileset.tile_size, hitboxes,
             tuple(tuple(row) for row in tilemap.grid))
    return sha1(repr(parts).encode()).hexdigest()[:16]


def load_or_build(tilemap: TilemapData, template: Body, dt: float,
                  folder: str = DEFAULT_FOLDER) -> NavGraph:
    """Cached graph for (tilemap, template profile), built and saved when missing or unreadable."""
    path = join(folder, f"{map_key(tilemap)}_{profile_key(template, dt)}.pkl")
    try:
        with open(path, "rb") as file:
            return pickle.load(file)
    except FileNotFoundError:
        pass
    except Exception as e:  # corrupt or outdated file: rebuild it
        logger.warning(f"[navigation] Unreadable graph cache {path}: {e}")

    graph = build_navgraph(tilemap, template, dt)
    try:
        makedirs(folder, exist_ok=True)
        with open(path, "wb") as file:
            pickle.dump(graph, file)
    except OSError as e:
        logger.warning(f"[navigation] Could not save graph cache {path}: {e}")
    return graph
