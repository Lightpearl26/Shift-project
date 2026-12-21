# -*- coding: utf-8 -*-

"""
game_libs.dialog.runtime
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 2.0
___________________________________________________________________________________________________
Description:
    Simple runtime for auto-advancing dialogs during gameplay, drawn as a box with the text
    typed character by character.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

from __future__ import annotations
from typing import TYPE_CHECKING, Callable, Optional
from os.path import join

from .. import config, logger
from ..assets_cache import AssetsCache
from .component import Dialog, DialogParagraph, DialogOption, DialogGoto

if TYPE_CHECKING:
    from ..rendering.gfx import Gfx

MAX_LINES: int = 4
READING_TIME: float = 0.5       # left at the end of a line longer to type than its usual time


class DialogRuntime:
    """Runtime that auto-advances dialog paragraphs without choices."""

    def __init__(
        self,
        dialog_loader: Callable[[str], Dialog],
        seconds_per_line: float = 1.6,
        padding: int = 24,
        font_name: str = "Pixel Game.otf",
        font_size: int = 36,
    ) -> None:
        self._dialog_loader = dialog_loader
        self._seconds_per_line = seconds_per_line
        self._padding = padding
        self._font = AssetsCache.load_font(join(config.FONT_FOLDER, font_name), font_size)
        self._panel_color = (0, 0, 0, 180)
        self._border_color = (255, 255, 255, 120)
        self._current: Optional[Dialog] = None
        self._lines: list[str] = []
        self._time_left: float = 0.0
        self._char_time_left: float = 0.0
        self._seconds_per_char: float = 0.02
        self._char_index: int = 0
        self._active: bool = False
        self._dialog_name: Optional[str] = None

    @classmethod
    def for_game(cls, dialog_loader: Callable[[str], Dialog] | None = None) -> DialogRuntime:
        """The dialog box as the game shows it."""
        from ..assets_registry import AssetsRegistry
        return cls(dialog_loader or AssetsRegistry.load_dialog, font_size=config.WINDOW_HEIGHT // 24, padding=5)

    @property
    def active(self) -> bool:
        """Return True when a dialog is running."""
        return self._active

    def start_autorun(self, dialog_name: str) -> None:
        """Start an autorun dialog by name."""
        self._dialog_name = dialog_name
        self._current = self._dialog_loader(dialog_name)
        self._active = True
        self._lines = []
        self._time_left = 0.0
        self._char_time_left = 0.0
        self._char_index = 0
        self._prepare_current()

    def show(self, lines: list[str]) -> None:
        """Show a whole paragraph, still."""
        self._active, self._lines = True, lines or [""]
        self._char_index = self._total_chars()

    def stop(self) -> None:
        """Stop the current dialog."""
        self._active = False
        self._current = None
        self._lines = []
        self._time_left = 0.0
        self._char_time_left = 0.0
        self._char_index = 0
        self._dialog_name = None

    def update(self, dt: float) -> None:
        """Advance dialog time and move to the next paragraph when needed."""
        if not self._active:
            return
        if self._current is None:
            self.stop()
            return
        if not self._lines:
            self._prepare_current()
            if not self._active:
                return
        if self._seconds_per_char > 0.0:
            self._char_time_left -= dt
            while self._char_time_left <= 0.0 and self._char_index < self._total_chars():
                self._char_index += 1
                self._char_time_left += self._seconds_per_char
        self._time_left -= dt
        if self._time_left <= 0.0:
            self._advance()

    def panel(self, size: tuple[int, int]) -> tuple[float, float, int, int]:
        """Rectangle of the box on a screen of this size."""
        width, height = size
        panel_w, panel_h = max(int(width * 0.6), 400), max(int(height * 0.2), 140)
        return (width - panel_w - self._padding) / 2, height - panel_h - self._padding, panel_w, panel_h

    def rows(self, lines: list[str]) -> int:
        """How many lines a paragraph takes in the box of the game, which shows MAX_LINES."""
        width = self.panel(config.WINDOW_SIZE)[2] - self._padding * 2
        return sum(len(self._font.wrap(line, width)) or 1 for line in lines)

    def render(self, gfx: Gfx, size: tuple[int, int] | None = None) -> None:
        """
        Render the dialog box with the text typed so far (inside gfx.ui()). size: the one of
        the screen, when it is not the canvas.
        """
        if not self._active or not self._lines:
            return
        pad, panel = self._padding, self.panel(size or gfx.size)
        panel_w = panel[2]
        gfx.draw_rect(panel, self._panel_color)
        gfx.draw_rect(panel, self._border_color, thickness=2)
        shown, remaining = [], self._char_index
        for line in self._lines:
            if line[:remaining] or shown:
                shown.extend(self._font.wrap(line[:remaining], panel_w - pad * 2) or [""])
            remaining -= len(line)
            if remaining <= 0:
                break
        gfx.draw_text(self._font, "\n".join(shown[:MAX_LINES]), panel[0] + pad + 20, panel[1] + pad)

    def _advance(self) -> None:
        if self._current is None:
            self.stop()
            return
        node = self._current.node
        if isinstance(node, DialogParagraph):
            if not self._current.children:
                self.stop()
                return
            if len(self._current.children) > 1:
                logger.warning(f"Dialog runtime hit branch paragraph in auto mode for {self._dialog_name}")
                self.stop()
                return
            self._current = self._current.children[0]
            self._lines = []
            self._char_index = 0
            self._prepare_current()
            return
        if isinstance(node, DialogOption):
            logger.warning(f"Dialog runtime hit choice in auto mode for {self._dialog_name}")
            self.stop()
            return
        if isinstance(node, DialogGoto):
            self._lines = []
            self._char_index = 0
            self._prepare_current()
            return
        self.stop()

    def _prepare_current(self) -> None:
        if self._current is None:
            self.stop()
            return
        resolved = self._resolve_goto(self._current)
        if resolved is None:
            self.stop()
            return
        self._current = resolved
        node = self._current.node
        if node is None:
            self.stop()
            return
        if isinstance(node, DialogParagraph):
            self._lines = list(node.lines) or [""]
            line_count = max(1, len(self._lines))
            total_chars = self._total_chars()
            self._time_left = max(self._seconds_per_line * line_count,
                                  self._seconds_per_char * total_chars + READING_TIME)
            if total_chars > 0:
                self._char_time_left = self._seconds_per_char
            else:
                self._char_time_left = 0.0
            self._char_index = 0
            return
        if isinstance(node, DialogOption):
            logger.warning(f"Dialog runtime hit choice in auto mode for {self._dialog_name}")
            self.stop()
            return
        if isinstance(node, DialogGoto):
            self._lines = []
            self._char_index = 0
            self._prepare_current()
            return
        self.stop()

    def _total_chars(self) -> int:
        return sum(len(line) for line in self._lines)

    def _resolve_goto(self, dialog: Dialog) -> Optional[Dialog]:
        hop_limit = 16
        current = dialog
        hops = 0
        while isinstance(current.node, DialogGoto):
            hops += 1
            if hops > hop_limit:
                logger.warning(f"Dialog runtime exceeded goto hop limit for {self._dialog_name}")
                return None
            current = self._dialog_loader(current.node.target_name)
        return current
