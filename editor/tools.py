# -*- coding: utf-8 -*-

"""
editor.tools
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Drawing tools: what a press, a drag and a release on the map do to the model.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations

# import editor
from .entity_tools import EntityTool
from .model import Change, EditorModel
from .tile_ops import Cell, Changes, Grid, copy_block, flood, line, paste, rectangle

Point = tuple[float, float]
TOOLS: tuple[str, ...] = ("brush", "rectangle", "fill", "eraser", "picker", "select", "player", "entity")
MAX_BRUSH: int = 9


# ----- ToolBox class ----- #
class ToolBox:
    """
    ToolBox object

    Attributes:
        - tool (str): One of TOOLS.
        - tile (int): Tile painted.
        - size (int): Side of the brush and of the eraser, in tiles.
        - free (bool): Place the player anywhere rather than on the grid.
        - entities (EntityTool): What the tool "entity" does.
        - selection (tuple[Cell, Cell] | None): Top-left and bottom-right tiles selected.
        - preview (Changes): Tiles that a release would paint.
        - player (Point | None): Where a release would put the player.
    """

    def __init__(self, model: EditorModel) -> None:
        self.model: EditorModel = model
        self.tool: str = "brush"
        self.tile: int = 0
        self.size: int = 1
        self.free: bool = False
        self.selection: tuple[Cell, Cell] | None = None
        self.preview: Changes = {}
        self.player: Point | None = None
        self._gesture: str | None = None        # tool, or "move", between press and release
        self._start: Cell = (0, 0)
        self._last: Cell = (0, 0)
        self._block: Grid = []                  # tiles being moved
        self._copied: Grid = []
        self.entities: EntityTool = EntityTool(model)
        model.listeners.append(self._on_change)

    @property
    def busy(self) -> bool:
        """A gesture is in progress."""
        return self._gesture is not None

    def _on_change(self, change: Change) -> None:
        self.entities.on_change(change)
        if change.kind in ("open", "map"):      # cells no longer mean the same thing
            self._gesture, self.selection, self.preview, self.player = None, None, {}, None

    # ----- Gestures ----- #
    def press(self, cell: Cell, world: Point) -> None:
        """The button goes down on a tile, at a point of the level."""
        self.finish()
        if self.tool == "entity":
            self._gesture = "entity"
            self.entities.press(world)
            return
        count = self.model.tile_count()
        if count is not None and self.tile >= count:    # chosen for a map with other tiles
            self.tile = 0
        self._gesture, self._start, self._last = self.tool, cell, cell
        if self.tool in ("brush", "eraser"):
            self.model.history.begin("Peindre" if self.tool == "brush" else "Effacer")
            self._paint_brush([cell])
        elif self.tool == "fill":
            cells = flood(self.model.painted.data["tiles"], cell)
            self.model.paint(dict.fromkeys(cells, self.tile), "Remplir")
        elif self.tool == "picker":
            self.pick(cell)
        elif self.tool == "select" and self.selection and _inside(cell, self.selection):
            self._gesture = "move"
            self._block = copy_block(self.model.painted.data["tiles"], *self.selection)
        else:
            self.drag(cell, world)

    def drag(self, cell: Cell, world: Point) -> None:
        """The mouse moves with the button down."""
        gesture = self._gesture
        if gesture in ("brush", "eraser"):
            self._paint_brush(line(self._last, cell))
        elif gesture == "rectangle":
            self.preview = dict.fromkeys(rectangle(self._start, cell), self.tile)
        elif gesture == "select":
            self.selection = self._on_map(_ordered(self._start, cell))
        elif gesture == "move":
            self.preview = self._moved(cell)
        elif gesture == "entity":
            self.entities.drag(world)
        elif gesture == "player":
            self.player = world if self.free else self._standing(cell)
        self._last = cell

    def release(self) -> None:
        """The button goes up: the gesture becomes one action."""
        gesture, self._gesture = self._gesture, None
        preview, self.preview = self.preview, {}
        player, self.player = self.player, None
        if gesture in ("brush", "eraser"):
            self.model.history.end()
        elif gesture == "entity":
            self.entities.release()
        elif gesture == "rectangle":
            self.model.paint(preview, "Dessiner un rectangle")
        elif gesture == "move" and self._last != self._start:
            (x0, y0), (x1, y1) = self.selection
            dx, dy = self._last[0] - self._start[0], self._last[1] - self._start[1]
            self.model.paint(preview, "Déplacer la sélection")
            self.selection = self._on_map(((x0 + dx, y0 + dy), (x1 + dx, y1 + dy)))
        elif gesture == "player" and player is not None:
            self.model.move_player(*player)

    def finish(self) -> None:
        """End a gesture left open, as a release would."""
        if self._gesture is not None:
            self.release()

    def cancel(self) -> None:
        """Give up the gesture, or the selection when there is none."""
        if self._gesture is None:
            self.selection = None
            if self.tool == "entity" and self.entities.pointing is not None:
                self.entities.pointing = None
            elif self.tool == "entity":
                self.entities.chosen = []
            return
        self.entities.cancel_gesture()
        if self._gesture in ("brush", "eraser"):
            self.model.history.cancel()
        self._gesture, self.preview, self.player = None, {}, None

    def pick(self, cell: Cell) -> None:
        """Take the tile of the map, and the tool to paint it."""
        grid, (x, y) = self.model.painted.data["tiles"], cell
        if not (0 <= y < len(grid) and 0 <= x < len(grid[y])):
            return
        if grid[y][x] == -1:
            self.tool = "eraser"
        else:
            self.tool, self.tile = "brush", grid[y][x]

    def brush_cells(self, cell: Cell) -> list[Cell]:
        """Tiles covered by the brush on a tile."""
        x, y = cell[0] - (self.size - 1) // 2, cell[1] - (self.size - 1) // 2
        return rectangle((x, y), (x + self.size - 1, y + self.size - 1))

    def _paint_brush(self, cells: list[Cell]) -> None:
        tile = self.tile if self._gesture == "brush" else -1
        self.model.paint({c: tile for cell in cells for c in self.brush_cells(cell)})

    def _moved(self, cell: Cell) -> Changes:
        """Changes moving the selected block as far as the mouse has gone."""
        (x, y), _ = self.selection
        x, y = max(0, x), max(0, y)             # the block starts inside the map
        holes = {(x + i, y + j): -1 for j, row in enumerate(self._block) for i in range(len(row))}
        return holes | paste(self._block, (x + cell[0] - self._start[0], y + cell[1] - self._start[1]))

    def _standing(self, cell: Cell) -> Point:
        """Centre of the player standing on the floor of a tile."""
        ts, height = self.model.tile_size(), self.model.player_size()[1]
        return (cell[0] + 0.5) * ts, (cell[1] + 1) * ts - height / 2

    # ----- Selection ----- #
    def _on_map(self, corners: tuple[Cell, Cell]) -> tuple[Cell, Cell] | None:
        """Part of a rectangle lying on the map, None when there is none."""
        (x0, y0), (x1, y1) = corners
        width, height = self.model.painted.data["size"]
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(width - 1, x1), min(height - 1, y1)
        return ((x0, y0), (x1, y1)) if x0 <= x1 and y0 <= y1 else None

    def copy(self) -> None:
        """Remember what is selected: entities, or tiles."""
        if self.tool == "entity":
            self.entities.copy()
        elif self.selection:
            self._copied = copy_block(self.model.painted.data["tiles"], *self.selection)

    def cut(self) -> None:
        """Remember what is selected and erase it."""
        self.copy()
        self.delete()

    def delete(self) -> None:
        """Erase what is selected."""
        if self.tool == "entity":
            self.entities.delete()
        elif self.selection:
            self.model.paint(dict.fromkeys(rectangle(*self.selection), -1), "Effacer la sélection")

    def paste(self, cell: Cell) -> int:
        """
        Paint the tiles copied, the top-left one on a tile, and select them. Returns how many
        were left out because the tileset of the map does not have them.
        """
        if not self._copied or not self._copied[0]:
            return 0
        self.finish()
        changes, count = paste(self._copied, cell), self.model.tile_count()
        known = {c: tile for c, tile in changes.items() if count is None or tile < count}
        self.model.paint(known, "Coller")
        self.tool = "select"
        self.selection = self._on_map(
            (cell, (cell[0] + len(self._copied[0]) - 1, cell[1] + len(self._copied) - 1)))
        return len(changes) - len(known)


# ----- Helpers ----- #
def _ordered(a: Cell, b: Cell) -> tuple[Cell, Cell]:
    """Top-left and bottom-right corners of a rectangle."""
    return (min(a[0], b[0]), min(a[1], b[1])), (max(a[0], b[0]), max(a[1], b[1]))


def _inside(cell: Cell, corners: tuple[Cell, Cell]) -> bool:
    (x0, y0), (x1, y1) = corners
    return x0 <= cell[0] <= x1 and y0 <= cell[1] <= y1
