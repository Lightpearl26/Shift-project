# -*- coding: utf-8 -*-

"""
game_libs.ui.input
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    What the user did during one frame, as the interface sees it.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from dataclasses import dataclass

# import external modules
import pyvkgame as pv
from pyvkgame import keys

LEFT: int = int(pv.MouseButton.LEFT)
RIGHT: int = int(pv.MouseButton.RIGHT)
MIDDLE: int = int(pv.MouseButton.MIDDLE)

# keys recognised by their code; the others by the character printed on the user's keyboard
NAMED_KEYS: dict[str, int] = {
    "delete": keys.DELETE, "escape": keys.ESCAPE, "enter": keys.ENTER, "tab": keys.TAB,
    "backspace": keys.BACKSPACE, "space": keys.SPACE, "left": keys.LEFT, "right": keys.RIGHT,
    "up": keys.UP, "down": keys.DOWN, "home": keys.HOME, "end": keys.END,
    **{f"f{i}": getattr(keys, f"F{i}") for i in range(1, 13)},
}


@dataclass(frozen=True)
class Mods:
    """Modifier keys held."""
    ctrl: bool = False
    shift: bool = False
    alt: bool = False


@dataclass(frozen=True)
class KeyPress:
    """A key going down, or repeating: its code and the character printed on it."""
    key: int
    char: str
    mods: Mods = Mods()


@dataclass(frozen=True)
class InputFrame:
    """Inputs of one frame (mouse in canvas pixels)."""
    mouse: tuple[float, float] = (0.0, 0.0)
    down: frozenset[int] = frozenset()
    pressed: frozenset[int] = frozenset()
    released: frozenset[int] = frozenset()
    scroll: float = 0.0
    text: str = ""
    keys: tuple[KeyPress, ...] = ()
    mods: Mods = Mods()
    dropped: tuple[str, ...] = ()
    dt: float = 0.0
    space: bool = False         # space bar held (pans the map)

    @classmethod
    def from_window(cls, window: pv.Window, renderer: pv.Renderer, dt: float) -> InputFrame:
        """Inputs received by the last window.poll_events()."""
        kinds = pv.EventType
        events = window.events
        mouse, board = window.mouse, window.keyboard
        return cls(
            mouse=renderer.window_to_logical(*mouse.position),
            down=frozenset(b for b in (LEFT, RIGHT, MIDDLE) if mouse.down(b)),
            pressed=frozenset(e.button for e in events if e.type == kinds.MOUSE_DOWN),
            released=frozenset(e.button for e in events if e.type == kinds.MOUSE_UP),
            scroll=sum(e.dy for e in events if e.type == kinds.SCROLL),
            text=board.text,
            keys=tuple(KeyPress(e.key, pv.key_name(e.key).lower(), _mods(e.mods))
                       for e in events if e.type in (kinds.KEY_DOWN, kinds.KEY_REPEAT)),
            mods=_mods(board.mods),
            dropped=tuple(p for e in events if e.type == kinds.DROP for p in e.paths),
            dt=dt,
            space=board.down(keys.SPACE),
        )

    def shortcut(self, combo: str) -> bool:
        """A combination such as "ctrl+shift+s", "delete" or "f5" was pressed."""
        *mods, name = combo.split("+")
        wanted = Mods(ctrl="ctrl" in mods, shift="shift" in mods, alt="alt" in mods)
        code = NAMED_KEYS.get(name)
        return any(press.mods == wanted
                   and (press.key == code if code is not None else press.char == name)
                   for press in self.keys)


def _mods(flags: int) -> Mods:
    return Mods(bool(flags & pv.MOD_CONTROL), bool(flags & pv.MOD_SHIFT), bool(flags & pv.MOD_ALT))
