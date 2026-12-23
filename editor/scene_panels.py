# -*- coding: utf-8 -*-

"""
editor.scene_panels
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Tab of the scenes: list, banner above the map, settings.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from typing import TYPE_CHECKING

# import game_libs
from game_libs.geometry import Rect
from game_libs.ui import checkbox, cut_top, list_box, pad, theme

# import editor
from .entity_settings import Lines, scrolled
from .scene_passages import passage_lines
from .scene_settings import TrackPanel, tiles_lines

if TYPE_CHECKING:
    from .app import EditorApp

BANNER: int = 58


# ----- Left panel ----- #
def scene_list(app: EditorApp, rect: Rect) -> None:
    """Every scene of the project, those of the level first."""
    ui, scene = app.ui, app.scene
    line, rect = cut_top(rect, theme.ROW + theme.GAP)
    if ui.button("new_scene", cut_top(line, theme.ROW)[0], "Nouvelle cinematique…", icon="+",
                 tooltip="Une scene de ce niveau"):
        app.ask_new_scene()
    here = app.model.level.name
    rows = [name if level == here else f"{name}  ({level or 'illisible'})" for name, level in scene.rows]
    names = [name for name, _ in scene.rows]
    chosen = list_box(ui, "scenes", rect, rows, names.index(scene.name) if scene.name in names else None)
    if chosen is not None and names[chosen] != scene.name:
        app.open_scene(names[chosen])


# ----- Centre ----- #
def scene_banner(app: EditorApp, rect: Rect) -> Rect:
    """Says that the scene is being changed rather than the level; returns what is left."""
    banner, rect = cut_top(rect, BANNER)
    app.ui.panel(banner)
    first, second = cut_top(pad(banner, 5), (BANNER - 10) // 2)
    app.ui.label(first, f"« {app.scene.name} » : vous modifiez la cinematique, pas le niveau.", color=theme.ACCENT)
    app.ui.label(second, "Les comportements ne jouent pas : F5 montre la vraie partie."
                 if app.scene.playing else "Les personnages sans piste sont montres a leur place de depart.",
                 color=theme.DIM)
    app.ui.tooltip("scene:banner", banner, "En jeu, un personnage sans piste continue de suivre son comportement "
                                           "pendant la scene.")
    return rect


def scene_message(app: EditorApp, rect: Rect) -> None:
    """Instead of the map, when no scene can be shown."""
    scene = app.scene
    app.ui.panel(rect)
    if scene.problem is not None:
        app.ui.paragraph(pad(rect, 24), scene.problem, color=theme.ERROR)
    else:
        app.ui.label(rect, "Choisissez une cinematique dans la liste, ou creez-en une.", color=theme.DIM,
                     align="center")


# ----- Right panel ----- #
def scene_panel(app: EditorApp, rect: Rect) -> None:
    """Settings of what is chosen in the scene, or of the scene."""
    scene = app.scene
    if not scene.ready or scene.level is None or scene.frame is None:
        draw = _scene_lines
    elif len(scene.chosen) > 1:
        draw = _keys_lines
    elif scene.track is not None:
        draw = _track_lines
    elif scene.tool.person is not None:
        draw = _person_lines
    elif scene.tool.cells is not None:
        draw = tiles_lines
    else:
        draw = _scene_lines
    scrolled(app, rect, lambda lines: draw(app, lines))


def _track_lines(app: EditorApp, lines: Lines) -> None:
    TrackPanel(app, lines, app.scene.track).draw()


def _keys_lines(app: EditorApp, lines: Lines) -> None:
    app.ui.label(lines.line(), f"{len(app.scene.chosen)} points cles", color=theme.ACCENT)
    lines.text("Glissez-les ensemble sur la ligne de temps, ou choisissez-en un seul pour le regler.")
    if app.ui.button("track:keys:remove", lines.line(), "Supprimer ces points cles", tooltip="Suppr"):
        app.scene.remove_keys()


def _person_lines(app: EditorApp, lines: Lines) -> None:
    scene = app.scene
    app.ui.label(lines.line(), scene.who(scene.tool.person), color=theme.ACCENT)
    lines.text("La scene ne le controle pas : il suivra son comportement. Deplacez-le sur la carte, ou ajoutez sa "
               "piste, pour decider de ce qu'il fait.")
    if app.ui.button("track:start", lines.line(), "Ajouter sa piste", icon="+"):
        scene.add_entity_track(scene.tool.person)


def _scene_lines(app: EditorApp, lines: Lines) -> None:
    ui, scene = app.ui, app.scene
    if scene.name is None:
        ui.label(lines.line(), "Cinematiques", color=theme.ACCENT)
        lines.text("Une cinematique est une scene du niveau : les personnages, la camera, le decor, les dialogues et "
                   "les sons y suivent une ligne de temps.")
        lines.text("Elle se lance au debut du niveau, ou par l'action « Lancer la cinematique » d'un comportement.")
        return
    ui.label(lines.line(), scene.name, color=theme.ACCENT)
    if scene.ready:
        replay = checkbox(ui, "scene:replay", lines.line(), "Se rejoue a chaque fois", scene.whole.get("replay") is True)
        if replay is not None:
            scene.edit_scene("Changer une cinematique", lambda data: data.update(replay=replay))
        lines.text("Cochee : elle se joue chaque fois qu'on la lance. Sinon, une seule fois par partie.")
        if scene.level is not None:
            passage_lines(app, lines)
    if scene.uses:
        lines.text("Lancee par :")
        for use in scene.uses:
            lines.text(f"  {use}", theme.TEXT)
    else:
        lines.text("Rien ne la lance encore.")
    if ui.button("scene:delete", lines.line(), "Supprimer la cinematique…", enabled=not scene.uses,
                 tooltip=f"Lancee par : {', '.join(scene.uses)}." if scene.uses else ""):
        app.ask_delete_scene()
