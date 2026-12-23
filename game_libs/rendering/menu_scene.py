# -*- coding: utf-8 -*-

"""
game_libs.rendering.menu_scene
___________________________________________________________________________________________________
Description:
    The scenery of the title screen and of the main menu: a hall of the prison, open on the night,
    with Kael and Sora. Its pictures come from scripts/generate_menu_sprites.py.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from math import pi, sin
from os.path import join
from typing import TYPE_CHECKING

# import game_libs
from .. import config
from ..assets_cache import AssetsCache
from .menu_view import AMBER, TEAL, draw_dust, sprite

if TYPE_CHECKING:
    from .gfx import Gfx

PIXEL: int = 6                              # of the screen, for one of the pictures
SIZE = (400 * PIXEL, 180 * PIXEL)
MIDDLE: int = 240                           # of the opening, in the pictures
CENTERED, ASIDE = 80, 0                     # what the view leaves on the left: title screen, main menu
FLOOR, CELL, TILE = 138, 48, 48
TORCHES: tuple[int, int] = (96, 336)
FLAMES = ((96, 96), (144, 96), (0, 144), (48, 144))     # in the tiles of the prison
IDLE: tuple[int, ...] = (0, 0, 1, 1, 2, 2, 1, 1, 0, 0, 1, 1, 2, 3, 1, 1)     # 3: the eyes closed


def draw_glow(gfx: Gfx, x: float, y: float, radius: float, color: tuple[int, int, int], light: float) -> None:
    """A round light."""
    gfx.draw_image(sprite("lueur.png"), x - radius, y - radius, size=(2 * radius, 2 * radius), tint=color, alpha=light,
                   smooth=True)


def draw_hall(gfx: Gfx, time: float, left: int) -> None:
    """
    The whole scenery.

    Args:
        - time (float): Seconds, for all that moves.
        - left (int): CENTERED or ASIDE.
    """
    sway = sin(2 * pi * time / 24)                              # the far moves less than the near
    gfx.draw_image(sprite("menu_ciel.png"), -left * PIXEL, 0, size=SIZE)
    middle = (MIDDLE - left) * PIXEL
    draw_glow(gfx, middle + 36, 504, 420 + 20 * sin(time * 0.8), (255, 240, 200), 0.16)
    gfx.draw_image(sprite("menu_monts.png"), -left * PIXEL + 6 * sway, 0, size=SIZE)
    drift = time * 14 % SIZE[0]
    for turn in (0, 1):
        gfx.draw_image(sprite("menu_brume.png"), -left * PIXEL - drift + turn * SIZE[0], 6 * sway, size=SIZE)
    gfx.draw_image(sprite("menu_salle.png"), -left * PIXEL, 0, size=SIZE)
    for i, place in enumerate(TORCHES):
        _draw_torch(gfx, time + i * 0.37, (place - left) * PIXEL)
    _draw_heroes(gfx, time, middle)
    draw_dust(gfx, time)


def _draw_torch(gfx: Gfx, time: float, x: int) -> None:
    tiles = AssetsCache.load_image(join(config.TILESET_GRAPHICS_FOLDER, "prison.png"))
    side = TILE * PIXEL
    gfx.draw_image(tiles, x, side, size=(side, side), src=(*FLAMES[int(time / 0.14) % len(FLAMES)], TILE, TILE))
    flicker = 0.5 + 0.25 * sin(time * 9) + 0.25 * sin(time * 23)
    draw_glow(gfx, x + side / 2, side + 110, 330 + 25 * flicker, AMBER, 0.2 + 0.06 * flicker)


def _draw_heroes(gfx: Gfx, time: float, middle: int) -> None:
    """Kael on the floor, and Sora who floats beside."""
    side, ground = CELL * PIXEL, FLOOR * PIXEL
    left, up = middle - 210, ground - side - 90 + 12 * sin(time * 1.7)
    gfx.draw_rect((left + 84, ground, 120, 6), (10, 10, 20, 150))
    draw_glow(gfx, left + side * 1.35, up + side / 2, 190 + 14 * sin(time * 2.3), TEAL, 0.55)
    gfx.draw_image(sprite("heros.png"), left, ground - side, size=(side, side),
                   src=(IDLE[int(time / 0.28) % len(IDLE)] * CELL, 0, CELL, CELL))
    gfx.draw_image(sprite("acolyte.png"), left + side * 0.85, up, size=(side, side),
                   src=(int(time / 0.15) % 4 * CELL, 0, CELL, CELL))
