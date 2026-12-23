# -*- coding: utf-8 -*-

"""
game_libs.config
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.2
___________________________________________________________________________________________________
Description:
    Default constants of the game.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external module
from os.path import join
from pyvkgame import keys

# ----- System constants ----- #
LOG: bool = True
LOG_DEBUG: bool = False
DEBUG_NAVGRAPH: bool = False  # draw pathfinding graphs and AI paths over the level
TPS_MAX: int = 20 # max ticks per second
UDP_LISTENING_PORT: int = 2802
SERVER_LOG_FOLDER: str = join("cache", "server", "logs")
PLAYER_TIMEOUT: float = 60.0 # seconds
LEVEL_TEST_NAME: str = "Limites"
RELAY_ADDRESS: str = "srv2154208.hstgr.cloud" # name or address of the server of server/relay.py; empty: none
RELAY_PORT: int = 50506 # UDP
DRAFTS_FOLDER: str = "brouillons" # what the editor has saved and not published

# ----- Window constants ----- #
WINDOW_WIDTH: int = 1920
WINDOW_HEIGHT: int = 1080
WINDOW_SIZE: tuple[int, int] = (WINDOW_WIDTH, WINDOW_HEIGHT)
WINDOW_CAPTION: str = "SHIFT PROJECT"
SHOW_CURSOR: bool = False
DISPLAY_LUMINOSITY: float = 1.0
DISPLAY_CONTRAST: float = 1.0
DISPLAY_GAMMA: float = 1.0

# ----- Jumping constants ----- #
JUMP_STRENGTH: float = 2.3e5 # N
JUMP_DURATION: float = 0.2 # s

# ----- Wallsticking constants ----- #
WALLSTICK_DURATION: float = 0.5 # s

# ----- Movement constants ----- #
WALK_SPEED: float = 500.0 # px/s
RUN_SPEED: float = 1000.0 # px/s

# ----- Camera constants ----- #
CAMERA_DAMPING: float = 8.0
CAMERA_SIZE: tuple[int, int] = WINDOW_SIZE # px²

# ----- Physics constants ----- #
DRAG_BASE: float = 0.005 # kg/s
GRAVITY: float = 960 # px/s²

# ----- Path constants ----- #
TILESET_GRAPHICS_FOLDER: str = join("assets", "tilesets", "graphics")
SCREENSHOTS_FOLDER: str = join("cache", "screenshots")
TILESET_DATA_FOLDER: str = join("assets", "tilesets", "data")
TILEMAP_FOLDER: str = join("assets", "tilemaps")
BLUEPRINTS_FOLDER: str = join("assets", "blueprints")
LEVELS_FOLDER: str = join("assets", "levels")
DIALOGS_FOLDER: str = join("assets", "dialogs")
CINEMATICS_FOLDER: str = join("assets", "cinematics")
AUDIO_FOLDER: str = join("assets", "audio")
VIDEOS_FOLDER: str = join("assets", "video")
FONT_FOLDER: str = join("assets", "fonts")
AI_SCRIPTS_FOLDER: str = join("assets", "ai_scripts")
SPRITES_FOLDER: str = join("assets", "sprites")
ICON_PATH: str = "icon.ico"

# ----- Tilemap constants ----- #
AUTOTILING_SHAPES: dict[str, tuple[int, int]] = {
    "field": (2, 3),
    "wall": (2, 2),
    "fall": (2, 1),
    "unique": (1, 1)
}

# ----- Engine constants ----- #
SYSTEM_PRIORITY: list[str] = [
    "tile_animation_system",
    "ai_system",
    "player_control_system",
    "drag_system",
    "gravity_system",
    "jump_system",
    "movement_system",
    "move_prediction_system",
    "map_collision_system",
    "entity_collision_system",
    "entity_action_system",
    "sync_hitbox_system",
    "camera_system",
    "animation_system",
]

# ----- Impulse of Sora ----- #
PULSE_RECHARGE: float = 2.0  # s
PULSE_REACH: int = 196       # px from the centre of Sora: 3 tiles
PULSE_RING: float = 0.6      # s the ring is seen

# ----- Key constants ----- #
# Key codes are key positions (US layout names): keys.W is the AZERTY Z key.
KEYS_UP: set[int] = {keys.W, keys.UP}
KEYS_DOWN: set[int] = {keys.S, keys.DOWN}
KEYS_LEFT: set[int] = {keys.A, keys.LEFT}
KEYS_RIGHT: set[int] = {keys.D, keys.RIGHT}
KEYS_JUMP: set[int] = {keys.SPACE} | KEYS_UP
KEYS_FUSION: set[int] = {keys.LEFT_SHIFT, keys.RIGHT_SHIFT}
KEYS_ACTION: set[int] = {keys.E}
KEYS_GRAB: set[int] = {keys.Q}
KEYS_PULSE: set[int] = {keys.SPACE}
KEYS_SPELL: set[int] = {keys.F}
KEYS_PAUSE: set[int] = {keys.ESCAPE, keys.P}
DEFAULT_KEY_BINDINGS: dict[str, list[int]] = {
    "UP": sorted(KEYS_UP), "DOWN": sorted(KEYS_DOWN), "LEFT": sorted(KEYS_LEFT),
    "RIGHT": sorted(KEYS_RIGHT), "JUMP": sorted(KEYS_JUMP), "PAUSE": sorted(KEYS_PAUSE),
    "ACTION": sorted(KEYS_ACTION), "GRAB": sorted(KEYS_GRAB), "SPELL": sorted(KEYS_SPELL),
    "FUSION": sorted(KEYS_FUSION)
}
# each character has its own keys, and the menus theirs
SORA_KEY_BINDINGS: dict[str, list[int]] = {
    **{action: DEFAULT_KEY_BINDINGS[action] for action in ("UP", "DOWN", "LEFT", "RIGHT", "PAUSE", "ACTION")},
    "PULSE": sorted(KEYS_PULSE), "FUSION": sorted(KEYS_FUSION)
}
MENU_KEY_BINDINGS: dict[str, list[int]] = {
    **{action: DEFAULT_KEY_BINDINGS[action] for action in ("UP", "DOWN", "LEFT", "RIGHT")},
    "ACTION": [keys.ENTER, keys.SPACE, keys.E], "BACK": [keys.ESCAPE, keys.BACKSPACE],
    "PREVIOUS": [keys.PAGE_UP], "NEXT": [keys.TAB, keys.PAGE_DOWN], "ADD": [keys.INSERT], "REMOVE": [keys.DELETE]
}

# ----- Gamepad constants (pyvkgame GamepadButton names) ----- #
DEFAULT_GAMEPAD_BINDINGS: dict[str, list[str]] = {
    "UP": ["DPAD_UP"], "DOWN": ["DPAD_DOWN"], "LEFT": ["DPAD_LEFT"], "RIGHT": ["DPAD_RIGHT"],
    "JUMP": ["A"], "ACTION": ["A"], "GRAB": ["B"], "SPELL": ["X"], "FUSION": ["Y"],
    "PAUSE": ["START"]
}
SORA_GAMEPAD_BINDINGS: dict[str, list[str]] = {
    **{action: DEFAULT_GAMEPAD_BINDINGS[action] for action in ("UP", "DOWN", "LEFT", "RIGHT", "PAUSE", "ACTION")},
    "PULSE": ["X"], "FUSION": ["Y"]
}
MENU_GAMEPAD_BINDINGS: dict[str, list[str]] = {
    **{action: DEFAULT_GAMEPAD_BINDINGS[action] for action in ("UP", "DOWN", "LEFT", "RIGHT")},
    "ACTION": ["A"], "BACK": ["B", "START"], "PREVIOUS": ["LEFT_BUMPER"], "NEXT": ["RIGHT_BUMPER"],
    "ADD": ["Y"], "REMOVE": ["X", "BACK"]
}
