# -*- coding: utf-8 -*-

"""
editor.history
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Unlimited undo and redo of everything done since the editor was opened.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from dataclasses import dataclass
from itertools import count
from typing import Callable

Action = Callable[[], None]


@dataclass
class _Step:
    label: str
    actions: list[tuple[Action, Action]]    # (do, undo)
    state: int                              # token of the state reached by this step


# ----- History class ----- #
class History:
    """
    History object

    Each state has a token: undoing a step gives back the token of the state before it, so a
    document is unmodified when the token is the one of its last save.
    """

    def __init__(self) -> None:
        self._tokens = count(1)
        self._initial: int = 0
        self._done: list[_Step] = []
        self._undone: list[_Step] = []
        self._group: _Step | None = None
        self._depth: int = 0

    @property
    def state(self) -> int:
        """Token of the current state."""
        if self._group is not None and self._group.actions:
            return self._group.state
        return self._done[-1].state if self._done else self._initial

    @property
    def can_undo(self) -> bool:
        """There is something to undo."""
        return bool(self._done or (self._group and self._group.actions))

    @property
    def can_redo(self) -> bool:
        """There is something to redo."""
        return bool(self._undone)

    def apply(self, label: str, do: Action, undo: Action) -> None:
        """Run do and remember how to undo it."""
        do()
        self._undone.clear()
        if self._group is not None:
            self._group.actions.append((do, undo))
        else:
            self._done.append(_Step(label, [(do, undo)], next(self._tokens)))

    def begin(self, label: str) -> None:
        """Everything done until end() is a single step."""
        self._depth += 1
        if self._group is None:
            self._group = _Step(label, [], next(self._tokens))

    def end(self) -> None:
        """Close the group; an empty one leaves no step."""
        self._depth = max(0, self._depth - 1)
        if self._depth == 0:
            self._close()

    def cancel(self) -> None:
        """Undo what the open group did and forget it."""
        group, self._group, self._depth = self._group, None, 0
        for _, undo in reversed(group.actions if group is not None else []):
            undo()

    def _close(self) -> None:
        group, self._group, self._depth = self._group, None, 0
        if group is not None and group.actions:
            self._done.append(group)

    def undo(self) -> str | None:
        """Undo the last step; returns its label. An open group is closed first."""
        self._close()
        if not self._done:
            return None
        step = self._done.pop()
        for _, undo in reversed(step.actions):
            undo()
        self._undone.append(step)
        return step.label

    def redo(self) -> str | None:
        """Do again the last step undone; returns its label."""
        self._close()
        if not self._undone:
            return None
        step = self._undone.pop()
        for do, _ in step.actions:
            do()
        self._done.append(step)
        return step.label
