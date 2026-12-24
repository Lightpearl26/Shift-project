# -*- coding: utf-8 -*-

"""
game_libs.signals
___________________________________________________________________________________________________
Description:
    What the entities of a level say to one another. A signal has a name and no address: all the
    others hear it at the next tick, whatever their order, and their scripts say what to do of it.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Iterable


@dataclass
class Signals:
    """
    Signals object: those of a level

    Attributes:
        - sent (list[tuple[str, int]]): Name and sender of those that will be heard at the next tick.
        - heard (dict[int, set[str]]): By entity, until its script runs.
        - answering (dict[int, set[str]]): Those whose situation goes on until the end of its actions.
        - muted (bool): None is heard: a signal starts a whole situation, never a branch alone.
    """
    sent: list[tuple[str, int]] = field(default_factory=list)
    heard: dict[int, set[str]] = field(default_factory=dict)
    answering: dict[int, set[str]] = field(default_factory=dict)
    muted: bool = False

    def deliver(self, listeners: Iterable[int]) -> None:
        """What was sent during the last tick is heard by all of these, but not by its sender."""
        sent, self.sent = self.sent, []
        for eid in listeners if sent else ():
            names = {name for name, sender in sent if sender != eid}
            if names:
                self.heard.setdefault(eid, set()).update(names)

    def hears(self, eid: int, name: str) -> bool:
        """An entity has just heard a signal, or is doing what it does then."""
        return not self.muted and (name in self.heard.get(eid, ()) or name in self.answering.get(eid, ()))
