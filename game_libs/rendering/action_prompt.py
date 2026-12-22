# -*- coding: utf-8 -*-

"""
game_libs.rendering.action_prompt
___________________________________________________________________________________________________
Description:
    The sign above the entity that answers the Action key: a bubble holding the key to press.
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
from ..header import ComponentTypes as C
from .entity_renderer import EntityRenderer
from .key_cap import LINE, SIDE, draw_key, key_width
from .level_renderer import LevelRenderer

if TYPE_CHECKING:
    from ..level.level import Level
    from .gfx import Gfx

GAP: int = 14               # between the entity and the point of the bubble
MARGIN: int = 8             # between the bubble and the edges of the screen
POINT: int = 8              # height of the point below it


def prompt_place(size: tuple[int, int], level: Level, eid: int, alpha: float) -> tuple[float, float]:
    """Where the point of the bubble is on a screen of this size, alpha being the progress towards the next tick."""
    rect = level.engine.get_component(eid, C.HITBOX).rect
    x, y = rect.topleft
    last_x, last_y = EntityRenderer._last_pos.get(eid, (x, y))
    x, y = last_x + (x - last_x) * alpha + rect.width / 2, last_y + (y - last_y) * alpha
    center, scale = LevelRenderer.shown
    x, y = (x - center.x) * scale + size[0] / 2, (y - center.y) * scale + size[1] / 2 - GAP
    side = SIDE / 2 + MARGIN
    return max(side, min(x, size[0] - side)), max(SIDE + POINT + MARGIN, min(y, size[1] - MARGIN))


def draw_prompt(gfx: Gfx, level: Level, eid: int, alpha: float, label: str) -> None:
    """Draw the sign, inside gfx.ui(), once the level is drawn."""
    x, y = map(round, prompt_place(gfx.size, level, eid, alpha))
    draw_key(gfx, label, x - key_width(label) // 2, y - POINT - SIDE)
    for row in range(0, POINT, 2):                      # a small step at a time, as pixel art
        gfx.draw_rect((x - POINT + row, y - POINT + row, 2 * (POINT - row), 2), LINE)
