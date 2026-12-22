# -*- coding: utf-8 -*-

"""
game_libs.net.hosted
___________________________________________________________________________________________________
Description:
    The game of Kael when Sora may be played from another computer: this one runs everything, takes
    the keys of Sora from the link, and sends a picture of the game after each tick.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING

# import game_libs
from .. import logger, partner
from ..level_session import LevelSession
from ..managers.audio import AudioManager
from ..notebook import Notebook, veiled
from .keys import RemoteKeys
from .link import OVER, Link, Listener
from .protocol import ProtocolError
from .state import ENTRIES, capture

if TYPE_CHECKING:
    from ..level.level import Level

EFFECTS: int = 32           # sounds told at each tick, at most


# ----- HostedSession class ----- #
class HostedSession(LevelSession):
    """
    HostedSession object

    A LevelSession that somebody may join or leave at any time; until then, the script of Sora
    directs it, and swap() works.
    """

    def __init__(self, level_name: str, listener: Listener, notebook: Notebook | None = None) -> None:
        super().__init__(level_name, notebook=notebook)
        self._told: tuple | None = None         # what the notebook of the other player holds
        self._listener: Listener = listener
        self._link: Link | None = None
        self._remote: RemoteKeys = RemoteKeys()
        self._effects: list[dict] = []
        self._unsent: float = 0.0               # time since the last picture

    @property
    def joined(self) -> bool:
        """Somebody plays Sora."""
        return self._link is not None

    # ----- Life cycle ----- #
    def enter(self) -> None:
        super().enter()
        if self._link is not None:              # what was pressed during the pause was not for the game
            self._link.poll()
        self._remote.clear()
        AudioManager.on_effect = self._hear

    def leave(self) -> None:
        AudioManager.on_effect = None
        super().leave()

    def close(self) -> None:
        """The game is over: nobody can join it any more."""
        if self._link is not None:
            self._link.close(OVER)
        self._listener.close()

    def _show(self, level: Level) -> None:
        super()._show(level)
        self._remote.clear()                    # nor what was pressed under the black

    def swap(self) -> bool:
        """Only when playing alone."""
        return not self.joined and super().swap()

    # ----- The other player ----- #
    def _meet(self) -> None:
        """See who has come or left, and what they hold."""
        if self._link is not None:
            try:
                for message in self._link.poll():
                    if message["kind"] != "keys":
                        raise ProtocolError(f"{message['kind']} from the guest")
                    self._remote.feed(message)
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

    def _join(self, link: Link) -> None:
        logger.info("[HostedSession] Sora is played from another computer")
        self._name("Sora a rejoint la partie")
        self._link, self.shared, self._told = link, True, None
        self._remote.clear()
        self._effects.clear()
        if self.level is not None:
            self.level.watched = None           # Kael was directing it, alone
            partner.take(self.main)

    def _part(self) -> None:
        logger.info(f"[HostedSession] Sora is left to its script: {self._link.reason}")
        self._name("Sora a quitte la partie")
        self._link, self.shared, self.partner_keys = None, False, {}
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
        super().update(dt)
        self._unsent += dt
        if self.travel is not None and self._unsent >= self._fixed_dt:      # no tick goes on under the black
            self._tell()

    def _step(self, keys: dict, dt: float) -> None:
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
