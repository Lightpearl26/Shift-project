# -*- coding: utf-8 -*-

"""
game_libs.rendering.reading_view
___________________________________________________________________________________________________
Description:
    What is written in the level: the whole text for Kael, a small panel of signs for Sora.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from functools import lru_cache
from os.path import join
from typing import TYPE_CHECKING, Callable

# import game_libs
from .. import config
from ..assets_cache import AssetsCache
from ..reading import SIGNS, Mark, signs
from .action_prompt import draw_prompt
from .key_cap import SIDE, draw_key, key_width
from .menu_view import AMBER, FAINT, TEAL, WHITE, draw_panel

if TYPE_CHECKING:
    from ..level.level import Level
    from .gfx import Gfx

WIDTH, LINES = 1000, 10             # px of the text of Kael, and its lines on a page
PAD: int = 40
SIGN: int = 16                      # px of a sign in the image
SMALL: int = 360                    # width of the panel of Sora: beside the dialog box
MARGIN: int = 12
ROWS: int = 7                       # of signs in it, at most
STEP, LEADING = 20, 28              # px from a sign to the next, and from a row to the next


def _font(size: int):
    return AssetsCache.load_font(join(config.FONT_FOLDER, "Pixel Game.otf"), size)


# ----- Text ----- #
@lru_cache(maxsize=64)
def pages(text: str, width: int = WIDTH - 2 * PAD, lines: int = LINES) -> tuple[str, ...]:
    """A text cut into what fits on each page."""
    rows = [row for line in text.strip().split("\n") for row in (_font(36).wrap(line, width) or [""])]
    return tuple("\n".join(rows[i:i + lines]).strip("\n") for i in range(0, len(rows), lines))


def _draw_text(gfx: Gfx, text: str, page: int, label: str) -> None:
    """The page Kael reads, in the middle of the screen."""
    found, font = pages(text), _font(36)
    page = min(page, len(found) - 1)
    height = max(200, round(max(font.measure(one)[1] for one in found)) + 2 * PAD + SIDE + 20)
    left, top = (gfx.size[0] - WIDTH) // 2, (gfx.size[1] - height) // 2 - 40
    draw_panel(gfx, (left, top, WIDTH, height))
    gfx.draw_rect((left, top, WIDTH, 4), AMBER)
    gfx.draw_text(font, found[page], left + PAD, top + PAD, WHITE)
    bottom, small = top + height - SIDE - 20, _font(24)
    if len(found) > 1:
        gfx.draw_text(small, f"{page + 1} / {len(found)}", left + PAD, bottom + 9, FAINT)
    word = "Fermer" if page == len(found) - 1 else "Suite"
    x = left + WIDTH - PAD - round(small.measure(word)[0])
    gfx.draw_text(small, word, x, bottom + 9, FAINT)
    draw_key(gfx, label, x - key_width(label) - 12, bottom, (*FAINT, 255))


# ----- Signs ----- #
def rows_of(mark: Mark, width: float, step: int = STEP) -> list[list[list[int]]]:
    """The words of signs of a mark, on lines of this width."""
    rows, used = [[]], 0
    for word in signs(*mark):
        size = len(word) * step
        if used and used + size > width:
            rows.append([])
            used = 0
        rows[-1].append(word)
        used += size + step
    return rows


def draw_signs(gfx: Gfx, rows: list[list[list[int]]], left: float, top: float, color: tuple[int, int, int] = TEAL,
               step: int = STEP, leading: int = LEADING) -> None:
    """Draw some of rows_of(), inside gfx.ui()."""
    image = AssetsCache.load_image(join(config.SPRITES_FOLDER, "signes.png"))
    for y, row in enumerate(rows):
        x = left
        for word in row:
            for sign in word:
                gfx.draw_image(image, x, top + y * leading, src=(sign % SIGNS * SIGN, 0, SIGN, SIGN), tint=color)
                x += step
            x += step


def _draw_veiled(gfx: Gfx, seed: int, words: int, hint: str) -> None:
    """What Sora sees of a text: she keeps flying, in the rest of the screen."""
    font, inside = _font(28), SMALL - 2 * 20
    rows = rows_of((seed, words), inside)[:ROWS]
    told = "\n".join(font.wrap(hint, inside)) if hint else ""
    tall = round(font.measure(told)[1]) + 16 if told else 0
    height = len(rows) * LEADING + tall + 40
    left, top = gfx.size[0] - SMALL - MARGIN, gfx.size[1] - height - MARGIN
    draw_panel(gfx, (left, top, SMALL, height))
    gfx.draw_rect((left, top, SMALL, 4), TEAL)
    half, y = (len(rows) + 1) // 2, top + 24
    draw_signs(gfx, rows[:half], left + 20, y)
    y += half * LEADING
    if told:                                    # among the signs
        gfx.draw_text(font, told, left + 20, y + 4, WHITE)
    draw_signs(gfx, rows[half:], left + 20, y + tall)


def draw_reading(gfx: Gfx, level: Level, alpha: float, label_of: Callable[[str], str]) -> None:
    """What who is directed on this screen has to read, inside gfx.ui(). label_of: the key of an action."""
    if level.watched is None:
        if level.reading is not None:
            _draw_text(gfx, level.reading.text, level.reading.page, label_of("ACTION"))
    elif level.signs is not None:
        _draw_veiled(gfx, *level.signs)
    elif level.glance is not None:
        draw_prompt(gfx, level, level.glance, alpha, label_of("ACTION"))
