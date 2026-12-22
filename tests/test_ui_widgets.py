# -*- coding: utf-8 -*-

"""
tests.test_ui_widgets
___________________________________________________________________________________________________
Description:
    Interface toolkit: fields, lists, scrolling, drag and drop.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest
from pyvkgame import keys

# import game_libs
from game_libs.geometry import Rect
from game_libs.managers.display import DisplayManager
from game_libs.ui import (checkbox, drag_source, drop_target, dropdown, list_box, number_field,
                          scroll_area, text_field)

from .helpers_ui import Driver

pytestmark = pytest.mark.gpu
FIELD = Rect(100, 100, 200, 30)


@pytest.fixture(autouse=True)
def canvas(dm):
    dm.set_canvas(None)
    yield
    dm.set_canvas((1920, 1080))


# ----- Text ----- #
@pytest.fixture
def field(dm):
    """A field on the value "abc"; field.value follows what it returns."""
    d = Driver(dm)
    d.value, d.returned = "abc", []

    def body(ui):
        new = text_field(ui, "name", FIELD, d.value)
        if new is not None:
            d.value = new
            d.returned.append(new)
        return new

    d.body = body
    return d


def test_typing_replaces_the_selected_value(field) -> None:
    field.click(120, 110)
    field.frame(text="\u00e9")
    assert field.returned == []             # not before Enter
    field.key(keys.ENTER)
    assert field.returned == ["\u00e9"]


def test_caret_keys(field) -> None:
    field.click(120, 110)
    field.key(keys.END)
    field.frame(text="d")                   # abcd
    field.key(keys.LEFT)
    field.key(keys.BACKSPACE)               # abd
    field.key(keys.HOME)
    field.frame(text="_")                   # _abd
    field.key(keys.DELETE)                  # _bd
    field.key(keys.ENTER)
    assert field.value == "_bd"


def test_shift_selection_is_replaced(field) -> None:
    field.click(120, 110)
    field.key(keys.END)
    field.key(keys.LEFT, shift=True)
    field.key(keys.LEFT, shift=True)
    field.frame(text="X")
    field.key(keys.ENTER)
    assert field.value == "aX"


def test_clipboard(field) -> None:
    window = DisplayManager.window
    field.click(120, 110)
    field.ctrl("a")
    field.ctrl("c")
    assert window.clipboard == "abc"
    field.key(keys.END)
    field.ctrl("v")
    field.ctrl("a")
    field.ctrl("x")
    assert window.clipboard == "abcabc"
    window.clipboard = "deux\nlignes"
    field.ctrl("v")
    field.key(keys.ENTER)
    assert field.value == "deux lignes"


def test_escape_cancels(field) -> None:
    field.click(120, 110)
    field.frame(text="zzz")
    field.key(keys.ESCAPE)
    field.frame()
    assert field.returned == [] and field.ui.focus is None


def test_click_elsewhere_commits(field) -> None:
    field.click(120, 110)
    field.frame(text="new")
    field.click(600, 600)
    assert field.returned == ["new"]


def test_unchanged_value_is_not_returned(field) -> None:
    field.click(120, 110)
    field.key(keys.ENTER)
    assert field.returned == []


def test_live_field_returns_each_change(dm) -> None:
    d = Driver(dm, lambda ui: text_field(ui, "n", FIELD, "", live=True))
    d.click(120, 110)
    assert d.frame(text="a") == "a"


def test_focused_field_wants_keyboard(field) -> None:
    assert not field.ui.wants_keyboard
    field.click(120, 110)
    for code, char, mods in ((keys.DELETE, "", {}), (keys.SPACE, " ", {}),
                             (keys.Z, "z", {"ctrl": True}), (keys.ENTER, "", {})):
        field.key(code, char, **mods)
        assert field.ui.wants_keyboard      # even on the frame Enter leaves the field
    field.frame()
    assert not field.ui.wants_keyboard


def test_tab_moves_to_the_next_field(dm) -> None:
    def body(ui):
        text_field(ui, "a", FIELD, "a")
        text_field(ui, "b", Rect(100, 200, 200, 30), "b")
        return ui.focus

    d = Driver(dm, body)
    d.click(120, 110)
    d.key(keys.TAB)
    assert d.frame() == "b"


# ----- Numbers ----- #
def _number(dm, typed: str, **options):
    d = Driver(dm, lambda ui: number_field(ui, "n", FIELD, 10, lo=0, hi=100, **options))
    d.click(120, 110)
    d.frame(text=typed)
    return d.key(keys.ENTER)


def test_number_field(dm) -> None:
    assert _number(dm, "1,5") == 1.5
    assert _number(dm, "1.5") == 1.5
    assert _number(dm, "999") == 100
    assert _number(dm, "-3") == 0
    assert _number(dm, "abc") is None
    assert _number(dm, "nan") is None
    result = _number(dm, "12,7", integer=True)
    assert result == 13 and isinstance(result, int)


def test_number_steps(dm) -> None:
    d = Driver(dm, lambda ui: number_field(ui, "n", FIELD, 99, lo=0, hi=100, step=5, integer=True))
    assert d.click(FIELD.right - 5, 110) == 100         # "+" on the right
    assert d.click(FIELD.right - 30, 110) == 94


# ----- Choices ----- #
def test_checkbox(dm) -> None:
    d = Driver(dm, lambda ui: checkbox(ui, "c", FIELD, "Grille", False))
    assert d.frame() is None
    assert d.click(110, 110) is True


def test_dropdown_above_other_widgets(dm) -> None:
    clicked = []

    def body(ui):
        choice = dropdown(ui, "d", FIELD, ["un", "deux", "trois"], 0)
        if ui.button("under", Rect(100, 130, 200, 300), ""):
            clicked.append("under")
        return choice

    d = Driver(dm, body)
    d.click(120, 110)
    d.frame()
    d.click(120, 110 + 30 * 2)              # second option, right below the field
    assert d.frame() == 1
    assert clicked == []
    d.frame()
    d.click(120, 200)
    assert clicked == ["under"]             # closed


def test_dropdown_closes_when_clicking_elsewhere(dm) -> None:
    d = Driver(dm, lambda ui: dropdown(ui, "d", FIELD, ["un", "deux"], 0))
    d.click(120, 110)
    d.frame()
    assert d.ui.has_layer
    d.click(900, 900)
    d.frame()
    d.frame()
    assert not d.ui.has_layer


def test_list_box(dm) -> None:
    d = Driver(dm, lambda ui: list_box(ui, "l", Rect(100, 100, 200, 90),
                                       [f"n{i}" for i in range(50)], 0))
    d.frame()
    assert d.click(120, 100 + 30 + 5) == 1
    d.frame(scroll=-1)
    d.frame(scroll=-1)
    assert d.click(120, 105) > 0            # scrolled down


# ----- Scrolling ----- #
def test_scroll_clips_and_hides_input(dm) -> None:
    area = Rect(100, 100, 200, 100)
    clicks = []

    def body(ui):
        with scroll_area(ui, "s", area, 1000) as content:
            ui.gfx.draw_rect(tuple(content), (255, 0, 0))
            if ui.button("low", Rect(content.x, content.y + 150, 100, 30), ""):
                clicks.append("low")
        return content

    d = Driver(dm, body)
    d.click(120, 260)                       # where the row would be without clipping
    assert clicks == []
    d.mouse = (120, 150)
    d.frame(scroll=-1)
    content = d.frame(capture=True)
    assert content.y < 100
    assert d.image[150, 150, 0] > 200 and not d.image[205:300, 100:300, 0].max() > 200
    assert d.click(110, content.y + 155) is not None and clicks == ["low"]
    d.mouse = (120, 150)
    for _ in range(100):
        d.frame(scroll=-1)
    assert d.frame().y == 100 - 900         # stops at the end


def test_nested_areas_draw_inside_each_other(dm) -> None:
    def body(ui):
        with scroll_area(ui, "out", Rect(0, 0, 300, 300), 300):
            with scroll_area(ui, "in", Rect(50, 50, 100, 100), 100) as inner:
                ui.gfx.draw_rect(tuple(inner), (0, 255, 0))
            ui.gfx.draw_rect((200, 200, 20, 20), (255, 0, 0))

    d = Driver(dm, body)
    d.mouse = (900, 900)
    d.frame(capture=True)
    assert tuple(d.image[100, 100, :3]) == (0, 255, 0)
    assert tuple(d.image[210, 210, :3]) == (255, 0, 0)


# ----- Drag and drop ----- #
@pytest.fixture
def dragging(dm):
    def body(ui):
        drag_source(ui, "s", FIELD, {"kind": "garde"}, "Garde")
        return drop_target(ui, Rect(600, 600, 200, 200))

    return Driver(dm, body)


def test_drag_and_drop(dragging) -> None:
    d = dragging
    d.mouse = (120, 110)
    d.frame(press=True)
    d.mouse = (650, 650)
    assert d.frame() is None
    assert d.ui.drag == {"kind": "garde"} and d.ui.wants_mouse
    assert d.frame(release=True) == {"kind": "garde"}
    assert d.frame() is None and d.ui.drag is None


def test_drop_outside_is_lost(dragging) -> None:
    d = dragging
    d.mouse = (120, 110)
    d.frame(press=True)
    d.mouse = (400, 400)
    d.frame()
    d.frame(release=True)
    d.mouse = (650, 650)
    assert d.frame() is None and d.ui.drag is None


def test_escape_cancels_drag(dragging) -> None:
    d = dragging
    d.mouse = (120, 110)
    d.frame(press=True)
    d.mouse = (650, 650)
    d.frame()
    d.key(keys.ESCAPE)
    assert d.frame(release=True) is None
