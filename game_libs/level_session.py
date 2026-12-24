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
from functools import partial
from typing import TYPE_CHECKING, Callable

# import game_libs
from . import config, devices, logger, partner, perils, pulse, reading, spawning, teleport
from .assets_registry import AssetsRegistry
from .cinematic.overlay import draw_overlay
from .departure import Departure
from .dialog.runtime import DialogRuntime
from .ecs_core.ai.action import look
from .ecs_core.engine import Engine
from .ecs_core import systems
from .header import ComponentTypes as C
from .level_travel import LeftLevel, Travel
from .managers.audio import AudioManager
from .managers.cinematic import CinematicManager
from .managers.dialog import DialogManager
from .managers.display import DisplayManager
from .managers.event import EventManager, KeyState
from .managers.options import OptionsManager
from .notebook import Entry, Notebook, veiled
from .rendering.action_prompt import draw_prompt
from .rendering.abilities import draw_icons
from .rendering.device_view import draw_items
from .rendering.level_renderer import LevelRenderer
from .rendering.name_tag import draw_name
from .rendering.reading_view import draw_reading, pages
from .rendering.tilemap_renderer import TilemapRenderer

if TYPE_CHECKING:
    from .cinematic.player import CinematicPlayer
    from .level.level import Level
    from .rendering.gfx import Gfx

MAX_SUBSTEPS: int = 5       # logic ticks caught up in one frame, at most
MUSIC_FADE_MS: int = 500
SEEN: float = 0.35          # seconds during which what made the hero fail is seen
NAME_TIME: float = 2.0      # seconds the name of who is directed stays, after a change
DIALOG_KEYS: tuple[str, ...] = ("JUMP", "ACTION")       # those that go on during a scene


def apply_player_controls(engine: Engine, keys: dict, partner_keys: dict | None = None) -> None:
    """Push the key states of each player into the entities they control."""
    for eid in engine.get_entities_with(C.CONTROLLED):
        controlled = engine.get_component(eid, C.CONTROLLED)
        if controlled.source == "player":
            controlled.key_state = dict(keys)
        elif controlled.source == partner.SOURCE:
            controlled.key_state = dict(partner_keys or {})


