# -*- coding: utf-8 -*-

"""
editor.speech_editor
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    The dialog shown in its tab: its text, what the user does to it, its preview.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING, Callable

# import game_libs
from game_libs import config
from game_libs.dialog.parser import parse_dialogs
from game_libs.dialog.runtime import MAX_LINES, DialogRuntime

# import editor
from .blocks import Unreadable, Unwritable
from .speech import Speech, finder, gotos, loops, read, write
from .storage import StorageError

if TYPE_CHECKING:
    from pyvkgame import Texture
    from game_libs.dialog.component import Dialog as SpokenDialog
    from game_libs.rendering.gfx import Gfx
    from .app import EditorApp
    from .documents import Change


# ----- SpeechEditor class ----- #
class SpeechEditor:
    """
    SpeechEditor object

    Attributes:
        - rows (list[tuple[str, str]]): (file, dialog) of each line of the list; a file always
          has a line of its own name first.
        - file, name (str | None): Dialog opened.
        - speech (Speech | None): What it says, only to be shown: edit() changes the text.
        - problem (Unreadable | None): Why its file can only be shown as a text.
        - paragraph (int): The one the preview shows.
        - typing (int | None): Paragraph about to take the keyboard.
        - playing (bool): The preview runs as in the game.
    """
    SCREEN: tuple[int, int] = config.WINDOW_SIZE        # of the game

    def __init__(self, app: EditorApp) -> None:
        self.app: EditorApp = app
        self.rows: list[tuple[str, str]] = []
        self.file: str | None = None
        self.name: str | None = None
        self.text: str = ""
        self.speech: Speech | None = None
        self.siblings: list[str] = []           # other dialogs of the file
        self.problem: Unreadable | None = None
        self.uses: list[str] = []
        self.endless: bool = False              # the dialogs that follow come back to it
        self.paragraph: int = 0
        self.typing: int | None = None
        self.playing: bool = False
        self._files: dict[str, list[Speech] | None] = {}    # None: unreadable
        self._find: Callable[[str], Speech | None] = lambda name: None
        self._runtime: DialogRuntime | None = None
        self._target: Texture | None = None

    # ----- Opening ----- #
    def refresh(self) -> None:
        """Read again every file of dialogs."""
        self._files = {name: self._read(name) for name in self.app.model.storage.names("dialog")}
        self.rows = [row for file, speeches in self._files.items()
                     for row in [(file, file), *((file, s.name) for s in speeches or () if s.name != file)]]
        self._load()

    def _read(self, file: str) -> list[Speech] | None:
        try:
            return read(self.app.model.text("dialog", file))
        except (StorageError, Unreadable):
            return None

    def open(self, file: str, name: str | None = None) -> None:
        """Show a dialog: the one named as its file unless told otherwise."""
        self.close()
        self.file, self.name = file, name or file
        self._load()
        self.count_uses()

    def close(self) -> None:
        """Show no dialog."""
        self.stop()
        self.file = self.name = self.speech = self.problem = self.typing = None
        self.paragraph, self.uses, self.siblings = 0, [], []

    def _load(self) -> None:
        """Take the text again; the dialog may be gone."""
        self.stop()
        if self.file is None:
            return
        try:
            self.text = self.app.model.text("dialog", self.file)
        except StorageError as e:
            self.close()
            self.app.notify(str(e), error=True)
            return
        self.speech = self.problem = None
        try:
            speeches = read(self.text)
        except Unreadable as e:
            self.problem = e
            return
        self.speech = next((s for s in speeches if s.name == self.name), None)
        self.siblings = [s.name for s in speeches if s.name != self.name]
        if self.speech is not None:
            self.paragraph = max(0, min(self.paragraph, len(self.speech.paragraphs) - 1))
            self.endless = loops(self.name, finder(self.file, self._files.get))

    def count_uses(self) -> None:
        """Look again for what says this dialog."""
        if self.name is not None:
            self.uses = self.app.model.dialog_uses(self.name)

    def changed(self, change: Change) -> None:
        """The model has changed."""
        if change.kind == "open":
            self.close()
        elif change.kind == "dialog":
            self.refresh()

    # ----- Changing ----- #
    def edit(self, label: str, action: Callable[[Speech], object]) -> bool:
        """Change the dialog as one step of the history. False, with a message, when it is refused."""
        def change(speeches: list[Speech]) -> None:
            action(next(s for s in speeches if s.name == self.name))
        return self._edit_file(label, change)

    def _edit_file(self, label: str, action: Callable[[list[Speech]], object]) -> bool:
        speeches = read(self.text)
        action(speeches)
        try:
            text = write(speeches)
        except Unwritable as e:
            self.app.notify(str(e), error=True)
            return False
        try:
            self.app.model.set_text("dialog", self.file, text, label, self.text)
        except StorageError as e:               # changed or removed by another program
            self.app.notify(str(e), error=True)
            self.refresh()
            return False
        return True

    def set_paragraph(self, rank: int, text: str) -> None:
        """Change a text."""
        self.edit("Changer un texte", lambda speech: speech.paragraphs.__setitem__(rank, text))

    def add_paragraph(self) -> None:
        """Add a text at the end, ready to be typed."""
        def add(speech: Speech) -> None:
            speech.paragraphs.append("")
            speech.speakers.append("")

        if not self.edit("Ajouter un texte", add):
            return
        self.paragraph = self.typing = len(self.speech.paragraphs) - 1

    def move_paragraph(self, rank: int, step: int) -> None:
        """Move a text up (-1) or down (1)."""
        def move(speech: Speech) -> None:
            for values in (speech.paragraphs, speech.speakers):
                values.insert(rank + step, values.pop(rank))

        if self.edit("Déplacer un texte", move):
            self.paragraph = rank + step

    def remove_paragraph(self, rank: int) -> None:
        """Remove a text."""
        self.edit("Supprimer un texte", lambda speech: (speech.paragraphs.pop(rank), speech.speakers.pop(rank)))

    def set_speaker(self, rank: int, name: str) -> None:
        """Change who says a text; empty: nobody in particular."""
        self.edit("Changer qui parle", lambda speech: speech.speakers.__setitem__(rank, name.strip()))

    def set_goto(self, name: str | None) -> None:
        """Change what comes next."""
        self.edit("Changer la suite d'un dialogue", lambda speech: setattr(speech, "goto", name))

    def remove(self) -> None:
        """Remove this dialog from a file holding others."""
        if self._edit_file("Supprimer un dialogue", lambda speeches: speeches.remove(self.speech)):
            self.close()

    def tied(self) -> bool:
        """It goes on with dialogs only its file has: a copy elsewhere would lose them."""
        speech = self.speech
        following = gotos(speech.blocks) if speech.blocks is not None else [speech.goto]
        return any(name in self.siblings for name in following)

    def copy_text(self, name: str) -> str:
        """Text of a file holding a copy of this dialog under another name."""
        goto = name if self.speech.goto == self.name else self.speech.goto
        return write([Speech(name, self.speech.paragraphs, goto, self.speech.blocks, self.speech.speakers)])

    # ----- Preview ----- #
    @property
    def runtime(self) -> DialogRuntime:
        """The box of the game, saying the dialogs as they are in the editor."""
        if self._runtime is None:
            self._runtime = DialogRuntime.for_game(self._spoken)
        return self._runtime

    def _spoken(self, name: str) -> SpokenDialog:
        return _said(self._find(name), name)

    def loader(self, file: str) -> Callable[[str], SpokenDialog]:
        """Gives the dialogs that follow one another from a file, as they are in the editor."""
        find = finder(file, self._files.get)
        return lambda name: _said(find(name), name)

    def target(self, gfx: Gfx, size: tuple[int, int]) -> Texture:
        """Where the preview is drawn before being scaled."""
        if self._target is None or self._target.size != size:
            self._target = gfx.renderer.create_render_target(*size)
        return self._target

    def overflows(self, text: str) -> bool:
        """The box does not show the whole text."""
        return self.rows_of(text) > MAX_LINES

    def rows_of(self, text: str) -> int:
        """How many lines of the box a text takes."""
        return self.runtime.rows([line.strip() for line in text.split("\n")])

    def play(self) -> None:
        """Say the dialog as the game does."""
        self._find = finder(self.file, self._files.get)
        self.playing = True
        self._run(self.runtime.start_autorun, self.name)

    def stop(self) -> None:
        """Stop saying it."""
        if self.playing:
            self.playing = False
            self.runtime.stop()

    def update(self, dt: float) -> None:
        """Go on with what is being said."""
        if self.playing:
            self._run(self.runtime.update, dt)

    def _run(self, step: Callable[[object], None], value: object) -> None:
        try:
            step(value)
        except ValueError:                      # leads to a dialog that does not exist: it ends there
            self.runtime.stop()
        self.playing = self.runtime.active


# ----- Helpers ----- #
def _said(speech: Speech | None, name: str) -> SpokenDialog:
    if speech is None:
        raise ValueError(f"Unknown dialog: {name}")
    return parse_dialogs(write([speech]))[name]
