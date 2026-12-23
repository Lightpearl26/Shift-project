# -*- coding: utf-8 -*-

"""
tests.helpers_editor
___________________________________________________________________________________________________
Description:
    A copy of the project files the editor tests may modify, and a driver using the editor like
    a person would: mouse and keyboard events injected in a hidden window.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import shutil
from pathlib import Path

# import external modules
import pyvkgame as pv
from pyvkgame import keys

DATA_FOLDERS = ("tilesets/data", "tilesets/graphics", "ai_scripts/templates", "fonts", "shaders",
                "Editor")
FROZEN = Path(__file__).parent / "data/assets"      # levels, entities... that change with the game


def copy_project(root: Path) -> Path:
    """Copy the assets the editor reads into root, with levels that stay the same for the tests."""
    shutil.copytree(FROZEN, root / "assets")
    for folder in DATA_FOLDERS:
        shutil.copytree(Path("assets") / folder, root / "assets" / folder)
    return root


def snapshot(root: Path) -> dict[str, bytes]:
    """Content of every file below root."""
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in sorted(root.rglob("*")) if p.is_file()}


def key_code(char: str) -> int:
    """Code of the key on which this character is printed on the current keyboard."""
    codes = (getattr(keys, chr(c)) for c in range(ord("A"), ord("Z") + 1))
    return next(code for code in codes if pv.key_name(code).lower() == char)


class Driver:
    """Runs an EditorApp frame by frame."""

    def __init__(self, app, window) -> None:
        self.app, self.window = app, window
        self.rects = {}                 # id of each widget drawn -> its rectangle
        for name in ("interact", "tooltip"):        # every widget calls one of them
            self._record(app.ui, name)

    def _record(self, ui, name: str) -> None:
        method = getattr(ui, name)

        def recorded(id, rect, *args):
            self.rects[id] = rect
            return method(id, rect, *args)

        setattr(ui, name, recorded)

    def frame(self, count: int = 1) -> None:
        """Run frames of the editor."""
        for _ in range(count):
            self.rects.clear()
            self.app.run_frame()

    def image(self):
        """Run a frame; returns its pixels."""
        self.app.capture = True
        self.frame()
        return self.app.captured[..., :3]

    # ----- Mouse ----- #
    def move(self, x: float, y: float) -> None:
        """Move the mouse and run a frame."""
        self.window.inject_mouse_move(x, y)
        self.frame()

    def press(self, x: float, y: float, button: int = 0) -> None:
        """Press a button at a point and run a frame."""
        self.window.inject_mouse_move(x, y)
        self.window.inject_mouse_button(button)
        self.frame()

    def release(self, button: int = 0) -> None:
        """Release a button and run a frame."""
        self.window.inject_mouse_button(button, down=False)
        self.frame()

    def click(self, x: float, y: float, button: int = 0) -> None:
        """A whole click."""
        self.press(x, y, button)
        self.release(button)

    def click_on(self, id: str) -> None:
        """Click on a widget shown by the last frame."""
        self.click(*self.rects[id].center)

    def scroll(self, notches: float) -> None:
        """Turn the wheel."""
        self.window.inject_scroll(0, notches)
        self.frame()

    # ----- Keyboard ----- #
    def key(self, key: int | str, mods: int = 0) -> None:
        """Press and release a key, given by its code or its character."""
        code = key_code(key) if isinstance(key, str) else key
        self.window.inject_key(code, mods=mods)
        self.frame()
        self.window.inject_key(code, down=False)
        self.frame()

    def ctrl(self, char: str) -> None:
        """Ctrl + a letter."""
        self.key(char, pv.MOD_CONTROL)

    def type(self, text: str) -> None:
        """Type a text."""
        self.window.inject_text(text)
        self.frame()

    # ----- Map ----- #
    def screen(self, x: float, y: float) -> tuple[float, float]:
        """Point of the window showing a point of the level."""
        view = self.app.viewport
        return view.rect.x + (x - view.x) * view.zoom, view.rect.y + (y - view.y) * view.zoom

    def cell(self, x: int, y: int) -> tuple[float, float]:
        """Point of the window showing the centre of a tile."""
        return self.screen(x * 48 + 24, y * 48 + 24)
