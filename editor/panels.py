# -*- coding: utf-8 -*-

"""
editor.panels
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Panels around the map: tools and palette of tiles, and the marks of the tools on the map.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING

# import game_libs
from game_libs.assets_cache import AssetsCache
from game_libs.geometry import Rect
from game_libs.ui import contains, cut_left, cut_top, number_field, pad, scroll_area, theme

# import editor
from .tools import MAX_BRUSH, ToolBox
from .viewport import thumbnail

if TYPE_CHECKING:
    from game_libs.level.tilemap import TilesetData
    from game_libs.rendering.gfx import Gfx
    from game_libs.ui import Ui
    from .app import EditorApp

LINE: int = theme.ROW + theme.GAP
TILE: int = 48              # side of a tile in the palette
SOLID_COLOR = (255, 110, 90)
# tool -> (shortcut, icon: a file of assets/Editor or a character, name, how to use it)
TOOL_BUTTONS: dict[str, tuple[str, str, str, str]] = {
    "brush": ("b", "brush.png", "Pinceau", "Peindre la tuile choisie."),
    "rectangle": ("r", "rectangle.png", "Rectangle", "Remplir un rectangle, d'un coin à l'autre."),
    "fill": ("f", "fill.png", "Remplissage", "Remplir toute une zone de tuiles identiques."),
    "eraser": ("e", "⌫", "Gomme", "Effacer des tuiles."),
    "picker": ("i", "⌖", "Pipette", "Reprendre une tuile de la carte. Aussi : clic droit."),
    "select": ("s", "⬚", "Sélection", "Choisir des tuiles pour les déplacer, copier ou effacer."),
    "player": ("j", "entity.png", "Joueur", "Choisir où commence le joueur. Alt : hors de la grille."),
}
MAX_PREVIEW: int = 2000     # tiles drawn one by one; beyond, a plain rectangle


# ----- Left panel ----- #
def scenery_panel(app: EditorApp, rect: Rect) -> None:
    """Tools and palette."""
    ui, box = app.ui, app.tools
    row, rect = cut_top(rect, 38)
    for tool, (char, icon, name, text) in TOOL_BUTTONS.items():
        place, row = cut_left(row, 36)
        row = cut_left(row, 4)[1]
        image = AssetsCache.load_image(f"assets/Editor/{icon}") if icon.endswith(".png") else None
        if ui.button(f"tool:{tool}", cut_top(place, 36)[0], "", icon="" if image else icon, image=image,
                     selected=box.tool == tool, tooltip=f"{name} ({char.upper()}). {text}"):
            box.finish()
            box.tool = tool
    line, rect = cut_top(cut_top(rect, theme.GAP)[1], LINE)
    label, field = cut_left(cut_top(line, theme.ROW)[0], 140)
    ui.label(label, "Taille du pinceau", color=theme.DIM)
    size = number_field(ui, "brush_size", field, box.size, lo=1, hi=MAX_BRUSH, integer=True)
    if size is not None:
        box.size = size
    if app.level is not None:
        tilemap = app.shown_background() or app.level.tilemap
        tile_palette(ui, rect, tilemap.tileset, box)


def tile_palette(ui: Ui, rect: Rect, tileset: TilesetData, box: ToolBox) -> None:
    """Tiles to paint with; the solid ones have a red border."""
    step = TILE + 6
    columns = max(1, (rect.w - 10) // step)
    rows = -(-len(tileset.tiles) // columns)
    if box.tile >= len(tileset.tiles):
        box.tile = 0
    with scroll_area(ui, "palette", rect, rows * step) as content:
        for i, tile in enumerate(tileset.tiles):
            place = Rect(content.x + i % columns * step, content.y + i // columns * step, TILE, TILE)
            if place.bottom < rect.y or place.y > rect.bottom:
                continue
            hovered, _, clicked = ui.interact(f"tile:{i}", place)
            ui.gfx.draw_rect(tuple(place), (0, 0, 0))
            ui.gfx.draw_image(thumbnail(tile), place.x, place.y, size=(TILE, TILE))
            chosen = i == box.tile and box.tool != "eraser"
            if chosen or hovered or tile.hitbox:
                color = theme.ACCENT if chosen else theme.TEXT if hovered else SOLID_COLOR
                ui.gfx.draw_rect(tuple(place), color, thickness=3 if chosen else 2)
            ui.tooltip(f"tile:{i}", place, "Solide : on ne la traverse pas." if tile.hitbox
                       else "Décor : on passe devant.")
            if clicked:
                box.finish()
                box.tile = i
                if box.tool not in ("brush", "rectangle", "fill"):
                    box.tool = "brush"


# ----- Marks on the map ----- #
def draw_marks(app: EditorApp, gfx: Gfx) -> None:
    """What the tools are about to do, in level coordinates."""
    box, view = app.tools, app.viewport
    ts, line = view.tile_size, 2 / view.zoom
    tiles = (app.shown_background() or app.level.tilemap).tileset.tiles
    if len(box.preview) > MAX_PREVIEW:
        xs, ys = [x for x, _ in box.preview], [y for _, y in box.preview]
        gfx.draw_rect((min(xs) * ts, min(ys) * ts, (max(xs) - min(xs) + 1) * ts,
                       (max(ys) - min(ys) + 1) * ts), (*theme.ACCENT, 90))
    else:
        for (x, y), tile in box.preview.items():
            gfx.draw_rect((x * ts, y * ts, ts, ts), (0, 0, 0))
            if 0 <= tile < len(tiles):
                gfx.draw_image(thumbnail(tiles[tile]), x * ts, y * ts, size=(ts, ts), alpha=0.8)
    if box.selection:
        (x0, y0), (x1, y1) = box.selection
        area = (x0 * ts, y0 * ts, (x1 - x0 + 1) * ts, (y1 - y0 + 1) * ts)
        gfx.draw_rect(area, (*theme.ACCENT, 40))
        gfx.draw_rect(area, theme.ACCENT, thickness=line)
    if box.player is not None:
        width, height = app.model.player_size()
        x, y = box.player
        gfx.draw_rect((x - width / 2, y - height / 2, width, height), (*theme.ACCENT, 120))
    elif contains(view.rect, app.ui.frame.mouse) and not app.ui.wants_mouse:
        cell = view.cell_at(app.ui.frame.mouse)
        cells = box.brush_cells(cell) if box.tool in ("brush", "eraser") else [cell]
        side = round(len(cells) ** 0.5) * ts
        gfx.draw_rect((cells[0][0] * ts, cells[0][1] * ts, side, side), theme.TEXT, thickness=line)


def panel_area(rect: Rect) -> Rect:
    """Inside of a panel."""
    return pad(rect, theme.GAP)
