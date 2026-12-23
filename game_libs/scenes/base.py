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
from ..rendering.menu_motion import MenuMotion
from ..rendering.menu_view import draw_backdrop, draw_entry, draw_hints, draw_title
from ..transitions import light
from .. import config

# import logger
from .. import logger

if TYPE_CHECKING:
    from ..managers.scene import SceneManager
    from ..managers.event import EventManager
    from ..rendering.gfx import Gfx

FONT_PATH: str = join(config.FONT_FOLDER, "Pixel Game.otf")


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

    def idle(self, dt: float) -> None:
        """Time goes by while another scene is shown. Usually nothing."""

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
    top: int = 330              # of the first entry
    size: tuple[int, int] = (560, 72)

    def __init__(self, name: str, title: str, options: list[str], centered: bool) -> None:
        """
        Initialize the MenuScene.

        Args:
            - name (str): The name of the scene.
            - title (str): Title shown at the top.
            - options (list[str]): Entries of the menu.
            - centered (bool): Title and entries centred on the screen, else on the left.
        """
        super().__init__(name)
        self.title = title
        self.options = options
        self.centered = centered
        self.cursor = 0
        self.motion = MenuMotion()
        self._title_font = self._options_font = self._hints_font = None

    def init(self) -> None:
        self._title_font = AssetsCache.load_font(FONT_PATH, 64)
        self._options_font = AssetsCache.load_font(FONT_PATH, 32)
        self._hints_font = AssetsCache.load_font(FONT_PATH, 24)

    def on_enter(self) -> None:
        self.cursor = 0
        self.motion.restart()

    def on_exit(self) -> None:
        return

    def update(self, dt: float) -> None:
        self.event_manager.update(dt)
        self.motion.update(dt, self.cursor, len(self.options))

    def on_select(self, option: str) -> None:
        """
        Run the chosen entry.

        Args:
            - option (str): The entry under the cursor.
        """
        raise NotImplementedError("on_select() method must be overridden in subclasses.")

    def enabled(self, option: str) -> bool:
        """The entry leads somewhere."""
        return True

    def handle_events(self) -> None:
        keys = self.event_manager.get_keys()
        if keys.get("UP") == KeyState.PRESSED:
            self.cursor = (self.cursor - 1) % len(self.options)
            AudioManager.play_menu("Cursor")
        elif keys.get("DOWN") == KeyState.PRESSED:
            self.cursor = (self.cursor + 1) % len(self.options)
            AudioManager.play_menu("Cursor")
        elif keys.get("ACTION") == KeyState.PRESSED:
            if not self.enabled(self.options[self.cursor]):
                AudioManager.play_menu("Buzzer")
                self.motion.shake(self.cursor)
                return
            AudioManager.play_menu("Decision")
            self.motion.flash(self.cursor)
            self.on_select(self.options[self.cursor])
        elif keys.get("BACK") == KeyState.PRESSED and self.way_back is not None:
            AudioManager.play_menu("Cancel")
            self.on_select(self.way_back)

    def light(self) -> dict:
        """The transitions of change_scene(): the light closes on the chosen entry."""
        left, top, width, height = self._place(self.cursor)
        return light((left + width / 2, top + height / 2))

    def _place(self, entry: int) -> tuple[int, int, int, int]:
        """Where an entry is, when nothing moves."""
        width, height = self.size
        left = config.WINDOW_SIZE[0] // 2 - width // 2 if self.centered else 90
        return left, self.top + entry * (height + 14), width, height

    def draw_behind(self, gfx: Gfx) -> None:
        """What is behind the entries."""
        draw_backdrop(gfx, self.motion.time)

    def render(self, gfx: Gfx) -> None:
        self.draw_behind(gfx)
        come = self.motion.coming(0)
        x, y = (gfx.size[0] // 2, 150) if self.centered else (90, 170)
        draw_title(gfx, self._title_font, self.title, x, y - 40 * (1 - come), come, center=self.centered)
        for i in sorted(range(len(self.options)), key=lambda i: i == self.cursor):     # the chosen one is over the others
            option = self.options[i]
            draw_entry(gfx, self._options_font, self._place(i), option, i == self.cursor,
                       enabled=self.enabled(option), center=self.centered, look=self.motion.look(i))
        actions = {"ACTION": "Valider", **({"BACK": "Retour"} if self.way_back is not None else {})}
        draw_hints(gfx, self._hints_font, [([self.event_manager.label_of(action, self.event_manager.pad_in_use)], text)
                                           for action, text in actions.items()])
