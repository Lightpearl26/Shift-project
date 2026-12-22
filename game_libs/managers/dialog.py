# -*- coding: utf-8 -*-

"""game_libs.managers.dialog
___________________________________________________________________________________________________
Dialog manager acting as a simple queue and I/O pipe.
___________________________________________________________________________________________________
(c) Lafiteau Franck 2026
"""

from __future__ import annotations
from collections import Counter
from typing import Optional


class DialogManager:
    """Global dialog queue with minimal state tracking."""

    _queue: list[str] = []
    _active: Optional[str] = None
    _finished: Counter[str] = Counter()

    @classmethod
    def enqueue(cls, name: str, force: bool = False) -> bool:
        """Queue a dialog name. Returns True if queued or already active."""
        if not name:
            return False
        if cls._active == name or name in cls._queue:
            return True
        if force:
            cls._queue.insert(0, name)
        else:
            cls._queue.append(name)
        return True

    @classmethod
    def request_next(cls) -> Optional[str]:
        """Pop next dialog from the queue and mark it active."""
        if cls._active is not None:
            return None
        if not cls._queue:
            return None
        cls._active = cls._queue.pop(0)
        return cls._active

    @classmethod
    def mark_done(cls, name: str) -> None:
        """Mark a dialog as completed and clear active if matching."""
        if not name:
            return
        cls._finished[name] += 1
        if cls._active == name:
            cls._active = None

    @classmethod
    def finished(cls, name: str) -> int:
        """How many times a dialog has been completed since the last clear()."""
        return cls._finished[name]

    @classmethod
    def suspend(cls) -> object:
        """Forget everything, until resume() is given what this returns."""
        state = list(cls._queue), cls._active, cls._finished.copy()
        cls.clear()
        return state

    @classmethod
    def resume(cls, state: object) -> None:
        """Be again as suspend() has found it."""
        cls.clear()
        queue, cls._active, finished = state
        cls._queue.extend(queue)
        cls._finished.update(finished)

    @classmethod
    def clear(cls) -> None:
        """Clear queue and state."""
        cls._queue.clear()
        cls._finished.clear()
        cls._active = None

    @classmethod
    def remove(cls, name: str) -> None:
        """Remove a dialog name from the queue."""
        if name in cls._queue:
            cls._queue = [n for n in cls._queue if n != name]
