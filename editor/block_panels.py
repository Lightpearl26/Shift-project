# -*- coding: utf-8 -*-

"""
editor.block_panels
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Actions to choose from, and the blocks of a behaviour in place of the map.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING

# import game_libs
from game_libs.ecs_core.ai.vocabulary import ADVANCED, COMMANDS
from game_libs.geometry import Rect
from game_libs.ui import contains, cut_left, cut_right, cut_top, drag_source, drop_target, pad
from game_libs.ui import scroll_area, theme

# import editor
from .block_edits import Path, at
from .block_editor import IF
from .blocks import Script, Unreadable
from .sentences import Row, block_text, depth_of, incomplete, menu_text, situation_text, slot_near

if TYPE_CHECKING:
    from .app import EditorApp

ROW: int = 30
STEP: int = 28              # indent of what a "Si" holds
NUMBER: int = 34            # width of the ranks
EDGE: int = 36              # dragging this close to a border scrolls
UNKNOWN: str = "Autres"
COLORS: dict[str, tuple[int, int, int]] = {
    "Deplacement": (90, 170, 255), "Temps": (190, 150, 255), "Paroles et sons": (255, 170, 90),
    "Memoire": (110, 220, 170), "Mecanismes": (255, 140, 190), "Objets": (120, 225, 235),
    "Lecture": (235, 215, 170), "Apparence": (160, 235, 120), "Signaux": (255, 235, 130), "Creation": (255, 130, 110),
    "Choix": (255, 210, 90), ADVANCED: (150, 140, 166), UNKNOWN: (255, 120, 110)}
CATEGORY: dict[str, str] = {phrase.name: phrase.category for phrase in COMMANDS}


# ----- Left panel ----- #
def _entries(app: EditorApp) -> list[tuple[str, int | None]]:
    """(text, rank in COMMANDS) of each line of the palette, None for a title."""
    found: list[tuple[str, int | None]] = []
    for category in dict.fromkeys(phrase.category for phrase in COMMANDS):
        if category == ADVANCED:
            found += [("Choix", None), ("Si …", IF)]
        found.append((category, None))
        if category != ADVANCED or app.ui.state.get("blocks:advanced"):
            found += [(menu_text(phrase), i) for i, phrase in enumerate(COMMANDS)
                      if phrase.category == category and phrase.offered]
    return found


def palette(app: EditorApp, rect: Rect) -> None:
    """Actions to drop among the blocks; a click adds one after the block chosen."""
    ui, blocks = app.ui, app.blocks
    title, rect = cut_top(rect, ROW)
    ui.label(title, "Actions", color=theme.ACCENT)
    if blocks.script is None or blocks.show_text:
        ui.paragraph(rect, "Ce texte ne se modifie pas ici.", color=theme.DIM)
        return
    line, rect = cut_top(rect, 2 * theme.ROW)
    ui.paragraph(line, "Glissez une action parmi les blocs, ou cliquez pour l'ajouter.", color=theme.DIM)
    entries = _entries(app)
    with scroll_area(ui, "actions", rect, (len(entries) + 2) * ROW) as content:
        for i, (text, number) in enumerate([*entries, ("Situations", None), ("Quand …", None)]):
            row = Rect(content.x, content.y + i * ROW, content.w, ROW - 3)
            if row.bottom < rect.y or row.y > rect.bottom:
                continue
            if i == len(entries) + 1:
                if ui.button("add:situation", row, text, icon="+",
                             tooltip="Des actions differentes quand une condition est vraie"):
                    blocks.add_situation()
            elif text == ADVANCED:
                shown = bool(ui.state.get("blocks:advanced"))
                if ui.button("add:advanced", row, text, icon="▾" if shown else "▶"):
                    ui.state["blocks:advanced"] = not shown
            elif number is None:
                ui.label(row, text, color=theme.DIM)
            else:
                id = "add:if" if number == IF else f"add:{number}"
                hovered, _, clicked = ui.interact(id, row)
                ui.gfx.draw_rect(tuple(row), theme.HOVERED if hovered else theme.PANEL_DARK)
                category = "Choix" if number == IF else COMMANDS[number].category
                ui.gfx.draw_rect((row.x, row.y, 4, row.h), COLORS[category])
                ui.label(Rect(row.x + 12, row.y, row.w - 16, row.h), text)
                drag_source(ui, id, row, ("action", number), text)
                if clicked:
                    blocks.add(number)


# ----- Centre ----- #
def script_view(app: EditorApp, rect: Rect) -> None:
    """The blocks, or the text of the script."""
    ui, blocks = app.ui, app.blocks
    ui.panel(rect)
    head, body = cut_top(pad(rect, theme.GAP), theme.ROW)
    close, head = cut_right(head, 90)
    if ui.button("blocks:close", close, "Fermer", tooltip="Revenir a la carte (Echap)"):
        blocks.close()
        return
    if blocks.script is not None:
        button, head = cut_right(cut_right(head, theme.GAP)[1], 150)
        if ui.button("blocks:text", button, "Voir les blocs" if blocks.show_text else "Voir le texte",
                     tooltip="Le fichier tel que le jeu le lit"):
            blocks.show_text = not blocks.show_text
    number = sum(blocks.users.values())
    users = f"{number} entite{'s' if number > 1 else ''}" if number else "inutilise"
    ui.label(cut_right(head, theme.GAP)[1], f"{blocks.name} — {users}", color=theme.ACCENT)
    body = cut_top(body, theme.GAP)[1]
    if blocks.script is None or blocks.show_text:
        text_view(app, body, blocks.text, blocks.problem)
    else:
        _blocks_view(app, body)


def text_view(app: EditorApp, rect: Rect, text: str, problem: Unreadable | None) -> None:
    """A file as it is written, and what stops the editor from showing it better."""
    ui, wrong = app.ui, 0
    if problem is not None:
        reason, wrong = f"Lecture seule, {problem}", problem.line
        height = theme.text_font().measure(reason, rect.w)[1] + theme.GAP
        place, rect = cut_top(rect, height)
        ui.paragraph(place, reason, color=theme.ERROR)
    lines = text.splitlines()
    step = round(theme.text_font().line_height)
    with scroll_area(ui, "script:text", rect, len(lines) * step) as content:
        first = max(0, (rect.y - content.y) // step)
        for i in range(first, min(len(lines), first + rect.h // step + 2)):
            line = Rect(content.x, content.y + i * step, content.w, step)
            color = theme.ERROR if i + 1 == wrong else theme.TEXT
            number, line = cut_left(line, 44)
            ui.label(cut_right(number, 10)[1], str(i + 1), color=theme.DIM, align="right")
            ui.label(line, lines[i].replace("\t", "→   "), color=color)


def _blocks_view(app: EditorApp, rect: Rect) -> None:
    ui, blocks = app.ui, app.blocks
    # both as they were: a button may change them before the last line
    rows, script = blocks.rows, blocks.script
    dragging = isinstance(ui.drag, tuple) and ui.drag[0] in ("action", "block")
    if dragging:
        _scroll_at_edges(app, rect)
    slot = None
    # one more line, to drop at the end
    with scroll_area(ui, "script", rect, (len(rows) + 1) * ROW) as content:
        first = max(0, (rect.y - content.y) // ROW)
        for i in range(first, min(len(rows), first + rect.h // ROW + 2)):
            _draw_row(app, script, rows[i], Rect(content.x, content.y + i * ROW, content.w, ROW))
        if dragging and contains(rect, ui.frame.mouse):
            slot = _draw_slot(app, content)
    dropped = drop_target(ui, rect)
    if dropped is not None and slot is not None:
        blocks.drop(dropped, slot)


def _scroll_at_edges(app: EditorApp, rect: Rect) -> None:
    ui, y = app.ui, app.ui.frame.mouse[1]
    if contains(rect, ui.frame.mouse):
        step = 8 if y > rect.bottom - EDGE else -8 if y < rect.y + EDGE else 0
        ui.state["script:scroll"] = float(ui.state.get("script:scroll", 0.0)) + step


def _draw_slot(app: EditorApp, content: Rect) -> Path:
    """Show and return where what is dragged would go."""
    ui, rows = app.ui, app.blocks.rows
    x, y = ui.frame.mouse
    i = max(0, min(len(rows) - 1, round((y - content.y) / ROW) - 1))
    while i > 0 and not rows[i].slots:          # the note of a block goes with it
        i -= 1
    while not rows[i].slots:
        i += 1
    slot = slot_near(rows[i], (x - content.x - NUMBER) / STEP)
    left = content.x + NUMBER + depth_of(slot) * STEP
    ui.gfx.draw_rect((left, content.y + (i + 1) * ROW - 2, content.right - left, 3), theme.ACCENT)
    return slot


def _draw_row(app: EditorApp, script: Script, row: Row, rect: Rect) -> None:
    ui, blocks = app.ui, app.blocks
    id = f"{row.kind}:{'.'.join(map(str, row.path))}"
    chosen, rank = blocks.path == row.path, row.path[-1]
    if row.kind == "situation":
        for step, icon, tip in ((1, "↓", "Descendre"), (-1, "↑", "Monter : la premiere situation vraie l'emporte")):
            button, rect = cut_right(rect, ROW)
            if ui.button(f"{id}:{'down' if step > 0 else 'up'}", pad(button, 2), "", icon=icon, tooltip=tip,
                         enabled=0 <= rank + step < len(script.situations)):
                blocks.move_situation(rank, step)
    hovered, _, clicked = ui.interact(id, rect)
    if clicked:
        blocks.path = row.path
    place = Rect(rect.x + (0 if row.kind == "situation" else NUMBER + row.depth * STEP), rect.y + 1, 0, ROW - 3)
    place.w = rect.right - place.x
    item = at(script, row.path)
    for depth in range(row.depth):              # what the "Si" above holds
        ui.gfx.draw_rect((rect.x + NUMBER + depth * STEP + 2, rect.y, 2, ROW), COLORS["Choix"])
    text_place = Rect(place.x + 12, place.y, place.w - 16, place.h)
    if row.kind == "note":
        first, *others = item.comment.splitlines()
        ui.label(text_place, f"{first} …" if others else first, color=theme.DIM)
        return
    if row.kind == "empty":
        ui.label(text_place, "Glissez une action ici.", color=theme.DIM)
        return
    if row.kind == "else":
        ui.label(text_place, "Sinon" if item.otherwise else "Sinon, rien", color=COLORS["Choix"])
        return
    ui.gfx.draw_rect(tuple(place), theme.SELECTED if chosen else theme.HOVERED if hovered else theme.PANEL_DARK)
    if row.kind == "situation":
        text = situation_text(script, rank)
        ui.gfx.draw_rect(tuple(place), theme.ACCENT if chosen else theme.BORDER, thickness=1)
        ui.label(text_place, text, color=theme.ACCENT)
    else:
        text = block_text(item, script.args)
        category = "Choix" if item.cmd == "if" else CATEGORY.get(item.cmd, UNKNOWN)
        ui.gfx.draw_rect((place.x, place.y, 4, place.h), COLORS[category])
        ui.label(text_place, text, color=theme.ERROR if incomplete(item) else theme.TEXT)
        if row.depth == 0:
            ui.label(Rect(rect.x, place.y, NUMBER - 8, place.h), str(rank + 1), color=theme.DIM, align="right")
        drag_source(ui, id, rect, ("block", row.path), text)
    if theme.text_font().measure(text)[0] > text_place.w:
        ui.tooltip(id, rect, text)
