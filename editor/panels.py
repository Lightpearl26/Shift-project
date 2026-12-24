# -*- coding: utf-8 -*-

"""
editor.panels
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Panels around the map: tools and palette of tiles, backgrounds, settings of the level,
    problems, and the marks of the tools on the map.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from pathlib import PurePath
from typing import TYPE_CHECKING, Callable, Sequence

# import game_libs
from game_libs.assets_cache import AssetsCache
from game_libs.geometry import Rect
from game_libs.spawning import PLAYERS
from game_libs.ui import contains, cut_bottom, cut_left, cut_right, cut_top, dropdown, list_box
from game_libs.ui import number_field, pad, scroll_area, theme

# import editor
from .dialogs import NameDialog, Resize
from .entity_panels import draw_entity_marks, type_list
from .storage import StorageError, check_word
from .tools import MAX_BRUSH, ToolBox
from .validation import quoted
from .viewport import thumbnail

if TYPE_CHECKING:
    from game_libs.level.tilemap import TilesetData
    from game_libs.rendering.gfx import Gfx
    from game_libs.ui import Ui
    from .app import EditorApp

NEW_SIGNAL: str = "Nouveau signal…"
LINE: int = theme.ROW + theme.GAP
TILE: int = 48              # side of a tile in the palette
SOLID_COLOR = (255, 110, 90)
# tool -> (shortcut, icon: a file of assets/Editor or a character, name, how to use it)
TOOL_BUTTONS: dict[str, tuple[str, str, str, str]] = {
    "brush": ("b", "brush.png", "Pinceau", "Peindre la tuile choisie."),
    "rectangle": ("r", "rectangle.png", "Rectangle", "Remplir un rectangle, d'un coin a l'autre."),
    "fill": ("f", "fill.png", "Remplissage", "Remplir toute une zone de tuiles identiques."),
    "eraser": ("e", "⌫", "Gomme", "Effacer des tuiles."),
    "picker": ("i", "⌖", "Pipette", "Reprendre une tuile de la carte. Aussi : clic droit."),
    "select": ("s", "⬚", "Selection", "Choisir des tuiles pour les deplacer, copier ou effacer."),
    "player": ("j", "entity.png", "Joueur", "Choisir ou commence le joueur. Alt : hors de la grille."),
}
TABS: dict[str, str] = {"scenery": "Decor", "backgrounds": "Fonds", "entities": "Entites", "dialogs": "Dialogues",
                         "scenes": "Cinematiques"}
FIRST_ROW: int = 3          # tabs on the first of the two rows
NEW_DIALOG: str = "Nouveau dialogue…"
NEW_SCENE: str = "Nouvelle cinematique…"
SOUNDS: dict[str, str] = {"bgm": "Musique", "bgs": "Ambiance sonore"}
MAX_PREVIEW: int = 2000     # tiles drawn one by one; beyond, a plain rectangle


# ----- Left panel ----- #
def left_panel(app: EditorApp, rect: Rect) -> None:
    """Tabs, then the one chosen."""
    names = list(TABS)
    for tabs in (names[:FIRST_ROW], names[FIRST_ROW:]):
        row, rect = cut_top(rect, theme.ROW)
        rect = cut_top(rect, 4)[1]
        width = (row.w - 4 * (len(tabs) - 1)) // len(tabs)
        for tab in tabs:
            place, row = cut_left(row, width)
            row = cut_left(row, 4)[1]
            if app.ui.button(f"tab:{tab}", place, TABS[tab], selected=app.tab == tab):
                app.open_tab(tab)
    rect = cut_top(rect, theme.GAP - 4)[1]
    if app.tab == "backgrounds":
        backgrounds_panel(app, rect)
    elif app.tab == "entities":
        type_list(app, rect)
    elif app.tab == "dialogs":
        app.draw_speech_list(rect)
    elif app.tab == "scenes":
        app.draw_scene_list(rect)
    else:
        scenery_panel(app, rect)


def scenery_panel(app: EditorApp, rect: Rect) -> None:
    """Tools and palette."""
    ui, box = app.ui, app.tools
    row, rect = cut_top(rect, 38)
    for tool, (char, icon, name, text) in TOOL_BUTTONS.items():
        place, row = cut_left(row, 36)
        row = cut_left(row, 4)[1]
        image = AssetsCache.load_image(f"assets/Editor/{icon}") if icon.endswith(".png") else None
        if ui.button(f"tool:{tool}", cut_top(place, 36)[0], "", icon="" if image else icon, image=image,
                     selected=box.tool == tool, tooltip=f"{name} ({char.upper()}). {text}"):
            box.finish()
            box.tool = tool
    line, rect = cut_top(cut_top(rect, theme.GAP)[1], LINE)
    label, field = cut_left(cut_top(line, theme.ROW)[0], 140)
    ui.label(label, "Taille du pinceau", color=theme.DIM)
    size = number_field(ui, "brush_size", field, box.size, lo=1, hi=MAX_BRUSH, integer=True)
    if size is not None:
        box.size = size
    if app.level is not None:
        tilemap = app.shown_background() or app.level.tilemap
        tile_palette(ui, rect, tilemap.tileset, box)


def tile_palette(ui: Ui, rect: Rect, tileset: TilesetData, box: ToolBox) -> None:
    """Tiles to paint with; the solid ones have a red border."""
    step = TILE + 6
    columns = max(1, (rect.w - 10) // step)
    rows = -(-len(tileset.tiles) // columns)
    if box.tile >= len(tileset.tiles):
        box.tile = 0
    with scroll_area(ui, "palette", rect, rows * step) as content:
        for i, tile in enumerate(tileset.tiles):
            place = Rect(content.x + i % columns * step, content.y + i // columns * step, TILE, TILE)
            if place.bottom < rect.y or place.y > rect.bottom:
                continue
            hovered, _, clicked = ui.interact(f"tile:{i}", place)
            ui.gfx.draw_rect(tuple(place), (0, 0, 0))
            ui.gfx.draw_image(thumbnail(tile), place.x, place.y, size=(TILE, TILE))
            chosen = i == box.tile and box.tool != "eraser"
            if chosen or hovered or tile.hitbox:
                color = theme.ACCENT if chosen else theme.TEXT if hovered else SOLID_COLOR
                ui.gfx.draw_rect(tuple(place), color, thickness=3 if chosen else 2)
            ui.tooltip(f"tile:{i}", place, "Solide : on ne la traverse pas." if tile.hitbox
                       else "Decor : on passe devant.")
            if clicked:
                box.finish()
                box.tile = i
                if box.tool not in ("brush", "rectangle", "fill"):
                    box.tool = "brush"


def backgrounds_panel(app: EditorApp, rect: Rect) -> None:
    """Backgrounds behind the map, the closest first."""
    ui, model = app.ui, app.model
    for id, text, action, tip in (
            ("add_image", "Ajouter une image…", app.ask_background_image,
             "Choisir une image de l'ordinateur : elle est copiee dans le projet."),
            ("reuse_image", "Reprendre une image du projet", app.ask_project_image,
             "Choisir une image deja copiee dans le projet."),
            ("add_map", "Ajouter une carte", app.ask_background_map,
             "Choisir une autre carte, dessinee derriere celle-ci.")):
        line, rect = cut_top(rect, LINE)
        if ui.button(id, cut_top(line, theme.ROW)[0], text, tooltip=tip):
            action()
    layers = model.map.data["parallax"]
    line, rect = cut_top(rect, LINE)
    ui.label(line, "Du plus proche au plus lointain :" if layers else "Aucun fond.", color=theme.DIM)
    action = None
    with scroll_area(ui, "backgrounds", rect, len(layers) * (2 * LINE + theme.GAP)) as content:
        for i, layer in enumerate(layers):
            item, content = cut_top(content, 2 * LINE + theme.GAP)
            title, buttons = cut_top(pad(item, 2), theme.ROW)
            is_map = layer.get("type") == "tilemap"
            name = str(layer.get("name")) if is_map else PurePath(str(layer.get("path"))).name
            ui.label(title, f"{i + 1}. {'Carte' if is_map else 'Image'} : {name}")
            buttons = cut_top(buttons, theme.ROW)[0]
            for id, icon, enabled, tip, do in (
                    ("background_up", "▲", i > 0, "Rapprocher",
                     lambda i=i: model.move_background(i, i - 1)),
                    ("background_down", "▼", i < len(layers) - 1, "Eloigner",
                     lambda i=i: model.move_background(i, i + 1)),
                    ("remove_background", "✕", True, "Retirer ce fond",
                     lambda i=i: model.remove_background(i))):
                place, buttons = cut_left(buttons, 34)
                buttons = cut_left(buttons, 4)[1]
                if ui.button(f"{id}:{i}", place, "", icon=icon, enabled=enabled, tooltip=tip):
                    action = do
            if is_map and ui.button(f"edit_background:{i}", cut_left(buttons, 90)[0], "Modifier",
                                    enabled=("tilemap", name) in model.documents,
                                    selected=model.active_map == name,
                                    tooltip="Dessiner sur cette carte de fond"):
                action = lambda name=name: app.edit_background(name)
    if action is not None:          # once the list is drawn: it changes it
        action()


def background_banner(app: EditorApp, rect: Rect) -> Rect:
    """Says that a background is being painted rather than the level; returns what is left."""
    ui, name = app.ui, app.model.active_map
    if name == app.model.map.name:
        return rect
    banner, rect = cut_top(rect, 44)
    ui.panel(banner)
    button, text = cut_right(pad(banner, 7), 170)
    others = app.users.get(name)
    ui.label(text, f"Vous modifiez le fond « {name} »"
             + (f", qui sert aussi a {quoted(others)}" if others else ""),
             color=theme.WARNING if others else theme.ACCENT)
    if ui.button("back_to_level", button, "Revenir au niveau"):
        app.edit_map(app.model.map.name)
    return rect


# ----- Right panel ----- #
def level_panel(app: EditorApp, rect: Rect) -> None:
    """Settings of the level."""
    ui, model = app.ui, app.model

    def line(height: int = LINE) -> Rect:
        nonlocal rect
        place, rect = cut_top(rect, height)
        return cut_top(place, theme.ROW)[0]

    ui.label(line(), "Reglages du niveau", color=theme.ACCENT)
    painted = model.painted
    ui.label(line(theme.ROW), f"Carte : {painted.name}")
    if app.shared:
        if ui.button("detach", line(), "Faire une copie de la carte",
                     tooltip=f"Cette carte sert aussi a : {', '.join(app.shared)}."):
            app.ask_detach()
    width, height = painted.data["size"]
    button, text = cut_right(line(), 90)
    ui.label(text, f"Taille : {width} x {height} tuiles")
    if ui.button("resize", button, "Changer…", tooltip="Ajouter ou retirer des tuiles d'un cote"):
        app.dialog = Resize()

    ui.label(line(theme.ROW), "Jeu de tuiles", color=theme.DIM)
    tilesets = app.tilesets
    current = tilesets.index(painted.data["tileset"]) if painted.data["tileset"] in tilesets else -1
    chosen = dropdown(ui, "tileset", line(), tilesets, current)
    if chosen is not None and chosen != current:
        app.ask_tileset(tilesets[chosen])

    for category, label in SOUNDS.items():
        ui.label(line(theme.ROW), label, color=theme.DIM)
        name = sound_picker(app, line(), category, str(model.map.data.get(category) or ""))
        if name is not None:
            model.set_map_field(category, name)

    ui.label(line(theme.ROW), "Cinematique de debut", color=theme.DIM)
    start_scene_picker(app, line())
    place = app.scene.place_text(str(model.level.data.get("cinematic") or ""))
    if place:
        ui.paragraph(cut_top(line(theme.ROW * 2), theme.ROW * 2)[0], place, color=theme.DIM)

    ui.label(line(theme.ROW), "Cadrage de depart", color=theme.DIM)
    if ui.button("use_view", line(), "Utiliser la vue actuelle",
                 tooltip="Le niveau commencera centre sur ce que montre la vue. Le jeu suit ensuite "
                         "le joueur et ne sort jamais de la carte."):
        model.set_camera(*app.viewport.center)
        app.notify("Cadrage de depart enregistre dans le niveau.")


def name_picker(ui: Ui, id: str, rect: Rect, names: Sequence[str], current: str,
                none: str | None = None, places: dict[str, str] | None = None) -> str | None:
    """
    List of names of files; returns the new one. current may be empty, or a file that is gone.
    none: how to say "no file", when it can be chosen. places: level said after some names.
    """
    names = ([""] if none else []) + list(names)
    labels = [f"{name} ({places[name]})" if places and name in places else name or none for name in names]
    if current and current not in names:
        names.append(current)
        labels.append(f"{current} (introuvable)")
    now = names.index(current) if current in names else -1
    chosen = dropdown(ui, id, rect, labels, now)
    if now < 0:
        ui.label(pad(rect, 8), "A choisir", color=theme.DIM)
    return names[chosen] if chosen is not None and chosen != now else None


def dialog_picker(app: EditorApp, rect: Rect, id: str, current: str,
                  then: Callable[[str], object]) -> str | None:
    """
    List of the dialogs; returns the new one. A dialog created from here is given to then(name)
    later.
    """
    return _file_picker(app, rect, id, current, app.dialogs, NEW_DIALOG, lambda: app.ask_new_dialog(then),
                        app.open_speech, "Voir et changer ce qu'il dit")


def _file_picker(app: EditorApp, rect: Rect, id: str, current: str, names: list[str], new: str,
                 create: Callable[[], object], show: Callable[[str], object], tip: str,
                 none: str | None = None, places: dict[str, str] | None = None) -> str | None:
    """List of files, with a line creating one and a button opening the one chosen; see name_picker()."""
    ui = app.ui
    button, place = cut_right(rect, theme.ROW)
    chosen = name_picker(ui, id, cut_right(place, 4)[1], [*names, new], current, none, places)
    if ui.button(f"{id}:open", button, "", icon="✎", enabled=current in names, tooltip=tip):
        show(current)
    if chosen == new:
        create()
        return None
    return chosen


def cinematic_picker(app: EditorApp, rect: Rect, id: str, current: str,
                     then: Callable[[str], object]) -> str | None:
    """List of the scenes, as dialog_picker()."""
    return _file_picker(app, rect, id, current, app.cinematics, NEW_SCENE, lambda: app.ask_new_scene(then),
                        app.open_scene, "Voir et changer cette scene", places=app.scene.elsewhere)


def signal_picker(app: EditorApp, rect: Rect, id: str, current: str, then: Callable[[str], object]) -> str | None:
    """List of the signals of the level; returns the new one. A name typed is given to then(name) later."""
    names = app.model.signals()
    if current and current not in names:
        names.append(current)
    now = names.index(current) if current else -1
    picked = dropdown(app.ui, id, rect, [*names, NEW_SIGNAL], now)
    if picked == len(names):
        def create(name: str) -> None:
            reason = check_word(name) if name.strip() else "Donnez-lui un nom."
            if reason:
                raise StorageError(reason)
            then(name)
        app.dialog = NameDialog("Nouveau signal", "", create, "Les entites qui attendent ce nom l'entendront toutes.")
        return None
    return names[picked] if picked is not None and picked != now else None


def type_picker(app: EditorApp, rect: Rect, id: str, current: str) -> str | None:
    """List of the types that a script may make; returns the new one."""
    names = [name for name in app.types if name not in PLAYERS]
    labels = [app.type_label(name) for name in names]
    if current and current not in names:
        names.append(current)
        labels.append(f"{current} (introuvable)" if current not in app.types else app.type_label(current))
    now = names.index(current) if current else -1
    picked = dropdown(app.ui, id, rect, labels, now)
    return names[picked] if picked is not None and picked != now else None


def start_scene_picker(app: EditorApp, rect: Rect) -> None:
    """The scene played when the level starts: those of the level, then of the others."""
    model, others = app.model, app.scene.elsewhere
    here = [name for name, level in app.scene.rows if level == model.level.name]
    name = _file_picker(app, rect, "start_scene", str(model.level.data.get("cinematic") or ""), [*here, *others],
                        NEW_SCENE, lambda: app.ask_new_scene(model.set_start_cinematic), app.open_scene,
                        "Voir et changer cette scene", none="Aucune", places=others)
    if name is not None:
        model.set_start_cinematic(name or None)


def sound_picker(app: EditorApp, rect: Rect, category: str, current: str,
                 id: str | None = None) -> str | None:
    """
    List of the sounds of a category, with a listen and an import button; returns the new name.
    id: of a list where a sound must be chosen.
    """
    ui = app.ui
    listen_id, import_id = (f"{id}:listen", f"{id}:import") if id else (f"listen:{category}", f"import:{category}")
    choice, rest = cut_left(rect, rect.w - 76)
    listen, add = cut_left(cut_left(rest, 4)[1], 34)
    result = name_picker(ui, id or f"sound:{category}", choice, app.sounds[category], current,
                         none=None if id else "Aucun")
    playing = app.listening == (category, current)
    if ui.button(listen_id, listen, "", icon="■" if playing else "▶", enabled=bool(current),
                 tooltip="Arreter" if playing else "Ecouter"):
        app.stop_listening() if playing else app.listen(category, current)
    if ui.button(import_id, cut_left(cut_left(add, 4)[1], 34)[0], "", icon="+",
                 tooltip="Importer un son de l'ordinateur"):
        result = app.ask_sound(category)
    return result


# ----- Bottom bar ----- #
def problems_bar(app: EditorApp, rect: Rect, above: Rect) -> Rect:
    """
    How many problems the level has, and their list at the bottom of above when it is open;
    returns what is left of above.
    """
    ui, problems = app.ui, app.problems
    if not problems:
        app.show_problems = False
        ui.label(pad(rect, 4), "Aucun probleme.", color=theme.DIM)
        return above
    blocking = sum(problem.blocking for problem in problems)
    text = f"{len(problems)} probleme{'s' if len(problems) > 1 else ''} : {problems[0].message}"
    hovered, _, clicked = ui.interact("problems", rect)
    if hovered:
        ui.gfx.draw_rect(tuple(pad(rect, 1)), theme.HOVERED)
    ui.tooltip("problems", rect, "Voir tous les problemes")
    ui.label(pad(rect, 4), text, color=theme.ERROR if blocking else theme.WARNING)
    if clicked:
        app.show_problems = not app.show_problems
    if not app.show_problems:
        return above
    area, above = cut_bottom(above, min(8, len(problems)) * theme.ROW + 2)
    ui.panel(area)
    rows = [f"{'Empeche de jouer' if p.blocking else 'A verifier'} : {p.message}" for p in problems]
    index = list_box(ui, "problem", pad(area, 1), rows, None)
    if index is not None:
        app.show_problem(problems[index])
    return above


# ----- Marks on the map ----- #
def draw_marks(app: EditorApp, gfx: Gfx) -> None:
    """What the tools are about to do, in level coordinates."""
    box, view = app.tools, app.viewport
    if box.tool == "entity":
        draw_entity_marks(app, gfx)
        return
    ts, line = view.tile_size, 2 / view.zoom
    tiles = (app.shown_background() or app.level.tilemap).tileset.tiles
    if len(box.preview) > MAX_PREVIEW:
        xs, ys = [x for x, _ in box.preview], [y for _, y in box.preview]
        gfx.draw_rect((min(xs) * ts, min(ys) * ts, (max(xs) - min(xs) + 1) * ts,
                       (max(ys) - min(ys) + 1) * ts), (*theme.ACCENT, 90))
    else:
        for (x, y), tile in box.preview.items():
            gfx.draw_rect((x * ts, y * ts, ts, ts), (0, 0, 0))
            if 0 <= tile < len(tiles):
                gfx.draw_image(thumbnail(tiles[tile]), x * ts, y * ts, size=(ts, ts), alpha=0.8)
    if box.selection:
        (x0, y0), (x1, y1) = box.selection
        area = (x0 * ts, y0 * ts, (x1 - x0 + 1) * ts, (y1 - y0 + 1) * ts)
        gfx.draw_rect(area, (*theme.ACCENT, 40))
        gfx.draw_rect(area, theme.ACCENT, thickness=line)
    if box.player is not None:
        width, height = app.model.player_size()
        x, y = box.player
        gfx.draw_rect((x - width / 2, y - height / 2, width, height), (*theme.ACCENT, 120))
    elif contains(view.rect, app.ui.frame.mouse) and not app.ui.wants_mouse:
        cell = view.cell_at(app.ui.frame.mouse)
        cells = box.brush_cells(cell) if box.tool in ("brush", "eraser") else [cell]
        side = round(len(cells) ** 0.5) * ts
        gfx.draw_rect((cells[0][0] * ts, cells[0][1] * ts, side, side), theme.TEXT, thickness=line)


def panel_area(rect: Rect) -> Rect:
    """Inside of a panel."""
    return pad(rect, theme.GAP)
