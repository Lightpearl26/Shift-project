# -*- coding: utf-8 -*-

"""
editor.timeline
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Timeline of the scene opened, below the map: cursor, tracks and their keys.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from math import ceil, floor
from typing import TYPE_CHECKING, Callable

# import game_libs
from game_libs.cinematic.script import MAX_LENGTH
from game_libs.geometry import Rect
from game_libs.ui import LEFT, MIDDLE, contains, cut_left, cut_right, cut_top, dropdown, pad, theme

# import editor
from . import scene_edits as edits
from .entity_model import PLAYER
from .scene_edits import Point

if TYPE_CHECKING:
    from .app import EditorApp
    from .scene_editor import SceneEditor

TIMELINE: int = 200         # height
NAMES: int = 140            # width of the names of the tracks
ROW_H: int = 22             # height of a track
RULER: int = 24
MARGIN: int = 14            # before the first instant
STEP: float = 0.1           # seconds; Alt: anywhere
SHAKE: float = 4            # pixels the mouse may move during a click
RADIUS: int = 6             # of a key
SCALES: tuple[float, float] = (10, 1000)    # pixels per second
MARKS: tuple[float, ...] = (0.1, 0.5, 1, 5, 10, 30, 60, 300)        # seconds between two numbers
LABELS: dict[str, str] = {"camera": "Camera", "dialog": "Dialogues", "sound": "Sons", "screen": "Image",
                          "tiles": "Decor"}


def seconds(t: float) -> str:
    """An instant for the user."""
    return f"{t:.3f}".rstrip("0").rstrip(".").replace(".", ",") + " s"


# ----- Timeline class ----- #
class Timeline:
    """
    Timeline object

    Attributes:
        - scale (float): Pixels per second.
        - start (float): Instant at the left border.
    """

    def __init__(self, scene: SceneEditor) -> None:
        self.scene: SceneEditor = scene
        self.app: EditorApp = scene.app
        self.scale: float = 0.0                 # 0: show everything
        self.start: float = 0.0
        self._area: Rect = Rect(0, 0, 1, 1)     # of the keys
        self._scroll: int = 0                   # pixels
        self._gesture: str | None = None        # "cursor", "keys", "area", "end" or "pan"
        self._press: tuple[float, float] = (0, 0)
        self._from: float = 0.0                 # instant pressed, or first instant shown
        self._grabbed: Point = (0, 0.0)
        self._points: set[Point] = set()        # chosen when the button went down
        self._cursor: float = 0.0
        self._moved: bool = False

    # ----- Coordinates ----- #
    def x_at(self, t: float) -> float:
        """Where an instant is in the window."""
        return self._area.x + MARGIN + (t - self.start) * self.scale

    def t_at(self, x: float) -> float:
        """Instant at a place of the window."""
        return self.start + (x - self._area.x - MARGIN) / self.scale

    def snapped(self, t: float) -> float:
        """The instant kept for a place of the mouse."""
        t = t if self.app.ui.frame.mods.alt else round(t / STEP) * STEP
        return round(min(max(t, 0.0), MAX_LENGTH), 3)

    def show_all(self) -> None:
        """Show the scene from its start to its end."""
        self.scale = self.start = 0.0

    def _fit(self) -> None:
        if self.scale == 0:
            self.scale = min(max((self._area.w - 4 * MARGIN) / max(self.scene.length, 0.5), SCALES[0]), 300)

    def row_y(self, track: int) -> float:
        """Top of a track in the window."""
        return self._area.y + track * ROW_H - self._scroll

    # ----- Drawing ----- #
    def draw(self, rect: Rect) -> None:
        """Draw the timeline and use the mouse."""
        ui, scene = self.app.ui, self.scene
        ui.panel(rect)
        head, rest = cut_top(pad(rect, 2), theme.ROW)
        names, right = cut_left(rest, NAMES)
        ruler, keys = cut_top(right, RULER)
        self._area = keys
        self._fit()
        limit = max(0, len(edits.tracks(scene.data)) * ROW_H + 4 - keys.h)
        names = cut_top(names, RULER)[1]
        if ui.interact("timeline:names", names)[0] and ui.frame.scroll:
            self._scroll -= round(ui.frame.scroll * ROW_H)
        self._scroll = max(0, min(limit, self._scroll))
        self._use_mouse(ruler, keys)
        self._draw_ruler(ruler)
        self._draw_names(names)
        self._draw_keys(keys)
        if limit:
            height = keys.h * keys.h / (keys.h + limit)
            ui.gfx.draw_rect((names.right - 4, keys.y + self._scroll / limit * (keys.h - height), 3, height),
                             theme.BORDER)
        self._head(head)                        # last: its list may change the tracks

    def _head(self, rect: Rect) -> None:
        ui, scene = self.app.ui, self.scene
        add, rect = cut_right(rect, 120)
        everything, rect = cut_right(cut_right(rect, 6)[1], 90)
        scene.draw_controls(cut_right(rect, 6)[1])
        if ui.button("timeline:all", everything, "Tout voir", tooltip="Montrer la scene du debut a la fin"):
            self.show_all()
        options = self.additions()
        index = dropdown(ui, "timeline:add", add, [label for label, _ in options], -1,
                         titles=[i for i, (_, action) in enumerate(options) if action is None])
        ui.label(pad(add, 4), "+ Piste")
        ui.tooltip("timeline:add", add, "Ce que la scene doit controler. Deplacer un personnage sur la carte "
                                        "ajoute aussi sa piste.")
        if index is not None and options[index][1] is not None:
            options[index][1]()

    def _draw_ruler(self, rect: Rect) -> None:
        ui, gfx, scene = self.app.ui, self.app.ui.gfx, self.scene
        with ui.clip("timeline:ruler", rect):
            gfx.draw_rect(tuple(rect), theme.PANEL_DARK)
            step = next((step for step in MARKS if step * self.scale >= 55), MARKS[-1])
            for i in range(max(0, floor(self.start / step)), ceil(self.t_at(rect.right) / step) + 1):
                x = round(self.x_at(i * step))
                gfx.draw_rect((x, rect.bottom - 6, 1, 6), theme.DIM)
                ui.label(Rect(x - 40, rect.y - 2, 80, rect.h - 3), f"{i * step:g}".replace(".", ","),
                         color=theme.DIM, align="center")
            end = round(self.x_at(scene.length))
            gfx.draw_rect((end + 1, rect.y, 8, rect.h), theme.WARNING if self._gesture == "end" else theme.IMAGE)
            gfx.draw_rect((round(self.x_at(scene.cursor)) - 5, rect.y, 11, rect.h - 8), theme.ACCENT)
        ui.tooltip("timeline:end", Rect(end - 1, rect.y, 12, rect.h) if contains(rect, (end + 4, rect.y + 2))
                   else Rect(rect.x, rect.y, 0, 0), "Fin de la scene : glissez-la pour changer la duree")

    def _draw_names(self, rect: Rect) -> None:
        ui, scene = self.app.ui, self.scene
        with ui.clip("timeline:names", rect):
            ui.gfx.draw_rect(tuple(rect), theme.PANEL)
            for track in self._shown():
                row = Rect(rect.x, self.row_y(track), rect.w - 5, ROW_H)
                hovered, _, clicked = ui.interact(f"timeline:track:{track}", row)
                if hovered or track == scene.track:
                    ui.gfx.draw_rect(tuple(row), theme.HOVERED if hovered else theme.SELECTED)
                ui.label(Rect(row.x + 6, row.y, row.w - 8, row.h), self.label(track),
                         color=theme.ERROR if track in scene.broken else None)
                ui.tooltip(f"timeline:track:{track}", row, scene.broken.get(track, ""))
                if clicked:
                    scene.track, scene.chosen = track, set()

    def _shown(self) -> range:
        """Tracks that can be seen."""
        first = self._scroll // ROW_H
        return range(first, min(len(edits.tracks(self.scene.data)), first + self._area.h // ROW_H + 2))

    def label(self, track: int) -> str:
        """Name of a track."""
        data = edits.tracks(self.scene.data)[track]
        target = edits.target_of(data)
        if data["kind"] == "entity":
            rank = self.scene.rank_of(target)
            return "Personnage absent" if rank is None else self.scene.who(rank)
        return target or LABELS[data["kind"]]

    def _draw_keys(self, rect: Rect) -> None:
        ui, gfx, scene = self.app.ui, self.app.ui.gfx, self.scene
        with ui.clip("timeline:keys", rect):
            gfx.draw_rect(tuple(rect), theme.PANEL_DARK)
            for track in self._shown():
                self._draw_track(rect, track)
            zero, end = self.x_at(0), self.x_at(scene.length)
            for x, w in ((rect.x, zero - rect.x), (end, rect.right - end)):
                if w > 0:
                    gfx.draw_rect((x, rect.y, w, rect.h), (0, 0, 0, 90))
            gfx.draw_rect((round(self.x_at(scene.cursor)), rect.y, 1, rect.h), theme.ACCENT)
            if self._gesture == "area" and self._moved:
                (x0, x1), (y0, y1) = (sorted(axis) for axis in zip(self._corner(), ui.frame.mouse))
                gfx.draw_rect((x0, y0, x1 - x0, y1 - y0), (*theme.ACCENT, 40))
                gfx.draw_rect((x0, y0, x1 - x0, y1 - y0), theme.ACCENT, thickness=1)

    def _draw_track(self, rect: Rect, track: int) -> None:
        gfx, scene = self.app.ui.gfx, self.scene
        data, y = edits.tracks(scene.data)[track], self.row_y(track)
        if track == scene.track:
            gfx.draw_rect((rect.x, y, rect.w, ROW_H), (*theme.SELECTED, 90))
        gfx.draw_rect((rect.x, y + ROW_H - 1, rect.w, 1), theme.PANEL)
        for t0, t1 in edits.slides(data):
            gfx.draw_rect((self.x_at(t0), y + ROW_H / 2 - 1, (t1 - t0) * self.scale, 2), theme.BORDER)
        for key in data["keys"]:
            chosen = (track, key["t"]) in scene.chosen
            color = theme.ACCENT if chosen else theme.ERROR if track in scene.broken else theme.TEXT
            if data["kind"] == "dialog":
                block = self._block(track, key)
                gfx.draw_rect(tuple(block), theme.SELECTED)
                gfx.draw_rect(tuple(block), color, thickness=1)
                self.app.ui.label(Rect(block.x + 6, block.y, block.w - 8, block.h), self._says(key), color=color)
            else:
                gfx.draw_circle((self.x_at(key["t"]), y + ROW_H / 2), RADIUS, color)

    def _block(self, track: int, key: dict) -> Rect:
        """Place of a dialog, as wide as its name."""
        width = ceil(theme.text_font().measure(self._says(key))[0]) + 14
        return Rect(round(self.x_at(key["t"])), self.row_y(track) + 1, width, ROW_H - 2)

    def _says(self, key: dict) -> str:
        """Name of a dialog, with a mark when the player has to answer."""
        return f"{key['dialog']} ?" if self.app.speech.answers_to(key["dialog"]) else key["dialog"]

    # ----- Mouse ----- #
    def key_under(self, mouse: tuple[float, float]) -> Point | None:
        """The key at a point of the window, the one drawn above first."""
        track = floor((mouse[1] - self._area.y + self._scroll) / ROW_H)
        if not 0 <= track < len(edits.tracks(self.scene.data)):
            return None
        data = edits.tracks(self.scene.data)[track]
        found = [(abs(self.x_at(key["t"]) - mouse[0]), key["t"]) for key in data["keys"]]
        if data["kind"] == "dialog":
            found = [(-key["t"], key["t"]) for key in data["keys"] if contains(self._block(track, key), mouse)]
        distance, t = min(found, default=(RADIUS + 1, 0))
        return (track, t) if distance <= RADIUS else None

    def _corner(self) -> tuple[float, float]:
        """Where the rectangle started, whatever has scrolled since."""
        return self.x_at(self._from), self._press[1]

    def _use_mouse(self, ruler: Rect, keys: Rect) -> None:
        ui, frame = self.app.ui, self.app.ui.frame
        on_ruler, on_keys = ui.interact("timeline:ruler", ruler)[0], ui.interact("timeline:keys", keys)[0]
        if self._gesture is None and (on_ruler or on_keys):
            if frame.scroll:
                self._zoom(frame.mouse[0], frame.scroll)
            if MIDDLE in frame.pressed:
                self._begin("pan", self.start)
            elif LEFT in frame.pressed:
                self._press_left(on_ruler, frame.mouse)
        if self._gesture is None:
            return
        if abs(frame.mouse[0] - self._press[0]) > SHAKE or abs(frame.mouse[1] - self._press[1]) > SHAKE:
            self._moved = True
        self._follow(frame.mouse)
        if (MIDDLE if self._gesture == "pan" else LEFT) not in frame.down:
            self._release()

    def _zoom(self, x: float, notches: float) -> None:
        t = self.t_at(x)
        self.scale = min(max(self.scale * 1.25 ** notches, SCALES[0]), SCALES[1])
        self.start = max(0.0, t - (x - self._area.x - MARGIN) / self.scale)

    def _begin(self, gesture: str, start: float) -> None:
        self._gesture, self._press, self._from, self._moved = gesture, self.app.ui.frame.mouse, start, False

    def _press_left(self, on_ruler: bool, mouse: tuple[float, float]) -> None:
        scene, t = self.scene, self.t_at(mouse[0])
        scene.pause()
        self._cursor, self._points = scene.cursor, set(scene.chosen)
        if on_ruler:
            offset = mouse[0] - self.x_at(scene.length)
            if 0 < offset <= 10:
                self._begin("end", scene.length)
            else:
                self._begin("cursor", t)
                scene.chosen = set()            # the panel shows what is at the cursor
            return
        found = self.key_under(mouse)
        toggle = self.app.ui.frame.mods.ctrl or self.app.ui.frame.mods.shift
        if found is None:
            self._begin("area", t)
            self._points = self._points if toggle else set()
            scene.chosen = set(self._points)
        elif toggle:
            scene.chosen ^= {found}
            scene.track = found[0]
            self._show_one()
        else:
            if found not in scene.chosen:
                scene.chosen = {found}
            self._points, self._grabbed, scene.track = set(scene.chosen), found, found[0]
            self._begin("keys", t)
            scene.move_cursor(found[1])

    def _follow(self, mouse: tuple[float, float]) -> None:
        """The mouse has moved with the button down."""
        scene, gesture = self.scene, self._gesture
        if gesture == "pan":
            self.start = max(0.0, self._from - (mouse[0] - self._press[0]) / self.scale)
        elif gesture == "cursor":
            scene.move_cursor(self.snapped(self.t_at(mouse[0])))
        elif not self._moved:
            return
        elif gesture == "end":
            end = self._end_at(mouse[0])
            scene.try_out(lambda data: edits.set_length(data, end))
        elif gesture == "keys":
            dt = self._shift(mouse[0])
            scene.try_out(lambda data: self._choose(edits.move_keys(data, self._points, dt)))
            scene.move_cursor(self._grabbed[1] + max(dt, -min(t for _, t in self._points)))
        elif gesture == "area":
            scene.chosen = self._points | self._inside(mouse)

    def _choose(self, points: set[Point]) -> None:
        self.scene.chosen = points

    def _shift(self, x: float) -> float:
        """How far the keys go, so that the one grabbed falls on the grid."""
        return self.snapped(self._grabbed[1] + (x - self._press[0]) / self.scale) - self._grabbed[1]

    def _end_at(self, x: float) -> float:
        return self.snapped(self._from + (x - self._press[0]) / self.scale)

    def _inside(self, mouse: tuple[float, float]) -> set[Point]:
        """Keys inside the rectangle."""
        (x0, x1), (y0, y1) = (sorted(axis) for axis in zip(self._corner(), mouse))
        return {(rank, key["t"]) for rank, track in enumerate(edits.tracks(self.scene.data)) for key in track["keys"]
                if x0 <= self.x_at(key["t"]) <= x1 and y0 <= self.row_y(rank) + ROW_H / 2 <= y1}

    def _release(self) -> None:
        """The button goes up: the gesture becomes one action."""
        scene, gesture, moved = self.scene, self._gesture, self._moved
        x, points = self.app.ui.frame.mouse[0], self._points
        self._gesture = None
        if gesture == "area" and not moved:
            track = floor((self._press[1] - self._area.y + self._scroll) / ROW_H)
            scene.track = track if track < len(edits.tracks(scene.data)) else None
            scene.move_cursor(self.snapped(self.t_at(x)))
        elif gesture == "area":
            self._show_one()
        elif gesture == "end" and moved:
            end = self._end_at(x)
            scene.edit("Changer la duree de la scene", lambda data: edits.set_length(data, end))
        elif gesture == "keys" and moved:
            dt = self._shift(x)
            label = "Deplacer des points cles" if len(points) > 1 else "Deplacer un point cle"
            scene.edit(label, lambda data: self._choose(edits.move_keys(data, points, dt)))

    def _show_one(self) -> None:
        """The panel shows the instant of the cursor: bring it on the only key chosen."""
        if len(self.scene.chosen) == 1:
            (self.scene.track, t), = self.scene.chosen
            self.scene.move_cursor(t)

    def cancel(self) -> bool:
        """Give up what the mouse is doing; False when it does nothing."""
        gesture, self._gesture = self._gesture, None
        if gesture in ("keys", "area", "cursor"):
            self.scene.cursor = self._grabbed[1] if gesture == "keys" else self._cursor
            self.scene.chosen = set(self._points)
        return gesture is not None

    # ----- New tracks ----- #
    def additions(self) -> list[tuple[str, Callable[[], None] | None]]:
        """(name, action) of each thing that can have a track; no action: a title."""
        scene = self.scene
        plain = [(LABELS[kind], lambda kind=kind: scene.add_track(kind)) for kind in ("camera", "dialog", "sound",
                                                                                      "screen")]
        return [*plain, (LABELS["tiles"], lambda: scene.add_track("tiles", scene.free_group())), ("Personnages", None),
                *((scene.who(rank), lambda rank=rank: scene.add_entity_track(rank))
                  for rank in (PLAYER, *range(len(self.app.model.entities()))))]


def timeline(app: EditorApp, rect: Rect) -> None:
    """The timeline of the scene opened."""
    app.scene.timeline.draw(rect)
