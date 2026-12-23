# -*- coding: utf-8 -*-

"""
game_libs.scenes.options
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 4.0
___________________________________________________________________________________________________
Description:
    This module defines the OptionScene class: three pages (General, Kael, Sora), each with tabs.
    A tab is a table of rows (sliders, choices), or the keys or the gamepad of a character or of
    the menus. Settings the machine cannot run (DLSS, Reflex) are greyed out.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from os.path import join
from typing import TYPE_CHECKING, Callable, NamedTuple, Optional

# import game_libs
from .. import config
from ..assets_cache import AssetsCache
from ..managers.audio import AudioManager
from ..managers.display import COLORBLIND_MODES, DisplayManager
from ..managers.event import EventManager, KeyState
from ..managers.options import OptionsManager
from ..rendering import pad_view
from ..rendering.key_cap import SIDE, draw_key, key_width
from ..rendering.menu_motion import Look, MenuMotion
from ..rendering.menu_scene import draw_glow
from ..rendering.menu_view import (AMBER, BAND, DISABLED, EDGE, FAINT, STONE, TEAL, VIOLET, WHITE, draw_backdrop, draw_entry,
                                   draw_hints)
from ..transitions import light
from .base import FONT_PATH, BaseScene

# import logger
from .. import logger

if TYPE_CHECKING:
    from ..rendering.gfx import Gfx

PANEL: tuple[int, int, int, int] = (460, 190, 1370, 760)
LEFT: int = 510                 # of the rows
MIDDLE: int = 940               # of what they hold
BARS: int = 20                  # pieces of a slider
MAX_BINDINGS: int = 3
CAPTURE_TIMEOUT: float = 5.0    # seconds a capture waits before giving up
HOLD, REPEAT = 0.4, 0.07        # s before a direction that stays down repeats, then between two times
VALUE_LABELS: dict[str, str] = {"none": "aucun", "protanopia": "protanopie",
                                 "deuteranopia": "deuteranopie", "tritanopia": "tritanopie"}
KAEL_ACTIONS: dict[str, str] = {"UP": "Haut", "DOWN": "Bas", "LEFT": "Gauche", "RIGHT": "Droite",
                                "JUMP": "Saut", "PAUSE": "Pause", "ACTION": "Action",
                                "GRAB": "Saisir", "SPELL": "Sort", "FUSION": "Fusion"}
SORA_ACTIONS: dict[str, str] = {"UP": "Haut", "DOWN": "Bas", "LEFT": "Gauche", "RIGHT": "Droite", "PULSE": "Impulsion",
                                "PAUSE": "Pause", "ACTION": "Action", "FUSION": "Fusion"}
MENU_ACTIONS: dict[str, str] = {"UP": "Haut", "DOWN": "Bas", "LEFT": "Gauche", "RIGHT": "Droite", "ACTION": "Valider",
                                "BACK": "Retour", "PREVIOUS": "Page avant", "NEXT": "Page apres", "ADD": "Ajouter",
                                "REMOVE": "Enlever"}


def value_label(value) -> str:
    """Text of a choice value (False == 0 in Python, so booleans are tested first)."""
    if isinstance(value, bool):
        return "Oui" if value else "Non"
    return "illimite" if value == 0 else VALUE_LABELS.get(value, str(value))


# ----- Row and Tab classes ----- #
class Row(NamedTuple):
    """
    One setting: its label, its OptionsManager key (or action), then either the values it
    cycles through (choices) or the bounds and step of a slider, and what it needs to run.
    """
    label: str
    key: str
    choices: Optional[tuple] = None
    lo: float = 0.0
    hi: float = 1.0
    step: float = 0.05
    available: Optional[Callable[[], bool]] = None


class Tab(NamedTuple):
    """A tab of a page: its rows and, when they are actions, whose they are and on what they are pressed."""
    label: str
    rows: list[Row]
    player: str = ""
    pad: bool = False


class Page(NamedTuple):
    """A page, its colour, and the picture beside its name."""
    color: tuple[int, int, int]
    tabs: list[Tab]
    picture: str = ""


def controls(actions: dict[str, str], player: str) -> list[Tab]:
    """The two tabs of the keys of a player."""
    rows = [Row(label, action) for action, label in actions.items()]
    return [Tab("Clavier", rows, player), Tab("Manette", rows, player, pad=True)]


PAGES: dict[str, Page] = {
    "General": Page(VIOLET, [
        Tab("Son", [Row("General", "master_volume"), Row("Musique", "bgm_volume"),
                    Row("Ambiance", "bgs_volume"), Row("Jingles", "me_volume"),
                    Row("Effets", "se_volume")]),
        Tab("Image", [Row("Plein ecran", "fullscreen", (False, True)),
                      Row("VSync", "vsync", (False, True)),
                      Row("Limite d'images", "fps_cap", (20, 30, 60, 120, 144, 180, 240, 300, 0)),
                      Row("Luminosite", "luminosity"), Row("Contraste", "contrast"),
                      Row("Gamma", "gamma", lo=0.1, hi=3.0, step=0.1),
                      Row("Daltonisme", "colorblind_mode", COLORBLIND_MODES),
                      Row("DLSS", "dlss", (False, True), available=lambda: DisplayManager.dlss_available()),
                      Row("Reflex", "reflex", (False, True),
                          available=lambda: DisplayManager.reflex_available())]),
        *(tab._replace(label=f"{tab.label} des menus") for tab in controls(MENU_ACTIONS, "menu"))]),
    "Kael": Page(AMBER, controls(KAEL_ACTIONS, "kael"), "heros.png"),
    "Sora": Page(TEAL, controls(SORA_ACTIONS, "sora"), "acolyte.png"),
}


# ----- OptionScene class ----- #
class OptionScene(BaseScene):
    """
    Option scene
    PREVIOUS / NEXT change the page. UP / DOWN pick a row, or the line of the tabs above the first
    one; LEFT / RIGHT change it. In the keys and the gamepad they pick a binding, that ACTION
    replaces by any key / button, REMOVE takes off and ADD completes. The other device, or
    CAPTURE_TIMEOUT seconds without input, cancels. BACK leaves.
    """
    def __init__(self) -> None:
        super().__init__("Options")
        self._big = self._font = self._middle = self._small = None
        self.page: int = 0
        self.motion = MenuMotion()                      # of the names of the pages
        self.tab: int = 0
        self.row: int = 0                               # -1: the line of the tabs
        self.slot: int = 0
        self.entry: Optional[pad_view.Entry] = None     # what is chosen on the gamepad
        self.capturing: bool = False
        self._adding: bool = False
        self._capture_left: float = 0.0
        self._held: str = ""                            # the direction that stays down
        self._wait: float = 0.0                         # before it repeats

    def init(self) -> None:
        self._big, self._font, self._middle, self._small = (
            AssetsCache.load_font(FONT_PATH, size) for size in (64, 32, 28, 24))

    def on_enter(self) -> None:
        self.capturing, self._held = False, ""
        self.motion.restart()
        self._open(0)

    def on_exit(self) -> None:
        OptionsManager.save()

    def _open(self, page: int) -> None:
        """Show a page; that of a character opens on what the player has in hands."""
        self.page = page
        self._show(int(EventManager.pad_in_use) if len(self._page.tabs) == 2 else 0)

    def _show(self, tab: int, row: int = 0) -> None:
        self.tab, self.row, self.slot = tab, row, 0
        found = self.entries
        self.entry = found[0] if found else None

    def update(self, dt: float) -> None:
        self.event_manager.update(dt)
        self.motion.update(dt, self.page, len(PAGES))
        self._capture_left -= dt
        self.capturing = self.capturing and self._capture_left > 0
        keys = self.event_manager.get_keys()
        held = next((name for name in ("UP", "DOWN", "LEFT", "RIGHT") if keys.get(name)), "")
        self._wait = self._wait - dt if held == self._held else HOLD
        self._held = held

    @property
    def _page(self) -> Page:
        return list(PAGES.values())[self.page]

    @property
    def current_tab(self) -> Tab:
        """Tab that is shown."""
        return self._page.tabs[self.tab]

    @property
    def current_row(self) -> Row:
        """Row under the cursor."""
        tab = self.current_tab
        if tab.pad:
            return next(row for row in tab.rows if row.key == self.entry[1])
        return tab.rows[max(0, self.row)]

    @property
    def entries(self) -> list[pad_view.Entry]:
        """What the gamepad of this tab does."""
        tab = self.current_tab
        if not tab.pad:
            return []
        return pad_view.entries(OptionsManager.get_gamepad_bindings(tab.player), [row.key for row in tab.rows])

    @staticmethod
    def row_enabled(row: Row) -> bool:
        """The setting can run on this machine."""
        return row.available is None or row.available()

    # ----- Bindings ----- #
    def _bindings(self, action: str) -> list:
        """Keys or button names bound to an action."""
        tab = self.current_tab
        if tab.pad:
            return list(OptionsManager.get_gamepad_bindings(tab.player)[action])
        return list(OptionsManager.get_action_keys(action, tab.player))

    def _set_bindings(self, action: str, bindings: list) -> None:
        tab = self.current_tab
        change = OptionsManager.set_action_buttons if tab.pad else OptionsManager.set_action_keys
        change(action, bindings, tab.player)

    def _slots(self, row: Row) -> list:
        """Bindings of the row, plus an empty slot to add one while under MAX_BINDINGS."""
        bindings = self._bindings(row.key)
        return bindings + [None] if len(bindings) < MAX_BINDINGS else bindings

    def _label(self, binding) -> str:
        if binding is None:
            return "+"
        return EventManager.button_label(binding) if self.current_tab.pad else EventManager.key_label(binding)

    # ----- Input ----- #
    def handle_events(self) -> None:
        if self.capturing:
            self._capture(EventManager.last_key_pressed(), EventManager.last_button_pressed())
            return
        keys = {name for name, state in self.event_manager.get_keys().items()
                if state == KeyState.PRESSED}
        first = bool(keys)
        if not keys and self._held and self._wait <= 0:
            keys, self._wait = {self._held}, REPEAT
        turn, right = ("NEXT" in keys) - ("PREVIOUS" in keys), ("RIGHT" in keys) - ("LEFT" in keys)
        down = ("DOWN" in keys) - ("UP" in keys)
        if "BACK" in keys:
            AudioManager.play_menu("Cancel")
            self.scene_manager.change_scene(self.scene_manager.get_previous_scene().name,
                                            **light())
        elif turn:
            self._open((self.page + turn) % len(PAGES))
            AudioManager.play_menu("Cursor")
        elif self.row < 0:
            tab = max(0, min(self.tab + right, len(self._page.tabs) - 1))
            if tab != self.tab:
                self._show(tab, row=-1)
                AudioManager.play_menu("Cursor")
            elif down > 0 or "ACTION" in keys:
                self.row = 0
                AudioManager.play_menu("Cursor")
        elif self.current_tab.pad:
            self._handle_pad(keys, right, down)
        elif down:
            row = max(-1, min(self.row + down, len(self.current_tab.rows) - 1))
            if row != self.row:
                self.row, self.slot = row, 0
                AudioManager.play_menu("Cursor")
        elif self.current_tab.player:
            slot = max(0, min(self.slot + right, len(self._slots(self.current_row)) - 1))
            if slot != self.slot:
                self.slot = slot
                AudioManager.play_menu("Cursor")
            self._handle_binding(keys)
        elif right or "ACTION" in keys:
            self._edit(self.current_row, right, first)

    def _handle_pad(self, keys: set[str], right: int, down: int) -> None:
        if right or down:
            entry = pad_view.step(self.entries, self.entry, right, down)
            if entry is not None:
                self.entry = entry
                AudioManager.play_menu("Cursor")
            elif down < 0:
                self.row = -1
                AudioManager.play_menu("Cursor")
            return
        self.slot = self._bindings(self.entry[1]).index(self.entry[0])
        self._handle_binding(keys)

    def _handle_binding(self, keys: set[str]) -> None:
        """Replace, add or remove the chosen binding."""
        bindings = self._bindings(self.current_row.key)
        if "REMOVE" in keys:
            if self.slot < len(bindings) and len(bindings) > 1:     # an action keeps at least one
                bindings.pop(self.slot)
                self._set_bindings(self.current_row.key, bindings)
                self.slot = min(self.slot, len(bindings) - 1)
                self._follow(bindings)
                AudioManager.play_menu("Cancel")
            else:
                AudioManager.play_menu("Buzzer")
        elif "ACTION" in keys or "ADD" in keys:
            adding = "ADD" in keys
            if adding and len(bindings) >= MAX_BINDINGS or self.current_tab.pad and not self._plugged():
                AudioManager.play_menu("Buzzer")
                return
            self.capturing, self._capture_left, self._adding = True, CAPTURE_TIMEOUT, adding
            AudioManager.play_menu("Decision")

    @staticmethod
    def _plugged() -> bool:
        return EventManager.window.gamepad(0).connected

    def _follow(self, bindings: list) -> None:
        """Stay on the same action, on the gamepad."""
        if self.current_tab.pad:
            self.entry = (bindings[self.slot], self.entry[1])

    def _edit(self, row: Row, delta: int, first: bool) -> None:
        """Move a setting one step; without a direction, take the next choice."""
        value = OptionsManager.get(row.key)
        if row.choices is None:
            new = round(max(row.lo, min(value + delta * row.step, row.hi)), 2)
        elif delta:
            new = row.choices[max(0, min(row.choices.index(value) + delta, len(row.choices) - 1))]
        else:
            new = row.choices[(row.choices.index(value) + 1) % len(row.choices)]
        if not self.row_enabled(row) or new == value:
            if first and (delta or row.choices is not None):        # once, not while it stays down
                AudioManager.play_menu("Buzzer")
            return
        getattr(OptionsManager, f"set_{row.key}")(new)
        AudioManager.play_menu("Cursor")
        logger.info(f"[OptionScene] {row.key} set to {new}")

    def _capture(self, key: int | None, button: str | None) -> None:
        """Bind the captured key / button to the chosen slot; the other device cancels."""
        binding, other = (button, key) if self.current_tab.pad else (key, button)
        if binding is not None:
            AudioManager.play_menu("Decision" if self._bind(binding) else "Buzzer")
        elif other is not None:
            AudioManager.play_menu("Cancel")
        self.capturing = binding is None and other is None

    def _bind(self, binding) -> bool:
        """Give a key or a button to the action. In the menus, the action that had it takes the old one."""
        action = self.current_row.key
        bindings = self._bindings(action)
        slot = len(bindings) if self._adding else self.slot
        old = bindings[slot] if slot < len(bindings) else None
        if binding in bindings:
            self.slot = bindings.index(binding)
            self._follow(bindings)
            return True
        if self.current_tab.player == "menu":
            for row in self.current_tab.rows:
                others = self._bindings(row.key)
                if binding in others:
                    if old is None and len(others) == 1:
                        return False
                    others[others.index(binding):others.index(binding) + 1] = [] if old is None else [old]
                    self._set_bindings(row.key, others)
        bindings[slot:slot + 1] = [binding]
        self._set_bindings(action, bindings)
        self.slot = slot
        self._follow(bindings)
        return True

    # ----- Rendering ----- #
    def render(self, gfx: Gfx) -> None:
        color, tab = self._page.color, self.current_tab
        draw_backdrop(gfx, self.motion.time)
        gfx.draw_text(self._big, "OPTIONS", 90, 70, WHITE)
        for i, (name, page) in enumerate(PAGES.items()):
            self._draw_page(gfx, PANEL[1] + i * 104, name, page, i == self.page, self.motion.look(i))
        gfx.draw_rect(PANEL, STONE)
        gfx.draw_rect(PANEL, (*color, 255), thickness=2)
        self._draw_tabs(gfx, color)
        if tab.pad:
            names = {row.key: row.label for row in tab.rows}
            pad_view.draw_pad(gfx, self.entries, names, self.entry if self.row >= 0 else None, color, self._middle)
        else:
            pitch = min(96, 600 // len(tab.rows))
            for i, row in enumerate(tab.rows):
                self._draw_row(gfx, PANEL[1] + 105 + i * pitch, pitch, row, i == self.row, color)
        gfx.draw_text(self._middle, self.message(), PANEL[0] + PANEL[2] // 2, PANEL[1] + PANEL[3] - 34, color, center=True)
        self._draw_hints(gfx)

    def message(self) -> str:
        """What to know about what is chosen."""
        tab = self.current_tab
        if self.row < 0 or not tab.player:
            return "" if self.row < 0 or self.row_enabled(self.current_row) else "Indisponible sur ce PC"
        if self.capturing:
            return f"{'Appuyez sur un bouton' if tab.pad else 'Appuyez sur une touche'} pour : {self.current_row.label}"
        if not tab.pad:
            return ""
        if not self._plugged():
            return "Aucune manette branchee"
        return f"{self.current_row.label} : {', '.join(map(self._label, self._bindings(self.current_row.key)))}"

    def _draw_page(self, gfx: Gfx, top: int, name: str, page: Page, on: bool, look: Look) -> None:
        """The name of a page, on the left."""
        rect = (90, top, 330, 84)
        left, *_ = draw_entry(gfx, self._font, rect, name, on, page.color, look=look)
        if page.picture:
            image = AssetsCache.load_image(join(config.SPRITES_FOLDER, page.picture))
            if page.picture == "acolyte.png":
                draw_glow(gfx, left + 274, top + 42, 40, TEAL, 0.5 * look.shown)
            gfx.draw_image(image, left + 250, top + 18, src=(0, 0, 48, 48), alpha=look.shown)

    def _draw_tabs(self, gfx: Gfx, color: tuple[int, int, int]) -> None:
        left, top = LEFT, PANEL[1] + 28
        for i, tab in enumerate(self._page.tabs):
            width, on = round(gfx.measure_text(self._font, tab.label)[0]), i == self.tab
            if on and self.row < 0:
                gfx.draw_rect((left - 14, top - 10, width + 28, 52), BAND)
            gfx.draw_text(self._font, tab.label, left, top, color if on else FAINT)
            if on:
                gfx.draw_rect((left, top + 38, width, 4), (*color, 255))
            left += width + 60

    def _draw_row(self, gfx: Gfx, top: int, pitch: int, row: Row, on: bool, color: tuple[int, int, int]) -> None:
        enabled, middle = self.row_enabled(row), top + pitch // 2
        light = color if on and enabled else WHITE if enabled else DISABLED
        if on:
            gfx.draw_rect((PANEL[0] + 20, top + 2, PANEL[2] - 40, pitch - 4), BAND)
        gfx.draw_text(self._font, row.label, LEFT, middle - 14, light)
        if self.current_tab.player:
            left = MIDDLE
            for i, binding in enumerate(self._slots(row)):
                chosen = on and i == self.slot
                if binding is None and not on:          # the empty place is only shown where it can be used
                    continue
                waits = self.capturing and on and i == (len(self._bindings(row.key)) if self._adding else self.slot)
                label = "..." if waits else self._label(binding)
                draw_key(gfx, label, left, middle - SIDE // 2, (*light, 255), filled=chosen)
                left += key_width(label) + 14
            return
        value = OptionsManager.get(row.key)
        if row.choices is not None:
            index = row.choices.index(value)
            gfx.draw_text(self._font, value_label(value), MIDDLE + 220, middle, light, center=True)
            for sign, left, there in (("<", MIDDLE, index > 0), (">", MIDDLE + 440, index < len(row.choices) - 1)):
                gfx.draw_text(self._big, sign, left, middle, light if there and enabled else DISABLED, center=True)
            return
        full = round((value - row.lo) / (row.hi - row.lo) * BARS)
        for i in range(BARS):
            gfx.draw_rect((MIDDLE - 10 + i * 36, middle - 17, 28, 34), (*light, 255) if i < full else EDGE)
        text = str(round(value * 100)) if row.hi == 1.0 else f"{value:.1f}"
        gfx.draw_text(self._font, text, MIDDLE + BARS * 36 + 20, middle - 14, light)

    def _draw_hints(self, gfx: Gfx) -> None:
        """What to press, at the bottom, with the keys of the menus."""
        hints = [(("ACTION",), "Changer"), (("PREVIOUS", "NEXT"), "Page"), (("BACK",), "Retour")]
        if self.current_tab.player:
            hints[1:1] = [(("ADD",), "Ajouter"), (("REMOVE",), "Enlever")]
        draw_hints(gfx, self._small, [([EventManager.label_of(action, EventManager.pad_in_use) for action in actions], text)
                                      for actions, text in hints])
