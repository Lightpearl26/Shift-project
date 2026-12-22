# -*- coding: utf-8 -*-

"""
game_libs.level_session
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    A level being played: fixed timestep simulation, dialogs, scenes, music and rendering. Shared by
    the game scene and the level editor, so that both run exactly the same game.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING, Callable

# import game_libs
from . import config, logger
from .assets_registry import AssetsRegistry
from .dialog.runtime import DialogRuntime
from .ecs_core.ai.action import look
from .ecs_core.engine import Engine
from .header import ComponentTypes as C
from .managers.audio import AudioManager
from .managers.cinematic import CinematicManager
from .managers.dialog import DialogManager
from .managers.display import DisplayManager
from .managers.event import EventManager, KeyState
from .rendering.action_prompt import draw_prompt
from .rendering.level_renderer import LevelRenderer
from .rendering.tilemap_renderer import TilemapRenderer

if TYPE_CHECKING:
    from .cinematic.player import CinematicPlayer
    from .level.level import Level
    from .rendering.gfx import Gfx

MAX_SUBSTEPS: int = 5       # logic ticks caught up in one frame, at most
MUSIC_FADE_MS: int = 500
DIALOG_KEYS: tuple[str, ...] = ("JUMP", "ACTION")       # those that go on during a scene


def apply_player_controls(engine: Engine, keys: dict) -> None:
    """Push the input devices' key states into entities controlled by the player."""
    for eid in engine.get_entities_with(C.CONTROLLED):
        controlled = engine.get_component(eid, C.CONTROLLED)
        if controlled.source == "player":
            controlled.key_state = dict(keys)


