# -*- coding: utf-8 -*-

"""
editor.entity_tools
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    What the mouse and the keyboard do to the entities of the level: choosing, moving, copying.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from math import hypot
from typing import NamedTuple

# import editor
from .documents import Change
from .entity_model import PLAYER
from .entity_rules import Point, snap
from .model import EditorModel
from .scripts import points
from .storage import StorageError

SHAKE: float = 4            # screen pixels the mouse may move during a click
POINT: float = 10           # radius on the screen of a point of a script
REACH: float = 8            # screen pixels around the centre of an entity where it can be caught


class ScriptPoint(NamedTuple):
    """A place of the level in the settings of the script of an entity."""
    x: str                  # names of the two settings
    y: str
    label: str
    place: Point


# ----- EntityTool class ----- #
class EntityTool:
    """
    EntityTool object

    Attributes:
        - chosen (list[int]): Ranks of the entities selected, PLAYER included.
        - moving (dict[int, Point]): Where a release would put the centre of each one.
        - area (tuple[Point, Point] | None): Corners of the rectangle being drawn to select.
        - pointing (tuple[str, str] | None): Settings of the script that the next click places.
        - linking (int | None): Door that the next clicks link to mechanisms, while it is selected.
        - free (bool): Move anywhere rather than on the grid.
        - toggle (bool): A click adds to the selection, or removes from it.
        - pixel (float): Size of a screen pixel, in level pixels.
    """

    def __init__(self, model: EditorModel) -> None:
        self.model: EditorModel = model
        self.chosen: list[int] = []
        self.moving: dict[int, Point] = {}
        self.area: tuple[Point, Point] | None = None
        self.pointing: tuple[str, str] | None = None
        self.linking: int | None = None
        self.free: bool = False
        self.toggle: bool = False
        self.pixel: float = 1.0
        self._gesture: str | None = None        # "move", "area" or "point", until the release
        self._held: ScriptPoint | None = None   # point caught, and where it would be
        self._placed: bool = False              # it has moved
        self._start: Point = (0, 0)
        self._grabbed: int = PLAYER
        self._kept: list[int] = []              # selected before the rectangle
        self._copied: list[dict] = []
        self._count: int = len(model.entities()) if model.level else 0

    def on_change(self, change: Change) -> None:
        """The model has changed: ranks may no longer mean the same entities."""
        count = len(self.model.entities())
        if change.kind == "open":
            self.chosen, self.linking = [], None
        elif count != self._count:
            self.linking = None
            self.chosen = [i for i in self.chosen if i == PLAYER]
        self._count = count
        if change.kind != "type":
            self.cancel_gesture()

    # ----- Finding ----- #
    def at(self, world: Point) -> int | None:
        """The entity shown at a point, the front one first; or the closest one within reach."""
        front = (PLAYER, *reversed(range(len(self.model.entities()))))
        for index in front:
            x, y, w, h = self.model.hitbox(index)
            if abs(world[0] - x) <= w / 2 and abs(world[1] - y) <= h / 2:
                return index
        near = [(hypot(world[0] - x, world[1] - y), i) for i in front
                for x, y, _, _ in (self.model.hitbox(i),)]
        distance, index = min(near, key=lambda item: item[0])
        return index if distance <= REACH * self.pixel else None

    def mechanism_at(self, world: Point) -> int | None:
        """The mechanism shown at a point, whatever hides it; or the closest one within reach."""
        def far(index: int) -> float:
            x, y, w, h = self.model.hitbox(index)
            return hypot(max(0, abs(world[0] - x) - w / 2), max(0, abs(world[1] - y) - h / 2))

        index = min(self.model.mechanisms(), key=far, default=None)
        return index if index is not None and far(index) <= REACH * self.pixel else None

    def place(self, center: Point, size: tuple[float, float]) -> Point:
        """Where an entity of this size goes when it is dropped at a point."""
        return center if self.free else snap(center, size, self.model.tile_size())

    def points(self) -> list[ScriptPoint]:
        """Points of the script of the entity selected, when there is only one."""
        if len(self.chosen) != 1:
            return []
        script, args = self.model.behaviour(self.chosen[0])
        try:
            text = self.model.text("ai_script", script) if script else ""
        except StorageError:
            return []
        found = []
        for x, y, label in points(text):
            place = args.get(x), args.get(y)
            if self._held is not None and self._held[:2] == (x, y):
                place = self._held.place
            if all(isinstance(n, (int, float)) for n in place):
                found.append(ScriptPoint(x, y, label, place))
        return found

    def point_at(self, world: Point) -> ScriptPoint | None:
        """The point of the script shown there, unless the entity itself is: it can always be moved."""
        if len(self.chosen) == 1:
            x, y, w, h = self.model.hitbox(self.chosen[0])
            if abs(world[0] - x) <= w / 2 and abs(world[1] - y) <= h / 2:
                return None
        near = [(hypot(world[0] - p.place[0], world[1] - p.place[1]), p) for p in self.points()]
        distance, point = min(near, key=lambda item: item[0], default=(0, None))
        return point if distance <= POINT * self.pixel else None

    # ----- Gestures ----- #
    def press(self, world: Point) -> None:
        """The button goes down at a point of the level."""
        self._start = world
        if self.pointing is not None and len(self.chosen) == 1:
            self._hold(ScriptPoint(*self.pointing, "", world), world)
            return
        if self.linking is not None and self.chosen == [self.linking]:
            found = self.mechanism_at(world)
            if found is not None:
                self.model.toggle_link(self.linking, found)
                return
        self.linking = None
        self.pointing, self._held = None, self.point_at(world)
        if self._held is not None:
            self._gesture = "point"
            return
        found = self.at(world)
        if found is None:
            self._gesture = "area"
            self._kept = self.chosen if self.toggle else []
            self.chosen = list(self._kept)
        elif self.toggle:
            self.chosen = sorted(set(self.chosen) ^ {found})
        else:
            self._gesture, self._grabbed = "move", found
            if found not in self.chosen:
                self.chosen = [found]

    def _hold(self, point: ScriptPoint, world: Point) -> None:
        """Bring a point of the script where the entity would stand."""
        place = self.place(world, self.model.hitbox(self.chosen[0])[2:])
        self._gesture, self._held, self._placed = "point", point._replace(place=place), True

    def _store_point(self, point: ScriptPoint) -> None:
        index = self.chosen[0]
        script, _ = self.model.behaviour(index)
        whole = {s.name for s in self.model.script_settings(str(script)) if s.type == "int"}
        values = dict(zip((point.x, point.y), point.place))
        self.model.set_arguments(index, {name: round(n) if name in whole else n
                                         for name, n in values.items()}, "Placer un point")

    def drag(self, world: Point) -> None:
        """The mouse moves with the button down."""
        dx, dy = world[0] - self._start[0], world[1] - self._start[1]
        if self._gesture == "point" and (self._placed or hypot(dx, dy) > SHAKE * self.pixel):
            self._hold(self._held, world)
        elif self._gesture == "area":
            self.area = self._start, world
            self.chosen = sorted({*self._kept, *self._touched()})
        elif self._gesture == "move" and (self.moving or hypot(dx, dy) > SHAKE * self.pixel):
            x, y, *size = self.model.hitbox(self._grabbed)
            to = self.place((x + dx, y + dy), size)
            self.moving = {i: (cx + to[0] - x, cy + to[1] - y) for i in self.chosen
                           for cx, cy, _, _ in (self.model.hitbox(i),)}

    def release(self) -> None:
        """The button goes up: the gesture becomes one action."""
        gesture, moving = self._gesture, self.moving
        point = self._held if self._placed else None
        self.cancel_gesture()
        if point is not None:
            self.pointing = None
            self._store_point(point)
        elif gesture == "move" and moving:
            self.model.move_entities(moving)
        elif gesture == "move":
            self.chosen = [self._grabbed]

    def cancel_gesture(self) -> None:
        """Give up what the mouse is doing."""
        self._gesture, self.moving, self.area = None, {}, None
        self._held, self._placed = None, False

    def _touched(self) -> list[int]:
        """Entities touched by the rectangle."""
        (x0, x1), (y0, y1) = (sorted(axis) for axis in zip(*self.area))
        found = []
        for index in range(PLAYER, len(self.model.entities())):
            x, y, w, h = self.model.hitbox(index)
            if x + w / 2 > x0 and x - w / 2 < x1 and y + h / 2 > y0 and y - h / 2 < y1:
                found.append(index)
        return found

    # ----- Adding and copying ----- #
    def add(self, type_name: str, world: Point) -> None:
        """Add an entity of a type, and select it."""
        point = self.place(world, self.type_size(type_name))
        self.chosen = [self.model.add_entity(type_name, *point)]

    def type_size(self, name: str) -> tuple[float, float]:
        """Width and height of a new entity of a type."""
        return self.model.size_of({"name": name})

    def copy(self) -> None:
        """Remember the entities selected."""
        self._copied = self.model.copy_entities(self.chosen) or self._copied

    def delete(self) -> None:
        """Remove the entities selected."""
        self.model.remove_entities(self.chosen)

    def paste(self, world: Point) -> None:
        """Add the entities copied, the first one at a point, and select them."""
        if self._copied:
            box = (self._copied[0].get("overrides") or {}).get("Hitbox") or {}
            x, y = self.place(world, self.model.size_of(self._copied[0]))
            self._paste(self._copied, x - box.get("x", 0), y - box.get("y", 0), "Coller")

    def duplicate(self) -> None:
        """Add a copy of the entities selected, one tile to the right."""
        copies = self.model.copy_entities(self.chosen)
        if copies:
            self._paste(copies, self.model.tile_size(), 0, "Dupliquer")

    def _paste(self, entries: list[dict], dx: float, dy: float, label: str) -> None:
        self.chosen = self.model.paste_entities(entries, dx, dy, label)
