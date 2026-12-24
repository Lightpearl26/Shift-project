# -*- coding: utf-8 -*-

"""
game_libs.rendering.entity_renderer
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 2.0
___________________________________________________________________________________________________
Description:
    Renders the entities and the player, interpolated between two logic ticks: their sprite
    frame when they have one. The editor shows the hitbox of the others as a translucent rectangle.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
from __future__ import annotations
from typing import TYPE_CHECKING

# import game components
from ..header import ComponentTypes as C
from .device_view import draw_door, draw_time
from .scenery import draw_leak

if TYPE_CHECKING:
    from ..ecs_core.components import Hitbox
    from ..level.level import Level
    from ..level.entity import EntityData
    from .gfx import Gfx

ENTITY_COLOR = (255, 0, 0, 100)
PLAYER_COLOR = (0, 255, 0, 100)
OUT: float = 0.3            # what is left of the light of who is stunned


# ----- EntityRenderer class ----- #
class EntityRenderer:
    """
    Renderer of the entities
    """
    _last_pos: dict[int, tuple[int, int]] = {}

    @classmethod
    def update(cls, level: Level) -> None:
        """Remember the entity positions after a logic tick."""
        for entity in (*level.entities, level.player):
            hitbox = entity and level.engine.get_component(entity.eid, C.HITBOX)
            if hitbox is not None:
                cls._last_pos[entity.eid] = hitbox.rect.topleft

    @classmethod
    def place(cls, eid: int, hitbox: Hitbox, alpha: float) -> tuple[int, int]:
        """Top-left corner of an entity on its way to the next logic tick."""
        cx, cy = hitbox.rect.topleft
        px, py = cls._last_pos.get(eid, (cx, cy))
        return int(px + (cx - px) * alpha), int(py + (cy - py) * alpha)

    @classmethod
    def render(cls, level: Level, gfx: Gfx, alpha: float, bare: bool = False) -> None:
        """Render the entities then the player, inside gfx.world(). bare: show those without an image too."""
        for entity in level.entities:
            cls._render_entity(entity, level, gfx, alpha, ENTITY_COLOR if bare else None)
        if level.player is not None:
            cls._render_entity(level.player, level, gfx, alpha, PLAYER_COLOR if bare else None)

    @classmethod
    def _render_entity(cls, entity: EntityData, level: Level, gfx: Gfx, alpha: float,
                       color: tuple[int, int, int, int] | None) -> None:
        engine = level.engine
        hitbox = engine.get_component(entity.eid, C.HITBOX)
        if hitbox is None or entity.eid in engine.absent or entity.eid in engine.hidden:
            return
        if engine.has_component(entity.eid, C.WATER):       # scenery() draws it
            return
        if engine.has_component(entity.eid, C.LEAK):
            draw_leak(gfx, level, entity.eid)
            return
        x, y = cls.place(entity.eid, hitbox, alpha)
        sprite = entity.sprite
        if sprite is None:
            if color is not None:
                gfx.track_motion(entity.eid, x, y, *hitbox.size)
                gfx.draw_rect((x, y, *hitbox.size), color)
            return
        xdir = engine.get_component(entity.eid, C.XDIRECTION)
        frame = sprite.get_frame(entity.eid, engine)
        if engine.has_component(entity.eid, C.SLIDE):
            draw_door(gfx, sprite, frame, hitbox.rect)
            return
        if entity.eid in engine.timers:
            draw_time(gfx, *engine.timers[entity.eid][:2], hitbox.rect)
        flipped = xdir is not None and xdir.value < 0
        across, down = sprite.offset(entity.eid, engine, hitbox.size, flipped)
        x, y = x + across, y + down
        gfx.track_motion(entity.eid, x, y, *frame[2:], sprite.drawn(frame, flipped))
        state = engine.get_component(entity.eid, C.STATE)
        gfx.draw_image(sprite.image, x, y, src=frame, alpha=OUT if state and state.has_flag("FREEZED") else 1.0,
                       flip_x=flipped)
