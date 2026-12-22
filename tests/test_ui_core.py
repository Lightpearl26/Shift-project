# -*- coding: utf-8 -*-

"""
tests.test_ui_core
___________________________________________________________________________________________________
Description:
    Interface toolkit: inputs, layout, buttons, modal windows.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import numpy as np
import pytest
import pyvkgame as pv
from pyvkgame import keys

# import game_libs
from game_libs.geometry import Rect
from game_libs.ui import InputFrame, KeyPress, Mods, cut_bottom, cut_left, cut_right, cut_top, pad
from game_libs.ui import input as ui_input, theme

from .helpers_ui import Driver

gpu = pytest.mark.gpu
BUTTON = Rect(100, 100, 80, 30)


@pytest.fixture
def exact(dm):
    dm.set_canvas(None)
    yield dm
    dm.set_canvas((1920, 1080))


# ----- Layout ----- #
def test_cut_functions() -> None:
    area = Rect(0, 0, 100, 50)
    assert [tuple(r) for r in cut_left(area, 30)] == [(0, 0, 30, 50), (30, 0, 70, 50)]
    assert [tuple(r) for r in cut_right(area, 30)] == [(70, 0, 30, 50), (0, 0, 70, 50)]
    assert [tuple(r) for r in cut_top(area, 10)] == [(0, 0, 100, 10), (0, 10, 100, 40)]
    assert [tuple(r) for r in cut_bottom(area, 10)] == [(0, 40, 100, 10), (0, 0, 100, 40)]
    assert tuple(pad(area, 5)) == (5, 5, 90, 40)


def test_cut_more_than_available() -> None:
    assert [tuple(r) for r in cut_left(Rect(0, 0, 20, 10), 50)] == [(0, 0, 20, 10), (20, 0, 0, 10)]


# ----- Inputs ----- #
def _keys(*presses) -> InputFrame:
    return InputFrame(keys=presses)


def test_shortcut_uses_the_character_not_the_position() -> None:
    frame = _keys(KeyPress(keys.W, "z", Mods(ctrl=True)))       # the AZERTY Z key
    assert frame.shortcut("ctrl+z") and not frame.shortcut("ctrl+w")


def test_shortcut_mods_are_exact() -> None:
    frame = _keys(KeyPress(keys.S, "s", Mods(ctrl=True, shift=True)))
    assert frame.shortcut("ctrl+shift+s") and not frame.shortcut("ctrl+s")
    assert not frame.shortcut("s")


def test_named_keys() -> None:
    assert _keys(KeyPress(keys.F5, "", Mods(shift=True))).shortcut("shift+f5")
    assert _keys(KeyPress(keys.DELETE, "", Mods())).shortcut("delete")
    assert _keys(KeyPress(keys.ESCAPE, "", Mods())).shortcut("escape")


@gpu
def test_frame_from_window(exact, window, monkeypatch) -> None:
    monkeypatch.setattr(ui_input.pv, "key_name", lambda code: "Z" if code == keys.W else "")
    window.poll_events()
    window.inject_mouse_move(200, 100)
    window.inject_mouse_button(0)
    window.inject_mouse_button(0, down=False)       # a whole click inside one frame
    window.inject_scroll(0, 2)
    window.inject_text("\u00e9")
    window.inject_key(keys.W, mods=pv.MOD_CONTROL)
    window.poll_events()
    frame = InputFrame.from_window(window, exact.renderer, 0.5)
    window.inject_key(keys.W, down=False)
    window.poll_events()
    assert frame.mouse == (200, 100) and frame.dt == 0.5
    assert 0 in frame.pressed and 0 in frame.released and 0 not in frame.down
    assert frame.scroll == 2 and frame.text == "\u00e9"
    assert frame.shortcut("ctrl+z")


# ----- Buttons ----- #
@pytest.fixture
def one_button(dm):
    return Driver(dm, lambda ui: ui.button("ok", BUTTON, "OK"))


@gpu
def test_button_clicks_on_release_inside(one_button) -> None:
    d = one_button
    d.mouse = (120, 110)
    assert d.frame(press=True) is False
    assert d.frame(release=True) is True
    assert d.frame() is False


@gpu
def test_button_released_outside_does_nothing(one_button) -> None:
    d = one_button
    d.mouse = (120, 110)
    d.frame(press=True)
    d.mouse = (500, 500)
    assert d.frame(release=True) is False
    d.frame(press=True)
    d.mouse = (120, 110)
    assert d.frame(release=True) is False       # pressed outside


@gpu
def test_click_inside_one_frame(one_button) -> None:
    one_button.mouse = (120, 110)
    assert one_button.frame(press=True, release=True) is True


@gpu
def test_disabled_button_ignores_click(dm) -> None:
    d = Driver(dm, lambda ui: ui.button("ok", BUTTON, "OK", enabled=False))
    assert d.click(120, 110) is False


# ----- Modal windows ----- #
@gpu
def test_modal_blocks_what_is_below(dm) -> None:
    def body(ui):
        below = ui.button("below", Rect(0, 0, 4000, 4000), "")
        with ui.modal("Titre", (400, 200)) as area:
            inside = ui.button("inside", Rect(area.x, area.y, 60, 30), "OK")
        return below, inside, area

    d = Driver(dm, body)
    area = d.frame()[2]
    assert d.click(area.x + 5, area.y + 5)[:2] == (False, True)
    assert d.click(3, 3)[:2] == (False, False)


@gpu
def test_input_returns_below_after_modal_closes(dm) -> None:
    shown = [True]

    def body(ui):
        clicked = ui.button("below", BUTTON, "")
        if shown[0]:
            with ui.modal("Titre", (400, 200)):
                pass
        return clicked

    d = Driver(dm, body)
    d.frame()
    assert d.click(120, 110) is False
    shown[0] = False
    d.frame()
    assert d.click(120, 110) is True


@gpu
def test_wants_mouse(dm) -> None:
    modal = [False]

    def body(ui):
        ui.panel(Rect(0, 0, 200, 200))
        if modal[0]:
            with ui.modal("Titre", (300, 100)):
                pass
        return ui.wants_mouse

    d = Driver(dm, body)
    d.mouse = (50, 50)
    assert d.frame() is True
    d.mouse = (900, 50)
    assert d.frame() is False
    modal[0] = True
    assert d.frame() is True


# ----- Drawing ----- #
@gpu
def test_label_draws_accents_and_icons(exact) -> None:
    def shot(text, icon=False):
        d = Driver(exact, lambda ui: ui.label(Rect(0, 0, 60, 40), text, icon=icon))
        d.mouse = (900, 900)
        d.frame(capture=True)
        return d.image[:40, :60, :3].copy()

    missing = shot("\ue123")
    for char in "\u00e9\u0153\u00c0«":
        assert not np.array_equal(shot(char), missing), char
    missing = shot("\ue123", icon=True)
    for char in "↶↷▶⚠":
        assert not np.array_equal(shot(char, icon=True), missing), char


@gpu
def test_long_label_stays_inside(exact) -> None:
    d = Driver(exact, lambda ui: ui.label(Rect(10, 10, 100, 30), "Un texte bien trop long pour tenir"))
    d.mouse = (900, 900)
    d.frame(capture=True)
    assert d.image[10:40, 10:110, :3].any() and not d.image[:60, 112:400, :3].any()


@gpu
def test_tooltip_after_half_a_second(exact) -> None:
    d = Driver(exact, lambda ui: ui.button("b", BUTTON, "", tooltip="Une aide"))
    d.mouse = (120, 110)
    d.frame()
    d.frame(dt=0.3, capture=True)
    before = d.image.copy()
    d.frame(dt=0.3)
    d.frame(capture=True)
    assert not np.array_equal(before, d.image)


def test_fonts_fall_back_to_the_game_font(monkeypatch) -> None:
    monkeypatch.setattr(theme, "TEXT_FONT", "C:/nowhere.ttf")
    monkeypatch.setattr(theme.AssetsCache, "load_font", classmethod(lambda cls, p, s: p))
    assert theme.text_font().endswith("Pixel Game.otf")


def test_drawing_text_does_not_read_the_disk(dm, monkeypatch) -> None:
    """Hundreds of labels are drawn each frame: looking for the font file each time is too slow."""
    from game_libs.ui import theme
    theme.text_font(), theme.icon_font()
    monkeypatch.setattr(theme, "exists", lambda path: pytest.fail("disk read"))
    assert theme.text_font() and theme.icon_font()
