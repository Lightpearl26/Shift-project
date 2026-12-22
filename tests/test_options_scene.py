# -*- coding: utf-8 -*-

"""
tests.test_options_scene
___________________________________________________________________________________________________
Description:
    Options screen: pages and tabs, keys and gamepad of each character and of the menus, sounds.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pyaudiogame as pa
import pytest
import pyvkgame as pv
from pyvkgame import keys

# import game_libs
import game
from game_libs.assets_registry import AssetsRegistry
from game_libs.managers.audio import AudioManager
from game_libs.managers.display import DisplayManager
from game_libs.managers.event import EventManager
from game_libs.managers.options import OptionsManager
from game_libs.managers.scene import SceneManager
from game_libs.rendering import pad_view
from game_libs.scenes.options import PAGES, value_label

pytestmark = pytest.mark.gpu
GB = pv.GamepadButton


@pytest.fixture
def options(window, renderer, monkeypatch):
    DisplayManager.init(window, renderer)
    if AudioManager.session is None:
        AudioManager.init(pa.AudioSession.offline())
    if not SceneManager.get_scene("Options"):
        AssetsRegistry.load_all_assets()
        SceneManager.init()
    OptionsManager._options = OptionsManager.defaults()
    OptionsManager._player = "menu"
    OptionsManager._sync_with_managers()
    monkeypatch.setattr(OptionsManager, "save", classmethod(lambda cls: None))
    SceneManager.change_scene("Options")
    yield SceneManager.get_current_scene()
    window.set_virtual_gamepad(0)
    for key in window.keyboard.down_keys:
        window.inject_key(key, down=False)
    game.run_frame()


def press(window, key=None, button=None, frames: int = 2) -> None:
    """Press a key or a gamepad button for one frame, then release it."""
    if key is not None:
        window.inject_key(key)
    if button is not None:
        window.set_virtual_gamepad(0, buttons=[button])
    game.run_frame()
    if key is not None:
        window.inject_key(key, down=False)
    window.set_virtual_gamepad(0, buttons=[])
    for _ in range(frames - 1):
        game.run_frame()


def open_tab(options, page: str, tab: int = 0, row: int = 0) -> None:
    """Show a tab, with the cursor on a row."""
    options._open(list(PAGES).index(page))
    options._show(tab, row)


def open_button(options, page: str, action: str) -> None:
    """Show the gamepad of a page, on an action."""
    open_tab(options, page, len(PAGES[page].tabs) - 1)
    options.entry = next(entry for entry in options.entries if entry[1] == action)


@pytest.fixture
def heard(monkeypatch) -> list[str]:
    """The sounds of the menus."""
    names: list[str] = []
    monkeypatch.setattr(AudioManager, "play_menu", classmethod(lambda cls, name: names.append(name)))
    return names


# ----- Pages and settings ----- #
def test_a_setting_is_two_keys_away(options, window, heard) -> None:
    OptionsManager.set_bgm_volume(0.5)
    press(window, keys.S)
    press(window, keys.D)
    assert OptionsManager.get("bgm_volume") == 0.55 and heard == ["Cursor", "Cursor"]


def test_the_tabs_are_above_the_first_row(options, window) -> None:
    press(window, keys.W)
    assert options.row == -1
    press(window, keys.D)
    assert options.current_tab.label == "Image" and options.row == -1
    press(window, keys.S)
    assert options.current_row.key == "fullscreen"


def test_the_pages_turn_and_open_on_what_is_in_hands(options, window) -> None:
    press(window, keys.TAB)
    assert (options.page, options.current_tab.pad) == (1, False)
    press(window, button=GB.RIGHT_BUMPER)
    assert (options.page, options.current_tab.pad) == (2, True)
    press(window, button=GB.RIGHT_BUMPER)
    assert options.page == 0 and options.current_tab.label == "Son"
    press(window, keys.PAGE_UP)
    assert (options.page, options.current_tab.pad) == (2, False)


def test_a_direction_that_stays_down_repeats(options, window, heard) -> None:
    OptionsManager.set_master_volume(0.5)
    window.inject_key(keys.D)
    game.run_frame()
    for _ in range(30):
        options.update(0.05)
        options.handle_events()
    window.inject_key(keys.D, down=False)
    assert OptionsManager.get("master_volume") == 1.0
    assert heard and "Buzzer" not in heard          # the end of the bar is told once, on a press
    game.run_frame()
    press(window, keys.D)
    assert heard[-1] == "Buzzer"


def test_dlss_greyed_when_unavailable(options, window, monkeypatch, heard) -> None:
    monkeypatch.setattr(DisplayManager, "dlss_available", classmethod(lambda cls: False))
    open_tab(options, "General", 1, 7)
    assert not options.row_enabled(options.current_row) and options.message() == "Indisponible sur ce PC"
    press(window, keys.D)
    assert OptionsManager.get("dlss") is False and heard == ["Buzzer"]


# ----- Keys ----- #
def test_each_character_has_its_own_keys(options, window) -> None:
    open_tab(options, "Sora", 0, 4)                 # PULSE
    press(window, keys.E)
    press(window, keys.G)
    assert OptionsManager.get_action_keys("PULSE", "sora") == [keys.G]
    assert "PULSE" not in OptionsManager.get_key_bindings()
    OptionsManager.play_as("sora")
    window.inject_key(keys.G)
    game.run_frame()
    held = EventManager.get_keys()
    OptionsManager.play_as("menu")
    window.inject_key(keys.G, down=False)
    assert held["PULSE"] and "JUMP" not in held


def test_the_menus_do_not_follow_the_keys_of_kael(options, window) -> None:
    OptionsManager.set_action_keys("DOWN", [keys.J])
    press(window, keys.J)
    assert options.row == 0
    press(window, keys.S)
    assert options.row == 1


def test_a_key_of_the_menus_does_one_thing(options, window, heard) -> None:
    open_tab(options, "General", 2, 1)              # DOWN: S becomes the key of UP, that takes S
    press(window, keys.E)
    press(window, keys.W)
    assert OptionsManager.get_action_keys("DOWN", "menu")[0] == keys.W
    assert OptionsManager.get_action_keys("UP", "menu")[0] == keys.S
    options._show(2, 8)                             # ADD: the only key of PREVIOUS cannot be taken away
    press(window, keys.INSERT)
    press(window, keys.PAGE_UP)
    assert OptionsManager.get_action_keys("PREVIOUS", "menu") == [keys.PAGE_UP] and heard[-1] == "Buzzer"


def test_add_and_remove_a_key(options, window, heard) -> None:
    open_tab(options, "Kael", 0, 7)                 # GRAB
    press(window, keys.DELETE)
    assert OptionsManager.get_action_keys("GRAB") == [keys.Q] and heard == ["Buzzer"]     # the last one stays
    press(window, keys.INSERT)
    press(window, keys.G)
    assert OptionsManager.get_action_keys("GRAB") == [keys.Q, keys.G] and options.slot == 1
    press(window, keys.DELETE)
    assert OptionsManager.get_action_keys("GRAB") == [keys.Q]
    assert heard == ["Buzzer", "Decision", "Decision", "Cancel"]


# ----- Gamepad ----- #
def test_remap_gamepad_button(options, window) -> None:
    open_button(options, "Kael", "SPELL")
    press(window, button=GB.A)
    assert options.capturing
    press(window, button=GB.RIGHT_BUMPER)
    assert OptionsManager.get_gamepad_bindings()["SPELL"] == ["RIGHT_BUMPER"]
    assert options.entry == ("RIGHT_BUMPER", "SPELL") and options.page == 1


def test_b_and_escape_can_be_bound(options, window) -> None:
    open_button(options, "Kael", "ACTION")
    press(window, button=GB.A)
    press(window, button=GB.B)
    assert not options.capturing and OptionsManager.get_gamepad_bindings()["ACTION"] == ["B"]
    open_tab(options, "Kael", 0, 6)                 # ACTION
    press(window, keys.E)
    press(window, keys.ESCAPE)
    assert not options.capturing and OptionsManager.get_action_keys("ACTION") == [keys.ESCAPE]


def test_cancel_remap_keeps_binding(options, window) -> None:
    open_button(options, "Kael", "SPELL")
    press(window, button=GB.A)
    press(window, keys.ESCAPE)  # a key cancels a button capture
    assert not options.capturing and OptionsManager.get_gamepad_bindings()["SPELL"] == ["X"]
    press(window, button=GB.A)
    assert options.capturing
    options.update(5.0)  # nothing pressed for 5 s
    assert not options.capturing and OptionsManager.get_gamepad_bindings()["SPELL"] == ["X"]


def test_add_and_remove_a_button(options, window) -> None:
    open_button(options, "Kael", "SPELL")
    press(window, button=GB.Y)
    press(window, button=GB.LEFT_THUMB)
    assert OptionsManager.get_gamepad_bindings()["SPELL"] == ["X", "LEFT_THUMB"]
    assert options.message() == "Sort : X, L3"
    press(window, button=GB.X)
    assert OptionsManager.get_gamepad_bindings()["SPELL"] == ["X"] and options.entry == ("X", "SPELL")


def test_without_a_gamepad_nothing_waits(options, window, monkeypatch, heard) -> None:
    open_button(options, "Sora", "PULSE")
    monkeypatch.setattr(options, "_plugged", lambda: False)
    press(window, keys.E)
    assert not options.capturing and heard == ["Buzzer"] and options.message() == "Aucune manette branchee"


@pytest.mark.parametrize("player", ["kael", "sora", "menu"])
def test_every_button_can_be_reached(player) -> None:
    bindings = {**OptionsManager.defaults()["gamepad_bindings" if player == "kael" else f"{player}_gamepad_bindings"]}
    first = next(iter(bindings))
    bindings[first] = [*bindings[first], "GUIDE"]                   # a button that is not drawn
    found = pad_view.entries(bindings, list(bindings))
    assert len(found) == sum(map(len, bindings.values()))
    seen, left = {found[0]}, [found[0]]
    while left:
        here = left.pop()
        for right, down in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            there = pad_view.step(found, here, right, down)
            if there is not None and there not in seen:
                seen.add(there)
                left.append(there)
    assert seen == set(found)


def test_every_tab_is_drawn(options, window) -> None:
    for name, page in PAGES.items():
        for tab in range(len(page.tabs)):
            for row in (-1, 0):
                open_tab(options, name, tab, row)
                game.run_frame()


# ----- Sounds ----- #
def test_the_sounds_of_the_menus_stay_here(options, monkeypatch) -> None:
    sent: list = []
    monkeypatch.setattr(AudioManager, "on_effect", lambda *effect: sent.append(effect))
    for name in ("Cursor", "Decision", "Cancel", "Buzzer"):
        assert AudioManager.play_menu(name) is not None
    assert sent == []


def test_the_other_menus_answer_too(options, window, heard) -> None:
    SceneManager.change_scene("PauseMenu")
    press(window, keys.S)
    press(window, keys.ESCAPE)
    assert heard == ["Cursor", "Cancel"]


def test_an_entry_that_leads_nowhere_is_refused(options, window, heard) -> None:
    SceneManager.change_scene("MainMenu")
    menu = SceneManager.get_current_scene()
    assert [option for option in menu.options if not menu.enabled(option)] == ["Charger une partie", "Credits"]
    menu.cursor = menu.options.index("Credits")
    press(window, keys.ENTER)
    assert heard == ["Buzzer"] and SceneManager.get_current_scene() is menu


def test_value_labels_tell_false_from_zero() -> None:
    assert (value_label(False), value_label(0), value_label(60)) == ("Non", "illimite", "60")
