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

if TYPE_CHECKING:
    from .app import EditorApp

BANNER: int = 58


# ----- Left panel ----- #
def scene_list(app: EditorApp, rect: Rect) -> None:
    """Every scene of the project, those of the level first."""
    ui, scene = app.ui, app.scene
    line, rect = cut_top(rect, theme.ROW + theme.GAP)
    if ui.button("new_scene", cut_top(line, theme.ROW)[0], "Nouvelle cinématique…", icon="+",
                 tooltip="Une scène de ce niveau"):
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
    app.ui.label(first, f"« {app.scene.name} » : vous modifiez la cinématique, pas le niveau.", color=theme.ACCENT)
    app.ui.label(second, "Les personnages sans piste sont montrés à leur place de départ.", color=theme.DIM)
    app.ui.tooltip("scene:banner", banner, "En jeu, un personnage sans piste continue de suivre son comportement "
                                           "pendant la scène.")
    return rect


def scene_message(app: EditorApp, rect: Rect) -> None:
    """Instead of the map, when no scene can be shown."""
    scene = app.scene
    app.ui.panel(rect)
    if scene.problem is not None:
        app.ui.paragraph(pad(rect, 24), scene.problem, color=theme.ERROR)
    else:
        app.ui.label(rect, "Choisissez une cinématique dans la liste, ou créez-en une.", color=theme.DIM,
                     align="center")


# ----- Right panel ----- #
def scene_panel(app: EditorApp, rect: Rect) -> None:
    """Settings of the scene."""
    scrolled(app, rect, lambda lines: _scene_lines(app, lines))


def _scene_lines(app: EditorApp, lines: Lines) -> None:
    ui, scene = app.ui, app.scene
    if scene.name is None:
        ui.label(lines.line(), "Cinématiques", color=theme.ACCENT)
        lines.text("Une cinématique est une scène du niveau : les personnages, la caméra, le décor, les dialogues et "
                   "les sons y suivent une ligne de temps.")
        lines.text("Elle se lance au début du niveau, ou par l'action « Lancer la cinématique » d'un comportement.")
        return
    ui.label(lines.line(), scene.name, color=theme.ACCENT)
    if scene.ready:
        replay = checkbox(ui, "scene:replay", lines.line(), "Se rejoue à chaque fois", scene.data.get("replay") is True)
        if replay is not None:
            scene.edit("Changer une cinématique", lambda data: data.update(replay=replay))
        lines.text("Cochée : elle se joue chaque fois qu'on la lance. Sinon, une seule fois par partie.")
    if scene.uses:
        lines.text("Lancée par :")
        for use in scene.uses:
            lines.text(f"  {use}", theme.TEXT)
    else:
        lines.text("Rien ne la lance encore.")
    if ui.button("scene:delete", lines.line(), "Supprimer…", enabled=not scene.uses,
                 tooltip=f"Lancée par : {', '.join(scene.uses)}." if scene.uses else ""):
        app.ask_delete_scene()
