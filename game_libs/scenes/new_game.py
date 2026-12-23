# -*- coding: utf-8 -*-

"""
game_libs.scenes.new_game
___________________________________________________________________________________________________
Description:
    The game of two players on two computers: that of who launches it, who plays Kael, and that of
    who joins it, who plays Sora.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .. import logger
from ..net.doorway import Doorway
from ..net.hosted import HostedSession
from ..net.link import Listener
from ..net.mirror import MirrorSession
from ..net.protocol import PORT
from ..notebook import FILE, Notebook
from ..transitions import light
from .game_test import GameTestScene

if TYPE_CHECKING:
    from ..net.link import Link

FIRST_LEVEL: str = "Introduction"
BEHIND: tuple[str, ...] = ("PauseMenu", "Notebook", "Options")       # what is shown during a pause
TAKEN: str = f"Une autre partie, ou un autre programme, occupe deja le port {PORT}"


class NewGameScene(GameTestScene):
    """The game of Kael. open() starts a new one, which on_enter() shows, or resumes after a pause."""

    def __init__(self) -> None:
        super().__init__("Game", FIRST_LEVEL)
        self.session: HostedSession | None = None
        self._doorway: Doorway | None = None
        self._listener: Listener | None = None

    def init(self) -> None:
        """Nothing yet: a level loaded asks at once for its scene, which another game would play."""

    def open(self, level: str = FIRST_LEVEL, local: bool = False, port: int = PORT) -> str:
        """
        Wait for the other player, from this computer only when local. Returns why it cannot be,
        or an empty text.
        """
        self.quit()
        try:
            self._listener = Listener(port, local)
        except OSError as e:
            logger.error(f"[NewGameScene] port {port}: {e}")
            return TAKEN
        if not local:
            self._doorway = Doorway(self._listener.port, self._listener.allow, self._listener.six, self._listener.add)
        self.session = HostedSession(level, self._listener, Notebook(FILE))
        return ""

    @property
    def code(self) -> str:
        """What to give the other player; empty while it is not known, or not needed."""
        return self._doorway.code or "" if self._doorway is not None else ""

    @property
    def outside(self) -> bool:
        """The code works from the Internet."""
        return self._doorway is not None and self._doorway.outside

    @property
    def relayed(self) -> bool:
        """The code leads to our server: the player has nothing to open."""
        return self._doorway is not None and self._doorway.relayed

    @property
    def nowhere(self) -> bool:
        """This computer has no network."""
        return self._doorway is not None and self._doorway.nowhere

    @property
    def sure(self) -> bool:
        """The router has said it lets the other player in."""
        return self._doorway is None or self._doorway.sure

    @property
    def expected(self) -> bool:
        """The other player is there, and the game can start."""
        return self._listener is not None and self._listener.waiting

    def on_enter(self) -> None:
        """Start the game, or resume the one paused."""
        if self.session is None:
            self.open()
        if self.session is not None and self.session.level is None:
            self.session.load()
        if self.session is not None:
            super().on_enter()

    def on_exit(self) -> None:
        if self.session is not None:
            super().on_exit()

    def update(self, dt: float) -> None:
        if self.session is not None:
            super().update(dt)

    def idle(self, dt: float) -> None:
        if self.session is not None and self.session.level is not None:     # paused, and not still to begin
            self.session.idle(dt)

    def render(self, gfx) -> None:
        if self.session is not None:
            super().render(gfx)

    def handle_events(self) -> None:
        if self.session is None:                    # it could not be opened
            self.scene_manager.change_scene("MainMenu")
        else:
            super().handle_events()

    def quit(self) -> None:
        """The game is over: its player leaves, and the router shuts the way in."""
        if self._doorway is not None:
            self._doorway.close()
        if self.session is not None:
            self.session.close()
        self.session = self._listener = self._doorway = None

    def farewell(self, seconds: float) -> None:
        """quit(), then what it says is given time to leave: the program stops after."""
        link = self.session._link if self.session is not None else None
        self.quit()
        if link is not None:
            link.wait(seconds)
        Doorway.wait_all(2 * seconds)


class JoinedScene(GameTestScene):
    """The screen of Sora in the game of another computer."""

    def __init__(self) -> None:
        super().__init__("Joined", FIRST_LEVEL)
        self.session: MirrorSession | None = None

    def init(self) -> None:
        """Nothing: the other computer says what to show."""

    def open(self, link: Link) -> None:
        """Show the game at the other end of a link."""
        self.quit()
        self.session = MirrorSession(link)

    def on_enter(self) -> None:
        if self.session is not None:
            super().on_enter()

    def on_exit(self) -> None:
        if self.session is not None:
            super().on_exit()

    def update(self, dt: float) -> None:
        if self.session is not None:
            super().update(dt)

    def idle(self, dt: float) -> None:
        """The game may end behind the pause."""
        manager = self.scene_manager
        if self.session is None or manager.get_current_scene().name not in BEHIND:
            return
        self.session.idle(dt)
        if self.session.ended and manager.get_current_scene().name == "PauseMenu" and not manager.is_changing():
            self._go_back()

    def render(self, gfx) -> None:
        if self.session is not None:
            super().render(gfx)

    def handle_events(self) -> None:
        """The pause, or the way back when the game is over."""
        if self.session is not None and not self.session.ended:
            super().handle_events()
        else:
            self._go_back()

    def _go_back(self) -> None:
        """Say why the game is over, where another one can be joined."""
        self.scene_manager.get_scene("Join").message = self.session.ended if self.session is not None else ""
        self.scene_manager.change_scene("Join", **light())

    def quit(self) -> None:
        """Leave the game."""
        if self.session is not None:
            self.session.close()
        self.session = None

    def farewell(self, seconds: float) -> None:
        """quit(), then the other player is given time to hear it: the program stops after."""
        link = self.session._link if self.session is not None else None
        self.quit()
        if link is not None:
            link.wait(seconds)
