# -*- coding: utf-8 -*-

"""
editor.speech_panels
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Tab of the dialogs: list, paragraphs with the box of the game, uses.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING, Callable

# import game_libs
from game_libs.dialog.parser import ChoiceBlock
from game_libs.dialog.runtime import MAX_ANSWERS, MAX_LINES, MAX_ROWS
from game_libs.geometry import Rect
from game_libs.ui import cut_bottom, cut_left, cut_right, cut_top, list_box, pad, scroll_area
from game_libs.ui import text_area, text_field, text_height, theme

# import editor
from .block_panels import text_view
from .entity_settings import Lines, scrolled
from .panels import name_picker
from .speech import Answer, Speech, outline
from .speech_editor import Part, Place, texts_of

if TYPE_CHECKING:
    from .app import EditorApp
    from .speech_editor import SpeechEditor

MARGIN: int = 10            # around the box, in the preview
INDENT: int = 24
END: str = "La fin"


# ----- Left panel ----- #
def speech_list(app: EditorApp, rect: Rect) -> None:
    """Every dialog of the project."""
    ui, speech = app.ui, app.speech
    line, rect = cut_top(rect, theme.ROW + theme.GAP)
    if ui.button("new_dialog", cut_top(line, theme.ROW)[0], "Nouveau dialogue…", icon="+"):
        app.ask_new_dialog()
    rows = [name if name == file else f"      {name}" for file, name in speech.rows]
    opened = (speech.file, speech.name)
    chosen = list_box(ui, "speeches", rect, rows, speech.rows.index(opened) if opened in speech.rows else None)
    if chosen is not None:
        app.open_speech(*speech.rows[chosen])


# ----- Centre ----- #
def speech_view(app: EditorApp, rect: Rect) -> None:
    """What the dialog opened says."""
    ui, editor = app.ui, app.speech
    ui.panel(rect)
    area = pad(rect, theme.GAP)
    if editor.file is None:
        ui.label(area, "Choisissez un dialogue dans la liste, ou creez-en un.", color=theme.DIM, align="center")
        return
    head, area = cut_top(area, theme.ROW + theme.GAP)
    ui.label(cut_top(head, theme.ROW)[0], editor.name, color=theme.ACCENT)
    speech = editor.speech
    if editor.problem is not None:
        text_view(app, area, editor.text, editor.problem)
    elif speech is None:
        ui.paragraph(area, f"Le fichier « {editor.file} » ne contient aucun dialogue de ce nom : le jeu ne "
                           "pourra pas le dire.", color=theme.ERROR)
    elif speech.blocks is not None:
        _read_only(app, area, speech)
    else:
        scale = _scale(app, area, speech)
        preview, area = cut_bottom(area, _preview_height(app, area, speech))
        _paragraphs(app, cut_bottom(area, theme.GAP)[1], speech)
        if editor.speech is not None:           # it may just have been changed
            _preview(app, preview, editor.speech, scale)


def _paragraphs(app: EditorApp, rect: Rect, speech: Speech) -> None:
    ui, editor = app.ui, app.speech
    with scroll_area(ui, "speech", rect, ui.state.get("speech:height", rect.h)) as content:
        page = _Page(app, Lines(app, content), speech)
        page.draw()
        ui.state["speech:height"] = page.lines.y - content.y
    if page.action is not None:                 # once everything is drawn: it changes the texts
        page.action()


class _Page:
    """The texts of a dialog, its choice and what comes next. action: what the user asked for."""

    def __init__(self, app: EditorApp, lines: Lines, speech: Speech) -> None:
        self.app, self.ui, self.editor, self.lines, self.speech = app, app.ui, app.speech, lines, speech
        self.action: Callable[[], None] | None = None

    def draw(self) -> None:
        editor, lines = self.editor, self.lines
        self._texts("before", "Texte")
        self._add_text("speech:add", "before")
        if self.speech.choice is None:
            if self.ui.button("speech:choice", cut_left(lines.line(), 200)[0], "Ajouter un choix", icon="+",
                              tooltip="Le joueur repond a une question, pendant une cinematique"):
                self.action = editor.add_choice
        else:
            self._choice()
        following = self._follow("speech:goto", self.speech.goto, END)
        if following is not None:
            self.action = lambda: editor.set_goto(following or None)
        if editor.endless:
            lines.text("Ces dialogues se suivent en boucle : ils ne s'arreteront jamais.", theme.WARNING)

    # ----- Texts ----- #
    def _buttons(self, id: str, head: Rect, what: str, rank: int, count: int, move: Callable[[int], None],
                 remove: Callable[[], None], least: int = 0) -> Rect:
        """The buttons at the right of a line; returns what is left of it."""
        for key, icon, tip, enabled, do in (
                ("remove", "×", f"Supprimer {what}", count > least, remove),
                ("down", "↓", "Descendre", rank < count - 1, lambda: move(1)),
                ("up", "↑", "Monter", rank > 0, lambda: move(-1))):
            button, head = cut_right(head, theme.ROW)
            head = cut_right(head, 4)[1]
            if self.ui.button(f"{id}:{key}", button, "", icon=icon, tooltip=tip, enabled=enabled):
                self.action = do
        return head

    def _texts(self, part: Part, title: str) -> None:
        editor, (texts, speakers) = self.editor, texts_of(self.speech, part)
        for i, text in enumerate(texts):
            place = part, i
            head = self._buttons(text_id(editor, place), self.lines.line(gap=2), "ce texte", i, len(texts),
                                 lambda step, place=place: editor.move_paragraph(place, step),
                                 lambda place=place: editor.remove_paragraph(place))
            self._text(place, head, f"{title} {i + 1}", text, speakers[i])

    def _text(self, place: Place, head: Rect, title: str, text: str, speaker: str) -> None:
        """A text, who says it, and what is wrong with it."""
        ui, editor, lines, id = self.ui, self.editor, self.lines, text_id(self.editor, place)
        ui.label(head, title, color=theme.TEXT if place == editor.paragraph else theme.DIM)
        label, field = cut_left(lines.line(gap=4), 90)
        ui.label(label, "Qui parle", color=theme.DIM)
        new = text_field(ui, f"{id}:speaker", cut_left(field, 260)[0], speaker, placeholder="personne")
        if ui.focus == f"{id}:speaker":
            editor.paragraph = place
        if new is not None and new.strip() != speaker:
            self.action = lambda: editor.set_speaker(place, new)
        if editor.typing == place and ui.listening:
            ui.focus_next, editor.typing = True, None
        typed = _typed(self.app, id, text)
        changed = text_area(ui, id, lines.line(max(2 * theme.ROW, text_height(typed, lines.area.w))), text)
        if ui.focus == id:
            editor.paragraph = place
        if changed is not None:
            self.action = lambda: editor.set_paragraph(place, changed)
        if editor.overflows(typed):
            warning = lines.line()
            ui.label(warning, f"Ce texte depasse : {MAX_LINES} lignes au plus.", color=theme.WARNING)
            ui.tooltip(f"{id}:overflow", warning, "Coupez-le en deux textes : la boite du jeu ne montre que "
                                                  "ses premieres lignes.")

    def _add_text(self, id: str, part: Part, label: str = "Ajouter un texte") -> None:
        if self.ui.button(id, cut_left(self.lines.line(), 200)[0], label, icon="+"):
            self.action = lambda: self.editor.add_paragraph(part)

    def _follow(self, id: str, goto: str | None, none: str) -> str | None:
        """The list of the dialogs that can come next; returns the new one, empty for none."""
        editor = self.editor
        label, field = cut_left(self.lines.line(), 60)
        self.ui.label(label, "Puis", color=theme.DIM)
        names = [*(name for name in self.app.dialogs if name != editor.name),
                 *(name for name in editor.siblings if name not in self.app.dialogs)]
        if goto == editor.name:                 # as a question asked again
            names.append(editor.name)
        return name_picker(self.ui, id, cut_left(field, 260)[0], names, goto or "", none=none)

    # ----- Choice ----- #
    def _choice(self) -> None:
        editor, lines, choice, whole = self.editor, self.lines, self.speech.choice, self.lines.area
        button, head = cut_right(lines.line(gap=2), theme.ROW)
        if self.ui.button("speech:choice:remove", button, "", icon="×", tooltip="Supprimer le choix et ses reponses"):
            self.action = editor.remove_choice
        self._text(("question", 0), head, "Question", choice.question, choice.speaker)
        lines.text("Le joueur ne peut repondre que pendant une cinematique.")
        for i, answer in enumerate(choice.answers):
            self._answer(i, answer, len(choice.answers))
            lines.area = whole
        if self.ui.button("speech:answer:add", cut_left(lines.line(), 200)[0], "Ajouter une reponse", icon="+",
                          enabled=len(choice.answers) < MAX_ANSWERS, tooltip=f"{MAX_ANSWERS} reponses au plus"):
            self.action = editor.add_answer
        if choice.paragraphs:
            self.ui.label(lines.line(), "Ensuite, quelle que soit la reponse :", color=theme.DIM)
        self._texts("after", "Texte")
        self._add_text("speech:after:add", "after", "Texte apres le choix")

    def _answer(self, i: int, answer: Answer, count: int) -> None:
        editor, lines, id = self.editor, self.lines, f"speech:answer:{i}"
        head = self._buttons(id, lines.line(gap=4), "cette reponse", i, count,
                             lambda step: editor.move_answer(i, step), lambda: editor.remove_answer(i), least=1)
        label, field = cut_left(head, 90)
        self.ui.label(label, f"Reponse {i + 1}")
        text = text_field(self.ui, id, field, answer.text)
        if self.ui.focus == id:
            editor.paragraph = "question", 0
            editor.shown_answer = i
        if text is not None and text.strip() != answer.text:
            self.action = lambda: editor.set_answer(i, text)
        if editor.answer_rows_of(answer.text) > MAX_ROWS:
            self.ui.label(lines.line(), f"Cette reponse depasse : {MAX_ROWS} lignes au plus.", color=theme.WARNING)
        lines.area = Rect(lines.area.x + INDENT, lines.area.y, lines.area.w - INDENT, lines.area.h)
        self._texts(i, "Texte")
        self._add_text(f"{id}:add", i)
        following = self._follow(f"{id}:goto", answer.goto, "La suite")
        if following is not None:
            self.action = lambda: editor.set_answer_goto(i, following or None)


def text_id(editor: SpeechEditor, place: Place) -> str:
    """Id of the widget of a text."""
    part, rank = place
    return f"speech:{editor.file}:{editor.name}:" + (f"{rank}" if part == "before" else f"{part}:{rank}")


def _typed(app: EditorApp, id: str, text: str) -> str:
    """The text as it is being typed."""
    edit = app.ui.state.get(f"{id}:edit")
    return text if edit is None else edit.text


def _read_only(app: EditorApp, rect: Rect, speech: Speech) -> None:
    ui = app.ui
    choice = any(isinstance(block, ChoiceBlock) for block in speech.blocks)
    with scroll_area(ui, "speech", rect, ui.state.get("speech:height", rect.h)) as content:
        lines = Lines(app, content)
        lines.text("Ce dialogue a plusieurs choix, ou un choix dans une reponse : il ne se modifie pas ici. Pour en faire "
                   "autant, menez une reponse vers un autre dialogue." if choice else
                   "Des textes suivent un renvoi, et le jeu ne les dit jamais : ce dialogue ne se modifie pas ici.",
                   theme.WARNING)
        for depth, text in outline(speech.blocks):
            lines.area = Rect(content.x + depth * INDENT, content.y, content.w - depth * INDENT, content.h)
            lines.text(text or "(texte vide)", theme.ACCENT if depth % 2 else theme.TEXT)
        ui.state["speech:height"] = lines.y - content.y


# ----- Preview ----- #
def _scale(app: EditorApp, area: Rect, speech: Speech) -> float:
    """Of the box, which takes at most half of the place."""
    _, _, width, height = app.speech.runtime.panel(app.speech.SCREEN)
    return min(1.0, area.w / (width + 2 * MARGIN), area.h / 2 / (height + MARGIN + _head(app, speech) + MARGIN))


def _head(app: EditorApp, speech: Speech) -> int:
    """Room above the box for the answers, or for the name of who speaks when someone has one."""
    choice, runtime = speech.choice, app.speech.runtime
    speakers = [*speech.speakers]
    if choice is not None:
        speakers += [choice.speaker, *choice.speakers, *(name for answer in choice.answers for name in answer.speakers)]
    if runtime.choosing:
        screen = app.speech.SCREEN
        return round(runtime.panel(screen)[1] - runtime.answer_places(screen)[0].y)
    return runtime.speaker_height if any(speakers) else 0


def _preview_height(app: EditorApp, area: Rect, speech: Speech) -> int:
    box = app.speech.runtime.panel(app.speech.SCREEN)[3] + 2 * MARGIN + _head(app, speech)
    return round(box * _scale(app, area, speech)) + theme.ROW + theme.GAP


def _preview(app: EditorApp, rect: Rect, speech: Speech, scale: float) -> None:
    """The box of the game, saying the text being typed or the whole dialog."""
    ui, editor, gfx = app.ui, app.speech, app.ui.gfx
    runtime = editor.runtime
    head, rect = cut_top(rect, theme.ROW)
    button, head = cut_right(head, 110)
    if ui.button("speech:play", button, "Arreter" if editor.playing else "Lire", icon="■" if editor.playing else "▶",
                 enabled=bool(speech.paragraphs or speech.choice), tooltip="Le dialogue entier, au rythme du jeu"):
        editor.stop() if editor.playing else editor.play()
    ui.label(head, "Dans le jeu", color=theme.DIM)
    x, y, width, height = runtime.panel(editor.SCREEN)
    if not editor.playing:
        text, speaker = _shown(speech, editor.paragraph)
        id, options = text_id(editor, editor.paragraph), []
        if editor.paragraph[0] == "question":
            options = [_typed(app, f"speech:answer:{i}", answer.text) for i, answer in enumerate(speech.choice.answers)]
        runtime.show([line.strip() for line in _typed(app, id, text).split("\n")],
                     _typed(app, f"{id}:speaker", speaker).strip(), options, min(editor.shown_answer, len(options) - 1))
    top = MARGIN + _head(app, speech)
    target = editor.target(gfx, (width + 2 * MARGIN, height + MARGIN + top))
    with gfx.view(target, round(x) - MARGIN, round(y) - top):
        gfx.draw_rect((x - MARGIN - 1, y - top - 1, width + 2 * MARGIN + 2, height + MARGIN + top + 2), theme.IMAGE)
        runtime.render(gfx, editor.SCREEN)
    size = round(target.size[0] * scale), round(target.size[1] * scale)
    place = Rect(rect.x + (rect.w - size[0]) // 2, rect.y + theme.GAP, *size)
    gfx.draw_image(target, place.x, place.y, size=size, smooth=scale < 1)
    ui.tooltip("speech:preview", place, "")
    for i, answer in enumerate(runtime.answer_places(editor.SCREEN) if runtime.choosing else ()):
        box = Rect(place.x + round((answer.x - x + MARGIN) * scale), place.y + round((answer.y - y + top) * scale),
                   round(answer.w * scale), round(answer.h * scale))
        if ui.interact(f"speech:preview:{i}", box)[2] and editor.playing:
            editor.answer(i)


def _shown(speech: Speech, place: Place) -> tuple[str, str]:
    """A text and who says it."""
    part, rank = place
    if part == "question":
        return speech.choice.question, speech.choice.speaker
    texts, speakers = texts_of(speech, part)
    return (texts[rank], speakers[rank]) if rank < len(texts) else ("", "")


# ----- Right panel ----- #
def speech_panel(app: EditorApp, rect: Rect) -> None:
    """What says the dialog opened, and what can be done with it."""
    scrolled(app, rect, lambda lines: _panel_lines(app, lines))


def _panel_lines(app: EditorApp, lines: Lines) -> None:
    ui, editor = app.ui, app.speech
    if editor.file is None:
        ui.label(lines.line(), "Dialogues", color=theme.ACCENT)
        lines.text("Un dialogue est une suite de textes. Un personnage le dit quand une action « Dire … » de son "
                   "comportement le demande.")
        return
    ui.label(lines.line(), editor.name, color=theme.ACCENT)
    whole = editor.name == editor.file
    if not whole:
        lines.text(f"Dans le fichier « {editor.file} ».")
    elif editor.siblings:
        lines.text(f"Son fichier contient aussi {', '.join(f'« {name} »' for name in editor.siblings)}.")
    if editor.uses:
        lines.text("Utilise par :")
        for use in editor.uses:
            lines.text(f"– {use}", theme.TEXT)
    else:
        lines.text("Rien ne dit encore ce dialogue.")
    if editor.speech is not None:
        tied = editor.tied()
        if ui.button("speech:duplicate", lines.line(), "Dupliquer…", enabled=not tied,
                     tooltip="Il continue avec d'autres dialogues du meme fichier." if tied else ""):
            app.ask_duplicate_dialog()
    if whole or editor.speech is not None:
        if ui.button("speech:delete", lines.line(), "Supprimer…" if whole else "Supprimer", enabled=not editor.uses,
                     tooltip=f"Utilise par : {', '.join(editor.uses)}." if editor.uses else ""):
            app.ask_delete_dialog() if whole else editor.remove()
