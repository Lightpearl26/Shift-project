# -*- coding: utf-8 -*-

"""
game_libs.rendering.device_view
___________________________________________________________________________________________________
Description:
    What the mechanisms show besides their image: a door going into its ceiling, what is left of a
    countdown, and what the hero has.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING

# import game_libs
from ..assets_registry import AssetsRegistry

if TYPE_CHECKING:
    from ..geometry import Rect
    from ..level.level import Level
    from ..level.sprite import SpriteSheet
    from .gfx import Gfx

TIP: int = 24               # px at the bottom of the image of a door, seen once however high it is
ITEM: int = 32              # px of the image of something the hero has
MARGIN: int = 40            # px between them and the corner of the screen
BAR: tuple[int, int] = (40, 6)
AMBER = (255, 184, 77)
FILL = (0, 0, 0, 170)


def draw_door(gfx: Gfx, sprite: SpriteSheet, frame: tuple[int, int, int, int], rect: Rect) -> None:
    """The bottom of a door: the rest is in the ceiling. Its image goes on upwards when it is higher."""
    x, y, width, height = frame
    left, low, body = rect.x + (rect.w - width) // 2, rect.bottom, height - TIP
    size, start = min(TIP, rect.h), y + body
    while size > 0:
        low -= size
        gfx.draw_image(sprite.image, left, low, src=(x, start, width, size))
        size = min(body, low - rect.top)
        start = y + body - size


def draw_time(gfx: Gfx, left: float, whole: float, rect: Rect) -> None:
    """What is left of a countdown, above the entity."""
    if left <= 0 or whole <= 0:
        return
    x, y = rect.centerx - BAR[0] // 2, rect.top - 5
    gfx.draw_rect((x - 2, y - 2, BAR[0] + 4, BAR[1] + 4), FILL)
    gfx.draw_rect((x, y, max(1, round(BAR[0] * min(1.0, left / whole))), BAR[1]), AMBER)


def draw_items(gfx: Gfx, level: Level) -> None:
    """What the hero has, inside gfx.ui(), in the top right corner."""
    if not level.items:
        return
    x = gfx.size[0] - MARGIN - len(level.items) * (ITEM + 8)
    gfx.draw_rect((x - 8, MARGIN - 8, len(level.items) * (ITEM + 8) + 8, ITEM + 16), FILL)
    for name, look in level.items:
        sheet = AssetsRegistry.load_spritesheet(name)
        width, height = sheet.frame_width, sheet.frame_height
        scale = min(1.0, ITEM / max(width, height))
        gfx.draw_image(sheet.image, x, MARGIN, size=(round(width * scale), round(height * scale)),
                       src=(0, height * sheet.row_of(look), width, height))
        x += ITEM + 8
