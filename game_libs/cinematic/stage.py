# -*- coding: utf-8 -*-

"""
game_libs.cinematic.stage
___________________________________________________________________________________________________
Description:
    A level put in the state a scene has at an instant: characters, camera and tiles. The game and
    the editor show their scenes with it.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from dataclasses import dataclass, replace
from itertools import islice, permutations, product
from typing import TYPE_CHECKING, Callable, Iterator

# import game_libs
from .. import logger
from ..assets_registry import AssetsRegistry
from ..ecs_core.ai.components import commands_of
from ..ecs_core.ai_input import release_ai_keys
from ..geometry import Rect, Vector2
from ..header import KAEL, SORA, ComponentTypes as C
from ..level.components import clamp_camera
from ..rendering.tilemap_renderer import TilemapRenderer
from .script import (CAMERA, Actor, Bases, Cell, Cinematic, CinematicError, Frame, Passage, Point, Shot, Way,
                     frame_at, links, wave)

if TYPE_CHECKING:
    from ..level.entity import EntityData
    from ..level.level import Level
    from ..level.sprite import SpriteSheet
    from ..level.tilemap import TilemapData

# animation -> states of an entity that show it
FLAGS: dict[str, tuple[str, ...]] = {
    "idle": ("ON_GROUND",), "walk": ("ON_GROUND", "WALKING"), "fall": ("FALLING",), "jump": ("JUMPING",),
    "crouch": ("ON_GROUND", "CROUCHING"), "hang": ("HANGING",), "wall": ("WALL_STICKING",),
    "climb": ("CLIMBING",), "dash": ("DASHING",),
}
MOVES: tuple[str, ...] = tuple({flag: None for flags in FLAGS.values() for flag in flags} | {
    "RUNNING": None, "WALL_SLIDING": None})
STEP: int = 8               # pixels between two places tried to get out of a wall
MIXED: int = 3              # scenes changing tiles whose every order is prepared
MAPS: int = 24              # ways through a scene, and maps of a level, that are prepared
REACH: int = 10             # tiles around which a free place is looked for


@dataclass
class _Cast:
    """A character of the passage, and what it was before."""
    entity: EntityData
    held: bool
    place: Point
    facing: float
    absent: bool
    away: bool                          # as the scene has left it, or its script meanwhile
    sprite: SpriteSheet | None
    flags: int
    shown: SpriteSheet | None = None    # the image the scene gives it
    asked: bool = False                 # its script has changed it meanwhile: it is that of after


# ----- Stage class ----- #
class Stage:
    """
    Stage object

    start() a passage, show() any instant of it in any order, start() the next one from there, then
    release() everything the scene holds.
    """

    def __init__(self, level: Level, cinematic: Cinematic, left: Frame | None = None) -> None:
        """left: what another scene, just before this one, has left on the screen."""
        self.level: Level = level
        self.cinematic: Cinematic = cinematic
        self.passage: Passage | None = None
        self.bases: Bases = {}
        self._cast: dict[str, _Cast] = {}
        self._tiles: dict[Cell, int] = {}           # cells changed -> tile they had
        self._before: Frame | None = None           # what the passages gone through left
        self._shown: Frame | None = left
        self._first_view: Point | None = None       # of the camera, before the scene
        self.moves_camera: bool = left is not None and level.camera_held
        for passage in cinematic.passages:
            for track in passage.tracks:            # everything is there before anything moves
                self._check(track)

    def _check(self, track) -> None:
        for name in ("follow", "sprite"):
            for asked in dict.fromkeys(key.values[name] for key in track.about.get(name, ())):
                if name == "follow":
                    self._entity(asked)
                    continue
                try:
                    AssetsRegistry.load_spritesheet(asked)
                except Exception as e:              # whatever a damaged file causes
                    raise CinematicError(f"La cinematique « {self.cinematic.name} » utilise l'apparence "
                                         f"« {asked} », introuvable ou abimee.") from e
        if track.kind == "entity":
            self._entity(track.target)

    def _entity(self, id: str) -> EntityData:
        entity = self.level.find(id)
        if entity is None or not self.level.engine.has_component(entity.eid, C.HITBOX):
            raise CinematicError(f"La cinematique « {self.cinematic.name} » utilise un personnage qui n'est "
                                 "plus dans le niveau.")
        return entity

    # ----- Passage ----- #
    def start(self, passage: Passage) -> None:
        """
        Take the places everything has now, and hold what the passage moves. What the passages
        before it have placed stays held.
        """
        engine, camera = self.level.engine, self.level.camera
        self.passage, self._before, self._shown = passage, self._shown, None
        self.bases = {CAMERA: (camera.pos.x, camera.pos.y)}
        if self._first_view is None:
            self._first_view = self.bases[CAMERA]
        for track in passage.tracks:
            if track.kind != "entity":
                continue
            entity = self._entity(track.target)
            place = tuple(engine.get_component(entity.eid, C.HITBOX).pos)
            self.bases[track.target] = place
            held = any(key.values.keys() & {"pos", "anim"} for key in track.keys)
            if held:
                engine.held.add(entity.eid)
            cast = self._cast.get(track.target)
            if cast is not None:
                if held and not cast.held:
                    cast.held, cast.place = True, place
                continue
            xdir = engine.get_component(entity.eid, C.XDIRECTION)
            state = engine.get_component(entity.eid, C.STATE)
            self._cast[track.target] = _Cast(entity, held, place, xdir.value if xdir else 1.0,
                                             entity.eid in engine.absent, entity.eid in engine.absent, entity.sprite,
                                             state.flags if state else 0, entity.sprite)
        self.moves_camera = self.moves_camera or any(track.kind == "camera" and track.keys for track in passage.tracks)
        self.level.camera_held = self.moves_camera

    def follow(self, way: Way) -> None:
        """Go at once through passages, each until an instant."""
        for name, t in way:
            self.start(self.cinematic.passage(name))
            self.show(t)

    def show(self, t: float) -> Frame:
        """Put the level in the state of the passage at t."""
        frame = self._shown = frame_at(self.passage, t, self.bases, self._before)
        for id, asked in frame.actors.items():
            self._place(self._cast[id], asked)
        if self.moves_camera:
            camera = self.level.camera
            camera.zoom, camera.shake, camera.wave = frame.zoom, frame.shake, wave(t)
            camera.pos = clamp_camera(Vector2(self.aim(frame.camera)), camera.view_size(), self.level.tilemap)
        self._set_tiles(frame.tiles)
        return frame

    def aim(self, shot: Shot | None) -> Point:
        """Where the camera is for a shot, before the edges of the map stop it."""
        if shot is None:
            return self.bases[CAMERA]
        (ax, ay), (bx, by) = (self._target(end) for end in (shot.start, shot.end))
        return ax + (bx - ax) * shot.u, ay + (by - ay) * shot.u

    def _target(self, target: Point | str) -> Point:
        if isinstance(target, str):
            return tuple(self.level.engine.get_component(self._entity(target).eid, C.HITBOX).pos)
        return target

    def _place(self, cast: _Cast, asked: Actor) -> None:
        engine, entity = self.level.engine, cast.entity
        if (entity.eid in engine.absent) != cast.away:
            cast.absent = not cast.away                     # its script: it has vanished, or is back
        cast.away = cast.absent if asked.visible is None else not asked.visible
        (engine.absent.add if cast.away else engine.absent.discard)(entity.eid)
        if not cast.away:
            engine.vanished.pop(entity.eid, None)
        if entity.sprite is not cast.shown:
            cast.sprite, cast.asked = entity.sprite, True
        entity.sprite = cast.sprite if asked.sprite is None else AssetsRegistry.load_spritesheet(asked.sprite)
        cast.shown = entity.sprite
        if cast.held:
            move(self.level, entity.eid, asked.pos or cast.place)
            state = engine.get_component(entity.eid, C.STATE)
            if state is not None:
                state.remove_flag(*MOVES)
                state.add_flag(*FLAGS[asked.anim])
        xdir = engine.get_component(entity.eid, C.XDIRECTION)
        if xdir is not None and (cast.held or asked.facing is not None):
            xdir.value = float(asked.facing or cast.facing)

    # ----- Tiles ----- #
    def _set_tiles(self, asked: dict[Cell, int]) -> None:
        """Change the tiles asked, and give the others back."""
        tilemap = self.level.tilemap
        changed = []
        for x, y in self._tiles.keys() | asked.keys():
            if not (0 <= x < tilemap.width and 0 <= y < tilemap.height):
                continue
            now = tilemap.grid[y][x]
            tile = asked.get((x, y), self._tiles.get((x, y), now))
            if tile != now and -1 <= tile < len(tilemap.tileset.tiles):
                self._tiles.setdefault((x, y), now)
                tilemap.grid[y][x] = tile
                changed.append((x, y))
        if changed:
            TilemapRenderer.update_tiles(tilemap, changed)
            forget_paths(self.level)

    # ----- End ----- #
    def rewind(self) -> None:
        """Put everything back as the first start() found it: the editor shows another version of the scene."""
        engine = self.level.engine
        for cast in self._cast.values():
            eid = cast.entity.eid
            engine.held.discard(eid)
            (engine.absent.add if cast.absent else engine.absent.discard)(eid)
            cast.entity.sprite = cast.sprite
            if cast.held:
                move(self.level, eid, cast.place)
            state, xdir = engine.get_component(eid, C.STATE), engine.get_component(eid, C.XDIRECTION)
            if state is not None:
                state.flags = cast.flags
            if xdir is not None:
                xdir.value = cast.facing
        self._set_tiles({})
        if self.moves_camera:
            self.level.camera.pos = Vector2(self._first_view)
            self.level.camera.zoom, self.level.camera.shake = 1.0, 0.0
        self._cast, self._tiles, self.passage, self.level.camera_held = {}, {}, None, False
        self._before = self._shown = self._first_view = None
        self.moves_camera = False

    def release(self, keep: int | None = None, over: bool = True) -> None:
        """
        Give the characters and the camera back to the game, as they are. Their scripts start
        again, except that of the entity keep. The hero is always there afterwards, unless another
        scene follows (over: False).
        """
        engine = self.level.engine
        if over:
            engine.absent.discard(self.level.player.eid)
        for cast in self._cast.values():
            if cast.asked and cast.entity.sprite is cast.shown:
                cast.entity.sprite = cast.sprite
            if not cast.held:
                continue
            eid = cast.entity.eid
            engine.held.discard(eid)
            place = free_place(self.level, eid)
            move(self.level, eid, place or cast.place)
            jump, ai = engine.get_component(eid, C.JUMP), engine.get_component(eid, C.AI)
            if jump is not None:
                jump.time_left, jump.forced = 0.0, False
            if ai is not None and eid != keep and eid not in engine.vanished:      # that one finishes what it does
                restart(self.level, eid)
        self._make_room()
        self._cast = {}
        self.level.camera_held = False

    def _make_room(self) -> None:
        """Move those the passage did not hold out of the walls it has put on them."""
        engine, tilemap = self.level.engine, self.level.tilemap
        size, tiles = tilemap.tileset.tile_size, tilemap.tileset.tiles
        walls = [Rect(x * size, y * size, size, size) for x, y in self._tiles
                 if tilemap.grid[y][x] >= 0 and tiles[tilemap.grid[y][x]].hitbox]
        held = {cast.entity.eid for cast in self._cast.values() if cast.held}
        for eid in engine.get_entities_with(C.MAPCOLLISION, C.HITBOX) if walls else ():
            if eid not in held and any(engine.get_component(eid, C.HITBOX).rect.colliderect(wall) for wall in walls):
                place = free_place(self.level, eid)
                if place is not None:
                    move(self.level, eid, place)


# ----- Helpers ----- #
def move(level: Level, eid: int, place: Point) -> None:
    """Put the centre of an entity at a point, still."""
    engine = level.engine
    engine.get_component(eid, C.HITBOX).pos = Vector2(place)
    following, velocity = engine.get_component(eid, C.NEXTPOSITION), engine.get_component(eid, C.VELOCITY)
    if following is not None:
        following.value = Vector2(place)
    if velocity is not None:
        velocity.value = Vector2(0, 0)


def restart(level: Level, eid: int) -> None:
    """The script of an entity goes back to its first action; what it remembers stays."""
    ai = level.engine.get_component(eid, C.AI)
    ai._cmd_state.clear()
    ai.logic.unfinished = False
    level.action.answering.discard(eid)
    level.signals.answering.pop(eid, None)
    if hasattr(ai.logic, "command_index"):
        ai.logic.command_index = 0
    controlled = level.engine.get_component(eid, C.CONTROLLED)
    if controlled is not None and controlled.source == "ai":
        release_ai_keys(level.engine, eid)


def forget_paths(level: Level) -> None:
    """The map has changed: paths are looked for again."""
    if getattr(level, "nav", None) is not None:
        level.nav.map_changed()
    for eid in level.engine.get_entities_with(C.AI):
        state = level.engine.get_component(eid, C.AI)._cmd_state
        for key in ("follower", "follower_target"):
            state.pop(key, None)


def free_place(level: Level, eid: int, suits: Callable[[Rect], bool] | None = None) -> Vector2 | None:
    """
    The place of an entity, or the nearest one outside the walls; None when there is none around.
    suits: what else a place needs.
    """
    hitbox, tilemap = level.engine.get_component(eid, C.HITBOX), level.tilemap
    size = tilemap.tileset.tile_size
    width, height = tilemap.width * size, tilemap.height * size
    who = SORA if level.engine.has_component(eid, C.FLY) else KAEL
    rect, center = hitbox.rect.copy(), Vector2(hitbox.pos)

    def free(x: float, y: float) -> bool:
        rect.center = (round(x), round(y))
        return 0 <= x < width and 0 <= y < height and not tilemap.colliderect(rect, who) \
            and (suits is None or suits(rect))

    if free(center.x, center.y):
        return center
    for ring in range(1, REACH * size // STEP + 1):
        steps = range(-ring, ring + 1)
        around = {(dx, dy) for dx in steps for dy in ((-ring, ring) if abs(dx) != ring else steps)}
        for dx, dy in sorted(around, key=lambda d: (d[0] ** 2 + d[1] ** 2, d)):
            x, y = center.x + dx * STEP, center.y + dy * STEP
            if free(x, y):
                return Vector2(x, y)
    return None


# ----- Scenes of a level ----- #
def scenes_of(level: Level) -> list[str]:
    """Names of the scenes that can be played in a level: at its start, or by its entities."""
    found = [level.cinematic] if level.cinematic else []
    for eid in level.engine.get_entities_with(C.AI):
        found += [str(kargs["name"]) for name, kargs in commands_of(level.engine.get_component(eid, C.AI).logic)
                  if name == "cinematic" and "name" in kargs]
    return list(dict.fromkeys(found))


def maps_of(level: Level) -> Iterator[TilemapData]:
    """
    The map of a level each time one of its scenes changes some tiles, alone or after others,
    whatever is answered. With more than MIXED of them, only the order in which they are found is
    looked at; no more than MAPS maps.
    """
    tilemap, scenes = level.tilemap, []
    for name in scenes_of(level):
        try:
            cinematic = AssetsRegistry.load_cinematic(name)
        except (OSError, ValueError) as e:          # said again when it is asked for
            logger.warning(f"Cinematic [{name}] not prepared: {e}")
            continue
        found = [changes for changes in islice(_changes(cinematic), MAPS) if changes]
        if found and cinematic.level == level.name:
            scenes.append(found)
    orders = (permutations(scenes) if len(scenes) <= MIXED else
              [scenes, *([found] for found in scenes[1:])])
    seen = {tuple(map(tuple, tilemap.grid))}
    for played in islice((played for order in orders for played in product(*order)), MAPS ** 2):
        grid = [row[:] for row in tilemap.grid]
        for cells in (cells for changes in played for cells in changes):
            for (x, y), tile in cells.items():
                if (0 <= x < tilemap.width and 0 <= y < tilemap.height
                        and -1 <= tile < len(tilemap.tileset.tiles)):
                    grid[y][x] = tile
            state = tuple(map(tuple, grid))
            if state in seen:
                continue
            if len(seen) > MAPS:
                logger.warning(f"Level [{level.name}]: too many maps made by its scenes, some are not prepared")
                return
            seen.add(state)
            yield replace(tilemap, grid=[row[:] for row in grid])


def _changes(cinematic: Cinematic) -> Iterator[list[dict[Cell, int]]]:
    """The tiles changed, one key after the other, for each way through a scene."""
    def until(passage: Passage, t: float) -> list[dict[Cell, int]]:
        keys = [key for track in passage.tracks if track.kind == "tiles" for key in track.keys if key.t <= t]
        return [key.values["cells"] for key in sorted(keys, key=lambda key: key.t)]

    def along(passage: Passage, crossed: tuple[str, ...]) -> Iterator[list[dict[Cell, int]]]:
        crossed = *crossed, passage.name
        for t, target in links(passage):
            if target not in crossed:
                for changes in along(cinematic.passage(target), crossed):
                    yield until(passage, t) + changes
        if passage.next is None or passage.next[0] != "passage" or passage.next[1] in crossed:
            yield until(passage, passage.length)

    return along(cinematic.passages[0], ())
