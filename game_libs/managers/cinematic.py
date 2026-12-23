# -*- coding: utf-8 -*-

"""
game_libs.managers.cinematic
___________________________________________________________________________________________________
Description:
    Scenes asked for by the level and its scripts, played one after the other by the session.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from collections import Counter


class CinematicManager:
    """Global queue of scenes, as DialogManager for dialogs."""

    _queue: list[tuple[str, int | None]] = []
    _active: str | None = None
    _finished: Counter[str] = Counter()

    @classmethod
    def request(cls, name: str, by: int | None = None) -> None:
        """Ask for a scene; by: the entity whose script does. One already on its way is not doubled."""
        if name and cls._active != name and all(name != waiting for waiting, _ in cls._queue):
            cls._queue.append((name, by))

    @classmethod
    def request_next(cls) -> tuple[str, int | None] | None:
        """Take the next scene and mark it active."""
        if cls._active is not None or not cls._queue:
            return None
        asked = cls._queue.pop(0)
        cls._active = asked[0]
        return asked

    @classmethod
    def begin(cls, name: str) -> None:
        """A scene starts right after another one, without having been asked for."""
        cls._active = name

    @classmethod
    def mark_done(cls, name: str) -> None:
        """The scene is over, played or not."""
        cls._finished[name] += 1
        if cls._active == name:
            cls._active = None

    @classmethod
    def finished(cls, name: str) -> int:
        """How many times a scene has ended since the last clear()."""
        return cls._finished[name]

    @classmethod
    def finish(cls) -> None:
        """The scene taken last is over, whatever it is."""
        if cls._active is not None:
            cls.mark_done(cls._active)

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
        """Forget everything."""
        cls._queue.clear()
        cls._finished.clear()
        cls._active = None
