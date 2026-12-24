# -*- coding: utf-8 -*-

"""
editor.entity_settings
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Panels of the settings of an entity and of a type of entity.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from math import ceil, isfinite
from typing import TYPE_CHECKING, Callable

# import game_libs
from game_libs.ecs_core.ai.vocabulary import DIRECTIONS
from game_libs.geometry import Rect
from game_libs.ui import checkbox, cut_left, cut_right, dropdown, number_field, scroll_area, text_field
from game_libs.ui.text_area import text_area, text_height
from game_libs.ui import theme

# import editor
from .blocks import title
from .device_settings import link_rows, mechanism_row
from .entity_model import PLAYER
from .entity_panels import sheet_named
from .entity_rules import CAPABILITIES, PROPERTIES, advanced, capabilities, effective
from .panels import cinematic_picker, dialog_picker, name_picker, signal_picker, sound_picker, type_picker
from .scripts import NUMBERS, ScriptError, Setting, needs, points
from .storage import StorageError

if TYPE_CHECKING:
    from .app import EditorApp

LABEL: int = 76                         # width of the names of the fields
SIZES: tuple[int, int] = (4, 960)       # pixels
WEIGHTS: tuple[int, int] = (1, 1000)    # kg
SPEEDS: tuple[int, int] = (0, 1000)     # pixels per second
FAR: int = 100000                       # largest number of a behaviour
WEIGHT_HELP: str = "Plus lourd, il saute moins haut. La vitesse ne change pas."
TYPE_WEIGHT_HELP: str = (WEIGHT_HELP + " Dans les autres niveaux, les entites dont la vitesse a ete reglee "
                         "a part iront plus ou moins vite.")


# ----- Targets ----- #
class _Entity:
    """An entity of the level, as the rows see it."""

    def __init__(self, app: EditorApp, index: int) -> None:
        self.model, self.index, self.key = app.model, index, f"entity:{index}"
        self.base = self.model.type_of(index)
        self.overrides = self.model.entity(index).get("overrides") or {}
        self.type_name = str(self.model.entity(index).get("name"))

    def owns(self, component: str, key: str) -> bool:
        """The entity has its own value rather than the one of its type."""
        return key in (self.overrides.get(component) or {})

    def size(self) -> tuple[float, float]:
        """Width and height."""
        return self.model.hitbox(self.index)[2:]

    def set_size(self, width: float | None, height: float | None) -> None:
        """Change the size, the feet staying in place; None: as the type."""
        self.model.set_size(self.index, width, height)

    def weight(self) -> float:
        """Weight."""
        return self.model.value(self.index, "Mass")["value"]

    def set_weight(self, weight: float | None) -> None:
        """Change the weight; None: as the type."""
        self.model.set_weight(self.index, weight)

    def speed(self) -> float:
        """Full speed on the ground."""
        return self.model.speed(self.index)

    def own_speed(self) -> bool:
        """The speed does not follow the one of the type."""
        return (abs(self.speed() - self.model.type_speed(self.type_name)) > 0.01
                or self.owns("Walk", "run_speed") and not self.owns("Mass", "value"))

    def set_speed(self, speed: float) -> None:
        """Change the speed."""
        self.model.set_speed(self.index, speed)

    def flags(self) -> int:
        """Properties."""
        return int(self.model.value(self.index, "Properties")["flags"])

    def set_flags(self, flags: int) -> None:
        """Change the properties."""
        self.model.set_values(self.index, {"Properties": {"flags": flags}}, "Changer les proprietes")

    def sprite(self) -> str | None:
        """Name of the image."""
        return self.model.sprite(self.index)

    def set_sprite(self, name: str | None) -> None:
        """Change the image."""
        self.model.set_sprite(self.index, name)

    def behaviour(self) -> tuple[str | None, dict]:
        """Script and the values of its settings."""
        return self.model.behaviour(self.index)

    def set_behaviour(self, script: str | None) -> None:
        """Change the script."""
        self.model.set_behaviour(self.index, script)

    def set_arguments(self, values: dict) -> None:
        """Change settings of the script."""
        self.model.set_arguments(self.index, values)


class _Type:
    """A type of entity, as the rows see it."""

    def __init__(self, app: EditorApp, name: str) -> None:
        self.model, self.type_name, self.key = app.model, name, f"type:{name}"
        self.base, self.overrides = self.model.blueprint(name), {}

    def size(self) -> tuple[float, float]:
        """Width and height."""
        return self.model.size_of({"name": self.type_name})

    def set_size(self, width: float, height: float) -> None:
        """Change the size."""
        self.model.set_type_size(self.type_name, width, height)

    def weight(self) -> float:
        """Weight."""
        return effective(self.base, {}, "Mass")["value"]

    def set_weight(self, weight: float) -> None:
        """Change the weight."""
        self.model.set_type_weight(self.type_name, weight)

    def speed(self) -> float:
        """Full speed on the ground."""
        return self.model.type_speed(self.type_name)

    def set_speed(self, speed: float) -> None:
        """Change the speed."""
        self.model.set_type_speed(self.type_name, speed)

    def flags(self) -> int:
        """Properties."""
        return int(effective(self.base, {}, "Properties")["flags"])

    def set_flags(self, flags: int) -> None:
        """Change the properties."""
        self.model.set_type_values(self.type_name, {"Properties": {"flags": flags}}, "Changer les proprietes du type")

    def sprite(self) -> str | None:
        """Name of the image."""
        return self.base.get("sprite")

    def set_sprite(self, name: str | None) -> None:
        """Change the image."""
        self.model.edit_type(self.type_name, {"sprite": name}, "Changer l'image du type")

    def behaviour(self) -> tuple[str | None, dict]:
        """Script and the values of its settings."""
        return self.model.type_behaviour(self.type_name)

    def set_behaviour(self, script: str | None) -> None:
        """Change the script."""
        self.model.set_type_behaviour(self.type_name, script)

    def set_arguments(self, values: dict) -> None:
        """Change settings of the script."""
        self.model.set_type_arguments(self.type_name, values)


Target = _Entity | _Type


# ----- Lines ----- #
class Lines:
    """Gives the lines of a panel from top to bottom."""

    def __init__(self, app: EditorApp, area: Rect) -> None:
        self.ui, self.area, self.y = app.ui, area, area.y

    def line(self, height: float = theme.ROW, gap: int = theme.GAP) -> Rect:
        """The next line."""
        rect = Rect(self.area.x, self.y, self.area.w, ceil(height))
        self.y += rect.h + gap
        return rect

    def field(self, label: str) -> tuple[Rect, Rect]:
        """(place of a field after its name, place of the button beside it)."""
        name, rest = cut_left(self.line(), LABEL)
        self.ui.label(name, label, color=theme.DIM)
        button, rest = cut_right(rest, theme.ROW)
        return cut_right(rest, 4)[1], button

    def text(self, text: str, color: tuple = theme.DIM) -> None:
        """Text on as many lines as it takes."""
        height = theme.text_font().measure(text, self.area.w)[1]
        self.ui.paragraph(self.line(height), text, color=color)

    def reset(self, id: str, rect: Rect) -> bool:
        """The button giving back the value of the type; True when clicked."""
        return self.ui.button(f"{id}:reset", rect, "", icon="↺", tooltip="Reprendre la valeur du type")


def scrolled(app: EditorApp, rect: Rect, draw: Callable[[Lines], None]) -> None:
    """Draw lines in a panel that scrolls when they are too many."""
    with scroll_area(app.ui, "settings", rect, app.ui.state.get("settings:height", rect.h)) as content:
        lines = Lines(app, content)
        draw(lines)
        app.ui.state["settings:height"] = lines.y - content.y


# ----- Entity ----- #
def entity_panel(app: EditorApp, rect: Rect) -> None:
    """Settings of the entity selected, or what can be done with several."""
    chosen = app.tools.entities.chosen
    if len(chosen) == 1:
        scrolled(app, rect, lambda lines: _entity_lines(app, lines, chosen[0]))
        return
    lines = Lines(app, rect)
    app.ui.label(lines.line(), f"{len(chosen)} entites", color=theme.ACCENT)
    lines.text("Choisissez-en une seule pour la regler.")
    _buttons(app, lines)


def _entity_lines(app: EditorApp, lines: Lines, index: int) -> None:
    ui, target = app.ui, _Entity(app, index)
    title = "Joueur" if index == PLAYER else app.type_label(target.type_name)
    ui.label(lines.line(), title, color=theme.ACCENT)
    if index != PLAYER:
        names = [name for name in app.types if name != "player"]
        now = names.index(target.type_name) if target.type_name in names else -1
        picked = dropdown(ui, f"{target.key}:type", lines.field("Type")[0],
                          [app.type_label(name) for name in names], now)
        if picked is not None and picked != now:
            app.model.set_entity_type(index, names[picked])
            return
    try:
        app.model.blueprint(target.type_name)
    except StorageError as e:
        lines.text(f"{e} Choisissez un autre type, ou supprimez l'entite.", theme.ERROR)
        _buttons(app, lines)
        return
    if ui.button("edit_type", lines.line(), "Modifier le type…",
                 tooltip="Changer toutes les entites de ce type a la fois"):
        app.select_type(target.type_name)
        return
    settings_rows(app, lines, target)
    if index != PLAYER:
        _buttons(app, lines)


def _buttons(app: EditorApp, lines: Lines) -> None:
    """Duplicate and delete what is selected."""
    tool = app.tools.entities
    if all(index == PLAYER for index in tool.chosen):
        return
    left, right = cut_left(lines.line(), lines.area.w // 2)
    if app.ui.button("entity:duplicate", cut_right(left, 4)[1], "Dupliquer", tooltip="Ctrl+D"):
        tool.duplicate()
    elif app.ui.button("entity:delete", right, "Supprimer", tooltip="Suppr"):
        app.remove_selection()


# ----- Type ----- #
def type_panel(app: EditorApp, rect: Rect) -> None:
    """Settings of the type chosen in the list."""
    try:
        target = _Type(app, app.chosen_type)
    except StorageError as e:
        Lines(app, rect).text(str(e), theme.ERROR)
        return
    scrolled(app, rect, lambda lines: _type_lines(app, lines, target))


def _type_lines(app: EditorApp, lines: Lines, target: _Type) -> None:
    ui, name, key = app.ui, target.type_name, target.key
    ui.label(lines.line(), "Type d'entite", color=theme.ACCENT)
    label = text_field(ui, f"{key}:label", lines.field("Nom")[0], app.type_label(name))
    if label is not None:
        app.model.edit_type(name, {"label": label.strip()}, "Changer le nom du type")
        app.refresh_files()
    if name == "player":
        lines.text("Tout changement concerne le joueur dans tous les niveaux.")
    elif not app.uses:
        lines.text("Aucune entite ne l'utilise.")
    else:
        number = sum(app.uses.values())
        many, places = number > 1, ", ".join(app.uses)
        lines.text(f"{number} entite{'s' if many else ''} l'utilise{'nt' if many else ''} ({places}) : "
                   f"elle{'s' if many else ''} changer{'ont' if many else 'a'} aussi, sauf ce qui a ete "
                   "regle a part.")
    settings_rows(app, lines, target)
    if ui.button(f"{key}:copy", lines.line(), "Nouveau type a partir de celui-ci…"):
        app.ask_new_type(name)
    if name != "player" and ui.button(
            f"{key}:delete", lines.line(), "Supprimer le type", enabled=not app.uses,
            tooltip=f"Utilise dans : {', '.join(app.uses)}." if app.uses else ""):
        app.ask_delete_type(name)


# ----- Rows of both ----- #
def settings_rows(app: EditorApp, lines: Lines, target: Target) -> None:
    """Settings that an entity and a type have in common."""
    if target.type_name != "player":
        _image_row(app, lines, target)
    _body_rows(app, lines, target)
    if target.type_name != "player":
        _property_rows(app, lines, target)
    if isinstance(target, _Type):
        _capability_rows(app, lines, target)
    if isinstance(target, _Entity) and "Exit" in target.base.get("components", ()):
        _exit_row(app, lines, target)
    if target.type_name != "player":
        _behaviour_rows(app, lines, target)
    shown = app.ui.state.get("advanced", False)
    if app.ui.button("advanced", lines.line(), "Avance", icon="▾" if shown else "▶",
                     tooltip="Ce que l'editeur ne regle pas"):
        app.ui.state["advanced"] = not shown
    if shown:
        for text in advanced(target.base, target.overrides) or ["Rien d'autre."]:
            lines.text(text)


def _image_row(app: EditorApp, lines: Lines, target: Target) -> None:
    current, own = target.sprite(), isinstance(target, _Entity)
    choices: list[str | None] = [None, *app.sprites]
    if current not in choices:
        choices.append(current)
    labels = ["Aucune", *map(str, choices[1:])]
    if current and current not in app.sprites:
        labels[-1] += " (introuvable)"
    now = choices.index(current)
    if own:
        labels.insert(0, "Celle du type")
        now = now + 1 if "sprite" in app.model.entity(target.index) else 0
    place, button = lines.field("Image")
    if app.ui.button(f"{target.key}:import", button, "", icon="+",
                     tooltip="Importer une image de l'ordinateur"):
        app.ask_sprite(target.set_sprite)
    picked = dropdown(app.ui, f"{target.key}:sprite", place, labels, now)
    if picked is None or picked == now:
        return
    if own and picked == 0:
        app.model.reset_sprite(target.index)
    else:
        target.set_sprite(choices[picked - own])


def _body_rows(app: EditorApp, lines: Lines, target: Target) -> None:
    ui, key, own = app.ui, target.key, isinstance(target, _Entity)
    width, height = target.size()
    place, button = lines.field("Largeur")
    new = number_field(ui, f"{key}:width", place, width, lo=SIZES[0], hi=SIZES[1], unit="px", integer=True)
    if new is not None:
        target.set_size(new, height)
    if own and target.owns("Hitbox", "width") and lines.reset(f"{key}:width", button):
        target.set_size(None, height)
    place, button = lines.field("Hauteur")
    new = number_field(ui, f"{key}:height", place, height, lo=SIZES[0], hi=SIZES[1], unit="px", integer=True)
    if new is not None:
        target.set_size(width, new)
    if own and target.owns("Hitbox", "height") and lines.reset(f"{key}:height", button):
        target.set_size(width, None)
    sheet = sheet_named("player" if target.type_name == "player" else target.sprite())
    if sheet is not None and (sheet.frame_width, sheet.frame_height) != (width, height):
        if ui.button(f"{key}:fit", lines.line(),
                     f"Taille de l'image ({sheet.frame_width} x {sheet.frame_height})",
                     tooltip="Donner a l'entite la taille de son image"):
            target.set_size(sheet.frame_width, sheet.frame_height)

    place, button = lines.field("Poids")
    weight = number_field(ui, f"{key}:weight", place, target.weight(), lo=WEIGHTS[0], hi=WEIGHTS[1],
                          unit="kg")
    ui.tooltip(f"{key}:weight:help", place, WEIGHT_HELP if own else TYPE_WEIGHT_HELP)
    if weight is not None:
        target.set_weight(weight)
    if own and target.owns("Mass", "value") and lines.reset(f"{key}:weight", button):
        target.set_weight(None)

    if "walk" not in capabilities(target.base):
        return
    place, button = lines.field("Vitesse")
    speed = number_field(ui, f"{key}:speed", place, round(target.speed(), 1), lo=SPEEDS[0], hi=SPEEDS[1],
                         step=10, unit="px/s")
    if speed is not None:
        target.set_speed(speed)
    if own and target.own_speed() and lines.reset(f"{key}:speed", button):
        target.set_speed(app.model.type_speed(target.type_name))


def _property_rows(app: EditorApp, lines: Lines, target: Target) -> None:
    if "Properties" not in target.base.get("components", ()):
        return
    flags, (left, right) = target.flags(), cut_left(lines.line(gap=0), lines.area.w * 3 // 5)
    for place, (value, (name, label)) in zip((left, right), PROPERTIES.items()):
        new = checkbox(app.ui, f"{target.key}:{name}", place, label, bool(flags & value))
        if new is not None:
            target.set_flags(flags | value if new else flags & ~value)


def _exit_row(app: EditorApp, lines: Lines, target: _Entity) -> None:
    """Where a way out leads."""
    current = str(app.model.value(target.index, "Exit")["level"])
    choices = ["", *app.levels]
    if current not in choices:
        choices.append(current)
    labels = ["Aucun : la partie finit", *choices[1:]]
    if current and current not in app.levels:
        labels[-1] += " (introuvable)"
    app.ui.label(lines.line(gap=0), "Niveau suivant", color=theme.DIM)
    now = choices.index(current)
    picked = dropdown(app.ui, f"{target.key}:exit", lines.line(), labels, now)
    if picked is not None and picked != now:
        app.model.set_values(target.index, {"Exit": {"level": choices[picked]}}, "Changer le niveau suivant")


def _capability_rows(app: EditorApp, lines: Lines, target: _Type) -> None:
    able = capabilities(target.base)
    for name, label in CAPABILITIES.items():
        if name == "behaviour" and target.type_name == "player":
            continue
        new = checkbox(app.ui, f"{target.key}:can:{name}", lines.line(gap=0), label, name in able)
        if new is not None:
            app.model.set_capability(target.type_name, name, new)
    lines.line(0)


# ----- Behaviour ----- #
def behaviours(app: EditorApp) -> list[tuple[str | None, str]]:
    """(script, text) of the behaviours to choose from; "" for a title."""
    templates = sorted(app.templates.items(), key=lambda item: item[1].casefold())
    return [(None, "Immobile"), ("", "Modeles"), *templates, ("", "Comportements du projet"),
            *((name, name) for name in app.scripts)]


def _behaviour_rows(app: EditorApp, lines: Lines, target: Target) -> None:
    ui, own = app.ui, isinstance(target, _Entity)
    if "behaviour" not in capabilities(target.base):
        if own:
            lines.text("Ce type d'entite n'a pas de comportement.")
            if ui.button(f"{target.key}:new_type", lines.line(), "Lui en donner un…",
                         tooltip="Creer un type semblable, qui peut avoir un comportement"):
                app.ask_new_type(target.type_name, for_entity=target.index)
        return
    script, args = target.behaviour()
    ui.label(lines.line(gap=0), "Comportement", color=theme.DIM)
    button, place = cut_right(lines.line(), theme.ROW)
    names, labels = map(list, zip(*behaviours(app)))
    if script not in names:
        names.append(script)
        labels.append(f"{script} (introuvable)")
    now = names.index(script)
    picked = dropdown(ui, f"{target.key}:script", cut_right(place, 4)[1], labels, now,
                      titles=[i for i, name in enumerate(names) if name == ""])
    if picked is not None and picked != now:
        app.tools.entities.pointing = None
        target.set_behaviour(names[picked])
        return
    if own and "AI" in target.overrides and lines.reset(f"{target.key}:script", button):
        app.tools.entities.pointing = None
        app.model.reset_behaviour(target.index)
        return
    if script not in names[:len(behaviours(app))] or script is None:
        return
    try:
        text = app.model.text("ai_script", script)
    except StorageError as e:           # removed since the list was read
        lines.text(str(e), theme.ERROR)
        return
    if text.startswith("#"):
        ui.tooltip(f"{target.key}:script:help", place, title(text) or "")
    if ui.button(f"{target.key}:edit", lines.line(), "Modifier les actions…",
                 tooltip="Voir et changer ce que fait ce comportement"):
        app.ask_edit_script(target)
    settings = {setting.name: setting for setting in app.model.script_settings(script)}
    pairs = {x: (y, label) for x, y, label in points(text)}
    seconds = {y for y, _ in pairs.values()}
    if not settings:
        lines.text("Ce comportement n'a pas de reglage.")
    for name, setting in settings.items():
        if name in pairs:
            y, label = pairs[name]
            _point_row(app, lines, target, (setting, settings[y]), label, args)
        elif name not in seconds:
            _setting_row(app, lines, target, setting, args.get(name))
    if isinstance(target, _Entity) and target.index != PLAYER:
        mechanism_row(app, lines, target.index)


def _point_row(app: EditorApp, lines: Lines, target: Target, pair: tuple[Setting, Setting], label: str,
               args: dict) -> None:
    """A place of the level: two numbers, and a button to show it on the map."""
    ui, tool = app.ui, app.tools.entities
    ui.label(lines.line(gap=0), label, color=theme.DIM)
    button, rest = cut_right(lines.line(), theme.ROW)
    rest = cut_right(rest, 4)[1]
    left, right = cut_left(rest, rest.w // 2)
    for setting, place in zip(pair, (cut_right(left, 4)[1], right)):
        new = _number(app, f"{target.key}:arg:{setting.name}", place, setting, args.get(setting.name))
        if new is not None:
            target.set_arguments({setting.name: new})
    if isinstance(target, _Entity):
        names = pair[0].name, pair[1].name
        if ui.button(f"{target.key}:point:{names[0]}", button, "", icon="⌖",
                     selected=tool.pointing == names, tooltip="Montrer l'endroit sur la carte"):
            tool.pointing = None if tool.pointing == names else names
            if tool.pointing:
                app.notify("Cliquez sur la carte a l'endroit voulu. Echap : renoncer.")


def _setting_row(app: EditorApp, lines: Lines, target: Target, setting: Setting, value: object) -> None:
    ui, id = app.ui, f"{target.key}:arg:{setting.name}"
    if setting.type == "bool":
        place = lines.line()
        new = checkbox(ui, id, place, setting.text, value is True)
        ui.tooltip(id, place, setting.text)
    else:
        line = lines.line(gap=0)
        ui.label(line, setting.text, color=theme.DIM)
        ui.tooltip(f"{id}:text", line, setting.text)
        if setting.type == "devices":
            if isinstance(target, _Entity):
                link_rows(app, lines, target.index)
            else:
                lines.text("A relier dans le niveau, pour chaque entite.")
            return
        if setting.type in NUMBERS:
            new = _number(app, id, lines.line(), setting, value)
        elif setting.type == "dialog":
            new = dialog_picker(app, lines.line(), id, "" if value is None else str(value),
                                lambda name: target.set_arguments({setting.name: name}))
        elif setting.type == "cinematic":
            new = cinematic_picker(app, lines.line(), id, "" if value is None else str(value),
                                   lambda name: target.set_arguments({setting.name: name}))
        elif setting.type == "look" and (looks := _looks(target)):
            new = _pick(app, id, lines, looks, value)
        elif setting.type == "image":
            new = name_picker(ui, id, lines.line(), app.sprites, "" if value is None else str(value))
        elif setting.type == "type":
            new = type_picker(app, lines.line(), id, "" if value is None else str(value))
        elif setting.type == "direction":
            names = [name for name, _ in DIRECTIONS]
            picked = dropdown(ui, id, lines.line(), [text for _, text in DIRECTIONS],
                              names.index(value) if value in names else -1)
            new = names[picked] if picked is not None and names[picked] != value else None
        elif setting.type == "signal":
            new = signal_picker(app, lines.line(), id, "" if value is None else str(value),
                                lambda name: target.set_arguments({setting.name: name}))
        elif setting.type == "level":
            new = _pick(app, id, lines, app.levels, value)
        elif setting.type == "sound":
            new = sound_picker(app, lines.line(), "se", "" if value is None else str(value), id)
        elif setting.type == "words":
            text, edit = "" if value is None else str(value), ui.state.get(f"{id}:edit")
            typed = text if edit is None else edit.text
            new = text_area(ui, id, lines.line(max(3 * theme.ROW, text_height(typed, lines.area.w))), text)
        else:
            new = text_field(ui, id, lines.line(), "" if value is None else str(value),
                             placeholder="A remplir")
    if new is not None:
        target.set_arguments({setting.name: new})


def _looks(target: Target) -> list[str]:
    """Names of the rows of the image of an entity, and of those that its script gives it."""
    script, args = target.behaviour()
    try:
        images = sorted(needs(target.model.text("ai_script", script), args).images) if script else []
    except (ScriptError, StorageError):
        images = []
    sheets = [sheet_named(name) for name in (target.sprite(), *images)]
    return list(dict.fromkeys(look for sheet in sheets if sheet is not None for look in sheet.looks or ()))


def _pick(app: EditorApp, id: str, lines: Lines, names: list[str], value: object) -> str | None:
    """One of these names."""
    picked = dropdown(app.ui, id, lines.line(), names, names.index(value) if value in names else -1)
    return names[picked] if picked is not None and names[picked] != value else None


def _number(app: EditorApp, id: str, rect: Rect, setting: Setting, value: object) -> float | None:
    """Field of a number, which may have no value yet."""
    whole = setting.type == "int"
    if setting.accepts(value):
        return number_field(app.ui, id, rect, value, lo=-FAR, hi=FAR, integer=whole,
                            step=1 if whole else 0.5)
    typed = text_field(app.ui, id, rect, "", placeholder="A remplir", error="Donnez une valeur.")
    try:
        number = float((typed or "").replace(",", ".").replace(" ", ""))
    except ValueError:
        return None
    if not isfinite(number):
        return None
    number = max(-FAR, min(FAR, number))
    return round(number) if whole else number
