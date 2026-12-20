# -*- coding: utf-8 -*-

"""
game_libs.scenes.options
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 2.0
___________________________________________________________________________________________________
Description:
    This module defines the OptionScene class: sections of settings (sliders, toggles,
    choices) and key remapping, described by tables of rows.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING, NamedTuple, Optional

# import game_libs
from ..assets_cache import AssetsCache
from ..managers.display import COLORBLIND_MODES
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
MAX_KEYS: int = 3


# ----- Row class ----- #
class Row(NamedTuple):
    """
    One setting: its label, its OptionsManager key, then either the values it cycles
    through (choices) or the bounds and step of a slider.
    """
    label: str
    key: str
    choices: Optional[tuple] = None
    lo: float = 0.0
    hi: float = 1.0
    step: float = 0.05


SECTIONS: dict[str, list[Row]] = {
    "Audio": [Row("Master", "master_volume"), Row("BGM", "bgm_volume"),
              Row("BGS", "bgs_volume"), Row("ME", "me_volume"), Row("SE", "se_volume")],
    "Video": [Row("Fullscreen", "fullscreen", (False, True)),
              Row("VSync", "vsync", (False, True)),
              Row("Framerate", "fps_cap", (20, 30, 60, 120, 144, 180, 240, 300, 0)),
              Row("Luminosity", "luminosity"), Row("Contrast", "contrast"),
              Row("Gamma", "gamma", lo=0.1, hi=3.0, step=0.1),
              Row("Colorblind Mode", "colorblind_mode", COLORBLIND_MODES)],
    "Controls": [Row(action, action) for action in
                 ("UP", "DOWN", "LEFT", "RIGHT", "JUMP", "PAUSE", "ACTION", "GRAB", "SPELL",
                  "FUSION")],
}


def _value_label(value) -> str:
    """Text of a choice value."""
    if isinstance(value, bool):
        return "On" if value else "Off"
    return "unlimited" if value == 0 else str(value)


# ----- OptionScene class ----- #
class OptionScene(BaseScene):
    """
    Option scene
    LEFT / RIGHT pick a section, ACTION enters it; there UP / DOWN pick a row and
    LEFT / RIGHT change it (or pick a key slot, ACTION then captures a key: Échap cancels,
    Suppr removes the key). PAUSE goes back.
    """
    def __init__(self) -> None:
        super().__init__("Options")
        self._title_font = self._row_font = None
        self.section: int = 0
        self.row: int = 0
        self.slot: int = 0
        self.in_section: bool = False
        self.capturing: bool = False

    def init(self) -> None:
        self._title_font = AssetsCache.load_font(FONT_PATH, 48)
        self._row_font = AssetsCache.load_font(FONT_PATH, 24)

    def on_enter(self) -> None:
        self.in_section = self.capturing = False

    def on_exit(self) -> None:
        OptionsManager.save()

    def update(self, dt: float) -> None:
        self.event_manager.update(dt)

    @property
    def _rows(self) -> list[Row]:
        return list(SECTIONS.values())[self.section]

    @property
    def _controls(self) -> bool:
        return list(SECTIONS)[self.section] == "Controls"

    # ----- Input ----- #
    def handle_events(self) -> None:
        if self.capturing:
            self._capture(EventManager.last_key_pressed())
            return
        keys = {name for name, state in self.event_manager.get_keys().items()
                if state == KeyState.PRESSED}
        delta = ("RIGHT" in keys) - ("LEFT" in keys)
        if "PAUSE" in keys:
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
        elif self._controls:
            self.slot = max(0, min(self.slot + delta, len(self._slots(self._rows[self.row])) - 1))
            self.capturing = "ACTION" in keys
        elif delta:
            self._edit(self._rows[self.row], delta)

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

    def _capture(self, code: int | None) -> None:
        """Bind the captured key to the selected slot."""
        if code is None:
            return
        self.capturing = False
        action = self._rows[self.row].key
        keys = OptionsManager.get_action_keys(action)
        if code == EventManager.KEY_DELETE:
            if self.slot < len(keys) and len(keys) > 1:
                keys.pop(self.slot)
        elif code != EventManager.KEY_CANCEL:
            keys[self.slot:self.slot + 1] = [code]
        OptionsManager.set_action_keys(action, keys)

    @staticmethod
    def _slots(row: Row) -> list[int | None]:
        """Keys of an action, plus an empty slot to add one while under MAX_KEYS."""
        keys = OptionsManager.get_action_keys(row.key)
        return keys + [None] if len(keys) < MAX_KEYS else keys

    # ----- Rendering ----- #
    def render(self, gfx: Gfx) -> None:
        width, height = gfx.size
        top = height // 5
        gfx.draw_rect((0, 0, width, top), BACKGROUND)
        gfx.draw_rect((0, top, width, height - top), BLACK)
        gfx.draw_text(self._title_font, "Options", 10, 10)
        for i, name in enumerate(SECTIONS):
            color = (EDITING if self.in_section else SELECTED) if i == self.section else WHITE
            gfx.draw_text(self._title_font, name, (i + 1) * width // 4, top - 60, color)
        for i, row in enumerate(self._rows):
            y = top + 100 + i * 70
            current = self.in_section and i == self.row
            gfx.draw_text(self._title_font, row.label, 100, y, SELECTED if current else WHITE)
            if self._controls:
                for k, key in enumerate(self._slots(row)):
                    selected = current and k == self.slot
                    label = (">   <" if selected and self.capturing
                             else "+" if key is None else EventManager.key_label(key))
                    self._box(gfx, (width // 3 + k * 250, y, 192, 48), label, selected)
                continue
            value = OptionsManager.get(row.key)
            if row.choices is not None:
                self._box(gfx, (width - 292, y, 192, 48), _value_label(value), True)
                continue
            frac = (value - row.lo) / (row.hi - row.lo)
            gfx.draw_rect((width // 3, y + 23, width // 2, 2), WHITE)
            gfx.draw_rect((width // 3 + frac * width // 2 - 10, y, 20, 48), SELECTED)
            text = str(round(value * 100)) if row.hi == 1.0 else f"{value:.1f}"
            gfx.draw_text(self._row_font, text, width - 300, y + 12, max_width=200, align="right")

    def _box(self, gfx: Gfx, rect: tuple[int, int, int, int], text: str, selected: bool) -> None:
        """White box with centred text and a coloured border."""
        x, y, w, h = rect
        gfx.draw_rect(rect, WHITE)
        gfx.draw_rect(rect, SELECTED if selected else GREY, thickness=2)
        gfx.draw_text(self._row_font, text, x + w / 2, y + h / 2, BLACK, center=True)
