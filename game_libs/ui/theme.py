# -*- coding: utf-8 -*-

"""
game_libs.ui.theme
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Colours, sizes and fonts of the interface.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from functools import cache
from os.path import exists, join

# import game_libs
from .. import config
from ..assets_cache import AssetsCache

# ----- Colours ----- #
PANEL = (34, 28, 44)
PANEL_DARK = (24, 19, 32)
BORDER = (74, 62, 94)
BUTTON = (58, 47, 76)
HOVERED = (80, 66, 104)
HELD = (46, 37, 60)
SELECTED = (92, 62, 142)
ACCENT = (155, 255, 55)
TEXT = (236, 232, 242)
DIM = (150, 140, 166)
IMAGE = (190, 182, 206)       # behind the images of buttons
WARNING = (255, 200, 80)
ERROR = (255, 120, 110)
SHADE = (0, 0, 0, 150)

# ----- Sizes ----- #
TEXT_SIZE: int = 18
ICON_SIZE: int = 22
ROW: int = 30           # height of buttons and fields
GAP: int = 8

# ----- Fonts ----- #
# the game font has neither "oe" nor icons; both of these come with Windows
TEXT_FONT: str = "C:/Windows/Fonts/segoeui.ttf"
ICON_FONT: str = "C:/Windows/Fonts/seguisym.ttf"
FALLBACK_FONT: str = join(config.FONT_FOLDER, "Pixel Game.otf")


@cache
def _available(path: str) -> str:
    """This font, or the one of the game when Windows does not have it."""
    return path if exists(path) else FALLBACK_FONT


def _font(path: str, size: int):
    return AssetsCache.load_font(_available(path), size)


def text_font():
    """Font of the texts."""
    return _font(TEXT_FONT, TEXT_SIZE)


def icon_font():
    """Font of the icons."""
    return _font(ICON_FONT, ICON_SIZE)
