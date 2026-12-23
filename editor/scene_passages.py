# -*- coding: utf-8 -*-

"""
editor.scene_passages
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    The passages of a scene on the screen: their tabs, what comes after each of them, and where the
    answers of a dialog lead. A scene with only one passage only shows what comes after it.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING

# import game_libs
from game_libs.geometry import Rect
from game_libs.ui import cut_left, cut_right, cut_top, dropdown, text_field, theme

# import editor
from . import scene_edits as edits
from .entity_settings import Lines

if TYPE_CHECKING:
    from .app import EditorApp
    from .scene_settings import TrackPanel

TAB: tuple[int, int] = (60, 240)            # width of a tab, at least and at most
WAYS: int = 420                             # width of the list of the ways
WHEEL: int = 60                             # pixels per notch
GOES_ON: str = "La scene continue"
NEW_PASSAGE: str = "Nouveau passage"
END: str = "Rendre la main"


# ----- Timeline ----- #
def tabs_height(app: EditorApp) -> int:
    """Room the tabs take above the timeline."""
    return theme.ROW + theme.GAP if len(app.scene.whole["passages"]) > 1 else 0


def passage_tabs(app: EditorApp, rect: Rect) -> Rect:
    """A tab by passage, and the way to the one shown; returns what is left."""
    height = tabs_height(app)
    if not height:
        return rect
    ui, scene = app.ui, app.scene
    row, rest = cut_top(rect, height)
    ui.panel(row)
    row = Rect(row.x + 2, row.y + theme.GAP // 2, row.w - 4, theme.ROW)
    if len(scene.ways) > 1:
        place, row = cut_right(row, WAYS)
        row = cut_right(row, theme.GAP)[1]
        names = [f"Vu apres : {' → '.join(name for name, _ in way)}" for way in scene.ways]
        chosen = dropdown(ui, "passage:way", place, names, scene.way)
        ui.tooltip("passage:way", place, "On arrive ici de plusieurs facons : les places de depart ne sont pas les "
                                         "memes. La scene n'en est pas changee.")
        if chosen is not None:
            scene.choose_way(chosen)
    chosen = _tabs(app, row)
    if chosen is not None:
        scene.show_passage(chosen)
    return rest


def _tabs(app: EditorApp, row: Rect) -> str | None:
    """The tabs, which scroll with the wheel; returns the one clicked."""
    ui, scene, result = app.ui, app.scene, None
    names = [edits.name_of(passage) for passage in scene.whole["passages"]]
    texts = [f"! {name}" if name in scene.lost else name for name in names]
    widths = [min(max(round(theme.text_font().measure(text)[0]) + 24, TAB[0]), TAB[1]) for text in texts]
    starts = [sum(widths[:i]) + 4 * i for i in range(len(names))]
    offset = ui.state.get("passages:scroll", 0)
    if ui.state.get("passages:shown") != (scene.name, scene.shown):         # another one: it has to be seen
        ui.state["passages:shown"] = scene.name, scene.shown
        rank = names.index(scene.shown)
        offset = max(min(offset, starts[rank]), starts[rank] + widths[rank] - row.w)
    if ui.interact("passages", row)[0] and ui.frame.scroll:
        offset -= round(ui.frame.scroll * WHEEL)
    offset = ui.state["passages:scroll"] = max(0, min(offset, starts[-1] + widths[-1] - row.w))
    with ui.clip("passages", row):
        ui.gfx.draw_rect(tuple(row), theme.PANEL)
        for name, text, start, width in zip(names, texts, starts, widths):
            tab = Rect(row.x + start - offset, row.y, width, row.h)
            if ui.button(f"passage:{name}", tab, text, selected=name == scene.shown,
                         tooltip="Aucune reponse n'y mene" if name in scene.lost else ""):
                result = name
    return result


# ----- Settings of a passage ----- #
def passage_lines(app: EditorApp, lines: Lines) -> None:
    """Name of the passage shown and what comes after it; a scene with only one has no use for its name."""
    ui, scene, passage = app.ui, app.scene, app.scene.data
    first, several, name, asked = passage is scene.whole["passages"][0], tabs_height(app) > 0, None, False
    if several:
        ui.label(lines.line(), "Passage affiche", color=theme.ACCENT)
        label, field = cut_left(lines.line(), 60)
        ui.label(label, "Nom", color=theme.DIM)
        name = text_field(ui, "passage:name", field, scene.shown)
    ui.label(lines.line(gap=0), "A la fin", color=theme.DIM)
    target = _next(app, lines.line(), passage)
    place = scene.place_text(str((passage.get("next") or {}).get("cinematic")))
    if place:
        lines.text(place)
    if several:
        asked = ui.button("passage:remove", lines.line(), "Supprimer ce passage…", enabled=not first,
                          tooltip="La scene commence par ce passage." if first else "")
    if name is not None and name.strip() != scene.shown:
        scene.rename_passage(name.strip())
    elif target is not None:
        scene.edit("Changer la suite d'un passage", lambda data: edits.set_next(data, target or None))
    elif asked:
        app.ask_remove_passage()


def _next(app: EditorApp, rect: Rect, passage: dict) -> tuple[str, str] | tuple[()] | None:
    """The list of what can come after a passage; returns the new one, () for the end of the scene."""
    scene = app.scene
    current = next(iter(passage["next"].items())) if passage.get("next") else ()
    found: list[tuple[str, tuple | None]] = [(END, ())]
    others = [name for name in map(edits.name_of, scene.whole["passages"]) if name != scene.shown]
    scenes, here = [name for name in app.model.scenes_here() if name != scene.name], app.model.level.name
    levels = app.levels if here in app.levels else [*app.levels, here]
    for title, kind, names in (("Passages", "passage", others), ("Cinematiques", "cinematic", scenes),
                               ("Cinematiques d'autres niveaux", "cinematic", scene.elsewhere),
                               ("Aller au niveau", "level", levels)):
        if names:
            found += [(title, None), *((f"{name} ({names[name]})" if names is scene.elsewhere else name, (kind, name))
                                       for name in names)]
    if current not in [target for _, target in found]:
        gone = current not in (("passage", scene.shown), ("cinematic", scene.name))
        found.append((f"{current[1]} (introuvable)" if gone else current[1], current))
    chosen = dropdown(app.ui, "passage:next", rect, [text for text, _ in found],
                      [target for _, target in found].index(current),
                      titles=[i for i, (_, target) in enumerate(found) if target is None])
    return None if chosen is None or found[chosen][1] == current else found[chosen][1]


# ----- Answers ----- #
def answers_lines(panel: TrackPanel) -> None:
    """Where each answer of the dialog said at the cursor leads."""
    app, ui, scene, lines = panel.app, panel.ui, panel.scene, panel.lines
    answers, linked = app.speech.answers_to(panel.key["dialog"]), panel.key.get("answers") or {}
    passages = [edits.name_of(passage) for passage in scene.whole["passages"]]
    if answers:
        lines.text("Ce que fait la scene apres chaque reponse :")
    for i, answer in enumerate(answers):
        ui.label(lines.line(gap=0), f"« {answer} »")
        target = linked.get(answer)
        chosen = dropdown(ui, f"answer:{i}:to", lines.line(), [GOES_ON, *passages, NEW_PASSAGE],
                          passages.index(target) + 1 if target in passages else 0)
        if chosen == len(passages) + 1:
            panel.action = lambda answer=answer: scene.new_passage(panel.track, panel.t, answer)
        elif chosen is not None:
            panel.link(answer, None if chosen == 0 else passages[chosen - 1])
    for i, answer in enumerate(answer for answer in linked if answer not in answers):
        button, place = cut_right(lines.line(), theme.ROW)
        ui.label(place, f"« {answer} » n'est plus une reponse", color=theme.WARNING)
        if ui.button(f"answer:lost:{i}", button, "", icon="×", tooltip="Oublier cette reponse"):
            panel.link(answer, None)