# ----- LevelSession class ----- #
class LevelSession:
    """
    LevelSession object

    load() then enter() start the level, update() and render() run it, leave() stops it.

    Attributes:
        - cinematic (CinematicPlayer | None): The scene being played.
    """

    def __init__(self, level_name: str, scenes: bool = True) -> None:
        """
        Args:
            - level_name (str): Name of the level to play.
            - scenes (bool): False: no scene is played, whoever asks for it goes on.
        """
        self.scenes: bool = scenes
        self.cinematic: CinematicPlayer | None = None
        self._played: set[str] = set()          # scenes that are not to be played again
        self._waited: set[str] = set()          # keys that count again once released
        self.level_name: str = level_name
        self.engine: Engine = Engine()
        self.level: Level | None = None
        self._accumulator: float = 0.0
        self._alpha: float = 0.0
        self._fixed_dt: float = 1.0 / config.TPS_MAX if config.TPS_MAX > 0 else 0.0
        self._dialog: DialogRuntime | None = None
        self._dialog_name: str | None = None
        self.bgm: str = ""          # what plays: that of the map until set_music()
        self.bgs: str = ""

    # ----- Life cycle ----- #
    def load(self) -> None:
        """Load (or reload) the level and forget everything of the previous game."""
        self.level = AssetsRegistry.load_level(self.level_name, self.engine)
        self._accumulator = self._alpha = 0.0
        self._dialog = self._dialog_name = None
        DialogManager.clear()
        CinematicManager.clear()
        self.cinematic, self._played, self._waited = None, set(), set()
        if self.level.cinematic:
            CinematicManager.request(self.level.cinematic)
        self.bgm, self.bgs = self.level.tilemap.bgm or "", self.level.tilemap.bgs or ""
        TilemapRenderer.clear_cache()
        LevelRenderer.forget()
        LevelRenderer.update(self.level)

    def enter(self) -> None:
        """Start showing the level, or show it again where leave() stopped it."""
        DisplayManager.enter_gameplay()
        if self.bgm:
            AudioManager.play_bgm(self.bgm, fadein_ms=MUSIC_FADE_MS)
        if self.bgs:
            AudioManager.play_bgs(self.bgs, fadein_ms=MUSIC_FADE_MS)

    def leave(self) -> None:
        """Stop showing the level; the game stays as it is."""
        self._stop_music("bgm")
        self._stop_music("bgs")
        DisplayManager.leave_gameplay()

    def set_music(self, category: str, name: str) -> None:
        """Change the music ("bgm") or the ambience ("bgs"); an empty name stops it."""
        if name == getattr(self, category):
            return
        if category == "bgs" or not name:
            self._stop_music(category)      # play_bgm() replaces the music by itself
        setattr(self, category, name)
        if name:
            play = AudioManager.play_bgm if category == "bgm" else AudioManager.play_bgs
            play(name, fadein_ms=MUSIC_FADE_MS)

    def _stop_music(self, category: str) -> None:
        if category == "bgm" and self.bgm:
            AudioManager.stop_bgm(fadeout_ms=MUSIC_FADE_MS)
        elif category == "bgs" and self.bgs:
            AudioManager.stop("bgs", self.bgs, fadeout_ms=MUSIC_FADE_MS)

    # ----- Frame ----- #
    def update(self, dt: float) -> None:
        """Advance the simulation by dt seconds, in fixed steps."""
        if self.level is None:
            return
        self._accumulator += dt
        AudioManager.set_listener(*self.engine.get_component(self.level.player.eid, "Hitbox").pos)

        if self._fixed_dt <= 0.0:
            self._step(EventManager.get_keys(), dt)
            self._alpha = self._accumulator = 0.0
            self._update_dialogs(dt)
            return

        substeps = 0
        while self._accumulator >= self._fixed_dt and substeps < MAX_SUBSTEPS:
            EventManager.update(self._fixed_dt)
            self._step(EventManager.get_keys(), self._fixed_dt)
            self._accumulator -= self._fixed_dt
            substeps += 1

        self._alpha = min(self._accumulator / self._fixed_dt, 1.0)
        self._update_dialogs(dt)

    def _step(self, keys: dict, dt: float) -> None:
        LevelRenderer.update(self.level)
        self._start_cinematic()
        scene = self.cinematic
        busy = scene is not None and scene.active
        if scene is not None:
            scene.tick(keys, dt)
            while self.cinematic is not scene:  # another one follows it at once, or several when skipping
                scene = self.cinematic
                scene.tick(keys, 0.0)
            if scene.done:
                self.cinematic = None
            if busy:
                if not scene.active:            # the last press was for the scene
                    self._waited = {key for key in DIALOG_KEYS if keys.get(key)}
                keys = {}
        self._waited = {key for key in self._waited if keys.get(key) or not keys}
        keys = {key: KeyState.RELEASED if key in self._waited else state for key, state in keys.items()}
        action = self.level.action
        action.near = None if busy else look(self.level)
        if action.near is not None and keys.get("ACTION") == KeyState.PRESSED:
            action.asked = action.near
            if keys.get("JUMP") == KeyState.PRESSED:        # the same button: it answers, and does not jump
                keys["JUMP"] = KeyState.RELEASED
                self._waited.add("JUMP")
        apply_player_controls(self.engine, keys)
        self.engine.update(self.level, dt)
        action.asked = None

    def _start_cinematic(self) -> None:
        """Play the next scene asked for, once the previous one is over."""
        while self.cinematic is None and (asked := CinematicManager.request_next()):
            name, by = asked
            self.cinematic = self._open_cinematic(name, by)
            if self.cinematic is None:
                CinematicManager.mark_done(name)
            elif self._dialog and self._dialog.active:
                self._dialog.stop()
                DialogManager.mark_done(self._dialog_name)
                self._dialog_name = None

    def _open_cinematic(self, name: str, by: int | None, last: CinematicPlayer | None = None) -> CinematicPlayer | None:
        """A scene ready to be played, or None when it is not to be."""
        from .cinematic.player import CinematicPlayer       # the managers import this module
        if not self.scenes or name in self._played:
            return None
        scene = None
        try:
            scene = CinematicPlayer(self, name, by, last)
        except Exception as e:                  # whatever a damaged file causes: the game goes on
            logger.error(f"Cinematic [{name}] not played: {e}")
        if scene is None or not scene.replay:
            self._played.add(name)
        return scene

    def follow(self, last: CinematicPlayer, name: str, by: int | None) -> bool:
        """A scene goes on with another one. False when that one cannot be played."""
        scene = self._open_cinematic(name, by, last)
        if scene is not None:
            self.cinematic = scene
        return scene is not None

    def render(self, gfx: Gfx) -> None:
        """Draw the level using interpolated transforms, then the scene or the dialog box."""
        if self.level is None:
            return
        LevelRenderer.render(gfx, self.level, self._alpha)
        near = self.level.action.near
        if near is not None:
            with gfx.ui():
                draw_prompt(gfx, self.level, near, self._alpha, EventManager.label_of("ACTION"))
        if self.cinematic is not None:
            self.cinematic.render(gfx, self._alpha)
        if self._dialog and self._dialog.active:
            with gfx.ui():
                self._dialog.render(gfx)

    def _update_dialogs(self, dt: float) -> None:
        if self.cinematic is not None and self.cinematic.active:
            return                              # those of the scripts wait for its end
        if self._dialog and self._dialog.active:
            self._run_dialog(self._dialog.update, dt)
            return

        name = DialogManager.request_next()
        if not name:
            return
        if self._dialog is None:
            self._dialog = DialogRuntime.for_game()
        self._dialog_name = name
        self._run_dialog(self._dialog.start_autorun, name)

    def _run_dialog(self, step: Callable[[object], None], value: object) -> None:
        """Start or advance the dialog; whoever waits for it goes on once it ends, or fails."""
        try:
            step(value)
        except (OSError, ValueError) as e:      # it does not exist, or leads to one that does not
            logger.error(f"Dialog [{self._dialog_name}] stopped: {e}")
            self._dialog.stop()
        if not self._dialog.active:
            DialogManager.mark_done(self._dialog_name)
            self._dialog_name = None
