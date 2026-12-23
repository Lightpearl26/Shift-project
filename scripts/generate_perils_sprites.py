# -*- coding: utf-8 -*-

"""
scripts.generate_perils_sprites
___________________________________________________________________________________________________
Description:
    Generates the provisional images of the spikes, one per side, and of the way out, with the
    types of entities that use them.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import json
import cv2
import numpy as np

SIZE = 48
EDGE, STEEL, SHINE = (38, 32, 34, 255), (150, 138, 134, 255), (222, 214, 208, 255)      # BGRA
# side the spikes come out of -> (name shown, turns of 90 degrees to the left, safe pixels of the tile)
SIDES = {"sol": ("Pics (sol)", 0, {"top": 30}), "droite": ("Pics (mur droit)", 1, {"left": 30}),
         "plafond": ("Pics (plafond)", 2, {"bottom": 30}), "gauche": ("Pics (mur gauche)", 3, {"right": 30})}


def spikes() -> np.ndarray:
    """Three spikes on the bottom of a tile."""
    image = np.zeros((SIZE, SIZE, 4), np.uint8)
    for left in range(0, SIZE, 16):
        tip, foot = (left + 8, 24), SIZE - 1
        cv2.fillPoly(image, [np.array([(left, foot), tip, (left + 15, foot)])], EDGE)
        cv2.fillPoly(image, [np.array([(left + 3, foot), (tip[0], 29), (left + 12, foot)])], STEEL)
        cv2.fillPoly(image, [np.array([(left + 4, foot), (tip[0] - 1, 30), (left + 6, foot)])], SHINE)
    return image


def way_out(step: int) -> np.ndarray:
    """An arch full of light, which breathes."""
    image = np.zeros((SIZE * 2, SIZE, 4), np.uint8)
    for grow, color in ((0, EDGE), (3, STEEL), (6, EDGE)):
        cv2.ellipse(image, (24, 24), (23 - grow, 23 - grow), 0, 180, 360, color, -1)
        image[24:, 1 + grow:SIZE - 1 - grow] = color
    y, x = np.mgrid[0:SIZE * 2, 0:SIZE]
    inside = ((x - 24) ** 2 + (np.minimum(y, 24) - 24) ** 2 < 15 ** 2) & (abs(x - 24) < 15)
    light = np.clip(1.15 - abs(x - 24) / 22 + 0.1 * np.sin(y / 6 + step * np.pi / 2), 0, 1)[..., None]
    colors = np.array((90, 120, 60)) + light * (np.array((225, 255, 235)) - np.array((90, 120, 60)))
    image[inside, :3], image[inside, 3] = np.round(colors[inside] / 12) * 12 // 1.02, 255
    return image


def save(name: str, image: np.ndarray, width: int, height: int, frames: int, blueprint: dict) -> None:
    """Write an image, its description, and the type of entity that has it."""
    cv2.imwrite(f"assets/sprites/{name.lower()}.png", image)
    sheet = {"name": name.lower(), "image": f"{name.lower()}.png", "frame_width": width, "frame_height": height,
             "animation_nb_frames": frames, "frame_duration": 0.2}
    for path, data in ((f"assets/sprites/{name.lower()}.json", sheet), (f"assets/blueprints/{name}.json", blueprint)):
        with open(path, "w", encoding="utf-8", newline="\n") as file:
            json.dump(data, file, indent=4)
            file.write("\n")


def kind(label: str, name: str, height: int, **components: dict) -> dict:
    """A type of entity that is in nobody's way."""
    return {"label": label, "sprite": name.lower(), "components": ["Hitbox", "Properties", *components],
            "overrides": {"Hitbox": {"width": SIZE, "height": height}, "Properties": {"flags": 1}, **components}}


if __name__ == "__main__":
    for side, (label, turns, safe) in SIDES.items():
        name = f"Pics_{side}"
        margins = {edge: safe.get(edge, 6) for edge in ("left", "top", "right", "bottom")}
        save(name, np.rot90(spikes(), turns).copy(), SIZE, SIZE, 1, kind(label, name, SIZE, Danger=margins))
    save("Sortie", np.hstack([way_out(step) for step in range(4)]), SIZE, SIZE * 2, 4,
         kind("Sortie", "Sortie", SIZE * 2, Exit={"level": ""}))
