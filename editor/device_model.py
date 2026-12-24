# -*- coding: utf-8 -*-

"""
editor.device_model
___________________________________________________________________________________________________
Description:
    Actions of the EditorModel on the mechanisms of the level: the entities whose script becomes
    active, and those whose script waits for them, doors for instance. These keep the ids of their
    mechanisms in a setting, as scenes do for the entities they move.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations

# import editor
from .scripts import linked, signals, switches
from .storage import StorageError

LINK: str = "Relier a un mecanisme"


# ----- DeviceActions class ----- #
class DeviceActions:
    """Part of EditorModel."""

    def _scripts(self) -> list[str]:
        """Text of the script of each entity, "" when it has none; a file is read once."""
        read: dict[str, str] = {}
        return [self._script_of(i, read) for i in range(len(self.entities()))]

    def _script_of(self, index: int, read: dict[str, str] | None = None) -> str:
        read = {} if read is None else read
        ai = self.value(index, "AI")
        name = ai.get("script") if ai.get("name") == "AIPageLogic" else None
        if not name or "AI" not in self.type_of(index).get("components", ()):
            return ""
        if name not in read:
            try:
                read[name] = self.text("ai_script", name)
            except StorageError:
                read[name] = ""
        return read[name]

    def is_mechanism(self, index: int) -> bool:
        """An entity becomes active: others can wait for it."""
        return switches(self._script_of(index))

    def mechanisms(self) -> list[int]:
        """Every mechanism of the level."""
        return [i for i, text in enumerate(self._scripts()) if switches(text)]

    def signals(self) -> list[str]:
        """Names of the signals that the entities of the level send or wait for."""
        found: set[str] = set()
        for index, text in enumerate(self._scripts()):
            if text:
                found |= signals(text, self.value(index, "AI").get("args") or {})
        return sorted(found, key=str.casefold)

    def link_ids(self, index: int) -> list[str]:
        """The ids an entity waits for, even those of nobody."""
        return self._ids(index, linked(self._script_of(index)))

    def _ids(self, index: int, setting: str | None) -> list[str]:
        args = self.value(index, "AI").get("args") or {}
        return str(args.get(setting) or "").split() if setting else []

    def links_of(self, index: int) -> list[int]:
        """The mechanisms an entity waits for."""
        found = [self.rank_of(id) for id in self.link_ids(index)]
        return [i for i in found if i is not None and self.is_mechanism(i)]

    def linked_to(self, mechanism: int) -> list[int]:
        """The entities that wait for a mechanism."""
        id = self.id_of(mechanism)
        return [i for i, text in enumerate(self._scripts()) if id and id in self._ids(i, linked(text))]

    def toggle_link(self, index: int, mechanism: int) -> None:
        """Link an entity to a mechanism, or take the link away. Those to nothing are forgotten."""
        self.history.begin(LINK)
        try:
            ids = [self.id_of(i) for i in self.links_of(index)]
            id = self.track_entity(mechanism)
            ids = [one for one in ids if one != id] if id in ids else [*ids, id]
            self.set_arguments(index, {linked(self._script_of(index)): " ".join(ids)}, LINK)
        finally:
            self.history.end()

    def _without_links(self, entities: list[dict], gone: set[str]) -> list[dict]:
        """Entities that no longer wait for these mechanisms."""
        kept = []
        for entity in entities:
            overrides = entity.get("overrides") or {}
            ai = overrides.get("AI") or {}
            args = ai.get("args") or {}
            setting = self._setting_in(entity, ai) if gone and args else None
            ids = str(args.get(setting) or "").split()
            if gone.intersection(ids):
                args = {**args, setting: " ".join(id for id in ids if id not in gone)}
                entity = {**entity, "overrides": {**overrides, "AI": {**ai, "args": args}}}
            kept.append(entity)
        return kept

    def _setting_in(self, entity: dict, ai: dict) -> str | None:
        name = ai.get("script") or self.type_behaviour(str(entity.get("name")))[0]
        try:
            return linked(self.text("ai_script", name)) if name else None
        except StorageError:
            return None
