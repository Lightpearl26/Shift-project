# -*- coding: utf-8 -*-

"""
tests.test_geometry
___________________________________________________________________________________________________
Description:
    Values checked against pygame's Rect and Vector2 before pygame was removed, frozen here:
    game_libs.geometry must keep pygame's rules for every member
    the game uses.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import game_libs
from game_libs.geometry import Rect, Vector2


@pytest.mark.parametrize("args,expected", [
    ((1, 2, 3, 4), (1, 2, 3, 4)), ((1.7, 2.2, 3.9, 4.1), (1, 2, 3, 4)),
    (((5, 6), (7, 8)), (5, 6, 7, 8)), (((-1.5, 2.5), (10, 3)), (-1, 2, 10, 3))])
def test_rect_construction_truncates_like_pygame(args, expected) -> None:
    assert tuple(Rect(*args)) == expected


def test_rect_from_vectors() -> None:
    assert tuple(Rect(Vector2(2, 3) * 48, Vector2(2, 1) * 48)) == (96, 144, 96, 48)


@pytest.mark.parametrize("name,expected", [
    ("x", 10), ("y", 20), ("w", 31), ("h", 41), ("width", 31), ("height", 41), ("left", 10),
    ("right", 41), ("top", 20), ("bottom", 61), ("centerx", 25), ("centery", 40),
    ("center", (25, 40)), ("topleft", (10, 20)), ("size", (31, 41))])
def test_rect_reads(name, expected) -> None:
    assert getattr(Rect(10, 20, 31, 41), name) == expected


@pytest.mark.parametrize("name,value,expected", [
    ("center", (100.6, 50.4), (86, 30, 31, 41)), ("centerx", 33.7, (19, 20, 31, 41)),
    ("centery", -12.2, (10, -32, 31, 41)), ("center", Vector2(7.5, 8.5), (-7, -11, 31, 41))])
def test_rect_edges_assign(name, value, expected) -> None:
    rect = Rect(10, 20, 31, 41)
    setattr(rect, name, value)
    assert tuple(rect) == expected


def test_rect_augmented_center() -> None:
    rect = Rect(10, 20, 31, 41)
    rect.centerx += 3
    rect.centery -= 5
    assert tuple(rect) == (13, 15, 31, 41)


@pytest.mark.parametrize("other,expected", [
    ((20, 0, 10, 10), False), ((19, 0, 10, 10), True), ((0, 10, 10, 10), False),
    ((5, 5, 2, 2), False), ((-3, -3, 4, 4), False)])
def test_colliderect_touching_edges_false(other, expected) -> None:
    assert Rect(10, 0, 10, 10).colliderect(Rect(*other)) == expected


@pytest.mark.parametrize("d,expected", [((2, 2), (9, 19, 33, 43)), ((3, 5), (9, 18, 34, 46)),
                                        ((-4, -1), (12, 20, 27, 40))])
def test_inflate_odd(d, expected) -> None:
    assert tuple(Rect(10, 20, 31, 41).inflate(*d)) == expected


def test_rect_copy_is_independent() -> None:
    r = Rect(1, 2, 3, 4)
    c = r.copy()
    c.centerx += 10
    assert tuple(r) == (1, 2, 3, 4) and tuple(c) != tuple(r)


def test_vector_ops() -> None:
    a, b = Vector2(3, 4), Vector2(-1.5, 2)
    for mine, ref in [(a + b, (1.5, 6)), (a - b, (4.5, 2)), (a * 2.5, (7.5, 10)),
                      (2.5 * a, (7.5, 10)), (a / 4, (0.75, 1)), (-a, (-3, -4)),
                      (a.lerp(b, 0.25), (1.875, 3.5))]:
        assert tuple(mine) == pytest.approx(ref)
    assert a.length() == pytest.approx(5.0)
    assert a.distance_to(b) == pytest.approx(4.924428900898052)
    assert a.distance_to((0, 0)) == pytest.approx(5.0)


def test_vector_construction_and_access() -> None:
    v = Vector2((1, 2))
    assert (v.x, v.y, v[0], v[1], len(v)) == (1, 2, 1, 2, 2)
    w = Vector2(v)
    w.x = 9
    assert v.x == 1 and Vector2() == Vector2(0, 0) == (0, 0)
    assert not Vector2(0, 0) and Vector2(0, 1)


def test_vector_add_tuple() -> None:
    assert Vector2(1, 2) + (3, 4) == Vector2(4, 6)
