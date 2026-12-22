# -*- coding: utf-8 -*-

"""
game_libs.rendering.name_tag
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Name of the character the player has just taken, at the top of the screen.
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

FONT_SIZE: int = 32
TOP: int = 24               # px above it
WHITE = (255, 255, 255)
FILL = (0, 0, 0, 180)


def draw_name(gfx: Gfx, name: str) -> None:
    """Draw a name, inside gfx.ui()."""
    font = AssetsCache.load_font(join(config.FONT_FOLDER, "Pixel Game.otf"), FONT_SIZE)
    width, height = map(round, font.measure(name))
    middle = gfx.size[0] // 2
    gfx.draw_rect((middle - width // 2 - 16, TOP, width + 32, height + 16), FILL)
    gfx.draw_text(font, name, middle, TOP + 8 + height // 2, WHITE, center=True)
