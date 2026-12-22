#!.venv/Scripts/python
#-*- coding: utf-8 -*-

"""
game.py
___________________________________________________________________________________________________
This file is the game entry point: it initialises the managers and runs the main loop
(input, audio, scene update, rendering).
___________________________________________________________________________________________________
(c) Lafiteau Franck 2026
"""

# import built-in modules
from time import sleep

# import external modules
from pyvkgame import keys

# import game_libs
from game_libs.managers.audio import AudioManager
from game_libs.managers.scene import SceneManager
from game_libs.managers.display import DisplayManager
from game_libs.managers.options import OptionsManager
from game_libs.assets_registry import AssetsRegistry
from game_libs.navigation import build as navigation_build
from game_libs.rendering.fps_counter import FpsCounter

from game_libs import logger

fps_counter: FpsCounter = FpsCounter()      # F3 shows it, or hides it


def run_frame() -> None:
    """Run one iteration of the main loop."""
    DisplayManager.tick()
    fps_counter.update(DisplayManager.get_delta_time())
    if DisplayManager.window.keyboard.pressed(keys.F3):
        fps_counter.toggle()
    AudioManager.update()
    SceneManager.update(DisplayManager.get_delta_time())
    SceneManager.handle_events()
    if DisplayManager.begin_frame():
        assert DisplayManager.gfx is not None
        SceneManager.render(DisplayManager.gfx)
        fps_counter.render(DisplayManager.gfx)
        DisplayManager.end_frame()
    else:  # minimised: nothing is presented, so nothing waits on vsync
        sleep(0.005)


def main() -> None:
    """Main function to run the game."""
    logger.info("======= Start Game =======")
    navigation_build.warm_up(wait=False)    # pathfinding workers start while the game loads
    DisplayManager.init()
    AudioManager.init()
    AssetsRegistry.load_all_assets()
    SceneManager.init()
    OptionsManager.init()
    SceneManager.change_scene("MainMenu")

    logger.info("======= Start Main Loop =======")
    while not DisplayManager.should_close():
        run_frame()

    logger.info("======= Shutdown Game =======")
    OptionsManager.save()
    navigation_build.shut_down()
    AudioManager.shutdown()
    DisplayManager.shutdown()
    logger.info("======= Game Closed =======")


if __name__ == "__main__":
    main()
