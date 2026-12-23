# -*- coding: utf-8 -*-

"""
editor.app
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Window of the level editor: main loop, top bar, shortcuts, and the level of the engine that
    mirrors the documents being edited.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from math import ceil
from pathlib import Path
from time import sleep
from typing import TYPE_CHECKING, Callable, Sequence
import traceback

# import external modules
from pyaudiogame import PyAudioGameError
import pyvkgame as pv

# import game_libs
from game_libs import config, logger
from game_libs.assets_cache import AssetsCache
from game_libs.assets_registry import AssetsRegistry
from game_libs.ecs_core.engine import Engine
from game_libs.geometry import Rect
from game_libs.managers.audio import AudioManager
from game_libs.managers.display import DisplayManager
from game_libs.managers.event import EventManager
from game_libs.managers.options import OptionsManager
from game_libs.navigation import build as navigation_build
from game_libs.rendering.tilemap_renderer import TilemapRenderer
from game_libs.ui import LEFT, MIDDLE, RIGHT, InputFrame, Ui, contains, cut_bottom, cut_left, cut_right
from game_libs.ui import cut_top, pad, theme

# import editor
from .block_editor import BlockEditor
from .block_panels import palette, script_view
from .block_settings import block_panel
from .entity_panels import draw_point_labels, drop_type
from .entity_settings import entity_panel, type_panel
from .entity_rules import display_name
from .speech import Speech, write
from .speech_editor import SpeechEditor
from .speech_panels import speech_list, speech_panel, speech_view
from .dialogs import Choose, Confirm, Dialog, ImportSprite, NameDialog, NewLevel, OpenLevel, Publish
from .drafts import Draft
from .model import PLAYER, Change, Document, EditorModel
from .panels import SOUNDS, TOOL_BUTTONS, background_banner, draw_marks, left_panel, level_panel
from .panels import panel_area, problems_bar
from .play import PlayMode
from .recovery import Recovery
from .scene_editor import SceneEditor
from .scene_panels import scene_banner, scene_list, scene_message, scene_panel
from .scene_passages import passage_tabs, tabs_height
from .script_model import CHANGES
from .storage import IMAGES, IMPORTS, TEMPLATES, ExternalChange, Storage, StorageError, check_word
from .timeline import TIMELINE, timeline
from .tools import ToolBox
from .validation import Problem, check, quoted
from .viewport import Overlays, Viewport

if TYPE_CHECKING:
    from game_libs.level.level import Level
    from game_libs.level.tilemap import TilemapData
    from .entity_settings import Target
    from .tile_ops import Cell

TITLE: str = "Editeur Shift"
WINDOW_SIZE: tuple[int, int] = (1600, 900)
MIN_SIZE: tuple[int, int] = (1280, 720)
TOP_BAR, LEFT_PANEL, RIGHT_PANEL, BOTTOM_BAR = 44, 300, 320, 28
MESSAGE_TIME: float = 6.0       # seconds
CHECK_DELAY: float = 0.3        # seconds without a change before looking for problems
MAX_ERRORS: int = 3             # in a row at the same place before giving up


# ----- EditorApp class ----- #
class EditorApp:
    """
    EditorApp object

    Attributes:
        - model (EditorModel): Documents and actions.
        - tools (ToolBox): Drawing tools.
        - level (Level | None): Objects of the engine mirroring the model, only for drawing.
        - dialog (Dialog | None): Window waiting for an answer.
        - failed (bool): The editor stops because of an error it could not get over.
    """

    def __init__(self, root: Path = Path("."), drafts: Path | None = None) -> None:
        """drafts: folder, in root, where what is saved waits to be published; None: the game is written."""
        self.model: EditorModel = EditorModel(Storage(root, drafts))
        AssetsRegistry.drafts = None if drafts is None else str(Path(root) / drafts)
        self.waiting: int = 0                   # files not published yet
        self.tools: ToolBox = ToolBox(self.model)
        self.ui: Ui = Ui()
        self.viewport: Viewport = Viewport()
        self.overlays: Overlays = Overlays()
        self.recovery: Recovery = Recovery(Path(root) / "cache/editor")
        self.play: PlayMode = PlayMode(self)
        self.mode: str = "edit"                 # or "play"
        self.tab: str = "scenery"               # of the left panel
        self.chosen_type: str | None = None     # type of entity whose settings are shown
        self.types: list[str] = []              # types of entities, the player first
        self.uses: dict[str, int] = {}          # level -> its entities of the type shown
        self.scripts: list[str] = []            # behaviours of the project
        self.templates: dict[str, str] = {}     # behaviours delivered with the editor -> their title
        self.dialogs: list[str] = []            # those a behaviour can say
        self.cinematics: list[str] = []         # and play
        self.levels: list[str] = []             # a scene can lead to
        self.blocks: BlockEditor = BlockEditor(self)
        self.speech: SpeechEditor = SpeechEditor(self)
        self.scene: SceneEditor = SceneEditor(self)
        self.sprites: list[str] = []            # images of entities
        self._scenery_tool: str = "brush"       # tool to take again when leaving the entities
        self.problems: list[Problem] = []
        self.play_problems: list[Problem] = []  # found by the last game, until the next change
        self.show_problems: bool = False
        self.check_in: float | None = None      # seconds before looking for problems
        self.shared: list[str] = []             # other levels using the map
        self.users: dict[str, list[str]] = {}   # map opened -> other levels showing it
        self.tilesets: list[str] = []
        self.sounds: dict[str, list[str]] = {category: [] for category in (*SOUNDS, "se")}
        self.listening: tuple[str, str] | None = None   # (category, name) being played
        self.level: Level | None = None
        self.dialog: Dialog | None = None
        self.message, self.message_error, self._message_time = "", False, 0.0
        self.failed: bool = False
        self.capture: bool = False              # keep the pixels of the next frame
        self.captured = None
        self._engine: Engine = Engine()
        self._drawable: dict[str, bool] = {}    # entities tried by reload_level()
        self._after_field: Callable[[], object] | None = None      # to do once the field is left
        self._closing: bool = False
        self._fit: bool = False                 # show the whole map once the view has its size
        self._point: tuple[float, float] | None = None      # to show in the middle, likewise
        self._grab: tuple[float, float] | None = None
        self._errors: tuple[str, int] = ("", 0)
        self.model.listeners.append(self._on_change)

    # ----- Life cycle ----- #
    def init(self, window: pv.Window | None = None, renderer: pv.Renderer | None = None,
             session=None) -> None:
        """Open the window (or adopt existing objects, as tests do)."""
        window = window or pv.Window(TITLE, *WINDOW_SIZE)
        renderer = renderer or pv.Renderer(window, vsync=True, app_name="Shift editor")
        DisplayManager.init(window, renderer, show_cursor=True)
        renderer.post_effects = []              # the colours as they are in the files
        AudioManager.init(session)
        OptionsManager.load()                   # keys and volumes of the player, never written
        EventManager.use(OptionsManager.get_key_bindings(), OptionsManager.get_gamepad_bindings())
        for name in ("master", "bgm", "bgs", "me", "se"):
            getattr(AudioManager, f"set_{name}_volume")(OptionsManager.get(f"{name}_volume"))
        self._update_title()
        self.offer_recovery()

    def shutdown_editor(self) -> None:
        """Forget what the editor lent to the game libraries."""
        self.stop_listening()
        if self.failed:
            self.recovery.release()             # offered at the next start
        else:
            self.recovery.clear()
        AssetsRegistry.clear_memory()
        AssetsRegistry.drafts = None

    def should_close(self) -> bool:
        """The main loop must stop."""
        return self._closing

    # ----- Frame ----- #
    def run_frame(self) -> None:
        """One iteration of the main loop; an error shows a message instead of stopping it."""
        DisplayManager.tick()
        try:
            AudioManager.update()
            self._check_close()
            if self.mode == "play":
                if not self.play.frame(min(DisplayManager.get_delta_time(), 0.25)):
                    sleep(0.02)
                return
            DisplayManager.set_canvas(self.canvas_size())
            if not DisplayManager.begin_frame():        # minimised
                sleep(0.02)
                return
            dt = min(DisplayManager.get_delta_time(), 0.25)
            self.ui.begin(DisplayManager.gfx, InputFrame.from_window(DisplayManager.window,
                                                                     DisplayManager.renderer, dt))
            self._edit_frame(dt)
            self.ui.end()
            self._errors = ("", 0)
        except Exception as e:
            self._on_error(e)
        finally:
            self.end_frame()

    def end_frame(self) -> None:
        """Present the frame when one was started, even after an error."""
        if not DisplayManager.renderer.in_frame:
            return
        if self.capture:
            DisplayManager.gfx.end()
            self.captured, self.capture = DisplayManager.renderer.end_frame(capture=True), False
        else:
            DisplayManager.end_frame()

    def _on_error(self, error: Exception) -> None:
        logger.error("[Editor] " + traceback.format_exc())
        last = traceback.extract_tb(error.__traceback__)[-1]
        place = f"{last.filename}:{last.lineno}"
        count = self._errors[1] + 1 if self._errors[0] == place else 1
        self._errors = (place, count)
        self.dialog = None                      # it may be what fails, as the panel of a selection
        self.chosen_type, self.tools.entities.chosen = None, []
        self.tools.entities.pointing = None
        self.blocks.close()
        self.speech.close()
        self.scene.close()
        self.tools.finish()
        self.model.history.end()
        self.notify("Une erreur est survenue, votre travail est conserve. "
                    "Le detail est dans le journal.", error=True)
        if count >= MAX_ERRORS:
            self.keep_copy()
            self.failed = self._closing = True

    def canvas_size(self) -> tuple[int, int]:
        """Size the interface is drawn in."""
        return canvas_size(DisplayManager.window.framebuffer_size)

    def _check_close(self) -> None:
        if DisplayManager.should_close() and not self._closing:
            DisplayManager.window.cancel_close()
            if self.mode == "edit" and self.ui.focus is not None and self.dialog is None:
                self.ui.focus = None            # what is being typed is stored first
                self._after_field = lambda: self.when_saved(self._close)
                return
            self.play.stop()
            self.when_saved(self._close)

    def _close(self) -> None:
        self._closing = True

    # ----- Editing ----- #
    def _edit_frame(self, dt: float) -> None:
        ui = self.ui
        width, height = ui.gfx.size
        ui.gfx.draw_rect((0, 0, width, height), theme.PANEL_DARK)
        if self.model.level is not None:
            self._check_level(dt)
            self._warn_copy(self.recovery.update(dt, self.model))
        self._draw_panels(dt)
        after, self._after_field = self._after_field, None
        if after is not None:
            after()                             # the panels have just stored what was typed
        elif ui.focus is not None and self.dialog is None:
            self._after_field = next((action for combo, action in (("ctrl+s", self.save),
                                                                   ("f5", self.play.start))
                                      if ui.frame.shortcut(combo)), None)
            if self._after_field is not None:
                ui.focus = None
        if self.level is not None and self.map_shown:
            if self.shown_level is self.level or not self.scene.game_view:
                self._update_view()
            if self.blocks.picking is not None:
                self.blocks.pick()
            elif self.blocks.name is None and self.tab == "scenes":
                self.scene.tool.use_mouse()
            elif self.blocks.name is None:
                self._use_tools()
            for tilemap in self._tilemaps():    # that of the scene has the same tiles
                tilemap.tileset.update_animation(dt)
        if not ui.wants_keyboard and self.dialog is None:
            self._shortcuts()
        if self.tab == "scenes":
            self.scene.sync()                   # the mouse may have changed it
        if self.map_shown:
            self._draw_map()
        self._draw_message(dt)
        if ui.frame.dropped and self.model.level is not None and self.dialog is None:
            self.drop_files(ui.frame.dropped)
        if self.dialog is not None:
            self.dialog.draw(self)

    def _layout(self) -> tuple[Rect, Rect, Rect, Rect, Rect]:
        """(top bar, left panel, right panel, bottom bar, map)."""
        top, rest = cut_top(Rect(0, 0, *self.ui.gfx.size), TOP_BAR)
        bottom, rest = cut_bottom(rest, BOTTOM_BAR)
        left, rest = cut_left(rest, LEFT_PANEL)
        right, rest = cut_right(rest, RIGHT_PANEL)
        return top, left, right, bottom, rest

    def _draw_panels(self, dt: float) -> None:
        top, left, right, bottom, view = self._layout()
        keys = None
        if self.tab == "scenes" and self.blocks.name is None and self.scene.ready:
            height = TIMELINE + tabs_height(self)
            keys = cut_bottom(Rect(left.x, left.y, right.right - left.x, left.h), height)[0]
            left, right, view = (cut_bottom(rect, height)[1] for rect in (left, right, view))
        self._top_bar(top)
        for rect in (left, right, bottom):
            self.ui.panel(rect)
        if self.model.level is not None:
            if self.blocks.name is not None:
                palette(self, panel_area(left))
                block_panel(self, panel_area(right))
                view = problems_bar(self, bottom, view)
                if self.blocks.shown:           # it may have been closed by the panel
                    script_view(self, view)
                self.viewport.rect = view
                return
            left_panel(self, panel_area(left))
            self._right_panel(panel_area(right))
            if self.tab == "dialogs":
                view = problems_bar(self, bottom, view)
                self.speech.update(dt)
                speech_view(self, view)
                self.viewport.rect = view
                return
            if self.tab == "scenes":
                view = problems_bar(self, bottom, view)
                if keys is not None and self.scene.ready:   # the panels may have closed it
                    timeline(self, passage_tabs(self, keys))
                self.scene.update(dt)
                if self.scene.level is not None:
                    view = scene_banner(self, view)
                else:
                    scene_message(self, view)
                self.viewport.rect = view
                return
            # they take their place on the map, so that a click on them never reaches it
            view = background_banner(self, problems_bar(self, bottom, view))
        self.viewport.rect = view

    def _right_panel(self, rect: Rect) -> None:
        """Settings of what is chosen, or of the level."""
        if self.tab == "dialogs":
            speech_panel(self, rect)
        elif self.tab == "scenes":
            scene_panel(self, rect)
        elif self.tab == "entities" and self.tools.entities.chosen:
            entity_panel(self, rect)
        elif self.tab == "entities" and self.chosen_type is not None:
            type_panel(self, rect)
        else:
            level_panel(self, rect)

    def check(self, scenes: bool = True) -> list[Problem]:
        """Problems of the level, of the behaviour and of the scene opened. scenes: as in check()."""
        return check(self.model, self.blocks.name, self.speech.rows_of, self.scene.name, scenes,
                     self.speech.answer_rows_of)

    def _check_level(self, dt: float) -> None:
        """Look for problems once the user has stopped for a moment."""
        if self.check_in is None:
            return
        self.check_in -= dt
        if self.check_in <= 0:
            self.check_in = None
            self.problems = self.check() + self.play_problems
            self.users = {name: self.model.other_users(name)
                          for kind, name in self.model.documents if kind == "tilemap"}
            self.shared = self.users[self.model.map.name]
            self._count_uses()
            self.blocks.count_users()
            self.speech.count_uses()
            self.scene.count_uses()

    def _top_bar(self, rect: Rect) -> None:
        ui, opened = self.ui, self.model.level is not None
        ui.panel(rect)
        area = pad(rect, 7)

        def button(id: str, text: str, action: Callable[[], None], **options) -> None:
            nonlocal area
            width = theme.text_font().measure(text)[0] + 18 if text else 34
            place, area = cut_left(area, width)
            area = cut_left(area, 4)[1]
            if ui.button(id, place, text, **options):
                action()

        button("new", "Nouveau", self.ask_new, tooltip="Nouveau niveau (Ctrl+N)")
        button("open", "Ouvrir", self.ask_open, tooltip="Ouvrir un niveau (Ctrl+O)")
        button("save", "Enregistrer", self.save, enabled=self.model.dirty,
               tooltip="Enregistrer tout ce qui a change (Ctrl+S)" if self.model.storage.drafts is None else
               "Enregistrer tout ce qui a change dans un brouillon ; le jeu ne change pas (Ctrl+S)")
        if self.model.storage.drafts is not None:
            button("publish", f"Publier ({self.waiting})" if self.waiting else "Publier", self.ask_publish,
                   enabled=self.waiting > 0 or self.model.dirty,
                   tooltip="Mettre les brouillons dans le jeu, ou les abandonner")
        button("save_as", "Enregistrer sous", self.ask_save_as, enabled=opened,
               tooltip="Continuer sur une copie du niveau et de sa carte")
        button("duplicate", "Dupliquer", self.ask_duplicate, enabled=opened,
               tooltip="Ecrire une copie du niveau et rester sur celui-ci")
        area = cut_left(area, 8)[1]
        button("undo", "", self.undo, icon="↶", enabled=self.model.history.can_undo,
               tooltip="Annuler (Ctrl+Z)")
        button("redo", "", self.redo, icon="↷", enabled=self.model.history.can_redo,
               tooltip="Retablir (Ctrl+Y)")
        area = cut_left(area, 8)[1]
        shown = self.overlays
        button("grid", "Grille", lambda: _toggle(shown, "grid"), selected=shown.grid,
               tooltip="Montrer les cases")
        button("collisions", "Collisions", lambda: _toggle(shown, "collisions"),
               selected=shown.collisions, tooltip="Montrer les tuiles solides en rouge")
        button("game_frame", "Cadre du jeu", lambda: _toggle(shown, "game_frame"),
               selected=shown.game_frame, tooltip="Montrer ce que le joueur verra a l'ecran")
        width = theme.text_font().measure("Jouer")[0] + 48
        place, area = cut_right(area, width)
        if ui.button("play", place, "Jouer", icon="▶", enabled=opened,
                     tooltip="Jouer le niveau (F5). Maj+F5 : commencer sous la souris. Echap : revenir"):
            self.play.start()
        place, area = cut_right(cut_right(area, 4)[1], theme.text_font().measure("Cinematiques")[0] + 18)
        if ui.button("play_scenes", place, "Cinematiques", enabled=opened, selected=self.play.scenes,
                     tooltip="Jouer aussi les cinematiques du niveau. Eteint : tester le niveau sans les revoir"):
            _toggle(self.play, "scenes")
        ui.label(pad(area, 4), self._level_title(), color=theme.DIM, align="center")

    def _shortcuts(self) -> None:
        frame = self.ui.frame
        for combo, action in (("ctrl+n", self.ask_new), ("ctrl+o", self.ask_open),
                              ("ctrl+s", self.save), ("ctrl+z", self.undo), ("ctrl+y", self.redo),
                              ("ctrl+shift+z", self.redo)):
            if frame.shortcut(combo):
                action()
        if frame.shortcut("f5"):
            self.play.start()
        if self.blocks.name is not None:
            self.blocks.shortcuts()
            return
        if self.level is None or not self.map_shown:
            return
        if frame.shortcut("shift+f5"):
            self.play.start(self._start_point())
        if self.tab == "scenes":
            self.scene.shortcuts()
            return
        tools = self.tools
        for combo, action in (("ctrl+c", tools.copy), ("ctrl+x", self._cut), ("delete", self.remove_selection),
                              ("escape", tools.cancel),
                              ("ctrl+v", self._paste), ("ctrl+d", self._duplicate)):
            if frame.shortcut(combo):
                action()
        for tool, (char, *_) in TOOL_BUTTONS.items():
            if frame.shortcut(char):
                self.open_tab("scenery")
                tools.tool = tool

    def _start_point(self) -> tuple[float, float] | None:
        """Point of the level under the mouse, when it is on the map of the level."""
        view, mouse = self.viewport, self.ui.frame.mouse
        if self.shown_background() is not None or not contains(view.rect, mouse):
            return None
        if self.shown_level is not self.level and self.scene.game_view:
            point = view.game_point(mouse, self.shown_level)
        else:
            point = view.world_at(mouse)
        return point if point is not None and self.on_level(point) else None

    def _cut(self) -> None:
        self.tools.copy()
        self.remove_selection()

    def remove_selection(self) -> None:
        """Erase what is selected, after asking when a scene uses it."""
        chosen = self.tools.entities.chosen if self.tools.tool == "entity" else []
        scenes = sorted({name for index in chosen if index != PLAYER for name in self.model.scenes_of_entity(index)})
        if not scenes:
            self.tools.delete()
            return
        used = ("la cinematique {}, qui ne se jouera" if len(scenes) == 1
                else "les cinematiques {}, qui ne se joueront").format(quoted(scenes))
        self._show(Confirm("Supprimer un personnage d'une cinematique ?",
                           f"Il sert dans {used} plus tant que sa piste n'en est pas retiree. Annuler (Ctrl+Z) le "
                           "ramene.",
                           (("Supprimer", self.tools.delete), ("Annuler", None))))

    def _duplicate(self) -> None:
        if self.tools.tool == "entity":
            self.tools.entities.duplicate()

    def _paste(self) -> None:
        if self.tools.tool == "entity":
            view, mouse = self.viewport, self.ui.frame.mouse
            self.tools.entities.free = False
            self.tools.entities.paste(view.world_at(mouse) if contains(view.rect, mouse) else view.center)
            return
        left_out = self.tools.paste(self._cell_for_paste())
        if left_out:
            self.notify(f"Tuiles non collees, car absentes du jeu de tuiles de cette carte : {left_out}.")

    def _cell_for_paste(self) -> Cell:
        """Tile under the mouse, or the first one shown when it is elsewhere."""
        view, mouse = self.viewport, self.ui.frame.mouse
        return view.cell_at(mouse if contains(view.rect, mouse) else view.rect.topleft)

    # ----- Map ----- #
    @property
    def map_shown(self) -> bool:
        """The map is on the screen, rather than blocks or a dialog."""
        if self.blocks.name is not None:
            return not self.blocks.shown
        return self.tab != "dialogs" and (self.tab != "scenes" or self.scene.level is not None)

    @property
    def shown_level(self) -> Level | None:
        """The level drawn on the map: the one being edited, or as the scene opened makes it."""
        return self.scene.level if self.tab == "scenes" and self.blocks.name is None else self.level

    def _tilemaps(self) -> list[TilemapData]:
        """Map of the engine level, then its background maps."""
        return [self.level.tilemap, *(p.tm for p in self.level.tilemap.parallax if hasattr(p, "tm"))]

    def shown_background(self) -> TilemapData | None:
        """The background map being painted, or None when it is the map of the level."""
        if self.model.active_map == self.level.tilemap.name:
            return None
        return next((tm for tm in self._tilemaps() if tm.name == self.model.active_map), None)

    def _update_view(self) -> None:
        """Move and zoom the view with the mouse."""
        view, frame = self.viewport, self.ui.frame
        if self._fit:
            tilemap = self.shown_background() or self.level.tilemap
            ts = tilemap.tileset.tile_size
            view.fit(tilemap.width * ts, tilemap.height * ts)
            self._fit = False
        if self._point is not None:
            view.center_on(*self._point)
            self._point = None
        over = self.pointing_at_map
        if self._grab is None and over and (MIDDLE in frame.pressed
                                            or (LEFT in frame.pressed and self.panning)):
            self._grab = frame.mouse
        if self._grab is not None:
            view.move_to(view.x - (frame.mouse[0] - self._grab[0]) / view.zoom,
                         view.y - (frame.mouse[1] - self._grab[1]) / view.zoom)
            self._grab = frame.mouse
            if not frame.down & {LEFT, MIDDLE}:
                self._grab = None
        if over and frame.scroll:
            view.zoom_at(frame.mouse, 1 if frame.scroll > 0 else -1)

    @property
    def pointing_at_map(self) -> bool:
        """The mouse is on the map, and the map receives it."""
        return (contains(self.viewport.rect, self.ui.frame.mouse) and not self.ui.wants_mouse
                and self.dialog is None)

    def _use_tools(self) -> None:
        """Give the mouse to the tool."""
        view, frame, tools = self.viewport, self.ui.frame, self.tools
        cell, world = view.cell_at(frame.mouse), view.world_at(frame.mouse)
        tools.free = tools.entities.free = frame.mods.alt
        tools.entities.toggle, tools.entities.pixel = frame.mods.ctrl or frame.mods.shift, 1 / view.zoom
        drop_type(self)
        if tools.busy:
            tools.drag(cell, world)
        elif self.pointing_at_map and not self.panning:
            if LEFT in frame.pressed:
                tools.press(cell, world)
            elif RIGHT in frame.pressed and tools.tool != "entity":
                tools.pick(cell)
        if tools.busy and LEFT not in frame.down:
            tools.release()
        if tools.entities.chosen:
            self.chosen_type = None

    @property
    def panning(self) -> bool:
        """The space bar is held: the left button moves the view."""
        return self._grab is not None or (self.ui.frame.space and not self.ui.wants_keyboard)

    def _draw_map(self) -> None:
        if self.level is None:
            text = ("Creez un niveau, ou ouvrez-en un." if self.model.level is None
                    else "Ce niveau ne peut pas etre affiche : voyez les problemes, en bas.")
            self.ui.label(self.viewport.rect, text, color=theme.DIM, align="center")
            return
        if self.shown_level is not self.level and self.scene.game_view:
            self.viewport.render_game(self.ui.gfx, self.shown_level, self.scene.draw_above)
            return
        if self.shown_level is not self.level:
            self.viewport.render(self.ui.gfx, self.shown_level, self.overlays, marks=self.scene.tool.draw)
            return
        self.viewport.render(self.ui.gfx, self.level, self.overlays, self.shown_background(),
                             marks=lambda gfx: draw_marks(self, gfx))
        draw_point_labels(self)
        if self.blocks.picking is not None:
            self.blocks.draw_place()

    # ----- Mirror of the model ----- #
    def _on_change(self, change: Change) -> None:
        self._update_title()
        self.play_problems = []
        self.check_in = 0.0 if change.kind == "open" else CHECK_DELAY
        if change.kind == "open":
            self.stop_listening()
            self.refresh_files()
        self.blocks.changed(change)
        self.speech.changed(change)
        self.scene.changed(change)
        if change.kind in ("script", "dialog", "cinematic"):
            return                              # nothing of it is drawn on the map
        if change.kind == "tiles" and self.level is not None:
            grid = self.model.documents[("tilemap", change.tilemap)].data["tiles"]
            kept = AssetsRegistry.load_tilemap(change.tilemap)      # each level has its own copy
            for tilemap in (kept, *self._tilemaps()):
                if tilemap.name == change.tilemap:
                    for x, y in change.cells:
                        tilemap.grid[y][x] = grid[y][x]
                    TilemapRenderer.update_tiles(tilemap, change.cells)
            return
        if change.kind != "level":
            self._drawable.clear()              # types, scripts and images may have changed
        self.reload_level(maps=change.kind not in ("level", "type"))
        if change.kind == "open":
            self._fit = True

    def reload_level(self, maps: bool = True) -> None:
        """
        Build the engine level again from the documents. What cannot be drawn is left out: the
        list of problems says why.
        """
        model = self.model
        if maps:
            AssetsRegistry.clear_memory()
            for (kind, name), doc in model.documents.items():
                if kind == "tilemap":
                    AssetsRegistry.set_memory(kind, name, self._drawable_map(doc))
        for (kind, name), doc in model.documents.items():
            if kind in CHANGES:
                AssetsRegistry.set_memory(kind, name, doc.data["text"])
        for name in {"player", *(str(e.get("name")) for e in model.entities())}:
            try:                                # as the panels show it, whatever was loaded before
                AssetsRegistry.set_memory("blueprint", name, model.blueprint(name))
            except StorageError:
                AssetsRegistry.invalidate("blueprint", name)
        data = model.level.data
        entities = [model.entities()[i] for i in self.drawable_ranks()]
        AssetsRegistry.set_memory("level", model.level.name, {**data, "entities": entities})
        try:
            self.level = AssetsRegistry.load_level(model.level.name, self._engine, nav=False)
        except Exception as e:                  # files damaged in a way nothing foresaw
            logger.error(f"[Editor] Level not drawn: {type(e).__name__}: {e}")
            self.level = None

    def drawable_ranks(self) -> list[int]:
        """Ranks of the entities the game can build: those of self.level, in the same order."""
        return [i for i, entity in enumerate(self.model.entities()) if self._drawable_entity(entity)]

    def _drawable_entity(self, entity: dict) -> bool:
        """The game can build this entity; those that only differ by their place are tried once."""
        overrides = {**(entity.get("overrides") or {})}
        overrides["Hitbox"] = {k: v for k, v in (overrides.get("Hitbox") or {}).items() if k not in "xy"}
        key = repr((entity.get("name"), entity.get("sprite", "type"), overrides))
        if key not in self._drawable:
            self._drawable[key] = _loads(AssetsRegistry.new_entity, Engine(), entity)
        return self._drawable[key]

    def _drawable_map(self, doc: Document) -> dict:
        """Data of a map, without what the renderer could not load."""
        data, (width, height) = doc.data, doc.data["size"]
        tiles = data["tiles"]
        if len(tiles) != height or any(len(row) != width for row in tiles):
            tiles = [(row + [-1] * width)[:width] for row in tiles[:height]]
            tiles += [[-1] * width for _ in range(height - len(tiles))]
        layers = []
        if doc is self.model.map:               # backgrounds of a background are never drawn
            for layer in data["parallax"]:
                name, path = layer.get("name"), layer.get("path")
                other = self.model.documents.get(("tilemap", name))
                if layer.get("type") == "img" and _loads(AssetsCache.load_image, path):
                    layers.append(layer)
                elif (layer.get("type") == "tilemap" and other not in (None, doc)
                      and _loads(AssetsRegistry.load_tileset, other.data["tileset"])):
                    layers.append(layer)
        return {**data, "tiles": tiles, "parallax": layers}

    # ----- Commands ----- #
    def notify(self, message: str, error: bool = False) -> None:
        """Show a message for a few seconds."""
        self.message, self.message_error, self._message_time = message, error, MESSAGE_TIME

    def _draw_message(self, dt: float) -> None:
        if not self.message:
            return
        self._message_time -= dt
        if self._message_time <= 0:
            self.message = ""
            return
        rect = self.viewport.rect
        font, widest = theme.text_font(), rect.w - 72
        width, height = (ceil(n) for n in font.measure(self.message, widest))
        place = Rect(rect.x + (rect.w - width) // 2 - 16, rect.bottom - height - 28, width + 33,
                     height + 14)
        self.ui.gfx.draw_rect(tuple(place), theme.PANEL)
        color = theme.ERROR if self.message_error else theme.ACCENT
        self.ui.gfx.draw_rect(tuple(place), color, thickness=1)
        self.ui.paragraph(Rect(place.x + 16, place.y + 7, width + 1, height), self.message)

    def _level_title(self) -> str:
        if self.model.level is None:
            return ""
        return self.model.level.name + (" *" if self.model.dirty else "")

    def _update_title(self) -> None:
        if DisplayManager.window is not None:
            title = self._level_title()
            DisplayManager.window.title = f"{TITLE} – {title}" if title else TITLE

    def when_saved(self, action: Callable[[], None]) -> None:
        """Run action, after having asked what to do of the changes not saved."""
        if not self.model.dirty:
            action()
            return
        self.dialog = Confirm(
            "Enregistrer les changements ?",
            f"« {self.model.level.name} » contient des changements qui ne sont pas enregistres.",
            (("Enregistrer", lambda: self.save(then=action)), ("Ne pas enregistrer", action),
             ("Annuler", None)))

    def ask_new(self) -> None:
        """Ask for the settings of a new level."""
        self.when_saved(lambda: self._show(NewLevel(self)))

    def ask_open(self) -> None:
        """Ask for the level to open."""
        self.when_saved(lambda: self._show(OpenLevel(self)))

    def ask_save_as(self) -> None:
        """Ask for the name of the copy to go on with, once the scenes changed are saved or given up."""
        changed = self.model.scenes_not_saved()
        if not changed:
            self._ask_copy_name()
            return

        def save() -> None:
            self.save()
            if not self.model.dirty:
                self._ask_copy_name()

        self._show(Confirm("Des cinematiques ont change",
                           f"Elles restent a l'original : {quoted(changed)}. Enregistrez l'original pour garder leurs "
                           "changements, avec tous ceux du niveau ; sinon ceux des cinematiques sont perdus.",
                           (("Enregistrer l'original", save), ("Les perdre", self._ask_copy_name), ("Annuler", None))))

    def _ask_copy_name(self) -> None:
        name = self.model.storage.free_name("level", self.model.level.name)
        self._show(NameDialog("Enregistrer sous", name, self.save_as,
                              "Le niveau et sa carte sont copies ; l'original ne change pas." + self._scenes_stay()))

    def _scenes_stay(self) -> str:
        """What a copy of the level does not have, when it has scenes."""
        return " Ses cinematiques restent a l'original." if self.model.scenes_here() else ""

    def save_as(self, name: str, force: bool = False) -> None:
        """Go on with a copy; asks when a background modified here was modified outside too."""
        try:
            self.model.save_as(name, force=force)
        except ExternalChange as e:
            self._ask_external(e, lambda: self._attempt(lambda: self.save_as(name, force=True)))

    def _attempt(self, action: Callable[[], object]) -> None:
        """Run an action whose failure no dialog can show."""
        try:
            action()
        except StorageError as e:
            self.notify(str(e), error=True)

    def _ask_external(self, error: ExternalChange, overwrite: Callable[[], object]) -> None:
        """Files were modified outside: reload them, overwrite them, or do nothing."""
        self._show(Confirm(
            "Fichier modifie ailleurs",
            f"{error} Recharger perd vos changements ; ecraser perd ceux faits ailleurs.",
            (("Recharger", lambda: self.open_level(self.model.level.name)),
             ("Ecraser", overwrite), ("Annuler", None))))

    def ask_duplicate(self) -> None:
        """Ask for the name of a copy."""
        def duplicate(name: str) -> None:
            self.model.duplicate_level(name)
            self.notify(f"« {name} » a ete cree.")

        name = self.model.storage.free_name("level", self.model.level.name)
        self._show(NameDialog("Dupliquer le niveau", name, duplicate, self._scenes_stay().strip()))

    def ask_detach(self) -> None:
        """Ask for the name of the copy of a shared map."""
        name = self.model.storage.free_name("tilemap", self.model.level.name)
        self._show(NameDialog("Copier la carte pour ce niveau", name, self.model.detach_map,
                              "Les autres niveaux garderont la carte actuelle."))

    def _show(self, dialog: Dialog) -> None:
        self.dialog = dialog

    def open_level(self, name: str) -> bool:
        """Open a level; the current one stays when it cannot be read."""
        try:
            self.model.open_level(name)
        except StorageError as e:
            self.notify(str(e), error=True)
            return False
        others = self.model.shared_with()
        if others:
            self._show(Confirm("Carte partagee",
                               f"La carte de ce niveau est aussi utilisee par {quoted(others)}. La modifier "
                               "y changera aussi le decor.",
                               (("En faire une copie", self.ask_detach), ("Continuer", None))))
        return True

    def save(self, *, force: bool = False, then: Callable[[], None] | None = None) -> bool:
        """Save every document modified, then run an action; asks when a file changed outside."""
        if self.model.level is None:
            return False
        self.tools.finish()
        try:
            written = self.model.save(force=force)
        except ExternalChange as e:
            self._ask_external(e, lambda: self.save(force=True, then=then))
            return False
        except StorageError as e:
            self.notify(str(e), error=True)
            return False
        finally:
            self._update_title()
        self.count_drafts()
        if written:
            self.notify("Niveau enregistre." if self.model.storage.drafts is None else
                        "Brouillon enregistre. « Publier » le met dans le jeu.")
        if then is not None:
            then()
        return True

    # ----- Drafts ----- #
    def count_drafts(self) -> None:
        """Look again at what is not published."""
        self.waiting = len(self.model.storage.waiting())

    def ask_publish(self) -> None:
        """Save, then show what would be put in the game."""
        if self.model.dirty:
            self.save(then=self._show_drafts)
        else:
            self._show_drafts()

    def _show_drafts(self) -> None:
        drafts = self.model.storage.waiting()
        self.waiting = len(drafts)
        if not drafts:
            self.notify("Le jeu a deja la derniere version.")
            return
        blocked = self.model.level is not None and any(problem.blocking for problem in self.check())
        self._show(Publish(drafts, blocked))

    def publish(self, drafts: list[Draft]) -> None:
        """Put drafts in the game."""
        self.model.storage.publish(drafts)
        self.count_drafts()
        self.notify("Publie : le jeu utilise maintenant ces versions.")

    def ask_abandon(self) -> None:
        """Ask which drafts to give up."""
        drafts, choices = self.model.storage.waiting(), []
        if self.model.level is not None:
            here = {key for key in self.model.documents if key[0] in ("level", "tilemap")}
            its = [draft for draft in drafts if (draft.kind, draft.name) in here]
            if its and len(its) < len(drafts):
                choices.append(("Ce niveau et ses cartes", lambda: self.abandon(its)))
        choices.append(("Tous les brouillons", lambda: self.abandon(drafts)))
        self._show(Confirm("Abandonner des brouillons",
                           "Les fichiers redeviennent ceux du jeu. Ce qui n'a pas ete publie est perdu, "
                           "et ne pourra pas etre repris.", (*choices, ("Annuler", None))))

    def abandon(self, drafts: list[Draft]) -> None:
        """Give drafts up, and show the level as it is in the game."""
        self.tools.finish()
        self.scene.stop()
        try:
            self.model.storage.abandon(drafts)
        except StorageError as e:
            self.notify(str(e), error=True)
            self.count_drafts()
            return
        AssetsRegistry.clear_cache()
        storage, level = self.model.storage, self.model.level
        names = storage.names("level")
        if level is None:
            self.refresh_files()
        elif level.name in names:
            self.open_level(level.name)
        elif names:                             # it only was a draft
            self.open_level(names[0])
        self.count_drafts()
        self.notify("Brouillons abandonnes.")

    def undo(self) -> None:
        """Undo the last action."""
        self.tools.finish()
        self.scene.stop()
        label = self.model.undo()
        if label:
            self.notify(f"Annule : {label.lower()}")

    def redo(self) -> None:
        """Do again the last action undone."""
        self.tools.finish()
        self.scene.stop()
        label = self.model.redo()
        if label:
            self.notify(f"Retabli : {label.lower()}")

    # ----- Recovery ----- #
    def keep_copy(self) -> None:
        """Write a copy of what is not saved yet."""
        if self.model.level is not None:
            self._warn_copy(self.recovery.write(self.model))

    def _warn_copy(self, message: str | None) -> None:
        if message:
            self.notify(message, error=True)

    def offer_recovery(self) -> None:
        """Offer the work left by an editor that stopped without saving."""
        found = self.recovery.pending()
        if found is None:
            return
        self._show(Confirm(
            "Travail non enregistre",
            f"L'editeur s'est arrete sans enregistrer « {found.level} ». Une copie de secours du "
            f"{found.date:%d/%m/%Y a %H:%M} existe. La reprendre n'ecrit rien tant que vous "
            "n'enregistrez pas.",
            (("Reprendre", lambda: self.recovery.restore(self.model)),
             ("Supprimer la copie", self.recovery.discard), ("Plus tard", None))))

    # ----- Backgrounds ----- #
    def edit_map(self, name: str) -> None:
        """Paint another map: the one of the level or of one of its backgrounds."""
        if name == self.model.active_map:
            return
        self.tools.finish()
        self.tools.selection = None
        self.model.active_map = name
        self._fit = True

    def open_tab(self, tab: str) -> None:
        """Show a tab of the left panel; the one of the entities has its own tool."""
        self.tools.finish()
        self.tools.entities.pointing = None
        self.tab = tab
        if tab != "dialogs":
            self.speech.stop()
        if tab != "scenes":
            self.scene.stop()
        else:
            self.edit_map(self.model.map.name)
        if tab == "entities" and self.tools.tool != "entity":
            self._scenery_tool, self.tools.tool = self.tools.tool, "entity"
            self.edit_map(self.model.map.name)
        elif tab != "entities" and self.tools.tool == "entity":
            self.tools.tool = self._scenery_tool
            self.chosen_type = None
            self.tools.entities.chosen = []

    def select_type(self, name: str) -> None:
        """Show the settings of a type rather than those of an entity."""
        self.tools.entities.chosen = []
        self.chosen_type = name
        self._count_uses()

    def _count_uses(self) -> None:
        if self.chosen_type is not None:
            self.uses = self.model.type_uses(self.chosen_type)

    def select_entity(self, index: int) -> None:
        """Show the settings of an entity."""
        self.blocks.close()
        self.open_tab("entities")
        self.chosen_type, self.tools.entities.chosen = None, [index]

    def show_problem(self, problem: Problem) -> None:
        """Show what a problem is about, if the level has not changed since it was found."""
        if self.check_in is not None and problem not in self.check() + self.play_problems:
            self.check_in = 0.0
            return
        if problem.scene is not None and problem.dialog is None:
            self.open_scene(problem.scene[0])
            if problem.passage and self.scene.ready:
                self.scene.show_passage(problem.passage)
            self.scene.move_cursor(problem.scene[1])
            self._point = problem.position
            return
        if problem.position is not None:
            self.show_point(problem.position)
        if problem.entity is not None:
            self.select_entity(problem.entity)
        if problem.dialog is not None:
            self.open_speech(*problem.dialog)
        elif problem.script is not None and not problem.script[0].startswith(TEMPLATES):
            self.open_script(problem.script[0])
            if self.blocks.script is not None:
                self.blocks.path = problem.script[1] or None

    def ask_new_type(self, source: str, for_entity: int | None = None) -> None:
        """
        Ask for the name of a copy of a type. for_entity: the entity that takes the new type, able
        to have a behaviour.
        """
        def create(name: str) -> None:
            self.model.create_type(source, name, behaviour=for_entity is not None)
            self.refresh_files()
            if for_entity is None:
                self.select_type(name)
            else:
                self.model.set_entity_type(for_entity, name)

        label, shown = self.type_label(source), {self.type_label(name).casefold() for name in self.types}
        name, number = label, 1
        while name.casefold() in shown or self.model.storage.exists("blueprint", name):
            number += 1
            name = f"{label} {number}"
        self._show(NameDialog("Nouveau type d'entite", name, create, f"Copie de « {label} », qui ne change pas. Le nouveau type servira "
                              "dans tous les niveaux."))

    def ask_delete_type(self, name: str) -> None:
        """Ask before removing the file of a type."""
        def delete() -> None:
            self.model.delete_type(name)
            self.refresh_files()

        self._show(Confirm("Supprimer le type ?",
                           f"« {self.type_label(name)} » sera supprime du projet. Annuler (Ctrl+Z) ne le "
                           "ramenera pas.",
                           (("Supprimer", lambda: self._attempt(delete)), ("Annuler", None))))

    # ----- Behaviours ----- #
    def script_label(self, name: str) -> str:
        """Name of a behaviour for the user."""
        return self.templates.get(name) or self.model.script_label(name)

    def open_script(self, name: str) -> None:
        """Show the actions of a behaviour."""
        self.tools.finish()
        self.scene.stop()
        self.tools.entities.pointing = None
        self.blocks.open(name)
        self.check_in = 0.0

    # ----- Dialogs ----- #
    def draw_speech_list(self, rect: Rect) -> None:
        """The dialogs, in the left panel."""
        speech_list(self, rect)

    def open_speech(self, file: str, name: str | None = None) -> None:
        """Show what a dialog says."""
        self.blocks.close()
        self.open_tab("dialogs")
        self.speech.open(file, name)

    # ----- Scenes ----- #
    def draw_scene_list(self, rect: Rect) -> None:
        """The scenes, in the left panel."""
        scene_list(self, rect)

    def open_scene(self, name: str) -> None:
        """Show a scene, in its level."""
        level = next((level for scene, level in self.scene.rows if scene == name), None)
        if level not in (None, self.model.level.name) and self.model.storage.exists("level", level):
            def follow() -> None:
                if self.open_level(level):
                    self.open_scene(name)
            self.when_saved(follow)
            return
        self.blocks.close()
        self.open_tab("scenes")
        self.scene.open(name)

    def ask_new_scene(self, then: Callable[[str], object] | None = None) -> None:
        """Ask for the name of a new scene of the level, opened unless then(name) uses it."""
        def create(name: str) -> None:
            self.model.create_cinematic(name)
            self.refresh_files()
            (then or self.open_scene)(name)

        self._show(NameDialog("Nouvelle cinematique", "", create, "Un seul mot, sans espace : c'est aussi le nom de "
                              "son fichier. Elle se passera dans ce niveau."))

    def ask_delete_scene(self) -> None:
        """Ask before removing the file of the scene opened."""
        name = self.scene.name

        def delete() -> None:
            self.model.delete_cinematic(name)
            self.scene.close()
            self.refresh_files()

        self._show(Confirm("Supprimer la cinematique ?",
                           f"« {name} » sera supprimee du projet. Annuler (Ctrl+Z) ne la ramenera pas.",
                           (("Supprimer", lambda: self._attempt(delete)), ("Annuler", None))))

    def ask_remove_passage(self) -> None:
        """Remove the passage shown, after asking when something leads to it."""
        scene, name = self.scene, self.scene.shown
        leading = scene.leading_here()
        if not leading:
            scene.remove_passage()
            return
        self._show(Confirm("Supprimer le passage ?",
                           f"« {name} » est la suite de : {', '.join(leading)}. La scene ne s'y rendra plus.",
                           (("Supprimer", scene.remove_passage), ("Annuler", None))))

    def ask_new_dialog(self, then: Callable[[str], object] | None = None) -> None:
        """Ask for the name of a new dialog, opened unless then(name) uses it."""
        def create(name: str) -> None:
            self.model.create_text("dialog", name, write([Speech(name, [""])]))
            self.refresh_files()
            if then is not None:
                then(name)
                return
            self.open_speech(name)
            self.speech.typing = "before", 0

        self._show(NameDialog("Nouveau dialogue", "", create, "Un seul mot, sans espace : c'est aussi le nom de "
                              "son fichier."))

    def ask_duplicate_dialog(self) -> None:
        """Ask for the name of a copy of the dialog opened."""
        speech = self.speech

        def copy(name: str) -> None:
            self.model.create_text("dialog", name, speech.copy_text(name))
            self.refresh_files()
            self.open_speech(name)

        self._show(NameDialog("Dupliquer le dialogue", f"{speech.name}_2", copy,
                              f"Copie de « {speech.name} », qui ne change pas."))

    def ask_delete_dialog(self) -> None:
        """Ask before removing the file of the dialog opened."""
        speech, file = self.speech, self.speech.file

        def delete() -> None:
            self.model.delete_text("dialog", file)
            speech.close()
            self.refresh_files()

        also = f", avec {quoted(speech.siblings)}" if speech.siblings else ""
        self._show(Confirm("Supprimer le dialogue ?",
                           f"« {file} » sera supprime du projet{also}. Annuler (Ctrl+Z) ne le ramenera pas.",
                           (("Supprimer", lambda: self._attempt(delete)), ("Annuler", None))))

    def ask_delete_script(self, name: str) -> None:
        """Ask before removing the file of a behaviour."""
        def delete() -> None:
            self.model.delete_text("ai_script", name)
            self.blocks.close()
            self.refresh_files()

        self._show(Confirm("Supprimer le comportement ?",
                           f"« {name} » sera supprime du projet. Annuler (Ctrl+Z) ne le ramenera pas.",
                           (("Supprimer", lambda: self._attempt(delete)), ("Annuler", None))))

    def ask_edit_script(self, target: Target) -> None:
        """Show the actions of the behaviour of an entity or of a type, a copy when others share it."""
        script, model = target.behaviour()[0], self.model
        if script.startswith(TEMPLATES):
            self._ask_copy_script(target)
            return
        kind = target.type_name if target.key.startswith("type:") else None
        uses, types = model.script_uses(script, but=kind), model.script_types(script)
        types = [self.type_label(name) for name in types if name != kind]
        number = sum(uses.values())
        if not types and number <= (kind is None):
            self.open_script(script)
            return
        text = f"Le type {quoted(types)} l'utilise aussi" if len(types) == 1 else f"Les types {quoted(types)} l'utilisent aussi"
        if number:
            many = number > 1
            text = f"{number} entite{'s' if many else ''} l'utilise{'nt' if many else ''} ({', '.join(uses)})"
            if types:
                text += f", ainsi que {'les types' if len(types) > 1 else 'le type'} {quoted(types)}"
        self._show(Confirm("Modifier un comportement partage", f"{text}.", (
            ("Pour toutes", lambda: self.open_script(script)),
            ("Pour ce type seulement" if kind else "Pour celle-ci seulement",
             lambda: self._ask_copy_script(target)),
            ("Annuler", None))))

    def _ask_copy_script(self, target: Target) -> None:
        """Ask for the name of a copy of the behaviour of a target, which takes it."""
        script = target.behaviour()[0]
        label, text = self.script_label(script), self.model.text("ai_script", script)
        if script.startswith(TEMPLATES):
            text = text.split("\n", 1)[1].lstrip()       # its title is not the one of the copy

        def copy(name: str) -> None:
            self.model.create_text("ai_script", name, text)
            self.refresh_files()
            target.set_behaviour(name)
            self.open_script(name)

        self._show(NameDialog("Nouveau comportement", self.model.storage.free_name("ai_script", label), copy,
                              f"Copie de « {label} », qui ne change pas."))

    def on_level(self, point: tuple[float, float]) -> bool:
        """This point is inside the map of the level."""
        tilemap = self.level.tilemap
        width, height = (n * tilemap.tileset.tile_size for n in (tilemap.width, tilemap.height))
        return 0 <= point[0] < width and 0 <= point[1] < height

    def edit_background(self, name: str) -> None:
        """Paint a background map, with its tiles at hand."""
        self.open_tab("scenery")
        self.edit_map(name)
        self.users[name] = self.model.other_users(name)

    def show_point(self, point: tuple[float, float]) -> None:
        """Show a point of the level in the middle of the view, once the view has its size."""
        self.edit_map(self.model.map.name)
        self._point = point

    def _add_background(self, entry: dict) -> None:
        try:
            self.model.add_background(entry)
        except StorageError as e:
            self.notify(str(e), error=True)

    def add_background_image(self, path: Path) -> None:
        """Copy an image into the project and show it behind the map."""
        try:
            DisplayManager.renderer.load_texture(str(path))     # as the game will
        except (pv.PyVkGameError, OSError):
            self.notify(f"« {path.name} » n'est pas une image que le jeu sait lire.", error=True)
            return
        try:
            copied = self.model.storage.import_file(path, "parallax")
        except StorageError as e:
            self.notify(str(e), error=True)
            return
        self._add_background({"type": "img", "path": copied})

    def ask_background_image(self) -> None:
        """Let the user choose an image of the computer."""
        path = self.ask_file("Choisir une image de fond", IMAGES)
        if path is not None:
            self.add_background_image(path)

    def ask_project_image(self) -> None:
        """Let the user choose an image already in the project."""
        paths = {Path(path).name: path for path in self.model.storage.files("parallax")}
        if not paths:
            self.notify("Le projet ne contient pas encore d'image de fond.")
            return
        self._show(Choose("Image de fond", list(paths),
                          lambda name: self.model.add_background({"type": "img", "path": paths[name]})))

    def ask_background_map(self) -> None:
        """Let the user choose another map."""
        names = [name for name in self.model.storage.names("tilemap") if self._can_be_background(name)]
        if not names:
            self.notify("Aucune autre carte ne peut servir de fond.")
            return
        self._show(Choose("Carte de fond", names,
                          lambda name: self.model.add_background({"type": "tilemap", "name": name})))

    def _can_be_background(self, name: str) -> bool:
        try:
            return not self.model.reaches(name, self.model.map.name)
        except StorageError:
            return False

    def drop_files(self, paths: Sequence[str]) -> None:
        """Files dropped on the window: images for the list of backgrounds."""
        if self.tab != "backgrounds" or not contains(self._layout()[1], self.ui.frame.mouse):
            self.notify("Pour ajouter un fond, deposez l'image sur la liste des fonds.")
            return
        for path in paths:
            self.add_background_image(Path(path))

    # ----- Settings ----- #
    def refresh_files(self) -> None:
        """Read again the names of the files offered in the lists."""
        storage = self.model.storage
        self._drawable.clear()
        self.tilesets = storage.names("tileset")
        self.types = sorted(storage.names("blueprint"),
                            key=lambda name: (name != "player", self.type_label(name).casefold()))
        if self.chosen_type not in self.types:
            self.chosen_type = None
        self.scripts, self.sprites = storage.names("ai_script"), storage.names("spritesheet")
        self.sounds = {category: [Path(path).stem for path in storage.files(category)]
                       for category in self.sounds}
        self.templates = {name: self.model.script_label(name) for name in storage.templates()}
        self.dialogs = [name for name in storage.names("dialog") if check_word(name) is None]
        self.cinematics = [name for name in storage.names("cinematic") if check_word(name) is None]
        self.levels = storage.names("level")
        self.count_drafts()
        self.speech.refresh()
        self.scene.refresh()

    def type_label(self, name: str) -> str:
        """Name of a type of entity for the user."""
        try:
            return display_name(name, self.model.blueprint(name))
        except StorageError:
            return name

    def ask_tileset(self, name: str) -> None:
        """Change the tileset of the map, after having said what it does."""
        try:
            lost = self.model.tiles_lost(name)
        except StorageError as e:
            self.notify(str(e), error=True)
            return
        text = f"Les tuiles deja posees prendront l'aspect de « {name} »."
        others = self.model.other_users(self.model.active_map)
        if others:
            text += f" Cette carte sert aussi a {quoted(others)}."
        if lost:
            text += f" Tuiles qui n'y existent pas et seront effacees : {lost}."
        self._show(Confirm("Changer le jeu de tuiles", text,
                           (("Changer", lambda: self.model.set_tileset(name)), ("Annuler", None))))

    def ask_sprite(self, then: Callable[[str], object]) -> None:
        """Let the user choose an image of entity on the computer; then(name) once it is copied."""
        path = self.ask_file("Choisir l'image d'une entite", IMAGES)
        if path is None:
            return
        try:
            texture = DisplayManager.renderer.load_texture(str(path))       # as the game will
        except (pv.PyVkGameError, OSError):
            self.notify(f"« {path.name} » n'est pas une image que le jeu sait lire.", error=True)
            return
        self._show(ImportSprite(path, texture, then))

    def ask_sound(self, category: str) -> str | None:
        """Let the user choose a sound of the computer; returns its name once copied."""
        path = self.ask_file("Choisir un son", IMPORTS[category][1])
        if path is None:
            return None
        try:
            AudioManager.session.open_stream(str(path))         # as the game will
        except (PyAudioGameError, OSError):
            self.notify(f"« {path.name} » n'est pas un son que le jeu sait lire.", error=True)
            return None
        try:
            copied = Path(self.model.storage.import_file(path, category))
        except StorageError as e:
            self.notify(str(e), error=True)
            return None
        AudioManager.register(category, copied.stem, str(self.model.storage.root / copied))
        self.refresh_files()
        return copied.stem

    def listen(self, category: str, name: str) -> None:
        """Play a sound: a sound effect once, the others until stop_listening()."""
        self.stop_listening()
        play = {"bgm": AudioManager.play_bgm, "se": AudioManager.play_se}.get(category, AudioManager.play_bgs)
        if play(name) is None:
            self.notify(f"« {name} » ne peut pas etre lu.", error=True)
        elif category != "se":
            self.listening = category, name

    def stop_listening(self) -> None:
        """Stop the sound being listened to."""
        if self.listening is not None:
            AudioManager.stop(*self.listening)
            self.listening = None

    def ask_file(self, title: str, extensions: Sequence[str]) -> Path | None:
        """Let the user choose a file of the disk with the window of Windows."""
        from tkinter import Tk, filedialog
        root = Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        try:
            patterns = " ".join(f"*{extension}" for extension in extensions)
            path = filedialog.askopenfilename(parent=root, title=title,
                                              filetypes=[("Fichiers acceptes", patterns)])
        finally:
            root.destroy()
        return Path(path) if path else None


# ----- Helpers ----- #
def canvas_size(window: tuple[int, int]) -> tuple[int, int]:
    """Size the interface is drawn in: the window, scaled down when it is below the minimum."""
    width, height = max(1, window[0]), max(1, window[1])
    scale = max(1.0, MIN_SIZE[0] / width, MIN_SIZE[1] / height)
    return round(width * scale), round(height * scale)


def _toggle(target: object, name: str) -> None:
    setattr(target, name, not getattr(target, name))


def _loads(load: Callable, *args) -> bool:
    """This asset can be loaded."""
    try:
        load(*args)
        return True
    except Exception:
        return False


def main() -> int:
    """Run the editor; returns the exit code of the program."""
    logger.info("======= Start Editor =======")
    navigation_build.warm_up(wait=False)        # "Play" will need the pathfinding workers
    app = EditorApp(drafts=Path(config.DRAFTS_FOLDER))
    app.init()
    app.refresh_files()                         # drafts may be waiting
    while not app.should_close():
        app.run_frame()
    app.shutdown_editor()
    navigation_build.shut_down()
    AudioManager.shutdown()
    DisplayManager.shutdown()
    logger.info("======= Editor Closed =======")
    return 1 if app.failed else 0
