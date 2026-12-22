# -*- coding: utf-8 -*-

"""
game_libs.dialog.runtime
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 2.0
___________________________________________________________________________________________________
Description:
    Dialogs drawn as a box with the text typed character by character. They go on alone during
    gameplay, and with a button during a scene.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

from __future__ import annotations
from typing import TYPE_CHECKING, Callable, Optional, Sequence
from os.path import join

from .. import config, logger
from ..assets_cache import AssetsCache
from ..geometry import Rect
from .component import Dialog, DialogParagraph, DialogOption, DialogGoto

if TYPE_CHECKING:
    from ..rendering.gfx import Gfx

MAX_LINES: int = 4
MAX_ANSWERS: int = 4
MAX_ROWS: int = 3               # of an answer
CHOICE_DELAY: float = 0.3       # without a press before an answer can be given
MAX_SKIPPED: int = 200          # paragraphs skipped before a dialog is said to be endless
READING_TIME: float = 0.5       # left at the end of a line longer to type than its usual time


class DialogRuntime:
    """
    Runtime that shows dialog paragraphs one after the other. The player answers the choices of a
    dialog begun by start(); one begun by start_autorun() stops there.

    Attributes:
        - selected (int): Rank of the answer about to be given.
        - answers (list[str]): Answers given since the start.
    """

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
        self._speaker: str = ""
        self._autorun: bool = True
        self._time_left: float = 0.0
        self._char_time_left: float = 0.0
        self._seconds_per_char: float = 0.02
        self._char_index: int = 0
        self._active: bool = False
        self._dialog_name: Optional[str] = None
        self.selected: int = 0
        self.answers: list[str] = []
        self._still: list[str] = []             # answers of a question only shown
        self._shown_for: float = 0.0            # time since the answers show
        self._next: bool = False                # shows it waits for a press, when it only copies another one

    @classmethod
    def for_game(cls, dialog_loader: Callable[[str], Dialog] | None = None) -> DialogRuntime:
        """The dialog box as the game shows it."""
        from ..assets_registry import AssetsRegistry
        return cls(dialog_loader or AssetsRegistry.load_dialog, font_size=config.WINDOW_HEIGHT // 24, padding=5)

    @property
    def active(self) -> bool:
        """Return True when a dialog is running."""
        return self._active

    @property
    def waiting(self) -> bool:
        """The paragraph is written, and only press() goes on."""
        return self._active and not self._autorun and self._char_index >= self._total_chars()

    @property
    def options(self) -> list[str]:
        """Answers of the choice reached, or nothing."""
        if self._current is None:
            return self._still
        node = self._current.node
        return node.options_names[:MAX_ANSWERS] if isinstance(node, DialogOption) else []

    @property
    def choosing(self) -> bool:
        """The question is written, and the player has to answer."""
        return bool(self.options) and (self._current is None or self.waiting)

    def start_autorun(self, dialog_name: str) -> None:
        """Start an autorun dialog by name."""
        self._start(dialog_name, True)

    def start(self, dialog_name: str) -> None:
        """Start a dialog the player goes through with press()."""
        self._start(dialog_name, False)

    def press(self) -> None:
        """Write the rest of the paragraph, or go on when it is written, with the answer selected."""
        if not self.waiting:
            self._char_index = self._total_chars()
        elif not self.choosing:
            self._advance()
        elif self._shown_for >= CHOICE_DELAY:
            self.answers.append(self.options[self.selected])
            self._advance()
        else:
            self._shown_for = 0.0               # hammering: the wait starts again

    def move(self, step: int) -> None:
        """Select another answer, from the last one to the first one too."""
        if self.choosing:
            self.selected = (self.selected + step) % len(self.options)

    def skip(self) -> bool:
        """Go at once to the next choice (True), or to the end of the dialog (False)."""
        for _ in range(MAX_SKIPPED):
            if not self._active:
                return False
            self._char_index = self._total_chars()
            if self.choosing:
                return True
            self._advance()
        self.stop()
        return False

    def _start(self, dialog_name: str, autorun: bool) -> None:
        self._dialog_name = dialog_name
        self._current = self._dialog_loader(dialog_name)
        self._active = True
        self._autorun = autorun
        self._lines = []
        self._time_left = 0.0
        self._char_time_left = 0.0
        self._char_index = 0
        self.answers = []
        self._prepare_current()

    def show(self, lines: list[str], speaker: str = "", options: Sequence[str] = (), selected: int = 0) -> None:
        """Show a whole paragraph, still, with the answers of a question."""
        self._current, self._still, self.selected, self._next = None, list(options[:MAX_ANSWERS]), selected, False
        self._active, self._lines, self._speaker = True, lines or [""], speaker
        self._char_index = self._total_chars()

    # ----- On another screen ----- #
    def picture(self) -> dict | None:
        """What it shows now, for mirror(); None when nothing runs."""
        if not self._active or not self._lines:
            return None
        return {"lines": self._lines, "speaker": self._speaker, "shown": self._char_index,
                "options": self.options if self.choosing else [], "selected": self.selected, "next": self._goes_on}

    def mirror(self, picture: dict | None) -> None:
        """Show exactly what another dialog does. ValueError when it is not a picture()."""
        if picture is None:
            self.stop()
            return
        lines, options, selected = picture["lines"], picture["options"], picture["selected"]
        if not all(isinstance(text, str) for text in (*lines, *options, picture["speaker"])):
            raise ValueError("not a dialog")
        if options and not 0 <= int(selected) < len(options):
            raise ValueError("no such answer")
        self.show(list(lines), picture["speaker"], list(options), int(selected))
        self._char_index, self._next = min(int(picture["shown"]), self._total_chars()), bool(picture["next"])

    @property
    def _goes_on(self) -> bool:
        """The paragraph waits for a press, and is not a question."""
        return self._next if self._current is None else self.waiting and not self.options

    def stop(self) -> None:
        """Stop the current dialog."""
        self._still = []
        self._next = False
        self._active = False
        self._current = None
        self._lines = []
        self._speaker = ""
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
        if not self._autorun:
            self._shown_for = self._shown_for + dt if self.choosing else 0.0
            return
        self._time_left -= dt
        if self._time_left <= 0.0:
            self._advance()

    def panel(self, size: tuple[int, int]) -> tuple[float, float, int, int]:
        """Rectangle of the box on a screen of this size."""
        width, height = size
        panel_w, panel_h = max(int(width * 0.6), 400), max(int(height * 0.2), 140)
        return (width - panel_w - self._padding) / 2, height - panel_h - self._padding, panel_w, panel_h

    @property
    def speaker_height(self) -> int:
        """How far the name of who speaks goes above the box."""
        return round(self._font.measure("A")[1]) + 8

    def rows(self, lines: list[str]) -> int:
        """How many lines a paragraph takes in the box of the game, which shows MAX_LINES."""
        width = self.panel(config.WINDOW_SIZE)[2] - self._padding * 2
        return sum(len(self._font.wrap(line, width)) or 1 for line in lines)

    def answer_rows(self, answer: str) -> int:
        """How many lines an answer takes in the game, which shows MAX_ROWS."""
        return len(self._wrapped(answer, self.panel(config.WINDOW_SIZE)[2]))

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
        if self._speaker:
            self._draw_speaker(gfx, panel)
        if self._goes_on:
            for i, half in enumerate((8, 6, 4, 2)):         # a triangle pointing down
                gfx.draw_rect((panel[0] + panel_w - 24 - half, panel[1] + panel[3] - 22 + i * 3, half * 2, 3),
                              self._border_color)

        if self.choosing:
            self._draw_answers(gfx, size or gfx.size)

    # ----- Answers ----- #
    def answer_places(self, size: tuple[int, int]) -> list[Rect]:
        """Where each answer is drawn on a screen of this size: above the box, at its right."""
        x, y, width, _ = self.panel(size)
        texts = [self._answer_text(option, width) for option in self.options]
        sizes = [self._font.measure(text) for text in texts]
        w = round(max((w for w, _ in sizes), default=0)) + 52
        bottom, places = round(y) - self.speaker_height - 4, []
        for _, h in reversed(sizes):
            places.insert(0, Rect(round(x) + width - w, bottom - round(h) - 8, w, round(h) + 8))
            bottom = places[0].y - 4
        return places

    def answer_at(self, point: tuple[float, float], size: tuple[int, int]) -> int | None:
        """The answer under a point of a screen of this size."""
        if not self.choosing:
            return None
        return next((i for i, p in enumerate(self.answer_places(size))
                     if p.x <= point[0] < p.right and p.y <= point[1] < p.bottom), None)

    def _answer_text(self, option: str, width: int) -> str:
        return "\n".join(self._wrapped(option, width)[:MAX_ROWS])

    def _wrapped(self, option: str, width: int) -> list[str]:
        """Lines of an answer, above a box of this width."""
        return self._font.wrap(option, width * 0.6)

    def _draw_answers(self, gfx: Gfx, size: tuple[int, int]) -> None:
        width = self.panel(size)[2]
        for i, (option, place) in enumerate(zip(self.options, self.answer_places(size))):
            chosen = i == self.selected
            gfx.draw_rect(tuple(place), (40, 40, 40, 235) if chosen else (0, 0, 0, 200))
            gfx.draw_rect(tuple(place), (255, 255, 255, 255) if chosen else self._border_color, thickness=2)
            if chosen:
                for row, half in enumerate((8, 6, 4, 2)):       # a triangle pointing right
                    gfx.draw_rect((place.x + 12 + row * 3, place.centery - half, 3, half * 2), (255, 255, 255, 255))
            gfx.draw_text(self._font, self._answer_text(option, width), place.x + 36, place.y + 4)

    def _draw_speaker(self, gfx: Gfx, panel: tuple[float, float, int, int]) -> None:
        """Who speaks, in a small box above the left of the other one."""
        text = "\n".join(self._font.wrap(self._speaker, panel[2] / 2)[:1])
        width, height = self._font.measure(text)
        box = (panel[0] + 20, panel[1] - height - 6, width + 24, height + 8)
        gfx.draw_rect(box, (0, 0, 0, 220))
        gfx.draw_rect(box, self._border_color, thickness=2)
        gfx.draw_text(self._font, text, box[0] + 12, box[1] + 4)

    def _advance(self) -> None:
        if self._current is None:
            self.stop()
            return
        node = self._current.node
        if self.options and not self._autorun:
            self._current = self._current.children[self.selected]
            self._lines = []
            self._char_index = 0
            self._prepare_current()
            return
        if isinstance(node, DialogParagraph) or self._is_text(node):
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
        if isinstance(node, DialogParagraph) or isinstance(node, DialogOption) and not self._autorun:
            text = node.paragraph if isinstance(node, DialogOption) else node
            self._lines, self._speaker = list(text.lines) or [""], text.speaker
            self.selected, self._shown_for = 0, 0.0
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

    def _is_text(self, node: object) -> bool:
        """A choice without any answer goes on as a text."""
        return isinstance(node, DialogOption) and not node.options_names and not self._autorun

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
