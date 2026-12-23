# -*- coding: utf-8 -*-
#pylint: disable=broad-except

"""
game_libs.managers.options
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 2.0
___________________________________________________________________________________________________
Description:
    This module manages game options and settings, including persistence to disk.
    Settings files are versioned: a file older than SETTINGS_VERSION gets its bindings reset
    to the defaults (pygame key codes cannot be converted to key positions) and keeps the rest.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import needed built-in modules
from __future__ import annotations
from copy import deepcopy
from pathlib import Path
import json
from os import getpid, replace

# Import config
from .. import config

# import game logger
from .. import logger

# import managers
from .audio import AudioManager
from .display import COLORBLIND_MODES, DisplayManager
from .event import EventManager

SETTINGS_VERSION: int = 2


# ----- OptionsManager class ----- #
def _of(player: str, bindings: str) -> str:
    """Name of an option about the keys, for a character or the menus."""
    return bindings if player == "kael" else f"{player}_{bindings}"


class OptionsManager:
    """
    OptionsManager object

    Owns every game option, applies it to the managers and saves it to cache/settings.json.
    Volumes are 0.0-1.0, fps_cap is 0 (unlimited) or a frame rate, key bindings map an
    action to pyvkgame key codes and gamepad bindings to pyvkgame GamepadButton names.
    """

    _OPTIONS_FILE: Path = Path("cache/settings.json")
    _apart: bool = False
    _player: str = "menu"           # whose keys are in use
    _options: dict = {}

    @staticmethod
    def defaults() -> dict:
        """Fresh copy of the default options."""
        return {
            "version": SETTINGS_VERSION,
            "master_volume": 1.0, "bgm_volume": 1.0, "bgs_volume": 1.0,
            "me_volume": 1.0, "se_volume": 1.0,
            "fullscreen": False, "vsync": True, "fps_cap": 0,
            "dlss": False, "reflex": False,
            "luminosity": config.DISPLAY_LUMINOSITY, "contrast": config.DISPLAY_CONTRAST,
            "gamma": config.DISPLAY_GAMMA, "colorblind_mode": "none",
            "key_bindings": deepcopy(config.DEFAULT_KEY_BINDINGS),
            "gamepad_bindings": deepcopy(config.DEFAULT_GAMEPAD_BINDINGS),
            "sora_key_bindings": deepcopy(config.SORA_KEY_BINDINGS),
            "sora_gamepad_bindings": deepcopy(config.SORA_GAMEPAD_BINDINGS),
            "menu_key_bindings": deepcopy(config.MENU_KEY_BINDINGS),
            "menu_gamepad_bindings": deepcopy(config.MENU_GAMEPAD_BINDINGS),
        }

    @staticmethod
    def migrate(data: dict, defaults: dict) -> dict:
        """
        Bring a loaded settings dict up to SETTINGS_VERSION.

        Args:
            - data (dict): Options read from disk.
            - defaults (dict): Default options filling missing keys.
        """
        if data.get("version", 1) < SETTINGS_VERSION:
            logger.info("[OptionsManager] Old settings file: key bindings reset to defaults")
            data.pop("backend", None)
            data["key_bindings"] = defaults["key_bindings"]
            data["version"] = SETTINGS_VERSION
        for key in ("key_bindings", "gamepad_bindings"):
            saved = data.get(key) or {}
            # Sora had the keys of Kael before having its own; a file may not know every action
            for name, chosen in ((f"sora_{key}", data.get(f"sora_{key}") or saved), (key, saved),
                                 (f"menu_{key}", data.get(f"menu_{key}") or {})):
                data[name] = {action: list(chosen.get(action, usual)) for action, usual in defaults[name].items()}
        return {**defaults, **data}

    # ----- Getters ----- #
    @classmethod
    def get(cls, key: str):
        """Get any option by name."""
        return cls._options[key]

    @classmethod
    def master_volume(cls) -> float:
        """Get the master volume."""
        return cls._options["master_volume"]

    @classmethod
    def bgm_volume(cls) -> float:
        """Get the background music volume."""
        return cls._options["bgm_volume"]

    @classmethod
    def bgs_volume(cls) -> float:
        """Get the background sounds volume."""
        return cls._options["bgs_volume"]

    @classmethod
    def me_volume(cls) -> float:
        """Get the music effects volume."""
        return cls._options["me_volume"]

    @classmethod
    def se_volume(cls) -> float:
        """Get the sound effects volume."""
        return cls._options["se_volume"]

    @classmethod
    def is_fullscreen(cls) -> bool:
        """Check if fullscreen is enabled."""
        return cls._options["fullscreen"]

    @classmethod
    def get_vsync(cls) -> bool:
        """Get whether vsync is enabled."""
        return cls._options["vsync"]

    @classmethod
    def get_dlss(cls) -> bool:
        """Get whether DLSS is requested in gameplay."""
        return cls._options["dlss"]

    @classmethod
    def get_reflex(cls) -> bool:
        """Get whether NVIDIA Reflex is requested."""
        return cls._options["reflex"]

    @classmethod
    def get_fps_cap(cls) -> int:
        """Get the FPS cap (0 = unlimited)."""
        return cls._options["fps_cap"]

    @classmethod
    def get_luminosity(cls) -> float:
        """Get the luminosity multiplier."""
        return cls._options["luminosity"]

    @classmethod
    def get_contrast(cls) -> float:
        """Get the contrast multiplier."""
        return cls._options["contrast"]

    @classmethod
    def get_gamma(cls) -> float:
        """Get the gamma value."""
        return cls._options["gamma"]

    @classmethod
    def get_colorblind_mode(cls) -> str:
        """Get the colorblind mode."""
        return cls._options["colorblind_mode"]

    @classmethod
    def get_key_bindings(cls, player: str = "kael") -> dict[str, list[int]]:
        """Get all key bindings of "kael", of "sora" or of the "menu"."""
        return cls._options[_of(player, "key_bindings")]

    @classmethod
    def get_action_keys(cls, action: str, player: str = "kael") -> list[int]:
        """Get the keys bound to an action of a character."""
        return cls.get_key_bindings(player).get(action)

    @classmethod
    def get_gamepad_bindings(cls, player: str = "kael") -> dict[str, list[str]]:
        """Get all gamepad bindings of a character."""
        return cls._options[_of(player, "gamepad_bindings")]

    @classmethod
    def get_options(cls) -> dict:
        """Get all options."""
        return cls._options

    # ----- Setters ----- #
    @classmethod
    def _set(cls, key: str, value) -> None:
        cls._options[key] = value
        logger.info(f"[OptionsManager] {key} set to: {value}")

    @classmethod
    def _set_volume(cls, key: str, volume: float) -> None:
        cls._options[key] = max(0.0, min(1.0, volume))
        getattr(AudioManager, f"set_{key}")(cls._options[key])

    @classmethod
    def set_master_volume(cls, volume: float) -> None:
        """Set the master volume."""
        cls._set_volume("master_volume", volume)

    @classmethod
    def set_bgm_volume(cls, volume: float) -> None:
        """Set the background music volume."""
        cls._set_volume("bgm_volume", volume)

    @classmethod
    def set_bgs_volume(cls, volume: float) -> None:
        """Set the background sounds volume."""
        cls._set_volume("bgs_volume", volume)

    @classmethod
    def set_me_volume(cls, volume: float) -> None:
        """Set the music effects volume."""
        cls._set_volume("me_volume", volume)

    @classmethod
    def set_se_volume(cls, volume: float) -> None:
        """Set the sound effects volume."""
        cls._set_volume("se_volume", volume)

    @classmethod
    def set_fullscreen(cls, enabled: bool) -> None:
        """Set fullscreen state."""
        cls._set("fullscreen", enabled)
        if DisplayManager.is_fullscreen() != enabled:
            DisplayManager.toggle_fullscreen()

    @classmethod
    def set_vsync(cls, enabled: bool) -> None:
        """Enable or disable vsync."""
        cls._set("vsync", enabled)
        DisplayManager.set_vsync(enabled)

    @classmethod
    def set_dlss(cls, enabled: bool) -> None:
        """Request DLSS in gameplay (applied on the next gameplay entry)."""
        cls._set("dlss", enabled)
        DisplayManager.set_dlss(enabled)

    @classmethod
    def set_reflex(cls, enabled: bool) -> None:
        """Request NVIDIA Reflex low latency."""
        cls._set("reflex", enabled)
        DisplayManager.set_reflex(enabled)

    @classmethod
    def set_fps_cap(cls, fps: int) -> None:
        """Set the FPS cap (0 = unlimited)."""
        cls._set("fps_cap", max(0, fps))
        DisplayManager.set_fps_cap(cls._options["fps_cap"])

    @classmethod
    def set_luminosity(cls, value: float) -> None:
        """Set luminosity multiplier for display rendering."""
        cls._set("luminosity", max(0.0, float(value)))
        DisplayManager.set_luminosity(cls._options["luminosity"])

    @classmethod
    def set_contrast(cls, value: float) -> None:
        """Set contrast multiplier for display rendering."""
        cls._set("contrast", max(0.0, float(value)))
        DisplayManager.set_contrast(cls._options["contrast"])

    @classmethod
    def set_gamma(cls, value: float) -> None:
        """Set gamma value for display rendering (>= 0.01)."""
        cls._set("gamma", max(0.01, float(value)))
        DisplayManager.set_gamma(cls._options["gamma"])

    @classmethod
    def set_colorblind_mode(cls, mode: str) -> None:
        """Set colorblind simulation mode."""
        if mode not in COLORBLIND_MODES:
            logger.warning(f"[OptionsManager] Unknown colorblind mode: {mode}")
            return
        cls._set("colorblind_mode", mode)
        DisplayManager.set_colorblind_mode(mode)

    @classmethod
    def set_action_keys(cls, action: str, keys: list[int], player: str = "kael") -> None:
        """Set the keys bound to an action of a character."""
        cls._bind(cls.get_key_bindings(player), action, keys)

    @classmethod
    def set_action_buttons(cls, action: str, buttons: list[str], player: str = "kael") -> None:
        """Set the gamepad buttons (GamepadButton names) bound to an action of a character."""
        cls._bind(cls.get_gamepad_bindings(player), action, buttons)

    @classmethod
    def _bind(cls, bindings: dict, action: str, chosen: list) -> None:
        if action not in bindings:
            logger.warning(f"[OptionsManager] Unknown action '{action}'")
            return
        bindings[action] = chosen
        cls._send_keys()

    @classmethod
    def play_as(cls, player: str) -> None:
        """Use the keys of "kael", of "sora" or of the "menu" from now on."""
        if player != cls._player:
            cls._player = player
            cls._send_keys()

    @classmethod
    def _send_keys(cls) -> None:
        options = cls._options or cls.defaults()
        EventManager.use(options[_of(cls._player, "key_bindings")], options[_of(cls._player, "gamepad_bindings")])

    # ----- Persistence ----- #
    @classmethod
    def init(cls, apart: bool = False) -> None:
        """
        Initialize options manager by loading saved options. apart: the game shares the screen and
        the file with another one: it opens in a window, and saves nothing.
        """
        cls.load()
        cls._apart = apart
        if apart:
            cls._options["fullscreen"] = False
        cls._sync_with_managers()
        logger.info("[OptionsManager] Options loaded and synchronized with managers")

    @classmethod
    def save(cls) -> None:
        """Save options to file, which is whole at any time."""
        if cls._apart:
            return
        try:
            cls._OPTIONS_FILE.parent.mkdir(parents=True, exist_ok=True)
            beside = cls._OPTIONS_FILE.with_name(f"{cls._OPTIONS_FILE.name}.{getpid()}.tmp")
            beside.write_text(json.dumps(cls._options, indent=2), "utf-8")
            replace(beside, cls._OPTIONS_FILE)
            logger.info(f"[OptionsManager] Options saved to {cls._OPTIONS_FILE}")
        except Exception as e:
            logger.error(f"[OptionsManager] Failed to save options: {e}")

    @classmethod
    def load(cls) -> None:
        """Load options from file, migrating old files."""
        cls._options = cls.defaults()
        try:
            if cls._OPTIONS_FILE.exists():
                data = json.loads(cls._OPTIONS_FILE.read_text("utf-8"))
                cls._options = cls.migrate(data, cls._options)
                logger.info(f"[OptionsManager] Options loaded from {cls._OPTIONS_FILE}")
        except Exception as e:
            logger.error(f"[OptionsManager] Failed to load options: {e}")

    @classmethod
    def _sync_with_managers(cls) -> None:
        """Push every option to the audio, display and event managers."""
        o = cls._options
        for key in ("master_volume", "bgm_volume", "bgs_volume", "me_volume", "se_volume"):
            cls._set_volume(key, o[key])
        try:
            DisplayManager.set_vsync(o["vsync"])
            DisplayManager.set_fps_cap(o["fps_cap"])
            DisplayManager.set_dlss(o["dlss"])
            DisplayManager.set_reflex(o["reflex"])
            DisplayManager.set_luminosity(o["luminosity"])
            DisplayManager.set_contrast(o["contrast"])
            DisplayManager.set_gamma(o["gamma"])
            DisplayManager.set_colorblind_mode(o["colorblind_mode"])
            if DisplayManager.is_fullscreen() != o["fullscreen"]:
                DisplayManager.toggle_fullscreen()
        except Exception as e:
            logger.warning(f"[OptionsManager] Could not sync display: {e}")
        cls._send_keys()
