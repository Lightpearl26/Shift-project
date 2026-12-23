# -*- coding: utf-8 -*-

"""
game_libs.ui.widgets
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Widgets made of the basic ones: fields, choices, lists, scrolling, drag and drop.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from contextlib import contextmanager
from dataclasses import dataclass
from math import hypot, isfinite
from typing import Collection, Iterator, Sequence

# import game_libs
from ..geometry import Rect
from ..managers.display import DisplayManager
from . import theme
from .core import DRAG_DISTANCE, Ui
from .input import LEFT
from .layout import cut_left, cut_right, pad

SCROLLBAR: int = 10
WHEEL: float = 60.0         # pixels per notch
MAX_ROWS: int = 12          # options shown by a dropdown before it scrolls


# ----- Text ----- #
@dataclass
class Edit:
    """What is being typed in the focused field."""
    text: str
    caret: int
    anchor: int             # other end of the selection
    offset: float = 0.0     # pixels scrolled to keep the caret visible

    @property
    def selection(self) -> tuple[int, int]:
        """Bounds of the selection."""
        return min(self.caret, self.anchor), max(self.caret, self.anchor)

    def replace(self, new: str) -> None:
        """Put new in place of the selection."""
        start, end = self.selection
        self.text = self.text[:start] + new + self.text[end:]
        self.caret = self.anchor = start + len(new)

    def move(self, caret: int, select: bool) -> None:
        """Move the caret, extending the selection or dropping it."""
        self.caret = max(0, min(len(self.text), caret))
        if not select:
            self.anchor = self.caret


def type_in(ui: Ui, edit: Edit, moves: dict[str, int] | None = None, lines: bool = False) -> None:
    """
    Apply the keys of the frame. moves: where keys lead, besides left and right; lines: the text
    may have several.
    """
    frame = ui.frame
    for name, target in {"left": edit.caret - 1, "right": edit.caret + 1,
                         **(moves or {"home": 0, "end": len(edit.text)})}.items():
        if frame.shortcut(name):
            edit.move(target, False)
        elif frame.shortcut("+".join(sorted((*name.split("+")[:-1], "shift"))) + f"+{name.split('+')[-1]}"):
            edit.move(target, True)
    start, end = edit.selection
    if frame.shortcut("ctrl+a"):
        edit.anchor, edit.caret = 0, len(edit.text)
    if frame.shortcut("ctrl+c") or frame.shortcut("ctrl+x"):
        if end > start:
            DisplayManager.window.clipboard = edit.text[start:end]
        if frame.shortcut("ctrl+x"):
            edit.replace("")
    if frame.shortcut("ctrl+v"):
        text = DisplayManager.window.clipboard
        cleaned = "\n".join(" ".join(line.split()) for line in text.splitlines()) if lines else " ".join(text.split())
        edit.replace("".join(c for c in cleaned if c == "\n" or c.isprintable()))
    if frame.shortcut("backspace"):
        if start == end:
            edit.anchor = max(0, edit.caret - 1)
        edit.replace("")
    if frame.shortcut("delete"):
        if start == end:
            edit.anchor = min(len(edit.text), edit.caret + 1)
        edit.replace("")
    typed = "".join(c for c in frame.text if c.isprintable())
    if typed:
        edit.replace(typed)


def _caret_at(font, edit: Edit, x: float) -> int:
    """Caret position closest to x pixels after the start of the text."""
    return min(range(len(edit.text) + 1), key=lambda i: abs(font.measure(edit.text[:i])[0] - x))


def text_field(ui: Ui, id: str, rect: Rect, value: str, *, placeholder: str = "",
               error: str = "", live: bool = False) -> str | None:
    """
    One line of text. Returns the new value once validated (Enter, Tab or a click elsewhere),
    or at each change when live; None the rest of the time. Escape gives the old value back.
    """
    key = f"{id}:edit"
    edit: Edit | None = ui.state.get(key)
    font, inner = theme.text_font(), pad(rect, 6)
    result = None

    if edit is not None and ui.focus != id and not (ui.hovered(rect) and LEFT in ui.frame.pressed):
        ui.state.pop(key)                       # left: what was typed is kept
        if edit.text != value:
            result = edit.text
        edit = None

    take = ui.focus_next and ui.listening
    if (ui.hovered(rect) and LEFT in ui.frame.pressed) or take:
        ui.focus, ui.focus_next = id, False
        if edit is None:                        # first click: the whole value is selected
            edit = ui.state[key] = Edit(value, len(value), 0)
        else:
            edit.move(_caret_at(font, edit, ui.frame.mouse[0] - inner.x + edit.offset), False)
    if edit is not None:
        ui.keep_focus()
        if not take:
            before = edit.text
            type_in(ui, edit)
            if live and edit.text != before:
                result = edit.text
        tab = ui.frame.shortcut("tab") and not take
        if ui.frame.shortcut("enter") or tab:
            result = edit.text if edit.text != value else result
            ui.focus_next = tab
        if ui.frame.shortcut("enter") or ui.frame.shortcut("escape") or tab:
            ui.state.pop(key)
            ui.focus = edit = None

    ui.gfx.draw_rect(tuple(rect), theme.PANEL_DARK)
    border = theme.ERROR if error else theme.ACCENT if edit else theme.BORDER
    ui.gfx.draw_rect(tuple(rect), border, thickness=1)
    if edit is None:
        ui.label(inner, value or placeholder, color=None if value else theme.DIM)
    else:
        _draw_edit(ui, id, inner, edit)
    ui.tooltip(id, rect, error)
    return result


def _draw_edit(ui: Ui, id: str, inner: Rect, edit: Edit) -> None:
    font = theme.text_font()
    caret = font.measure(edit.text[:edit.caret])[0]
    edit.offset = max(caret - inner.w + 2, min(edit.offset, caret))
    x, y = inner.x - edit.offset, inner.y + (inner.h - font.line_height) / 2
    with ui.clip(id, inner):
        ui.gfx.draw_rect(tuple(inner), theme.PANEL_DARK)
        start, end = (font.measure(edit.text[:i])[0] for i in edit.selection)
        if end > start:
            ui.gfx.draw_rect((x + start, inner.y, end - start, inner.h), theme.SELECTED)
        ui.gfx.draw_text(font, edit.text, round(x), round(y), theme.TEXT)
        ui.gfx.draw_rect((round(x + caret), inner.y, 1, inner.h), theme.ACCENT)


def number_field(ui: Ui, id: str, rect: Rect, value: float, *, lo: float, hi: float,
                 step: float = 1, unit: str = "", integer: bool = False) -> float | None:
    """
    A number between lo and hi, typed (with a comma or a dot) or changed with - and +.
    Returns the new value, or None.
    """
    plus, rest = cut_right(rect, 24)
    minus, rest = cut_right(rest, 24)
    if unit:
        name, rest = cut_right(rest, theme.text_font().measure(unit)[0] + theme.GAP)
        ui.label(name, unit, color=theme.DIM, align="center")
    typed = text_field(ui, id, rest, f"{value:g}".replace(".", ","))
    new = None
    if typed is not None:
        try:
            new = float(typed.replace(",", ".").replace(" ", ""))
        except ValueError:
            pass
    if ui.button(f"{id}:-", minus, "−", enabled=value > lo):
        new = value - step
    if ui.button(f"{id}:+", plus, "+", enabled=value < hi):
        new = value + step
    if new is None or not isfinite(new):
        return None
    new = max(lo, min(hi, new))
    return round(new) if integer else new


# ----- Choices ----- #
def checkbox(ui: Ui, id: str, rect: Rect, text: str, value: bool) -> bool | None:
    """A box to tick; returns the new state when clicked."""
    hovered, _, clicked = ui.interact(id, rect)
    box, rest = cut_left(rect, 26)
    square = Rect(box.x, box.centery - 9, 18, 18)
    ui.gfx.draw_rect(tuple(square), theme.HOVERED if hovered else theme.PANEL_DARK)
    ui.gfx.draw_rect(tuple(square), theme.BORDER, thickness=1)
    if value:
        ui.gfx.draw_rect(tuple(pad(square, 4)), theme.ACCENT)
    ui.label(rest, text)
    return not value if clicked else None


def dropdown(ui: Ui, id: str, rect: Rect, options: Sequence[str], index: int,
             titles: Collection[int] = ()) -> int | None:
    """
    One choice among options; returns the index of the new one, on the frame after the click.
    titles: options that only name those below them.
    """
    opened, choice = f"{id}:open", f"{id}:choice"
    text = options[index] if 0 <= index < len(options) else ""
    if ui.button(id, rect, ""):
        ui.state[opened] = not ui.state.get(opened)
    arrow, inner = cut_right(pad(rect, 4), 22)
    ui.label(inner, text)
    ui.label(arrow, "▾", align="center", icon=True)
    if ui.state.get(opened):
        height = theme.ROW * min(len(options), MAX_ROWS)
        below = rect.bottom + height <= ui.gfx.size[1]
        area = Rect(rect.x, rect.bottom if below else rect.y - height, rect.w, height)

        def draw() -> None:
            ui.panel(area)
            picked = list_box(ui, f"{id}:list", area, options, index, titles)
            if picked is not None:
                ui.state[choice] = picked
            outside = LEFT in ui.frame.pressed and not ui.hovered(area)
            if picked is not None or outside or ui.frame.shortcut("escape"):
                ui.state[opened] = False

        ui.popup(draw)
    return ui.state.pop(choice, None)


# ----- Scrolling ----- #
@contextmanager
def scroll_area(ui: Ui, id: str, rect: Rect, content_height: float) -> Iterator[Rect]:
    """
    A window onto a content that may be taller; yields the rect of the content, moved up by what
    is scrolled. Nothing outside rect is drawn nor clickable.
    """
    key = f"{id}:scroll"
    limit = max(0.0, content_height - rect.h)
    offset = float(ui.state.get(key, 0.0))
    if ui.hovered(rect) and ui.frame.scroll:
        offset -= ui.frame.scroll * WHEEL
    bar = cut_right(rect, SCROLLBAR)[0]
    if limit:
        thumb = max(24.0, rect.h * rect.h / content_height)
        if ui.interact(f"{id}:bar", bar)[1]:
            offset = (ui.frame.mouse[1] - rect.y - thumb / 2) / (rect.h - thumb) * limit
    offset = ui.state[key] = max(0.0, min(limit, offset))
    with ui.clip(id, rect):
        ui.gfx.draw_rect(tuple(rect), theme.PANEL)
        yield Rect(rect.x, rect.y - round(offset), rect.w - (SCROLLBAR if limit else 0),
                   content_height)
    if limit:
        y = rect.y + offset / limit * (rect.h - thumb)
        ui.gfx.draw_rect(tuple(bar), theme.PANEL_DARK)
        ui.gfx.draw_rect((bar.x + 2, y, bar.w - 4, thumb), theme.BORDER)


def list_box(ui: Ui, id: str, rect: Rect, rows: Sequence[str], selected: int | None,
             titles: Collection[int] = ()) -> int | None:
    """A list of lines; returns the index of the one clicked. titles: lines that cannot be."""
    result = None
    with scroll_area(ui, id, rect, len(rows) * theme.ROW) as content:
        first = max(0, (rect.y - content.y) // theme.ROW)
        for i in range(first, min(len(rows), first + rect.h // theme.ROW + 2)):
            row = Rect(content.x, content.y + i * theme.ROW, content.w, theme.ROW)
            hovered, _, clicked = ui.interact(f"{id}:{i}", row)
            if i in titles:
                ui.label(Rect(row.x + 8, row.y, row.w - 16, row.h), rows[i], color=theme.ACCENT)
                continue
            if hovered or i == selected:
                ui.gfx.draw_rect(tuple(row), theme.HOVERED if hovered else theme.SELECTED)
            ui.label(Rect(row.x + 8, row.y, row.w - 16, row.h), rows[i])
            if clicked:
                result = i
    return result


# ----- Drag and drop ----- #
def drag_source(ui: Ui, id: str, rect: Rect, payload: object, label: str) -> None:
    """Dragging from rect carries payload, shown as label beside the mouse."""
    held = ui.interact(id, rect)[1]
    moved = hypot(ui.frame.mouse[0] - ui.press_at[0], ui.frame.mouse[1] - ui.press_at[1])
    if held and ui.drag is None and moved > DRAG_DISTANCE:
        ui.start_drag(payload, label)


def drop_target(ui: Ui, rect: Rect) -> object | None:
    """What was dropped on rect during this frame, or None."""
    if ui.drag is not None and LEFT in ui.frame.released and ui.hovered(rect):
        return ui.drag
    return None
