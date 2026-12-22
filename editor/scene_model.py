# -*- coding: utf-8 -*-

"""
editor.scene_model
___________________________________________________________________________________________________
Description:
    Actions of the EditorModel on scenes: files of their own, each one happening in a level and
    naming its entities by an id the user never sees.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from copy import deepcopy
from typing import Iterator

# import game_libs
from game_libs.cinematic.script import CinematicError, parse

# import editor
from .documents import Document
from .entity_model import PLAYER
from .scene_edits import new_scene
from .storage import ExternalChange, StorageError, check_name, check_word

HERO: str = "player"        # id of the player


# ----- SceneActions class ----- #
class SceneActions:
    """Part of EditorModel."""

    # ----- Data ----- #
    def cinematic(self, name: str) -> dict:
        """Data of a scene, with its changes not saved. StorageError when it cannot be used."""
        doc = self.documents.get(("cinematic", name))
        if doc is not None:
            return doc.data
        data = self.storage.read("cinematic", name)
        check_cinematic(name, data)
        return data

    def set_cinematic(self, name: str, data: dict, label: str, base: dict | None = None) -> None:
        """Change a scene; saved with the level. base: as in set_text()."""
        check_cinematic(name, data)
        current = self.cinematic(name)
        if base is not None and current != base:
            raise ExternalChange(f"« {name} » a été modifié en dehors de l'éditeur : la voici telle qu'elle est "
                                 "maintenant. Refaites votre changement.")
        if current != data:
            self._set(label, self._scene_document(name), data, "cinematic")

    def _scene_document(self, name: str) -> Document:
        key = ("cinematic", name)
        if key not in self.documents:
            self.documents[key] = Document("cinematic", name, self.cinematic(name))
        return self.documents[key]

    def create_cinematic(self, name: str) -> None:
        """Write an empty scene of the level opened. Not undone, as a new dialog."""
        reason = check_name(name) or check_word(name)
        if reason:
            raise StorageError(reason)
        if self.storage.exists("cinematic", name):
            raise StorageError(f"Une cinématique porte déjà le nom « {name} ».")
        self.storage.write("cinematic", name, new_scene(self.level.name))

    def delete_cinematic(self, name: str) -> None:
        """Remove the file of a scene that nothing plays."""
        for saved in (False, True):
            used = self.cinematic_uses(name, saved)
            if used:
                raise StorageError(f"Encore utilisée dans : {', '.join(used)}." + (
                    " Enregistrez d'abord le niveau." if saved else ""))
        self.storage.delete("cinematic", name)
        self.documents.pop(("cinematic", name), None)

    def scenes_here(self) -> list[str]:
        """Names of the scenes happening in the level opened, those that cannot be read left out."""
        return sorted((name for name, data in self._all("cinematic", False)
                       if data.get("level") == self.level.name and _readable(name, data)), key=str.casefold)

    def scenes_not_saved(self) -> list[str]:
        """Names of the scenes modified."""
        return sorted((name for (kind, name), doc in self.documents.items() if kind == "cinematic" and doc.dirty),
                      key=str.casefold)

    def rename_answer(self, dialogs: set[str], old: str, new: str) -> None:
        """An answer of these dialogs changes its text: the scenes of the level still lead where they did."""
        for name in self.scenes_here():
            data = deepcopy(self.cinematic(name))
            for key in _keys(data):
                answers = key.get("answers", {})
                if key.get("dialog") in dialogs and old in answers:
                    key["answers"] = {new if answer == old else answer: target for answer, target in answers.items()}
            self.set_cinematic(name, data, "Changer une réponse")

    # ----- Level ----- #
    def set_start_cinematic(self, name: str | None) -> None:
        """Choose the scene played when the level starts; None: no scene."""
        if name or self.level.data.get("cinematic"):
            self._set("Changer la cinématique de début", self.level, {"cinematic": name or ""}, "level")

    def cinematic_uses(self, name: str, saved: bool = False) -> list[str]:
        """What plays a scene, ready to be shown."""
        found = [f"le niveau « {level} »" for level, data in self._all("level", saved)
                 if str(data.get("cinematic") or "").casefold() == name.casefold()]
        found += [f"la cinématique « {scene} »" for scene, data in self._all("cinematic", saved)
                  if scene.casefold() != name.casefold() and _readable(scene, data)
                  and any(str((passage.get("next") or {}).get("cinematic")).casefold() == name.casefold()
                          for passage in data["passages"])]
        return list(dict.fromkeys([*found, *self._said_by("cinematic", name, saved)]))

    # ----- Entities ----- #
    def rank_of(self, id: str) -> int | None:
        """The entity called id by the scenes, or None."""
        if id == HERO:
            return PLAYER
        return next((i for i, entity in enumerate(self.entities()) if id and str(entity.get("id") or "") == id), None)

    def id_of(self, index: int) -> str:
        """How scenes call an entity; empty when none has named it."""
        return HERO if index == PLAYER else str(self.entity(index).get("id") or "")

    def track_entity(self, index: int) -> str:
        """How scenes call an entity, which gets an id when it has none."""
        id = self.id_of(index)
        if not id:
            id = self.free_id()
            self._replace("Ajouter à la cinématique", {index: {**self.entity(index), "id": id}})
        return id

    def free_id(self) -> str:
        """The id the next entity named will have."""
        taken = {str(entity.get("id")) for entity in self.entities()} | self._named()
        return f"e{1 + max((int(id[1:]) for id in taken if id[:1] == 'e' and id[1:].isdecimal()), default=0)}"

    def _named(self) -> set[str]:
        """Every id used by the scenes of the level, even of entities that are gone."""
        return {id for name in self.scenes_here() for id in named(self.cinematic(name))}

    def scenes_of_entity(self, index: int) -> list[str]:
        """Names of the scenes using an entity."""
        id = self.id_of(index)
        return [name for name in self.scenes_here() if id in named(self.cinematic(name))] if id else []


# ----- Helpers ----- #
def named(data: dict) -> set[str]:
    """Ids of the entities a scene moves or follows."""
    found = set()
    for passage in data["passages"]:
        for track in passage.get("tracks") or ():
            if track["kind"] == "entity":
                found.add(track["entity"])
            found |= {key["follow"] for key in track.get("keys") or () if key.get("follow")}
    return found


def _keys(data: dict) -> Iterator[dict]:
    """Every key of a scene."""
    for passage in data["passages"]:
        for track in passage.get("tracks") or ():
            yield from track.get("keys") or ()


def check_cinematic(name: str, data: dict) -> None:
    """A scene has the shape the game expects."""
    try:
        parse(name, data)
    except CinematicError as e:
        raise StorageError(str(e)) from e


def _readable(name: str, data: dict) -> bool:
    try:
        parse(name, data)
    except CinematicError:
        return False
    return True
