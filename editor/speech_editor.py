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
from copy import deepcopy
from typing import TYPE_CHECKING, Callable

# import game_libs
from game_libs import config
from game_libs.dialog.parser import parse_dialogs
from game_libs.dialog.runtime import MAX_LINES, DialogRuntime

# import editor
from .blocks import Unreadable, Unwritable
from .speech import (Answer, Choice, Speech, answers_of, finder, following, loops, reaches, read,
                     write)
from .storage import StorageError

if TYPE_CHECKING:
    from pyvkgame import Texture
    from game_libs.dialog.component import Dialog as SpokenDialog
    from game_libs.rendering.gfx import Gfx
    from .app import EditorApp
    from .documents import Change


Part = str | int                # "before", "question", "after", or the rank of an answer
Place = tuple[Part, int]        # a text: its part, its rank there
REST: float = 1.2               # seconds left to read a text, in the preview of a dialog with a choice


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
        - paragraph (Place): The text the preview shows: (part, rank).
        - typing (Place | None): Text about to take the keyboard.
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
        self.paragraph: Place = "before", 0
        self.shown_answer: int = 0              # the one selected in the preview of the question
        self.typing: Place | None = None
        self.playing: bool = False
        self._rest: float = 0.0                 # before going on with a dialog that has a choice
        self._files: dict[str, list[Speech] | None] = {}    # None: unreadable
        self._answers: dict[str, list[str]] = {}            # dialog -> see answers_to()
        self._find: Callable[[str], Speech | None] = lambda name: None
        self._runtime: DialogRuntime | None = None
        self._target: Texture | None = None

    # ----- Opening ----- #
    def refresh(self) -> None:
        """Read again every file of dialogs."""
        self._files = {name: self._read(name) for name in self.app.model.storage.names("dialog")}
        self._answers.clear()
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
        self.paragraph, self.uses, self.siblings = ("before", 0), [], []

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
            self.paragraph = self._near(self.paragraph)
            self.endless = loops(self.name, finder(self.file, self._files.get))

    def _near(self, place: Place) -> Place:
        """The same text, or one that still exists."""
        part, rank = place
        choice = self.speech.choice
        if part != "before" and (choice is None or type(part) is int and part >= len(choice.answers)):
            return "before", max(0, len(self.speech.paragraphs) - 1)
        if part == "question":
            return place
        return part, max(0, min(rank, len(texts_of(self.speech, part)[0]) - 1))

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

    def answers_to(self, name: str) -> list[str]:
        """Every answer that a dialog said by a scene, and those that follow it, can ask for."""
        if name not in self._answers:
            self._answers[name] = answers_of(name, finder(name, self._files.get))
        return self._answers[name]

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

    def set_paragraph(self, place: Place | int, text: str) -> None:
        """Change a text; an int is the rank of one before the choice."""
        part, rank = _place(place)

        def change(speech: Speech) -> None:
            if part == "question":
                speech.choice.question = text
            else:
                texts_of(speech, part)[0][rank] = text

        self.edit("Changer un texte", change)

    def add_paragraph(self, part: Part = "before") -> None:
        """Add a text at the end of a part, ready to be typed."""
        def add(speech: Speech) -> None:
            for values in texts_of(speech, part):
                values.append("")

        if self.edit("Ajouter un texte", add):
            self.paragraph = self.typing = part, len(texts_of(self.speech, part)[0]) - 1

    def move_paragraph(self, place: Place | int, step: int) -> None:
        """Move a text up (-1) or down (1) in its part."""
        part, rank = _place(place)

        def move(speech: Speech) -> None:
            for values in texts_of(speech, part):
                values.insert(rank + step, values.pop(rank))

        if self.edit("Déplacer un texte", move):
            self.paragraph = part, rank + step

    def remove_paragraph(self, place: Place | int) -> None:
        """Remove a text."""
        part, rank = _place(place)
        self.edit("Supprimer un texte", lambda speech: [values.pop(rank) for values in texts_of(speech, part)])

    def set_speaker(self, place: Place | int, name: str) -> None:
        """Change who says a text; empty: nobody in particular."""
        part, rank = _place(place)

        def change(speech: Speech) -> None:
            if part == "question":
                speech.choice.speaker = name.strip()
            else:
                texts_of(speech, part)[1][rank] = name.strip()

        self.edit("Changer qui parle", change)

    # ----- Choice ----- #
    def add_choice(self) -> None:
        """Ask the player something after the texts."""
        if self.edit("Ajouter un choix", lambda speech: setattr(speech, "choice", Choice(
                answers=[Answer("Oui"), Answer("Non")]))):
            self.paragraph = self.typing = "question", 0

    def remove_choice(self) -> None:
        """Remove the question and its answers; the texts after it stay."""
        def remove(speech: Speech) -> None:
            speech.paragraphs += speech.choice.paragraphs
            speech.speakers += speech.choice.speakers
            speech.choice = None

        self.edit("Supprimer un choix", remove)

    def add_answer(self) -> None:
        """Add an answer, with a text no other has."""
        texts = [answer.text for answer in self.speech.choice.answers]
        number = len(texts) + 1
        while f"Réponse {number}" in texts:
            number += 1
        self.edit("Ajouter une réponse", lambda speech: speech.choice.answers.append(Answer(f"Réponse {number}")))

    def set_answer(self, rank: int, text: str) -> None:
        """Change the text of an answer; the scenes of the level that use it follow."""
        model, text = self.app.model, text.strip()
        old = self.speech.choice.answers[rank].text
        saying = {name for name in model.storage.names("dialog")
                  if reaches(name, finder(name, self._files.get), self.file, self.name)}
        model.history.begin("Changer une réponse")
        try:
            if self.edit("Changer une réponse", lambda speech: setattr(speech.choice.answers[rank], "text", text)):
                model.rename_answer(saying, old, text)
        except StorageError as e:               # a scene was changed by another program
            model.history.cancel()
            self.app.notify(str(e), error=True)
        finally:
            model.history.end()

    def move_answer(self, rank: int, step: int) -> None:
        """Move an answer up (-1) or down (1)."""
        self.edit("Déplacer une réponse", lambda speech: speech.choice.answers.insert(
            rank + step, speech.choice.answers.pop(rank)))

    def remove_answer(self, rank: int) -> None:
        """Remove an answer and what is said then."""
        self.edit("Supprimer une réponse", lambda speech: speech.choice.answers.pop(rank))

    def set_answer_goto(self, rank: int, name: str | None) -> None:
        """Change the dialog an answer leads to; None: what comes after the choice."""
        self.edit("Changer la suite d'une réponse", lambda speech: setattr(speech.choice.answers[rank], "goto", name))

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
        return any(name in self.siblings for name in following(speech))

    def copy_text(self, name: str) -> str:
        """Text of a file holding a copy of this dialog under another name."""
        copied = deepcopy(self.speech)
        copied.name = name
        for part in (copied, *(copied.choice.answers if copied.choice else ())):
            if part.goto == self.name:
                part.goto = name
        return write([copied])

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

    def answer_rows_of(self, answer: str) -> int:
        """How many lines an answer takes on the screen."""
        return self.runtime.answer_rows(answer)

    def play(self) -> None:
        """Say the dialog as the game does."""
        self._find = finder(self.file, self._files.get)
        self.playing, self._rest = True, REST
        asks = bool(answers_of(self.name, finder(self.file, self._files.get)))
        self._run(self.runtime.start if asks else self.runtime.start_autorun, self.name)

    def stop(self) -> None:
        """Stop saying it."""
        if self.playing:
            self.playing = False
            self.runtime.stop()

    def update(self, dt: float) -> None:
        """Go on with what is being said."""
        if self.playing:
            self._run(self.runtime.update, dt)
        if self.playing and self.runtime.waiting and not self.runtime.choosing:     # a dialog with a choice
            self._rest -= dt
            if self._rest <= 0:
                self._rest = REST
                self._run(lambda _: self.runtime.press(), None)

    def answer(self, rank: int) -> None:
        """Give an answer to what is being said."""
        self.runtime.selected = rank
        self._run(lambda _: self.runtime.press(), None)

    def _run(self, step: Callable[[object], None], value: object) -> None:
        try:
            step(value)
        except ValueError:                      # leads to a dialog that does not exist: it ends there
            self.runtime.stop()
        self.playing = self.runtime.active


# ----- Helpers ----- #
def _place(place: Place | int) -> Place:
    return ("before", place) if type(place) is int else place


def texts_of(speech: Speech, part: Part) -> tuple[list[str], list[str]]:
    """(texts, who says them) of a part of a dialog, but the question."""
    owner = speech if part == "before" else speech.choice if part == "after" else speech.choice.answers[part]
    return owner.paragraphs, owner.speakers


def _said(speech: Speech | None, name: str) -> SpokenDialog:
    if speech is None:
        raise ValueError(f"Unknown dialog: {name}")
    return parse_dialogs(write([speech]))[name]
