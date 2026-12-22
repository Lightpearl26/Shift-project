# -*- coding: utf-8 -*-

"""
game_libs.scenes.base
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 2.0
___________________________________________________________________________________________________
Description:
    This module defines the BaseScene class, base of all scenes in the game, and MenuScene,
    a title over a list of entries chosen with UP / DOWN / ACTION.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import needed built-in modules
from __future__ import annotations
from os.path import join
from typing import TYPE_CHECKING, Optional

# import game_libs
from ..assets_cache import AssetsCache
from ..managers.audio import AudioManager
from ..managers.event import KeyState
from .. import config

# import logger
from .. import logger

if TYPE_CHECKING:
    from ..managers.scene import SceneManager
    from ..managers.event import EventManager
    from ..rendering.gfx import Gfx

FONT_PATH: str = join(config.FONT_FOLDER, "Pixel Game.otf")
BACKGROUND = (50, 0, 70)
WHITE = (255, 255, 255)
SELECTED = (155, 255, 55)


# ----- BaseScene class ----- #
class BaseScene:
    """
    BaseScene object
    This is the base class for all scenes in the game.
    """
    def __init__(self, name: str) -> None:
        """
        Initialize the BaseScene.

        Args:
            - name (str): The name of the scene.
        """
        self.name: str = name
        self.scene_manager: Optional[type[SceneManager]] = None
        self.event_manager: Optional[type[EventManager]] = None
        logger.info(f"[BaseScene] Initialized scene: {self.name}")

    def init(self) -> None:
        """Initialize the scene resources (once, after the window exists)."""
        raise NotImplementedError("init() method must be overridden in subclasses.")

    def on_enter(self) -> None:
        """Called when the scene is entered."""
        raise NotImplementedError("on_enter() method must be overridden in subclasses.")

    def on_exit(self) -> None:
        """Called when the scene is exited."""
        raise NotImplementedError("on_exit() method must be overridden in subclasses.")

    def update(self, dt: float) -> None:
        """
        Update the scene.

        Args:
            - dt (float): Time delta since the last update.
        """
        raise NotImplementedError("update() method must be overridden in subclasses.")

    def handle_events(self) -> None:
        """Handle input events for the scene."""
        raise NotImplementedError("handle_events() method must be overridden in subclasses.")

    def render(self, gfx: Gfx) -> None:
        """
        Render the scene.

        Args:
            - gfx (Gfx): The drawing interface.
        """
        raise NotImplementedError("render() method must be overridden in subclasses.")


# ----- MenuScene class ----- #
class MenuScene(BaseScene):
    """
    MenuScene object
    A title and a list of entries; on_select(entry) runs on ACTION. BACK chooses the entry named by
    way_back, if there is one.
    """
    way_back: Optional[str] = None

    def __init__(self, name: str, title: str, options: list[str], centered: bool) -> None:
        """
        Initialize the MenuScene.

        Args:
            - name (str): The name of the scene.
            - title (str): Title shown at the top.
            - options (list[str]): Entries of the menu.
            - centered (bool): Entries centred on the screen, else left-aligned at 2/3 width.
        """
        super().__init__(name)
        self.title = title
        self.options = options
        self.centered = centered
        self.cursor = 0
        self._title_font = self._options_font = None

    def init(self) -> None:
        self._title_font = AssetsCache.load_font(FONT_PATH, 64)
        self._options_font = AssetsCache.load_font(FONT_PATH, 32)

    def on_enter(self) -> None:
        self.cursor = 0

    def on_exit(self) -> None:
        return

    def update(self, dt: float) -> None:
        self.event_manager.update(dt)

    def on_select(self, option: str) -> None:
        """
        Run the chosen entry.

        Args:
            - option (str): The entry under the cursor.
        """
        raise NotImplementedError("on_select() method must be overridden in subclasses.")

    def handle_events(self) -> None:
        keys = self.event_manager.get_keys()
        if keys.get("UP") == KeyState.PRESSED:
            self.cursor = (self.cursor - 1) % len(self.options)
            AudioManager.play_menu("Cursor")
        elif keys.get("DOWN") == KeyState.PRESSED:
            self.cursor = (self.cursor + 1) % len(self.options)
            AudioManager.play_menu("Cursor")
        elif keys.get("ACTION") == KeyState.PRESSED:
            AudioManager.play_menu("Decision")
            self.on_select(self.options[self.cursor])
        elif keys.get("BACK") == KeyState.PRESSED and self.way_back is not None:
            AudioManager.play_menu("Cancel")
            self.on_select(self.way_back)

    def render(self, gfx: Gfx) -> None:
        width, height = gfx.size
        gfx.fill(BACKGROUND)
        gfx.draw_text(self._title_font, self.title, width // 2, height // 4, center=True)
        x = width // 2 if self.centered else width * 2 // 3
        for i, option in enumerate(self.options):
            color = SELECTED if i == self.cursor else WHITE
            gfx.draw_text(self._options_font, option, x, height // 2 + i * 40, color,
                          center=self.centered)
