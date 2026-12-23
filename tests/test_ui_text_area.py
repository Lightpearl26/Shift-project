# -*- coding: utf-8 -*-

"""
tests.test_ui_text_area
___________________________________________________________________________________________________
Description:
    Text typed on several lines.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest
from pyvkgame import keys

# import game_libs
from game_libs.geometry import Rect
from game_libs.managers.display import DisplayManager
from game_libs.ui import text_area, text_height, theme

from .helpers_ui import Driver

pytestmark = pytest.mark.gpu
AREA = Rect(100, 100, 300, 130)


@pytest.fixture(autouse=True)
def canvas(dm):
    dm.set_canvas(None)
    yield
    dm.set_canvas((1920, 1080))


@pytest.fixture
def area(dm):
    """An area on two lines; area.value follows what it returns."""
    d = Driver(dm)
    d.value, d.returned = "abc\ndefgh", []

    def body(ui):
        new = text_area(ui, "text", AREA, d.value)
        if new is not None:
            d.value = new
            d.returned.append(new)
        return new

    d.body = body
    return d


def caret(area) -> int:
    return area.ui.state["text:edit"].caret


def test_enter_makes_a_line(area) -> None:
    area.click(150, 110)                    # the first click selects nothing: a text is long
    area.key(keys.HOME, ctrl=True)
    area.frame(text="x")
    area.key(keys.ENTER)
    area.frame(text="y")
    assert area.returned == []
    area.key(keys.ENTER, ctrl=True)
    assert area.returned == ["x\nyabc\ndefgh"] and area.ui.focus is None


@pytest.mark.parametrize("leave", ["tab", "outside", "unfocused"])
def test_leaving_keeps_the_text(area, leave) -> None:
    area.click(150, 110)
    area.key(keys.END, ctrl=True)
    area.frame(text="!")
    if leave == "tab":
        area.key(keys.TAB)
    elif leave == "outside":
        area.click(600, 400)
    else:
        area.ui.focus = None
        area.frame()
    assert area.value == "abc\ndefgh!" and len(area.returned) == 1


def test_escape_gives_the_old_text(area) -> None:
    area.click(150, 110)
    area.frame(text="zzz")
    area.key(keys.ESCAPE)
    area.frame()
    assert area.returned == [] and area.value == "abc\ndefgh"


def test_moves(area) -> None:
    area.click(150, 110)
    area.key(keys.END, ctrl=True)
    assert caret(area) == 9
    area.key(keys.UP)
    assert caret(area) == 3                 # the first line is shorter
    area.key(keys.UP)
    assert caret(area) == 0
    area.key(keys.DOWN)
    assert caret(area) == 4
    area.key(keys.END)
    assert caret(area) == 9
    area.key(keys.HOME)
    assert caret(area) == 4
    area.key(keys.DOWN)
    assert caret(area) == 9


def test_click_puts_the_caret(area) -> None:
    line = theme.text_font().line_height
    area.click(395, 106 + line * 1.5)
    assert caret(area) == 9
    area.click(395, 106 + line * 0.5)
    assert caret(area) == 3


def test_selection_over_two_lines(area) -> None:
    area.click(150, 110)
    area.key(keys.HOME, ctrl=True)
    area.key(keys.RIGHT)
    area.key(keys.DOWN, shift=True)
    area.frame(text="_")
    area.key(keys.ENTER, ctrl=True)
    assert area.value == "a_efgh"


def test_paste_lines(area) -> None:
    DisplayManager.window.clipboard = "un\r\ndeux\ttrois\u00a0!\x07"
    area.click(150, 110)
    area.ctrl("a")
    area.ctrl("v")
    area.key(keys.ENTER, ctrl=True)
    assert area.value == "un\ndeux trois !"


def test_long_line_wraps(area) -> None:
    line = theme.text_font().line_height
    assert text_height("a", 300) == text_height("", 300)
    assert text_height("mot " * 30, 300) - text_height("a", 300) >= 2 * line - 1
    assert text_height("m" * 200, 300) - text_height("a", 300) >= 2 * line - 1
    area.value = "mot " * 30
    area.click(150, 110)
    area.key(keys.HOME, ctrl=True)
    area.key(keys.DOWN)
    assert 0 < caret(area) < 60 and area.value[caret(area) - 1] == " "


def test_caret_stays_visible_in_a_small_area(area) -> None:
    area.value = "\n".join(map(str, range(40)))
    area.click(150, 110)
    area.key(keys.END, ctrl=True)
    line = theme.text_font().line_height
    assert area.ui.state["text:edit"].offset == pytest.approx(40 * line - (AREA.h - 12), abs=1)
