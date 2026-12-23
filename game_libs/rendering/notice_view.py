# -*- coding: utf-8 -*-

"""
game_libs.rendering.notice_view
___________________________________________________________________________________________________
Description:
    What is said over the whole game while it waits for the other player.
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
from .menu_view import WHITE, draw_panel

if TYPE_CHECKING:
    from .gfx import Gfx

DIM = (0, 0, 0, 120)
FONT_SIZE, HEIGHT, MARGIN = 40, 120, 60     # px


def draw_notice(gfx: Gfx, text: str) -> None:
    """Darken the game and say why it waits, inside gfx.ui()."""
    font = AssetsCache.load_font(join(config.FONT_FOLDER, "Pixel Game.otf"), FONT_SIZE)
    x, y, width = gfx.size[0] // 2, gfx.size[1] // 2, round(font.measure(text)[0]) + 2 * MARGIN
    gfx.draw_rect((0, 0, *gfx.size), DIM)
    draw_panel(gfx, (x - width // 2, y - HEIGHT // 2, width, HEIGHT))
    gfx.draw_text(font, text, x, y, WHITE, center=True)
