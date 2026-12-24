# -*- coding: utf-8 -*-

"""
editor.validation
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Problems of the level being edited: what would prevent the game from running it, and what is
    probably a mistake.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from dataclasses import dataclass
from os.path import basename
from pathlib import PurePath
from typing import Callable, Iterable, Iterator

# import game_libs
from game_libs import config
from game_libs.dialog.parser import ChoiceBlock, DialogError, parse_dialog_blocks
from game_libs.dialog.runtime import MAX_ANSWERS, MAX_LINES, MAX_ROWS
from game_libs.ecs_core.ai.vocabulary import IDLE_STATES
from game_libs.reading import HINT
from game_libs.spawning import PLAYERS

# import editor
from .block_edits import Path, path_of
from .blocks import Condition, Script, Unreadable, conditions, read, walk
from .entity_rules import CAPABILITIES, capabilities, display_name, effective
from .model import PLAYER, Document, EditorModel, tile_size
from .scene_checks import SOUNDS, check_levels, check_scene
from .script_model import CHANGES
from .scripts import Needs, ScriptError, linked, needs, points, settings, switches
from .sentences import block_text, condition_words, incomplete
from .speech import Speech, answers_in, finder, gotos, paragraphs, read as read_speeches
from .storage import StorageError

Point = tuple[float, float]


@dataclass(frozen=True)
class Problem:
    """Something wrong in the level."""
    blocking: bool                      # the game could not run the level
    message: str
    position: Point | None = None       # point of the level to show
    entity: int | None = None           # rank of the entity concerned, or PLAYER
    script: tuple[str, Path] | None = None          # behaviour, and its block or situation
    dialog: tuple[str, str] | None = None           # file, dialog
    scene: tuple[str, float] | None = None          # scene, and its instant
    passage: str = ""                               # of this scene


def quoted(names: Iterable[str]) -> str:
    """Names in a sentence."""
    return ", ".join(f"« {name} »" for name in names)


def check(model: EditorModel, opened: str | None = None, rows: Callable[[str], int] | None = None,
          scene: str | None = None, scenes: bool = True,
          answer_rows: Callable[[str], int] | None = None) -> list[Problem]:
    """
    Problems of the level opened, the blocking ones first. opened, scene: a behaviour and a scene
    to check even if nothing uses them. rows: how many lines of the box of the game a text takes.
    scenes: False: they will not be played, whatever is wrong with them. answer_rows: as rows, for
    an answer.
    """
    problems = _Checker(model, rows or (lambda text: text.count("\n") + 1), scenes,
                        answer_rows or (lambda text: 1)).run(opened, scene)
    found: dict[object, Problem] = {}
    for problem in sorted(problems, key=lambda p: not p.blocking):
        # what is wrong in a dialog is said once, whoever says it
        found.setdefault((problem.message, problem.dialog) if problem.dialog else problem, problem)
    return list(found.values())


# ----- _Checker class ----- #
def asks_action(condition: Condition) -> bool:
    """A condition is about the Action key."""
    return any(one.type == "action_pressed" for one in conditions(condition))


def _awaits(condition: Condition) -> bool:
    return any(one.type == "signal" for one in conditions(condition))


def _covered(script: Script) -> int | None:
    """The first situation that never comes, because one above is always true."""
    always = gone = False
    for rank, situation in enumerate(script.situations):
        if always or gone and not _awaits(situation.condition):
            return rank
        if situation.condition.type == "True":
            # one that has vanished only listens to signals
            gone = any(block.cmd == "vanish" for block in walk(situation.blocks))
            always = not gone
    return None


def _states(script: Script) -> Iterator[tuple[str, str, Path]]:
    """Each state that a behaviour looks at or changes: the state, the sentence, and where it is."""
    for rank, situation in enumerate(script.situations):
        looked = [(situation.condition, (rank,))]
        for block in walk(situation.blocks):
            path = path_of(script, block)
            if block.cmd == "change_state":
                yield str(block.params.get("flag")), block_text(block, script.args), path
            elif block.condition is not None:
                looked.append((block.condition, path))
        for condition, path in looked:
            for one in conditions(condition):
                if one.type == "has_flag":
                    yield str(one.params.get("flag")), condition_words(one, script.args), path


class _Checker:
    """One check of a level; files are read once."""

    def __init__(self, model: EditorModel, rows: Callable[[str], int], scenes: bool,
                 answer_rows: Callable[[str], int]) -> None:
        self.model, self.storage, self.rows, self.scenes = model, model.storage, rows, scenes
        self.answer_rows = answer_rows
        self._said: set[tuple[str, str, bool]] = set()      # dialogs already checked: (where, name, in a scene)
        self._read_texts: set[tuple[str, str]] = set()      # those whose texts have been looked at
        self._speeches: dict[str, list[Speech] | None] = {}
        self._scenes: set[str] = set()          # scenes already checked
        self.rings: set[frozenset[str]] = set()             # scenes going round, already said
        self._broken: dict[str, bool] = {}      # behaviours already checked -> the game cannot read them
        self.problems: list[Problem] = []
        self._run: list[tuple[int, str, str, dict, _Found]] = []    # entities with a script: name shown, text, settings
        self._given: list[tuple[str, str]] = []             # objects, by the entities of the level
        self._taken: list[tuple[str, str, str, _Found]] = []
        self._signals: list[tuple[int, str, Needs, _Found]] = []    # who may send or wait for some
        self._titles: set[str] = set()          # of the story objects of the level
        self._files: dict[tuple[str, str], dict | str] = {}
        self._scripts: dict[tuple[str, str], Needs | None] = {}
        self._lists: dict[str, list[str]] = {}
        self._flags: dict[str, list[tuple[str, str, Path]]] = {}    # what behaviours say about states
        self._tilesets: dict[str, dict] = {}    # those that can be used

    def run(self, opened: str | None, scene: str | None) -> list[Problem]:
        """Every problem, in the order they are found."""
        tilemap = self.model.map
        tiles = self._map(tilemap)
        self._backgrounds(tilemap)
        self._sounds(tilemap.data)
        for index in (PLAYER, *range(len(self.model.entities()))):
            self._entity(index, tiles)
        self._devices()
        self._unheard()
        if opened is not None and opened not in self._broken:
            self._opened(opened)
        first = self.model.level.data.get("cinematic")
        self._scene(first, None)
        if self.scenes and first:
            check_levels(self, lambda t: _Found(self, None, None, (first, t), ""))
        if scene in self.names("cinematic"):
            self._scene(scene, None, used=False)
        others = self.model.shared_with()
        if others:
            self._warn(f"La carte sert aussi a {quoted(others)} : la modifier y change aussi le "
                       "decor.")
        return self.problems

    def _block(self, message: str, position: Point | None = None) -> None:
        self.problems.append(Problem(True, message, position))

    def _warn(self, message: str, position: Point | None = None) -> None:
        self.problems.append(Problem(False, message, position))

    def _read(self, kind: str, name: str, found: _Found | None = None) -> dict | None:
        """Content of a file, or None after having said what is wrong with it."""
        key = (kind, name)
        if key not in self._files:
            try:
                self._files[key] = ({"text": self.model.text(kind, name)} if kind in CHANGES
                                    else self.storage.read(kind, name))
            except StorageError as e:
                self._files[key] = str(e)
        content = self._files[key]
        if isinstance(content, str):
            (found.block if found else self._block)(content)
            return None
        return content

    # ----- Maps ----- #
    def _map(self, doc: Document) -> list[dict] | None:
        """Check a map; returns the tiles of its tileset when they can be used."""
        own = doc is self.model.map
        name, (width, height), rows = doc.data["tileset"], doc.data["size"], doc.data["tiles"]
        place = "" if own else f" de la carte de fond « {doc.name} »"
        if len(rows) != height or any(len(row) != width for row in rows):
            self._block(f"La taille{place or ' de la carte'} ne correspond pas a ses tuiles : "
                        "changez sa taille dans les reglages pour la corriger.")
        tileset = self._read("tileset", name)
        if tileset is None:
            return None
        tiles, files = tileset.get("tiles"), tileset.get("files")
        if not (isinstance(tiles, list) and isinstance(files, list)
                and all(isinstance(tile, dict) for tile in tiles)):
            self._block(f"Le jeu de tuiles « {name} » est abime.")
            return None
        if len(rows) == height and all(len(row) == width for row in rows):
            self._tilesets[name] = tileset
        for file in files:
            if not self._exists(config.TILESET_GRAPHICS_FOLDER, str(file)):
                self._block(f"L'image « {file} » du jeu de tuiles « {name} » est introuvable.")
        wrong = next(((x, y) for y, row in enumerate(rows)
                      if row and (max(row) >= len(tiles) or min(row) < -1)
                      for x, tile in enumerate(row) if not -1 <= tile < len(tiles)), None)
        if wrong:
            ts = tile_size(tileset)
            self._block(f"Une tuile du decor{place} n'existe pas dans « {name} ».",
                        ((wrong[0] + 0.5) * ts, (wrong[1] + 0.5) * ts) if own else None)
        return tiles

    def _exists(self, folder: str, name: str) -> bool:
        return (self.storage.root / folder / name).is_file()

    def _backgrounds(self, tilemap: Document) -> None:
        for layer in tilemap.data["parallax"]:
            kind = layer.get("type")
            if kind == "img" and isinstance(layer.get("path"), str):
                if not self._exists("", layer["path"]):
                    self._block(f"L'image de fond « {basename(layer['path'])} » est introuvable.")
            elif kind == "tilemap" and isinstance(layer.get("name"), str):
                self._background_map(layer["name"], tilemap.name)
            else:
                self._block("Un fond est abime : retirez-le de la liste.")

    def _background_map(self, name: str, shown_by: str) -> None:
        doc = self.model.documents.get(("tilemap", name))
        if doc is None:
            self._block(f"La carte de fond « {name} » est introuvable ou abimee.")
            return
        try:
            loops = self.model.reaches(name, shown_by)
        except StorageError as e:
            self._block(str(e))
            return
        if loops:
            self._block(f"La carte de fond « {name} » s'affiche elle-meme, en boucle.")
        elif doc is not self.model.map:
            self._map(doc)
            others = self.model.other_users(name) if doc.dirty else ()
            if others:
                self._warn(f"Le fond « {name} » que vous avez modifie sert aussi a {quoted(others)}.")

    def _sounds(self, data: dict) -> None:
        for category, what in (("bgm", "La musique"), ("bgs", "L'ambiance sonore")):
            name = data.get(category)
            if name and name not in [PurePath(path).stem for path in self.storage.files(category)]:
                self._warn(f"{what} « {name} » est introuvable.")

    # ----- Entities ----- #
    def _entity(self, index: int, tiles: list[dict] | None) -> None:
        entity = self.model.entity(index)
        box = self.model.hitbox(index)
        position, name = box[:2], str(entity.get("name"))
        found = _Found(self, position, index)
        try:
            blueprint = self.model.blueprint(name)
        except StorageError as e:
            found.block(str(e))
            return
        sprite = entity.get("sprite", blueprint.get("sprite"))
        if sprite:
            self._sprite(str(sprite), found)
        shown = f"« {display_name(name, blueprint)} »"
        if "AI" in blueprint.get("components", ()):
            self._behaviour(effective(blueprint, entity.get("overrides") or {}, "AI"),
                            capabilities(blueprint), shown, found, tiles, frozenset(blueprint["components"]), sprite)
        if "Exit" in blueprint.get("components", ()):
            level = str(effective(blueprint, entity.get("overrides") or {}, "Exit")["level"])
            if level and level not in self.names("level"):
                found.warn(f"{shown} mene au niveau « {level} », qui est introuvable.")
        if tiles is not None:
            self._place("Le joueur" if index == PLAYER else shown, box, found, tiles)

    def _devices(self) -> None:
        """What waits for mechanisms has some, a mechanism is of use, and an object taken can be found."""
        model = self.model
        useful = {model.id_of(index) for index, _, text, _, _ in self._run if switches(text)} - {""}
        waited: set[str] = set()
        for _, shown, text, args, found in self._run:
            setting = linked(text)
            if setting:
                ids = str(args.get(setting) or "").split()
                waited.update(ids)
                if not ids:
                    found.warn(f"{shown} n'est relie a aucun mecanisme : choisissez un levier ou une plaque.")
                elif not useful.issuperset(ids):
                    found.warn(f"{shown} est relie a un mecanisme qui n'existe plus.")
        texts = [content["text"].replace(" ", "") for (kind, _), content in self._files.items()
                 if kind == "ai_script" and isinstance(content, dict)]
        for index, shown, text, _, found in self._run:
            id = model.id_of(index)
            if switches(text) and (not id or id not in waited and not any(f"device_active({id})" in one for one in texts)):
                found.warn(f"{shown} n'est relie a rien.")
        left = list(self._given)
        for item, look, shown, found in self._taken:        # each one is used once
            if (item, look) in left:
                left.remove((item, look))
            else:
                found.warn(f"Il manque l'objet « {item} {look} » pour {shown}.")

    def _unheard(self) -> None:
        """A signal is sent by one, and heard by another."""
        children = self._children()
        for rank, shown, needed, found in self._signals:
            others = children + [other for index, _, other, _ in self._signals if index != rank]
            for name in sorted(needed.sends):
                if not any(name in other.waits for other in others):
                    found.warn(f"Personne n'attend le signal « {name} ».")
            for name in sorted(needed.waits):
                if not any(name in other.sends for other in others):
                    found.warn(f"Personne n'envoie le signal « {name} ».")
            for name in sorted(needed.covered):
                found.warn(f"Une situation « toujours » empeche {shown} de recevoir le signal « {name} » : "
                           "placez-la plus bas.")

    def _written(self, needed: Needs, shown: str, found: _Found) -> None:
        """What an entity gives to read is there, and can be shown."""
        for text, hint in needed.reads:
            if not text:
                found.warn(f"Le texte de {shown} est vide : la touche Action n'ouvrira rien.")
            if len(hint) > HINT:
                found.warn(f"L'indice de {shown} est trop long : Sora n'en verra que les {HINT} premiers caracteres.")
        for title, text in needed.collects:
            if not title:
                found.warn(f"{shown} n'a pas de titre : il n'ira pas dans le carnet.")
            elif not text:
                found.warn(f"Le texte de l'objet d'histoire « {title} » est vide.")
            if title and title in self._titles:
                found.warn(f"Deux objets d'histoire s'appellent « {title} » : le carnet n'en garderait qu'un.")
            self._titles.add(title)

    def _sprite(self, name: str, found: _Found) -> None:
        sheet = self._read("spritesheet", name, found)
        if sheet is not None and not self._exists(config.SPRITES_FOLDER, str(sheet.get("image"))):
            found.block(f"L'image de l'apparence « {name} » est introuvable.")

    def _behaviour(self, ai: dict, able: set[str], shown: str, found: _Found,
                   tiles: list[dict] | None, parts: frozenset[str], sprite: str | None) -> None:
        name = ai.get("script")
        if ai.get("name", "Idle") == "Idle":
            return
        if ai["name"] != "AIPageLogic" or not name:
            found.block(f"Le comportement de {shown} n'est pas utilisable : choisissez-en un autre.")
            return
        script = self._read("ai_script", str(name), found)
        if script is None:
            return
        broken = self._script(str(name), script["text"], found)
        args = ai.get("args") or {}
        places = {end: label for x, y, label in points(script["text"]) for end in (x, y)}
        for setting in settings(script["text"]):
            if args.get(setting.name, setting.default) is None and setting.type not in ("devices", "words"):
                asked = places.get(setting.name, setting.text)
                found.block(f"Donnez une valeur a « {asked} » pour {shown}.")
                return
        said = self.model.script_label(str(name))
        needed = self._needs(str(name), script["text"], args)
        if needed is None and broken:
            return
        if needed is None:
            found.block(f"Le comportement « {said} » de {shown} est illisible.")
            return
        if found.entity is not None and found.entity != PLAYER:
            self._run.append((found.entity, shown, script["text"], args, found))
            self._given.extend(needed.gives)
            self._taken.extend((*one, shown, found) for one in needed.takes)
            self._written(needed, shown, found)
            self._signals.append((found.entity, shown, needed, found))
        for capability, verb in (("walk", "se deplace"), ("jump", "saute"), ("slide", "coulisse")):
            if capability in needed.capabilities - able and not (capability == "walk" and "fly" in able):
                found.block(f"{shown} {verb}, mais son type n'a pas « {CAPABILITIES[capability]} ».")
        if "State" not in parts:
            for _, words, _ in self._states(str(name), script["text"])[:1]:
                found.warn(f"{shown} n'a pas d'etats : « {words} » n'y fait rien.")
        if "face_player" in needed.commands and "XDirection" not in parts:
            found.warn(f"{shown} ne peut pas se tourner.")
        if "set_pace" in needed.commands and not parts & {"Walk", "Fly"}:
            found.warn(f"{shown} ne marche ni ne vole : sa vitesse ne change pas.")
        for image in sorted(needed.images):
            if image in self.names("spritesheet"):
                self._sprite(image, found)
            else:
                found.warn(f"L'image « {image} » est introuvable.")
        self._looks(needed, sprite, found)
        self._made(needed, found)
        for unknown in sorted(needed.unknown):
            found.block(f"Le comportement « {said} » utilise une action inconnue : {unknown}.")
        if needed.deaf:
            found.warn(f"{shown} ne repondra jamais a la touche Action : sa distance doit etre plus grande que 0.")
        for dialog in sorted(needed.dialogs):
            self.dialog(dialog, found, str(name))
        for scene in sorted(needed.cinematics):
            self._scene(scene, found.entity)
        for sound in sorted(needed.sounds - set(self.names("se"))):
            found.warn(f"Le son « {sound} » est introuvable.")
        for level in sorted(needed.levels - set(self.names("level")) - {self.model.level.name}):
            found.warn(f"{shown} envoie le joueur au niveau « {level} », qui est introuvable.")
        for point in needed.destinations if tiles is not None else ():
            where = self._wrong_place(*point, 0, 0, tiles)
            if where:
                _Found(self, point, found.entity).warn(f"Une destination de {shown} est {where}.")

    def _looks(self, needed: Needs, sprite: str | None, found: _Found) -> None:
        """Each look that a script shows is in one of the images its entity may have. A row given by its number passes."""
        asked = sorted(look for look in needed.looks if not look.isdecimal())
        if not asked:
            return
        known: set[str] = set()
        for image in {*needed.images, *([str(sprite)] if sprite else [])}:
            try:
                known.update(map(str, self.model.storage.read("spritesheet", image).get("looks") or ()))
            except StorageError:                        # already told
                return
        for look in asked if sprite or needed.images else ():
            if look not in known:
                found.warn(f"L'apparence « {look} » n'est dans aucune image de cette entite.")

    def _made(self, needed: Needs, found: _Found) -> None:
        """The types of what a script makes are there, and can be launched if it does."""
        for kind in sorted(needed.makes):
            try:
                blueprint = self.model.blueprint(kind)
            except StorageError:
                found.warn(f"Le type « {kind} » est introuvable.")
                continue
            shown, parts = f"« {display_name(kind, blueprint)} »", blueprint.get("components", ())
            if kind in PLAYERS:
                found.warn(f"{shown} ne peut pas etre cree.")
            elif kind in needed.launches and "Fly" in parts:
                found.warn(f"{shown} vole : il ne peut pas etre lance.")
            elif kind in needed.launches and "Velocity" not in parts:
                found.warn(f"{shown} n'a pas de vitesse : il ne peut pas etre lance.")

    def _children(self) -> list[Needs]:
        """What the entities that the scripts of the level make ask for, and those that these make."""
        asked, seen, found = [needed for _, _, needed, _ in self._signals], set(), []
        for needed in asked:                            # it grows meanwhile
            for kind in needed.makes - seen:
                seen.add(kind)
                try:
                    blueprint = self.model.blueprint(kind)
                    ai = effective(blueprint, {}, "AI")
                    if "AI" not in blueprint.get("components", ()) or not ai.get("script"):
                        continue
                    own = self._needs(ai["script"], self.model.text("ai_script", ai["script"]), ai.get("args") or {})
                except StorageError:
                    continue
                if own is not None:
                    asked.append(own)
                    found.append(own)
        return found

    # ----- Scripts ----- #
    def _opened(self, name: str) -> None:
        """Check a behaviour that no entity has: nothing of it stops the level."""
        try:
            text = self.model.text("ai_script", name)
        except StorageError:
            return
        found = _Found(self, None, None)
        found.block = found.warn
        self._script(name, text, found)

    def _script(self, name: str, text: str, found: _Found) -> bool:
        """Check what a behaviour says, once whoever has it; True when the game cannot read it."""
        if name not in self._broken:
            self._broken[name] = self._read_script(name, text, found)
        return self._broken[name]

    def _read_script(self, name: str, text: str, found: _Found) -> bool:
        said = f"« {self.model.script_label(name)} »"
        try:
            script = read(text)
        except Unreadable as e:
            try:
                needs(text, {})
            except ScriptError:
                found.block(f"Le comportement {said} est illisible a la {e}", script=(name, ()))
                return True
            return False
        self._blocks(name, said, script, found)
        return False

    def _states(self, name: str, text: str) -> list[tuple[str, str, Path]]:
        """What a behaviour says about states: the state, the sentence, and where it is."""
        if name not in self._flags:
            try:
                self._flags[name] = list(_states(read(text)))
            except Unreadable:
                self._flags[name] = []
        return self._flags[name]

    def _blocks(self, name: str, said: str, script: Script, found: _Found) -> None:
        lost = _covered(script)
        if lost is not None:
            found.warn(f"Dans {said}, une situation placee apres « toujours » ne servira jamais.",
                       script=(name, (lost,)))
        told: set[str] = set()
        for state, _, path in _states(script):
            if state in IDLE_STATES and state not in told:
                told.add(state)
                found.warn(f"L'etat « {state} » n'a aucun effet.", script=(name, path))
        for situation in script.situations:
            answers = asks_action(situation.condition)
            for block in walk(situation.blocks):
                if block.condition is not None and not answers and asks_action(block.condition):
                    found.warn(f"Dans {said}, « le joueur appuie sur Action » ne se declenche pas dans un « Si » : "
                               "mettez-la dans une situation (« Quand… »).", script=(name, path_of(script, block)))
                if block.condition is not None and _awaits(block.condition):
                    found.warn("Un signal ne se recoit que dans une situation.", script=(name, path_of(script, block)))
                if incomplete(block):
                    found.block(f"Dans {said}, « {block_text(block, script.args)} » attend une valeur.",
                                script=(name, path_of(script, block)))

    # ----- Scenes ----- #
    def next_scene(self, name: str, used: bool) -> None:
        """Check a scene that another one goes on with."""
        self._scene(name, None, used)

    def _scene(self, name: str | None, entity: int | None, used: bool = True) -> None:
        """Check a scene, once. entity: the one that plays it. used: False: nothing stops the level."""
        if not self.scenes or not name or name in self._scenes:
            return
        self._scenes.add(name)
        if name not in self.names("cinematic"):
            _Found(self, None, entity).block(f"La cinematique « {name} » est introuvable.")
            return

        def at(t: float, position: Point | None = None, passage: str = "") -> _Found:
            found = _Found(self, position, None, (name, t), passage)
            if not used:
                found.block = found.warn
            return found
        check_scene(self, name, at, used)

    # ----- Dialogs ----- #
    def dialog(self, name: str, found: _Found, script: str | None = None) -> None:
        """Check a dialog that something says. script: the behaviour, when it is not a scene."""
        if name in self.names("dialog"):
            self._dialog(name, found, script)
        else:
            found.block(f"Le dialogue « {name} » est introuvable.")

    def finder(self, name: str) -> finder:
        """What follows a dialog as the game does."""
        return finder(name, self._read_speeches)

    def _read_speeches(self, file: str) -> list[Speech] | None:
        if file not in self._speeches:
            try:
                self._speeches[file] = read_speeches(self.model.text("dialog", file))
            except (StorageError, Unreadable):
                self._speeches[file] = None
        return self._speeches[file]

    def _dialog(self, name: str, found: _Found, script: str | None) -> None:
        """Check a dialog and all those it can lead to; a behaviour never goes beyond a choice."""
        waiting, straight = [(name, name, "")], {}
        while waiting:
            near, current, last = waiting.pop(0)
            if (near, current, script is None) in self._said:
                continue
            self._said.add((near, current, script is None))
            for file in (near, current):        # one of the same file, or the one of another file
                dialogs = self._dialogs(file, found) if file in self.names("dialog") else {}
                if dialogs is None or current in dialogs:
                    break
            else:
                if last:
                    found.block(f"Le dialogue « {last} » renvoie vers « {current} », introuvable.", dialog=(near, last))
                else:
                    found.block(f"Le fichier « {name} » ne contient pas de dialogue « {name} ».", dialog=(name, name))
                continue
            if dialogs is None:
                continue
            blocks = dialogs[current]
            self._texts(file, current, blocks, found)
            if any(isinstance(block, ChoiceBlock) for block in blocks):
                if script is not None:
                    found.warn(f"Le dialogue « {current} » contient un choix : dit par un comportement, il s'arretera "
                               "la. Le joueur ne repond que pendant une cinematique.", dialog=(file, current),
                               script=(script, ()))
                    continue
            following = list(dict.fromkeys(gotos(blocks)))
            if following and not answers_in(blocks):
                straight[current] = file, following[0]
            waiting += [(file, after, current) for after in following]
        self._rounds(straight, found)

    @staticmethod
    def _rounds(straight: dict[str, tuple[str, str]], found: _Found) -> None:
        """Dialogs that follow one another for ever. straight: dialog -> (its file, the only one after it)."""
        told: set[str] = set()
        for current in straight:
            seen = []
            while current in straight and current not in seen and current not in told:
                seen.append(current)
                current = straight[current][1]
            if current in seen:
                found.warn(f"Le dialogue « {current} » recommence sans fin.", dialog=(straight[current][0], current))
            told.update(seen)

    def _texts(self, file: str, name: str, blocks: list, found: _Found) -> None:
        """Check what a dialog says, once."""
        if (file, name) in self._read_texts:
            return
        self._read_texts.add((file, name))
        texts = ["\n".join(block.lines) for block in paragraphs(blocks)]
        if any(self.rows(text) > MAX_LINES for text in texts):
            found.warn(f"Un texte du dialogue « {name} » depasse de la boite.", dialog=(file, name))
        answers = max((len(block.options) for block in blocks if isinstance(block, ChoiceBlock)), default=0)
        if answers > MAX_ANSWERS:
            found.warn(f"Le dialogue « {name} » propose {answers} reponses : seules les {MAX_ANSWERS} premieres "
                       "s'affichent.", dialog=(file, name))
        for answer in answers_in(blocks):
            if self.answer_rows(answer) > MAX_ROWS:
                found.warn(f"La reponse « {answer} » du dialogue « {name} » est trop longue : sa fin ne s'affichera "
                           "pas.", dialog=(file, name))
        if not answers and not gotos(blocks) and not any(text.strip() for text in texts):
            found.warn(f"Le dialogue « {name} » est vide.", dialog=(file, name))

    def _dialogs(self, file: str, found: _Found) -> dict[str, list] | None:
        """Dialogs of a file, None after having said what is wrong with it."""
        content = self._read("dialog", file, found)
        if content is None:
            return None
        try:
            return parse_dialog_blocks(content["text"])
        except DialogError as e:
            line = (content["text"].splitlines() or [""])[e.line - 1].strip()
            found.block(f"Le dialogue « {file} » est illisible a la ligne {e.line} : « {line} » n'est pas a sa "
                        "place.", dialog=(file, file))
            return None

    # ----- Reading ----- #
    def _needs(self, name: str, text: str, args: dict) -> Needs | None:
        """What a script asks for, None when it cannot be read; many entities may share one."""
        key = (name, repr(args))
        if key not in self._scripts:
            try:
                self._scripts[key] = needs(text, args)
            except ScriptError:
                self._scripts[key] = None
        return self._scripts[key]

    def names(self, kind: str) -> list[str]:
        """Names of the files of a kind, or of the sounds of a category."""
        if kind not in self._lists:
            self._lists[kind] = ([PurePath(path).stem for path in self.storage.files(kind)]
                                 if kind in SOUNDS else self.storage.names(kind))
        return self._lists[kind]

    def tileset(self, name: str) -> dict | None:
        """A tileset that can be used, or None."""
        return self._tilesets.get(name)

    def _place(self, shown: str, box: tuple[float, float, float, float], found: _Found,
               tiles: list[dict]) -> None:
        where = self._wrong_place(*box, tiles)
        if where:
            found.warn(f"{shown} est {where}.")

    def _wrong_place(self, x: float, y: float, w: float, h: float, tiles: list[dict]) -> str | None:
        """What is wrong with a rectangle, given by its centre; same rule as TilemapData.colliderect()."""
        data = self.model.map.data
        ts = tile_size(self._read("tileset", data["tileset"]))
        (width, height), rows = data["size"], data["tiles"]
        if not (0 <= x < width * ts and 0 <= y < height * ts):
            return "hors de la carte"
        left, top = int(x - w / 2), int(y - h / 2)
        w, h = max(1, int(w)), max(1, int(h))
        for row in rows[max(0, top // ts):(top + h - 1) // ts + 1]:
            for tile in row[max(0, left // ts):(left + w - 1) // ts + 1]:
                if 0 <= tile < len(tiles) and tiles[tile].get("hitbox"):
                    return "dans un mur"
        return None


class _Found:
    """Where the problems of one entity, or of an instant of a scene, are said to be."""

    def __init__(self, checker: _Checker, position: Point | None, entity: int | None,
                 scene: tuple[str, float] | None = None, passage: str = "") -> None:
        self.checker, self.position, self.entity, self.scene = checker, position, entity, scene
        self.passage = passage

    def block(self, message: str, **about) -> None:
        """The game could not run. about: script or dialog, as in Problem."""
        self.checker.problems.append(Problem(True, message, self.position, self.entity, scene=self.scene,
                                             passage=self.passage, **about))

    def warn(self, message: str, **about) -> None:
        """Worth a look."""
        self.checker.problems.append(Problem(False, message, self.position, self.entity, scene=self.scene,
                                             passage=self.passage, **about))
