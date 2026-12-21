# -*- coding: utf-8 -*-

"""
editor.script_model
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Actions of the editor on scripts and dialogs: files of text shared by every level.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from json import dumps
from typing import Iterator
import re

# import editor
from .blocks import title
from .documents import Document
from .entity_rules import display_name, effective
from .storage import TEMPLATES, ExternalChange, StorageError, check_name, check_word

CHANGES: dict[str, str] = {"ai_script": "script", "dialog": "dialog"}   # kind of file -> of Change


# ----- ScriptActions class ----- #
class ScriptActions:
    """Part of EditorModel."""

    # ----- Text ----- #
    def text(self, kind: str, name: str) -> str:
        """Text of a script or of a file of dialogs, with its changes not saved."""
        doc = self.documents.get((kind, name))
        return (doc.data if doc is not None else self.storage.read(kind, name))["text"]

    def script_label(self, name: str) -> str:
        """Name of a behaviour for the user: a template has a title."""
        if name.startswith(TEMPLATES):
            data = self.storage.peek("ai_script", name)
            return data and title(data["text"]) or name[len(TEMPLATES):]
        return name

    def set_text(self, kind: str, name: str, text: str, label: str, base: str | None = None) -> None:
        """
        Change a text; saved with the level. base: the text that was changed, ExternalChange when
        the file is no longer the same.
        """
        _not_a_template(name)
        key, current = (kind, name), self.text(kind, name)
        if base is not None and current != base:
            raise ExternalChange(f"« {name} » a été modifié en dehors de l'éditeur : le voici tel qu'il est "
                                 "maintenant. Refaites votre changement.")
        if current == text:
            return
        if key not in self.documents:
            self.documents[key] = Document(kind, name, {"text": current})
        self._set(label, self.documents[key], {"text": text}, CHANGES[kind])

    def create_text(self, kind: str, name: str, text: str) -> None:
        """Write a new file. Not undone, as a new type of entity."""
        reason = check_name(name) or (check_word(name) if kind == "dialog" else None)
        if reason:
            raise StorageError(reason)
        if self.storage.exists(kind, name):
            what = "Un dialogue" if kind == "dialog" else "Un comportement"
            raise StorageError(f"{what} porte déjà le nom « {name} ».")
        self.storage.write(kind, name, {"text": text})

    def delete_text(self, kind: str, name: str) -> None:
        """Remove the file of a script or of a dialog that nothing uses."""
        _not_a_template(name)
        for saved in (False, True):
            if kind == "dialog":
                used = self.dialog_uses(name, saved)
            else:
                used = [*self.script_uses(name, saved), *map(self._type_name, self.script_types(name, saved))]
            if used:
                raise StorageError(f"Encore utilisé dans : {', '.join(used)}." + (
                    " Enregistrez d'abord le niveau." if saved else ""))
        self.storage.delete(kind, name)
        self.documents.pop((kind, name), None)

    # ----- Uses ----- #
    def _all(self, kind: str, saved: bool) -> Iterator[tuple[str, dict]]:
        """(name, data) of each file of a kind, as it is now or as it is on the disk."""
        opened = {} if saved else {doc.name: doc.data for doc in self.documents.values() if doc.kind == kind}
        yield from opened.items()
        for name in self.storage.names(kind):
            data = None if name in opened else self.storage.peek(kind, name)
            if data is not None:                # a damaged file is reported when it is opened
                yield name, data

    def _behaviours(self, saved: bool, but: str | None = None) -> Iterator[tuple[str, str, str, dict]]:
        """
        ("level" or "type", its name, script, settings) of each entity and of each type. but: a
        type left out, with the entities doing what it says.
        """
        types = dict(self._all("blueprint", saved))
        for name, data in types.items():
            ai = _component(data, {})
            if ai and not _same_name(name, but):
                yield "type", name, *ai
        for name, data in self._all("level", saved):
            entities = data.get("entities")
            for entity in entities if isinstance(entities, list) else ():
                if isinstance(entity, dict):
                    kind, own = str(entity.get("name")), entity.get("overrides")
                    ai = _component(types.get(kind, {}), own)
                    if ai and not (_same_name(kind, but) and "script" not in ((own or {}).get("AI") or {})):
                        yield "level", name, *ai

    def script_uses(self, name: str, saved: bool = False, but: str | None = None) -> dict[str, int]:
        """
        How many entities of each level run a script. saved: as the files are, whatever is
        opened. but: a type whose entities do not count when they do as it says.
        """
        levels = [where for kind, where, script, _ in self._behaviours(saved, but)
                  if kind == "level" and script.casefold() == name.casefold()]
        return {level: levels.count(level) for level in sorted(set(levels), key=str.casefold)}

    def script_types(self, name: str, saved: bool = False) -> list[str]:
        """Types of entities running a script unless told otherwise."""
        return [where for kind, where, script, _ in self._behaviours(saved)
                if kind == "type" and script.casefold() == name.casefold()]

    def script_arguments(self, name: str) -> set[str]:
        """Names of the settings whose value is kept by entities or types running a script."""
        return {key for _, _, script, args in self._behaviours(False)
                if script.casefold() == name.casefold() for key in args}

    def dialog_uses(self, name: str, saved: bool = False) -> list[str]:
        """What says a dialog, ready to be shown."""
        found = self._said_by("dialog", name, saved)
        for other, data in self._all("dialog", saved):
            if other.casefold() != name.casefold() and re.search(rf'<goto\s+"{re.escape(name)}"', data["text"], re.I):
                found.append(f"le dialogue « {other} »")
        said = re.compile(rf'"dialog": "{re.escape(name)}"', re.I)
        found += [f"la cinématique « {scene} »" for scene, data in self._all("cinematic", saved)
                  if said.search(dumps(data, ensure_ascii=False))]
        return list(dict.fromkeys(found))

    def _said_by(self, asked: str, name: str, saved: bool) -> list[str]:
        """Scripts, levels and types asking for a dialog or for a scene, ready to be shown."""
        word = re.escape(name)
        said = re.compile(rf"^\s*{asked}\s+{word}(?=\s|$)|^\s+\w+:\s*{asked}\s*=\s*{word}(?=\s|$)", re.M | re.I)
        scripts = dict(self._all("ai_script", saved))
        for template in self.storage.templates():
            scripts[template] = self.storage.peek("ai_script", template) or {"text": ""}
        found = [f"le comportement « {script} »" for script, data in scripts.items() if said.search(data["text"])]
        for kind, where, script, args in self._behaviours(saved):
            settings = re.findall(rf"^\s+(\w+):\s*{asked}\b", scripts.get(script, {"text": ""})["text"], re.M)
            if any(str(args.get(key)).casefold() == name.casefold() for key in settings):
                found.append(f"le niveau « {where} »" if kind == "level"
                             else f"le type d'entité « {self._type_name(where)} »")
        return list(dict.fromkeys(found))

    def _type_name(self, name: str) -> str:
        try:
            return display_name(name, self.blueprint(name))
        except StorageError:
            return name


# ----- Helpers ----- #
def check_text(name: str, data: dict) -> None:
    """A script or a dialog has the expected shape."""
    if not isinstance(data, dict) or not isinstance(data.get("text"), str):
        raise StorageError(f"« {name} » est abîmé : ce n'est pas du texte.")


def _same_name(name: str, other: str | None) -> bool:
    """Two names of the same file, for Windows."""
    return other is not None and name.casefold() == other.casefold()


def _not_a_template(name: str) -> None:
    if name.startswith(TEMPLATES):
        raise StorageError("Les modèles ne se modifient pas : modifiez-en une copie.")


def _component(blueprint: dict, overrides: object) -> tuple[str, dict] | None:
    """(script, settings) of a component AI, whatever the file holds."""
    if not isinstance(blueprint, dict) or "AI" not in (blueprint.get("components") or ()):
        return None
    try:
        ai = effective(blueprint, overrides or {}, "AI")
        args = ai.get("args") or {}
    except (AttributeError, TypeError, ValueError):
        return None
    if ai.get("name") != "AIPageLogic" or not ai.get("script") or not isinstance(args, dict):
        return None
    return str(ai["script"]), args
