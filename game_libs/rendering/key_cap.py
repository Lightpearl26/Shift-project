# -*- coding: utf-8 -*-

"""
game_libs.rendering.key_cap
___________________________________________________________________________________________________
Description:
    A key to press, drawn as a small framed sign.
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

if TYPE_CHECKING:
    from .gfx import Gfx

SIDE: int = 40              # height of the sign, and its smallest width
FONT_SIZE: int = 32
FILL = (18, 20, 30, 225)
LINE = (235, 235, 245, 255)


def key_width(label: str) -> int:
    """Width of the sign of a key."""
    font = AssetsCache.load_font(join(config.FONT_FOLDER, "Pixel Game.otf"), FONT_SIZE)
    return max(SIDE, round(font.measure(label)[0]) + 20)


def draw_key(gfx: Gfx, label: str, left: int, top: int, line: tuple[int, int, int, int] = LINE,
             filled: bool = False) -> None:
    """Draw the sign of a key, inside gfx.ui(); filled: the one that is chosen."""
    font, width = AssetsCache.load_font(join(config.FONT_FOLDER, "Pixel Game.otf"), FONT_SIZE), key_width(label)
    gfx.draw_rect((left, top, width, SIDE), line if filled else FILL)
    gfx.draw_rect((left, top, width, SIDE), line, thickness=2)
    gfx.draw_text(font, label, left + width // 2, top + SIDE / 2, FILL if filled else line, center=True)
