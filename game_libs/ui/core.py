# -*- coding: utf-8 -*-

"""
game_libs.ui.core
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    The interface of one window: who receives the mouse and the keyboard, layers (modal windows,
    popups, tooltips), and the basic widgets.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from contextlib import contextmanager
from typing import TYPE_CHECKING, Callable, Iterator

# import game_libs
from ..geometry import Rect
from . import theme
from .input import LEFT, InputFrame
from .layout import cut_top, pad

if TYPE_CHECKING:
    from pyvkgame import Texture
    from ..rendering.gfx import Color, Gfx

TOOLTIP_DELAY: float = 0.5      # seconds
DRAG_DISTANCE: float = 5.0      # pixels moved before a press becomes a drag


# ----- Ui class ----- #
class Ui:
    """
    Ui object

    begin(), then any widget in any order (modal windows last), then end(). A widget is known
    from one frame to the next by its id. Layers above receive the inputs first: the ones
    below see none while a modal window or a popup is open.
    """

    def __init__(self) -> None:
        self.gfx: Gfx | None = None
        self.frame: InputFrame = InputFrame()
        self.active: str | None = None          # widget pressed by the left button
        self.focus: str | None = None           # widget receiving the keyboard
        self.focus_next: bool = False           # the next field drawn takes the keyboard
        self.state: dict[str, object] = {}      # what widgets remember (scroll offset, caret...)
        self.drag: object | None = None         # payload being dragged
        self._drag_label: str = ""
        self.press_at: tuple[float, float] = (0.0, 0.0)
        self._layer = self._top = self._previous_top = 0
        self._clips: list[Rect] = []
        self._panels: list[Rect] = []
        self._focus_seen: bool = False
        self._had_focus: bool = False
        self._popups: list[tuple[int, Callable[[], None]]] = []
        self._tooltip: tuple[str, str] | None = None
        self._hover: tuple[str, float] = ("", 0.0)
        self._targets: dict[str, Texture] = {}

    # ----- Frame ----- #
    def begin(self, gfx: Gfx, frame: InputFrame) -> None:
        """Start a frame of the interface."""
        self.gfx, self.frame = gfx, frame
        self._previous_top, self._layer, self._top = self._top, 0, 0
        self._panels.clear()
        self._tooltip = None
        self._focus_seen, self._had_focus = False, self.focus is not None
        if LEFT in frame.pressed:
            self.press_at = frame.mouse
            self.focus = None           # a field under the mouse takes it back
        if self.drag is not None and frame.shortcut("escape"):
            self.drag = self.active = None

    def end(self) -> None:
        """Draw what lies above everything else and forget the inputs."""
        popups, self._popups = self._popups, []
        for layer, draw in popups:
            self._layer, self._top = layer, max(self._top, layer)
            draw()
        self._layer = 0
        if self.focus is not None and not self._focus_seen:
            self.focus = None           # its field is no longer shown
        if self.drag is not None:
            self._draw_note(self._drag_label)
        else:
            self._draw_tooltip()
        if LEFT not in self.frame.down:
            self.active = self.drag = None
        if not self.frame.shortcut("tab"):
            self.focus_next = False

    @property
    def wants_mouse(self) -> bool:
        """The mouse belongs to the interface: the map below must ignore it."""
        return (self.has_layer or self.active is not None
                or any(contains(rect, self.frame.mouse) for rect in self._panels))

    @property
    def wants_keyboard(self) -> bool:
        """The keyboard belongs to the interface: no shortcut."""
        return self.has_layer or self.focus is not None or self._had_focus

    @property
    def has_layer(self) -> bool:
        """A modal window or a popup is open."""
        return max(self._top, self._previous_top) > 0

    # ----- Who gets the mouse ----- #
    @property
    def listening(self) -> bool:
        """The widgets drawn now receive the inputs (nothing is open above them)."""
        return self._layer >= self._previous_top

    def hovered(self, rect: Rect) -> bool:
        """The mouse is over rect, and rect is visible and on the top layer."""
        mouse = self.frame.mouse
        return (self.listening and contains(rect, mouse)
                and all(contains(clip, mouse) for clip in self._clips))

    def interact(self, id: str, rect: Rect) -> tuple[bool, bool, bool]:
        """(hovered, held, clicked): a click is a press and a release both inside rect."""
        hovered = self.hovered(rect)
        if hovered and LEFT in self.frame.pressed:
            self.active = id
        held = self.active == id
        clicked = held and hovered and LEFT in self.frame.released and self.drag is None
        return hovered, held, clicked

    def keep_focus(self) -> None:
        """The focused widget is still shown."""
        self._focus_seen = True

    def start_drag(self, payload: object, label: str) -> None:
        """Carry payload until the button is released."""
        self.drag, self._drag_label = payload, label

    # ----- Layers ----- #
    @contextmanager
    def layer(self) -> Iterator[None]:
        """What is drawn inside lies above, and takes the inputs of, what was drawn before."""
        self._layer += 1
        self._top = max(self._top, self._layer)
        clips, self._clips = self._clips, []
        try:
            yield
        finally:
            self._layer -= 1
            self._clips = clips

    def popup(self, draw: Callable[[], None]) -> None:
        """Call draw at the end of the frame, on a layer above the current one."""
        self._popups.append((self._layer + 1, draw))

    @contextmanager
    def modal(self, title: str, size: tuple[int, int]) -> Iterator[Rect]:
        """A window in the middle of the screen; yields the rect of its content."""
        width, height = self.gfx.size
        rect = Rect((width - size[0]) / 2, (height - size[1]) / 2, *size)
        with self.layer():
            self.gfx.draw_rect((0, 0, width, height), theme.SHADE)
            self.panel(rect)
            head, body = cut_top(rect, theme.ROW + theme.GAP)
            self.gfx.draw_rect(tuple(pad(head, 1)), theme.PANEL_DARK)
            self.label(pad(head, theme.GAP // 2), title, color=theme.ACCENT, align="center")
            yield pad(body, theme.GAP * 2)

    @contextmanager
    def clip(self, id: str, rect: Rect) -> Iterator[None]:
        """Show only what lies inside rect (same coordinates), for the eye and for the mouse."""
        if rect.w <= 0 or rect.h <= 0:
            rect = Rect(rect.x, rect.y, 1, 1)
        target = self._targets.get(id)
        if target is None or target.size != rect.size:
            target = self._targets[id] = self.gfx.renderer.create_render_target(*rect.size)
        self._clips.append(rect)
        try:
            with self.gfx.view(target, rect.x, rect.y):
                yield
        finally:
            self._clips.pop()
        self.gfx.draw_image(target, rect.x, rect.y)

    # ----- Widgets ----- #
    def panel(self, rect: Rect) -> None:
        """Background of a zone that keeps the mouse for itself."""
        self._panels.append(rect)
        self.gfx.draw_rect(tuple(rect), theme.PANEL)
        self.gfx.draw_rect(tuple(rect), theme.BORDER, thickness=1)

    def label(self, rect: Rect, text: str, *, color: Color | None = None, align: str = "left",
              icon: bool = False) -> None:
        """One line of text, vertically centred, shortened when it does not fit."""
        font = theme.icon_font() if icon else theme.text_font()
        text = shorten(font, text, rect.w)
        width = font.measure(text)[0]
        x = rect.x + {"left": 0, "center": (rect.w - width) / 2, "right": rect.w - width}[align]
        self.gfx.draw_text(font, text, round(x), round(rect.y + (rect.h - font.line_height) / 2),
                           color or theme.TEXT)

    def paragraph(self, rect: Rect, text: str, *, color: Color | None = None) -> float:
        """Text wrapped to the width of rect; returns its height."""
        return self.gfx.draw_text(theme.text_font(), text, rect.x, rect.y, color or theme.TEXT,
                                  max_width=rect.w)[1]

    def button(self, id: str, rect: Rect, text: str, *, icon: str = "",
               image: Texture | None = None, enabled: bool = True, selected: bool = False,
               tooltip: str = "") -> bool:
        """
        A button with a text, an icon (a character) or an image; True on the frame it is clicked.
        """
        hovered, held, clicked = self.interact(id, rect)
        if not enabled:
            hovered = held = clicked = False
        color = (theme.HELD if held else theme.HOVERED if hovered
                 else theme.SELECTED if selected else theme.BUTTON)
        self.gfx.draw_rect(tuple(rect), color)
        if selected:
            self.gfx.draw_rect(tuple(rect), theme.ACCENT, thickness=1)
        ink = theme.TEXT if enabled else theme.DIM
        inner = pad(rect, 4)
        if icon:
            left = Rect(inner.x, inner.y, 22 if text else inner.w, inner.h)
            self.label(left, icon, color=ink, align="center", icon=True)
            inner = Rect(inner.x + 26, inner.y, inner.w - 26, inner.h)
        if image is not None:
            if not selected:            # images may be dark: they need a light background
                self.gfx.draw_rect(tuple(pad(rect, 1)), theme.TEXT if hovered else theme.IMAGE)
            self.gfx.draw_image(image, rect.x + (rect.w - image.size[0]) // 2,
                                rect.y + (rect.h - image.size[1]) // 2, alpha=1.0 if enabled else 0.4)
        if text:
            self.label(inner, text, color=ink, align="left" if icon else "center")
        self.tooltip(id, rect, tooltip)
        return clicked

    def tooltip(self, id: str, rect: Rect, text: str) -> None:
        """Explain what is under the mouse after a short while."""
        if text and self.hovered(rect):
            self._tooltip = (id, text)

    # ----- Above everything ----- #
    def _draw_tooltip(self) -> None:
        if self._tooltip is None or self.frame.down:
            self._hover = ("", 0.0)
            return
        id, text = self._tooltip
        spent = self._hover[1] if self._hover[0] == id else -self.frame.dt
        self._hover = (id, spent + self.frame.dt)
        if self._hover[1] >= TOOLTIP_DELAY:
            self._draw_note(text)

    def _draw_note(self, text: str) -> None:
        """A small text beside the mouse, kept inside the window."""
        font = theme.text_font()
        w, h = font.measure(text, 420)
        x = min(self.frame.mouse[0] + 14, self.gfx.size[0] - w - 14)
        y = self.frame.mouse[1] + 20
        if y + h + 10 > self.gfx.size[1]:
            y = self.frame.mouse[1] - h - 16
        self.gfx.draw_rect((x - 6, y - 4, w + 12, h + 8), theme.PANEL_DARK)
        self.gfx.draw_rect((x - 6, y - 4, w + 12, h + 8), theme.BORDER, thickness=1)
        self.gfx.draw_text(font, text, round(x), round(y), theme.TEXT, max_width=420)


def contains(rect: Rect, point: tuple[float, float]) -> bool:
    """The point is inside rect."""
    return rect.x <= point[0] < rect.right and rect.y <= point[1] < rect.bottom


def shorten(font, text: str, width: float) -> str:
    """Text cut with an ellipsis so that it fits in width."""
    if font.measure(text)[0] <= width:
        return text
    low, high = 0, len(text)
    while low < high:           # longest beginning that fits
        middle = (low + high + 1) // 2
        if font.measure(text[:middle].rstrip() + "…")[0] <= width:
            low = middle
        else:
            high = middle - 1
    return text[:low].rstrip() + "…"
