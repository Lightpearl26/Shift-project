# -*- coding: utf-8 -*-

"""
editor.block_settings
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Values of the block chosen, conditions, and settings of the whole behaviour.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from math import isfinite
from typing import TYPE_CHECKING, Callable

# import game_libs
from game_libs.ecs_core.ai.vocabulary import COMMANDS, CONDITIONS, Param, Phrase, phrase_of
from game_libs.geometry import Rect
from game_libs.ui import checkbox, cut_left, cut_right, dropdown, number_field, text_area, text_field
from game_libs.ui import text_height, theme

# import editor
from . import block_edits as edits
from .block_edits import Path, at
from .blocks import Arg, Block, Condition, Script, Situation, conditions, literal
from .dialogs import Choose, NameDialog
from .device_settings import name_of
from .entity_settings import FAR, Lines, scrolled
from .panels import cinematic_picker, dialog_picker, name_picker, signal_picker, sound_picker, type_picker
from .scripts import NUMBERS, cast, pairs
from .sentences import block_text, menu_text
from .storage import StorageError, check_word

if TYPE_CHECKING:
    from .app import EditorApp

INDENT: int = 12            # of a condition inside another one
NEW_NAME: str = "Nouveau nom…"
NEW_SETTING: str = "Nouveau reglage…"
KINDS_OF_VALUE: tuple[tuple[str, object], ...] = (("oui", True), ("non", False), ("un nombre", 0), ("un mot", "mot"))


# ----- Panel ----- #
def block_panel(app: EditorApp, rect: Rect) -> None:
    """Settings of what is chosen among the blocks, or of the behaviour."""
    blocks = app.blocks
    item = None
    if blocks.script is not None and not blocks.show_text and blocks.path is not None:
        item = at(blocks.script, blocks.path)
    if item is None:
        scrolled(app, rect, lambda lines: _script_lines(app, lines))
    else:
        scrolled(app, rect, lambda lines: _item_lines(app, lines, item))


def _key(path: Path) -> str:
    return "block:" + ".".join(map(str, path))


def _item_lines(app: EditorApp, lines: Lines, item: Block | Situation) -> None:
    ui, blocks, path = app.ui, app.blocks, app.blocks.path
    key = _key(path)
    if isinstance(item, Situation):
        ui.label(lines.line(), "Situation", color=theme.ACCENT)
        lines.text("Ses actions se repetent tant que cette condition est la premiere vraie.")
        _condition_rows(app, lines, item.condition)
    elif item.cmd == "if":
        ui.label(lines.line(), "Si", color=theme.ACCENT)
        lines.text("La condition est regardee une fois, en arrivant sur ce bloc.")
        _condition_rows(app, lines, item.condition)
    else:
        phrase = phrase_of(item.cmd, item.params, COMMANDS)
        if phrase is None:
            ui.label(lines.line(), item.cmd, color=theme.ACCENT)
            lines.text("L'editeur ne connait pas cette action : il la garde telle quelle.")
        else:
            lines.text(menu_text(phrase), theme.ACCENT)
            _param_rows(app, lines, key, phrase, item, lambda script: at(script, path))
    ui.label(lines.line(gap=0), "Note", color=theme.DIM)
    place = lines.line(max(2 * theme.ROW, text_height(item.comment, lines.area.w)))
    note = text_area(ui, f"{key}:note", place, item.comment)
    if note is not None:
        def set_note(script: Script) -> Path:
            at(script, path).comment = "\n".join(line.strip() for line in note.strip().splitlines())
            return path
        blocks.edit("Ecrire une note", set_note)
    left, right = cut_left(lines.line(), (lines.area.w - theme.GAP) // 2)
    if ui.button("block:duplicate", left, "Dupliquer", tooltip="Ctrl+D"):
        blocks.duplicate()
    alone = isinstance(item, Situation) and len(blocks.script.situations) == 1
    if ui.button("block:delete", cut_left(right, theme.GAP)[1], "Supprimer", enabled=not alone,
                 tooltip="Il faut au moins une situation." if alone else "Suppr"):
        blocks.remove()


# ----- Values ----- #
Find = Callable[[Script], Block | Condition]


def _param_rows(app: EditorApp, lines: Lines, key: str, phrase: Phrase, item: Block | Condition,
                find: Find) -> None:
    """One field for each value of a sentence. find: the same item in the script being changed."""
    ui, blocks, path = app.ui, app.blocks, app.blocks.path

    def change(label: str, action: Callable[[Script, Block | Condition], object]) -> None:
        def run(script: Script) -> Path:
            action(script, find(script))
            return path
        blocks.edit(label, run)

    def store(values: dict) -> None:
        change("Changer une valeur", lambda _, target: target.params.update(values))

    labels = edits.setting_labels(blocks.script.args)
    for name, param in phrase.params.items():
        names = (name, "y") if param.kind == "point" else (name,)
        id, value = f"{key}:{name}", item.params.get(name)
        follows = isinstance(value, str) and value.startswith("$")
        head = lines.line(gap=0)
        if param.kind in ("number", "whole", "point", "dialog", "cinematic", "sound", "value", "devices", "look", "level",
                          "words", "image", "signal", "type", "direction"):
            gear, head = cut_right(head, theme.ROW)
            if ui.button(f"{id}:setting", gear, "", icon="⚙", selected=follows,
                         tooltip="Remettre ici une valeur fixe" if follows else
                         "Permettre a chaque entite d'avoir sa valeur"):
                if follows:
                    change("Remettre une valeur fixe",
                           lambda script, target, names=names: edits.use_value(script, target, names))
                else:
                    _ask_setting(app, item, names, param.label, change)
                return
        ui.label(head, param.label, color=theme.DIM)
        if follows:
            place = lines.line()
            ui.gfx.draw_rect(tuple(place), theme.PANEL_DARK)
            ui.label(Rect(place.x + 8, place.y, place.w - 16, place.h), f"« {labels.get(value[1:], value[1:])} »")
            ui.tooltip(id, place, "Regle pour chaque entite")
            continue
        new = _field(app, lines, id, param, value, item, store)
        if new is not None:
            store({name: new} if not isinstance(new, dict) else new)
        if param.kind == "action":
            _action_row(app, lines, id, item, change)


def _field(app: EditorApp, lines: Lines, id: str, param: Param, value: object, item: Block | Condition,
           store: Callable[[dict], None]) -> object | None:
    """Field of a value; returns the new one, or several by name."""
    ui, kind = app.ui, param.kind
    if kind in ("number", "whole"):
        return numbers(ui, id, lines.line(), value, param.lo, param.hi, param.unit, kind == "whole")
    if kind == "point":
        return _point(app, lines, id, id.rsplit(":", 1)[1], value, item.params.get("y"), store)
    if kind == "dialog":
        return dialog_picker(app, lines.line(), id, "" if value is None else str(value),
                             lambda name: store({"name": name}))
    if kind == "cinematic":
        return cinematic_picker(app, lines.line(), id, "" if value is None else str(value),
                                lambda name: store({"name": name}))
    if kind == "sound":
        return sound_picker(app, lines.line(), "se", "" if value is None else str(value), id)
    if kind == "image":
        return name_picker(ui, id, lines.line(), app.sprites, "" if value is None else str(value))
    if kind == "signal":
        return signal_picker(app, lines.line(), id, "" if value is None else str(value),
                             lambda name: store({"name": name}))
    if kind == "variable":
        return _variable(app, lines, id, str(value or ""), store)
    if kind == "device":
        return _device(app, lines, id, str(value or ""))
    if kind == "type":
        return type_picker(app, lines.line(), id, "" if value is None else str(value))
    if kind in ("operator", "choice", "direction"):
        values = [choice for choice, _ in param.choices]
        texts = [text for _, text in param.choices]
        if value not in values:
            values.append(value)
            texts.append(str(value))
        picked = dropdown(ui, id, lines.line(), texts, values.index(value))
        return values[picked] if picked is not None and values[picked] != value else None
    if kind == "value":
        return _value(app, lines, id, value)
    if kind == "level":
        return _level(app, lines, id, value, item)
    if kind == "words":
        lines.text("Avec ⚙, chaque entite a le sien.")
        return None
    if kind in ("text", "look", "devices"):
        return text_field(ui, id, lines.line(), "" if value is None else str(value))
    return None


def numbers(ui, id: str, rect: Rect, value: object, lo: float, hi: float, unit: str = "",
            whole: bool = False, required: bool = True) -> float | None:
    """Field of a number that may be missing; it stays whole when it was."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        typed = text_field(ui, id, rect, "", placeholder="A remplir" if required else "Aucune",
                           error="Donnez une valeur." if required else "")
        try:
            new = float((typed or "").replace(",", ".").replace(" ", ""))
        except ValueError:
            return None
        if not isfinite(new):
            return None
        new = max(lo, min(hi, new))
    else:
        new = number_field(ui, id, rect, value, lo=lo, hi=hi, unit=unit, integer=whole,
                           step=0.5 if unit == "s" else 8 if unit == "px" else 1)
        if new is None:
            return None
    new = round(new, 3)
    return new if isinstance(value, float) and not whole or new != int(new) else int(new)


