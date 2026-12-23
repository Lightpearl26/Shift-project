# -*- coding: utf-8 -*-

"""
game_libs.ui.layout
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Cuts rectangles into pieces: the whole layout system of the interface.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import game_libs
from ..geometry import Rect


def cut_left(rect: Rect, size: float) -> tuple[Rect, Rect]:
    """(left strip of this width, what remains)."""
    size = min(int(size), rect.w)
    return Rect(rect.x, rect.y, size, rect.h), Rect(rect.x + size, rect.y, rect.w - size, rect.h)


def cut_right(rect: Rect, size: float) -> tuple[Rect, Rect]:
    """(right strip of this width, what remains)."""
    size = min(int(size), rect.w)
    return Rect(rect.right - size, rect.y, size, rect.h), Rect(rect.x, rect.y, rect.w - size, rect.h)


def cut_top(rect: Rect, size: float) -> tuple[Rect, Rect]:
    """(top strip of this height, what remains)."""
    size = min(int(size), rect.h)
    return Rect(rect.x, rect.y, rect.w, size), Rect(rect.x, rect.y + size, rect.w, rect.h - size)


def cut_bottom(rect: Rect, size: float) -> tuple[Rect, Rect]:
    """(bottom strip of this height, what remains)."""
    size = min(int(size), rect.h)
    return Rect(rect.x, rect.bottom - size, rect.w, size), Rect(rect.x, rect.y, rect.w, rect.h - size)


def pad(rect: Rect, n: int) -> Rect:
    """Rect without a margin of n pixels on each side."""
    return Rect(rect.x + n, rect.y + n, max(0, rect.w - 2 * n), max(0, rect.h - 2 * n))
