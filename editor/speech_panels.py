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
from game_libs.dialog.runtime import MAX_LINES
from game_libs.geometry import Rect
from game_libs.ui import cut_bottom, cut_left, cut_right, cut_top, list_box, pad, scroll_area
from game_libs.ui import text_area, text_field, text_height, theme

# import editor
from .block_panels import text_view
from .entity_settings import Lines, scrolled
from .panels import name_picker
from .speech import Speech, outline

if TYPE_CHECKING:
    from .app import EditorApp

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
        ui.label(area, "Choisissez un dialogue dans la liste, ou créez-en un.", color=theme.DIM, align="center")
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
        preview, area = cut_bottom(area, _preview_height(app, area.w, speech))
        _paragraphs(app, cut_bottom(area, theme.GAP)[1], speech)
        _preview(app, preview, speech)


def _paragraphs(app: EditorApp, rect: Rect, speech: Speech) -> None:
    ui, editor = app.ui, app.speech
    action: Callable[[], None] | None = None
    with scroll_area(ui, "speech", rect, ui.state.get("speech:height", rect.h)) as content:
        lines = Lines(app, content)
        for i, text in enumerate(speech.paragraphs):
            id = f"speech:{editor.file}:{editor.name}:{i}"
            head = lines.line(gap=2)
            for key, icon, tip, enabled, do in (
                    ("remove", "×", "Supprimer ce texte", True, lambda i=i: editor.remove_paragraph(i)),
                    ("down", "↓", "Descendre", i < len(speech.paragraphs) - 1,
                     lambda i=i: editor.move_paragraph(i, 1)),
                    ("up", "↑", "Monter", i > 0, lambda i=i: editor.move_paragraph(i, -1))):
                button, head = cut_right(head, theme.ROW)
                head = cut_right(head, 4)[1]
                if ui.button(f"{id}:{key}", button, "", icon=icon, tooltip=tip, enabled=enabled):
                    action = do
            ui.label(head, f"Texte {i + 1}", color=theme.TEXT if i == editor.paragraph else theme.DIM)
            label, field = cut_left(lines.line(gap=4), 90)
            ui.label(label, "Qui parle", color=theme.DIM)
            speaker = text_field(ui, f"{id}:speaker", cut_left(field, 260)[0], speech.speakers[i],
                                 placeholder="personne")
            if ui.focus == f"{id}:speaker":
                editor.paragraph = i
            if speaker is not None and speaker.strip() != speech.speakers[i]:
                action = lambda i=i, speaker=speaker: editor.set_speaker(i, speaker)
            if editor.typing == i and ui.listening:
                ui.focus_next, editor.typing = True, None
            typed = _typed(app, id, text)
            place = lines.line(max(2 * theme.ROW, text_height(typed, content.w)))
            new = text_area(ui, id, place, text)
            if ui.focus == id:
                editor.paragraph = i
            if new is not None:
                action = lambda i=i, new=new: editor.set_paragraph(i, new)
            if editor.overflows(typed):
                place = lines.line()
                ui.label(place, f"Ce texte dépasse : {MAX_LINES} lignes au plus.", color=theme.WARNING)
                ui.tooltip(f"{id}:overflow", place, "Coupez-le en deux textes : la boîte du jeu ne montre que "
                                                    "ses premières lignes.")
        if ui.button("speech:add", cut_left(lines.line(), 200)[0], "Ajouter un texte", icon="+"):
            action = editor.add_paragraph
        label, field = cut_left(lines.line(), 60)
        ui.label(label, "Puis", color=theme.DIM)
        names = [*(name for name in app.dialogs if name != editor.name),
                 *(name for name in editor.siblings if name not in app.dialogs)]
        following = name_picker(ui, "speech:goto", cut_left(field, 260)[0], names, speech.goto or "", none=END)
        if following is not None:
            action = lambda: editor.set_goto(following or None)
        if editor.endless:
            lines.text("Ces dialogues se suivent en boucle : ils ne s'arrêteront jamais.", theme.WARNING)
        ui.state["speech:height"] = lines.y - content.y
    if action is not None:                      # once everything is drawn: it changes the texts
        action()


def _typed(app: EditorApp, id: str, text: str) -> str:
    """The text as it is being typed."""
    edit = app.ui.state.get(f"{id}:edit")
    return text if edit is None else edit.text


