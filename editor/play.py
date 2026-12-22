# -*- coding: utf-8 -*-

"""
editor.play
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Plays the level being edited, saved or not, without leaving the editor.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from copy import deepcopy
from typing import TYPE_CHECKING
import traceback

# import external modules
from pyvkgame import EventType, keys

# import game_libs
from game_libs import config, logger
from game_libs.assets_registry import AssetsRegistry
from game_libs.level_session import LevelSession
from game_libs.managers.audio import AudioManager
from game_libs.managers.dialog import DialogManager
from game_libs.managers.display import DisplayManager
from game_libs.rendering.entity_renderer import EntityRenderer
from game_libs.rendering.tilemap_renderer import TilemapRenderer
from game_libs.ui import theme

# import editor
from .entity_model import PLAYER
from .script_model import CHANGES
from .validation import Problem, check

if TYPE_CHECKING:
    from game_libs.rendering.gfx import Gfx
    from .app import EditorApp


# ----- PlayMode class ----- #
class PlayMode:
    """
    PlayMode object

    start(), then update() and render() every frame until Escape, an error or stop(). The game
    runs on a copy of the documents: the level being edited never changes.

    Attributes:
        - session (LevelSession | None): The game running, None until the level is loaded.
        - scenes (bool): The scenes are played.
    """

    def __init__(self, app: EditorApp) -> None:
        self.app: EditorApp = app
        self.session: LevelSession | None = None
        self.scenes: bool = True
        self._announced: bool = False           # the waiting message has been shown
        self._entered: bool = False
        self._skip: bool = False                # do not play the time spent loading

    # ----- Life cycle ----- #
    def start(self, at: tuple[float, float] | None = None) -> bool:
        """
        Play the level from its start, or with the player at a point of the level, without the
        scene of the start. False, with a message, when a problem prevents it.
        """
        app = self.app
        if app.model.level is None:
            return False
        app.tools.finish()
        app.scene.stop()
        app.stop_listening()
        app.problems = app.check()
        matter = app.problems if self.scenes else app.check(scenes=False)
        if matter and matter[0].blocking:
            app.show_problems = True
            app.notify(f"Impossible de jouer : {matter[0].message}", error=True)
            return False
        app.play_problems = []
        app.keep_copy()                         # whatever happens in the game
        AssetsRegistry.clear_memory()
        AssetsRegistry.clear_cache()            # files may have been modified elsewhere
        for (kind, name), doc in app.model.documents.items():
            data = doc.data
            if kind == "level" and at is not None:
                data = _starting_at(data, *at)
            AssetsRegistry.set_memory(kind, name, data["text"] if kind in CHANGES else data)
        self.session, self._announced, self._entered = None, False, False
        app.mode = "play"
        return True

    def _load(self) -> None:
        """Load the level; it may take a few seconds."""
        session = LevelSession(self.app.model.level.name, scenes=self.scenes)
        session.load()
        self.session, self._skip, self._entered = session, True, True
        session.enter()

    def stop(self, error: str | None = None) -> None:
        """Back to the editor, as it was; error: message to show."""
        app, session = self.app, self.session
        if app.mode != "play":
            return
        app.mode, self.session = "edit", None
        if session is not None and session.level is not None:
            app.play_problems = self._stopped(session)
            app.check_in = 0.0
        try:
            if self._entered:
                session.leave()
        finally:
            DisplayManager.leave_gameplay()
            DisplayManager.set_canvas(app.canvas_size())
            DisplayManager.show_cursor(True)
            AudioManager.stop_all(fadeout_ms=300)
            DialogManager.clear()
            TilemapRenderer.clear_cache()
            EntityRenderer._last_pos.clear()
            AssetsRegistry.clear_cache()
            app.reload_level()
        if error:
            app.notify(error, error=True)

    def _stopped(self, session: LevelSession) -> list[Problem]:
        """What failed during the game: scenes, levels, then behaviours of the entities."""
        model, level = self.app.model, session.main
        found = [Problem(False, f"La cinematique « {name} » n'a pas pu se jouer pendant la partie : ouvrez son niveau "
                                "pour voir ce qui manque.", scene=(name, 0)) if kind == "cinematic" else
                 Problem(False, f"Le niveau « {name} » n'a pas pu se charger pendant la partie : ouvrez-le pour voir ce "
                                "qui manque.") for kind, name in session.failed]
        if level.name != model.level.name:      # the player went to another one
            return found
        placed = level.entities[:len(model.entities())]           # not Sora, made during the game
        for index, entity in ((PLAYER, level.player), *enumerate(placed)):
            if entity.eid in level.ai_errors:
                shown = self.app.type_label(str(model.entity(index).get("name")))
                found.append(Problem(
                    False, f"« {shown} » s'est arrete pendant la partie a cause d'une erreur.",
                    model.hitbox(index)[:2], index))
        return found

    def _fail(self) -> None:
        """An error of the game: say it and go back to the editor."""
        logger.error("[Editor] Play: " + traceback.format_exc())
        self.stop("La partie s'est arretee a cause d'une erreur. Votre travail est intact ; "
                  "le detail est dans le journal.")

    # ----- Frame ----- #
    def update(self, dt: float) -> None:
        """Advance the game, or load it once the waiting message is on the screen."""
        window = DisplayManager.window
        if any(e.type == EventType.KEY_DOWN and e.key == keys.ESCAPE for e in window.events):
            self.stop()
            return
        try:
            if self.session is None:
                if self._announced:
                    self._load()
                else:                   # not in start(): the frame of the editor is not over
                    DisplayManager.set_canvas(config.WINDOW_SIZE)
                    DisplayManager.show_cursor(False)
                return
            if window.minimized:
                return
            if any(e.type == EventType.KEY_DOWN and e.key == keys.F2 for e in window.events):
                self.session.swap()
            self.session.update(0.0 if self._skip else dt)
            self._skip = False
            if self.session.finished:
                self.stop()
                self.app.notify("Sortie atteinte : la partie est finie.")
        except Exception:
            self._fail()

    def render(self, gfx: Gfx) -> None:
        """Draw the game."""
        if self.session is None:
            font, (width, height) = theme.text_font(), gfx.size
            text = "Preparation du niveau…   (Echap pour revenir a l'editeur)"
            gfx.draw_text(font, text, round((width - font.measure(text)[0]) / 2), height // 2,
                          theme.TEXT)
            self._announced = True
            return
        self.session.render(gfx)

    def frame(self, dt: float) -> bool:
        """One frame of the game; False when nothing could be drawn (minimised window)."""
        self.update(dt)
        if self.app.mode != "play":
            return True
        if not DisplayManager.begin_frame():
            return False
        try:
            self.render(DisplayManager.gfx)
        except Exception:
            self.app.end_frame()                # the canvas cannot change during a frame
            self._fail()
        return True


# ----- Helpers ----- #
def _starting_at(level: dict, x: float, y: float) -> dict:
    """Copy of the data of a level, with the player and the camera at a point, and no scene at the start."""
    level = deepcopy(level)
    level.pop("cinematic", None)
    level["player"]["Hitbox"] = {**(level["player"].get("Hitbox") or {}), "x": round(x), "y": round(y)}
    level["camera"].update(x=round(x), y=round(y))
    return level
