# -*- coding: utf-8 -*-

"""
game_libs.net.state
___________________________________________________________________________________________________
Description:
    All that a screen shows of a game, taken on one computer and put on the other. Each picture is
    whole: one that is lost is replaced by the next, and who joins late sees the same game.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from math import isfinite
from typing import TYPE_CHECKING

# import game_libs
from .. import devices, partner, pulse, spawning
from ..assets_registry import AssetsRegistry
from ..ecs_core.ai.runtime import LABEL
from ..ecs_core.components import EntityProperty
from ..geometry import Vector2
from ..header import ComponentTypes as C
from ..reading import HINT, WORDS, Mark
from ..rendering.tilemap_renderer import TilemapRenderer
from .protocol import ProtocolError

if TYPE_CHECKING:
    from ..ecs_core.engine import Engine
    from ..level.entity import EntityData
    from ..level.level import Level
    from ..level_session import LevelSession

FAR: float = 1e7            # px: nothing goes there
ENTRIES: int = 500          # of the notebook, at most
ITEMS: int = 99             # the hero has, at most
MADE: int = spawning.MOST + 1       # entities made during a game, at most: Sora is one of them
MISTAKES = (KeyError, TypeError, ValueError, IndexError, AttributeError, OverflowError, OSError)


# ----- Taking ----- #
def capture(session: LevelSession) -> dict:
    """The picture of a game."""
    level, scene, travel = session.level, session.cinematic, session.travel
    camera, dialog = level.camera, session.dialog
    return {
        "kind": "state", "serial": session.serial, "level": level.name,
        "made": [[entity.made, entity.kind] for entity in level.entities[level.loaded:]],
        "entities": [_entity(level, entity) for entity in (level.player, *level.entities)],
        "items": [list(item) for item in level.items[:ITEMS]], "tiles": _changes(level), "stunned": round(level.stunned, 3),
        "recharge": round(level.recharge.get(pulse.NAME, 0.0), 3),
        "ring": None if level.ring is None else [round(value, 3) for value in level.ring],
        "camera": [round(value, 3) for value in (camera.pos.x, camera.pos.y, camera.zoom, camera.shake, *camera.wave)],
        "staged": level.camera_held or scene is not None and scene.active,      # both see the same place
        "black": round(scene.black, 3) if scene else 0, "bars": round(scene.bars, 3) if scene else 0,
        "skip": round(scene.skip, 3) if scene else 0, "veil": round(travel.black, 3) if travel else 0,
        # of what is written, only what Sora sees: never the text
        "signs": None if level.signs is None else list(level.signs), "glance": _rank(level, level.glance),
        "dialog": dialog.picture() if dialog else None, "bgm": session.bgm, "bgs": session.bgs}


def _rank(level: Level, eid: int | None) -> int | None:
    """Where an entity is among those of the level."""
    return next((rank for rank, entity in enumerate(level.entities) if entity.eid == eid), None)


def _entity(level: Level, entity: EntityData) -> list:
    engine = level.engine
    hitbox, xdir, state = (engine.get_component(entity.eid, one) for one in (C.HITBOX, C.XDIRECTION, C.STATE))
    return [round(hitbox.pos.x, 2) if hitbox else 0, round(hitbox.pos.y, 2) if hitbox else 0,
            1 if xdir is None or xdir.value >= 0 else -1, state.flags if state else 0,
            entity.sprite.name if entity.sprite else "", int(entity.eid in engine.absent),
            devices.picture(level, entity.eid), _extra(engine, entity.eid)]


def _extra(engine: Engine, eid: int) -> list:
    """
    What scripts have changed of an entity and that is seen: [text, hidden], or nothing when it is as
    usual. hidden: 1 for that, and 2 for a door or something cracked that lets the light through.
    """
    ghost = _is_wall(engine, eid) and _ghost(engine, eid)
    said = [engine.labels.get(eid, ""), int(eid in engine.hidden) + 2 * ghost]
    return said if any(said) else []


def _is_wall(engine: Engine, eid: int) -> bool:
    return engine.has_component(eid, C.PROPERTIES) and any(engine.has_component(eid, one) for one in (C.SLIDE, C.CRACKED))


def _ghost(engine: Engine, eid: int) -> bool:
    return engine.get_component(eid, C.PROPERTIES).has_all_flags(EntityProperty.PHASABLE)


def _show_extra(engine: Engine, eid: int, extra: object) -> None:
    """Put an entity in this state, or ProtocolError."""
    if extra != [] and not (isinstance(extra, list) and len(extra) == 2 and type(extra[1]) is int
                            and extra[1] in range(4) and any(extra) and (extra[0] == "" or is_label(extra[0]))):
        raise ProtocolError("not what an entity shows")
    text, hidden = extra or ("", 0)
    if text:
        engine.labels[eid] = text
    else:
        engine.labels.pop(eid, None)
    (engine.hidden.add if hidden & 1 else engine.hidden.discard)(eid)
    if _is_wall(engine, eid):
        props = engine.get_component(eid, C.PROPERTIES)
        (props.add_flag if hidden & 2 else props.remove_flag)(EntityProperty.PHASABLE)


def is_label(text: object) -> bool:
    """A text that show_text could have written."""
    return isinstance(text, str) and 0 < len(text) <= LABEL and " ".join(text.split()) == text


def _changes(level: Level) -> list[list[int]]:
    """The cells that are not as in the file: [x, y, tile]."""
    first = AssetsRegistry.load_tilemap(level.tilemap.name).grid
    return [[x, y, tile] for y, (old, new) in enumerate(zip(first, level.tilemap.grid)) if old != new
            for x, tile in enumerate(new) if tile != old[x]]


# ----- Showing ----- #
def safe_name(name: object) -> str:
    """The name of a file of the game; ProtocolError when it could lead anywhere else."""
    if not isinstance(name, str) or not name or len(name) > 100 or any(sign in name for sign in '/\\:\0') or ".." in name:
        raise ProtocolError("not a name")
    return name


def apply(level: Level, picture: dict) -> None:
    """Put a level, loaded from the same file, in the state of a picture. ProtocolError when it cannot be."""
    try:
        entities = picture["entities"]
        _make(level, picture["made"])
        if len(entities) != len(level.entities) + 1:
            raise ProtocolError("not the same entities")
        for entity, shown in zip((level.player, *level.entities), entities):
            _show_entity(level, entity, shown)
        _show_tiles(level, picture["tiles"])
        if len(picture["items"]) > ITEMS:
            raise ProtocolError("too many things")
        for name, look in picture["items"]:
            AssetsRegistry.load_spritesheet(safe_name(name)).row_of(look)
        level.items = [(name, look) for name, look in picture["items"]]
        level.stunned, level.recharge[pulse.NAME] = number(picture["stunned"]), number(picture["recharge"])
        level.ring = None
        if picture["ring"] is not None:
            x, y, age = (number(value) for value in picture["ring"])
            level.ring = x, y, max(0.0, age)
        signs, glance = picture["signs"], picture["glance"]
        level.signs = None if signs is None else (*read_mark(signs[:2]), _hint(signs[2]))
        level.glance = None if glance is None else level.entities[whole(glance, len(level.entities) - 1)].eid
        x, y, zoom, shake, *wave = (number(value) for value in picture["camera"])
        if not 0.05 <= zoom <= 50 or len(wave) != 2:
            raise ProtocolError("not a camera")
        level.camera.pos = Vector2(x, y)
        level.camera.zoom, level.camera.shake, level.camera.wave = zoom, shake, tuple(wave)
    except ProtocolError:
        raise
    except MISTAKES as e:
        raise ProtocolError(f"unreadable state: {type(e).__name__}") from e


def _make(level: Level, made: object) -> None:
    """Have the entities made during the game, in their order, and forget those that are no more."""
    if not isinstance(made, list) or len(made) > MADE or not all(isinstance(one, list) and len(one) == 2 for one in made):
        raise ProtocolError("not entities")
    here = {(entity.made, entity.kind): entity for entity in level.entities[level.loaded:]}
    asked = [(whole(number, 2 ** 53), safe_name(kind)) for number, kind in made]
    if len({number for number, _ in asked}) != len(asked):
        raise ProtocolError("twice the same entity")
    for number, kind in asked:
        if (number == 0) != (kind == partner.KIND) or number and kind in spawning.PLAYERS \
                or not AssetsRegistry.exists("blueprint", kind):
            raise ProtocolError("no such entity")
    for one, entity in here.items():
        if one not in asked:
            spawning.forget(level, entity)
    if list(here) == asked:
        return
    del level.entities[level.loaded:]
    for number, kind in asked:
        entity = here.get((number, kind)) or AssetsRegistry.new_entity(level.engine, {"name": kind})
        entity.made = number
        level.entities.append(entity)


def number(value: object) -> float:
    """A coordinate, or ProtocolError."""
    result = float(value)
    if not isfinite(result) or abs(result) > FAR:
        raise ProtocolError("not a place")
    return result


def whole(value: object, most: int) -> int:
    """A whole number from 0 to most, or ProtocolError."""
    if type(value) is not int or not 0 <= value <= most:
        raise ProtocolError("not a number expected here")
    return value


def read_mark(value: object) -> Mark:
    """What the signs of a text are drawn from, or ProtocolError."""
    if not isinstance(value, list) or len(value) != 2:
        raise ProtocolError("not signs")
    return whole(value[0], 2 ** 32 - 1), max(1, whole(value[1], WORDS))


def _hint(value: object) -> str:
    if not isinstance(value, str) or len(value) > HINT:
        raise ProtocolError("not a hint")
    return value


def _show_entity(level: Level, entity: EntityData, shown: list) -> None:
    x, y, side, flags, sprite, absent, device, extra = shown
    engine = level.engine
    hitbox, xdir, state = (engine.get_component(entity.eid, one) for one in (C.HITBOX, C.XDIRECTION, C.STATE))
    if hitbox is not None:
        hitbox.pos = Vector2(number(x), number(y))
    if xdir is not None:
        xdir.value = 1.0 if side >= 0 else -1.0
    if state is not None:
        state.flags = int(flags)
    if sprite != (entity.sprite.name if entity.sprite else ""):
        entity.sprite = AssetsRegistry.load_spritesheet(safe_name(sprite)) if sprite else None
    devices.show(level, entity.eid, [number(value) for value in device])
    _show_extra(engine, entity.eid, extra)
    (engine.absent.add if absent else engine.absent.discard)(entity.eid)


def _show_tiles(level: Level, changes: list) -> None:
    tilemap, cells = level.tilemap, {}
    for x, y, tile in changes:
        if (any(type(value) is not int for value in (x, y, tile)) or not 0 <= x < tilemap.width
                or not 0 <= y < tilemap.height or not -1 <= tile < len(tilemap.tileset.tiles)):
            raise ProtocolError("no such cell")
        cells[x, y] = tile
    if [[x, y, tile] for (x, y), tile in cells.items()] == _changes(level):
        return
    first, changed = AssetsRegistry.load_tilemap(tilemap.name).grid, []
    for y, row in enumerate(tilemap.grid):
        for x, old in enumerate(row):
            new = cells.get((x, y), first[y][x])
            if new != old:
                row[x] = new
                changed.append((x, y))
    TilemapRenderer.update_tiles(tilemap, changed)
