# -*- coding: utf-8 -*-

"""
game_libs.net.mirror
___________________________________________________________________________________________________
Description:
    The screen of Sora: the level is loaded here, but everything in it is where the computer of Kael
    says. Nothing is computed: neither scripts, nor moves, nor ways. Only the camera is its own: it
    follows Sora, except during a scene, which both see from the same place.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from collections import deque
from typing import TYPE_CHECKING

# import game_libs
from .. import logger, partner
from ..assets_registry import AssetsRegistry
from ..cinematic.overlay import draw_overlay
from ..dialog.runtime import DialogRuntime
from ..ecs_core import systems
from ..ecs_core.engine import Engine
from ..geometry import Vector2
from ..header import ComponentTypes as C
from ..level.components import clamp_camera
from ..level_session import MAX_SUBSTEPS, LevelSession
from ..managers.audio import AudioManager
from ..managers.event import EventManager, KeyState
from ..managers.options import OptionsManager
from ..notebook import Entry
from ..rendering.abilities import draw_icons
from ..rendering.device_view import draw_items
from ..rendering.entity_renderer import EntityRenderer
from ..rendering.level_renderer import LevelRenderer
from ..rendering.name_tag import draw_name
from ..rendering.notice_view import draw_notice
from ..rendering.reading_view import draw_reading
from .keys import asks_pause, pack
from .link import LOST, Link
from .protocol import ProtocolError
from .state import ENTRIES, MISTAKES, apply, number, read_mark, safe_name, whole

if TYPE_CHECKING:
    from ..rendering.gfx import Gfx

BUFFER: int = 2             # pictures waiting without having to hurry
LATE: int = 5               # over that many, only the last one counts
JUMP: float = 200.0         # px in a tick: not a move, it is shown there at once
QUIET: float = 1.0          # seconds without a picture after which Sora is told
VEILS: tuple[str, ...] = ("black", "bars", "skip", "veil")


# ----- MirrorSession class ----- #
class MirrorSession(LevelSession):
    """
    MirrorSession object

    Attributes:
        - ended (str): Why the game is over; empty before.
        - notice (str): What the game waits for; empty when it goes on.
    """

    def __init__(self, link: Link) -> None:
        super().__init__("", scenes=False)
        self.ended: str = ""
        self._link: Link = link
        self._pictures: deque[dict] = deque()
        self._shown_serial: int | None = None
        self._veils: dict[str, float] = dict.fromkeys(VEILS, 0.0)
        self._last_veils: dict[str, float] = dict(self._veils)
        self._talk: DialogRuntime | None = None
        self._staged: bool = False              # a scene is played
        self._story: tuple[list[Entry], int] = [], 0
        self._kael_away: bool = False           # the other player has paused the game
        self._quiet: float = 0.0                # seconds since the last picture

    # ----- Life cycle ----- #
    def load(self) -> None:
        """Nothing yet: the other computer says which level."""

    def enter(self) -> None:
        super().enter()
        self._link.send({"kind": "pause", "on": False})

    def leave(self) -> None:
        self._link.send(pack({}))               # nothing is held during a pause
        self._link.send({"kind": "pause", "on": True})
        super().leave()

    def idle(self, dt: float) -> None:
        """Time goes by behind the pause of Sora: only the last picture will count, and the end is seen."""
        self._listen(sounds=False)
        while len(self._pictures) > 1:
            self._pictures.popleft()

    @property
    def notice(self) -> str:
        if self._kael_away:
            return "Kael a mis le jeu en pause"
        return "En attente de Kael..." if self._quiet > QUIET and not self.ended else ""

    def _listen(self, sounds: bool = True) -> None:
        """Hear what the other computer says."""
        try:
            messages = self._link.poll()
            late = sum(message["kind"] == "state" for message in messages) > LATE
            for message in messages:
                if message["kind"] != "sound" or sounds and not late:       # after a pause, they are over
                    self._take(message)
        except ProtocolError as e:
            self._misled(e)
        if self._link.reason:
            self.ended = self.ended or self._link.reason

    def _misled(self, error: ProtocolError) -> None:
        """What the other computer says makes no sense: the game stops there."""
        logger.warning(f"[MirrorSession] {error}")
        self._link.close()
        self.ended = LOST

    def close(self) -> None:
        """Leave the game."""
        self._link.close()

    def swap(self) -> bool:
        """Never: Kael is played on the other computer."""
        return False

    def keys(self, dt: float) -> dict[str, KeyState]:
        """What the player holds during a tick."""
        EventManager.update(dt)
        return EventManager.get_keys()

    # ----- Frame ----- #
    def update(self, dt: float) -> None:
        """Send the keys and show the pictures, at the pace of the game."""
        OptionsManager.play_as("sora")
        self._listen()
        try:
            if self._late:                      # a level has just been loaded
                dt, self._late = 0.0, False
            self._quiet += dt
            self._named_for -= dt
            if self._named_for <= 0:
                self.named = ""
            self._accumulator += dt
            for _ in range(MAX_SUBSTEPS):
                if self._accumulator < self._fixed_dt:
                    break
                self._accumulator -= self._fixed_dt
                self._link.send(pack(self.keys(self._fixed_dt)))
                self._tick(self._fixed_dt)
            else:
                self._accumulator = 0.0
        except ProtocolError as e:
            self._misled(e)
        self._alpha = min(self._accumulator / self._fixed_dt, 1.0)
        if self._link.reason:
            self.ended = self.ended or self._link.reason

    def _take(self, message: dict) -> None:
        if message["kind"] == "state":
            self._pictures.append(message)
            self._quiet = 0.0
        elif message["kind"] == "pause":
            self._kael_away = asks_pause(message)
        elif message["kind"] == "sound":
            self._play(message)
        elif message["kind"] == "notebook":
            self._note(message)
        else:
            raise ProtocolError(f"{message['kind']} from the host")

    def _note(self, message: dict) -> None:
        """Take the notebook of Kael, in signs."""
        try:
            entries, missing = message["entries"], whole(message["missing"], 10 ** 6)
            if not isinstance(entries, list) or len(entries) > ENTRIES:
                raise ProtocolError("not a notebook")
            self._story = [(read_mark(title), read_mark(text), kept is True) for title, text, kept in entries], missing
        except MISTAKES as e:
            if isinstance(e, ProtocolError):
                raise
            raise ProtocolError("not a notebook") from e

    def story(self) -> tuple[list[Entry], int]:
        return self._story

    def _play(self, sound: dict) -> None:
        try:
            name, volume, place = str(sound["name"]), number(sound["volume"]), sound["place"]
            if place is not None:
                place = number(place[0]), number(place[1])
        except MISTAKES as e:
            raise ProtocolError("not a sound") from e
        if self.level is None:
            return
        if sound.get("category") == "me":
            AudioManager.play_me(name)
        else:
            AudioManager.play_se(name, volume, place)

    def _tick(self, dt: float) -> None:
        if len(self._pictures) > LATE:
            self._pictures = deque([self._pictures[-1]])
        if self.level is not None:              # even without news: nothing slides twice
            LevelRenderer.update(self.level)
            self._last_veils = dict(self._veils)
        for _ in range(2 if len(self._pictures) > BUFFER else 1):
            if self._pictures:
                self._show_picture(self._pictures.popleft())
        if self.level is not None and not self._kael_away:
            systems.tile_animation_system(self.engine, self.level, dt)
            systems.animation_system(self.engine, self.level, dt)

    def _show_picture(self, picture: dict) -> None:
        try:
            if picture["serial"] != self._shown_serial or self.level is None or picture["level"] != self.level.name:
                self._open(picture)
            before = {one.eid: self._place(one.eid) for one in (self.level.player, *self.level.entities)}
            seen = Vector2(self.level.camera.pos)
            apply(self.level, picture)
            self._look(picture, seen)
            for one in (self.level.player, *self.level.entities):
                place = before.get(one.eid)
                if place is not None and place.distance_to(self._place(one.eid)) > JUMP:
                    EntityRenderer._last_pos.pop(one.eid, None)
            if seen.distance_to(self.level.camera.pos) > JUMP:
                LevelRenderer.update(self.level)
            self._veils = {name: min(1.0, max(0.0, float(picture[name]))) for name in VEILS}
            if self._talk is None and picture["dialog"] is not None:
                self._talk = DialogRuntime.for_game()
            if self._talk is not None:
                self._talk.mirror(picture["dialog"])
            for category in ("bgm", "bgs"):
                self.set_music(category, str(picture[category]))
        except ProtocolError:
            raise
        except MISTAKES as e:
            raise ProtocolError(f"unreadable state: {type(e).__name__}") from e
        sora = partner.find(self.level)
        AudioManager.set_listener(*self._place(self.level.player.eid if sora is None else sora.eid))

    def _open(self, picture: dict) -> None:
        """Show another level."""
        name, first = safe_name(picture["level"]), self.level is None
        self._show(AssetsRegistry.load_level(name, Engine(), nav=False))
        self._shown_serial, self._late = picture["serial"], True
        apply(self.level, picture)
        self._look(picture, self.level.camera.pos)
        LevelRenderer.forget()
        LevelRenderer.update(self.level)
        if first:
            self._name("Sora")
        self._link.send({"kind": "ready", "serial": picture["serial"]})

    def _look(self, picture: dict, seen: Vector2) -> None:
        """Follow Sora from where the camera was, unless a scene shows something."""
        level, sora = self.level, partner.find(self.level)
        self._staged = bool(picture["staged"])
        if picture["staged"] or sora is None or sora.eid in level.engine.absent:
            return
        camera, level.watched = level.camera, sora.eid
        camera.pos, camera.zoom, camera.shake, camera.wave = Vector2(seen), 1.0, 0.0, (0.0, 0.0)
        if not partner.in_view(level, sora.eid):            # after a scene, or a jump: found again at once
            camera.pos = clamp_camera(Vector2(self._place(sora.eid)), camera.size, level.tilemap)
        systems.camera_system(level.engine, level, self._fixed_dt)

    def _place(self, eid: int):
        hitbox = self.engine.get_component(eid, C.HITBOX)
        return None if hitbox is None else hitbox.pos

    # ----- Drawing ----- #
    def render(self, gfx: Gfx) -> None:
        """Draw the last picture, on its way from the one before."""
        if self.level is None:
            gfx.fill((0, 0, 0))
            self._draw_notice(gfx)
            return
        LevelRenderer.render(gfx, self.level, self._alpha)
        black, bars, skip, veil = (last + (self._veils[name] - last) * self._alpha
                                   for name, last in self._last_veils.items())
        with gfx.ui():
            if not self._staged:
                draw_icons(gfx, self.level, self._alpha * self._fixed_dt, EventManager.label_of)
                draw_items(gfx, self.level)
                draw_reading(gfx, self.level, self._alpha, EventManager.label_of)
            if self.named:
                draw_name(gfx, self.named)
            draw_overlay(gfx, gfx.size, black, bars, 0)
            if self._talk is not None and self._talk.active:
                self._talk.render(gfx)
            draw_overlay(gfx, gfx.size, veil, 0, skip)
        self._draw_notice(gfx)

    def _draw_notice(self, gfx: Gfx) -> None:
        if self.notice:
            with gfx.ui():
                draw_notice(gfx, self.notice)

    @property
    def dialog(self) -> DialogRuntime | None:
        return self._talk if self._talk is not None and self._talk.active else None
