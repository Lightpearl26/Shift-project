# -*- coding: utf-8 -*-

"""
game_libs.cinematic.player
___________________________________________________________________________________________________
Description:
    A scene running in a game: time, dialogs, sounds, skipping, and the hand given back at its end
    whatever happened.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
import traceback
from typing import TYPE_CHECKING

# import game_libs
from .. import logger
from ..assets_registry import AssetsRegistry
from ..dialog.runtime import DialogRuntime
from ..ecs_core import systems
from ..geometry import Vector2
from ..header import ComponentTypes as C
from ..managers.audio import AudioManager
from ..managers.cinematic import CinematicManager
from ..managers.event import KeyState
from ..rendering.level_renderer import LevelRenderer
from .overlay import draw_overlay
from .script import CinematicError, Passage, cuts, last_music, sounds_between, stops
from .stage import Stage

if TYPE_CHECKING:
    from ..level_session import LevelSession
    from ..rendering.gfx import Gfx

LANDING: float = 2.0        # seconds left to a hero in the air to land
SKIPPING: float = 1.5       # seconds Action is held to skip
RETURN: float = 0.5         # seconds the camera and the screen take to come back


# ----- CinematicPlayer class ----- #
class CinematicPlayer:
    """
    CinematicPlayer object

    tick() is called before the engine at each logic tick.

    Attributes:
        - active (bool): The player's keys belong to the scene.
        - done (bool): Nothing is left of the scene on the screen.
        - skip (float): How far Action has been held, from 0 to 1.
    """

    def __init__(self, session: LevelSession, name: str, by: int | None = None) -> None:
        """
        Args:
            - session (LevelSession): Game where the scene is played.
            - name (str): Name of the scene.
            - by (int | None): Entity whose script asked for it; None: the level, at its start.
        """
        scene = AssetsRegistry.load_cinematic(name)
        if scene.level != session.level.name:
            raise CinematicError(f"La cinématique « {name} » se passe dans le niveau « {scene.level} ».")
        self.name: str = name
        self.replay: bool = scene.replay
        self.active: bool = True
        self.done: bool = False
        self.skip: float = 0.0
        self.black: float = 0.0
        self.bars: float = 0.0
        self.t: float = -1.0                    # before the first instant
        self.dialog: DialogRuntime | None = None
        self._session: LevelSession = session
        self._by: int | None = by
        self._stage: Stage = Stage(session.level, scene)
        self._passage: Passage = scene.passages[0]
        self._stops: list[tuple[float, str]] = stops(self._passage)
        self._landing: float = 0.0 if by is None else LANDING
        self._fresh: bool = False               # Action has been let go since the start
        self._before: tuple[float, float] = (0.0, 0.0)      # black and bars at the last tick
        self._back: float = 0.0                 # time since the end
        self._from: Vector2 | None = None       # where the camera was at the end, when it moved
        self._veil: tuple[float, float] = (0.0, 0.0)        # black and bars at the end

    # ----- Time ----- #
    def tick(self, keys: dict[str, KeyState], dt: float) -> None:
        """Advance the scene, then the return to the game. No error comes out of it."""
        self._before = (self.black, self.bars)
        try:
            if self.active:
                self._play(keys, dt)
            else:
                self._come_back(dt)
        except Exception:
            logger.error(f"Cinematic [{self.name}] stopped:\n{traceback.format_exc()}")
            if self.active:
                self._end(0.0, 0.0)
            else:
                self._session.level.camera_held, self.done = False, True

    def _play(self, keys: dict[str, KeyState], dt: float) -> None:
        self._fresh = self._fresh or not keys.get("ACTION")
        self.skip = min(1.0, self.skip + dt / SKIPPING) if self._fresh and keys.get("ACTION") else 0.0
        if self._stage.passage is None and (self.skip >= 1 or self._landed(dt)):
            self._stage.start(self._passage)
        if self.skip >= 1:
            self._finish()
        elif self._stage.passage is not None:
            self._advance(keys, dt)

    def _landed(self, dt: float) -> bool:
        level = self._session.level
        state = level.engine.get_component(level.player.eid, C.STATE)
        self._landing -= dt
        return self._landing <= 0 or state is None or state.has_flag("ON_GROUND")

    def _advance(self, keys: dict[str, KeyState], dt: float) -> None:
        talking = self.dialog is not None and self.dialog.active
        if talking:
            if KeyState.PRESSED in (keys.get("ACTION"), keys.get("JUMP")):
                self.dialog.press()
            self.dialog.update(dt)
        if talking:
            self._show(self.t)                  # who is followed may move
            return
        target = 0.0 if self.t < 0 else min(self.t + dt, self._passage.length)
        said = bool(self._stops) and self._stops[0][0] <= target
        if said:
            target, dialog = self._stops.pop(0)
        self._show(target)
        if said:
            if self.dialog is None:
                self.dialog = DialogRuntime.for_game()
            self.dialog.start(dialog)
        elif target >= self._passage.length:
            self._finish()

    def _show(self, t: float) -> None:
        """Go to an instant, with the sounds on the way."""
        frame = self._stage.show(t)
        if cuts(self._passage, self.t, t):
            LevelRenderer.update(self._session.level)       # not drawn on the way
        for kind, name in sounds_between(self._passage, self.t, t):
            if kind == "se":
                AudioManager.play_se(name)
            else:
                self._session.set_music(kind, name)
        self.t, self.black, self.bars = t, frame.black, frame.bars

    # ----- End ----- #
    def _finish(self) -> None:
        """The state at the end of the scene, whether it was watched or skipped."""
        frame = self._stage.show(self._passage.length)
        for kind, name in last_music(self._passage).items():
            self._session.set_music(kind, name)
        self._end(frame.black, frame.bars)

    def _end(self, black: float, bars: float) -> None:
        """Give the hand back; the camera and the screen then come back by themselves."""
        level = self._session.level
        self.active, self.skip = False, 0.0
        self.black, self.bars = self._veil = (black, bars)
        if self.dialog is not None:
            self.dialog.stop()
        moved = level.camera_held
        try:
            self._stage.release(self._by)
        except Exception:
            logger.error(f"Cinematic [{self.name}] badly ended:\n{traceback.format_exc()}")
            level.engine.held.clear()
            level.camera_held = False
        CinematicManager.mark_done(self.name)
        if moved:
            self._from = Vector2(level.camera.pos)
            if black >= 1:                      # nobody sees it move
                level.camera.pos = self._goal()
                self._from = None
                LevelRenderer.update(level)
            level.camera_held = self._from is not None

    def _come_back(self, dt: float) -> None:
        self._back += dt
        u = min(1.0, self._back / RETURN)
        self.black, self.bars = (value * (1 - u) for value in self._veil)
        level = self._session.level
        if self._from is not None:
            level.camera.pos = self._from.lerp(self._goal(), u * u * (3 - 2 * u))
        if u >= 1:
            level.camera_held, self.done = False, True

    def _goal(self) -> Vector2:
        """Where the game would put the camera, from where the scene left it."""
        level = self._session.level
        level.camera.pos, level.camera_held = Vector2(self._from), False
        systems.camera_system(level.engine, level, 1e9)
        level.camera_held = True
        return Vector2(level.camera.pos)

    # ----- Drawing ----- #
    def render(self, gfx: Gfx, alpha: float) -> None:
        """Draw what is above the level."""
        black, bars = (a + (b - a) * alpha for a, b in zip(self._before, (self.black, self.bars)))
        with gfx.ui():
            draw_overlay(gfx, gfx.size, black, bars, 0)
            if self.dialog is not None and self.dialog.active:
                self.dialog.render(gfx)
            draw_overlay(gfx, gfx.size, 0, 0, self.skip)
