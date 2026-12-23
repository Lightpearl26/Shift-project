# -*- coding: utf-8 -*-

"""
tests.test_audio
___________________________________________________________________________________________________
Description:
    AudioManager on PyAudioGame, driven by an offline session.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from time import monotonic, sleep

# import external modules
import numpy as np
import pyaudiogame as pa
import pytest

# import game_libs
from game_libs.managers import audio
from game_libs.managers.audio import AudioManager


def tone(seconds: float) -> pa.Sound:
    t = np.arange(int(48000 * seconds), dtype=np.float32) / 48000
    return pa.Sound.from_array(0.2 * np.sin(2 * np.pi * 440 * t), 48000)


@pytest.fixture
def am(audio_session, tmp_path):
    AudioManager.init(audio_session, folder=str(tmp_path))
    AudioManager.register("se", "x", tone(1.0))
    AudioManager.register("me", "fanfare", tone(0.05))
    AudioManager.register("bgm", "theme", tone(2.0))
    yield AudioManager
    AudioManager.stop_all()


def advance(session, seconds: float) -> None:
    for _ in range(int(seconds * 100)):
        session.render(480)
        AudioManager.update()


def test_channel_volumes(am, audio_session) -> None:
    am.set_se_volume(0.2)
    am.set_master_volume(0.5)
    assert audio_session.channel("se").volume == pytest.approx(0.2)
    assert audio_session.master_volume == pytest.approx(0.5)


def test_me_pauses_and_resumes_bgm(am, audio_session) -> None:
    am.play_bgm("theme")
    am.play_me("fanfare")
    assert audio_session.channel("bgm").paused
    advance(audio_session, 0.2)
    assert not audio_session.channel("bgm").paused and am.is_bgm_playing()


def test_play_se_positioned(am) -> None:
    voice = am.play_se("x", position=(500, 0))
    assert tuple(voice.location) == (500, 0)


def test_play_se_unpositioned_with_modifier(am) -> None:
    voice = am.play_se("x", volume_modifier=0.5)
    assert voice.location is None and voice.volume == pytest.approx(0.5)


def test_spatial_silent_beyond_1000(am, audio_session) -> None:
    spatial = audio_session.spatial
    assert (spatial.model, spatial.min_distance, spatial.max_distance) == ("linear", 48, 1000)


def test_listener_follows(am, audio_session) -> None:
    am.set_listener(320, 240)
    assert tuple(audio_session.listener) == (320, 240)


def test_unknown_sound_returns_none(am) -> None:
    assert am.play_se("missing") is None


def test_audio_init_without_device_falls_back_to_null(monkeypatch, tmp_path) -> None:
    calls = []

    def fake_session(*args, **kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            raise pa.PyAudioGameError("no device")
        return pa.AudioSession.offline()

    monkeypatch.setattr(audio, "AudioSession", fake_session)
    AudioManager.init(folder=str(tmp_path))
    assert calls[1].get("backend") == "null" and AudioManager.session is not None


# ----- A device that falls asleep ----- #
@pytest.fixture
def headset(am, audio_session, monkeypatch):
    """The offline session stands for a wireless headset: it plays only when render() is called."""
    monkeypatch.setattr(am, "_plays", classmethod(lambda cls: True))
    monkeypatch.setattr(audio, "ASLEEP", 0.1)
    yield audio_session
    audio_session.render(1)
    am.session, am._asleep = audio_session, None


def _silence(am, seconds: float = 0.3) -> None:
    end = monotonic() + seconds
    while monotonic() < end:
        am.update()
        sleep(0.01)


def test_a_silent_headset_does_not_stop_the_game(am, headset) -> None:
    am.set_master_volume(0.5)
    am.set_bgm_volume(0.25)
    am.play_bgm("theme")
    _silence(am)
    assert am.session is not headset and am.session.device.backend == "null"
    assert am.session.master_volume == 0.5 and am.session.channel("bgm").volume == 0.25
    assert am.is_bgm_playing()
    for x in range(20_000):                     # more than its queue holds
        am.set_listener(x, 0)
    assert am.play_se("x", position=(0, 0)) is not None


def test_the_sound_comes_back_with_the_headset(am, headset) -> None:
    am.play_bgm("theme")
    am.play_se("x")
    _silence(am)
    silent = am.session
    am.set_bgm_volume(0.75)
    headset.render(4800)
    am.update()
    assert am.session is headset and silent.closed
    headset.render(4800)
    am.update()
    assert am.is_bgm_playing() and headset.channel("bgm").volume == 0.75
    assert not headset.channel("se").busy       # it is long over


def test_a_music_that_ended_meanwhile_stays_ended(am, headset) -> None:
    am.play_bgm("theme")
    _silence(am)
    am.stop_bgm()
    headset.render(4800)
    _silence(am, 0.05)
    headset.render(4800)
    am.update()
    assert am.session is headset and not am.is_bgm_playing()


def test_what_is_paused_is_not_asleep(am, headset) -> None:
    am.play_bgm("theme")
    headset.channel("bgm").pause()
    _silence(am)
    assert am.session is headset


def test_a_full_queue_does_not_stop_the_game(am, headset) -> None:
    am.play_se("x", position=(0, 0))
    for x in range(20_000):
        am.set_listener(x, 0)
    silent = am.session
    assert silent is not headset
    am.update()
    assert am.session is silent                 # nothing has moved: it is still asleep


def test_a_listener_that_stays_says_nothing(am, headset) -> None:
    am.play_se("x", position=(0, 0))
    for _ in range(20_000):
        am.set_listener(5.3, 5.3)
    assert am.session is headset
