# -*- coding: utf-8 -*-

"""
tests.helpers_ui
___________________________________________________________________________________________________
Description:
    Drives the immediate mode interface frame by frame with hand-made inputs.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
from pyvkgame import keys

# import game_libs
from game_libs.ui import InputFrame, KeyPress, Mods, Ui

LEFT = 0


class Driver:
    """Runs body(ui) once per call of frame(), like an application loop would."""

    def __init__(self, dm, body=lambda ui: None) -> None:
        self.dm, self.body, self.ui = dm, body, Ui()
        self.mouse = (0.0, 0.0)
        self.held: frozenset[int] = frozenset()
        self.image = None

    def frame(self, *, press=False, release=False, text="", keys=(), scroll=0.0, dt=1 / 60,
              dropped=(), capture=False):
        """One frame; returns what body returned."""
        pressed = frozenset({LEFT}) if press else frozenset()
        released = frozenset({LEFT}) if release else frozenset()
        self.held = (self.held | pressed) - released
        frame = InputFrame(mouse=self.mouse, down=self.held, pressed=pressed, released=released,
                           scroll=scroll, text=text, keys=tuple(keys), dropped=tuple(dropped),
                           dt=dt)
        assert self.dm.begin_frame()
        self.ui.begin(self.dm.gfx, frame)
        result = self.body(self.ui)
        self.ui.end()
        self.dm.gfx.end()
        self.image = self.dm.renderer.end_frame(capture=capture)
        return result

    def move(self, x: float, y: float) -> None:
        """Move the mouse and show a frame."""
        self.mouse = (x, y)
        self.frame()

    def click(self, x: float, y: float):
        """Press then release; returns the result of the release frame."""
        self.mouse = (x, y)
        self.frame(press=True)
        return self.frame(release=True)

    def key(self, code: int, char: str = "", **mods):
        """Press a key."""
        return self.frame(keys=[KeyPress(code, char, Mods(**mods))])

    def ctrl(self, char: str):
        """Press Ctrl + a letter."""
        return self.key(getattr(keys, char.upper()), char, ctrl=True)
