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

# import game_libs
from game_libs.managers.audio import AudioManager
from game_libs.managers.scene import SceneManager
from game_libs.managers.display import DisplayManager
from game_libs.managers.options import OptionsManager
from game_libs.assets_registry import AssetsRegistry

from game_libs import logger


def run_frame() -> None:
    """Run one iteration of the main loop."""
    DisplayManager.tick()
    AudioManager.update()
    SceneManager.update(DisplayManager.get_delta_time())
    SceneManager.handle_events()
    if DisplayManager.begin_frame():
        SceneManager.render(DisplayManager.gfx)
        DisplayManager.end_frame()
    else:  # minimised: nothing is presented, so nothing waits on vsync
        sleep(0.005)


def main() -> None:
    """Main function to run the game."""
    logger.info("======= Start Game =======")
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
    AudioManager.shutdown()
    DisplayManager.shutdown()
    logger.info("======= Game Closed =======")


if __name__ == "__main__":
    main()
