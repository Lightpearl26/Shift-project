# -*- coding: utf-8 -*-

"""
tests.test_fps_counter
___________________________________________________________________________________________________
Description:
    Frames per second shown with F3.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest
from pyvkgame import keys

# import game_libs
import game
from game_libs.managers.audio import AudioManager
from game_libs.managers.display import DisplayManager
from game_libs.managers.scene import SceneManager
from game_libs.rendering.fps_counter import FpsCounter


def test_average_of_half_a_second() -> None:
    counter = FpsCounter()
    for _ in range(31):
        counter.update(1 / 60)
    assert counter.fps == 60
    for dt in (0.1, 0.4):
        counter.update(dt)
    assert counter.fps in (4, 5)


@pytest.mark.gpu
def test_f3_shows_and_hides_it(dm, window, monkeypatch) -> None:
    for name in ("render", "update", "handle_events"):
        monkeypatch.setattr(SceneManager, name, classmethod(lambda cls, *args: None))
    monkeypatch.setattr(AudioManager, "update", classmethod(lambda cls: None))
    monkeypatch.setattr(game, "fps_counter", FpsCounter())
    images = []
    monkeypatch.setattr(DisplayManager, "end_frame", classmethod(
        lambda cls: (cls.gfx.end(), images.append(cls.renderer.end_frame(capture=True)[..., :3].copy()))))

    def frame() -> bool:
        """Something is drawn in the corner, and only there."""
        game.run_frame()
        assert not images[-1][100:].any()
        return bool(images[-1][:100, :200].any())

    assert not frame()
    window.inject_key(keys.F3)
    assert [frame(), frame()] == [True, True]       # held: it does not blink
    window.inject_key(keys.F3, down=False)
    assert frame()
    window.inject_key(keys.F3)
    assert not frame()
    window.inject_key(keys.F3, down=False)
    window.poll_events()
