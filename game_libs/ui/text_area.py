# -*- coding: utf-8 -*-

"""
game_libs.ui.text_area
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Text typed on several lines.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from functools import lru_cache

# import game_libs
from ..geometry import Rect
from . import theme
from .core import Ui
from .input import LEFT
from .layout import pad
from .widgets import Edit, type_in

MARGIN: int = 6


def text_height(text: str, width: float) -> float:
    """Height of an area showing a whole text."""
    return len(_rows(text, int(width) - 2 * MARGIN)) * theme.text_font().line_height + 2 * MARGIN


def text_area(ui: Ui, id: str, rect: Rect, value: str) -> str | None:
    """
    Several lines of text. Returns the new value once the area is left (Tab, Ctrl+Enter or a click
    elsewhere), None the rest of the time. Escape gives the old value back.
    """
    key, inner, frame = f"{id}:edit", pad(rect, MARGIN), ui.frame
    edit: Edit | None = ui.state.get(key)
    pressed, result = ui.hovered(rect) and LEFT in frame.pressed, None
    if edit is not None and ui.focus != id and not pressed:
        ui.state.pop(key)                       # left: what was typed is kept
        if edit.text != value:
            result = edit.text
        edit = None

    take = ui.focus_next and ui.listening
    if pressed or take:
        ui.focus, ui.focus_next = id, False
        if edit is None:
            edit = ui.state[key] = Edit(value, len(value), len(value))
        if pressed:
            row = int((frame.mouse[1] - inner.y + edit.offset) // theme.text_font().line_height)
            edit.move(_caret_at(edit.text, inner.w, row, frame.mouse[0] - inner.x), False)
    if edit is not None:
        ui.keep_focus()
        if not take:
            if frame.shortcut("enter"):
                edit.replace("\n")
            type_in(ui, edit, _moves(edit, inner.w), lines=True)
        tab = frame.shortcut("tab") and not take
        if frame.shortcut("ctrl+enter") or tab:
            result = edit.text if edit.text != value else result
            ui.focus_next = tab
        if frame.shortcut("ctrl+enter") or frame.shortcut("escape") or tab:
            ui.state.pop(key)
            ui.focus = edit = None

    ui.gfx.draw_rect(tuple(rect), theme.PANEL_DARK)
    ui.gfx.draw_rect(tuple(rect), theme.ACCENT if edit else theme.BORDER, thickness=1)
    _draw(ui, id, inner, value if edit is None else edit.text, edit)
    ui.tooltip(id, rect, "")
    return result


# ----- Lines ----- #
@lru_cache(maxsize=256)
def _rows(text: str, width: int) -> tuple[tuple[int, int], ...]:
    """(start, end) of each line shown, long ones being cut between two words."""
    font, rows, start = theme.text_font(), [], 0
    for line in text.split("\n"):
        end = start + len(line)
        while start < end and font.measure(text[start:end])[0] > width:
            low, high = start + 1, end          # longest beginning that fits
            while low < high:
                middle = (low + high + 1) // 2
                low, high = (middle, high) if font.measure(text[start:middle])[0] <= width else (low, middle - 1)
            space = text.rfind(" ", start, low + 1)
            cut = space + 1 if space > start else low
            rows.append((start, cut))
            start = cut
        rows.append((start, end))
        start = end + 1
    return tuple(rows)


def _row_of(rows: tuple[tuple[int, int], ...], caret: int) -> int:
    return max(i for i, (start, _) in enumerate(rows) if start <= caret)


def _caret_at(text: str, width: int, row: int, x: float) -> int:
    """Caret position of a line closest to x."""
    rows, font = _rows(text, width), theme.text_font()
    start, end = rows[max(0, min(row, len(rows) - 1))]
    if end > start and end < len(text) and text[end] != "\n":
        end -= 1                                # the end of a cut line is the start of the next one
    return min(range(start, end + 1), key=lambda i: abs(font.measure(text[start:i])[0] - x))


def _moves(edit: Edit, width: int) -> dict[str, int]:
    """Where the keys lead that depend on the lines."""
    rows = _rows(edit.text, width)
    row = _row_of(rows, edit.caret)
    x = theme.text_font().measure(edit.text[rows[row][0]:edit.caret])[0]
    last = _caret_at(edit.text, width, row, float("inf")) if row < len(rows) - 1 else rows[row][1]
    return {"home": rows[row][0], "end": last, "ctrl+home": 0, "ctrl+end": len(edit.text),
            "up": _caret_at(edit.text, width, row - 1, x) if row else 0,
            "down": _caret_at(edit.text, width, row + 1, x) if row < len(rows) - 1 else len(edit.text)}


def _draw(ui: Ui, id: str, inner: Rect, text: str, edit: Edit | None) -> None:
    font, rows = theme.text_font(), _rows(text, inner.w)
    height, offset = font.line_height, 0.0
    if edit is not None:
        top = _row_of(rows, edit.caret) * height
        offset = edit.offset = max(top + height - inner.h, min(edit.offset, top), 0)
    with ui.clip(id, inner):
        ui.gfx.draw_rect(tuple(inner), theme.PANEL_DARK)
        for i, (start, end) in enumerate(rows):
            y = inner.y + i * height - offset
            if y + height < inner.y or y > inner.bottom:
                continue
            if edit is not None:
                low, high = (max(start, min(end, n)) for n in edit.selection)
                if high > low:
                    left, right = (font.measure(text[start:n])[0] for n in (low, high))
                    ui.gfx.draw_rect((inner.x + left, y, right - left, height), theme.SELECTED)
            ui.gfx.draw_text(font, text[start:end], inner.x, round(y), theme.TEXT)
        if edit is not None:
            row = _row_of(rows, edit.caret)
            x = font.measure(text[rows[row][0]:edit.caret])[0]
            ui.gfx.draw_rect((round(inner.x + x), inner.y + row * height - offset, 1, height), theme.ACCENT)
