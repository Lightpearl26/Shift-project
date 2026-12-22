# -*- coding : utf-8 -*-
#pylint: disable=broad-except

"""
game_libs.managers.audio
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 3.0
___________________________________________________________________________________________________
Description:
    This module manages audio functionalities for the game on PyAudioGame: one session with
    four named channels (bgm, bgs, me, se), sounds loaded from assets/audio/<channel>/ and
    positional sound effects heard from a listener (the player).
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import needed built-in modules
from __future__ import annotations
from os import listdir
from os.path import join, splitext

# import external modules
from typing import Callable

from pyaudiogame import AudioSession, PyAudioGameError, Sound, Voice

# import config
from .. import config

# Import logger
from .. import logger

CATEGORIES: tuple[str, ...] = ("bgm", "bgs", "me", "se")
EXTENSIONS: tuple[str, ...] = (".mp3", ".ogg", ".wav", ".flac", ".opus", ".mod", ".it", ".xm",
                               ".s3m")


# ----- AudioManager class ----- #
class AudioManager:
    """
    AudioManager object

    Plays BGM (streamed), BGS, ME and SE (in memory) on their channel. Channel volume is the
    category volume, the session master volume is the master volume. A ME pauses the BGM and
    resumes it when it ends. Fades are given in milliseconds, as before.
    """
    session: AudioSession | None = None
    on_effect: Callable[[str, str, float, tuple | None], None] | None = None     # hears each se and me played
    _sources: dict[str, dict[str, str | Sound]] = {c: {} for c in CATEGORIES}

    # ----- Setup ----- #
    @classmethod
    def init(cls, session: AudioSession | None = None, folder: str = config.AUDIO_FOLDER) -> None:
        """
        Open the audio session and register every sound of the audio folder.

        Args:
            - session (AudioSession | None): Session to use (default: the system device,
              falling back to a silent "null" device).
            - folder (str): Folder holding one sub-folder per category.
        """
        if session is None:
            try:
                session = AudioSession(name="Shift", icon=config.ICON_PATH)
            except PyAudioGameError as e:
                logger.error(f"[AudioManager] No audio device ({e}), running silent")
                session = AudioSession(name="Shift", backend="null")
        cls.session = session
        session.set_spatial(model="linear", min_distance=48, max_distance=1000)
        cls._sources = {c: {} for c in CATEGORIES}
        for cat in CATEGORIES:
            try:
                for file in listdir(join(folder, cat)):
                    name, ext = splitext(file)
                    if ext.lower() in EXTENSIONS:
                        cls.register(cat, name, join(folder, cat, file))
            except FileNotFoundError:
                logger.warning(f"[AudioManager] {cat.upper()} folder not found, skipping")
        logger.info("[AudioManager] AudioManager initialized")

    @classmethod
    def register(cls, category: str, name: str, source: str | Sound) -> None:
        """
        Register a sound (file path or Sound) under a name in a category.
        Paths of bgs/me/se are decoded on first play; bgm stays a path (streamed).
        """
        cls._sources[category][name] = source
        logger.info(f"[AudioManager] Registered {category.upper()} <{name}>")

    @classmethod
    def shutdown(cls) -> None:
        """Close the audio session."""
        if cls.session is not None:
            cls.session.close()
            cls.session = None

    @classmethod
    def update(cls) -> None:
        """Free finished voices and run their end callbacks (once per frame)."""
        cls.session.update()

    # ----- Volumes ----- #
    @classmethod
    def set_master_volume(cls, volume: float) -> None:
        """Set the master volume (0.0-1.0)."""
        cls.session.master_volume = volume

    @classmethod
    def set_bgm_volume(cls, volume: float) -> None:
        """Set the background music volume (0.0-1.0)."""
        cls.session.channel("bgm").volume = volume

    @classmethod
    def set_bgs_volume(cls, volume: float) -> None:
        """Set the background sounds volume (0.0-1.0)."""
        cls.session.channel("bgs").volume = volume

    @classmethod
    def set_me_volume(cls, volume: float) -> None:
        """Set the music effects volume (0.0-1.0)."""
        cls.session.channel("me").volume = volume

    @classmethod
    def set_se_volume(cls, volume: float) -> None:
        """Set the sound effects volume (0.0-1.0)."""
        cls.session.channel("se").volume = volume

    @classmethod
    def set_listener(cls, x: float, y: float) -> None:
        """Place the listener of positional sounds (the player)."""
        cls.session.listener = (x, y)

    # ----- Playback ----- #
    @classmethod
    def _play(cls, category: str, name: str, **kwargs) -> Voice | None:
        source = cls._sources[category].get(name)
        if source is None:
            logger.warning(f"[AudioManager] {category.upper()} '{name}' not found")
            return None
        try:
            if isinstance(source, str):
                source = (cls.session.open_stream(source) if category == "bgm"
                          else cls.session.load_sound(source))
                if category != "bgm":
                    cls._sources[category][name] = source
            return cls.session.channel(category).play(source, tag=name, **kwargs)
        except PyAudioGameError as e:
            logger.error(f"[AudioManager] Failed to play {category.upper()} '{name}': {e}")
            return None

    @classmethod
    def play_bgm(cls, name: str, loops: int = -1, start: float = 0.0,
                 fadein_ms: int = 0) -> Voice | None:
        """
        Play a background music, replacing the current one.

        Args:
            - name (str): BGM name.
            - loops (int): Extra repeats, -1 forever.
            - start (float): Start position in seconds.
            - fadein_ms (int): Fade in duration in milliseconds.
        """
        cls.stop("bgm")
        cls.session.channel("bgm").resume()
        return cls._play("bgm", name, loops=loops, start=start, fade_in=fadein_ms / 1000)

    @classmethod
    def play_bgs(cls, name: str, loops: int = -1, fadein_ms: int = 0) -> Voice | None:
        """Play a background sound, replacing one of the same name."""
        cls.stop("bgs", name)
        return cls._play("bgs", name, loops=loops, fade_in=fadein_ms / 1000)

    @classmethod
    def play_me(cls, name: str, pause_bgm: bool = True) -> Voice | None:
        """Play a music effect; with pause_bgm, the BGM pauses until it ends."""
        if cls.on_effect is not None:
            cls.on_effect("me", name, 1.0, None)
        bgm = cls.session.channel("bgm")
        if pause_bgm and bgm.busy:
            bgm.pause()
            return cls._play("me", name, on_end=lambda _voice: bgm.resume())
        return cls._play("me", name)

    @classmethod
    def play_se(cls, name: str, volume_modifier: float = 1.0,
                position: tuple[float, float] | None = None) -> Voice | None:
        """
        Play a sound effect.

        Args:
            - name (str): SE name.
            - volume_modifier (float): Volume multiplier (0.0-1.0).
            - position (tuple[float, float] | None): World position for positional audio.
        """
        if cls.on_effect is not None:
            cls.on_effect("se", name, volume_modifier, None if position is None else tuple(position))
        return cls._play("se", name, volume=max(0.0, min(1.0, volume_modifier)),
                         location=position)

    @classmethod
    def stop(cls, category: str, name: str | None = None, fadeout_ms: int = 0) -> None:
        """Stop a category, or only the sounds of one name in it."""
        cls.session.channel(category).stop(fade_out=fadeout_ms / 1000, tag=name)

    @classmethod
    def stop_bgm(cls, fadeout_ms: int = 0) -> None:
        """Stop the background music."""
        cls.stop("bgm", fadeout_ms=fadeout_ms)

    @classmethod
    def is_bgm_playing(cls) -> bool:
        """Check if a BGM is playing and not paused."""
        bgm = cls.session.channel("bgm")
        return bgm.busy and not bgm.paused

    @classmethod
    def busy(cls) -> bool:
        """Check if any audio is playing."""
        return cls.session.busy

    @classmethod
    def pause_all(cls) -> None:
        """Pause every sound."""
        cls.session.pause()

    @classmethod
    def resume_all(cls) -> None:
        """Resume every sound."""
        cls.session.resume()

    @classmethod
    def stop_all(cls, fadeout_ms: int = 0) -> None:
        """Stop every sound."""
        cls.session.stop(fade_out=fadeout_ms / 1000)
