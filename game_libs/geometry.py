# -*- coding: utf-8 -*-

"""
game_libs.geometry
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Pure Python Rect and Vector2 replacing pygame's, limited to what the game uses.
    Rect keeps pygame's integer rules: the constructor truncates, the setters round half away
    from zero, and odd sizes are split with C-style division.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import needed built-in modules
from __future__ import annotations
from math import hypot
from typing import Iterator, Sequence


def _round(value: float) -> int:
    """Round half away from zero (pygame's setter rule)."""
    return int(value + (0.5 if value >= 0 else -0.5))


def _half(value: int) -> int:
    """C-style value / 2 (truncated toward zero)."""
    return int(value / 2)


# ----- Vector2 class ----- #
class Vector2:
    """2D vector of floats."""
    __slots__ = ("x", "y")

    def __init__(self, x: float | Sequence[float] = 0.0, y: float | None = None) -> None:
        if y is None and not isinstance(x, (int, float)):
            x, y = x
        self.x: float = x
        self.y: float = 0.0 if y is None else y

    def __iter__(self) -> Iterator[float]:
        yield self.x
        yield self.y

    def __getitem__(self, i: int) -> float:
        return (self.x, self.y)[i]

    def __len__(self) -> int:
        return 2

    def __bool__(self) -> bool:
        return bool(self.x or self.y)

    def __eq__(self, other: object) -> bool:
        try:
            ox, oy = other
        except (TypeError, ValueError):
            return NotImplemented
        return self.x == ox and self.y == oy

    def __repr__(self) -> str:
        return f"Vector2({self.x}, {self.y})"

    def __add__(self, other: Sequence[float]) -> Vector2:
        return Vector2(self.x + other[0], self.y + other[1])

    __radd__ = __add__

    def __sub__(self, other: Sequence[float]) -> Vector2:
        return Vector2(self.x - other[0], self.y - other[1])

    def __rsub__(self, other: Sequence[float]) -> Vector2:
        return Vector2(other[0] - self.x, other[1] - self.y)

    def __mul__(self, k: float) -> Vector2:
        return Vector2(self.x * k, self.y * k)

    __rmul__ = __mul__

    def __truediv__(self, k: float) -> Vector2:
        return Vector2(self.x / k, self.y / k)

    def __neg__(self) -> Vector2:
        return Vector2(-self.x, -self.y)

    def length(self) -> float:
        """Euclidean norm."""
        return hypot(self.x, self.y)

    def distance_to(self, other: Sequence[float]) -> float:
        """Distance to another point."""
        return hypot(self.x - other[0], self.y - other[1])

    def lerp(self, other: Sequence[float], t: float) -> Vector2:
        """Linear interpolation towards other (t in 0..1)."""
        return Vector2(self.x + (other[0] - self.x) * t, self.y + (other[1] - self.y) * t)

    def copy(self) -> Vector2:
        """Independent copy."""
        return Vector2(self.x, self.y)


# ----- Rect class ----- #
class Rect:
    """Axis-aligned integer rectangle."""
    __slots__ = ("x", "y", "w", "h")

    def __init__(self, *args) -> None:
        if len(args) == 2:
            (x, y), (w, h) = args
        elif len(args) == 1:
            x, y, w, h = args[0]
        else:
            x, y, w, h = args
        self.x, self.y, self.w, self.h = int(x), int(y), int(w), int(h)

    def __iter__(self) -> Iterator[int]:
        return iter((self.x, self.y, self.w, self.h))

    def __repr__(self) -> str:
        return f"Rect({self.x}, {self.y}, {self.w}, {self.h})"

    width = property(lambda self: self.w)
    height = property(lambda self: self.h)
    left = property(lambda self: self.x)
    top = property(lambda self: self.y)
    right = property(lambda self: self.x + self.w)
    bottom = property(lambda self: self.y + self.h)
    topleft = property(lambda self: (self.x, self.y))
    size = property(lambda self: (self.w, self.h))

    @property
    def centerx(self) -> int:
        """Horizontal center."""
        return self.x + self.w // 2

    @centerx.setter
    def centerx(self, value: float) -> None:
        self.x = _round(value) - self.w // 2

    @property
    def centery(self) -> int:
        """Vertical center."""
        return self.y + self.h // 2

    @centery.setter
    def centery(self, value: float) -> None:
        self.y = _round(value) - self.h // 2

    @property
    def center(self) -> tuple[int, int]:
        """Center point."""
        return self.x + self.w // 2, self.y + self.h // 2

    @center.setter
    def center(self, value: Sequence[float]) -> None:
        self.x = _round(value[0]) - self.w // 2
        self.y = _round(value[1]) - self.h // 2

    def copy(self) -> Rect:
        """Independent copy."""
        return Rect(self.x, self.y, self.w, self.h)

    def inflate(self, dx: int, dy: int) -> Rect:
        """New rect grown by (dx, dy) around the same center."""
        return Rect(self.x - _half(dx), self.y - _half(dy), self.w + dx, self.h + dy)

    def colliderect(self, other: Rect) -> bool:
        """Overlap test (touching edges do not collide)."""
        return (self.x < other.x + other.w and other.x < self.x + self.w
                and self.y < other.y + other.h and other.y < self.y + self.h)
