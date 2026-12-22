# -*- coding: utf-8 -*-

"""
editor.device_settings
___________________________________________________________________________________________________
Description:
    Which mechanisms an entity waits for, a door for instance: its settings, and the lines on the map.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING

# import game_libs
from game_libs.ui import cut_right, theme

if TYPE_CHECKING:
    from game_libs.rendering.gfx import Gfx
    from .app import EditorApp
    from .entity_settings import Lines


def link_rows(app: EditorApp, lines: Lines, index: int) -> None:
    """The mechanisms an entity of the level waits for."""
    ui, model, tool = app.ui, app.model, app.tools.entities
    links, linking = model.links_of(index), tool.linking == index
    if not links:
        lines.text("Rien pour l'instant.")
    for rank in links:
        button, place = cut_right(lines.line(gap=0), theme.ROW)
        ui.label(place, name_of(app, rank))
        if ui.button(f"entity:{index}:unlink:{rank}", button, "", icon="×", tooltip="Ne plus relier"):
            model.toggle_link(index, rank)
            return
    if ui.button(f"entity:{index}:link", lines.line(), "Terminer" if linking else "Relier a des mecanismes…",
                 selected=linking, tooltip="Cliquez ensuite les leviers et les plaques sur la carte"):
        tool.linking = None if linking else index
        if not linking:
            app.notify("Cliquez les leviers et les plaques a relier. Echap : terminer.")


def mechanism_row(app: EditorApp, lines: Lines, index: int) -> None:
    """What waits for a mechanism of the level."""
    if app.model.is_mechanism(index):
        count = len(app.model.linked_to(index))
        lines.text("Relie a rien : choisissez une porte pour la relier." if not count
                   else f"Relie a {count} entite{'s' if count > 1 else ''}.")


def name_of(app: EditorApp, index: int) -> str:
    """A mechanism for the user, told from the others by its rank among those of its type."""
    kind = str(app.model.entity(index).get("name"))
    same = [i for i in app.model.mechanisms() if str(app.model.entity(i).get("name")) == kind]
    return f"{app.type_label(kind)} {same.index(index) + 1}" if index in same else app.type_label(kind)


def draw_links(app: EditorApp, gfx: Gfx) -> None:
    """The links of the entities selected, in level coordinates."""
    model, tool, pairs = app.model, app.tools.entities, set()
    count = len(model.entities())
    for index in tool.chosen:
        if not 0 <= index < count:              # the player has none
            continue
        pairs |= {(index, one) for one in model.links_of(index)}
        if model.is_mechanism(index):
            pairs |= {(one, index) for one in model.linked_to(index)}
    zoom = app.viewport.zoom
    for pair in sorted(pairs):
        ends = [tool.moving.get(one, model.hitbox(one)[:2]) for one in pair]
        gfx.draw_line(*ends, theme.WARNING, 2 / zoom)
        gfx.draw_circle(ends[1], 5 / zoom, theme.WARNING)
    if tool.linking in tool.chosen:             # what can be clicked
        for one in model.mechanisms():
            x, y, w, h = model.hitbox(one)
            gfx.draw_rect((x - w / 2 - 4, y - h / 2 - 4, w + 8, h + 8), theme.WARNING, thickness=2 / zoom)
