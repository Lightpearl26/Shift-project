# -*- coding: utf-8 -*-

"""
scripts.generate_projectile_sprites
___________________________________________________________________________________________________
Description:
    Generates the provisional images of the projectile and of what launches it, with their types,
    and the type of the spikes that go in and out.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import json
import cv2
import numpy as np

EDGE, STEEL, SHINE = (38, 32, 34, 255), (150, 138, 134, 255), (222, 214, 208, 255)      # BGRA
DARK, EMBER, HOT = (70, 60, 62, 255), (60, 120, 240, 255), (170, 225, 255, 255)
MOVING = ["Velocity", "NextPosition", "XDirection", "State", "MapCollision", "EntityCollision"]


def projectile(step: int) -> np.ndarray:
    """A ball of fire, which flickers."""
    image = np.zeros((24, 24, 4), np.uint8)
    for radius, color in ((11, EDGE), (9, EMBER), (5 + step % 2, HOT)):
        cv2.circle(image, (12, 12), radius, color, -1)
    return image


def launcher() -> np.ndarray:
    """A block with a mouth, the same whatever way it launches."""
    image = np.zeros((48, 48, 4), np.uint8)
    for grow, color in ((0, EDGE), (3, STEEL), (6, DARK)):
        image[grow:48 - grow, grow:48 - grow] = color
    for radius, color in ((15, EDGE), (13, STEEL), (10, EDGE), (4, EMBER)):
        cv2.circle(image, (24, 24), radius, color, -1)
    for x, y in ((8, 8), (39, 8), (8, 39), (39, 39)):
        cv2.circle(image, (x, y), 2, SHINE, -1)
    return image


def write(path: str, data: dict) -> None:
    """Write a file of the game."""
    with open(path, "w", encoding="utf-8", newline="\n") as file:
        json.dump(data, file, indent=4)
        file.write("\n")


def sheet(name: str, image: np.ndarray, size: int, frames: int, **more: dict) -> None:
    """Write an image and its description."""
    cv2.imwrite(f"assets/sprites/{name}.png", image)
    write(f"assets/sprites/{name}.json", {
        "name": name, "image": f"{name}.png", "frame_width": size, "frame_height": size,
        "animation_nb_frames": frames, "frame_duration": 0.1, **more})


def kind(name: str, label: str, sprite: str, script: str, components: list[str], flags: int, size: int, **more: dict) -> None:
    """Write a type of entity."""
    write(f"assets/blueprints/{name}.json", {
        "label": label, "sprite": sprite, "components": ["Hitbox", *components, "Properties", "AI"],
        "overrides": {"Hitbox": {"width": size, "height": size}, "Properties": {"flags": flags}, **more,
                      "AI": {"name": "AIPageLogic", "script": f"templates/{script}", "args": {}}}})


if __name__ == "__main__":
    sheet("projectile", np.hstack([projectile(step) for step in range(2)]), 24, 2,
          light={"reach": 120, "color": [255, 170, 90], "power": 0.6, "halo": 20})
    sheet("lanceur", launcher(), 48, 1)
    kind("Projectile", "Projectile", "projectile", "projectile", [*MOVING, "Danger"], 2, 24)
    kind("Lanceur", "Lanceur", "lanceur", "lanceur", ["XDirection"], 0, 48)
    kind("Pics_rentrants", "Pics qui rentrent", "pics_sol", "pics_rentrants", ["Danger"], 1, 48,
         Danger={"left": 6, "top": 30, "right": 6, "bottom": 6})
