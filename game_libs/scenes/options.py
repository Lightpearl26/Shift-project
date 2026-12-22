# -*- coding: utf-8 -*-

"""
game_libs.scenes.options
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 3.0
___________________________________________________________________________________________________
Description:
    This module defines the OptionScene class: Audio, Affichage, Clavier and Manette
    sections described by tables of rows (sliders, choices, key and button bindings).
    Settings the machine cannot run (DLSS, Reflex) are greyed out.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING, Callable, NamedTuple, Optional

# import game_libs
from ..assets_cache import AssetsCache
from ..managers.display import COLORBLIND_MODES, DisplayManager
from ..managers.event import EventManager, KeyState
from ..managers.options import OptionsManager
from ..transitions import FadeIn, FadeOut
from .base import BACKGROUND, FONT_PATH, SELECTED, WHITE, BaseScene

# import logger
from .. import logger

if TYPE_CHECKING:
    from ..rendering.gfx import Gfx

EDITING = (255, 155, 55)
BLACK = (0, 0, 0)
GREY = (55, 55, 55)
DISABLED = (110, 110, 110)
MAX_BINDINGS: int = 3
CAPTURE_TIMEOUT: float = 5.0  # seconds a capture waits before giving up
VALUE_LABELS: dict[str, str] = {"none": "aucun", "protanopia": "protanopie",
                                 "deuteranopia": "deuteranopie", "tritanopia": "tritanopie"}
ACTIONS: dict[str, str] = {"UP": "Haut", "DOWN": "Bas", "LEFT": "Gauche", "RIGHT": "Droite",
                           "JUMP": "Saut", "PAUSE": "Pause", "ACTION": "Action",
                           "GRAB": "Saisir", "SPELL": "Sort", "FUSION": "Fusion"}
SORA_ACTIONS: dict[str, str] = {"UP": "Haut", "DOWN": "Bas", "LEFT": "Gauche", "RIGHT": "Droite", "PULSE": "Impulsion",
                                "PAUSE": "Pause", "ACTION": "Action", "FUSION": "Fusion"}


def value_label(value) -> str:
    """Text of a choice value (False == 0 in Python, so booleans are tested first)."""
    if isinstance(value, bool):
        return "Oui" if value else "Non"
    return "illimite" if value == 0 else VALUE_LABELS.get(value, str(value))


# ----- Row class ----- #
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


SECTIONS: dict[str, list[Row]] = {
    "Audio": [Row("General", "master_volume"), Row("Musique", "bgm_volume"),
              Row("Ambiance", "bgs_volume"), Row("Jingles", "me_volume"),
              Row("Effets", "se_volume")],
    "Affichage": [Row("Plein ecran", "fullscreen", (False, True)),
                  Row("VSync", "vsync", (False, True)),
                  Row("Limite d'images", "fps_cap", (20, 30, 60, 120, 144, 180, 240, 300, 0)),
                  Row("Luminosite", "luminosity"), Row("Contraste", "contrast"),
                  Row("Gamma", "gamma", lo=0.1, hi=3.0, step=0.1),
                  Row("Daltonisme", "colorblind_mode", COLORBLIND_MODES),
                  Row("DLSS", "dlss", (False, True), available=lambda: DisplayManager.dlss_available()),
                  Row("Reflex", "reflex", (False, True),
                      available=lambda: DisplayManager.reflex_available())],
    "Clavier Kael": [Row(label, action) for action, label in ACTIONS.items()],
    "Manette Kael": [Row(label, action) for action, label in ACTIONS.items()],
    "Clavier Sora": [Row(label, action) for action, label in SORA_ACTIONS.items()],
    "Manette Sora": [Row(label, action) for action, label in SORA_ACTIONS.items()],
}
BINDINGS: dict[str, tuple[str, bool]] = {       # section -> whose keys they are, and keyboard or not
    "Clavier Kael": ("kael", True), "Manette Kael": ("kael", False),
    "Clavier Sora": ("sora", True), "Manette Sora": ("sora", False)}


# ----- OptionScene class ----- #
class OptionScene(BaseScene):
    """
    Option scene
    LEFT / RIGHT pick a section, ACTION enters it; there UP / DOWN pick a row and
    LEFT / RIGHT change it, or pick a binding slot in the sections of BINDINGS where Suppr or BACK
    remove the binding and ACTION waits for any key / button (Echap and B included). The
    other device, or CAPTURE_TIMEOUT seconds without input, cancels. PAUSE or GRAB go back.
    """
    def __init__(self) -> None:
        super().__init__("Options")
        self._title_font = self._row_font = None
        self.section: int = 0
        self.row: int = 0
        self.slot: int = 0
        self.in_section: bool = False
        self.capturing: bool = False
        self._capture_left: float = 0.0

    def init(self) -> None:
        self._title_font = AssetsCache.load_font(FONT_PATH, 48)
        self._row_font = AssetsCache.load_font(FONT_PATH, 24)

    def on_enter(self) -> None:
        self.section = self.row = self.slot = 0
        self.in_section = self.capturing = False

    def on_exit(self) -> None:
        OptionsManager.save()

    def update(self, dt: float) -> None:
        self.event_manager.update(dt)
        self._capture_left -= dt
        self.capturing = self.capturing and self._capture_left > 0

    @property
    def _name(self) -> str:
        return list(SECTIONS)[self.section]

    @property
    def _rows(self) -> list[Row]:
        return SECTIONS[self._name]

    @property
    def current_row(self) -> Row:
        """Row under the cursor."""
        return self._rows[self.row]

    @staticmethod
    def row_enabled(row: Row) -> bool:
        """The setting can run on this machine."""
        return row.available is None or row.available()

    # ----- Bindings ----- #
    def _bindings(self, row: Row) -> list:
        """Keys or button names bound to the row's action."""
        player, keyboard = BINDINGS[self._name]
        if keyboard:
            return OptionsManager.get_action_keys(row.key, player)
        return list(OptionsManager.get_gamepad_bindings(player)[row.key])

    def _set_bindings(self, row: Row, bindings: list) -> None:
        player, keyboard = BINDINGS[self._name]
        change = OptionsManager.set_action_keys if keyboard else OptionsManager.set_action_buttons
        change(row.key, bindings, player)

    def _slots(self, row: Row) -> list:
        """Bindings of the row, plus an empty slot to add one while under MAX_BINDINGS."""
        bindings = self._bindings(row)
        return bindings + [None] if len(bindings) < MAX_BINDINGS else bindings

    def _label(self, binding) -> str:
        if binding is None:
            return "+"
        if BINDINGS[self._name][1]:
            return EventManager.key_label(binding)
        return EventManager.button_label(binding)

    # ----- Input ----- #
    def handle_events(self) -> None:
        if self.capturing:
            self._capture(EventManager.last_key_pressed(), EventManager.last_button_pressed())
            return
        keys = {name for name, state in self.event_manager.get_keys().items()
                if state == KeyState.PRESSED}
        delta = ("RIGHT" in keys) - ("LEFT" in keys)
        if "PAUSE" in keys or "GRAB" in keys:
            if self.in_section:
                self.in_section = False
            else:
                self.scene_manager.change_scene(self.scene_manager.get_previous_scene().name,
                                                transition_in=FadeIn(500),
                                                transition_out=FadeOut(500))
        elif not self.in_section:
            self.section = max(0, min(self.section + delta, len(SECTIONS) - 1))
            if "ACTION" in keys:
                self.in_section, self.row, self.slot = True, 0, 0
        elif "UP" in keys or "DOWN" in keys:
            self.row = max(0, min(self.row + ("DOWN" in keys) - ("UP" in keys),
                                  len(self._rows) - 1))
            self.slot = 0
        elif self._name in BINDINGS:
            if (EventManager.last_key_pressed() == EventManager.KEY_DELETE
                    or EventManager.last_button_pressed() == "BACK"):
                self._remove_binding()
            self.slot = max(0, min(self.slot + delta, len(self._slots(self.current_row)) - 1))
            self.capturing, self._capture_left = "ACTION" in keys, CAPTURE_TIMEOUT
        elif delta and self.row_enabled(self.current_row):
            self._edit(self.current_row, delta)

    def _edit(self, row: Row, delta: int) -> None:
        """Move a setting one step."""
        value = OptionsManager.get(row.key)
        if row.choices is not None:
            index = row.choices.index(value) + delta
            value = row.choices[max(0, min(index, len(row.choices) - 1))]
        else:
            value = round(max(row.lo, min(value + delta * row.step, row.hi)), 2)
        getattr(OptionsManager, f"set_{row.key}")(value)
        logger.info(f"[OptionScene] {row.key} set to {value}")

    def _capture(self, key: int | None, button: str | None) -> None:
        """Bind the captured key / button to the selected slot; the other device cancels."""
        binding, other = (key, button) if BINDINGS[self._name][1] else (button, key)
        if binding is not None:
            bindings = self._bindings(self.current_row)
            bindings[self.slot:self.slot + 1] = [binding]
            self._set_bindings(self.current_row, bindings)
        self.capturing = binding is None and other is None

    def _remove_binding(self) -> None:
        """Remove the selected binding, keeping at least one per action."""
        bindings = self._bindings(self.current_row)
        if self.slot < len(bindings) and len(bindings) > 1:
            bindings.pop(self.slot)
            self._set_bindings(self.current_row, bindings)

    # ----- Rendering ----- #
    def render(self, gfx: Gfx) -> None:
        width, height = gfx.size
        top = height // 5
        gfx.draw_rect((0, 0, width, top), BACKGROUND)
        gfx.draw_rect((0, top, width, height - top), BLACK)
        gfx.draw_text(self._title_font, "Options", 10, 10)
        for i, name in enumerate(SECTIONS):
            color = (EDITING if self.in_section else SELECTED) if i == self.section else WHITE
            gfx.draw_text(self._title_font, name, 40 + i * (width - 40) // len(SECTIONS), top - 60, color)
        bindings = self._name in BINDINGS
        for i, row in enumerate(self._rows):
            y = top + 80 + i * 70
            current = self.in_section and i == self.row
            enabled = self.row_enabled(row)
            color = SELECTED if current else WHITE if enabled else DISABLED
            gfx.draw_text(self._title_font, row.label, 100, y, color)
            if bindings:
                for k, binding in enumerate(self._slots(row)):
                    selected = current and k == self.slot
                    label = ">   <" if selected and self.capturing else self._label(binding)
                    self._box(gfx, (width // 3 + k * 250, y, 192, 48), label, selected)
                continue
            value = OptionsManager.get(row.key)
            if row.choices is not None:
                self._box(gfx, (width - 292, y, 192, 48), value_label(value), current,
                          enabled)
                continue
            frac = (value - row.lo) / (row.hi - row.lo)
            gfx.draw_rect((width // 3, y + 23, width // 2, 2), WHITE)
            gfx.draw_rect((width // 3 + frac * width // 2 - 10, y, 20, 48), SELECTED)
            text = str(round(value * 100)) if row.hi == 1.0 else f"{value:.1f}"
            gfx.draw_text(self._row_font, text, width - 300, y + 12, max_width=200, align="right")

    def _box(self, gfx: Gfx, rect: tuple[int, int, int, int], text: str, selected: bool,
             enabled: bool = True) -> None:
        """Box with centred text and a coloured border (grey when disabled)."""
        x, y, w, h = rect
        gfx.draw_rect(rect, WHITE if enabled else DISABLED)
        gfx.draw_rect(rect, SELECTED if selected else GREY, thickness=2)
        gfx.draw_text(self._row_font, text, x + w / 2, y + h / 2, BLACK, center=True)
