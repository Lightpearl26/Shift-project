# -*- coding: utf-8 -*-

"""
editor.scene_editor
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Scene opened in the editor: its own copy of the level, put in the state of the scene at the
    instant of the cursor by the code the game uses.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from copy import deepcopy
from dataclasses import replace
from typing import TYPE_CHECKING, Callable

# import game_libs
from game_libs import config, logger
from game_libs.assets_registry import AssetsRegistry
from game_libs.cinematic.overlay import draw_overlay
from game_libs.cinematic.script import (Cinematic, CinematicError, Frame, Passage, Way, answers_at, links, parse,
                                          sounds_between, stops, ways)
from game_libs.cinematic.stage import Stage
from game_libs.dialog.runtime import DialogRuntime
from game_libs.ecs_core import systems
from game_libs.ecs_core.engine import Engine
from game_libs.geometry import Rect
from game_libs.managers.audio import AudioManager
from game_libs.ui import LEFT, checkbox, cut_left

# import editor
from . import scene_edits as edits
from .entity_model import PLAYER
from .scene_edits import Point
from .scene_tools import SceneTool
from .storage import StorageError
from .timeline import STEP, Timeline, seconds

if TYPE_CHECKING:
    from game_libs.level.entity import EntityData
    from game_libs.level.level import Level
    from game_libs.rendering.gfx import Gfx
    from .app import EditorApp
    from .documents import Change


# ----- SceneEditor class ----- #
class SceneEditor:
    """
    SceneEditor object

    Attributes:
        - rows (list[tuple[str, str | None]]): (scene, its level) of each line of the list, those
          of the level opened first; no level: the file cannot be read.
        - elsewhere (dict[str, str]): The scenes of the other levels, and their level.
        - name (str | None): Scene opened.
        - whole (dict | None): What it says, or what the mouse is making of it: edit() changes the
          document.
        - shown (str): Name of the passage shown.
        - data (dict | None): The passage shown, in whole.
        - lost (set[str]): Passages nothing leads to.
        - ways (list[Way]): How this passage is reached; way: rank of the one shown.
        - problem (str | None): Why it cannot be shown.
        - broken (dict[int, str]): Tracks left out of the map, and why.
        - cursor (float): Instant shown.
        - track (int | None): Track chosen.
        - chosen (set[Point]): Keys chosen: (track, instant).
        - level (Level | None): Copy of the level opened, put in the state of the scene.
        - frame (Frame | None): What the scene shows at the cursor.
        - playing (bool): The cursor goes on by itself, with the sounds and the dialogs.
        - through_camera (bool): The map shows what the camera of the game sees.
    """

    def __init__(self, app: EditorApp) -> None:
        self.app: EditorApp = app
        self.rows: list[tuple[str, str | None]] = []
        self.elsewhere: dict[str, str] = {}
        self.name: str | None = None
        self.whole: dict | None = None
        self.shown: str = ""
        self.lost: set[str] = set()
        self.ways: list[Way] = []
        self.way: int = 0
        self.problem: str | None = None
        self.broken: dict[int, str] = {}
        self.uses: list[str] = []
        self.cursor: float = 0.0
        self.track: int | None = None
        self.chosen: set[Point] = set()
        self.level: Level | None = None
        self.frame: Frame | None = None
        self.playing: bool = False
        self.through_camera: bool = False
        self.talk: DialogRuntime | None = None  # what is said while playing
        self._stops: list[tuple[float, str]] = []
        self._links: dict[str, str] = {}        # where the answers of the dialog being said lead
        self._origin: tuple[str, Way] | None = None     # passage shown when it was played, and how it is reached
        self.ranks: list[int] = []              # of the entities of level, in the document
        self.saved: dict | None = None          # the document as it was read
        self._known: list[dict] = []            # the passages, before the next change
        self._stage: Stage | None = None
        self._stale: bool = True                # the level has changed
        self._changed: bool = True              # the scene has changed
        self._editing: bool = False             # the change comes from here
        self._tried: bool = False               # whole is not what the document says
        self._read: Cinematic | None = None     # what the document says, as the game reads it
        self._sure: dict[str, Passage] = {}     # its passages, without the tracks that cannot be played
        self._copied: list[tuple[str, str, dict]] = []
        self._guest: tuple[int, str] | None = None      # entity moved for the first time: (rank, id)
        self.timeline: Timeline = Timeline(self)
        self.tool: SceneTool = SceneTool(self)

    # ----- Opening ----- #
    def refresh(self) -> None:
        """Read again the names of the scenes."""
        model, found = self.app.model, []
        for name in model.storage.names("cinematic"):
            try:
                found.append((name, str(model.cinematic(name)["level"])))
            except StorageError:
                found.append((name, None))
        here = model.level.name if model.level is not None else ""
        self.rows = sorted(found, key=lambda row: (row[1] != here, str(row[1] or "").casefold(), row[0].casefold()))
        levels = {level for _, level in self.rows if level not in (None, here) and model.storage.exists("level", level)}
        self.elsewhere = {name: level for name, level in self.rows if level in levels}
        self._load()

    def open(self, name: str) -> None:
        """Show a scene, from its start."""
        self.close()
        self.name = name
        self._load()
        self.count_uses()

    def close(self) -> None:
        """Show no scene."""
        self.stop()
        self.name = self.whole = self.saved = self.problem = self.track = None
        self.shown, self.lost, self.ways, self.way, self._known = "", set(), [], 0, []
        self.level = self.frame = self._stage = self._origin = None
        self.cursor, self.chosen, self.broken, self.uses, self._stale = 0.0, set(), {}, [], True
        self.timeline.show_all()
        self.tool.clear()

    def stop(self) -> None:
        """Give up what the mouse is doing."""
        self.pause()
        self.timeline.cancel()
        self.tool.cancel()
        self._forget_try()

    # ----- Playing ----- #
    @property
    def game_view(self) -> bool:
        """The map shows what the player would see."""
        return self.level is not None and (self.playing or self.through_camera)

    def play(self) -> None:
        """Play the scene from the cursor, or from its start when it is at the end."""
        self.stop()
        self.app.stop_listening()
        self.sync()
        if self.level is None:
            return
        if self.cursor >= self.length:
            self.cursor = 0.0
        self.tool.clear()
        self._origin = self._origin or (self.shown, self._way)
        self._go_on()

    def _go_on(self) -> None:
        """Play the passage shown from the cursor."""
        self.playing, self.chosen = True, set()
        self._stops = [stop for stop in stops(self.passage) if stop[0] >= self.cursor]
        self._hear(self.cursor - STEP / 1000, self.cursor)

    def _enter(self, name: str) -> None:
        """Go on with another passage, reached the way that has just been played."""
        way = (*self._way, (self.shown, self.cursor))
        self._turn_to(name)
        self.ways = [way]
        self.sync()                             # the shortest way when it went round
        self._go_on()

    def _leave(self) -> None:
        """The passage played is over."""
        after = self.passage.next
        if after is not None and after[0] == "passage":
            self._enter(after[1])
            return
        self.pause()
        if after is not None:
            self.app.notify(f"La cinematique « {after[1]} » prend la suite." if after[0] == "cinematic" else
                            f"Ensuite, le jeu passe au niveau « {after[1]} ». La suite se voit avec Jouer (F5).")

    def place_text(self, name: str) -> str:
        """Where a scene happens, when it is not in the level opened."""
        level = self.elsewhere.get(name)
        return f"Elle se passe dans « {level} », puis le jeu revient ici." if level else ""

    def pause(self) -> None:
        """Stop playing the scene, where it is."""
        if not self.playing:
            return
        self.playing = False
        self.cursor = round(self.cursor, 3)     # as the keys
        if self.talk is not None:
            self.talk.stop()
        AudioManager.stop_bgm()
        AudioManager.stop("bgs")
        AudioManager.stop("se")
        for entity in self._everyone():
            if entity.sprite is not None:
                entity.sprite.current_frame.pop(entity.eid, None)

    def rewind(self) -> None:
        """Stop playing, and go back to the start of the passage where it was asked."""
        self.stop()
        origin, self._origin = self._origin, None
        if origin is not None and origin[0] != self.shown and self.whole is not None and origin[0] in map(
                edits.name_of, self.whole["passages"]):
            self._turn_to(origin[0])
            self.ways = [origin[1]]
        self.cursor = 0.0

    def _everyone(self) -> list[EntityData]:
        return [self.level.player, *self.level.entities] if self.level is not None else []

    def _advance(self, dt: float) -> None:
        """What a frame of the game does, scripts left out."""
        if self.level is None:
            self.pause()
            return
        frame = self.app.ui.frame
        systems.animation_system(self.level.engine, self.level, dt)
        if self.talk is not None and self.talk.active:
            if self.talk.choosing:
                self._choose_answer()
            elif frame.shortcut("space") or LEFT in frame.pressed and self.app.pointing_at_map:
                self._say(DialogRuntime.press)
            self._say(lambda talk: talk.update(dt))
            target = None if self.talk.active else next(
                (self._links[answer] for answer in reversed(self.talk.answers) if answer in self._links), None)
            if target is not None:
                self._enter(target)
            return
        before, target = self.cursor, min(self.cursor + dt, self.length)
        said = bool(self._stops) and self._stops[0][0] <= target
        if said:
            target, name = self._stops.pop(0)
        self.cursor = target
        self._hear(before, target)
        if said:
            self._links = answers_at(self.passage, target, name)
            self.talk = DialogRuntime.for_game(self.app.speech.loader(name))
            self._say(lambda talk: talk.start(name))
        elif target >= self.length:
            self._leave()

    def _choose_answer(self) -> None:
        """The arrows select an answer and Space gives it; a click on an answer does both."""
        frame, view = self.app.ui.frame, self.app.viewport
        for combo, step in (("up", -1), ("down", 1)):
            if frame.shortcut(combo):
                self.talk.move(step)
        if frame.shortcut("space"):
            self._say(DialogRuntime.press)
        elif LEFT in frame.pressed and self.app.pointing_at_map:
            pixel = view.game_pixel(frame.mouse)
            rank = self.talk.answer_at(pixel, config.CAMERA_SIZE) if pixel is not None else None
            if rank is not None:
                self.talk.selected = rank
                self._say(DialogRuntime.press)

    def _say(self, step: Callable[[DialogRuntime], object]) -> None:
        try:
            step(self.talk)
        except ValueError:                      # it leads to a dialog that does not exist
            self.talk.stop()

    def _hear(self, t0: float, t1: float) -> None:
        """Start the sounds of the scene after an instant, up to another one."""
        for kind, name in sounds_between(self.passage, t0, t1):
            if kind == "se":
                AudioManager.play_se(name)
            elif kind == "bgm":
                AudioManager.play_bgm(name) if name else AudioManager.stop_bgm()
            else:
                AudioManager.stop("bgs")
                if name:
                    AudioManager.play_bgs(name)

    def draw_above(self, gfx: Gfx, size: tuple[int, int]) -> None:
        """What the game draws above the level: black, bars, dialog."""
        draw_overlay(gfx, size, self.frame.black, self.frame.bars, 0)
        if self.talk is not None and self.talk.active:
            self.talk.render(gfx, size)

    # ----- Trying ----- #
    def _forget_try(self) -> None:
        """Back to what the document says."""
        if self._tried:
            self.whole, self._tried, self._changed = edits.tidy(self.saved), False, True
            self._prune()
        if self._guest is not None:
            entity = self._entity(self._guest[0])
            if entity is not None:
                entity.id = ""
            self._guest = None

    def _load(self) -> None:
        """Take the document again; the scene may be gone."""
        if self.name is None:
            return
        self.stop()
        self.problem, self._changed, self._read = None, True, None
        model = self.app.model
        if not model.storage.exists("cinematic", self.name) and ("cinematic", self.name) not in model.documents:
            self.app.notify(f"La cinematique « {self.name} » n'existe plus.", error=True)
            self.close()
            return
        try:
            self.saved = model.cinematic(self.name)
        except StorageError as e:
            self.problem, self.whole, self.saved = str(e), None, None
            return
        self.whole = edits.tidy(self.saved)
        if self.whole["level"] != model.level.name:
            self.problem = f"Cette cinematique se passe dans le niveau « {self.whole['level']} », introuvable."
        self._see()
        self._prune()

    def _see(self) -> None:
        """Show a passage that exists, the one just changed when the change does not come from here."""
        old, self._known = self._known, deepcopy(self.whole["passages"])
        names = [edits.name_of(passage) for passage in self._known]
        changed = [edits.name_of(passage) for passage in self._known if passage not in old]
        if self.shown not in names or old and changed and self.shown not in changed and not self._editing:
            renamed = [name for name in changed if name not in map(edits.name_of, old)]
            self.show_passage((renamed or changed or names)[0] if old else names[0])

    # ----- Passages ----- #
    @property
    def data(self) -> dict | None:
        """The passage shown."""
        return edits.passage_of(self.whole, self.shown) if self.whole is not None else None

    def show_passage(self, name: str) -> None:
        """Show another passage, from its start; the one shown stays there, with nothing chosen."""
        if name == self.shown and self.ways and not self.playing:
            self.chosen, self.track = set(), None
            return
        self.stop()
        self._origin = None
        self._turn_to(name)

    @property
    def _way(self) -> Way:
        """How the passage shown is reached, as it is shown."""
        return self.ways[self.way] if self.way < len(self.ways) else ()

    def _turn_to(self, name: str) -> None:
        self.shown, self.ways, self.way = name, [], 0
        self.cursor, self.chosen, self.track, self._changed = 0.0, set(), None, True
        self.timeline.show_all()
        self.tool.clear()

    def rename_passage(self, name: str) -> None:
        """Change the name of the passage shown."""
        if not name or name in map(edits.name_of, self.whole["passages"]):
            self.app.notify(f"Un autre passage s'appelle deja « {name} »." if name else "Un passage doit avoir un "
                            "nom.", error=True)
            return
        old, cursor = self.shown, self.cursor
        if self.edit_scene("Renommer un passage", lambda whole: edits.rename_passage(whole, old, name)):
            self.show_passage(name)
            self.move_cursor(cursor)

    def new_passage(self, track: int, t: float, answer: str) -> None:
        """An answer leads to a new passage, named after it and shown."""
        made: list[str] = []

        def make(whole: dict) -> None:
            made.append(edits.add_passage(whole, answer))
            edits.link_answer(edits.passage_of(whole, self.shown), track, t, answer, made[0])

        if self.edit_scene("Ajouter un passage", make):
            self.show_passage(made[0])

    def leading_here(self) -> list[str]:
        """What leads to the passage shown, ready to be shown."""
        found = []
        for passage in self.whole["passages"]:
            name = edits.name_of(passage)
            found += [f"la reponse « {answer} » de « {name} »" for track in edits.tracks(passage)
                      for key in track["keys"] for answer, target in key.get("answers", {}).items()
                      if target == self.shown]
            if passage.get("next") == {"passage": self.shown}:
                found.append(f"la fin de « {name} »")
        return found

    def remove_passage(self) -> None:
        """Remove the passage shown, and what leads to it."""
        name = self.shown
        self.edit_scene("Supprimer un passage", lambda whole: edits.remove_passage(whole, name))
        self.show_passage(edits.name_of(self.whole["passages"][0]))

    def choose_way(self, rank: int) -> None:
        """Show the passage as it is when it is reached another way."""
        self.stop()
        self.way, self._changed = rank, True

    def _prune(self) -> None:
        """Forget the tracks and the keys that are gone."""
        count = len(edits.tracks(self.data))
        self.chosen = {(track, t) for track, t in self.chosen
                       if track < count and edits.key_at(self.data, track, t) is not None}
        if self.track is not None and self.track >= count:
            self.track = None
        self.cursor = min(self.cursor, self.length)

    def count_uses(self) -> None:
        """Look again for what plays this scene."""
        if self.name is not None:
            self.uses = self.app.model.cinematic_uses(self.name)

    def changed(self, change: Change) -> None:
        """The model has changed."""
        if change.kind == "open":
            self.close()
        elif change.kind == "cinematic":
            self._load()
        elif change.kind not in ("script", "dialog"):
            self.stop()
            self.tool.clear()                   # ranks may not be the same
            if change.kind == "map":
                self._load()                    # the scene follows the tiles
            self._stale = True

    # ----- Changing ----- #
    def edit(self, label: str, action: Callable[[dict], object], rank: int | None = None) -> bool:
        """
        Change the passage shown as one step of the history. False, with a message, when it is
        refused. rank: entity used for the first time by the action, which gets an id.
        """
        return self.edit_scene(label, lambda whole: action(edits.passage_of(whole, self.shown)), rank)

    def edit_scene(self, label: str, action: Callable[[dict], object], rank: int | None = None) -> bool:
        """As edit(), for the whole scene."""
        self._forget_try()
        history, model = self.app.model.history, self.app.model
        data = edits.tidy(self.saved)
        action(data)
        kept = set(self.chosen), self.track
        history.begin(label)
        self._editing = True
        try:
            if rank is not None:
                model.track_entity(rank)        # the one id_of() has announced
            model.set_cinematic(self.name, data, label, self.saved)
        except StorageError as e:               # changed or removed by another program
            history.cancel()
            self.app.notify(str(e), error=True)
            self.refresh()
            return False
        finally:
            history.end()
            self._editing = False
        self.chosen, self.track = kept
        self._prune()
        return True

    def placed(self, point: Point) -> None:
        """Choose the key an action has just put."""
        self.chosen, self.track = {point}, point[0]

    def choose(self, track: int | None) -> None:
        """Show a track, at the instant of the cursor."""
        self.track = track
        self.chosen = set() if track is None or edits.key_at(self.data, track, self.cursor) is None else {
            (track, self.cursor)}

    # ----- Instant ----- #
    @property
    def length(self) -> float:
        """Length of the passage, in seconds."""
        return edits.length(self.data) if self.whole is not None else 0.0

    def move_cursor(self, t: float) -> None:
        """Show another instant."""
        self.cursor = round(min(max(t, 0.0), self.length), 3)

    @property
    def ready(self) -> bool:
        """The scene can be shown and changed."""
        return self.whole is not None and self.problem is None

    def update(self, dt: float) -> None:
        """Advance by a frame."""
        if self.playing:
            self._advance(dt)
        self.sync()

    def sync(self) -> None:
        """Put the copy of the level in the state of the scene at the cursor."""
        if not self.ready:
            self.level = None
            return
        if self._stale:
            self._build()
        if self.level is None:
            return
        if self._changed:
            self._restage()
        self.frame = self._stage.show(self.cursor)

    @property
    def bases(self) -> dict[str, tuple[float, float]]:
        """Where the camera and the characters of the passage are when it starts."""
        return self._stage.bases if self._stage is not None else {}

    @property
    def passage(self) -> Passage:
        """The passage as it is shown."""
        return self._stage.passage

    def _entity(self, rank: int):
        """The entity of the level of the scene, or None."""
        if self.level is None:
            return None
        if rank == PLAYER:
            return self.level.player
        return self.level.entities[self.ranks.index(rank)] if rank in self.ranks else None

    def _build(self) -> None:
        """A new copy of the level, as the editor draws it."""
        self._stale, self._changed, self.level, self._stage, self._read = False, True, None, None, None
        if self.app.level is None:
            return
        self.ranks = self.app.drawable_ranks()
        try:
            self.level = AssetsRegistry.load_level(self.app.model.level.name, Engine(), nav=False)
        except Exception as e:                  # files damaged in a way nothing foresaw
            logger.error(f"[Editor] Scene not drawn: {type(e).__name__}: {e}")

    def _restage(self) -> None:
        """Play the scene as it is now, without the tracks that cannot be."""
        self._changed = False
        if self._stage is not None:
            self._stage.rewind()
        scene, self.broken = self._parsed(), {}
        self._look_for_ways(scene)
        reached = [scene.passages[0].name]
        for name in reached:                    # it grows on the way
            reached += {target for _, target in links(scene.passage(name))}.difference(reached)
        self.lost = {passage.name for passage in scene.passages}.difference(reached)
        way = self._way
        needed = {self.shown, *(name for name, _ in way)}
        passages = tuple(self._playable(scene, passage) for passage in scene.passages if passage.name in needed)
        self._stage = Stage(self.level, replace(scene, passages=passages))
        self._stage.follow(way)
        self._stage.start(self._stage.cinematic.passage(self.shown))

    def _parsed(self) -> Cinematic:
        """The scene as the game reads it. While something is tried, only the passage shown is read again."""
        if self._read is None or not self._tried:
            self._read, self._sure = parse(self.name, self.whole), {}
            return self._read
        old, tracks = edits.tracks(edits.passage_of(self.saved, self.shown)), edits.tracks(self.data)
        same = {rank for rank, track in enumerate(tracks) if rank < len(old) and track == old[rank]}
        data = {**self.data, "tracks": [track for rank, track in enumerate(tracks) if rank not in same]}
        shells = [data if edits.name_of(passage) == self.shown else {"name": edits.name_of(passage), "length": 1}
                  for passage in self.whole["passages"]]
        tried = parse(self.name, {**self.whole, "passages": shells}).passage(self.shown)
        known, others = self._read.passage(self.shown).tracks, iter(tried.tracks)
        read = tuple(known[rank] if rank in same else next(others) for rank in range(len(tracks)))
        last = max((track.keys[-1].t for track in read if track.keys), default=0)
        tried = replace(tried, tracks=read, length=max(tried.length, last))
        return replace(self._read, passages=tuple(tried if passage.name == self.shown else passage
                                                  for passage in self._read.passages))

    def _look_for_ways(self, scene: Cinematic) -> None:
        """Ways to the passage shown; the one chosen stays as long as it exists."""
        chosen, self.ways, self.way = self._way, ways(scene, self.shown), 0
        through, names = [[name for name, _ in way] for way in self.ways], [name for name, _ in chosen]
        if chosen in self.ways:
            self.way = self.ways.index(chosen)
        elif names in through:                  # an instant has changed
            self.way = through.index(names)

    def _playable(self, scene: Cinematic, passage: Passage) -> Passage:
        """A passage without the tracks that cannot be played."""
        if passage.name != self.shown and passage.name in self._sure:
            return self._sure[passage.name]
        kept = []
        for rank, track in enumerate(passage.tracks):
            try:
                Stage(self.level, replace(scene, passages=(replace(passage, tracks=(track,)),)))
                kept.append(track)
            except CinematicError as e:
                if passage.name == self.shown:
                    self.broken[rank] = str(e)
        self._sure[passage.name] = replace(passage, tracks=tuple(kept))
        return self._sure[passage.name]

    # ----- Tracks ----- #
    def rank_of(self, id: str) -> int | None:
        """The entity of a track, or None when it is gone."""
        if self._guest is not None and id == self._guest[1]:
            return self._guest[0]
        return self.app.model.rank_of(id)

    def id_of(self, rank: int) -> str:
        """The id of an entity, or the one it will have once in the scene."""
        return self.app.model.id_of(rank) or self.app.model.free_id()

    def who(self, rank: int) -> str:
        """Name of an entity, with a number when others have the same."""
        if rank == PLAYER:
            return "Joueur"
        entities = self.app.model.entities()
        kind = str(entities[rank].get("name"))
        same = [i for i, entity in enumerate(entities) if str(entity.get("name")) == kind]
        return self.app.type_label(kind) + (f" {same.index(rank) + 1}" if len(same) > 1 else "")

    def free_group(self) -> str:
        """Name of a new group of tiles."""
        number = 1
        while edits.find_track(self.data, "tiles", f"Decor {number}") is not None:
            number += 1
        return f"Decor {number}"

    def add_track(self, kind: str, target: str = "") -> None:
        """Choose a track, added when there is none."""
        if edits.find_track(self.data, kind, target) is None:
            self.edit("Ajouter une piste", lambda data: edits.add_track(data, kind, target))
        self.track, self.chosen = edits.find_track(self.data, kind, target), set()

    def add_entity_track(self, rank: int) -> None:
        """Choose the track of an entity, which gets an id when it has none."""
        id = self.id_of(rank)
        if edits.find_track(self.data, "entity", id) is None:
            self.edit("Ajouter une piste", lambda data: edits.add_track(data, "entity", id), rank)
        self.tool.person = None
        self.track, self.chosen = edits.find_track(self.data, "entity", id), set()

    def follow(self, track: int, t: float, rank: int) -> None:
        """The camera follows an entity from an instant."""
        id = self.id_of(rank)
        self.edit("Suivre un personnage", lambda data: self.placed(edits.put(data, track, t, {"follow": id})), rank)

    def rename_group(self, track: int, name: str) -> None:
        """Change the name of a group of tiles."""
        if edits.find_track(self.data, "tiles", name) is not None:
            self.app.notify(f"Une autre piste s'appelle deja « {name} ».", error=True)
            return
        self.edit("Renommer une piste", lambda data: edits.tracks(data)[track].update(name=name))

    # ----- Tiles ----- #
    def _cells(self) -> list[tuple[int, int]]:
        """Tiles chosen on the map."""
        if self.tool.cells is None:
            return []
        x0, y0, x1, y1 = self.tool.cells
        return [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)]

    def _cells_changed(self) -> dict[tuple[int, int], int]:
        """Tiles changed by the key of the cursor, in the group chosen."""
        if self.track is None or edits.tracks(self.data)[self.track]["kind"] != "tiles":
            return {}
        key = edits.key_at(self.data, self.track, self.cursor)
        return {(x, y): tile for x, y, tile in key["cells"]} if key else {}

    def tiles_changed(self) -> bool:
        """Some of the tiles chosen are already changed at the cursor."""
        return not self._cells_changed().keys().isdisjoint(self._cells())

    def change_tiles(self, tile: int) -> None:
        """The tiles chosen become another one at the cursor, in the group chosen or in a new one."""
        cells = {**self._cells_changed(), **dict.fromkeys(self._cells(), tile)}
        track = self.track if self.track is not None and edits.tracks(self.data)[self.track]["kind"] == "tiles" else None
        name = edits.target_of(edits.tracks(self.data)[track]) if track is not None else self.free_group()
        self._set_cells("Changer des tuiles", name, cells)

    def keep_tiles(self) -> None:
        """The tiles chosen are no longer changed at the cursor."""
        gone = set(self._cells())
        cells = {cell: tile for cell, tile in self._cells_changed().items() if cell not in gone}
        self._set_cells("Ne plus changer des tuiles", edits.target_of(edits.tracks(self.data)[self.track]), cells)

    def _set_cells(self, label: str, name: str, cells: dict[tuple[int, int], int]) -> None:
        t, values = self.cursor, {"cells": [[x, y, tile] for (x, y), tile in cells.items()]}

        def change(data: dict) -> None:
            track = edits.add_track(data, "tiles", name)
            if cells:
                self.placed(edits.put(data, track, t, values))
            else:
                edits.drop(data, track, t, ["cells"])

        self.edit(label, change)

    def remove_track(self, track: int) -> None:
        """Remove a track and its keys."""
        self.edit("Supprimer une piste", lambda data: edits.remove_track(data, track))
        self.track, self.chosen = None, set()

    # ----- Keyboard ----- #
    def copy_keys(self) -> None:
        """Remember the keys chosen."""
        self._copied = edits.copy_keys(self.data, self.chosen) or self._copied

    def paste_keys(self) -> None:
        """Put the keys copied at the cursor, and choose them."""
        if not self._copied:
            return
        placed: set[Point] = set()
        copied = edits.linked_to(self._copied, map(edits.name_of, self.whole["passages"]))
        if self.edit("Coller des points cles",
                     lambda data: placed.update(edits.paste_keys(data, copied, self.cursor))):
            if copied != self._copied:
                self.app.notify("Des reponses ont perdu leur suite : leurs passages n'existent pas ici.")
            self.chosen = placed
            self.track = min(placed)[0]

    def remove_keys(self, label: str = "Supprimer des points cles") -> None:
        """Remove the keys chosen."""
        if self.chosen:
            points = set(self.chosen)
            self.edit(label, lambda data: edits.remove_keys(data, points))

    def cut_keys(self) -> None:
        """Copy the keys chosen, then remove them."""
        self.copy_keys()
        self.remove_keys("Couper des points cles")

    def shortcuts(self) -> None:
        """Keys pressed while the map of the scene is shown."""
        frame = self.app.ui.frame
        if self.playing and frame.shortcut("escape"):
            self.rewind()
            return
        for combo, action in (("ctrl+c", self.copy_keys), ("ctrl+x", self.cut_keys), ("ctrl+v", self.paste_keys),
                              ("delete", self.remove_keys), ("escape", self._escape),
                              ("left", lambda: self.move_cursor(self.cursor - STEP)),
                              ("right", lambda: self.move_cursor(self.cursor + STEP)),
                              ("home", lambda: self.move_cursor(0)), ("end", lambda: self.move_cursor(self.length))):
            if frame.shortcut(combo):
                self.pause() if combo == "escape" else self.stop()      # _escape() drops the gesture itself
                action()

    def _escape(self) -> None:
        """Drop the gesture; when there is none, what is chosen."""
        if self.timeline.cancel() or self.tool.cancel():
            self._forget_try()
        else:
            self.tool.clear()
            self.chosen = set()

    # ----- Drawing ----- #
    def draw_controls(self, rect: Rect) -> None:
        """At the left of the first line of the timeline: play, the instant, what the map shows."""
        ui = self.app.ui
        button, rect = cut_left(rect, 40)
        if ui.button("scene:play", button, "", icon="⏸" if self.playing else "▶",
                     tooltip="Pause" if self.playing else "Jouer la scene ici, dialogues et sons compris. Espace ou un "
                     "clic fait avancer un dialogue. F5 montre la vraie partie, comportements compris."):
            self.pause() if self.playing else self.play()
        button, rect = cut_left(cut_left(rect, 4)[1], 40)
        if ui.button("scene:stop", button, "", icon="■", tooltip="Arreter et revenir au debut (Echap)"):
            self.rewind()
        time, rect = cut_left(cut_left(rect, 10)[1], 150)
        ui.label(time, f"{seconds(self.cursor)}  /  {seconds(self.length)}")
        through = checkbox(ui, "scene:camera", cut_left(rect, 220)[0], "Vue de la camera", self.through_camera)
        if through is not None:
            self.tool.clear()
            self.through_camera = through

    def try_out(self, action: Callable[[dict], object], rank: int | None = None) -> None:
        """
        Show the scene as an action would make it, without changing it; stop() forgets it. rank:
        entity the action uses, which may still have no id.
        """
        if rank is not None and not self.app.model.id_of(rank) and self._guest is None:
            self._guest = rank, self.id_of(rank)
            self._entity(rank).id = self._guest[1]
        self.whole = {**self.saved, "passages": [                   # the others are only looked at
            edits.tidy({"passages": [passage]})["passages"][0] if edits.name_of(passage) == self.shown else passage
            for passage in self.saved["passages"]]}
        action(self.data)
        self._changed = self._tried = True
