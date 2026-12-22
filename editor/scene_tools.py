# -*- coding: utf-8 -*-

"""
editor.scene_tools
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    What the mouse does on the map of a scene: every move is kept in a key at the instant shown.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from dataclasses import replace
from math import floor, hypot, inf
from typing import TYPE_CHECKING, Callable

# import game_libs
from game_libs.cinematic.script import frame_at
from game_libs.geometry import Vector2
from game_libs.header import ComponentTypes as C
from game_libs.level.components import clamp_camera
from game_libs.ui import LEFT, theme

# import editor
from . import scene_edits as edits
from .entity_model import PLAYER
from .entity_rules import Point, snap
from .entity_tools import POINT, REACH, SHAKE

if TYPE_CHECKING:
    from game_libs.rendering.gfx import Gfx
    from .scene_editor import SceneEditor

BORDER: float = 8           # screen pixels around the frame of the camera where it can be caught
SAMPLES: int = 24           # points of a path between two keys


# ----- SceneTool class ----- #
class SceneTool:
    """
    SceneTool object

    Attributes:
        - person (int | None): Rank of the entity clicked, when it has no track.
        - cells (tuple | None): First and last tiles of the rectangle: (x0, y0, x1, y1).
    """

    def __init__(self, scene: SceneEditor) -> None:
        self.scene: SceneEditor = scene
        self.person: int | None = None
        self.cells: tuple[int, int, int, int] | None = None
        self._gesture: str | None = None        # "entity", "point", "camera" or "cells"
        self._start: Point = (0, 0)
        self._from: Point = (0, 0)              # place of what is moved
        self._rank: int = PLAYER
        self._t: float = 0.0                    # of the key moved
        self._moved: bool = False
        self._ways: tuple = (None, None, [])    # passage, track, places it goes through

    # ----- Finding ----- #
    def _entities(self) -> dict[int, object]:
        """rank -> entity of the level of the scene."""
        level = self.scene.level
        return {PLAYER: level.player, **dict(zip(self.scene.ranks, level.entities))}

    def _box(self, entity) -> tuple[float, float, float, float]:
        hitbox = self.scene.level.engine.get_component(entity.eid, C.HITBOX)
        return (*hitbox.pos, *hitbox.size)

    def at(self, world: Point) -> int | None:
        """Rank of the entity shown at a point, the front one first; or the closest within reach."""
        absent, near = self.scene.level.engine.absent, []
        for rank, entity in sorted(self._entities().items(), key=lambda item: (item[0] != PLAYER, -item[0])):
            if entity.eid in absent:
                continue
            x, y, w, h = self._box(entity)
            if abs(world[0] - x) <= w / 2 and abs(world[1] - y) <= h / 2:
                return rank
            near.append((hypot(world[0] - x, world[1] - y), rank))
        distance, rank = min(near, default=(inf, 0), key=lambda item: item[0])
        return rank if distance * self.scene.app.viewport.zoom <= REACH else None

    def points(self) -> list[tuple[float, Point]]:
        """(instant, place) of each key of the track chosen that has one."""
        scene = self.scene
        if scene.track is None or scene.track in scene.broken:
            return []
        track = edits.tracks(scene.data)[scene.track]
        base = scene.bases.get("camera" if track["kind"] == "camera" else edits.target_of(track))
        if track["kind"] not in ("camera", "entity") or base is None:
            return []
        return [(key["t"], tuple(key["pos"] or base)) for key in track["keys"] if "pos" in key]

    def _point_at(self, world: Point) -> tuple[float, Point] | None:
        found = [(hypot(world[0] - x, world[1] - y), t, (x, y)) for t, (x, y) in self.points()]
        distance, *point = min(found, default=(inf, 0, (0, 0)))
        return tuple(point) if distance * self.scene.app.viewport.zoom <= POINT else None

    def _on_camera(self, world: Point) -> bool:
        """The frame of the camera is there: anywhere inside when it is chosen, else on its border."""
        scene = self.scene
        rank = edits.find_track(scene.data, "camera")
        if rank is None:
            return False
        x, y, w, h = self._frame()
        inside = min(w / 2 - abs(world[0] - x), h / 2 - abs(world[1] - y)) * scene.app.viewport.zoom
        return inside >= -BORDER and (scene.track == rank or inside <= BORDER)

    def _frame(self) -> tuple[float, float, float, float]:
        camera = self.scene.level.camera
        return (*camera.pos, *camera.view_size())

    # ----- Mouse ----- #
    def use_mouse(self) -> None:
        """Follow the mouse for a frame."""
        app = self.scene.app
        if self.scene.game_view:
            return
        frame, view = app.ui.frame, app.viewport
        world = view.world_at(frame.mouse)
        if self._gesture is not None:
            if hypot(world[0] - self._start[0], world[1] - self._start[1]) * view.zoom > SHAKE:
                self._moved = True
            if self._moved or self._gesture == "cells":
                self._drag(world)
            if LEFT not in frame.down:
                self._release()
        elif app.pointing_at_map and not app.panning and LEFT in frame.pressed:
            self._press(world)

    def _press(self, world: Point) -> None:
        scene = self.scene
        scene.pause()
        self._start, self._moved, self.person, self._t = world, False, None, scene.cursor
        rank, point = self.at(world), self._point_at(world)
        if rank is not None:
            self._gesture, self._rank, self.cells = "entity", rank, None
            self._from = self._box(self._entities()[rank])[:2]
            id = scene.app.model.id_of(rank)
            track = edits.find_track(scene.data, "entity", id) if id else None
            if track is None:
                self.person = rank
            scene.choose(track)
        elif point is not None:
            self._gesture, self._t, self._from, self.cells = "point", point[0], point[1], None
            scene.move_cursor(point[0])
            scene.choose(scene.track)
        elif self._on_camera(world):
            self._gesture, self._from, self.cells = "camera", self._frame()[:2], None
            scene.choose(edits.find_track(scene.data, "camera"))
        else:
            self._gesture = "cells"
            if scene.track is not None and edits.tracks(scene.data)[scene.track]["kind"] != "tiles":
                scene.choose(None)

    def _drag(self, world: Point) -> None:
        if self._gesture == "cells":
            self.cells = self._rectangle(world)
            return
        action = self._action(world)
        if action is not None:
            self.scene.try_out(action, self._rank if self._gesture == "entity" else None)

    def _rectangle(self, world: Point) -> tuple[int, int, int, int] | None:
        """Tiles of the map between the start and a point."""
        tilemap = self.scene.level.tilemap
        size = tilemap.tileset.tile_size
        (x0, x1), (y0, y1) = (sorted(floor(n / size) for n in axis) for axis in zip(self._start, world))
        if x1 < 0 or y1 < 0 or x0 >= tilemap.width or y0 >= tilemap.height:
            return None
        return max(x0, 0), max(y0, 0), min(x1, tilemap.width - 1), min(y1, tilemap.height - 1)

    def _action(self, world: Point) -> Callable[[dict], object] | None:
        """What the scene becomes when what is held goes to a point."""
        scene, t = self.scene, self._t
        x, y = self._from[0] + world[0] - self._start[0], self._from[1] + world[1] - self._start[1]
        track = scene.track
        kind = "entity" if self._gesture == "entity" else edits.tracks(scene.data)[track]["kind"]
        if kind == "camera":
            level = scene.level
            pos = clamp_camera(Vector2(x, y), level.camera.view_size(), level.tilemap)
            ease = None if edits.key_at(edits.passage_of(scene.saved, scene.shown), track, t) else "smooth"
            return lambda data: scene.placed(edits.put(data, track, t, {"pos": [round(pos.x), round(pos.y)]}, ease))
        rank = self._rank if self._gesture == "entity" else scene.rank_of(edits.target_of(
            edits.tracks(scene.data)[track]))
        if rank is None:
            return None
        if not scene.app.ui.frame.mods.alt:
            x, y = snap((x, y), scene.app.model.hitbox(rank)[2:], scene.app.model.tile_size())
        id, values = scene.id_of(rank), {"pos": [round(x), round(y)]}
        return lambda data: scene.placed(edits.put(data, edits.add_track(data, "entity", id), t, values))

    def _release(self) -> None:
        """The button goes up: the gesture becomes one action."""
        scene, gesture = self.scene, self._gesture
        world = scene.app.viewport.world_at(scene.app.ui.frame.mouse)
        action = self._action(world) if self._moved and gesture != "cells" else None
        self._gesture = None
        if gesture == "cells" and not self._moved and self.cells is not None and scene.track is None:
            self.cells = None                   # a plain click lets everything go
        if action is not None:
            self.person = None
            label = "Placer la camera" if gesture == "camera" else "Placer un personnage"
            scene.edit(label, action, self._rank if gesture == "entity" else None)

    def cancel(self) -> bool:
        """Give up what the mouse is doing; False when it does nothing."""
        gesture, self._gesture = self._gesture, None
        if gesture == "cells":
            self.cells = None
        return gesture is not None

    def clear(self) -> None:
        """Choose nothing on the map."""
        self.cancel()
        self.cells = self.person = None

    # ----- Drawing ----- #
    def draw(self, gfx: Gfx) -> None:
        """Marks above the map, in level coordinates."""
        scene, line = self.scene, 2 / self.scene.app.viewport.zoom
        track = edits.tracks(scene.data)[scene.track] if scene.track is not None else None
        camera = edits.find_track(scene.data, "camera")
        if camera is not None and camera not in scene.broken:
            x, y, w, h = self._frame()
            color = theme.ACCENT if scene.track == camera else (*theme.WARNING, 150)
            gfx.draw_rect((x - w / 2, y - h / 2, w, h), color, thickness=line)
        self._draw_path(gfx, line)
        rank = self.person
        if track is not None and track["kind"] == "entity":
            rank = scene.rank_of(track["entity"])
        entity = self._entities().get(rank) if rank is not None else None
        if entity is not None:
            x, y, w, h = self._box(entity)
            gfx.draw_rect((x - w / 2, y - h / 2, w, h), theme.ACCENT, thickness=line)
        size = scene.level.tilemap.tileset.tile_size
        if track is not None and track["kind"] == "tiles":
            key = edits.key_at(scene.data, scene.track, scene.cursor)
            for x, y, _ in key["cells"] if key else ():
                gfx.draw_rect((x * size, y * size, size, size), (*theme.WARNING, 160), thickness=line)
        if self.cells is not None:
            x0, y0, x1, y1 = self.cells
            box = (x0 * size, y0 * size, (x1 - x0 + 1) * size, (y1 - y0 + 1) * size)
            gfx.draw_rect(box, (*theme.ACCENT, 40))
            gfx.draw_rect(box, theme.ACCENT, thickness=line)

    def _find_ways(self) -> list[list[Point]]:
        """Places the track chosen goes through, one list by movement."""
        scene, ways = self.scene, []
        data = edits.tracks(scene.data)[scene.track]
        kind, target, passage = data["kind"], edits.target_of(data), scene.passage
        track = next(track for track in passage.tracks if (track.kind, track.target) == (kind, target))
        for t0, t1 in edits.slides(data):
            ends = tuple(key for key in track.keys if key.t in (t0, t1))
            if not all(key.values.keys() & {"pos", "follow"} for key in ends):
                continue                        # only the zoom or the shake changes
            alone, way = replace(passage, tracks=(replace(track, keys=ends),)), []
            samples = SAMPLES if ends[-1].ease == "jump" else 1         # the others go straight
            for i in range(samples + 1):
                frame = frame_at(alone, t0 + (t1 - t0) * i / samples, scene.bases)
                if kind == "entity":
                    way.append(frame.actors[target].pos)
                elif not isinstance(frame.camera.start, str) and not isinstance(frame.camera.end, str):
                    way.append(frame.camera.start)
            ways.append(way)
        return ways

    def _draw_path(self, gfx: Gfx, line: float) -> None:
        """Way of the track chosen, and its keys."""
        scene, points = self.scene, self.points()
        if not points:
            return
        if self._ways[0] is not scene.passage or self._ways[1] != scene.track:
            self._ways = scene.passage, scene.track, self._find_ways()
        for way in self._ways[2]:
            for a, b in zip(way, way[1:]):
                gfx.draw_line(a, b, (*theme.WARNING, 160), line / 2)
        for t, place in points:
            gfx.draw_circle(place, POINT / 2 * line, theme.ACCENT if t == scene.cursor else (*theme.WARNING, 200),
                            line)
