# -*- coding: utf-8 -*-

"""
game_libs.net.hosted
___________________________________________________________________________________________________
Description:
    The game of Kael when Sora may be played from another computer: this one runs everything, takes
    the keys of Sora from the link, and sends a picture of the game after each tick. The pause of one
    is that of both, and a level begins once both have it.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING

# import game_libs
from .. import logger, partner
from ..level_session import LevelSession
from ..level_travel import Travel
from ..managers.audio import AudioManager
from ..managers.event import EventManager
from ..notebook import Notebook, veiled
from ..rendering.notice_view import draw_notice
from .keys import RemoteKeys, asks_pause
from .link import LOST, OVER, Link, Listener
from .protocol import ProtocolError
from .state import ENTRIES, capture, whole

if TYPE_CHECKING:
    from ..level.level import Level
    from ..rendering.gfx import Gfx

EFFECTS: int = 32           # sounds told at each tick, at most
PATIENCE: float = 20.0      # seconds given to the other computer to load a level
BLINK: float = 0.5          # a wait shorter than that is not told


# ----- HostedSession class ----- #
class HostedSession(LevelSession):
    """
    HostedSession object

    A LevelSession that somebody may join or leave at any time; until then, the script of Sora
    directs it, and swap() works.

    Attributes:
        - notice (str): What the game waits for; empty when it goes on.
    """

    def __init__(self, level_name: str, listener: Listener, notebook: Notebook | None = None) -> None:
        super().__init__(level_name, notebook=notebook)
        self._told: tuple | None = None         # what the notebook of the other player holds
        self._listener: Listener = listener
        self._link: Link | None = None
        self._remote: RemoteKeys = RemoteKeys()
        self._effects: list[dict] = []
        self._unsent: float = 0.0               # time since the last picture
        self.notice: str = ""
        self._away: bool = False                # Kael has paused the game
        self._sora_away: bool = False           # the other player has
        self._fresh: bool = True                # nothing has happened yet in the level on the screen
        self._ready: int | None = None          # serial of the last level the other computer has loaded
        self._waited_for: float = 0.0           # seconds, for that

    @property
    def joined(self) -> bool:
        """Somebody plays Sora."""
        return self._link is not None

    # ----- Life cycle ----- #
    def enter(self) -> None:
        super().enter()
        self._pause(False)
        self._meet()
        self._remote.clear()                    # what was pressed during the pause was not for the game
        AudioManager.on_effect = self._hear

    def leave(self) -> None:
        AudioManager.on_effect = None
        self._pause(True)
        super().leave()

    def _pause(self, on: bool) -> None:
        """Kael pauses the game, or comes back."""
        if on != self._away and self._link is not None:
            self._link.send({"kind": "pause", "on": on})
        self._away = on

    def idle(self, dt: float) -> None:
        """Time goes by behind the pause of Kael: the other player may still come, leave, or see."""
        self._meet()
        self._unsent += dt
        self._repeat()

    def close(self) -> None:
        """The game is over: nobody can join it any more."""
        if self._link is not None:
            self._link.close(OVER)
        self._listener.close()

    def _show(self, level: Level) -> None:
        super()._show(level)
        self._remote.clear()                    # nor what was pressed under the black
        self._fresh, self._waited_for = True, 0.0

    def swap(self) -> bool:
        """Only when playing alone."""
        return not self.joined and super().swap()

    # ----- The other player ----- #
    def _meet(self) -> None:
        """See who has come or left, and what they hold."""
        if self._link is not None:
            try:
                for message in self._link.poll():
                    self._take(message)
            except ProtocolError as e:
                logger.warning(f"[HostedSession] {e}")
                self._link.close()
            if not self._link.alive:
                self._part()
        new = self._listener.accept()
        if new is not None:
            if self._link is not None:
                self._part()
            self._join(new)

    def _take(self, message: dict) -> None:
        """What the other computer says."""
        if message["kind"] == "keys":
            self._remote.feed(message)
        elif message["kind"] == "pause":
            self._sora_away = asks_pause(message)
            self._remote.clear()
        elif message["kind"] == "ready":
            try:
                self._ready = whole(message.get("serial"), 10 ** 9)
            except (TypeError, ValueError) as e:
                raise ProtocolError("not a level") from e
            self._remote.clear()                # what was pressed while it loaded does not count
        else:
            raise ProtocolError(f"{message['kind']} from the guest")

    def _join(self, link: Link) -> None:
        logger.info("[HostedSession] Sora is played from another computer")
        self._name("Sora a rejoint la partie")
        self._link, self.shared, self._told = link, True, None
        self._sora_away, self._ready, self._waited_for = False, None, 0.0
        if self._away:
            link.send({"kind": "pause", "on": True})
        self._remote.clear()
        self._effects.clear()
        if self.level is not None:
            self.level.watched = None           # Kael was directing it, alone
            partner.take(self.main)

    def _part(self) -> None:
        logger.info(f"[HostedSession] Sora is left to its script: {self._link.reason}")
        self._name("Sora a quitte la partie")
        self._link, self.shared, self.partner_keys, self._sora_away = None, False, {}, False
        self._remote.clear()
        if self.level is not None:
            partner.give_back(self.main)

    def _hear(self, kind: str, name: str, volume: float, place: tuple | None) -> None:
        if self.joined and len(self._effects) < EFFECTS:
            self._effects.append({"kind": "sound", "category": kind, "name": name, "volume": round(volume, 3),
                                  "place": None if place is None else [round(value) for value in place]})

    # ----- Frame ----- #
    def update(self, dt: float) -> None:
        self._meet()
        self._unsent += dt
        self.notice = self._waits(dt)
        if self._sora_away or self._held:
            EventManager.update(dt)             # Kael can still open the menu
            self._repeat()
            return
        if self._leaving and self.travel.black >= 1:
            self._tell()                        # both are in the black while this computer loads
        super().update(dt)
        if self.travel is not None:             # no tick goes on under the black
            self._repeat()

    @property
    def _held(self) -> bool:
        """The other computer is still loading the level that begins."""
        return self.joined and self._fresh and self._ready != self.serial and self.level is not None

    def _waits(self, dt: float) -> str:
        """What to say while the game does not go on. Who loads for too long is left."""
        if self._sora_away:
            return "Sora a mis le jeu en pause"
        if not self._held:
            return ""
        self.travel = self.travel or Travel.arrived()
        self._waited_for += min(dt, 0.25)       # the loading of this computer is not that of the other
        if self._waited_for > PATIENCE:
            logger.warning("[HostedSession] the other computer does not load the level")
            self._link.close(LOST)
            self._part()
            return ""
        return "En attente de Sora..." if self._waited_for > BLINK else ""

    def _repeat(self) -> None:
        """Send the same picture again, at the pace of the game: some may be lost."""
        if self._unsent >= self._fixed_dt:
            self._tell()

    def render(self, gfx: Gfx) -> None:
        super().render(gfx)
        if self.notice:
            with gfx.ui():
                draw_notice(gfx, self.notice)

    def _step(self, keys: dict, dt: float) -> None:
        self._fresh = False
        if self.joined:
            self.partner_keys = self._remote.tick()
            sora = partner.find(self.level)
            if (sora is not None and sora.eid not in self.engine.absent and partner.directed(self.level) is None
                    and (self.cinematic is None or not self.cinematic.active) and self._left is None):
                partner.take(self.level)        # it was hidden when its player came
        super()._step(keys, dt)
        self._tell()

    def _tell(self) -> None:
        """Send what this screen shows, and what was heard."""
        self._unsent = 0.0
        if self._link is not None and self.level is not None:
            for effect in self._effects:
                self._link.send(effect)
            self._link.send(capture(self), sure=False)
            self._tell_story()
        self._effects.clear()

    def _tell_story(self) -> None:
        """Send the notebook when it has changed: signs only."""
        now = self.main.name, tuple(self.main.found), tuple(self.notebook.notes)
        if now == self._told:
            return
        self._told = now
        entries, missing = self.story()
        self._link.send({"kind": "notebook", "missing": missing, "entries": [
            [list(title), list(text), kept] for title, text, kept in veiled(entries)[-ENTRIES:]]})
