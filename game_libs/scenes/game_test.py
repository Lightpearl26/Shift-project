# -*- coding: utf-8 -*-

"""
game_libs.scene.game_test
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    This module defines the GameTestScene class,
    which is a test scene for the game.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .. import config, logger
from ..assets_registry import AssetsRegistry
from ..ecs_core.engine import Engine
from ..header import ComponentTypes as C
from ..rendering.entity_renderer import EntityRenderer
from ..rendering.level_renderer import LevelRenderer
from ..rendering.tilemap_renderer import TilemapRenderer
from ..dialog.runtime import DialogRuntime
from ..managers.dialog import DialogManager
from ..managers.audio import AudioManager
from ..managers.display import DisplayManager
from ..managers.event import KeyState
from .base import BaseScene
from ..transitions import FadeIn, FadeOut

if TYPE_CHECKING:
    from ..rendering.gfx import Gfx
    from ..level.entity import Player
    from ..level.level import Level


def apply_player_controls(engine: Engine, keys: dict) -> None:
    """Push the input devices' key states into entities controlled by the player."""
    for eid in engine.get_entities_with(C.CONTROLLED):
        controlled = engine.get_component(eid, C.CONTROLLED)
        if controlled.source == "player":
            controlled.key_state = dict(keys)


class GameTestScene(BaseScene):
    """Scene used to run the ECS pipeline on the test level."""

    def __init__(self) -> None:
        super().__init__(name="Tests")
        self.engine: Engine | None = None
        self.level: Level | None = None
        self.player: Player | None = None
        self._accumulator: float = 0.0
        self._alpha: float = 0.0
        self._fixed_dt: float = 1.0 / config.TPS_MAX if config.TPS_MAX > 0 else 0.0
        self._max_substeps: int = 5
        self._dialog_runtime: DialogRuntime | None = None
        self._dialog_runtime_name: str | None = None
        logger.info(f"[GameTestScene] Scene '{self.name}' initialized.")

    def _reset_render_state(self) -> None:
        """Reset render caches to avoid stale interpolation artifacts."""
        TilemapRenderer.clear_cache()
        LevelRenderer._last_camera_pos = None
        EntityRenderer._last_pos.clear()

    def _apply_controls(self, keys: dict) -> None:
        """Push current input state into the player-controlled entities."""
        if self.engine:
            apply_player_controls(self.engine, keys)

    def _load_level(self) -> None:
        """Load or reload the test level and reset state."""
        if self.engine is None:
            self.engine = Engine()
        self.level = AssetsRegistry.load_level("Tests", self.engine)
        self.player = self.level.player
        self._accumulator = 0.0
        self._alpha = 0.0
        self._reset_render_state()
        LevelRenderer.update(self.level)

    def init(self) -> None:
        """Initialize the scene and preload the level."""
        self.engine = Engine()
        self._load_level()
        self._dialog_runtime = None
        self._dialog_runtime_name = None
        DialogManager.clear()
        logger.info(f"[GameTestScene] Scene '{self.name}' init called.")

    def on_enter(self) -> None:
        """Reload state whenever the scene becomes active."""
        self._dialog_runtime = None
        self._dialog_runtime_name = None
        DialogManager.clear()
        DisplayManager.enter_gameplay()
        logger.info(f"[GameTestScene] Entered scene '{self.name}'.")

    def on_exit(self) -> None:
        """Log when leaving the scene."""
        DisplayManager.leave_gameplay()
        logger.info(f"[GameTestScene] Exited scene '{self.name}'.")

    def update(self, dt: float) -> None:
        """Advance the ECS simulation using a fixed timestep."""
        if not self.level or not self.engine:
            return

        self._accumulator += dt
        AudioManager.set_listener(*self.engine.get_component(self.player.eid, "Hitbox").pos)

        if self._fixed_dt <= 0.0:
            self._apply_controls(self.event_manager.get_keys())
            LevelRenderer.update(self.level)
            self.engine.update(self.level, dt)
            self._alpha = 0.0
            self._accumulator = 0.0
            self._update_dialogs(dt)
            return

        substeps = 0
        while self._accumulator >= self._fixed_dt and substeps < self._max_substeps:
            self.event_manager.update(self._fixed_dt)
            keys = self.event_manager.get_keys()
            LevelRenderer.update(self.level)
            self._apply_controls(keys)
            self.engine.update(self.level, self._fixed_dt)
            self._accumulator -= self._fixed_dt
            substeps += 1

        self._alpha = min(self._accumulator / self._fixed_dt, 1.0)
        self._update_dialogs(dt)

    def render(self, gfx: Gfx) -> None:
        """Draw the current level using interpolated transforms, then the dialog box."""
        if not self.level:
            return
        LevelRenderer.render(gfx, self.level, self._alpha)
        if self._dialog_runtime and self._dialog_runtime.active:
            with gfx.ui():
                self._dialog_runtime.render(gfx)

    def _update_dialogs(self, dt: float) -> None:
        if not self.engine:
            return

        if self._dialog_runtime and self._dialog_runtime.active:
            self._dialog_runtime.update(dt)
            if not self._dialog_runtime.active and self._dialog_runtime_name is not None:
                DialogManager.mark_done(self._dialog_runtime_name)
                self._dialog_runtime_name = None
            return

        name = DialogManager.request_next()
        if not name:
            return

        if self._dialog_runtime is None:
            font_size = config.WINDOW_HEIGHT // 24
            self._dialog_runtime = DialogRuntime(AssetsRegistry.load_dialog, font_size=font_size, padding=5)

        self._dialog_runtime_name = name
        self._dialog_runtime.start_autorun(name)

    def handle_events(self) -> None:
        """Handle scene-specific events (inputs are applied during update)."""
        keys = self.event_manager.get_keys()
        if keys.get("PAUSE") == KeyState.PRESSED:
            self.scene_manager.change_scene('PauseMenu',
                                            transition_in=FadeIn(500),
                                            transition_out=FadeOut(500))
