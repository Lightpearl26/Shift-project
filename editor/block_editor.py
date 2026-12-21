# -*- coding: utf-8 -*-

"""
editor.block_editor
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    The behaviour whose blocks are shown: what is chosen, and what the user does to it.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING, Callable

# import game_libs
from game_libs.ecs_core.ai.vocabulary import COMMANDS
from game_libs.ui import LEFT, theme

# import editor
from . import block_edits as edits
from .block_edits import Item, Path
from .blocks import Arg, Script, Situation, Unreadable, Unwritable, read, write
from .sentences import Row, follow, rows
from .storage import StorageError

if TYPE_CHECKING:
    from .app import EditorApp
    from .documents import Change

IF: int = -1                # stands for "Si" beside the ranks in COMMANDS
PLACE: int = 48             # side of what is shown on the map while choosing a point


# ----- BlockEditor class ----- #
class BlockEditor:
    """
    BlockEditor object

    Attributes:
        - name (str | None): Behaviour opened; the blocks take the place of the map.
        - path (Path | None): Block or situation chosen.
        - script (Script | None): What the text says, only to be shown: edit() changes the text.
        - problem (Unreadable | None): Why it can only be shown as a text.
        - picking (Callable | None): Receives the point the user is choosing on the map.
    """

    def __init__(self, app: EditorApp) -> None:
        self.app: EditorApp = app
        self.name: str | None = None
        self.path: Path | None = None
        self.text: str = ""
        self.script: Script | None = None
        self.problem: Unreadable | None = None
        self.rows: list[Row] = []
        self.show_text: bool = False
        self.users: dict[str, int] = {}         # level -> its entities doing this
        self.types: list[str] = []              # types of entities doing this
        self.copied: tuple[Item, list[Arg]] | None = None
        self.picking: Callable[[int, int], None] | None = None
        self._editing: bool = False

    # ----- Opening ----- #
    @property
    def shown(self) -> bool:
        """The blocks are on the screen, rather than the map."""
        return self.name is not None and self.picking is None

    def open(self, name: str) -> None:
        """Show the blocks of a behaviour."""
        self.close()
        self.name = name
        if self._load():
            self.count_users()

    def close(self) -> None:
        """Go back to the map, left as it was."""
        self.name = self.path = self.picking = self.script = self.problem = None
        self.show_text = False

    def count_users(self) -> None:
        """Look again for who runs this behaviour."""
        if self.name is not None:
            model = self.app.model
            self.users, self.types = model.script_uses(self.name), model.script_types(self.name)

    def _load(self) -> bool:
        """Read the text again; closes and returns False when there is none any more."""
        try:
            self.text = self.app.model.text("ai_script", self.name)
        except StorageError as e:
            self.close()
            self.app.notify(str(e), error=True)
            return False
        self.script = self.problem = None
        self.rows = []
        try:
            self.script = read(self.text)
            self.rows = rows(self.script)
        except Unreadable as e:
            self.problem, self.path = e, None
        return True

    def changed(self, change: Change) -> None:
        """The model has changed."""
        if self.name is None:
            return
        if change.kind == "open":
            self.close()
        elif change.kind == "script" and not self._editing:     # undone, or done again
            old, self.picking = self.script, None
            if self._load() and self.path is not None and self.script is not None:
                self.path = follow(old, self.script, self.path) if old else None

    # ----- Changing ----- #
    def edit(self, label: str, action: Callable[[Script], Path | None]) -> bool:
        """
        Change the blocks as one step of the history: action changes the script it receives and
        returns the path of what is chosen next. False, with a message, when it is refused.
        """
        self.picking = None                     # the block that waited for a point may go away
        script = read(self.text)
        try:
            path = action(script)
            text = write(script)
        except Unwritable as e:
            self.app.notify(str(e), error=True)
            return False
        self._editing = True
        try:
            self.app.model.set_text("ai_script", self.name, text, label, self.text)
        except StorageError as e:               # changed or removed by another program
            self.app.notify(str(e), error=True)
            self.path = None
            self._load()
            return False
        finally:
            self._editing = False
        self._load()
        self.path = path
        return True

    def _after(self, script: Script) -> Path:
        """Where a new block goes: after the one chosen, else at the end."""
        path = self.path
        if path is None:
            path = (len(script.situations) - 1,)
        if len(path) == 1:
            return *path, len(script.situations[path[0]].blocks)
        return *path[:-1], path[-1] + 1

    def new(self, number: int) -> edits.Block:
        """A new block, given by its rank in COMMANDS."""
        return edits.new_if() if number == IF else edits.new_block(COMMANDS[number])

    def add(self, number: int, slot: Path | None = None) -> None:
        """Add an action, after the block chosen unless told where."""
        self.edit("Ajouter une action",
                  lambda script: edits.insert(script, slot or self._after(script), [self.new(number)]))

    def add_situation(self) -> None:
        """Add a situation after the one chosen."""
        self.edit("Ajouter une situation", lambda script: edits.add_situation(
            script, edits.place_for_situation(script, self.path)))

    def drop(self, payload: tuple, slot: Path) -> None:
        """Something was dropped among the blocks."""
        if payload[0] == "action":
            self.add(payload[1], slot)
        elif payload[0] == "block":
            source = payload[1]
            self.edit("Déplacer une action", lambda script: edits.move(script, source, slot) or source)

    def move_situation(self, rank: int, step: int) -> None:
        """Move a situation up (-1) or down (1)."""
        target = rank - 1 if step < 0 else rank + 2
        self.edit("Déplacer une situation", lambda script: edits.move(script, (rank,), (target,)))

    def remove(self) -> None:
        """Remove what is chosen."""
        if self.path is None:
            return
        what = "une situation" if len(self.path) == 1 else "une action"
        self.edit(f"Supprimer {what}", lambda script: edits.remove(script, self.path))

    def duplicate(self) -> None:
        """Put a copy of what is chosen just after it."""
        def action(script: Script) -> Path:
            slot = *self.path[:-1], self.path[-1] + 1
            return edits.insert(script, slot, [edits.copy(edits.at(script, self.path))])

        if self.path is not None:
            self.edit("Dupliquer", action)

    def copy(self) -> None:
        """Keep a copy of what is chosen, also for another behaviour."""
        if self.path is not None:
            self.copied = edits.copy(edits.at(self.script, self.path)), self.script.args

    def cut(self) -> None:
        """Copy then remove."""
        self.copy()
        self.remove()

    def paste(self) -> None:
        """Put what was copied after what is chosen."""
        def action(script: Script) -> Path:
            item, args = self.copied
            if isinstance(item, Situation):
                slot: Path = (len(script.situations) if self.path is None else self.path[0] + 1,)
            else:
                slot = self._after(script)
            return edits.paste(script, slot, [edits.copy(item)], args)

        if self.copied is not None:
            self.edit("Coller", action)

    def shortcuts(self) -> None:
        """Keys while the blocks are open."""
        frame = self.app.ui.frame
        if frame.shortcut("escape"):
            if self.picking is not None:
                self.picking = None
            elif self.path is not None:
                self.path = None
            else:
                self.close()
            return
        if self.script is None or not self.shown or self.show_text:
            return
        for combo, action in (("delete", self.remove), ("ctrl+c", self.copy), ("ctrl+x", self.cut),
                              ("ctrl+v", self.paste), ("ctrl+d", self.duplicate)):
            if frame.shortcut(combo):
                action()

    # ----- Choosing a point ----- #
    def pick_point(self, then: Callable[[int, int], None]) -> None:
        """Show the map until the user clicks on it, then call then(x, y)."""
        app = self.app
        if app.level is None:
            app.notify("Ce niveau ne peut pas être affiché : tapez les deux nombres.", error=True)
            return
        app.edit_map(app.model.map.name)
        self.picking = then
        app.notify("Cliquez sur la carte à l'endroit voulu. Échap : renoncer.")

    def _place(self) -> tuple[int, int]:
        """The point under the mouse, as it would be kept."""
        app = self.app
        app.tools.entities.free = app.ui.frame.mods.alt
        x, y = app.tools.entities.place(app.viewport.world_at(app.ui.frame.mouse), (PLACE, PLACE))
        return round(x), round(y)

    def pick(self) -> None:
        """Take the point clicked on the map."""
        app = self.app
        if LEFT in app.ui.frame.pressed and app.pointing_at_map and not app.panning:
            place = self._place()
            if app.on_level(place):
                then, self.picking = self.picking, None
                then(*place)
            else:
                app.notify("Choisissez un endroit de la carte.")

    def draw_place(self) -> None:
        """Show where the point would be."""
        app, view = self.app, self.app.viewport
        if app.pointing_at_map:
            x, y = self._place()
            side = PLACE * view.zoom
            app.ui.gfx.draw_rect((view.rect.x + (x - view.x) * view.zoom - side / 2,
                                  view.rect.y + (y - view.y) * view.zoom - side / 2, side, side),
                                 theme.WARNING, thickness=2)
