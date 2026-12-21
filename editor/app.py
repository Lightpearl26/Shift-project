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
from pathlib import Path
from time import sleep
from typing import TYPE_CHECKING, Callable, Sequence
import traceback

# import external modules
import pyvkgame as pv

# import game_libs
from game_libs import logger
from game_libs.assets_cache import AssetsCache
from game_libs.assets_registry import AssetsRegistry
from game_libs.ecs_core.engine import Engine
from game_libs.geometry import Rect
from game_libs.managers.audio import AudioManager
from game_libs.managers.display import DisplayManager
from game_libs.managers.event import EventManager
from game_libs.managers.options import OptionsManager
from game_libs.rendering.tilemap_renderer import TilemapRenderer
from game_libs.ui import LEFT, MIDDLE, RIGHT, InputFrame, Ui, contains, cut_bottom, cut_left, cut_right
from game_libs.ui import cut_top, pad, theme

# import editor
from .dialogs import Confirm, Dialog, NameDialog, NewLevel, OpenLevel
from .model import Change, Document, EditorModel
from .panels import TOOL_BUTTONS, draw_marks, panel_area, scenery_panel
from .storage import ExternalChange, Storage, StorageError
from .tools import ToolBox
from .viewport import Overlays, Viewport

if TYPE_CHECKING:
    from game_libs.level.level import Level
    from game_libs.level.tilemap import TilemapData
    from .tile_ops import Cell

