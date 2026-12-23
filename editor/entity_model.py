# -*- coding: utf-8 -*-

"""
editor.entity_model
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Actions of the EditorModel on the entities of the level and on their types. An entity is known
    by its rank in the level, and the player by PLAYER.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from copy import deepcopy
from math import floor
from typing import Iterable

# import editor
from .documents import Document
from .entity_rules import Point, capabilities, effective, run_speed_for, speed_of, with_capability
from .scripts import Setting, settings
from .storage import StorageError, check_name

PLAYER: int = -1
SIZE: int = 48              # side of an entity whose type cannot be read
NUMBERS: dict[str, tuple[str, ...]] = {
    "Hitbox": ("x", "y", "width", "height"), "Mass": ("value",), "Walk": ("run_speed",)}


# ----- EntityActions class ----- #
class EntityActions:
    """Part of EditorModel."""

    # ----- Reading ----- #
    def entities(self) -> list[dict]:
        """Entities of the level, without the player."""
        return self.level.data.get("entities") or []

    def entity(self, index: int) -> dict:
        """Data of an entity; the player is shown as one."""
        if index == PLAYER:
            return {"name": "player", "sprite": "player", "overrides": self.level.data["player"]}
        return self.entities()[index]

    def blueprint(self, name: str) -> dict:
        """Data of a type, with its changes not saved. StorageError when it cannot be used."""
        doc = self.documents.get(("blueprint", name))
        if doc is not None:
            return doc.data
        if name not in self._types:         # read once: the file may change while it is shown
            data = self.storage.read("blueprint", name)
            check_type(name, data)
            self._types[name] = data
        return self._types[name]

    def type_of(self, index: int) -> dict:
        """Data of the type of an entity, empty when it cannot be used."""
        try:
            return self.blueprint(str(self.entity(index).get("name")))
        except StorageError:
            return {}

    def value(self, index: int, component: str) -> dict:
        """Values of a component of an entity, those of its type included."""
        return effective(self.type_of(index), self.entity(index).get("overrides") or {}, component)

    def hitbox(self, index: int) -> tuple[float, float, float, float]:
        """Centre x, y, then width and height of an entity."""
        entity = self.entity(index)
        box = (entity.get("overrides") or {}).get("Hitbox") or {}
        return box.get("x", 0), box.get("y", 0), *self.size_of(entity)

    def size_of(self, entity: dict) -> tuple[float, float]:
        """Width and height of an entity, in the level or not."""
        try:
            blueprint = self.blueprint(str(entity.get("name")))
        except StorageError:
            blueprint = {}
        box = effective(blueprint, entity.get("overrides") or {}, "Hitbox")
        return box["width"] or SIZE, box["height"] or SIZE

    def sprite(self, index: int) -> str | None:
        """Name of the image of an entity."""
        return self.entity(index).get("sprite", self.type_of(index).get("sprite"))

    def speed(self, index: int) -> float:
        """Full speed of an entity on the ground, in pixels per second."""
        return speed_of(self.value(index, "Walk")["run_speed"], self.value(index, "Mass")["value"])

    def type_speed(self, name: str) -> float:
        """Full speed of a type on the ground, in pixels per second."""
        base = self.blueprint(name)
        return speed_of(effective(base, {}, "Walk")["run_speed"], effective(base, {}, "Mass")["value"])

    def copy_entities(self, indices: Iterable[int]) -> list[dict]:
        """Copies of entities, for paste_entities(); the player is ignored, and scenes keep the original."""
        return [_without_id(deepcopy(self.entity(i))) for i in sorted(indices) if i != PLAYER]

    # ----- Entities ----- #
    def _set_entities(self, label: str, entities: list[dict]) -> None:
        self._set(label, self.level, {"entities": entities}, "level")

    def _replace(self, label: str, new: dict[int, dict]) -> None:
        """Put other entities in the place of some."""
        values = {"entities": [new.get(i, entity) for i, entity in enumerate(self.entities())]}
        if PLAYER in new:
            values["player"] = new[PLAYER]["overrides"]
        self._set(label, self.level, values, "level")

    def add_entity(self, type_name: str, x: float, y: float) -> int:
        """Add an entity with its centre at a point; returns its rank."""
        entity = {"name": type_name, "overrides": {"Hitbox": _place(x, y)}}
        self._set_entities("Ajouter une entite", [*self.entities(), entity])
        return len(self.entities()) - 1

    def move_entities(self, moves: dict[int, Point]) -> None:
        """Put the centre of each entity at a point."""
        new = {}
        for index, point in moves.items():
            entity = self.entity(index)
            overrides = entity.get("overrides") or {}
            box = {**(overrides.get("Hitbox") or {}), **_place(*point)}
            new[index] = {**entity, "overrides": {**overrides, "Hitbox": box}}
        self._replace("Deplacer le joueur" if list(moves) == [PLAYER] else "Deplacer", new)

    def remove_entities(self, indices: Iterable[int]) -> None:
        """Remove entities; the player is ignored."""
        gone, all = set(indices), self.entities()
        ids = {str(all[i].get("id")) for i in gone if 0 <= i < len(all) and all[i].get("id")}
        self._set_entities("Supprimer", self._without_links([e for i, e in enumerate(all) if i not in gone], ids))

    def paste_entities(self, entries: list[dict], dx: float, dy: float,
                       label: str = "Coller") -> list[int]:
        """Add copies of entities, moved by (dx, dy); returns their ranks."""
        new = [_without_id(deepcopy(entry)) for entry in entries]
        for entity in new:
            box = entity.setdefault("overrides", {}).setdefault("Hitbox", {})
            box.update(_place(box.get("x", 0) + dx, box.get("y", 0) + dy))
        first = len(self.entities())
        self._set_entities(label, [*self.entities(), *new])
        return list(range(first, first + len(new)))

    def set_values(self, index: int, parts: dict[str, dict], label: str) -> None:
        """
        Set values of components. Those equal to the ones of the type, or None, are removed:
        the entity then follows its type.
        """
        entity, base = self.entity(index), self.type_of(index)
        overrides = dict(entity.get("overrides") or {})
        for component, values in parts.items():
            default = effective(base, {}, component)
            own = {**(overrides.get(component) or {}), **values}
            for key, value in values.items():
                if value is None or (key in default and default[key] == value
                                     and key not in ("x", "y")):
                    del own[key]
            overrides.pop(component, None)
            if own:
                overrides[component] = own
        self._replace(label, {index: {**entity, "overrides": overrides}})

    def set_size(self, index: int, width: float | None, height: float | None) -> None:
        """Change the size of an entity, its feet staying where they are; None: as its type."""
        _, y, _, old = self.hitbox(index)
        default = effective(self.type_of(index), {}, "Hitbox")["height"] or SIZE
        top = y + (old - (default if height is None else height)) / 2
        self.set_values(index, {"Hitbox": {"y": floor(top), "width": width, "height": height}},
                        "Changer la taille de l'entite")

    def set_weight(self, index: int, mass: float | None) -> None:
        """Change the weight of an entity, which keeps its speed; None: as its type."""
        base = self.type_of(index)
        new = effective(base, {}, "Mass")["value"] if mass is None else mass
        parts = {"Mass": {"value": mass}}
        if "walk" in capabilities(base):
            parts["Walk"] = {"run_speed": _run_speed(self.speed(index), new)}
        self.set_values(index, parts, "Changer le poids")

    def set_speed(self, index: int, speed: float) -> None:
        """Change the speed of an entity on the ground, in pixels per second."""
        run = _run_speed(speed, self.value(index, "Mass")["value"])
        self.set_values(index, {"Walk": {"run_speed": run}}, "Changer la vitesse")

    def set_sprite(self, index: int, name: str | None) -> None:
        """Change the image of an entity; None: no image."""
        if name == self.type_of(index).get("sprite"):
            self.reset_sprite(index)
        else:
            self._replace("Changer l'image", {index: {**self.entity(index), "sprite": name}})

    def reset_sprite(self, index: int) -> None:
        """Give an entity the image of its type."""
        entity = {key: value for key, value in self.entity(index).items() if key != "sprite"}
        self._replace("Changer l'image", {index: entity})

    def set_entity_type(self, index: int, name: str) -> None:
        """Change the type of an entity, which keeps its own values."""
        self._replace("Changer le type", {index: {**self.entity(index), "name": name}})

    # ----- Behaviour ----- #
    def _behaviour(self, ai: dict) -> tuple[str | None, dict]:
        """(script, all its settings) of the values of a component AI; (None, {}) when it has none."""
        script = ai.get("script")
        if ai.get("name") != "AIPageLogic" or not script:
            return None, {}
        return script, {**self._defaults(script), **(ai.get("args") or {})}

    def script_settings(self, script: str) -> list[Setting]:
        """Settings of a script, none when it cannot be read."""
        try:
            return settings(self.text("ai_script", script))
        except StorageError:
            return []

    def _defaults(self, script: str) -> dict:
        return {s.name: s.default for s in self.script_settings(script) if s.default is not None}

    def behaviour(self, index: int) -> tuple[str | None, dict]:
        """Script an entity runs, and the values of its settings."""
        if "behaviour" not in capabilities(self.type_of(index)):
            return None, {}
        return self._behaviour(self.value(index, "AI"))

    def type_behaviour(self, name: str) -> tuple[str | None, dict]:
        """Script the entities of a type run unless they have their own."""
        return self._behaviour(effective(self.blueprint(name), {}, "AI"))

    def set_behaviour(self, index: int, script: str | None) -> None:
        """Change the script of an entity; the values that the new one knows too are kept."""
        base = effective(self.type_of(index), {}, "AI")
        if script is None:
            own = {} if base.get("name", "Idle") == "Idle" else {"name": "Idle"}
        else:
            same, values = self._behaviour(base)
            known = {**(values if same == script else {}), **self.behaviour(index)[1]}
            own = self._own_behaviour(base, script, self._kept(script, known))
        self._store_behaviour(index, own, "Changer le comportement")

    def set_arguments(self, index: int, values: dict, label: str = "Regler le comportement") -> None:
        """Change settings of the script of an entity."""
        script, args = self.behaviour(index)
        if script is not None:
            base = effective(self.type_of(index), {}, "AI")
            self._store_behaviour(index, self._own_behaviour(base, script, {**args, **values}), label)

    def reset_behaviour(self, index: int) -> None:
        """Give an entity the behaviour of its type."""
        self._store_behaviour(index, {}, "Changer le comportement")

    def _store_behaviour(self, index: int, own: dict, label: str) -> None:
        entity = self.entity(index)
        overrides = {k: v for k, v in (entity.get("overrides") or {}).items() if k != "AI"}
        if own:
            overrides["AI"] = own
        self._replace(label, {index: {**entity, "overrides": overrides}})

    def _own_behaviour(self, base: dict, script: str, args: dict) -> dict:
        """What an entity stores to run a script when its type has base."""
        own = {}
        if base.get("name") != "AIPageLogic":
            own["name"] = "AIPageLogic"
        if base.get("script") != script:
            own["script"] = script
        if self._behaviour(base) != (script, args):
            own["args"] = args              # all of them: the game does not mix them with the type's
        return own

    def _kept(self, script: str, values: dict) -> dict:
        """Settings of a script: these values when they suit it, or its own."""
        kept = {s.name: values[s.name] if s.accepts(values.get(s.name)) else s.default
                for s in self.script_settings(script)}
        return {name: value for name, value in kept.items() if value is not None}

    def set_type_behaviour(self, name: str, script: str | None) -> None:
        """Change the script of a type."""
        ai = {"name": "Idle"}
        if script is not None:
            args = self._kept(script, self.type_behaviour(name)[1])
            ai = {"name": "AIPageLogic", "script": script, "args": self._chosen(script, args)}
        self._store_type_behaviour(name, ai, "Changer le comportement du type")

    def set_type_arguments(self, name: str, values: dict) -> None:
        """Change settings of the script of a type."""
        script, args = self.type_behaviour(name)
        if script is not None:
            ai = {**effective(self.blueprint(name), {}, "AI"),
                  "args": self._chosen(script, {**args, **values})}
            self._store_type_behaviour(name, ai, "Regler le comportement du type")

    def _chosen(self, script: str, args: dict) -> dict:
        """The settings that differ from those written in the script."""
        defaults = self._defaults(script)
        return {k: v for k, v in args.items() if k not in defaults or defaults[k] != v}

    def _store_type_behaviour(self, name: str, ai: dict, label: str) -> None:
        overrides = self.blueprint(name).get("overrides") or {}
        self.edit_type(name, {"overrides": {**overrides, "AI": ai}}, label)

    # ----- Types ----- #
    def edit_type(self, name: str, values: dict, label: str) -> None:
        """Set keys of the data of a type; saved with the level."""
        key = ("blueprint", name)
        if key not in self.documents:
            self.documents[key] = Document("blueprint", name, deepcopy(self.blueprint(name)))
        self._set(label, self.documents[key], values, "type")

    def set_type_values(self, name: str, parts: dict[str, dict], label: str) -> None:
        """Set values of components of a type; None removes one."""
        overrides = dict(self.blueprint(name).get("overrides") or {})
        for component, values in parts.items():
            merged = {**(overrides.get(component) or {}), **values}
            overrides[component] = {key: v for key, v in merged.items() if v is not None}
        self.edit_type(name, {"overrides": overrides}, label)

    def set_type_size(self, name: str, width: float, height: float) -> None:
        """Change the size of a type; the feet of its entities of this level stay where they are."""
        label = "Changer la taille du type"
        old = {i: self.hitbox(i) for i in self._entities_of(name)}
        self.history.begin(label)
        try:
            self.set_type_values(name, {"Hitbox": {"width": width, "height": height}}, label)
            moves = {i: (x, y + (before - self.hitbox(i)[3]) / 2)
                     for i, (x, y, _, before) in old.items() if self.hitbox(i)[3] != before}
            if moves:
                self.move_entities(moves)
        finally:
            self.history.end()

    def set_type_weight(self, name: str, mass: float) -> None:
        """Change the weight of a type, which keeps its speed."""
        parts = {"Mass": {"value": mass}}
        if "walk" in capabilities(self.blueprint(name)):
            parts["Walk"] = {"run_speed": _run_speed(self.type_speed(name), mass)}
        self._set_type_speed(name, parts, "Changer le poids du type")

    def set_type_speed(self, name: str, speed: float) -> None:
        """Change the speed of a type on the ground, in pixels per second."""
        run = _run_speed(speed, effective(self.blueprint(name), {}, "Mass")["value"])
        self._set_type_speed(name, {"Walk": {"run_speed": run}}, "Changer la vitesse du type")

    def _set_type_speed(self, name: str, parts: dict[str, dict], label: str) -> None:
        """
        Set values of a type that change its speed or what a speed is stored as. In this level, an
        entity with a speed of its own keeps it, and the others follow the type whatever they weigh.
        """
        old, speeds = self.type_speed(name), {i: self.speed(i) for i in self._entities_of(name)}
        self.history.begin(label)
        try:
            self.set_type_values(name, parts, label)
            for index, speed in speeds.items():
                wanted = self.type_speed(name) if abs(speed - old) < 0.01 else speed
                if abs(self.speed(index) - wanted) >= 0.01:
                    run = _run_speed(wanted, self.value(index, "Mass")["value"])
                    self.set_values(index, {"Walk": {"run_speed": run}}, label)
        finally:
            self.history.end()

    def _entities_of(self, name: str) -> list[int]:
        """Entities of a type in this level, PLAYER included."""
        return [i for i in range(PLAYER, len(self.entities()))
                if str(self.entity(i).get("name")).casefold() == name.casefold()]

    def set_capability(self, name: str, capability: str, on: bool) -> None:
        """Add or remove a capability of a type."""
        data = with_capability(self.blueprint(name), capability, on)
        values = {key: data[key] for key in ("components", "overrides") if key in data}
        self.edit_type(name, values, "Changer les capacites")

    def create_type(self, source: str, name: str, behaviour: bool = False) -> None:
        """
        Write a new type, copied from another one as it is shown now. behaviour: also able to
        have one. Not undone: it is a file, like a duplicated level.
        """
        reason = check_name(name)
        if reason:
            raise StorageError(reason)
        if self.storage.exists("blueprint", name):
            raise StorageError(f"Un type porte deja le nom « {name} ».")
        data = {"label": name, **deepcopy(self.blueprint(source))}
        data["label"] = name
        # only one entity is played, and followed by the camera
        data["components"] = [c for c in data["components"] if c not in ("Controlled", "CameraFollow")]
        if behaviour:
            data = with_capability(data, "behaviour", True)
        self.storage.write("blueprint", name, data)
        self._types.pop(name, None)

    def delete_type(self, name: str) -> None:
        """Remove the file of a type nobody uses."""
        if name == "player":
            raise StorageError("Le type du joueur est necessaire au jeu.")
        uses = self.type_uses(name)
        if uses:
            raise StorageError(f"Ce type est utilise dans : {', '.join(uses)}.")
        if self.level.name in self.storage.type_uses(name):
            raise StorageError("Ce type est encore utilise par ce niveau tel qu'il est enregistre : "
                               "enregistrez d'abord le niveau.")
        self.storage.delete("blueprint", name)
        self.documents.pop(("blueprint", name), None)
        self._types.pop(name, None)

    def type_uses(self, name: str) -> dict[str, int]:
        """How many entities of each level are of a type, the level opened as it is now."""
        uses = self.storage.type_uses(name)
        uses.pop(self.level.name, None)
        count = sum(str(e.get("name")).casefold() == name.casefold() for e in self.entities())
        if count:
            uses[self.level.name] = count
        return dict(sorted(uses.items(), key=lambda item: item[0].casefold()))


# ----- Helpers ----- #
def check_type(name: str, data: dict) -> None:
    """The parts of a type that the editor reads have the expected shape."""
    components, overrides = data.get("components", []), data.get("overrides") or {}
    good = (isinstance(components, list) and all(isinstance(c, str) for c in components)
            and isinstance(overrides, dict)
            and all(isinstance(values, dict) for values in overrides.values())
            and all(isinstance(overrides.get(component, {}).get(key, 0), (int, float))
                    for component, keys in NUMBERS.items() for key in keys)
            and isinstance((overrides.get("AI") or {}).get("args") or {}, dict)
            and all(isinstance(data.get(key) or "", str) for key in ("sprite", "label")))
    if not good:
        raise StorageError(f"Le type d'entite « {name} » est abime : contenu inattendu.")


def _place(x: float, y: float) -> dict[str, int]:
    """Position on whole pixels, never lower: the feet stay out of the floor."""
    return {"x": round(x), "y": floor(y)}


def _run_speed(speed: float, mass: float) -> float:
    run = run_speed_for(speed, mass)
    return int(run) if run == int(run) else run


def _without_id(entity: dict) -> dict:
    entity.pop("id", None)
    return entity
