# -*- coding: utf-8 -*-

"""
tests.test_menu_style
___________________________________________________________________________________________________
Description:
    How the menus move, the light between two scenes, and the video of the studio.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest
from pyvkgame import keys

# import game_libs
import game
from game_libs.managers.display import DisplayManager
from game_libs.managers.scene import SceneManager, SceneState
from game_libs.rendering.menu_motion import MenuMotion
from game_libs.scenes import studio
from game_libs.transitions import LightIn, LightOut

from .test_scenes_smoke import game_ready, loop, run         # noqa: F401 (fixtures)

gpu = pytest.mark.gpu


# ----- Entries ----- #
def moved(seconds: float, chosen: int = 0, count: int = 3, motion: MenuMotion | None = None) -> MenuMotion:
    motion = motion or MenuMotion()
    for _ in range(round(seconds * 60)):
        motion.update(1 / 60, chosen, count)
    return motion


def test_the_chosen_entry_stands_out_little_by_little() -> None:
    motion = moved(0.05)
    assert 0.1 < motion.look(0).focus < 0.9 and motion.look(1).focus == 0
    moved(1, motion=motion)
    assert motion.look(0).focus > 0.99
    moved(0.05, chosen=1, motion=motion)
    assert 0.1 < motion.look(0).focus < 0.9 and 0.1 < motion.look(1).focus < 0.9


def test_the_entries_come_one_after_the_other() -> None:
    motion = moved(0.2)
    assert motion.look(0).shown > motion.look(1).shown > motion.look(2).shown
    moved(1, motion=motion)
    assert all(motion.look(i).shown == 1 for i in range(3))
    motion.restart()
    assert motion.look(0).shown == 0


def test_an_entry_taken_or_refused_shows_it_for_a_moment() -> None:
    motion = moved(1)
    motion.flash(0)
    motion.shake(1)
    moved(0.05, motion=motion)
    assert motion.look(0).flash > 0 and motion.look(0).shift == 0
    assert motion.look(1).shift != 0 and motion.look(1).flash == 0
    moved(1, motion=motion)
    assert motion.look(0).flash == 0 and motion.look(1).shift == 0


def test_the_entries_may_change_while_they_are_shown() -> None:
    motion = moved(0.1, chosen=4, count=5)
    moved(0.1, chosen=0, count=2, motion=motion)
    assert motion.look(0).focus > 0 and motion.look(4).focus == 0


# ----- Light ----- #
@gpu
def test_the_light_closes_on_its_place_then_opens(loop) -> None:                    # noqa: F811
    def seen(transition, progress: float):
        transition.start()
        transition.update(progress * transition.duration / 1000)
        DisplayManager.tick()
        assert DisplayManager.begin_frame()
        gfx = DisplayManager.gfx
        gfx.fill((255, 255, 255, 255))
        with gfx.ui():
            transition.render(gfx)
        gfx.end()
        return DisplayManager.renderer.end_frame(capture=True)[..., :3]

    def world(img):
        """Without the black sides of a window that is not quite of the shape of the game."""
        return img[40:-40, 40:-40]

    place = (400, 300)
    for transition, closed in ((LightOut(400, place), 0.85), (LightIn(400, place), 0.15)):
        img = seen(transition, closed)
        assert img[300, 400].min() > 240 and img[900, 1700].max() < 40
        assert seen(transition, 1 - closed)[540, 960].min() > 240
    assert seen(LightOut(400, place), 1).max() < 40
    assert world(seen(LightIn(400, place), 1)).min() > 240


@gpu
def test_a_menu_can_be_used_while_it_comes(loop) -> None:                           # noqa: F811
    SceneManager.change_scene("MainMenu")
    run(loop, 3, {0: keys.E})
    assert SceneManager._state != SceneState.NORMAL


# ----- Studio ----- #
def _arrive(window, name: str) -> None:
    for _ in range(400):
        if SceneManager.get_current_scene().name == name:
            return
        run(window, 1)
    raise AssertionError(f"{name} never came")


@gpu
def test_the_game_opens_on_the_video_then_the_title(loop) -> None:                  # noqa: F811
    game.open_first_scene(game.read_arguments([]))
    scene = SceneManager.get_current_scene()
    assert scene.name == "Studio"
    scene.update(8.0)                       # the game took a while to load
    assert scene._video.progress < 0.1
    for _ in range(20):
        scene.update(0.1)
    assert run(loop, 1)[..., :3].std() > 0
    for _ in range(20):
        scene.update(0.1)
    _arrive(loop, "Welcome")


@gpu
def test_a_key_passes_the_video_and_only_it(loop) -> None:                          # noqa: F811
    SceneManager.change_scene("Studio")
    loop.inject_key(keys.E)
    run(loop, 1)
    assert SceneManager._state == SceneState.TRANSITION_OUT
    _arrive(loop, "Welcome")
    while SceneManager._state != SceneState.NORMAL:
        run(loop, 1)
    run(loop, 5)                            # E is still down
    assert SceneManager.get_current_scene().name == "Welcome" and SceneManager._state == SceneState.NORMAL


@gpu
def test_a_missing_video_is_passed(loop, monkeypatch) -> None:                      # noqa: F811
    monkeypatch.setattr(studio, "VIDEO", "assets/video/nothing.mp4")
    SceneManager.change_scene("Studio")
    _arrive(loop, "Welcome")


@gpu
def test_joining_from_the_command_line_has_no_video(loop, monkeypatch) -> None:     # noqa: F811
    monkeypatch.setattr(SceneManager.get_scene("Join"), "call_at", lambda *args, **kwargs: None)
    game.open_first_scene(game.read_arguments(["--rejoindre", "127.0.0.1"]))
    assert SceneManager.get_current_scene().name == "Join"
