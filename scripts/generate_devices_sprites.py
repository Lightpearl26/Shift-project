# -*- coding: utf-8 -*-

"""
scripts.generate_devices_sprites
___________________________________________________________________________________________________
Description:
    Generates the provisional images of the mechanisms, with their types of entities: one row for
    each state, or for each colour of key.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import json
from pathlib import Path

# import external modules
import cv2
import numpy as np

from generate_perils_sprites import EDGE, SHINE, SIZE, STEEL, save

DARK, BOARD = (66, 58, 60, 255), (112, 100, 98, 255)                          # BGRA
AMBER, TEAL = (77, 184, 255, 255), (205, 225, 90, 255)
COLORS = ((72, 72, 226, 255), (236, 146, 74, 255), (104, 200, 96, 255), (70, 204, 250, 255))
NAMES = ("rouge", "bleu", "vert", "jaune")
KEY = 32


def lever(on: bool, knob: tuple, timed: bool) -> np.ndarray:
    """An arm on a stand, to the left or to the right."""
    image = np.zeros((SIZE, SIZE, 4), np.uint8)
    tip = (37, 13) if on else (11, 13)
    cv2.line(image, (24, 38), tip, EDGE, 7)
    cv2.line(image, (24, 38), tip, STEEL, 3)
    cv2.circle(image, tip, 6, EDGE, -1)
    cv2.circle(image, tip, 4, TEAL if on else knob, -1)
    cv2.rectangle(image, (8, 36), (39, 47), EDGE, -1)
    cv2.rectangle(image, (10, 38), (37, 45), DARK, -1)
    cv2.rectangle(image, (10, 38), (37, 39), STEEL, -1)
    if timed:                                           # a dial
        cv2.circle(image, (24, 40), 7, EDGE, -1)
        cv2.circle(image, (24, 40), 5, SHINE, -1)
        cv2.line(image, (24, 40), (24, 37), EDGE, 1)
        cv2.line(image, (24, 40), (26, 41), EDGE, 1)
    return image


def plate(on: bool) -> np.ndarray:
    image = np.zeros((12, SIZE, 4), np.uint8)
    cv2.rectangle(image, (0, 8), (SIZE - 1, 11), EDGE, -1)
    top = 6 if on else 1
    cv2.rectangle(image, (4, top), (43, 9), EDGE, -1)
    cv2.rectangle(image, (6, top + 2), (41, 8), TEAL if on else STEEL, -1)
    return image


def door(color: tuple | None = None) -> np.ndarray:
    """Steel boards, with a lock when it needs a key. The 24 px at the bottom are seen once."""
    image = np.full((SIZE * 2, SIZE // 2, 4), EDGE, np.uint8)
    image[:, 2:-2] = BOARD
    image[:, 2:4], image[:, 11:13] = SHINE, DARK
    for y in range(6, SIZE * 2, 24):                    # bands, with their rivets
        cv2.rectangle(image, (2, y), (21, y + 7), EDGE, -1)
        cv2.rectangle(image, (2, y + 1), (21, y + 6), color or STEEL, -1)
        for x in (5, 17):
            cv2.rectangle(image, (x, y + 3), (x + 1, y + 4), EDGE, -1)
    image[-4:] = EDGE
    image[-3:-1, 2:-2] = SHINE
    if color is not None:
        cv2.rectangle(image, (3, 38), (20, 60), EDGE, -1)
        cv2.rectangle(image, (5, 40), (18, 58), color, -1)
        cv2.circle(image, (11, 47), 3, EDGE, -1)
        cv2.rectangle(image, (10, 48), (12, 54), EDGE, -1)
    return image


def key(color: tuple) -> np.ndarray:
    image = np.zeros((KEY, KEY, 4), np.uint8)
    for paint, grow in ((EDGE, 2), (color, 0)):
        cv2.circle(image, (9, 15), 5, paint, 3 + 2 * grow)
        cv2.rectangle(image, (15 - grow // 2, 14 - grow), (28 + grow // 2, 16 + grow), paint, -1)
        for x in (21, 26):
            cv2.rectangle(image, (x - grow // 2, 16), (x + 2 + grow // 2, 21 + grow), paint, -1)
    return image


def kind(label: str, name: str, size: tuple[int, int], solid: bool) -> dict:
    """A type of entity directed by a script of its name; not solid: it is in nobody's way."""
    values = {"Hitbox": {"width": size[0], "height": size[1]}}
    if not solid:
        values["Properties"] = {"flags": 1}
    values["AI"] = {"name": "AIPageLogic", "script": f"templates/{name.lower()}", "args": {}}
    return {"label": label, "sprite": name.lower(), "components": ["Hitbox", "Properties", "AI", *(["Slide"] if solid else [])],
            "overrides": values}


if __name__ == "__main__":
    ON = ("inactif", "actif")
    for label, name, rows, looks, solid in (
            ("Levier", "Levier", [lever(on, COLORS[0], False) for on in (False, True)], ON, False),
            ("Levier minute", "Levier_minute", [lever(on, AMBER, True) for on in (False, True)], ON, False),
            ("Plaque", "Plaque", [plate(on) for on in (False, True)], ON, False),
            ("Porte", "Porte", [door()], (), True),
            ("Porte a cle", "Porte_a_cle", [door(color) for color in COLORS], NAMES, True),
            ("Cle", "Cle", [key(color) for color in COLORS], NAMES, False)):
        height, width = rows[0].shape[:2]
        save(name, np.vstack(rows), width, height, 1, kind(label, name, (width, height), solid))
        if looks:
            path = Path("assets/sprites") / f"{name.lower()}.json"
            path.write_text(json.dumps({**json.loads(path.read_text("utf-8")), "looks": looks}, indent=4) + "\n", "utf-8")