def _point(app: EditorApp, lines: Lines, id: str, key: str, x: object, y: object,
           store: Callable[[dict], None]) -> dict | None:
    button, rest = cut_right(lines.line(), theme.ROW)
    rest = cut_right(rest, 4)[1]
    left, right = cut_left(rest, rest.w // 2)
    new = {}
    for name, value, place in ((key, x, cut_right(left, 4)[1]), ("y", y, right)):
        typed = numbers(app.ui, f"{id}:{name}", place, value, -FAR, FAR)
        if typed is not None:
            new = {key: x if x is not None else 0, "y": y if y is not None else 0, name: typed}
    if app.ui.button(f"{id}:pick", button, "", icon="⌖", tooltip="Montrer l'endroit sur la carte"):
        app.blocks.pick_point(lambda px, py: store({key: px, "y": py}))
    return new or None


def _variable(app: EditorApp, lines: Lines, id: str, value: str, store: Callable[[dict], None]) -> str | None:
    """A name to remember something."""
    names = edits.variables(app.blocks.script)
    if value not in names:
        names.append(value)
    picked = dropdown(app.ui, id, lines.line(), [*names, NEW_NAME], names.index(value))
    if picked == len(names):
        def create(name: str) -> None:
            reason = check_word(name)
            if reason:
                raise StorageError(reason)
            store({"name": name})
        app.dialog = NameDialog("Nouveau nom", "", create, "Sous ce nom, l'entite retient une valeur.")
        return None
    return names[picked] if picked is not None and names[picked] != value else None


def _level(app: EditorApp, lines: Lines, id: str, value: object, item: Block | Condition) -> str | None:
    """A level of the project, or this one when there is a place to go to."""
    names = ([] if item.params.get("x") == "start" else ["here"]) + list(app.levels)
    if value is not None and value not in names:
        names.append(str(value))
    labels = ["Ce niveau" if name == "here" else name for name in names]
    picked = dropdown(app.ui, id, lines.line(), labels, names.index(value) if value is not None else -1)
    return names[picked] if picked is not None and names[picked] != value else None


def _device(app: EditorApp, lines: Lines, id: str, value: str) -> str | None:
    """A mechanism of the level opened, which gets an id when it has none."""
    model = app.model
    ranks = model.mechanisms()
    ids, names = [model.id_of(rank) for rank in ranks], [name_of(app, rank) for rank in ranks]
    if value and value not in ids:
        ids.append(value)
        names.append("Absent de ce niveau")
    if not ids:
        lines.text("Ce niveau n'a ni levier ni plaque.")
        return None
    picked = dropdown(app.ui, id, lines.line(), names, ids.index(value) if value else -1)
    if picked is None or value and ids[picked] == value:
        return None
    return model.track_entity(ranks[picked]) if picked < len(ranks) else None


def _value(app: EditorApp, lines: Lines, id: str, value: object) -> object | None:
    """Yes, no, a number or a word."""
    now = (0 if value is True else 1 if value is False else 2 if isinstance(value, (int, float)) else 3)
    left, right = cut_left(lines.line(), lines.area.w // 2)
    picked = dropdown(app.ui, id, cut_right(left, 4)[1], [text for text, _ in KINDS_OF_VALUE], now)
    if picked is not None and picked != now:
        return KINDS_OF_VALUE[picked][1]
    if now == 2:
        return numbers(app.ui, f"{id}:number", right, value, -FAR, FAR)
    if now == 3:
        return text_field(app.ui, f"{id}:word", right, "" if value is None else str(value))
    return None


def _action_row(app: EditorApp, lines: Lines, id: str, item: Block, change: Callable) -> None:
    """Where a jump goes: an action of the same situation."""
    script, page = app.blocks.script, app.blocks.path[0]
    actions = script.situations[page].blocks
    texts = [f"{i + 1}. {block_text(block, script.args)}" for i, block in enumerate(actions)]
    now = next((i for i, block in enumerate(actions) if block is item.target), -1)
    picked = dropdown(app.ui, id, lines.line(), texts, now)
    if picked is not None and picked != now:
        def jump(script: Script, target: Block) -> None:
            target.params["commandline"], target.target = picked, script.situations[page].blocks[picked]
        change("Changer une valeur", jump)
    if now < 0:
        lines.text("Cette action n'existe pas : le comportement reprend au debut.")


def _ask_setting(app: EditorApp, item: Block | Condition, names: tuple[str, ...], label: str,
                 change: Callable) -> None:
    """Ask which setting gives a value, or the name of a new one."""
    title = "Un reglage pour chaque entite"

    def create(name: str) -> None:
        if not name.strip():
            raise StorageError("Donnez-lui un nom.")
        change("Creer un reglage", lambda script, target: edits.make_setting(
            script, target, names, name, app.model.script_arguments(app.blocks.name)))

    def ask_name() -> None:
        app.dialog = NameDialog(title, label, create,
                                "Son nom dans le panneau des entites. Celles qui ont deja ce comportement "
                                "gardent la valeur actuelle.")

    offered = edits.offered_settings(app.blocks.script, item, names)
    if not offered:
        ask_name()
        return
    texts = [NEW_SETTING, *(text for text, _ in offered)]
    window = Choose(title, texts, lambda _: None)

    def choose(_: str) -> None:
        if window.selected == 0:
            ask_name()
        else:
            settings = offered[window.selected - 1][1]
            change("Suivre un reglage", lambda _, target: edits.use_setting(target, names, settings))

    window.action = choose
    app.dialog = window


# ----- Conditions ----- #
def _condition_rows(app: EditorApp, lines: Lines, root: Condition) -> None:
    """A condition and those inside it, each with its sentence and its values."""
    ui, blocks, path = app.ui, app.blocks, app.blocks.path
    everything = list(conditions(root))
    alone = len(path) > 1               # in an "if", where a signal is never heard

    def change(label: str, action: Callable[[Condition, list[Condition]], object]) -> None:
        def run(script: Script) -> Path:
            condition = at(script, path).condition
            action(condition, list(conditions(condition)))
            return path
        blocks.edit(label, run)

    def draw(condition: Condition, parent: Condition | None, depth: int) -> None:
        index = next(i for i, other in enumerate(everything) if other is condition)
        key, area = f"{_key(path)}:if{index}", lines.area
        lines.area = Rect(area.x + min(depth, 6) * INDENT, area.y, area.w - min(depth, 6) * INDENT, area.h)
        now = phrase_of(condition.type, condition.params, CONDITIONS)
        offered = [phrase for phrase in CONDITIONS if phrase is now or phrase.offered and not (alone and phrase.name == "signal")]
        texts = [menu_text(phrase) for phrase in offered]
        if now is None:
            texts.append(f"{condition.type} (inconnue)")
        place = lines.line()
        if parent is not None and parent.type != "not":
            button, place = cut_right(place, theme.ROW)
            place = cut_right(place, 4)[1]
            if ui.button(f"{key}:remove", button, "", icon="×", tooltip="Retirer cette condition"):
                group = next(i for i, other in enumerate(everything) if other is parent)
                change("Retirer une condition",
                       lambda _, all: edits.remove_condition(all[group], all[index]))
        current = offered.index(now) if now else len(offered)
        picked = dropdown(ui, key, place, texts, current)
        if picked is not None and picked != current:
            change("Changer une condition", lambda _, all: edits.change_phrase(all[index], offered[picked]))
        if now is not None and not condition.inner:
            _param_rows(app, lines, key, now, condition,
                        lambda script: list(conditions(at(script, path).condition))[index])
        lines.area = area
        for other in condition.inner:
            draw(other, condition, depth + 1)
        if condition.type in ("and", "or") and parent is not None:
            add(index, depth + 1)

    def add(index: int, depth: int) -> None:
        place = cut_left(lines.line(), min(depth, 6) * INDENT)[1]
        if ui.button(f"{_key(path)}:if{index}:add", place, "Ajouter une condition", icon="+"):
            change("Ajouter une condition", lambda _, all: edits.add_condition(all[index]))

    draw(root, None, 0)
    add(0, 0)


# ----- Behaviour ----- #
def _script_lines(app: EditorApp, lines: Lines) -> None:
    ui, blocks = app.ui, app.blocks
    ui.label(lines.line(), blocks.name, color=theme.ACCENT)
    used = [*blocks.users, *(f"type « {app.type_label(name)} »" for name in blocks.types)]
    number = sum(blocks.users.values())
    if used:
        many = number > 1
        lines.text((f"{number} entite{'s' if many else ''} l'utilise{'nt' if many else ''}. " if number else "")
                   + "Un changement vaut partout.")
    if blocks.script is not None and not blocks.show_text:
        lines.text("Cliquez sur un bloc pour regler ses valeurs.")
        if blocks.script.args:
            ui.label(lines.line(gap=0), "Reglages des entites", color=theme.ACCENT)
            lines.text("Chaque entite peut avoir ses valeurs. Celles-ci servent au depart.")
            _setting_rows(app, lines)
    if ui.button("script:delete", lines.line(), "Supprimer le comportement…", enabled=not used,
                 tooltip=f"Utilise dans : {', '.join(used)}." if used else ""):
        app.ask_delete_script(blocks.name)


def _setting_rows(app: EditorApp, lines: Lines) -> None:
    """Name and usual value of each setting."""
    script = app.blocks.script
    args = {arg.name: arg for arg in script.args}
    points = {x: (y, label) for x, y, label in pairs(edits.as_settings(script.args))}
    seconds = {y for y, _ in points.values()}
    for arg in script.args:
        if arg.name in points:
            y, label = points[arg.name]
            _setting(app, lines, label, [arg, args[y]])
        elif arg.name not in seconds:
            _setting(app, lines, arg.doc or arg.name, [arg])


def _setting(app: EditorApp, lines: Lines, label: str, args: list[Arg]) -> None:
    ui, blocks, id = app.ui, app.blocks, f"arg:{args[0].name}"
    names = [arg.name for arg in args]
    used = any(edits.uses(blocks.script, name) for name in names)

    def change(text: str, action: Callable[[Script], object]) -> None:
        def run(script: Script) -> None:
            action(script)
        blocks.edit(text, run)

    def named(script: Script, name: str) -> Arg:
        return next(arg for arg in script.args if arg.name == name)

    def rename(script: Script) -> None:
        for name, end in zip(names, (" X", " Y") if len(names) == 2 else ("",)):
            named(script, name).doc = " ".join(new.split()) + end

    def remove(script: Script) -> None:
        for name in names:
            edits.fix_setting(script, name)

    button, place = cut_right(lines.line(gap=4), theme.ROW)
    new = text_field(ui, f"{id}:label", cut_right(place, 4)[1], label)
    if new is not None and new.strip():
        change("Renommer un reglage", rename)
    if ui.button(f"{id}:remove", button, "", icon="×",
                 tooltip="Remettre sa valeur dans les actions, la meme pour toutes les entites" if used
                 else "Supprimer ce reglage, qui ne sert pas"):
        change("Supprimer un reglage", remove)
        return
    row = lines.line()
    for i, arg in enumerate(args):
        place = Rect(row.x + i * row.w // len(args), row.y, row.w // len(args) - 4 * (i < len(args) - 1), row.h)
        def store(value: object, name: str = arg.name) -> None:
            def set_default(script: Script) -> None:
                named(script, name).default = literal(value)
            change("Changer une valeur habituelle", set_default)

        value = _default(app, f"{id}:value{i}", place, arg, store)
        if value is not None:
            store(value)


def _default(app: EditorApp, id: str, place: Rect, arg: Arg, store: Callable[[object], None]) -> object | None:
    """Field of the usual value of a setting."""
    ui, value = app.ui, cast(arg.type, arg.default)
    if arg.type in NUMBERS:
        return numbers(ui, id, place, value, -FAR, FAR, whole=arg.type == "int", required=False)
    if arg.type == "bool":
        return checkbox(ui, id, place, "oui", value is True)
    if arg.type == "dialog":
        return dialog_picker(app, place, id, value or "", store)
    if arg.type == "cinematic":
        return cinematic_picker(app, place, id, value or "", store)
    if arg.type == "sound":
        return sound_picker(app, place, "se", value or "", id)
    return text_field(ui, id, place, value or "", placeholder="Aucune")