def _read_only(app: EditorApp, rect: Rect, speech: Speech) -> None:
    ui = app.ui
    choice = any(isinstance(block, ChoiceBlock) for block in speech.blocks)
    with scroll_area(ui, "speech", rect, ui.state.get("speech:height", rect.h)) as content:
        lines = Lines(app, content)
        lines.text("Ce dialogue contient un choix : il se lit ici, mais ne s'y modifie pas encore." if choice else
                   "Des textes suivent un renvoi, et le jeu ne les dit jamais : ce dialogue ne se modifie pas ici.",
                   theme.WARNING)
        for depth, text in outline(speech.blocks):
            lines.area = Rect(content.x + depth * INDENT, content.y, content.w - depth * INDENT, content.h)
            lines.text(text or "(texte vide)", theme.ACCENT if depth % 2 else theme.TEXT)
        ui.state["speech:height"] = lines.y - content.y


# ----- Preview ----- #
def _scale(app: EditorApp, width: float) -> float:
    return min(1.0, width / (app.speech.runtime.panel(app.speech.SCREEN)[2] + 2 * MARGIN))


def _head(app: EditorApp, speech: Speech) -> int:
    """Room above the box for the name of who speaks, in a dialog where someone has one."""
    return app.speech.runtime.speaker_height if any(speech.speakers) else 0


def _preview_height(app: EditorApp, width: float, speech: Speech) -> int:
    box = app.speech.runtime.panel(app.speech.SCREEN)[3] + 2 * MARGIN + _head(app, speech)
    return round(box * _scale(app, width)) + theme.ROW + theme.GAP


def _preview(app: EditorApp, rect: Rect, speech: Speech) -> None:
    """The box of the game, saying the text being typed or the whole dialog."""
    ui, editor, gfx = app.ui, app.speech, app.ui.gfx
    runtime = editor.runtime
    head, rect = cut_top(rect, theme.ROW)
    button, head = cut_right(head, 110)
    if ui.button("speech:play", button, "Arrêter" if editor.playing else "Lire", icon="■" if editor.playing else "▶",
                 enabled=bool(speech.paragraphs), tooltip="Le dialogue entier, au rythme du jeu"):
        editor.stop() if editor.playing else editor.play()
    ui.label(head, "Dans le jeu", color=theme.DIM)
    x, y, width, height = runtime.panel(editor.SCREEN)
    scale = _scale(app, rect.w)
    if not editor.playing:
        text = speech.paragraphs[editor.paragraph] if editor.paragraph < len(speech.paragraphs) else ""
        id = f"speech:{editor.file}:{editor.name}:{editor.paragraph}"
        speaker = speech.speakers[editor.paragraph] if editor.paragraph < len(speech.speakers) else ""
        runtime.show([line.strip() for line in _typed(app, id, text).split("\n")],
                     _typed(app, f"{id}:speaker", speaker).strip())
    top = MARGIN + _head(app, speech)
    target = editor.target(gfx, (width + 2 * MARGIN, height + MARGIN + top))
    with gfx.view(target, round(x) - MARGIN, round(y) - top):
        gfx.draw_rect((x - MARGIN - 1, y - top - 1, width + 2 * MARGIN + 2, height + MARGIN + top + 2), theme.IMAGE)
        runtime.render(gfx, editor.SCREEN)
    size = round(target.size[0] * scale), round(target.size[1] * scale)
    place = Rect(rect.x + (rect.w - size[0]) // 2, rect.y + theme.GAP, *size)
    gfx.draw_image(target, place.x, place.y, size=size, smooth=scale < 1)
    ui.tooltip("speech:preview", place, "")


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
        lines.text("Utilisé par :")
        for use in editor.uses:
            lines.text(f"– {use}", theme.TEXT)
    else:
        lines.text("Rien ne dit encore ce dialogue.")
    if editor.speech is not None:
        tied = editor.tied()
        if ui.button("speech:duplicate", lines.line(), "Dupliquer…", enabled=not tied,
                     tooltip="Il continue avec d'autres dialogues du même fichier." if tied else ""):
            app.ask_duplicate_dialog()
    if whole or editor.speech is not None:
        if ui.button("speech:delete", lines.line(), "Supprimer…" if whole else "Supprimer", enabled=not editor.uses,
                     tooltip=f"Utilisé par : {', '.join(editor.uses)}." if editor.uses else ""):
            app.ask_delete_dialog() if whole else editor.remove()