# ----- LevelSession class ----- #
class LevelSession:
    """
    LevelSession object

    load() then enter() start the level, update() and render() run it, leave() stops it.

    Attributes:
        - cinematic (CinematicPlayer | None): The scene being played.
        - level (Level | None): The one on the screen; that of the game is main.
        - travel (Travel | None): On the way from a level to another.
        - failed (list[tuple[str, str]]): What could not be shown since load(): ("cinematic" or
          "level", its name).
        - partner_keys (dict[str, KeyState]): What the player of Sora holds, when there are two.
        - finished (bool): The last way out has been taken: there is nothing more to play.
        - serial (int): Grows each time another level takes the screen.
        - named (str): Name to show: who has just been taken with swap().
        - notebook (Notebook): The story objects found.
    """

    def __init__(self, level_name: str, scenes: bool = True, shared: bool = False,
                 notebook: Notebook | None = None) -> None:
        """
        Args:
            - level_name (str): Name of the level to play.
            - scenes (bool): False: no scene is played, whoever asks for it goes on.
            - shared (bool): Two players at once: Sora is directed by partner_keys from the start.
            - notebook (Notebook | None): None: what is found is forgotten with the game.
        """
        self.shared: bool = shared
        self.partner_keys: dict[str, KeyState] = {}
        self.scenes: bool = scenes
        self.notebook: Notebook = notebook or Notebook()
        self.cinematic: CinematicPlayer | None = None
        self._played: set[str] = set()          # scenes that are not to be played again
        self._waited: set[str] = set()          # keys that count again once released
        self.failed: list[tuple[str, str]] = []
        self.travel: Travel | None = None       # the black between two levels
        self._left: LeftLevel | None = None     # the level of the game, during a scene somewhere else
        self._late: bool = False                # the next time given counts the loading of a level
        self._departure: Departure | None = None        # where the level starts again
        self.finished: bool = False
        self.serial: int = 0
        self.named: str = ""
        self._named_for: float = 0.0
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
        self._begin(AssetsRegistry.load_level(self.level_name, self.engine))
        self.failed = []
        self.travel, self.finished = None, False
        self.bgm, self.bgs = self.level.tilemap.bgm or "", self.level.tilemap.bgs or ""
        if self.level.cinematic and self._elsewhere(self.level.cinematic):
            self._start_cinematic()             # dark from the first image

    def _begin(self, level: Level, departure: Departure | None = None) -> None:
        """Start a game in a level just loaded. departure: it is played again, from there."""
        self._dialog = self._dialog_name = None
        DialogManager.clear()
        CinematicManager.clear()
        self._left, self._played, self._waited = None, set(), set()
        self._departure = departure
        if departure is not None:
            departure.put(level)
        elif level.cinematic:
            CinematicManager.request(level.cinematic)
        self.named = ""
        if self.shared:
            partner.take(level)
        self._show(level)

    def _show(self, level: Level) -> None:
        """Another level takes the place of the one on the screen."""
        self.engine, self.level, self.cinematic = level.engine, level, None
        self.serial += 1
        self._accumulator = self._alpha = 0.0
        TilemapRenderer.clear_cache()
        LevelRenderer.forget()
        LevelRenderer.update(level)
        DisplayManager.reset_history()

    def enter(self) -> None:
        """Start showing the level, or show it again where leave() stopped it."""
        DisplayManager.enter_gameplay()
        if self.bgm:
            AudioManager.play_bgm(self.bgm, fadein_ms=MUSIC_FADE_MS)
        if self.bgs:
            AudioManager.play_bgs(self.bgs, fadein_ms=MUSIC_FADE_MS)

    def leave(self) -> None:
        """Stop showing the level; the game stays as it is."""
        OptionsManager.play_as("menu")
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

    def _play_music_of(self, level: Level) -> None:
        self.set_music("bgm", level.tilemap.bgm or "")
        self.set_music("bgs", level.tilemap.bgs or "")

    def _stop_music(self, category: str) -> None:
        if category == "bgm" and self.bgm:
            AudioManager.stop_bgm(fadeout_ms=MUSIC_FADE_MS)
        elif category == "bgs" and self.bgs:
            AudioManager.stop("bgs", self.bgs, fadeout_ms=MUSIC_FADE_MS)

    @property
    def dialog(self) -> DialogRuntime | None:
        """The one on the screen, of the scene or of the game."""
        for one in (self.cinematic and self.cinematic.dialog, self._dialog):
            if one is not None and one.active:
                return one
        return None

    # ----- Who is directed ----- #
    def swap(self) -> bool:
        """Direct Sora instead of Kael, or Kael again. False when it is not possible now."""
        level = self.level
        if self.shared or level is None or self.travel is not None or self.cinematic is not None and self.cinematic.active:
            return False
        if partner.directed(level) is not None:
            self._back_to_hero()
            return True
        taken = partner.take(level)
        if taken:
            level.watched = partner.directed(level)
            self._name("Sora")
        return taken

    def _back_to_hero(self) -> None:
        partner.give_back(self.level)
        self.level.watched = None
        self._name("Kael")

    def _name(self, name: str) -> None:
        self.named, self._named_for = name, NAME_TIME

    # ----- Frame ----- #
    def update(self, dt: float) -> None:
        """Advance the simulation by dt seconds, in fixed steps."""
        if self.level is None:
            return
        OptionsManager.play_as("kael" if self.level.watched is None else "sora")
        if self._late:                          # a level has just been loaded: this time has not been played
            dt, self._late = 0.0, False
        if self.travel is not None and not self._fade(self.travel, dt):
            return
        self._named_for -= dt
        if self._named_for <= 0:
            self.named = ""
        self._accumulator += dt
        heard = self.level.player.eid if self.level.watched is None else self.level.watched
        AudioManager.set_listener(*self.engine.get_component(heard, "Hitbox").pos)

        if self._fixed_dt <= 0.0:
            self._step(EventManager.get_keys(), dt)
            self._alpha = self._accumulator = 0.0
            self._update_dialogs(dt)
            return

        substeps = 0
        while self._accumulator >= self._fixed_dt and substeps < MAX_SUBSTEPS and not self._leaving:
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
            if not scene.active and not self._leaving:          # it was stopped by an error
                self.go_home(scene.black)
            if scene.done and not self._leaving:        # what it leaves is there until the black
                self.cinematic = None
            if busy:
                if not scene.active:            # the last press was for the scene
                    self._waited = {key for key in DIALOG_KEYS if keys.get(key)}
                keys = {}
        self._waited = {key for key in self._waited if keys.get(key) or not keys}
        keys = {key: KeyState.RELEASED if key in self._waited else state for key, state in keys.items()}
        action, found = self.level.action, len(self.level.found)
        if not busy and self.level.watched in self.engine.absent:       # a scene has hidden it
            self._back_to_hero()
        if self._departure is None and not self._leaving and self._left is None and (
                self.cinematic is None or not self.cinematic.active):
            self._departure = Departure(self.level, self.bgm, self.bgs)
        alone = self.level.watched is not None              # the only player directs Sora
        if busy:
            reading.close(self.level)
        elif self.level.reading is not None and not alone:
            self._read_on(keys)
            keys = {}                                       # Kael does not move meanwhile
        action.near = None if (busy or alone or self._leaving or self.dialog is not None
                               or self.level.reading is not None) else look(self.level)
        if action.near is not None and keys.get("ACTION") == KeyState.PRESSED:
            action.asked = action.near
            if keys.get("JUMP") == KeyState.PRESSED:        # the same button: it answers, and does not jump
                keys["JUMP"] = KeyState.RELEASED
                self._waited.add("JUMP")
        theirs = {} if busy else self.partner_keys
        apply_player_controls(self.engine, {} if alone else keys, keys if alone else theirs)
        self.level.crushed.clear()
        self.level.struck.clear()
        if not busy:
            pulse.tick(self.level, dt)
            theirs = keys if alone else theirs
            talking = alone and self.dialog is not None         # the same key makes it go on
            if theirs.get(pulse.KEY) == KeyState.PRESSED and not talking and partner.directed(self.level) is not None:
                pulse.release(self.level)
        self.engine.update(self.level, dt)
        spawning.tick(self.level)
        if not busy:
            partner.keep_on_map(self.level)
            devices.tick(self.level, dt)
            sora = partner.directed(self.level)
            able = sora is not None and sora not in self.engine.absent and self.level.stunned <= 0
            reading.look(self.level, sora if able else None,
                         theirs.get("ACTION") == KeyState.PRESSED and not (alone and self.dialog is not None))
            self._see_perils(dt)
        action.asked = None
        if len(self.level.found) > found:
            self._name(f"Carnet : {self.level.found[-1][0]}")

    def _read_on(self, keys: dict) -> None:
        """Turn the page of what Kael reads, or close it after the last one."""
        pressed = {key for key in DIALOG_KEYS if keys.get(key) == KeyState.PRESSED}
        self._waited |= {key for key in DIALOG_KEYS if keys.get(key)}       # not for what comes next
        if pressed:
            self.level.reading.page += 1
            if self.level.reading.page >= len(pages(self.level.reading.text)):
                self.level.reading = None

    # ----- Notebook ----- #
    def _keep_found(self) -> None:
        """The level is finished: what was found there is kept for good."""
        self.notebook.keep(self.level_name, self.main.found)

    def story(self) -> tuple[list[Entry], int]:
        """What the notebook shows to who is directed, and how many objects are missing."""
        level = self.level and self.main
        found = level.found if level else []
        entries, missing = self.notebook.entries(self.level_name, found), self.notebook.missing(self.level_name, found)
        return entries if level is None or level.watched is None else veiled(entries), missing

    def _see_perils(self, dt: float) -> None:
        """What happens to the players where they are."""
        level, hero, sora = self.level, self.level.player.eid, partner.find(self.level)
        if perils.fallen(level, hero) or perils.hurt(level, hero) or hero in level.crushed:
            self._fail()
            return
        if level.stunned > dt:
            level.stunned -= dt
        elif level.stunned > 0:
            partner.wake(level)
        elif sora is not None and sora.eid not in self.engine.absent and (
                perils.hurt(level, sora.eid) or sora.eid in level.crushed):
            AudioManager.play_se("Cancel", position=tuple(self.engine.get_component(sora.eid, C.HITBOX).pos))
            partner.stun(level)
        way = perils.way_out(level, hero)
        if way == "":
            if not self.finished:
                self._keep_found()
            self.finished = True
        elif level.sent is not None:
            (name, place), level.sent = level.sent, None
            if ("level", name) not in self.failed and not self.go_to(name, place=place):
                self.fail("level", name)
        elif way is not None and ("level", way) not in self.failed:
            if self.go_to(way):
                self._keep_found()
            else:
                self.fail("level", way)

    def _start_cinematic(self) -> None:
        """Play the next scene asked for, once the previous one is over."""
        while self.cinematic is None and not self._leaving and (asked := CinematicManager.request_next()):
            name, by = asked
            if self._elsewhere(name):           # a level starting so is not seen first
                self._leave(partial(self._go_to_scene, name, by), 1.0 if by is None else 0.0)
            else:
                self.cinematic = self._open_cinematic(name, by)
                if self.cinematic is None:
                    CinematicManager.mark_done(name)
                    continue
            if self._dialog and self._dialog.active:
                self._dialog.stop()
                DialogManager.mark_done(self._dialog_name)
                self._dialog_name = None

    def _open_cinematic(self, name: str, by: int | None, last: CinematicPlayer | None = None) -> CinematicPlayer | None:
        """A scene ready to be played, or None when it is not to be."""
        from .cinematic.player import CinematicPlayer       # the managers import this module
        if not self.scenes or name in self._played:
            return None
        scene = None
        partner.wake(self.level)
        try:
            scene = CinematicPlayer(self, name, by, last)
        except Exception as e:                  # whatever a damaged file causes: the game goes on
            logger.error(f"Cinematic [{name}] not played: {e}")
            self.fail("cinematic", name)
        if scene is None or not scene.replay:
            self._played.add(name)
        return scene

    def follow(self, last: CinematicPlayer, name: str, by: int | None) -> bool:
        """A scene goes on with another one. False when that one cannot be played."""
        if self._elsewhere(name):
            self._leave(partial(self._go_to_scene, name, by), last.black)
            return True
        scene = self._open_cinematic(name, by, last)
        if scene is not None:
            self.cinematic = scene
        return scene is not None

    def fail(self, kind: str, name: str) -> None:
        """Remember a scene or a level that could not be shown."""
        if (kind, name) not in self.failed:
            self.failed.append((kind, name))

    # ----- From level to level ----- #
    @property
    def main(self) -> Level:
        """The level of the game, even while a scene happens somewhere else."""
        return self._left.level if self._left is not None else self.level

    @property
    def _leaving(self) -> bool:
        """The game waits for another level."""
        return self.travel is not None and self.travel.waiting

    def _leave(self, go: Callable[[], None], black: float, pause: float = 0.0) -> None:
        """Let the black fall, from this one and after a pause, then call go() to show another level."""
        if self.travel is not None:
            black = max(black, self.travel.black)
        self.travel = Travel(go, black, pause)

    def _fade(self, travel: Travel, dt: float) -> bool:
        """Advance the black; False while the game has to wait."""
        waited = travel.waiting
        travel.tick(dt)
        if travel.done:
            self.travel = None
        if waited and not travel.waiting:
            self._late = True
        return not waited

    def go_to(self, level_name: str, black: float = 0.0, place: tuple[float, float] | None = None) -> bool:
        """Leave for another level, from its start or a place of it. False when there is none of this name."""
        if not AssetsRegistry.exists("level", level_name):
            logger.error(f"Level [{level_name}] not found: the game stays in [{self.level.name}]")
            return False
        self._leave(partial(self._change_level, level_name, place), black)
        return True

    def _fail(self) -> None:
        """The hero has failed: what did it is seen for an instant, then the level starts again."""
        AudioManager.play_se("Land_Hard")
        hero = self.engine.get_component(self.level.player.eid, C.HITBOX).rect
        self.engine.hidden.difference_update([*perils.dangers(self.level, hero),
                                              self.level.struck.get(self.level.player.eid)])
        self._leave(self._again, 0.0, SEEN)

    def restart(self) -> None:
        """Start the level again, as the players first had it."""
        if self.level is not None and not self._leaving:
            self._leave(self._again, 1.0)

    def _again(self) -> None:
        level = self._read_level(self.level_name)
        if level is None:
            self.fail("level", self.level_name)
            return
        alone, departure = self.level.watched is not None, self._departure
        self._begin(level, departure)
        if departure is None:
            self._play_music_of(level)
        else:
            self.set_music("bgm", departure.bgm)
            self.set_music("bgs", departure.bgs)
        if alone and partner.take(level):
            level.watched = partner.directed(level)

    def go_home(self, black: float = 0.0) -> bool:
        """Leave the place of a scene for the level of the game. False when it is already there."""
        if self._left is not None:
            self._leave(self._go_back, black)
        return self._left is not None

    def _change_level(self, name: str, place: tuple[float, float] | None = None) -> None:
        level = self._read_level(name)
        if level is not None and place is not None:
            level.cinematic = ""                # it shows the hero at the start
            try:
                teleport.place(level, level.player.eid, place)
            except ValueError as e:
                logger.error(f"Level [{name}]: {e}: the hero is at its start")
            systems.camera_system(level.engine, level, 1e9)
        if level is None:
            self.fail("level", name)
        if level is not None:
            if name != self.level_name:
                self._keep_found()
            self.level_name = name
            self._begin(level)
            self._play_music_of(level)
        elif self._left is not None:
            self._go_back()
        elif self.cinematic is not None:
            self.cinematic.give_back()

    @staticmethod
    def _read_level(name: str, scene: str | None = None) -> Level | None:
        """A level in an engine of its own, or None when it cannot be loaded."""
        try:
            return AssetsRegistry.load_level(name, Engine(), scene=scene)
        except Exception as e:                  # whatever a damaged file causes: the game goes on
            logger.error(f"Level [{name}] not loaded: {type(e).__name__}: {e}")
            return None

    def _elsewhere(self, name: str) -> bool:
        """A scene is to be played, and happens in another level."""
        if not self.scenes or name in self._played:
            return False
        try:
            place = AssetsRegistry.load_cinematic(name).level
        except (OSError, ValueError):           # said when it is opened
            return False
        return place != self.level.name and AssetsRegistry.exists("level", place)

    def _go_to_scene(self, name: str, by: int | None) -> None:
        """Show the level where a scene happens, and play it there."""
        place = AssetsRegistry.load_cinematic(name).level
        if self._left is not None and place == self._left.level.name:
            by = self._left.by
            self._go_back()
        else:
            level = self._read_level(place, name)
            if level is None:
                self.fail("cinematic", name)
                self._played.add(name)
                self._go_back()
                return
            if self._left is None:
                self._suspend(by)
            by = None
            self._show(level)
            self._play_music_of(level)
        CinematicManager.begin(name)
        self.cinematic = self._open_cinematic(name, by)
        if self.cinematic is None:
            self._go_back()

    def _suspend(self, by: int | None) -> None:
        """Put the level of the game aside."""
        self._left = LeftLevel(self.engine, self.level, self.bgm, self.bgs, by, CinematicManager.suspend(),
                               DialogManager.suspend())

    def _go_back(self) -> None:
        """Show again the level of the game, where it was left; the scene asked for is over."""
        left, self._left = self._left, None
        if left is not None:
            self._show(left.level)
            CinematicManager.resume(left.scenes)
            DialogManager.resume(left.dialogs)
            self.set_music("bgm", left.bgm)
            self.set_music("bgs", left.bgs)
        self.cinematic = None
        CinematicManager.finish()
        level = self.level                      # nothing is left of a scene that led to another
        level.engine.absent.discard(level.player.eid)
        if level.camera_held:
            level.camera_held, level.camera.zoom, level.camera.shake = False, 1.0, 0.0
            systems.camera_system(level.engine, level, 1e9)
            LevelRenderer.update(level)

    def render(self, gfx: Gfx) -> None:
        """Draw the level using interpolated transforms, then the scene or the dialog box."""
        if self.level is None:
            return
        LevelRenderer.render(gfx, self.level, self._alpha)
        near = self.level.action.near
        if near is not None:
            with gfx.ui():
                draw_prompt(gfx, self.level, near, self._alpha, EventManager.label_of("ACTION"))
        with gfx.ui():
            if self.cinematic is None or not self.cinematic.active:
                draw_icons(gfx, self.level, self._alpha * self._fixed_dt, EventManager.label_of)
                draw_items(gfx, self.level)
                draw_reading(gfx, self.level, self._alpha, EventManager.label_of)
            if self.named:
                draw_name(gfx, self.named)
        if self.cinematic is not None:
            self.cinematic.render(gfx, self._alpha)
        if self._dialog and self._dialog.active:
            with gfx.ui():
                self._dialog.render(gfx)
        if self.travel is not None:
            with gfx.ui():
                draw_overlay(gfx, gfx.size, self.travel.black, 0, 0)

    def _update_dialogs(self, dt: float) -> None:
        if self._leaving or self.cinematic is not None and self.cinematic.active:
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
