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
from argparse import ArgumentParser, Namespace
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
from game_libs.net.protocol import PORT
from game_libs.net.share import CodeError, read as read_code
from game_libs.rendering.fps_counter import FpsCounter

from game_libs import config, logger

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


HERE: str = "127.0.0.1"


def read_arguments(arguments: list[str] | None = None) -> Namespace:
    """What the command line asks for; leaves with a message when it makes no sense."""
    parser = ArgumentParser(description="Shift")
    parser.add_argument("--heberger", metavar="NIVEAU", help="lance une partie a deux dans ce niveau, avec Kael")
    parser.add_argument("--rejoindre", metavar="CODE", help=f"rejoint une partie, avec Sora ; {HERE} : sur ce PC")
    parser.add_argument("--local", action="store_true", help="avec --heberger : sur ce PC seulement, sans code")
    parser.add_argument("--brouillons", action="store_true",
                        help="joue ce que l'editeur n'a pas encore publie, a deux sur ce PC seulement")
    asked = parser.parse_args(arguments)
    if asked.heberger is not None and asked.rejoindre is not None:
        parser.error("choisissez --heberger ou --rejoindre")
    if asked.local and asked.heberger is None:
        parser.error("--local va avec --heberger")
    if asked.brouillons and not asked.local and asked.rejoindre != HERE:
        parser.error(f"--brouillons va avec --local, ou avec --rejoindre {HERE}")
    AssetsRegistry.drafts = config.DRAFTS_FOLDER if asked.brouillons else None
    if asked.heberger is not None and not AssetsRegistry.exists("level", asked.heberger):
        parser.error(f"le niveau {asked.heberger} n'existe pas")
    if asked.rejoindre not in (None, HERE):
        try:
            read_code(asked.rejoindre)
        except CodeError:
            parser.error("ce code est mal recopie")
    return asked


def open_first_scene(asked: Namespace) -> None:
    """Go where the command line says, or to the video of the studio."""
    if asked.heberger is not None and not SceneManager.get_scene("Game").open(asked.heberger, asked.local):
        SceneManager.change_scene("Game")
    elif asked.rejoindre is not None:
        scene = SceneManager.get_scene("Join")
        SceneManager.change_scene("Join")
        if asked.rejoindre == HERE:
            scene.call_at(HERE, PORT, patience=30)      # the other game may still be loading
        else:
            scene.write(asked.rejoindre)
            scene.call()
    else:
        SceneManager.change_scene("Studio")


def main(arguments: list[str] | None = None) -> None:
    """Main function to run the game."""
    asked = read_arguments(arguments)
    logger.info("======= Start Game =======")
    if asked.rejoindre is None:
        navigation_build.warm_up(wait=False)    # pathfinding workers start while the game loads
    DisplayManager.init()
    AudioManager.init()
    AssetsRegistry.load_all_assets()
    SceneManager.init()
    OptionsManager.init(apart=asked.heberger is not None or asked.rejoindre is not None)
    open_first_scene(asked)

    logger.info("======= Start Main Loop =======")
    while not DisplayManager.should_close():
        run_frame()

    logger.info("======= Shutdown Game =======")
    for name in ("Game", "Joined"):
        SceneManager.get_scene(name).farewell(3)
    OptionsManager.save()
    navigation_build.shut_down()
    AudioManager.shutdown()
    DisplayManager.shutdown()
    logger.info("======= Game Closed =======")


if __name__ == "__main__":
    main()
