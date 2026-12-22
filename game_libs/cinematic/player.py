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
from .script import Cinematic, CinematicError, Frame, Passage, answers_at, cuts, sounds_between, stops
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
        - passage (Passage): The one being played.
    """

    def __init__(self, session: LevelSession, name: str, by: int | None = None,
                 last: CinematicPlayer | None = None) -> None:
        """
        Args:
            - session (LevelSession): Game where the scene is played.
            - name (str): Name of the scene.
            - by (int | None): Entity whose script asked for it; None: the level, at its start.
            - last (CinematicPlayer | None): Scene this one follows, without going back to the game.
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
        camera = session.level.camera
        left = None if last is None else Frame({}, None, {}, last.black, last.bars, camera.zoom, camera.shake)
        if left is not None:
            self.black, self.bars, self.skip = left.black, left.bars, last.skip
        self._scene: Cinematic = scene
        self._chain: set[str] = {name} | (last._chain if last is not None else set())
        self._stage: Stage = Stage(session.level, scene, left)
        self.passage: Passage = scene.passages[0]
        self._stops: list[tuple[float, str]] = stops(self.passage)
        self._links: dict[str, str] = {}        # where the answers of the dialog being said lead
        self._landing: float = 0.0 if by is None or last is not None else LANDING
        self._fresh: bool = last is not None and last._fresh               # Action has been let go since the start
        self._before: tuple[float, float] = (self.black, self.bars)     # at the last tick
        self._back: float = 0.0                 # time since the end
        self._from: Vector2 | None = None       # where the camera was at the end, when it moved
        self._veil: tuple[float, float] = (0.0, 0.0)        # black and bars at the end
        self._lens: tuple[float, float] = (1.0, 0.0)        # zoom and shake at the end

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
            self._session.fail("cinematic", self.name)
            if self.active:
                self._end(0.0, 0.0)
            else:
                self._look(1.0, 0.0)
                self._session.level.camera_held, self.done = False, True

    def _play(self, keys: dict[str, KeyState], dt: float) -> None:
        self._fresh = self._fresh or not keys.get("ACTION")
        choosing = self.dialog is not None and self.dialog.choosing
        holding = self._fresh and not choosing and keys.get("ACTION")       # an answer is not skipped
        self.skip = min(1.0, self.skip + dt / SKIPPING) if holding else 0.0
        if self._stage.passage is None and (self.skip >= 1 or self._landed(dt)):
            self._stage.start(self.passage)
        if self.skip >= 1:
            self._skip()
        elif self._stage.passage is not None:
            self._advance(keys, dt)

    def _landed(self, dt: float) -> bool:
        level = self._session.level
        state = level.engine.get_component(level.player.eid, C.STATE)
        self._landing -= dt
        return self._landing <= 0 or state is None or state.has_flag("ON_GROUND")

    def _advance(self, keys: dict[str, KeyState], dt: float) -> None:
        if self.dialog is not None and self.dialog.active:
            self._talk(keys, dt)
            return
        target = 0.0 if self.t < 0 else min(self.t + dt, self.passage.length)
        said = bool(self._stops) and self._stops[0][0] <= target
        if said:
            target, dialog = self._stops.pop(0)
        self._show(target)
        if said:
            self._say(target, dialog)
        elif target >= self.passage.length:
            self._leave()

    def _say(self, t: float, dialog: str) -> None:
        """Start a dialog of the passage."""
        if self.dialog is None:
            self.dialog = DialogRuntime.for_game()
        self._links = answers_at(self.passage, t, dialog)
        self.dialog.start(dialog)

    def _talk(self, keys: dict[str, KeyState], dt: float) -> None:
        """The dialog goes on; the passage waits for its end."""
        talk, pressed = self.dialog, {key for key, state in keys.items() if state == KeyState.PRESSED}
        if talk.choosing:                       # Up is a jump key too
            if pressed & {"UP", "DOWN"}:
                talk.move(-1 if "UP" in pressed else 1)
            elif "ACTION" in pressed:
                talk.press()
        elif pressed & {"ACTION", "JUMP"}:
            talk.press()
        talk.update(dt)
        self._show(self.t)                      # who is followed may move
        target = None if talk.active else self._answered()
        if target is not None:
            self._enter(target)

    def _answered(self) -> str | None:
        """The passage of the last answer that has one."""
        return next((self._links[answer] for answer in reversed(self.dialog.answers) if answer in self._links), None)

    def _enter(self, name: str) -> None:
        """Go on with another passage, from the state everything is in."""
        self.passage = self._scene.passage(name)
        self._stops, self._links, self.t = stops(self.passage), {}, -1.0
        self._stage.start(self.passage)

    def _leave(self) -> None:
        """The passage is over."""
        after = self.passage.next
        if after is not None and after[0] == "passage":
            self._enter(after[1])
        else:
            self._finish(after)

    def _show(self, t: float) -> None:
        """Go to an instant, with the sounds on the way."""
        frame = self._stage.show(t)
        if cuts(self.passage, self.t, t):
            LevelRenderer.update(self._session.level)       # not drawn on the way
        for kind, name in sounds_between(self.passage, self.t, t):
            if kind == "se":
                AudioManager.play_se(name)
            else:
                self._session.set_music(kind, name)
        self.t, self.black, self.bars = t, frame.black, frame.bars

    # ----- Skipping ----- #
    def _skip(self) -> None:
        """Go at once to the next choice, which has to be answered, or to the end of the scene."""
        crossed: set[str] = set()               # from their start: this one may have asked before
        while True:
            answered = None
            if self.dialog is not None and self.dialog.active:
                if self._hush():
                    return
                answered = self._answered()
            while self._stops and answered is None:
                t, dialog = self._stops.pop(0)
                self._pass(t)
                try:
                    self._say(t, dialog)
                    if self._hush():
                        return
                except (OSError, ValueError) as e:      # not worth losing the end of the scene
                    logger.error(f"Dialog [{dialog}] skipped: {e}")
                    self.dialog.stop()
            if answered is None:
                self._pass(self.passage.length)
                after = self.passage.next
                if after is None or after[0] != "passage" or after[1] in crossed:
                    again = after is not None and (after[0] == "passage" or after[0] == "cinematic" and after[1] in self._chain)
                    self._finish(None if again else after)
                    return
                answered = after[1]
            crossed.add(answered)
            self._enter(answered)

    def _hush(self) -> bool:
        """Skip the dialog; True when it stops at a choice."""
        if not self.dialog.skip():
            return False
        self.skip, self._fresh = 0.0, False
        LevelRenderer.update(self._session.level)       # nothing is drawn on the way
        return True

    def _pass(self, t: float) -> None:
        """The state at an instant, without what was heard on the way."""
        frame = self._stage.show(t)
        music = {kind: name for kind, name in sounds_between(self.passage, self.t, t) if kind != "se"}
        for kind, name in music.items():
            self._session.set_music(kind, name)
        self.t, self.black, self.bars = t, frame.black, frame.bars

    # ----- End ----- #
    def _finish(self, after: tuple[str, str] | None = None) -> None:
        """Give the hand back, or go on with another scene or level: ("cinematic" or "level", its name)."""
        kind, follower = after or ("", "")
        if kind == "cinematic" and self._session.follow(self, follower, self._by):
            self.active, self.done = False, True
            held = self._session.level.camera_held
            self._stage.release(self._by, over=False)
            self._session.level.camera_held = held
            CinematicManager.mark_done(self.name)
            CinematicManager.begin(follower)
        elif kind == "level" and self._session.go_to(follower, self.black) or self._session.go_home(self.black):
            self.active, self.skip = False, 0.0         # what it shows stays until the screen is black
            if self.dialog is not None:
                self.dialog.stop()
        else:
            self._end(self.black, self.bars)

    def give_back(self) -> None:
        """The level it was leaving for cannot be shown."""
        self._end(self.black, self.bars)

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
            self._from, self._lens = Vector2(level.camera.pos), (level.camera.zoom, level.camera.shake)
            if black >= 1:                      # nobody sees it move
                self._look(1.0, 0.0)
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
            way = u * u * (3 - 2 * u)
            level.camera.pos = self._from.lerp(self._goal(), way)
            zoom, shake = self._lens
            self._look(zoom + (1 - zoom) * way, shake * (1 - way))
        if u >= 1:
            level.camera_held, self.done = False, True

    def _look(self, zoom: float, shake: float) -> None:
        self._session.level.camera.zoom, self._session.level.camera.shake = zoom, shake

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
