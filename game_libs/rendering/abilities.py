# -*- coding: utf-8 -*-

"""
game_libs.rendering.abilities
___________________________________________________________________________________________________
Description:
    What is seen of the abilities: the wave of the impulse, which stops where it stops acting, and
    an icon for each one in a corner, filled as it recharges, with the key that starts it.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from contextlib import nullcontext
from os.path import join
from typing import TYPE_CHECKING, Callable, ContextManager

# import game_libs
from .. import config
from ..assets_cache import AssetsCache
from .key_cap import LINE, SIDE, draw_key, key_width

if TYPE_CHECKING:
    from ..level.level import Level
    from .gfx import Gfx

LIGHT = (90, 225, 205)
FILL = (0, 0, 0, 170)
EDGE = (70, 80, 90)
FAINT = (235, 235, 245, 90)
SIZE: int = 48              # px of an image
WIDTH: float = 46.0         # px of the wave
BEND: float = 22.0          # px it moves what is behind it, at most
MARGIN: int = 56            # px between the corner and the middle of the first icon
# ability -> its image, the seconds it recharges, the action that starts it
ICONS: dict[str, tuple[str, float, str]] = {"pulse": ("icone_impulsion.png", config.PULSE_RECHARGE, "PULSE")}


def _wave(level: Level, ahead: float) -> tuple[float, float]:
    """The radius of the last impulse, soon at its full size, and what is left of it, from 1 to 0."""
    way = min(1.0, (level.ring[2] + ahead) / config.PULSE_RING)
    return config.PULSE_REACH * (1 - (1 - way) ** 3), 1 - way


def through_wave(gfx: Gfx, level: Level, ahead: float) -> ContextManager:
    """What is drawn inside, under gfx.world(), is bent by the last impulse. ahead: seconds since the last tick."""
    if level.ring is None:
        return nullcontext()
    radius, left = _wave(level, ahead)
    return gfx.shockwave(*level.ring[:2], max(0.0, radius - WIDTH / 2), WIDTH, BEND * left, left)


def draw_ring(gfx: Gfx, level: Level, ahead: float) -> None:
    """The edge of the last impulse, inside gfx.world()."""
    if level.ring is None:
        return
    radius, left = _wave(level, ahead)
    gfx.draw_circle(level.ring[:2], radius, (*LIGHT, round(255 * left)), 3)


def draw_icons(gfx: Gfx, level: Level, ahead: float, label_of: Callable[[str], str]) -> None:
    """The abilities of who is directed on this screen, inside gfx.ui(). label_of: the key of an action."""
    if level.watched is None:
        return                                          # Kael has none yet
    x, y = MARGIN, gfx.size[1] - MARGIN
    for name, (file, length, action) in ICONS.items():
        image = AssetsCache.load_image(join(config.SPRITES_FOLDER, file))
        left = max(0.0, level.recharge.get(name, 0.0) - ahead)
        full = round(SIZE * (1 - min(1.0, left / length)))
        ready = left <= 0 and level.stunned <= 0
        if ready:
            gfx.draw_circle((x, y), SIZE // 2 + 11, (*LIGHT, 70))
        gfx.draw_circle((x, y), SIZE // 2 + 6, FILL)
        gfx.draw_circle((x, y), SIZE // 2 + 6, LIGHT if ready else EDGE, 3)
        corner = x - SIZE // 2, y - SIZE // 2
        gfx.draw_image(image, *corner, alpha=0.2)
        if full:
            gfx.draw_image(image, corner[0], corner[1] + SIZE - full, src=(0, SIZE - full, SIZE, full),
                           alpha=1.0 if ready else 0.6)
        label = label_of(action)
        draw_key(gfx, label, x + SIZE // 2 + 18, y - SIDE // 2, LINE if ready else FAINT)
        x += SIZE + 42 + key_width(label)
