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

# import external modules
import numpy as np

# import game_libs
from .. import config
from ..assets_cache import AssetsCache
from .key_cap import draw_key, key_width
from .menu_motion import Look

if TYPE_CHECKING:
    from .gfx import Gfx

WHITE, FAINT, DISABLED = (235, 235, 245), (150, 156, 180), (90, 95, 120)
VIOLET, AMBER, TEAL = (186, 168, 255), (255, 178, 84), (98, 232, 200)       # the menus, Kael, Sora
STONE, EDGE, BAND, INK = (18, 20, 30, 240), (58, 62, 84, 255), (44, 48, 68, 255), (18, 20, 30)
HINTS_TOP: int = 985
SLIDE, GROW, HALO = 22, 4, 4        # px of the chosen entry: to the right, on all sides, and rings of light around
SPARKS: int = 12
DUST: int = 70
_RNG = np.random.default_rng(4)
_DUST_PLACE, _DUST_SPEED = _RNG.random((DUST, 2)), _RNG.uniform((-14, -22), (14, -5), (DUST, 2))    # px / s
_DUST_BEAT, _DUST_LIGHT = _RNG.uniform(0.4, 1.4, DUST), _RNG.uniform(0.15, 0.5, DUST)


def sprite(name: str):
    """A picture of the folder of the sprites."""
    return AssetsCache.load_image(join(config.SPRITES_FOLDER, name))


def draw_backdrop(gfx: Gfx, time: float = 0.0) -> None:
    """The prison, in the dark, and the dust in it."""
    gfx.draw_image(sprite("fond_options.png"), 0, 0, size=gfx.size)
    draw_dust(gfx, time)


def draw_dust(gfx: Gfx, time: float) -> None:
    """Specks of light that go up slowly."""
    places = (_DUST_PLACE * gfx.size + _DUST_SPEED * time) % gfx.size
    lights = _DUST_LIGHT * (0.6 + 0.4 * np.sin(time * _DUST_BEAT * 2 + _DUST_PLACE[:, 0] * 20))
    colors = [gfx.pack_color((*(TEAL if i % 3 else VIOLET), 255 * light)) for i, light in enumerate(lights)]
    gfx.draw_rects(places.astype(np.float32), 4, np.array(colors, np.uint32))


def draw_panel(gfx: Gfx, rect: tuple[int, int, int, int]) -> None:
    """What makes a text easy to read over the prison."""
    gfx.draw_rect(rect, STONE)
    gfx.draw_rect(rect, EDGE, thickness=2)


def draw_title(gfx: Gfx, font, text: str, x: float, y: float, shown: float = 1.0, center: bool = False) -> None:
    """The name of a menu, over its shadow; shown: from 0 to 1."""
    gfx.draw_text(font, text, x + 4, y + 5, (10, 10, 24, 220 * shown), center=center)
    gfx.draw_text(font, text, x, y, (*WHITE, 255 * shown), center=center)


def _between(a: tuple[int, ...], b: tuple[int, ...], part: float) -> tuple[float, ...]:
    return tuple(u + (v - u) * part for u, v in zip(a[:3], b))


def draw_entry(gfx: Gfx, font, rect: tuple[int, int, int, int], text: str, on: bool, color: tuple[int, int, int] = VIOLET,
               enabled: bool = True, center: bool = False, look: Look | None = None) -> tuple[float, float, float, float]:
    """An entry of a menu; on: the chosen one; look: how it moves. Returns where it has been drawn."""
    look = look or Look(focus=float(on))
    focus, shown, wave = look.focus, look.shown, (look.breath + 1) / 2
    grow = wave * (1 + focus * 2) + (GROW * focus if center else 0)
    left = rect[0] + look.shift + (0 if center else SLIDE * focus - 70 * (1 - shown))
    top = rect[1] + (30 * (1 - shown) if center else 0)
    place = left - grow, top - grow, rect[2] + 2 * grow, rect[3] + 2 * grow
    main = color if enabled else BAND[:3]
    if enabled and focus > 0.02:
        for i in range(1, HALO + 1):
            out = i * 3
            gfx.draw_rect((place[0] - out, place[1] - out, place[2] + 2 * out, place[3] + 2 * out),
                          (*color, (120 - 24 * i) * focus * shown * (0.45 + 0.55 * wave)), thickness=3)
        _draw_sparks(gfx, place, color, focus * shown, look.time)
    gfx.draw_rect(place, (*STONE[:3], STONE[3] * shown))
    gfx.draw_rect((place[0], place[1], place[2] * focus, place[3]), (*main, 255 * shown))
    if look.flash:
        gfx.draw_rect(place, (255, 255, 255, 200 * look.flash * shown))
    edge = _between(EDGE, main, max(focus, 0.35 * wave if enabled else 0))
    gfx.draw_rect(place, (*edge, 255 * shown), thickness=2)
    light = (*(_between(WHITE, INK, focus) if enabled else DISABLED), 255 * shown)
    if center:
        gfx.draw_text(font, text, left + rect[2] / 2, top + rect[3] / 2, light, center=True)
    else:
        gfx.draw_text(font, text, left + 30, top + (rect[3] - gfx.measure_text(font, text)[1]) / 2, light)
    return place


def _draw_sparks(gfx: Gfx, place: tuple[float, float, float, float], color: tuple[int, int, int], light: float,
                 time: float) -> None:
    """What rises from the chosen entry."""
    for i in range(SPARKS):
        life, turn = (time * 0.7 + i * 0.381) % 1, int(time * 0.7 + i * 0.381)
        x = place[0] + (i * 0.618 + turn * 0.27) % 1 * place[2]
        gfx.draw_rect((x, place[1] - 6 - 34 * life, 4, 4), (*color, 230 * light * (1 - life)))


def draw_hints(gfx: Gfx, font, hints: list[tuple[list[str], str]]) -> None:
    """What to press, at the bottom: the names of the keys, then what they do."""
    left = 90
    for labels, text in hints:
        for label in labels:
            draw_key(gfx, label, left, HINTS_TOP, (*FAINT, 255))
            left += key_width(label) + 8
        left += 40 + round(gfx.draw_text(font, text, left + 4, HINTS_TOP + 9, FAINT)[0])
