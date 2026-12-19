# -*- coding: utf-8 -*-

"""
tests.test_geometry
___________________________________________________________________________________________________
Description:
    Mirror tests: game_libs.geometry must behave like pygame's Rect and Vector2 for every member
    the game uses.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

pg = pytest.importorskip("pygame")

# import game_libs
from game_libs.geometry import Rect, Vector2


def same_rect(mine, ref) -> None:
    assert tuple(mine) == tuple(ref)


@pytest.mark.parametrize("args", [(1, 2, 3, 4), (1.7, 2.2, 3.9, 4.1), ((5, 6), (7, 8)),
                                  ((-1.5, 2.5), (10, 3))])
def test_rect_construction_truncates_like_pygame(args) -> None:
    same_rect(Rect(*args), pg.Rect(*args))


def test_rect_from_vectors() -> None:
    same_rect(Rect(Vector2(2, 3) * 48, Vector2(2, 1) * 48), pg.Rect(pg.Vector2(2, 3) * 48,
                                                                    pg.Vector2(2, 1) * 48))


@pytest.mark.parametrize("name", ["x", "y", "w", "h", "width", "height", "left", "right", "top",
                                  "bottom", "centerx", "centery", "center", "topleft", "size"])
def test_rect_reads(name) -> None:
    assert getattr(Rect(10, 20, 31, 41), name) == getattr(pg.Rect(10, 20, 31, 41), name)


@pytest.mark.parametrize("name,value", [("center", (100.6, 50.4)), ("centerx", 33.7),
                                        ("centery", -12.2), ("center", Vector2(7.5, 8.5))])
def test_rect_edges_assign(name, value) -> None:
    mine, ref = Rect(10, 20, 31, 41), pg.Rect(10, 20, 31, 41)
    setattr(mine, name, value)
    setattr(ref, name, tuple(value) if isinstance(value, Vector2) else value)
    same_rect(mine, ref)


def test_rect_augmented_center() -> None:
    mine, ref = Rect(10, 20, 31, 41), pg.Rect(10, 20, 31, 41)
    mine.centerx += 3
    ref.centerx += 3
    mine.centery -= 5
    ref.centery -= 5
    same_rect(mine, ref)


@pytest.mark.parametrize("other", [(20, 0, 10, 10), (19, 0, 10, 10), (0, 10, 10, 10),
                                   (5, 5, 2, 2), (-3, -3, 4, 4)])
def test_colliderect_touching_edges_false(other) -> None:
    assert Rect(10, 0, 10, 10).colliderect(Rect(*other)) == \
        pg.Rect(10, 0, 10, 10).colliderect(pg.Rect(*other))


@pytest.mark.parametrize("d", [(2, 2), (3, 5), (-4, -1)])
def test_inflate_odd(d) -> None:
    same_rect(Rect(10, 20, 31, 41).inflate(*d), pg.Rect(10, 20, 31, 41).inflate(*d))


def test_rect_copy_is_independent() -> None:
    r = Rect(1, 2, 3, 4)
    c = r.copy()
    c.centerx += 10
    assert tuple(r) == (1, 2, 3, 4) and tuple(c) != tuple(r)


def test_vector_ops() -> None:
    a, b = Vector2(3, 4), Vector2(-1.5, 2)
    pa, pb = pg.Vector2(3, 4), pg.Vector2(-1.5, 2)
    for mine, ref in [(a + b, pa + pb), (a - b, pa - pb), (a * 2.5, pa * 2.5), (2.5 * a, 2.5 * pa),
                      (a / 4, pa / 4), (-a, -pa), (a.lerp(b, 0.25), pa.lerp(pb, 0.25))]:
        assert tuple(mine) == pytest.approx(tuple(ref))
    assert a.length() == pytest.approx(pa.length())
    assert a.distance_to(b) == pytest.approx(pa.distance_to(pb))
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
