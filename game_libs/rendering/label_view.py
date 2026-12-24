# -*- coding: utf-8 -*-

"""
game_libs.rendering.label_view
___________________________________________________________________________________________________
Description:
    The text that an entity writes above itself (show_text, in a script).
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
from ..geometry import Rect
from ..header import ComponentTypes as C
from .entity_renderer import EntityRenderer

if TYPE_CHECKING:
    from ..level.level import Level
    from .gfx import Gfx

FONT_SIZE: int = 32
ABOVE: int = 72             # px between the entity and the frame: the sign of Action fits below
PAD: tuple[int, int] = (10, 5)
WHITE = (255, 255, 255)
FILL = (0, 0, 0, 150)


def label_place(text: str, x: float, y: float, width: float, level: Level) -> Rect:
    """The frame of a text above an entity whose top-left corner is at (x, y): not across a side of the map."""
    font = AssetsCache.load_font(join(config.FONT_FOLDER, "Pixel Game.otf"), FONT_SIZE)
    wide, high = (round(size) + 2 * pad for size, pad in zip(font.measure(text), PAD))
    most = level.tilemap.width * level.tilemap.tileset.tile_size - wide
    return Rect(max(0, min(round(x + width / 2 - wide / 2), most)), round(y) - ABOVE - high, wide, high)


def draw_labels(gfx: Gfx, level: Level, alpha: float) -> None:
    """Draw them all, inside gfx.world(), over the light: they can be read in the dark."""
    font = AssetsCache.load_font(join(config.FONT_FOLDER, "Pixel Game.otf"), FONT_SIZE)
    for eid, text in level.engine.labels.items():
        hitbox = level.engine.get_component(eid, C.HITBOX)
        if hitbox is None or eid in level.engine.absent:
            continue
        frame = label_place(text, *EntityRenderer.place(eid, hitbox, alpha), hitbox.size[0], level)
        gfx.draw_rect(tuple(frame), FILL)
        gfx.draw_text(font, text, frame.x + PAD[0], frame.y + PAD[1], WHITE)