TITLE: str = "Éditeur Shift"
WINDOW_SIZE: tuple[int, int] = (1600, 900)
MIN_SIZE: tuple[int, int] = (1280, 720)
TOP_BAR, LEFT_PANEL, RIGHT_PANEL, BOTTOM_BAR = 44, 300, 320, 28
MESSAGE_TIME: float = 6.0       # seconds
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

    def __init__(self, root: Path = Path(".")) -> None:
        self.model: EditorModel = EditorModel(Storage(root))
        self.tools: ToolBox = ToolBox(self.model)
        self.ui: Ui = Ui()
        self.viewport: Viewport = Viewport()
        self.overlays: Overlays = Overlays()
        self.mode: str = "edit"
        self.level: Level | None = None
        self.dialog: Dialog | None = None
        self.message, self.message_error, self._message_time = "", False, 0.0
        self.failed: bool = False
        self.capture: bool = False              # keep the pixels of the next frame
        self.captured = None
        self._engine: Engine = Engine()
        self._closing: bool = False
        self._fit: bool = False                 # show the whole map once the view has its size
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
        EventManager.set_key_mapping(OptionsManager.get("key_bindings"))
        EventManager.set_gamepad_mapping(OptionsManager.get("gamepad_bindings"))
        for name in ("master", "bgm", "bgs", "me", "se"):
            getattr(AudioManager, f"set_{name}_volume")(OptionsManager.get(f"{name}_volume"))
        self._update_title()

    def shutdown_editor(self) -> None:
        """Forget what the editor lent to the game libraries."""
        AssetsRegistry.clear_memory()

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
            DisplayManager.set_canvas(self._canvas_size())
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
            self._end_frame()

    def _end_frame(self) -> None:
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
        self.dialog = None                      # it may be what fails
        self.tools.finish()
        self.model.history.end()
        self.notify("Une erreur est survenue, votre travail est conservé. "
                    "Le détail est dans le journal.", error=True)
        if count >= MAX_ERRORS:
            self.failed = self._closing = True

    def _canvas_size(self) -> tuple[int, int]:
        return canvas_size(DisplayManager.window.framebuffer_size)

    def _check_close(self) -> None:
        if DisplayManager.should_close() and not self._closing:
            DisplayManager.window.cancel_close()
            self.when_saved(self._close)

    def _close(self) -> None:
        self._closing = True

    # ----- Editing ----- #
    def _edit_frame(self, dt: float) -> None:
        ui = self.ui
        width, height = ui.gfx.size
        ui.gfx.draw_rect((0, 0, width, height), theme.PANEL_DARK)
        self._draw_panels()
        if self.level is not None:
            self._update_view()
            self._use_tools()
            for tilemap in self._tilemaps():
                tilemap.tileset.update_animation(dt)
        if not ui.wants_keyboard and self.dialog is None:
            self._shortcuts()
        self._draw_map()
        self._draw_message(dt)
        if self.dialog is not None:
            self.dialog.draw(self)

    def _layout(self) -> tuple[Rect, Rect, Rect, Rect, Rect]:
        """(top bar, left panel, right panel, bottom bar, map)."""
        top, rest = cut_top(Rect(0, 0, *self.ui.gfx.size), TOP_BAR)
        bottom, rest = cut_bottom(rest, BOTTOM_BAR)
        left, rest = cut_left(rest, LEFT_PANEL)
        right, rest = cut_right(rest, RIGHT_PANEL)
        return top, left, right, bottom, rest

    def _draw_panels(self) -> None:
        top, left, right, bottom, self.viewport.rect = self._layout()
        self._top_bar(top)
        for rect in (left, right, bottom):
            self.ui.panel(rect)
        if self.model.level is not None:
            scenery_panel(self, panel_area(left))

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
               tooltip="Enregistrer tout ce qui a changé (Ctrl+S)")
        button("save_as", "Enregistrer sous", self.ask_save_as, enabled=opened,
               tooltip="Continuer sur une copie du niveau et de sa carte")
        button("duplicate", "Dupliquer", self.ask_duplicate, enabled=opened,
               tooltip="Écrire une copie du niveau et rester sur celui-ci")
        area = cut_left(area, 8)[1]
        button("undo", "", self.undo, icon="↶", enabled=self.model.history.can_undo,
               tooltip="Annuler (Ctrl+Z)")
        button("redo", "", self.redo, icon="↷", enabled=self.model.history.can_redo,
               tooltip="Rétablir (Ctrl+Y)")
        area = cut_left(area, 8)[1]
        shown = self.overlays
        button("grid", "Grille", lambda: _toggle(shown, "grid"), selected=shown.grid,
               tooltip="Montrer les cases")
        button("collisions", "Collisions", lambda: _toggle(shown, "collisions"),
               selected=shown.collisions, tooltip="Montrer les tuiles solides en rouge")
        button("game_frame", "Cadre du jeu", lambda: _toggle(shown, "game_frame"),
               selected=shown.game_frame, tooltip="Montrer ce que le joueur verra à l'écran")
        ui.label(pad(area, 4), self._level_title(), color=theme.DIM, align="center")

    def _shortcuts(self) -> None:
        frame = self.ui.frame
        for combo, action in (("ctrl+n", self.ask_new), ("ctrl+o", self.ask_open),
                              ("ctrl+s", self.save), ("ctrl+z", self.undo), ("ctrl+y", self.redo),
                              ("ctrl+shift+z", self.redo)):
            if frame.shortcut(combo):
                action()
        if self.level is None:
            return
        tools = self.tools
        for combo, action in (("ctrl+c", tools.copy), ("ctrl+x", tools.cut), ("delete", tools.delete),
                              ("escape", tools.cancel),
                              ("ctrl+v", lambda: tools.paste(self._cell_for_paste()))):
            if frame.shortcut(combo):
                action()
        for tool, (char, *_) in TOOL_BUTTONS.items():
            if frame.shortcut(char):
                tools.finish()
                tools.tool = tool

    def _cell_for_paste(self) -> Cell:
        """Tile under the mouse, or the first one shown when it is elsewhere."""
        view, mouse = self.viewport, self.ui.frame.mouse
        return view.cell_at(mouse if contains(view.rect, mouse) else view.rect.topleft)

    # ----- Map ----- #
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
        over = self._over_map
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
    def _over_map(self) -> bool:
        """The mouse is on the map, and the map receives it."""
        return (contains(self.viewport.rect, self.ui.frame.mouse) and not self.ui.wants_mouse
                and self.dialog is None)

    def _use_tools(self) -> None:
        """Give the mouse to the tool."""
        view, frame, tools = self.viewport, self.ui.frame, self.tools
        cell, world = view.cell_at(frame.mouse), view.world_at(frame.mouse)
        tools.free = frame.mods.alt
        if tools.busy:
            tools.drag(cell, world)
        elif self._over_map and not self.panning:
            if LEFT in frame.pressed:
                tools.press(cell, world)
            elif RIGHT in frame.pressed:
                tools.pick(cell)
        if tools.busy and LEFT not in frame.down:
            tools.release()

    @property
    def panning(self) -> bool:
        """The space bar is held: the left button moves the view."""
        return self._grab is not None or (self.ui.frame.space and not self.ui.wants_keyboard)

    def _draw_map(self) -> None:
        if self.level is None:
            text = ("Créez un niveau, ou ouvrez-en un." if self.model.level is None
                    else "Ce niveau ne peut pas être affiché : voyez les problèmes, en bas.")
            self.ui.label(self.viewport.rect, text, color=theme.DIM, align="center")
            return
        self.viewport.render(self.ui.gfx, self.level, self.overlays, self.shown_background(),
                             marks=lambda gfx: draw_marks(self, gfx))

    # ----- Mirror of the model ----- #
    def _on_change(self, change: Change) -> None:
        self._update_title()
        if change.kind == "tiles" and self.level is not None:
            grid = self.model.documents[("tilemap", change.tilemap)].data["tiles"]
            for tilemap in self._tilemaps():
                if tilemap.name == change.tilemap:
                    for x, y in change.cells:
                        tilemap.grid[y][x] = grid[y][x]
                    TilemapRenderer.update_tiles(tilemap, change.cells)
            return
        self.reload_level(maps=change.kind != "level")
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
        data, scratch = model.level.data, Engine()
        entities = [e for e in data.get("entities") or [] if _loads(AssetsRegistry.new_entity, scratch, e)]
        AssetsRegistry.set_memory("level", model.level.name, {**data, "entities": entities})
        try:
            self.level = AssetsRegistry.load_level(model.level.name, self._engine, nav=False)
        except Exception as e:                  # files damaged in a way nothing foresaw
            logger.error(f"[Editor] Level not drawn: {type(e).__name__}: {e}")
            self.level = None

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
                elif layer.get("type") == "tilemap" and other not in (None, doc):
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
        width = min(rect.w - 40, int(theme.text_font().measure(self.message)[0]) + 32)
        place = Rect(rect.x + (rect.w - width) // 2, rect.bottom - 52, width, 36)
        self.ui.gfx.draw_rect(tuple(place), theme.PANEL)
        color = theme.ERROR if self.message_error else theme.ACCENT
        self.ui.gfx.draw_rect(tuple(place), color, thickness=1)
        self.ui.label(pad(place, 6), self.message, align="center")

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
            f"« {self.model.level.name} » contient des changements qui ne sont pas enregistrés.",
            (("Enregistrer", lambda: self.save(then=action)), ("Ne pas enregistrer", action),
             ("Annuler", None)))

    def ask_new(self) -> None:
        """Ask for the settings of a new level."""
        self.when_saved(lambda: self._show(NewLevel(self)))

    def ask_open(self) -> None:
        """Ask for the level to open."""
        self.when_saved(lambda: self._show(OpenLevel(self)))

    def ask_save_as(self) -> None:
        """Ask for the name of the copy to go on with."""
        name = self.model.storage.free_name("level", self.model.level.name)
        self._show(NameDialog("Enregistrer sous", name, self.model.save_as,
                              "Le niveau et sa carte sont copiés ; l'original ne change pas."))

    def ask_duplicate(self) -> None:
        """Ask for the name of a copy."""
        def duplicate(name: str) -> None:
            self.model.duplicate_level(name)
            self.notify(f"« {name} » a été créé.")

        name = self.model.storage.free_name("level", self.model.level.name)
        self._show(NameDialog("Dupliquer le niveau", name, duplicate))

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
            names = ", ".join(f"« {other} »" for other in others)
            self._show(Confirm("Carte partagée",
                               f"La carte de ce niveau est aussi utilisée par {names}. La modifier "
                               "y changera aussi le décor.",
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
            self._show(Confirm(
                "Fichier modifié ailleurs",
                f"{e} Recharger perd vos changements ; écraser perd ceux du fichier.",
                (("Recharger", lambda: self.open_level(self.model.level.name)),
                 ("Écraser", lambda: self.save(force=True, then=then)), ("Annuler", None))))
            return False
        except StorageError as e:
            self.notify(str(e), error=True)
            return False
        finally:
            self._update_title()
        if written:
            self.notify("Niveau enregistré.")
        if then is not None:
            then()
        return True

    def undo(self) -> None:
        """Undo the last action."""
        self.tools.finish()
        label = self.model.undo()
        if label:
            self.notify(f"Annulé : {label.lower()}")

    def redo(self) -> None:
        """Do again the last action undone."""
        self.tools.finish()
        label = self.model.redo()
        if label:
            self.notify(f"Rétabli : {label.lower()}")

    def ask_file(self, title: str, extensions: Sequence[str]) -> Path | None:
        """Let the user choose a file of the disk with the window of Windows."""
        from tkinter import Tk, filedialog
        root = Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        try:
            patterns = " ".join(f"*{extension}" for extension in extensions)
            path = filedialog.askopenfilename(parent=root, title=title,
                                              filetypes=[("Fichiers acceptés", patterns)])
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
    app = EditorApp()
    app.init()
    while not app.should_close():
        app.run_frame()
    app.shutdown_editor()
    AudioManager.shutdown()
    DisplayManager.shutdown()
    logger.info("======= Editor Closed =======")
    return 1 if app.failed else 0
