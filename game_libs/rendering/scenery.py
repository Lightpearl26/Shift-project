# -*- coding: utf-8 -*-

"""
game_libs.rendering.scenery
___________________________________________________________________________________________________
Description:
    What the shaders add to a level: the light of the torches, that walls and bodies stop, the
    puddles, and the drops that fall in them.
    A tile gives light when its tileset says so: "light": {"x", "y": the flame in the tile,
    "reach": px, "color", "power"}. So does a body whose sprite says it, from its middle, with a
    halo of "halo" px; the light
    of the others takes its color when it goes through it. "see_through": true lets the light go through a solid tile.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from contextlib import contextmanager
from math import ceil, floor, sin, sqrt
from time import perf_counter
from typing import TYPE_CHECKING, Iterator, NamedTuple

# import external modules
import numpy as np
import pyvkgame as pv

# import game_libs
from ..ecs_core.pushes import is_solid
from ..geometry import Rect
from ..header import ComponentTypes as C
from .tilemap_renderer import TilemapRenderer

if TYPE_CHECKING:
    from ..level.level import Level
    from .gfx import Gfx

LIGHT_SHADER: str = "assets/shaders/torch_light.frag"
PART_SHADER: str = "assets/shaders/lit_part.frag"
HALO_SHADER: str = "assets/shaders/halo.frag"
PUDDLE_SHADER: str = "assets/shaders/puddle.frag"
CELL: int = 4                       # px of the level in a cell of the map of the light
WIDEST: int = 800                   # cells of this map: they are larger when more of the level is shown
WALL, BODY, SHINING = (255, 0, 0), (0, 255, 0), (0, 0, 255)
VEIL: float = 0.9                   # how much the light changes when it goes through a body that shines
ASLEEP: float = 0.25                # what is left of the light of a stunned one
GAIN: float = 7.0                   # how much brighter a dark place in full light is
AIR: float = 0.05                   # light that the air sends back
SHADE: float = 0.85                 # of a body
FALL: float = 900.0                 # px / s2
SWELL: float = 0.7                  # s a drop hangs before it falls
DROP = (150, 205, 215, 255)
NEVER: float = 99.0

View = tuple[float, float, float, float]            # left, top, width, height, in the level


class Torch(NamedTuple):
    """A light of the level: a flame, or a body that shines."""
    x: float
    y: float
    reach: float
    color: tuple[float, float, float]
    box: Rect | None = None         # of the body
    halo: float = 0.0               # px


def lights(level: Level, eid: int) -> bool:
    """Whether an entity has a light and a shadow: it is there, and seen."""
    return eid not in level.engine.absent and eid not in level.engine.hidden


# ----- Light ----- #
def torches(level: Level, view: View) -> list[Torch]:
    """Those that light something in view."""
    tilemap = level.tilemap
    found, size = [], tilemap.tileset.tile_size
    for tid, tile in enumerate(tilemap.tileset.tiles):
        if tile.light is None:
            continue
        light = tile.light
        reach, color = light["reach"], _color(light)
        (x0, y0), cells = _cells(tilemap, view, reach + size)
        for row, column in np.argwhere(cells == tid):
            x, y = (x0 + column) * size + light["x"], (y0 + row) * size + light["y"]
            if _near(view, x, y, reach):
                found.append(Torch(float(x), float(y), reach, color))
    return found


def shining(level: Level, view: View, ahead: float) -> list[Torch]:
    """The bodies that light something in view, like Sora. ahead: towards the next tick."""
    from .entity_renderer import EntityRenderer
    engine, found = level.engine, []
    for entity in (*level.entities, level.player):
        if entity is None or entity.sprite is None or entity.sprite.light is None or not lights(level, entity.eid):
            continue
        hitbox, state = engine.get_component(entity.eid, C.HITBOX), engine.get_component(entity.eid, C.STATE)
        if hitbox is None:
            continue
        light, asleep = entity.sprite.light, state is not None and state.has_flag("FREEZED")
        box = Rect(*EntityRenderer.place(entity.eid, hitbox, ahead), *hitbox.rect.size)
        if _near(view, *box.center, light["reach"]):
            found.append(Torch(*map(float, box.center), light["reach"], _color(light, ASLEEP if asleep else 1.0), box,
                               light.get("halo", 0.0)))
    return found


def _color(light: dict, left: float = 1.0) -> tuple[float, float, float]:
    """The color of a light, linear."""
    return tuple((v / 255) ** 2.2 * light.get("power", 1.0) * left for v in light["color"])


def _near(view: View, x: float, y: float, reach: float) -> bool:
    return view[0] - reach < x < view[0] + view[2] + reach and view[1] - reach < y < view[1] + view[3] + reach


def _cells(tilemap, view: View, more: float) -> tuple[tuple[int, int], np.ndarray]:
    """The tiles in view and some px around, with what surrounds the map; and where the first one is."""
    grid, size = TilemapRenderer.batch(tilemap).grid, tilemap.tileset.tile_size
    x0, y0 = (max(-1, floor((view[i] - more) / size)) for i in (0, 1))
    x1, y1 = (floor((view[i] + view[i + 2] + more) / size) + 1 for i in (0, 1))
    return (x0, y0), grid[y0 + 1:max(0, y1 + 1), x0 + 1:max(0, x1 + 1)]


def bodies(level: Level, ahead: float) -> tuple[list[Rect], list[Rect]]:
    """What stops the light like a wall, and what only leaves a shadow. ahead: towards the next tick."""
    from .entity_renderer import EntityRenderer
    engine, walls, living = level.engine, [], []
    for entity in (*level.entities, level.player):
        if entity is None or not lights(level, entity.eid):
            continue
        hitbox = engine.get_component(entity.eid, C.HITBOX)
        if hitbox is None:
            continue
        x, y = EntityRenderer.place(entity.eid, hitbox, ahead)
        rect = Rect(x, y, *hitbox.rect.size)
        if any(engine.has_component(entity.eid, kind) for kind in (C.CRACKED, C.SLIDE)):
            if is_solid(engine, entity.eid):
                walls.append(rect)
        elif engine.has_component(entity.eid, C.MASS):
            xdir = engine.get_component(entity.eid, C.XDIRECTION)
            flipped = xdir is not None and xdir.value < 0
            box = entity.sprite and entity.sprite.light_box(entity.eid, engine, flipped)
            across, down = entity.sprite.offset(entity.eid, engine, hitbox.size, flipped) if box else (0, 0)
            living.append(Rect(x + across + box[0], y + down + box[1], *box[2:]) if box else rect)
    return walls, living


def _shade(torch: Torch, living: list[Rect], most: float = SHADE) -> float:
    """How dark the shadows of a torch are: none when somebody passes in front of the flame."""
    near = min((sqrt(max(rect.left - torch.x, torch.x - rect.right, 0) ** 2
                     + max(rect.top - torch.y, torch.y - rect.bottom, 0) ** 2) for rect in living), default=0.0)
    return most * min(1.0, near / 40)


def _map_light(gfx: Gfx, level: Level, lights: list[Torch], view: View, ahead: float,
               now: float) -> tuple[pv.Texture, View]:
    """The light that each place receives, in a small picture, and where it goes in the level."""
    more = max(torch.reach for torch in lights)
    cell = CELL * max(1, ceil((view[2] + 2 * more) / (CELL * WIDEST)))
    left, top = (floor((view[i] - more) / cell) * cell for i in (0, 1))
    size = tuple(ceil((view[i] + 2 * more) / cell) + 2 for i in (2, 3))
    mask, lit = gfx.target("light_mask", *size), gfx.target("light", *size)

    walls, living = bodies(level, ahead)
    bright = [torch for torch in lights if torch.box]
    with gfx.view(mask, left, top, 1 / cell):
        tiles, tile = level.tilemap.tileset.tiles, level.tilemap.tileset.tile_size
        (x0, y0), cells = _cells(level.tilemap, view, more + tile)
        # beyond the map (-2), then nothing (-1), are the last two
        solid = np.array([bool(t.hitbox) and not t.see_through for t in tiles] + [True, False])
        ys, xs = np.nonzero(solid[np.where(cells < len(tiles), cells, -1)])
        if len(xs):
            gfx.draw_rects(np.stack(((xs + x0) * tile, (ys + y0) * tile), axis=1).astype(np.float32), tile,
                           np.full(len(xs), gfx.pack_color(WALL), np.uint32))
        for color, rects in ((SHINING, [torch.box for torch in bright]), (BODY, living), (WALL, walls)):
            for rect in rects:
                gfx.draw_rect((rect.x, rect.y, rect.w, rect.h), color)

    effect = gfx.effect(LIGHT_SHADER, pv.BlendMode.ADDITIVE)
    with gfx.layer(lit):
        gfx.renderer.clear((0.0, 0.0, 0.0, 1.0))
        for torch in lights:
            beat = now + torch.x * 0.37                 # each one burns in its own time
            power = 0.92 + 0.05 * sin(beat * 9) + 0.03 * sin(beat * 23)
            flame = torch.x + 1.5 * sin(beat * 7), torch.y + sin(beat * 11)
            veil = (0.0, 0.0, 0.0, 0.0)
            if torch.box:                               # it breathes, and does not veil its own light
                power, flame = _breath(now), (torch.x, torch.y)
            elif bright:
                nearest = min(bright, key=lambda other: (other.x - torch.x) ** 2 + (other.y - torch.y) ** 2)
                veil = (*nearest.color, _shade(torch, [other.box for other in bright], VEIL))
            gfx.renderer.apply(effect, mask, {
                "flame": ((flame[0] - left) / cell, (flame[1] - top) / cell), "reach": torch.reach / cell, "cell": float(cell),
                "color": (*(v * power for v in torch.color), _shade(torch, living)), "veil": veil})
    return lit, (left, top, size[0] * cell, size[1] * cell)


def _breath(now: float) -> float:
    """How strong the light of a body is: it goes up and down slowly."""
    return 0.94 + 0.06 * sin(now * 2.2)


def _draw_halos(gfx: Gfx, picture: pv.Texture, lit: pv.Texture, lights: list[Torch], view: View, now: float) -> None:
    """Around the bodies that shine, over all that is drawn."""
    zoom, effect = picture.size[0] / view[2], gfx.effect(HALO_SHADER, pv.BlendMode.ADDITIVE)
    with gfx.layer(picture):
        for torch in lights:
            if torch.halo:
                gfx.renderer.apply(effect, lit, {
                    "middle": ((torch.x - view[0]) * zoom, (torch.y - view[1]) * zoom), "zoom": zoom,
                    "reach": torch.halo * zoom * _breath(now), "clock": now % 3600, "color": (*torch.color, 1.0)})


@contextmanager
def _blend(gfx: Gfx, mode: pv.BlendMode) -> Iterator[None]:
    before, gfx.renderer.sprite_blend = gfx.renderer.sprite_blend, mode
    yield
    gfx.renderer.sprite_blend = before


def _draw_flat(gfx: Gfx, picture: pv.Texture) -> None:
    """Cover the surface with a picture of its size, whatever the camera."""
    camera, gfx.renderer.camera = gfx.renderer.camera, None
    gfx.draw_image(picture, 0, 0, size=gfx.surface)
    gfx.renderer.camera = camera


def _light(gfx: Gfx, picture: pv.Texture, lit: pv.Texture, place: View) -> None:
    """Light a picture: what is there shines by itself, times the light, and the air a little."""
    def draw_map(alpha: float = 1.0) -> None:
        gfx.draw_image(lit, *place[:2], size=place[2:], smooth=True, tint=(255 * alpha,) * 3)

    bright = gfx.target("bright", *picture.size)
    with gfx.layer(bright):
        gfx.renderer.apply(gfx.effect(PART_SHADER), picture, {"gain": GAIN})
        with _blend(gfx, pv.BlendMode.MULTIPLY):
            draw_map()
    with gfx.layer(picture), _blend(gfx, pv.BlendMode.ADDITIVE):
        _draw_flat(gfx, bright)
        draw_map(AIR)


# ----- Water ----- #
def _boxes(level: Level, kind: C) -> list[tuple[int, Rect]]:
    engine = level.engine
    return [(eid, engine.get_component(eid, C.HITBOX).rect) for eid in engine.active_with(kind, C.HITBOX)
            if eid not in engine.hidden]


def landing(level: Level, leak: Rect) -> float:
    """How low the drops of a leak fall: to the water, or to the ground."""
    x, tile = leak.centerx, level.tilemap.tileset.tile_size
    water = [rect.top for _, rect in _boxes(level, C.WATER) if rect.left <= x < rect.right and rect.top >= leak.top]
    low = min(water, default=level.tilemap.height * tile)
    row = leak.bottom // tile
    while row * tile < low and not level.tilemap.colliderect(Rect(x, row * tile, 1, 1)):
        row += 1
    return min(low, row * tile)


def drop(now: float, every: float, height: float) -> tuple[float, float]:
    """The last drop of a leak: how far it has gone, in px, and the seconds since it landed (negative: not yet)."""
    fall = sqrt(2 * max(0.0, height) / FALL)
    age = now % max(every, SWELL + fall + 0.05) - SWELL
    return min(height, FALL * max(0.0, age) ** 2 / 2), age - fall


def draw_leak(gfx: Gfx, level: Level, eid: int, now: float | None = None) -> None:
    """A crack that drips, and its drop, inside a world camera."""
    rect, every = level.engine.get_component(eid, C.HITBOX).rect, level.engine.get_component(eid, C.LEAK).every
    now, x, top = perf_counter() if now is None else now, rect.centerx, rect.top
    for dx, high in ((-8, 4), (-4, 8), (0, 12), (4, 6), (8, 4)):
        gfx.draw_rect((x + dx - 2, top, 4, high), (12, 22, 34, 200))
    height = landing(level, rect) - top - 14
    gone, landed = drop(now, every, height)
    if landed < 0:
        long = 4 + min(6, gone / 12)
        gfx.draw_rect((x - 2, top + 10 + gone, 4, long), DROP)
    elif landed < 0.3:                                  # what jumps when it lands
        for side in (-1, 1):
            up = 60 * landed - 260 * landed ** 2
            gfx.draw_rect((x - 1 + side * (3 + 45 * landed), top + 12 + height - 4 * up, 3, 3), DROP)


def _rings(level: Level, water: Rect, now: float) -> tuple[float, float, float, float]:
    """Where the drops fall in the water, from its left, and how long ago the last three did."""
    for eid, leak in _boxes(level, C.LEAK):
        if water.left <= leak.centerx < water.right and landing(level, leak) == water.top:
            height, every = water.top - leak.top - 14, level.engine.get_component(eid, C.LEAK).every
            landed, turn = drop(now, every, height)[1], max(every, SWELL + sqrt(2 * height / FALL) + 0.05)
            ages = [landed + turn * i for i in range(4) if landed + turn * i >= 0][:3]
            return (leak.centerx - water.left, *ages)
    return (0.0, NEVER, NEVER, NEVER)


# ----- Both ----- #
@contextmanager
def scenery(gfx: Gfx, level: Level, view: View, ahead: float = 1.0, now: float | None = None) -> Iterator[None]:
    """
    Light what is drawn inside, then show it in the puddles.

    Args:
        - view (View): What the current world camera shows. It covers the whole surface.
        - ahead (float): Progress towards the next logic tick.
        - now (float | None): Seconds, for what moves.
    """
    water = [rect for _, rect in _boxes(level, C.WATER)
             if rect.left < view[0] + view[2] and rect.right > view[0] and rect.top < view[1] + view[3] and rect.bottom > view[1]]
    lights = torches(level, view) + shining(level, view, ahead)
    if not water and not lights:
        yield
        return
    now, picture = perf_counter() if now is None else now, gfx.target("scenery", *gfx.surface)
    with gfx.layer(picture):
        gfx.renderer.clear((0.0, 0.0, 0.0, 1.0))
        yield
    if lights:
        lit, place = _map_light(gfx, level, lights, view, ahead, now)
        _light(gfx, picture, lit, place)
        _draw_halos(gfx, picture, lit, lights, view, now)
    _draw_flat(gfx, picture)
    zoom = gfx.surface[0] / view[2]
    for rect in water:
        gfx.renderer.apply(gfx.effect(PUDDLE_SHADER, pv.BlendMode.ALPHA), picture, {
            "rect": ((rect.x - view[0]) * zoom, (rect.y - view[1]) * zoom, rect.w * zoom, rect.h * zoom),
            "zoom": zoom, "clock": now % 3600, "drops": _rings(level, rect, now)})


def load_shaders(gfx: Gfx) -> None:
    """Ahead of the first level that needs them."""
    gfx.effect(LIGHT_SHADER, pv.BlendMode.ADDITIVE)
    gfx.effect(PART_SHADER)
    gfx.effect(HALO_SHADER, pv.BlendMode.ADDITIVE)
    gfx.effect(PUDDLE_SHADER, pv.BlendMode.ALPHA)
