# -*- coding: utf-8 -*-

"""
game_libs.departure
___________________________________________________________________________________________________
Description:
    A level as its players first had it in their hands, after the scene it starts with: where it
    starts again, without seeing this scene twice.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING

# import game_libs
from .header import ComponentTypes as C

if TYPE_CHECKING:
    from .level.level import Level


# ----- Departure class ----- #
class Departure:
    """Departure object: made from a level, then put on the same one read again."""

    def __init__(self, level: Level, bgm: str, bgs: str) -> None:
        self.bgm, self.bgs = bgm, bgs
        self._grid = [row[:] for row in level.tilemap.grid]
        self._places = [self._look(level, entity) for entity in self._cast(level)]

    @staticmethod
    def _cast(level: Level) -> list:
        """The player and the entities of the file: those made during the game are made again."""
        return [level.player, *level.entities[:level.loaded]]

    @staticmethod
    def _look(level: Level, entity) -> tuple:
        engine = level.engine
        hitbox, xdir = engine.get_component(entity.eid, C.HITBOX), engine.get_component(entity.eid, C.XDIRECTION)
        absent = entity.eid in engine.absent and not engine.vanished.get(entity.eid)    # its script begins again
        return (hitbox and tuple(hitbox.pos), xdir and xdir.value, absent, entity.eid in engine.vanished, entity.sprite)

    def put(self, level: Level) -> None:
        """Bring a level just loaded to this state."""
        from .cinematic.stage import move, forget_paths        # the physics import the session, through the managers
        level.tilemap.grid[:] = [row[:] for row in self._grid]
        forget_paths(level)
        for entity, (place, side, absent, vanished, sprite) in zip(self._cast(level), self._places):
            if place is not None:
                move(level, entity.eid, place)
            if side is not None:
                level.engine.get_component(entity.eid, C.XDIRECTION).value = side
            if absent:
                level.engine.absent.add(entity.eid)
                if vanished:
                    level.engine.vanished[entity.eid] = False       # it hears the signals
            entity.sprite = sprite
