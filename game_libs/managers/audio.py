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
from functools import wraps
from os import listdir
from os.path import join, splitext
from time import monotonic

# import external modules
from typing import Callable

from pyaudiogame import AudioSession, EventType, PyAudioGameError, Sound, Voice

# import config
from .. import config

# Import logger
from .. import logger

CATEGORIES: tuple[str, ...] = ("bgm", "bgs", "me", "se")
EXTENSIONS: tuple[str, ...] = (".mp3", ".ogg", ".wav", ".flac", ".opus", ".mod", ".it", ".xm",
                               ".s3m")


ASLEEP: float = 2.0         # seconds without playing anything after which the device is asleep
UNSAID = (EventType.VOICE_ENDED, EventType.OS_VOLUME_CHANGED)


def _never_stops(command):
    """A command that the device does not take does not stop the game: it goes on without sound."""
    @wraps(command)
    def safe(cls, *args, **kwargs):
        try:
            return command(cls, *args, **kwargs)
        except PyAudioGameError as e:
            if cls._asleep is not None or not cls._plays():
                raise
            cls._sleep(str(e))
            return command(cls, *args, **kwargs)
    return safe


# ----- AudioManager class ----- #
class AudioManager:
    """
    AudioManager object

    Plays BGM (streamed), BGS, ME and SE (in memory) on their channel. Channel volume is the
    category volume, the session master volume is the master volume. A ME pauses the BGM and
    resumes it when it ends. Fades are given in milliseconds, as before.

    A wireless headset that is switched off may stay the device of the system and play nothing,
    without a word: commands pile up, then block the game. When nothing moves any more, a silent
    session replaces the real one, which is watched and comes back as soon as it plays again.
    """
    session: AudioSession | None = None
    on_effect: Callable[[str, str, float, tuple | None], None] | None = None     # hears each se and me played
    _sources: dict[str, dict[str, str | Sound]] = {c: {} for c in CATEGORIES}
    _asleep: AudioSession | None = None         # the real session, while a silent one replaces it
    _heard_from: tuple[float, float] | None = None
    _marks: list[int] = []                      # where the voices of the real session were last seen
    _moved: float = 0.0                         # when they last moved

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
        cls.session, cls._asleep, cls._marks = session, None, []
        cls._heard_from = None
        cls._place(session)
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
        if cls._asleep is not None:
            cls._asleep.close()
            cls._asleep = None

    @classmethod
    @_never_stops
    def update(cls) -> None:
        """Free finished voices and run their end callbacks (once per frame)."""
        for session in (cls.session, cls._asleep):
            for event in session.update() if session is not None else ():
                if event.type not in UNSAID:
                    logger.info(f"[AudioManager] {event.type.name}: {event.message}")
        if cls._plays():
            cls._watch()

    # ----- Sleeping device ----- #
    @staticmethod
    def _place(session: AudioSession) -> None:
        session.set_spatial(model="linear", min_distance=48, max_distance=1000)

    @classmethod
    def _plays(cls) -> bool:
        """There is a device, that plays by itself."""
        return not cls.session.is_offline

    @classmethod
    def _watch(cls) -> None:
        """Replace a device that plays nothing any more, or take it back."""
        marks, now = cls._read_marks(cls._asleep or cls.session), monotonic()
        if cls._asleep is not None:
            if marks != cls._marks:
                cls._wake()
        elif marks != cls._marks or not marks:
            cls._marks, cls._moved = marks, now
        elif now - cls._moved >= ASLEEP:
            cls._sleep("it does not play anything any more")

    @staticmethod
    def _read_marks(session: AudioSession) -> list[int]:
        """Where each voice is, among those that should move."""
        return [] if session.paused else [voice.position for voice in session.voices
                                          if not voice.paused and not voice.channel.paused]

    @classmethod
    def _sleep(cls, why: str) -> None:
        device = cls.session.device
        logger.warning(f"[AudioManager] No sound from {device.name if device else 'the device'}: {why}. Going on without")
        silent = AudioSession(name="Shift", backend="null")
        cls._place(silent)
        cls._asleep, cls.session = cls.session, silent
        cls._marks = cls._read_marks(cls._asleep)
        cls._carry(cls._asleep, silent)

    @classmethod
    def _wake(cls) -> None:
        logger.info("[AudioManager] The sound is back")
        silent, cls.session, cls._asleep = cls.session, cls._asleep, None
        cls.session.stop()                      # what it was playing is long over
        cls.session.channel("bgm").resume()
        cls._carry(silent, cls.session)
        silent.close()

    @classmethod
    def _carry(cls, old: AudioSession, new: AudioSession) -> None:
        """Go on in another session: the volumes, the listener and the music."""
        new.master_volume, new.listener = old.master_volume, old.listener
        for category in CATEGORIES:
            new.channel(category).volume = old.channel(category).volume
        for category in ("bgm", "bgs"):
            for voice in old.channel(category).voices:
                if not voice.stopping:
                    cls._play(category, voice.tag, loops=-1, start=voice.time)

    # ----- Volumes ----- #
    @classmethod
    @_never_stops
    def set_master_volume(cls, volume: float) -> None:
        """Set the master volume (0.0-1.0)."""
        cls.session.master_volume = volume

    @classmethod
    @_never_stops
    def set_bgm_volume(cls, volume: float) -> None:
        """Set the background music volume (0.0-1.0)."""
        cls.session.channel("bgm").volume = volume

    @classmethod
    @_never_stops
    def set_bgs_volume(cls, volume: float) -> None:
        """Set the background sounds volume (0.0-1.0)."""
        cls.session.channel("bgs").volume = volume

    @classmethod
    @_never_stops
    def set_me_volume(cls, volume: float) -> None:
        """Set the music effects volume (0.0-1.0)."""
        cls.session.channel("me").volume = volume

    @classmethod
    @_never_stops
    def set_se_volume(cls, volume: float) -> None:
        """Set the sound effects volume (0.0-1.0)."""
        cls.session.channel("se").volume = volume

    @classmethod
    @_never_stops
    def set_listener(cls, x: float, y: float) -> None:
        """Place the listener of positional sounds (the player)."""
        if cls._heard_from != (x, y):           # each time, a command for each sound that has a place
            cls.session.listener = (x, y)
            cls._heard_from = (x, y)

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
    @_never_stops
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
    @_never_stops
    def play_bgs(cls, name: str, loops: int = -1, fadein_ms: int = 0) -> Voice | None:
        """Play a background sound, replacing one of the same name."""
        cls.stop("bgs", name)
        return cls._play("bgs", name, loops=loops, fade_in=fadein_ms / 1000)

    @classmethod
    @_never_stops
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
    @_never_stops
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
    @_never_stops
    def play_menu(cls, name: str) -> Voice | None:
        """Play the sound of a menu: only who has the menu open hears it."""
        return cls._play("se", name)

    @classmethod
    @_never_stops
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
    @_never_stops
    def pause_all(cls) -> None:
        """Pause every sound."""
        cls.session.pause()

    @classmethod
    @_never_stops
    def resume_all(cls) -> None:
        """Resume every sound."""
        cls.session.resume()

    @classmethod
    @_never_stops
    def stop_all(cls, fadeout_ms: int = 0) -> None:
        """Stop every sound."""
        cls.session.stop(fade_out=fadeout_ms / 1000)
