# -*- coding: utf-8 -*-

"""
editor.entity_panels
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Panels about entities: the types to drop on the map, and the marks of the entities on it.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING

# import game_libs
from game_libs.assets_registry import AssetsRegistry
from game_libs.geometry import Rect
from game_libs.rendering.entity_renderer import ENTITY_COLOR
from game_libs.ui import contains, cut_left, cut_top, drag_source, drop_target, pad, scroll_area, theme

# import editor
from .entity_rules import display_name
from .storage import StorageError

if TYPE_CHECKING:
    from game_libs.level.sprite import SpriteSheet
    from game_libs.rendering.gfx import Gfx
    from .app import EditorApp

IMAGE: int = 40             # side of the image of a type in the list
ROW: int = IMAGE + 12


# ----- Images ----- #
def sheet_named(name: str | None) -> SpriteSheet | None:
    """An image of entities, None when there is none or it cannot be read."""
    try:
        return AssetsRegistry.load_spritesheet(name) if name else None
    except Exception:           # the list of problems says why
        return None


def draw_still(gfx: Gfx, sheet: SpriteSheet | None, rect: Rect) -> None:
    """First image of an entity, as large as it fits in rect without being enlarged."""
    if sheet is None:
        side = round(min(rect.size) * 0.7)
        gfx.draw_rect((rect.centerx - side // 2, rect.centery - side // 2, side, side), ENTITY_COLOR)
        return
    width, height = sheet.frame_width, sheet.frame_height
    scale = min(1.0, rect.w / width, rect.h / height)
    w, h = round(width * scale), round(height * scale)
    gfx.draw_image(sheet.image, rect.x + (rect.w - w) // 2, rect.y + (rect.h - h) // 2, size=(w, h),
                   src=(0, 0, width, height))


# ----- Types ----- #
def type_list(app: EditorApp, rect: Rect) -> None:
    """Every type, to drop on the map; a click shows its settings."""
    ui, model = app.ui, app.model
    line, rect = cut_top(rect, 2 * theme.ROW)
    ui.paragraph(line, "Glissez un type sur la carte pour l'y ajouter. Cliquez pour le régler.",
                 color=theme.DIM)
    with scroll_area(ui, "types", rect, len(app.types) * ROW) as content:
        for i, name in enumerate(app.types):
            row = Rect(content.x, content.y + i * ROW, content.w, ROW - 4)
            if row.bottom < rect.y or row.y > rect.bottom:
                continue
            id, good = f"type:{name}", True
            try:
                blueprint = model.blueprint(name)
            except StorageError as e:
                blueprint, good = {}, False
                ui.tooltip(id, row, str(e))
            label = display_name(name, blueprint)
            hovered, _, clicked = ui.interact(id, row)
            chosen = app.chosen_type == name
            ui.gfx.draw_rect(tuple(row), theme.SELECTED if chosen else theme.HOVERED if hovered
                             else theme.PANEL_DARK)
            place, text = cut_left(pad(row, 4), IMAGE)
            draw_still(ui.gfx, sheet_named("player" if name == "player" else blueprint.get("sprite")),
                       place)
            ui.label(cut_left(text, theme.GAP)[1], label, color=None if good else theme.ERROR)
            if name != "player" and good:
                drag_source(ui, id, row, ("type", name), label)
            if clicked and good:
                app.select_type(name)


def drop_type(app: EditorApp) -> None:
    """Add the type dropped on the map."""
    ui, view = app.ui, app.viewport
    dropped = drop_target(ui, view.rect)
    if isinstance(dropped, tuple) and dropped[0] == "type" and contains(view.rect, ui.frame.mouse):
        point = view.world_at(ui.frame.mouse)
        if app.on_level(point):
            app.tools.entities.free = ui.frame.mods.alt
            app.tools.entities.add(dropped[1], point)
        else:
            app.notify("Déposez l'entité sur la carte.")


# ----- Marks on the map ----- #
def draw_entity_marks(app: EditorApp, gfx: Gfx) -> None:
    """Entities selected, moved or about to be dropped, in level coordinates."""
    tool, model, view = app.tools.entities, app.model, app.viewport
    line, mouse = 2 / view.zoom, app.ui.frame.mouse
    for index in tool.chosen:
        x, y, w, h = model.hitbox(index)
        if index in tool.moving:
            x, y = tool.moving[index]
            _draw_ghost(gfx, model.sprite(index), x, y, w, h)
        gfx.draw_rect((x - w / 2, y - h / 2, w, h), theme.ACCENT, thickness=line)
    if tool.area is not None:
        (x0, x1), (y0, y1) = (sorted(axis) for axis in zip(*tool.area))
        gfx.draw_rect((x0, y0, x1 - x0, y1 - y0), (*theme.ACCENT, 40))
        gfx.draw_rect((x0, y0, x1 - x0, y1 - y0), theme.ACCENT, thickness=line)
    if not contains(view.rect, mouse):
        return
    point, dragged = view.world_at(mouse), app.ui.drag
    if isinstance(dragged, tuple) and dragged[0] == "type":
        tool.free = app.ui.frame.mods.alt
        w, h = tool.type_size(dragged[1])
        x, y = tool.place(point, (w, h))
        _draw_ghost(gfx, model.blueprint(dragged[1]).get("sprite"), x, y, w, h)
        gfx.draw_rect((x - w / 2, y - h / 2, w, h), theme.ACCENT, thickness=line)
    elif not app.ui.wants_mouse and not app.tools.busy:
        index = tool.at(point)
        if index is not None and index not in tool.chosen:
            x, y, w, h = model.hitbox(index)
            gfx.draw_rect((x - w / 2, y - h / 2, w, h), theme.TEXT, thickness=line)


def _draw_ghost(gfx: Gfx, sprite: str | None, x: float, y: float, w: float, h: float) -> None:
    """An entity where it would be, drawn from the top-left of its body as the game does."""
    sheet = sheet_named(sprite)
    if sheet is None:
        gfx.draw_rect((x - w / 2, y - h / 2, w, h), ENTITY_COLOR)
    else:
        gfx.draw_image(sheet.image, x - w / 2, y - h / 2, alpha=0.6,
                       src=(0, 0, sheet.frame_width, sheet.frame_height))
