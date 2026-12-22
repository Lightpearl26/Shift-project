# -*- coding: utf-8 -*-

"""
game_libs.rendering.menu_view
___________________________________________________________________________________________________
Description:
    What all the menus share: their colours, the prison behind them, their entries and the keys
    written at the bottom.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from os.path import join
from typing import TYPE_CHECKING

# import game_libs
from .. import config
from ..assets_cache import AssetsCache
from .key_cap import draw_key, key_width

if TYPE_CHECKING:
    from .gfx import Gfx

WHITE, FAINT, DISABLED = (235, 235, 245), (150, 156, 180), (90, 95, 120)
VIOLET, AMBER, TEAL = (186, 168, 255), (255, 178, 84), (98, 232, 200)       # the menus, Kael, Sora
STONE, EDGE, BAND, INK = (18, 20, 30, 240), (58, 62, 84, 255), (44, 48, 68, 255), (18, 20, 30)
HINTS_TOP: int = 985
GROUND: int = 794                   # of the prison behind the menus


def _sprite(name: str):
    return AssetsCache.load_image(join(config.SPRITES_FOLDER, name))


def draw_backdrop(gfx: Gfx) -> None:
    """The prison, in the dark."""
    gfx.draw_image(_sprite("fond_options.png"), 0, 0, size=gfx.size)


def draw_panel(gfx: Gfx, rect: tuple[int, int, int, int]) -> None:
    """What makes a text easy to read over the prison."""
    gfx.draw_rect(rect, STONE)
    gfx.draw_rect(rect, EDGE, thickness=2)


def draw_pair(gfx: Gfx, left: int, side: int) -> None:
    """Kael and Sora, large; side: of one picture."""
    gfx.draw_image(_sprite("heros.png"), left, GROUND - side, size=(side, side), src=(0, 0, 48, 48))
    gfx.draw_image(_sprite("acolyte.png"), left + side * 3 // 4, GROUND - side * 7 // 5, size=(side * 3 // 4, side * 3 // 4),
                   src=(0, 0, 48, 48))


def draw_entry(gfx: Gfx, font, rect: tuple[int, int, int, int], text: str, on: bool, color: tuple[int, int, int] = VIOLET,
               enabled: bool = True, center: bool = False) -> None:
    """An entry of a menu; on: the chosen one."""
    left, top, width, height = rect
    gfx.draw_rect(rect, STONE if not on else (*color, 255) if enabled else BAND)
    gfx.draw_rect(rect, EDGE, thickness=2)
    light = DISABLED if not enabled else INK if on else WHITE
    if center:
        gfx.draw_text(font, text, left + width // 2, top + height // 2, light, center=True)
    else:
        gfx.draw_text(font, text, left + 30, top + (height - gfx.measure_text(font, text)[1]) / 2, light)


def draw_hints(gfx: Gfx, font, hints: list[tuple[list[str], str]]) -> None:
    """What to press, at the bottom: the names of the keys, then what they do."""
    left = 90
    for labels, text in hints:
        for label in labels:
            draw_key(gfx, label, left, HINTS_TOP, (*FAINT, 255))
            left += key_width(label) + 8
        left += 40 + round(gfx.draw_text(font, text, left + 4, HINTS_TOP + 9, FAINT)[0])
