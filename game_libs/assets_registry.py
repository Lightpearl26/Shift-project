#-*- coding: utf-8 -*-

"""
SHIFT PROJECT libs
____________________________________________________________________________________________________
Assets registry lib
version : 1.0
____________________________________________________________________________________________________
Contains assets registry systems
____________________________________________________________________________________________________
(c) Lafiteau Franck
"""

# import external modules
from __future__ import annotations
from typing import TYPE_CHECKING, Callable
from os import listdir
from os.path import isdir, isfile, join, splitext
from copy import deepcopy
from dataclasses import replace
from json import loads
from pyvkgame import Region

# import header
from .header import BOTH, KAEL, SORA, ComponentTypes as C

# import tilemap components
from .level.tilemap import (
    TileData,
    TilesetData,
    TilemapData,
    TilemapParallaxData,
    FixedParallaxData,
    ParallaxData
)

# import entity components
from .level.entity import EntityBlueprint, EntityData, Player
from .level.sprite import SpriteSheet

# import level
from .level.level import Level

# import camera
from .level.components import Camera

# import AssetsCache
from .assets_cache import AssetsCache
from .managers.display import DisplayManager

# import config
from . import config

# import logger
from . import logger

# import ai script parser
from .ecs_core.ai.components import commands_of, parse_ai_script

# import dialog parser
from .dialog.parser import parse_dialogs

# import cinematic parser
from .cinematic.script import Cinematic, parse as parse_cinematic

if TYPE_CHECKING:
    from .ecs_core.engine import Engine
    from .dialog.component import Dialog
    Asset = TilemapData | EntityBlueprint | TilesetData | Level | dict | Dialog


def _who(tile: dict, key: str) -> str:
    """Kael, Sora or both, as a tile says it; both when it says nothing, or something else."""
    return tile[key] if tile.get(key) in (KAEL, SORA) else BOTH


# ----- AssetsRegistry ----- #
# kind -> folder and extension of its files
ASSET_FILES: dict[str, tuple[str, str]] = {
    "tileset": (config.TILESET_DATA_FOLDER, ".json"),
    "tilemap": (config.TILEMAP_FOLDER, ".json"),
    "blueprint": (config.BLUEPRINTS_FOLDER, ".json"),
    "level": (config.LEVELS_FOLDER, ".json"),
    "ai_script": (config.AI_SCRIPTS_FOLDER, ".ai"),
    "dialog": (config.DIALOGS_FOLDER, ".dlg"),
    "spritesheet": (config.SPRITES_FOLDER, ".json"),
    "cinematic": (config.CINEMATICS_FOLDER, ".json"),
}
DELETED: str = ".supprime"      # after the name of a draft: the file it stands for is removed


