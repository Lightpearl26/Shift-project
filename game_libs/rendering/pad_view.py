# -*- coding: utf-8 -*-

"""
game_libs.rendering.pad_view
___________________________________________________________________________________________________
Description:
    A gamepad whose buttons are linked to what they do, and the way to move from one to another.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from os.path import join
from typing import TYPE_CHECKING, NamedTuple, Optional

# import game_libs
from .. import config
from ..assets_cache import AssetsCache

if TYPE_CHECKING:
    from .gfx import Gfx

CENTRE: tuple[int, int] = (1145, 600)
EDGES: tuple[int, int] = (490, 1800)        # of the labels
HEIGHT: int = 44                            # of a label
FILL, INK = (30, 33, 48, 255), (18, 20, 30)
USED, FREE = (235, 235, 245), (90, 95, 120)
VEIL = (44, 48, 68, 205)                    # over a button that does nothing
SHOWN: int = 2                              # actions written in a label
Entry = tuple[str, str]                     # a button, and one of its actions


class Place(NamedTuple):
    """A button from the centre of the gamepad, its size, the column of its label and how high it is."""
    x: int
    y: int
    radius: int
    column: int             # 0: left, 1 and 2: above, 3: right
    height: int


BUTTONS: dict[str, Place] = {
    "LEFT_BUMPER": Place(-200, -212, 80, 0, -234), "LEFT_THUMB": Place(-200, -58, 36, 0, -150),
    "DPAD_UP": Place(-105, 28, 10, 0, -70), "DPAD_LEFT": Place(-143, 66, 10, 0, 15),
    "DPAD_DOWN": Place(-105, 104, 10, 0, 100), "DPAD_RIGHT": Place(-67, 66, 10, 0, 190),
    "BACK": Place(-48, -58, 10, 1, -290), "START": Place(48, -58, 10, 2, -290),
    "RIGHT_BUMPER": Place(200, -212, 80, 3, -234), "Y": Place(200, -108, 24, 3, -155),
    "B": Place(250, -58, 24, 3, -70), "A": Place(200, -8, 24, 3, 15), "X": Place(150, -58, 24, 3, 165),
    "RIGHT_THUMB": Place(75, 66, 36, 3, 225)}
DOWNWARD: tuple[str, ...] = ("DPAD_RIGHT", "X", "RIGHT_THUMB")      # their link goes down first
WRITTEN: dict[str, str] = {"LEFT_BUMPER": "LB", "RIGHT_BUMPER": "RB", "A": "A", "B": "B", "X": "X", "Y": "Y"}
HIDDEN = Place(0, 0, 0, 3, 300)             # a button that is not drawn


def entries(bindings: dict[str, list[str]], actions: list[str]) -> list[Entry]:
    """Everything the gamepad does, column by column, from top to bottom."""
    found = [(button, action) for action in actions for button in bindings[action]]
    return sorted(found, key=lambda entry: (place(entry[0]).column, place(entry[0]).height, actions.index(entry[1])))


def place(button: str) -> Place:
    """Where a button is."""
    return BUTTONS.get(button, HIDDEN)


def step(found: list[Entry], current: Entry, right: int, down: int) -> Optional[Entry]:
    """The entry beside another one, or None at the edge."""
    here = place(current[0])
    if down:
        column = [entry for entry in found if place(entry[0]).column == here.column]
        index = column.index(current) + down
        return column[index] if 0 <= index < len(column) else None
    columns = [place(entry[0]).column for entry in found if (place(entry[0]).column - here.column) * right > 0]
    if not columns:
        return None
    column = min(columns, key=lambda one: abs(one - here.column))
    return min((entry for entry in found if place(entry[0]).column == column),
               key=lambda entry: abs(place(entry[0]).height - here.height))


def link(button: str, width: int) -> tuple[list[tuple[int, int]], tuple[int, int]]:
    """The line from a button to its label, and where the label is."""
    (cx, cy), one = CENTRE, BUTTONS[button]
    x, y, top = cx + one.x, cy + one.y, cy + one.height
    middle = top + HEIGHT // 2
    if one.column in (1, 2):
        centre = cx + (110 if one.column == 2 else -110)
        turn = top + HEIGHT + 30
        return [(x, y - one.radius), (x, turn), (centre, turn), (centre, top + HEIGHT)], (centre - width // 2, top)
    side = -1 if one.column == 0 else 1
    left = EDGES[0] if side < 0 else EDGES[1] - width
    end = left + width if side < 0 else left
    if button in DOWNWARD:
        return [(x, y + one.radius), (x, middle), (end, middle)], (left, top)
    turn = cx + side * 390
    return [(x + side * one.radius, y), (turn, y), (turn, middle), (end, middle)], (left, top)


def draw_pad(gfx: Gfx, found: list[Entry], names: dict[str, str], chosen: Optional[Entry],
             light: tuple[int, int, int], font) -> None:
    """Draw the gamepad and what each button does; names: how the actions are called."""
    image = AssetsCache.load_image(join(config.SPRITES_FOLDER, "manette.png"))
    gfx.draw_image(image, CENTRE[0] - image.width // 2, CENTRE[1] - image.height // 2)
    order = sorted(BUTTONS, key=lambda button: chosen is not None and button == chosen[0])      # the chosen one above
    for button in order:
        one = BUTTONS[button]
        actions = [action for name, action in found if name == button]
        on = chosen is not None and chosen[0] == button
        same = chosen is not None and chosen[1] in actions
        color = light if same else USED if actions else FREE
        if on:                                      # what is chosen is always written
            actions.sort(key=lambda action: action != chosen[1])
        text = ", ".join(names[action] for action in actions[:SHOWN]) or "Libre"
        if len(actions) > SHOWN:
            text += f" +{len(actions) - SHOWN}"
        width = max(150, round(font.measure(text)[0]) + 32)
        points, (left, top) = link(button, width)
        if not actions and one.radius in (24, 36):
            gfx.draw_circle((CENTRE[0] + one.x, CENTRE[1] + one.y), one.radius, VEIL)
        if on and one.radius < 80:
            gfx.draw_circle((CENTRE[0] + one.x, CENTRE[1] + one.y), one.radius + 6, light, thickness=4)
        if button in WRITTEN:
            gfx.draw_text(font, WRITTEN[button], CENTRE[0] + one.x, CENTRE[1] + one.y, color if one.radius == 80 else INK,
                          center=True)
        for start, end in zip(points, points[1:]):
            gfx.draw_line(start, end, color, 4 if on else 2)
        gfx.draw_rect((left, top, width, HEIGHT), (*light, 255) if on else FILL)
        gfx.draw_rect((left, top, width, HEIGHT), color, thickness=2)
        gfx.draw_text(font, text, left + width // 2, top + HEIGHT // 2, INK if on else color, center=True)
