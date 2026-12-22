# -*- coding: utf-8 -*-

"""
scripts.generate_pulse_sprites
___________________________________________________________________________________________________
Description:
    Generates the provisional images of what the impulse of Sora acts on, with their types of
    entities, and the icon of the impulse.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import cv2
import numpy as np

from generate_perils_sprites import EDGE, SHINE, SIZE, STEEL, save

STONE, DARK = (92, 82, 84, 255), (66, 58, 60, 255)      # BGRA
WOOD, PLANK = (62, 96, 140, 255), (44, 70, 106, 255)
BODY = ["Hitbox", "Velocity", "NextPosition", "State", "Properties", "EntityCollision", "Mass", "MapCollision",
        "XDirection"]


def slab(width: int, height: int, fill: tuple, line: tuple) -> np.ndarray:
    """A framed piece."""
    image = np.full((height, width, 4), EDGE, np.uint8)
    image[2:-2, 2:-2] = SHINE if fill is STONE else line
    image[4:-2, 4:-2] = line
    image[4:-6, 4:-6] = fill
    return image


def big_block() -> np.ndarray:
    """A heavy stone held by steel."""
    image = slab(SIZE * 2, SIZE * 2, STONE, DARK)
    for x in (10, 74):
        cv2.rectangle(image, (x, 4), (x + 11, 91), STEEL, -1)
        cv2.rectangle(image, (x, 4), (x + 11, 91), EDGE, 1)
        for y in (14, 47, 80):
            cv2.circle(image, (x + 6, y), 2, EDGE, -1)
    return image


def crack(image: np.ndarray, *lines: list[tuple[int, int]]) -> np.ndarray:
    """Cracks across an image."""
    for points in lines:
        for color, width, shift in ((SHINE, 1, 1), (EDGE, 2, 0)):
            cv2.polylines(image, [np.array(points) + shift], False, color, width)
    return image


def crate() -> np.ndarray:
    image = slab(SIZE, SIZE, WOOD, PLANK)
    for y in (15, 30):
        cv2.line(image, (4, y), (41, y), PLANK, 2)
    return crack(image, [(30, 2), (22, 14), (28, 22), (16, 32), (20, 45)], [(28, 22), (44, 28)], [(22, 14), (6, 10)])


def wall() -> np.ndarray:
    image = slab(SIZE, SIZE * 2, STONE, DARK)
    return crack(image, [(14, 2), (26, 20), (16, 38), (30, 56), (20, 74), (26, 93)], [(26, 20), (44, 14)],
                 [(16, 38), (3, 46)], [(30, 56), (45, 62)], [(20, 74), (6, 82)])


def icon() -> np.ndarray:
    """Two rings of light around a core."""
    image = np.zeros((SIZE, SIZE, 4), np.uint8)
    for radius, width, color in ((20, 2, (200, 220, 90, 255)), (13, 2, (225, 240, 150, 255)), (5, -1, (255, 255, 235, 255))):
        cv2.circle(image, (24, 24), radius, color, width)
    return image


def kind(label: str, name: str, size: tuple[int, int], body: bool, **components: dict) -> dict:
    """A type of entity that stops the others."""
    values = {"Hitbox": {"width": size[0], "height": size[1]}}
    if body:
        values |= {"Velocity": {"x": 0, "y": 0}, "NextPosition": {"x": 0, "y": 0}, "Mass": {"value": 60.0},
                   "XDirection": {"value": 0}}
    values |= {component: value for component, value in components.items() if value}
    return {"label": label, "sprite": name.lower(), "components": [*(BODY if body else BODY[:1] + ["Properties"]), *components],
            "overrides": values}


if __name__ == "__main__":
    for label, name, image, body, components in (
            ("Gros bloc", "Gros_bloc", big_block(), True, {"Pulsed": {"distance": 96}, "Crusher": {}}),
            ("Caisse fissuree", "Caisse_fissuree", crate(), False, {"Cracked": {}}),
            ("Mur fissure", "Mur_fissure", wall(), False, {"Cracked": {}})):
        height, width = image.shape[:2]
        save(name, image, width, height, 1, kind(label, name, (width, height), body, **components))
    cv2.imwrite("assets/sprites/icone_impulsion.png", icon())
