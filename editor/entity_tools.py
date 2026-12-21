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

# import editor
from .documents import Change
from .entity_model import PLAYER
from .entity_rules import Point, snap
from .model import EditorModel

SHAKE: float = 4            # screen pixels the mouse may move during a click
REACH: float = 8            # screen pixels around the centre of an entity where it can be caught


# ----- EntityTool class ----- #
class EntityTool:
    """
    EntityTool object

    Attributes:
        - chosen (list[int]): Ranks of the entities selected, PLAYER included.
        - moving (dict[int, Point]): Where a release would put the centre of each one.
        - area (tuple[Point, Point] | None): Corners of the rectangle being drawn to select.
        - free (bool): Move anywhere rather than on the grid.
        - toggle (bool): A click adds to the selection, or removes from it.
        - pixel (float): Size of a screen pixel, in level pixels.
    """

    def __init__(self, model: EditorModel) -> None:
        self.model: EditorModel = model
        self.chosen: list[int] = []
        self.moving: dict[int, Point] = {}
        self.area: tuple[Point, Point] | None = None
        self.free: bool = False
        self.toggle: bool = False
        self.pixel: float = 1.0
        self._gesture: str | None = None        # "move" or "area", between press and release
        self._start: Point = (0, 0)
        self._grabbed: int = PLAYER
        self._kept: list[int] = []              # selected before the rectangle
        self._copied: list[dict] = []
        self._count: int = len(model.entities()) if model.level else 0

    def on_change(self, change: Change) -> None:
        """The model has changed: ranks may no longer mean the same entities."""
        count = len(self.model.entities())
        if change.kind == "open":
            self.chosen = []
        elif count != self._count:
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

    def place(self, center: Point, size: tuple[float, float]) -> Point:
        """Where an entity of this size goes when it is dropped at a point."""
        return center if self.free else snap(center, size, self.model.tile_size())

    # ----- Gestures ----- #
    def press(self, world: Point) -> None:
        """The button goes down at a point of the level."""
        self._start, found = world, self.at(world)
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

    def drag(self, world: Point) -> None:
        """The mouse moves with the button down."""
        dx, dy = world[0] - self._start[0], world[1] - self._start[1]
        if self._gesture == "area":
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
        self.cancel_gesture()
        if gesture == "move" and moving:
            self.model.move_entities(moving)
        elif gesture == "move":
            self.chosen = [self._grabbed]

    def cancel_gesture(self) -> None:
        """Give up what the mouse is doing."""
        self._gesture, self.moving, self.area = None, {}, None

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
