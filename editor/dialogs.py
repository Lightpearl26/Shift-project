# -*- coding: utf-8 -*-

"""
editor.dialogs
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Windows of the editor asking something. One is shown at a time: app.dialog.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from math import ceil
from typing import TYPE_CHECKING, Callable, Sequence

# import game_libs
from game_libs.geometry import Rect
from game_libs.ui import cut_bottom, cut_left, cut_right, cut_top, dropdown, list_box, number_field
from game_libs.ui import text_field, theme

# import editor
from .model import MAX_SIZE
from .storage import StorageError

if TYPE_CHECKING:
    from .app import EditorApp

LINE: int = theme.ROW + theme.GAP


# ----- Dialog class ----- #
class Dialog:
    """
    Dialog object

    Draws itself every frame until app.dialog is no longer it. The first button is chosen by
    Enter, Escape cancels.
    """
    title: str = ""
    size: tuple[int, int] = (460, 220)
    buttons: tuple[str, ...] = ("Valider", "Annuler")

    def __init__(self) -> None:
        self.error: str = ""
        self._fresh: bool = True

    def draw(self, app: EditorApp) -> None:
        """Draw the window and react to its buttons."""
        ui = app.ui
        width, height = self.size
        font, inside = theme.text_font(), width - 4 * theme.GAP
        lines = ceil(font.measure(self.error, inside)[1]) + theme.GAP if self.error else 0
        with ui.modal(self.title, (width, height + lines)) as area:
            if self._fresh:                 # the first field can be typed in at once
                ui.focus_next, self._fresh = True, False
            row, body = cut_bottom(area, theme.ROW)
            if self.error:
                place, body = cut_bottom(body, lines)
                ui.paragraph(place, self.error, color=theme.ERROR)
            self.body(app, body)
            chosen = None
            for i in reversed(range(len(self.buttons))):
                width = theme.text_font().measure(self.buttons[i])[0] + 28
                place, row = cut_right(row, max(width, 90))
                row = cut_right(row, theme.GAP)[1]
                if ui.button(f"dialog:{i}", place, self.buttons[i], selected=i == 0):
                    chosen = i
            if ui.listening:                # no list is open above
                if ui.frame.shortcut("escape"):
                    chosen = len(self.buttons) - 1
                elif ui.frame.shortcut("enter") and chosen is None:
                    chosen = 0
        if chosen is not None:
            self.choose(app, chosen)

    def body(self, app: EditorApp, area: Rect) -> None:
        """Draw the content."""

    def choose(self, app: EditorApp, index: int) -> None:
        """A button was chosen: the first one validates, the others close."""
        if index != 0:
            app.dialog = None
            return
        try:
            self.validate(app)
        except StorageError as e:
            self.error = str(e)

    def validate(self, app: EditorApp) -> None:
        """Do what the window is for and close it; StorageError keeps it open."""


# ----- Dialogs ----- #
class Confirm(Dialog):
    """A question with one action per button; the last button cancels."""

    def __init__(self, title: str, text: str,
                 choices: Sequence[tuple[str, Callable[[], object] | None]]) -> None:
        super().__init__()
        self.title, self.text = title, text
        self.buttons = tuple(label for label, _ in choices)
        self.actions = [action for _, action in choices]
        self.size = (560, 250)

    def body(self, app: EditorApp, area: Rect) -> None:
        app.ui.paragraph(area, self.text)

    def choose(self, app: EditorApp, index: int) -> None:
        app.dialog = None
        if self.actions[index] is not None:
            self.actions[index]()


class NameDialog(Dialog):
    """Asks for a name, then calls action(name)."""

    def __init__(self, title: str, name: str, action: Callable[[str], object], text: str = "") -> None:
        super().__init__()
        self.title, self.name, self.action, self.text = title, name, action, text
        self.size = (460, 220 if not text else 270)

    def body(self, app: EditorApp, area: Rect) -> None:
        line, area = cut_top(area, theme.ROW)
        self.name = _live_text(app, "name", line, self.name)
        app.ui.paragraph(cut_top(area, theme.GAP)[1], self.text, color=theme.DIM)

    def validate(self, app: EditorApp) -> None:
        self.action(self.name)
        if app.dialog is self:          # the action may ask something else
            app.dialog = None


class NewLevel(Dialog):
    """Creates a level."""
    title = "Nouveau niveau"
    buttons = ("Créer", "Annuler")
    size = (460, 330)

    def __init__(self, app: EditorApp) -> None:
        super().__init__()
        self.name, self.width, self.height = "", 40, 23
        self.tilesets, self.tileset = app.model.storage.names("tileset"), 0

    def body(self, app: EditorApp, area: Rect) -> None:
        ui = app.ui
        field, area = _field(app, area, "Nom")
        self.name = _live_text(app, "new:name", field, self.name)
        for key, label in (("width", "Largeur"), ("height", "Hauteur")):
            field, area = _field(app, area, label)
            value = number_field(ui, f"new:{key}", field, getattr(self, key), lo=1, hi=MAX_SIZE,
                                 unit="tuiles", integer=True)
            if value is not None:
                setattr(self, key, value)
        field, area = _field(app, area, "Tuiles")
        chosen = dropdown(ui, "new:tileset", field, self.tilesets, self.tileset)
        if chosen is not None:
            self.tileset = chosen

    def validate(self, app: EditorApp) -> None:
        if not self.tilesets:
            raise StorageError("Aucun jeu de tuiles n'est disponible.")
        app.model.new_level(self.name, self.width, self.height, self.tilesets[self.tileset])
        app.dialog = None


class OpenLevel(Dialog):
    """Chooses the level to open."""
    title = "Ouvrir un niveau"
    buttons = ("Ouvrir", "Annuler")
    size = (460, 460)

    def __init__(self, app: EditorApp) -> None:
        super().__init__()
        self.names = app.model.storage.names("level")
        current = app.model.level.name if app.model.level else None
        self.selected = self.names.index(current) if current in self.names else 0

    def body(self, app: EditorApp, area: Rect) -> None:
        clicked = list_box(app.ui, "levels", cut_bottom(area, theme.GAP)[1], self.names, self.selected)
        if clicked is not None:
            self.selected = clicked

    def validate(self, app: EditorApp) -> None:
        if self.names:
            app.dialog = None
            app.open_level(self.names[self.selected])


class Choose(Dialog):
    """Chooses one name of a list, then calls action(name)."""
    buttons = ("Choisir", "Annuler")
    size = (460, 460)

    def __init__(self, title: str, names: Sequence[str], action: Callable[[str], object]) -> None:
        super().__init__()
        self.title, self.names, self.action, self.selected = title, list(names), action, 0

    def body(self, app: EditorApp, area: Rect) -> None:
        clicked = list_box(app.ui, "choices", cut_bottom(area, theme.GAP)[1], self.names, self.selected)
        if clicked is not None:
            self.selected = clicked

    def validate(self, app: EditorApp) -> None:
        self.action(self.names[self.selected])
        app.dialog = None


class Resize(Dialog):
    """Adds or removes tiles on each side of the map being painted."""
    title = "Changer la taille"
    buttons = ("Changer la taille", "Annuler")
    size = (560, 440)
    SIDES = (("left", "À gauche"), ("top", "En haut"), ("right", "À droite"), ("bottom", "En bas"))

    def __init__(self) -> None:
        super().__init__()
        self.sides: dict[str, int] = {side: 0 for side, _ in self.SIDES}
        self.lost: int = 0                      # tiles that would be erased

    def body(self, app: EditorApp, area: Rect) -> None:
        width, height = app.model.painted.data["size"]
        for side, label in self.SIDES:
            field, area = _field(app, area, label)
            across = width if side in ("left", "right") else height
            value = number_field(app.ui, f"resize:{side}", cut_left(field, 200)[0], self.sides[side],
                                 lo=1 - across, hi=MAX_SIZE, unit="tuiles", integer=True)
            if value is not None:
                self.sides[side], self.error = value, ""
                self.lost = app.model.tiles_cut(**self.sides)
        width += self.sides["left"] + self.sides["right"]
        height += self.sides["top"] + self.sides["bottom"]
        line, area = cut_top(area, LINE)
        app.ui.label(line, f"Nouvelle taille : {width} x {height} tuiles. Un nombre négatif retire.",
                     color=theme.DIM)
        app.ui.paragraph(area, self.warning(app), color=theme.WARNING)

    def warning(self, app: EditorApp) -> str:
        """What the user should know before going on."""
        texts = []
        if self.lost:
            texts.append(f"Tuiles du décor effacées : {self.lost}.")
        moved = self.sides["left"] or self.sides["top"]
        fixed = app.model.fixed_entities() if moved and app.model.painted is app.model.map else ()
        if fixed:
            texts.append("Le comportement de ces entités vise des points fixes, qui ne suivront pas : "
                         f"{', '.join(fixed)}.")
        return "\n".join(texts)

    def validate(self, app: EditorApp) -> None:
        app.model.resize(**self.sides)
        app.dialog = None


# ----- Helpers ----- #
def _field(app: EditorApp, area: Rect, label: str) -> tuple[Rect, Rect]:
    """(place of a field after its label, what remains below)."""
    line, area = cut_top(area, LINE)
    name, field = cut_left(line, 110)
    app.ui.label(cut_top(name, theme.ROW)[0], label, color=theme.DIM)
    return cut_top(field, theme.ROW)[0], area


def _live_text(app: EditorApp, id: str, rect: Rect, value: str) -> str:
    """Text field giving its value as it is typed."""
    new = text_field(app.ui, id, rect, value, live=True)
    return value if new is None else new
