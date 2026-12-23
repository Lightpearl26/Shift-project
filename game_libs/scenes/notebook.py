# -*- coding: utf-8 -*-

"""
game_libs.scenes.notebook
___________________________________________________________________________________________________
Description:
    The notebook, opened from the pause: the story objects found. Kael reads them, Sora sees signs.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING

# import game_libs
from ..assets_cache import AssetsCache
from ..managers.audio import AudioManager
from ..managers.event import EventManager, KeyState
from ..notebook import Entry
from ..rendering.menu_motion import Look, MenuMotion
from ..rendering.menu_view import AMBER, FAINT, INK, TEAL, WHITE, draw_backdrop, draw_entry, draw_hints, draw_panel
from ..rendering.reading_view import draw_signs, pages, rows_of
from ..transitions import light
from .base import FONT_PATH, BaseScene

if TYPE_CHECKING:
    from ..rendering.gfx import Gfx

LIST = (90, 220, 560)               # left, top, width
ROW, SHOWN = 62, 11                 # height of a title, and how many are seen
PAGE = (690, 220, 1140, 11 * 62 - 8)
PAD, LINES = 40, 14                 # of the text on the right


class NotebookScene(BaseScene):
    """
    NotebookScene object: UP / DOWN choose an object, LEFT / RIGHT turn its pages, BACK leaves.
    """

    def __init__(self) -> None:
        super().__init__("Notebook")
        self._big = self._font = self._small = None
        self.entries: list[Entry] = []
        self.missing: int = 0
        self.cursor: int = 0
        self.page: int = 0
        self.motion = MenuMotion()

    def init(self) -> None:
        self._big, self._font, self._small = (AssetsCache.load_font(FONT_PATH, size) for size in (64, 32, 24))

    def on_enter(self) -> None:
        """Show the notebook of the game that is paused; what was found last is chosen."""
        paused = self.scene_manager.get_scene(self.scene_manager.get_scene("PauseMenu").paused)
        session = getattr(paused, "session", None)
        self.entries, self.missing = session.story() if session is not None else ([], 0)
        self.cursor, self.page = max(0, len(self.entries) - 1), 0
        self.motion.restart()

    def on_exit(self) -> None:
        return

    def update(self, dt: float) -> None:
        self.event_manager.update(dt)
        self.motion.update(dt, self.cursor, len(self.entries))

    @property
    def pages(self) -> int:
        """Of the object that is chosen."""
        text = self.entries[self.cursor][1] if self.entries else ""
        return len(pages(text, PAGE[2] - 2 * PAD, LINES)) if isinstance(text, str) and text.strip() else 1

    def handle_events(self) -> None:
        keys = {name for name, state in self.event_manager.get_keys().items() if state == KeyState.PRESSED}
        down, turn = ("DOWN" in keys) - ("UP" in keys), ("RIGHT" in keys) - ("LEFT" in keys)
        if "BACK" in keys:
            AudioManager.play_menu("Cancel")
            self.scene_manager.change_scene("PauseMenu", **light())
        elif down and len(self.entries) > 1:
            self.cursor, self.page = (self.cursor + down) % len(self.entries), 0
            AudioManager.play_menu("Cursor")
        elif turn and 0 <= self.page + turn < self.pages:
            self.page += turn
            AudioManager.play_menu("Cursor")

    # ----- Drawing ----- #
    def render(self, gfx: Gfx) -> None:
        draw_backdrop(gfx, self.motion.time)
        gfx.draw_text(self._big, "CARNET", 90, 60, WHITE)
        gfx.draw_text(self._small, self.count(), 92, 150, FAINT)
        first = max(0, min(self.cursor - SHOWN // 2, len(self.entries) - SHOWN))
        for row, (title, _, kept) in enumerate(self.entries[first:first + SHOWN]):
            self._draw_title(gfx, title, LIST[1] + row * ROW, first + row == self.cursor,
                             self.motion.look(first + row))
        draw_panel(gfx, PAGE)
        if self.entries:
            self._draw_page(gfx, *self.entries[self.cursor])
        else:
            gfx.draw_text(self._font, "Rien pour l'instant : l'histoire se cache dans les niveaux.",
                          PAGE[0] + PAD, PAGE[1] + PAD, FAINT)
        hints = [(("UP", "DOWN"), "Choisir"), (("LEFT", "RIGHT"), "Page"), (("BACK",), "Retour")]
        draw_hints(gfx, self._small, [([EventManager.label_of(action, EventManager.pad_in_use) for action in actions], text)
                                      for actions, text in hints if text != "Page" or self.pages > 1])

    def count(self) -> str:
        """How many are found and missing."""
        number, left = len(self.entries), self.missing
        found = f"{number} trouve{'s' if number > 1 else ''}" if number else "Aucun trouve"
        return f"{found}, {left} manquant{'s' if left > 1 else ''}" if left else f"{found}, aucun ne manque"

    def _draw_title(self, gfx: Gfx, title: object, top: int, on: bool, look: Look) -> None:
        left, _, width = LIST
        text = self._font.wrap(title, width - 60)[0] if isinstance(title, str) else ""
        color = AMBER if isinstance(title, str) else TEAL
        left, *_ = draw_entry(gfx, self._font, (left, top, width, ROW - 8), text, on, color, look=look)
        if not text:
            draw_signs(gfx, rows_of(title, width - 60)[:1], left + 30, top + 19, INK if on else TEAL)

    def _draw_page(self, gfx: Gfx, title: object, text: object, kept: bool) -> None:
        left, top, width, height = PAGE
        inside = width - 2 * PAD
        if not kept:
            gfx.draw_text(self._small, "Garde a la fin du niveau : le recommencer le perd.", left + PAD,
                          top + height - 44, FAINT)
        if not isinstance(text, str):
            draw_signs(gfx, rows_of(text, inside, 30)[:LINES], left + PAD, top + PAD, TEAL, 30, 40)
            return
        found = pages(text, inside, LINES) if text.strip() else ("",)
        gfx.draw_text(AssetsCache.load_font(FONT_PATH, 36), found[min(self.page, len(found) - 1)], left + PAD, top + PAD, WHITE)
        if len(found) > 1:
            gfx.draw_text(self._small, f"{self.page + 1} / {len(found)}", left + width - 90, top + height - 44, FAINT)