class AssetsRegistry:
    """
    Registry of all assets of the game
    """
    _tilesets: dict[str, TilesetData] = {}
    _tilemaps: dict[str, TilemapData] = {}
    _parallax: dict[tuple, ParallaxData] = {}
    _blueprints: dict[str, EntityBlueprint] = {}
    _ai_scripts: dict[str, dict] = {}
    _dialogs: dict[str, Dialog] = {}
    _spritesheets: dict[str, SpriteSheet] = {}
    _cinematics: dict[str, Cinematic] = {}

    # folder of the drafts of the editor, read before the files of the game; None: the game as it is
    drafts: str | None = None

    # (kind, name) -> dict, or text for scripts and dialogs: read instead of the file
    _memory: dict[tuple[str, str], dict | str] = {}

    # ----- Sources ----- #
    @classmethod
    def set_memory(cls, kind: str, name: str, raw: dict | str) -> None:
        """
        Make the next loads of an asset read raw (its JSON data, or the text of an "ai_script"
        or a "dialog") instead of its file. raw is copied at load time, never modified.
        """
        cls._memory[(kind, name)] = raw
        cls.invalidate(kind, name)

    @classmethod
    def clear_memory(cls) -> None:
        """Forget every set_memory() and what was built from it."""
        kept, cls._memory = cls._memory, {}
        for kind, name in kept:
            cls.invalidate(kind, name)

    @classmethod
    def invalidate(cls, kind: str, name: str) -> None:
        """Drop an asset from the cache, with everything built from it."""
        if kind in ("tileset", "tilemap"):      # tilemaps hold their tileset and backgrounds
            cls._tilemaps.clear()
            cls._parallax.clear()
        if kind == "dialog":                    # one file may hold several dialogs
            cls._dialogs.clear()
        caches = {"tileset": cls._tilesets, "blueprint": cls._blueprints,
                  "ai_script": cls._ai_scripts, "spritesheet": cls._spritesheets,
                  "cinematic": cls._cinematics}
        if kind in caches:
            caches[kind].pop(name, None)

    @classmethod
    def _file(cls, kind: str, name: str) -> str:
        """Path of an asset, or of its draft, even when it is removed there."""
        folder, ext = ASSET_FILES[kind]
        path = join(folder, f"{name}{ext}")
        if cls.drafts is not None:
            draft = join(cls.drafts, path)
            if isfile(draft) or isfile(draft + DELETED):
                return draft
        return path

    @classmethod
    def _read(cls, kind: str, name: str) -> dict | str:
        """Raw content of an asset: from memory when set, else from its file."""
        if (kind, name) in cls._memory:
            return deepcopy(cls._memory[(kind, name)])
        ext = ASSET_FILES[kind][1]
        with open(cls._file(kind, name), "r", encoding="utf-8") as file:
            content = file.read()
        return loads(content) if ext == ".json" else content

    @classmethod
    def exists(cls, kind: str, name: str) -> bool:
        """There is something to read under this name."""
        return (kind, name) in cls._memory or isfile(cls._file(kind, name))

    @classmethod
    def clear_cache(cls) -> None:
        """
        Clear registry cache
        """
        cls._tilesets.clear()
        cls._tilemaps.clear()
        cls._parallax.clear()
        cls._blueprints.clear()
        cls._ai_scripts.clear()
        cls._dialogs.clear()
        cls._spritesheets.clear()
        cls._cinematics.clear()

        logger.debug("AssetsRegistry cache cleared")

    @classmethod
    def load_tileset(cls, tileset_name: str) -> TilesetData:
        """
        Load and return the Tileset named by tileset_name
        If already loaded once return it from cache
        """

        if tileset_name not in cls._tilesets:
            tiles = []
            data: dict = cls._read("tileset", tileset_name)
            tsize = data.get("tile_size", 48)
            images = {
                f: AssetsCache.load_image(join(config.TILESET_GRAPHICS_FOLDER, f))
                for f in data.get("files")
            }
            tile: dict
            for tile in data.get("tiles"):
                w, h = config.AUTOTILING_SHAPES[tile.get("type", "unique")]
                graphics = tuple(
                    Region(images[tile.get("file")], (fx*tsize, fy*tsize, w*tsize, h*tsize))
                    for fx, fy in tile.get("frames")
                )
                tiles.append(
                    TileData(
                        graphics,
                        size=tsize,
                        hitbox=tile.get("hitbox"),
                        autotilebitmask=tile.get("type"),
                        animation_delay=tile.get("animation_delay", 0.333),
                        blueprint=tile,
                        light=tile.get("light"),
                        see_through=bool(tile.get("see_through", False)),
                        stops=_who(tile, "stops"),
                        seen_by=_who(tile, "seen_by")
                    )
                )
                logger.debug(f"Tile loaded: {tile}")

            cls._tilesets[tileset_name] = TilesetData(tileset_name, tiles, tsize)
            logger.info(f"Tileset [{tileset_name}] loaded and cached")

        logger.info(f"Tileset [{tileset_name}] loaded successfully")
        return cls._tilesets[tileset_name]

    @classmethod
    def load_parallax(cls, parallax_key: dict) -> ParallaxData:
        """
        Load a parallax with its dict identity
        If already loaded once return it from cache
        """
        key = tuple(parallax_key.items())
        if key not in cls._parallax:
            parallax_type = parallax_key.get("type")

            if parallax_type == "img":
                img = AssetsCache.load_image(parallax_key.get("path"))
                cls._parallax[key] = FixedParallaxData(img, parallax_key)
            elif parallax_type == "tilemap":
                tm: TilemapData = cls.load_tilemap(parallax_key.get("name"))
                cls._parallax[key] = TilemapParallaxData(tm, parallax_key)
                
            logger.info(f"Parallax [{parallax_key}] loaded and cached")

        logger.info(f"Parallax [{parallax_key}] loaded successfully")
        return cls._parallax[key]

    @classmethod
    def load_tilemap(cls, tilemap_name: str) -> TilemapData:
        """
        Load and return the Tileamp named by tilemap_name
        If already loaded once return it from cache
        """
        if tilemap_name not in cls._tilemaps:
            data: dict = cls._read("tilemap", tilemap_name)
            width, height = data.get("size")
            bgm = data.get("bgm")
            bgs = data.get("bgs")
            tileset = cls.load_tileset(data.get("tileset"))
            grid = data.get("tiles")
            parallax = [cls.load_parallax(d) for d in data.get("parallax", [])]

            cls._tilemaps[tilemap_name] = TilemapData(
                tilemap_name,
                width, height,
                tileset,
                bgm,
                bgs,
                grid,
                parallax
            )
            logger.info(f"Tilemap [{tilemap_name}] loaded and cached")
        return cls._tilemaps[tilemap_name]

    @classmethod
    def load_blueprint(cls, blueprint_name: str) -> EntityBlueprint:
        """
        Load and return the Blueprint named blueprint_name
        If already loaded return it from cache
        """
        if blueprint_name not in cls._blueprints:
            data = cls._read("blueprint", blueprint_name)
            cls._blueprints[blueprint_name] = EntityBlueprint(
                blueprint_name,
                data.get("components", []),
                data.get("overrides", {}),
                data.get("sprite"),
                data.get("label", "")
            )
            logger.info(f"Blueprint [{blueprint_name}] loaded and cached")

        logger.info(f"Blueprint [{blueprint_name}] loaded successfully")
        return cls._blueprints[blueprint_name]

    @classmethod
    def load_level(cls, level_name: str, engine: Engine, nav: bool = True, scene: str | None = None) -> Level:
        """
        Build the Level named level_name in engine (reset first). nav: prepare the pathfinding
        graphs of its AI entities, which only a running game needs. scene: the only one that will
        be played there, instead of the one it starts with.
        """
        data: dict = cls._read("level", level_name)
        engine.reset()
        tilemap = cls.load_tilemap(data.get("tilemap"))
        level = Level(
            level_name,
            engine,
            replace(tilemap, grid=[row[:] for row in tilemap.grid]),    # scenes may change it
            Camera.from_dict(data.get("camera") or {}),
            None,
            data.get("systems", config.SYSTEM_PRIORITY),
            [],
            cinematic=(data.get("cinematic") if scene is None else scene) or ""
        )
        level.player = cls.new_entity(
            engine,
            {"name": "player", "sprite": "player", "overrides": data.get("player", {})},
            is_player=True
        )
        for entity_data in data.get("entities", []):
            entity = cls.new_entity(engine, entity_data)
            level.entities.append(entity)
        level.loaded = len(level.entities)

        cast = cls._cast(level)
        cls.prepare(level, cast)
        if nav:
            cls._build_nav(level, cast)

        DisplayManager.reset_history()
        logger.info(f"Level [{level_name}] loaded successfully")
        return level

    @classmethod
    def _cast(cls, level: Level) -> list[tuple[Engine, int]]:
        """The entities of a level that have a script, then one of each type that scripts may make there."""
        from .ecs_core.engine import Engine
        from .spawning import PLAYERS
        cast = [(level.engine, eid) for eid in level.engine.get_entities_with(C.AI)]
        aside, seen = Engine(), set(PLAYERS)
        for engine, eid in cast:                        # it grows meanwhile: what is made may make others
            if not engine.has_component(eid, C.AI):
                continue
            for name, kargs in commands_of(engine.get_component(eid, C.AI).logic):
                kind = str(kargs.get("kind"))
                if name in ("create", "create_here", "launch") and kind not in seen:
                    seen.add(kind)
                    try:
                        cast.append((aside, cls.new_entity(aside, {"name": kind}).eid))
                    except Exception as e:              # said again when it is asked for
                        logger.warning(f"Type [{kind}] not prepared: {e}")
        return cast

    @classmethod
    def forget_entity(cls, eid: int) -> None:
        """An entity is no more: no image keeps where its animation was."""
        for sheet in cls._spritesheets.values():
            sheet.forget(eid)

    @classmethod
    def prepare(cls, level: Level, cast: list[tuple[Engine, int]] | None = None) -> None:
        """Read now the images that the scripts of a level may ask for: the game does not stop to do it."""
        for engine, eid in cls._cast(level) if cast is None else cast:
            if not engine.has_component(eid, C.AI):
                continue
            for name, kargs in commands_of(engine.get_component(eid, C.AI).logic):
                if name == "show_image" and kargs.get("image") is not None:
                    try:
                        cls.load_spritesheet(str(kargs["image"]))
                    except Exception as e:          # whatever a damaged file causes: said again when it is asked for
                        logger.warning(f"Image [{kargs['image']}] not prepared: {e}")

    @classmethod
    def _build_nav(cls, level: Level, cast: list[tuple[Engine, int]]) -> None:
        """Build (or read from cache) the pathfinding graphs now rather than on the first move."""
        from .navigation import nav_dt
        from .navigation.service import NavService
        from .ecs_core.ai.components import Idle
        from .ecs_core.ai.runtime import paces_of, set_pace
        from .ecs_core.physics import Body
        from .cinematic.stage import maps_of
        level.nav = NavService(level.tilemap, nav_dt())
        bodies = []
        for engine, eid in cast:
            if eid == level.player.eid and engine is level.engine:
                continue
            if (all(engine.has_component(eid, c) for c in (C.AI, C.MASS, C.WALK))
                    and not isinstance(engine.get_component(eid, C.AI).logic, Idle)):
                for percent in paces_of(engine, eid):
                    set_pace(engine, eid, percent)
                    bodies.append(Body.from_engine(engine, eid))
                    level.nav.graph_for(bodies[-1])
        for tilemap in maps_of(level) if bodies else ():        # as the scenes will change it
            for body in bodies:
                level.nav.prepare(body, tilemap)

    @classmethod
    def new_entity(cls, engine: Engine, entity_data: dict, is_player: bool=False) -> EntityData:
        """
        Create a EntityData from entity_data
        if is_player is True return a Player instance instead
        """
        entity_blueprint = cls.load_blueprint(entity_data.get("name"))
        logger.info(f"Creating entity from blueprint: {entity_blueprint.name}")
        eid = engine.new_entity()
        sprite_name = entity_data.get("sprite", entity_blueprint.sprite)
        sprite = cls.load_spritesheet(sprite_name) if sprite_name else None

        for comp_name in entity_blueprint.components:
            overrides = {
                **entity_blueprint.overrides.get(comp_name, {}),
                **entity_data.get("overrides", {}).get(comp_name, {})
            }
            engine.add_component(eid, C.from_str(comp_name), overrides)

        logger.info(f"Entity [{entity_blueprint.name}] created with eid {eid}")
        if is_player:
            return Player(eid, engine, sprite, entity_data.get("overrides", {}), kind=entity_blueprint.name,
                          first_sprite=sprite)
        return EntityData(eid, engine, sprite, entity_data.get("overrides", {}),
                          str(entity_data.get("id") or ""), entity_blueprint.name, sprite)

    @classmethod
    def list_assets(cls, asset_type: str) -> list[str]:
        """
        Return a list of available assets by type (from filesystem).
        asset_type: "tileset" | "tilemap" | "blueprint" | "level | ai_script | dialog | cinematic"
        """
        if asset_type not in ASSET_FILES:
            raise ValueError(f"Unknown asset type: {asset_type}")
        folder, ext = ASSET_FILES[asset_type]
        folders = [folder] if cls.drafts is None else [folder, join(cls.drafts, folder)]
        names = dict.fromkeys(
            splitext(f)[0]
            for place in folders if isdir(place)        # made with the first asset of this type
            for f in listdir(place)
            if f.endswith(ext)
        )
        return [name for name in names if cls.drafts is None or isfile(cls._file(asset_type, name))]

    @classmethod
    def list_all_assets(cls) -> dict[str, list[str]]:
        """
        Return the mapping of all avaiable assets
        """
        return {
            asset_type: cls.list_assets(asset_type)
            for asset_type in ["tileset", "tilemap", "blueprint", "level", "ai_script", "dialog", "spritesheet",
                               "cinematic"]
        }

    @classmethod
    def load_ai_script(cls, script_name: str) -> dict:
        """
        Load and return the AI script named by script_name
        If already loaded once return it from cache
        """
        if script_name not in cls._ai_scripts:
            cls._ai_scripts[script_name] = parse_ai_script(cls._read("ai_script", script_name))
            logger.info(f"AI script [{script_name}] loaded and cached")
        return cls._ai_scripts[script_name]

    @classmethod
    def load_dialog(cls, dialog_name: str) -> Dialog:
        """
        Load and return the Dialog named by dialog_name
        If already loaded once return it from cache
        """
        if dialog_name not in cls._dialogs:
            dialogs = parse_dialogs(cls._read("dialog", dialog_name))
            # Cache all dialogs from the file
            for name, dialog in dialogs.items():
                if name not in cls._dialogs:
                    cls._dialogs[name] = dialog
            logger.info(f"Dialog file [{dialog_name}.dlg] loaded and cached ({len(dialogs)} dialogs)")

        if dialog_name not in cls._dialogs:
            raise ValueError(f"Dialog [{dialog_name}] not found in [{dialog_name}.dlg]")

        return cls._dialogs[dialog_name]

    @classmethod
    def load_cinematic(cls, cinematic_name: str) -> Cinematic:
        """
        Load and return the scene named by cinematic_name
        If already loaded once return it from cache
        """
        if cinematic_name not in cls._cinematics:
            cls._cinematics[cinematic_name] = parse_cinematic(cinematic_name,
                                                              cls._read("cinematic", cinematic_name))
            logger.info(f"Cinematic [{cinematic_name}] loaded and cached")
        return cls._cinematics[cinematic_name]

    @classmethod
    def load_spritesheet(cls, spritesheet_name: str) -> SpriteSheet:
        """
        Load and return the SpriteSheet named by spritesheet_name
        If already loaded once return it from cache
        """
        if spritesheet_name not in cls._spritesheets:
            data: dict = cls._read("spritesheet", spritesheet_name)
            image_path = data.get("image")
            if not image_path:
                raise ValueError(f"SpriteSheet [{spritesheet_name}] is missing 'image' field")
            image_path = join(config.SPRITES_FOLDER, image_path)
            data["image"], data["alpha"] = AssetsCache.load_image(image_path), AssetsCache.load_alpha(image_path)
            sprite_sheet = SpriteSheet.from_dict(data)
            cls._spritesheets[spritesheet_name] = sprite_sheet
            logger.info(f"SpriteSheet [{spritesheet_name}] loaded and cached")
        return cls._spritesheets[spritesheet_name]

    @classmethod
    def load_all_assets(cls) -> None:
        """
        Load all available assets stored in assets folders
        """
        # first we list all assets
        assets = cls.list_all_assets()
        loaders: dict[str, Callable[[str], Asset]] = {
            "tileset": cls.load_tileset,
            "tilemap": cls.load_tilemap,
            "blueprint": cls.load_blueprint,
            "ai_script": cls.load_ai_script,
            "dialog": cls.load_dialog,
            "spritesheet": cls.load_spritesheet
        }
        for asset_type, loader in loaders.items():
            for asset in assets[asset_type]:
                loader(asset)
