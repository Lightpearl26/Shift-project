# -*- coding: utf-8 -*-

"""
scripts.generate_reading_sprites
___________________________________________________________________________________________________
Description:
    Generates the provisional images of the texts and of the story objects, with their types of
    entities, and the signs that Sora sees.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import json
from pathlib import Path
from random import Random

# import external modules
import cv2
import numpy as np

from generate_devices_sprites import BOARD, DARK, KEY, TEAL, kind
from generate_perils_sprites import EDGE, SHINE, SIZE, STEEL, save

PAPER, INK, GOLD = (176, 214, 232, 255), (70, 80, 104, 255), (70, 190, 240, 255)       # BGRA
SIGNS, SIDE = 24, 16


def book() -> np.ndarray:
    """An open book on a stand."""
    image = np.zeros((SIZE, SIZE, 4), np.uint8)
    cv2.rectangle(image, (20, 26), (27, 44), EDGE, -1)
    cv2.rectangle(image, (22, 26), (25, 44), BOARD, -1)
    cv2.rectangle(image, (12, 43), (35, 47), EDGE, -1)
    cv2.rectangle(image, (4, 12), (43, 28), EDGE, -1)
    for left in (6, 25):
        cv2.rectangle(image, (left, 14), (left + 16, 26), PAPER, -1)
        for y in (17, 20, 23):
            cv2.line(image, (left + 3, y), (left + 13, y), INK, 1)
    return image


def poster() -> np.ndarray:
    image = np.zeros((SIZE, SIZE, 4), np.uint8)
    cv2.rectangle(image, (9, 3), (38, 42), EDGE, -1)
    cv2.rectangle(image, (11, 5), (36, 40), PAPER, -1)
    cv2.rectangle(image, (15, 9), (32, 19), INK, -1)
    for y in (24, 28, 32, 36):
        cv2.line(image, (15, y), (32 if y < 36 else 26, y), INK, 1)
    cv2.circle(image, (24, 6), 2, GOLD, -1)
    return image


def carving() -> np.ndarray:
    """Letters cut in a stone."""
    image = np.zeros((SIZE, SIZE, 4), np.uint8)
    cv2.rectangle(image, (3, 7), (44, 40), EDGE, -1)
    cv2.rectangle(image, (5, 9), (42, 38), STEEL, -1)
    cv2.rectangle(image, (5, 9), (42, 10), SHINE, -1)
    for y in (15, 22, 29):
        for x in range(9, 37, 7):
            cv2.line(image, (x, y), (x + 3, y + 3), DARK, 2)
    return image


def letter() -> np.ndarray:
    image = np.zeros((KEY, KEY, 4), np.uint8)
    cv2.rectangle(image, (3, 7), (28, 25), EDGE, -1)
    cv2.rectangle(image, (5, 9), (26, 23), PAPER, -1)
    cv2.polylines(image, [np.array([(5, 9), (15, 17), (26, 9)])], False, INK, 1)
    cv2.circle(image, (16, 18), 3, (72, 72, 226, 255), -1)
    return image


def locket() -> np.ndarray:
    image = np.zeros((KEY, KEY, 4), np.uint8)
    cv2.ellipse(image, (16, 8), (8, 7), 0, 0, 360, GOLD, 1)
    cv2.circle(image, (16, 20), 8, EDGE, -1)
    cv2.circle(image, (16, 20), 6, GOLD, -1)
    cv2.circle(image, (16, 20), 2, TEAL, -1)
    return image


def signs() -> np.ndarray:
    """A row of signs, white: strokes between the points of a small grid, never the same ones."""
    chance, image, known = Random(7), np.zeros((SIDE, SIDE * SIGNS, 4), np.uint8), set()
    for rank in range(SIGNS):
        while True:
            points = tuple(chance.sample([(x, y) for x in (3, 7, 11) for y in (2, 7, 12)], 4))
            if frozenset(points) not in known and len({x for x, _ in points}) > 1 and len({y for _, y in points}) > 1:
                break
        known.add(frozenset(points))
        for (x, y), (to_x, to_y) in zip(points, points[1:]):      # right angles, as carved
            for end in (((x, y), (to_x, y)), ((to_x, y), (to_x, to_y))):
                (a, b), (c, d) = end
                cv2.rectangle(image, (rank * SIDE + min(a, c), min(b, d)), (rank * SIDE + max(a, c) + 1, max(b, d) + 1),
                              (255, 255, 255, 255), -1)
    return image


if __name__ == "__main__":
    cv2.imwrite("assets/sprites/signes.png", signs())
    for label, name, rows, looks in (
            ("Texte", "Texte", [book(), poster(), carving()], ("livre", "affiche", "gravure")),
            ("Objet d'histoire", "Objet_histoire", [letter(), locket()], ("lettre", "medaillon"))):
        height, width = rows[0].shape[:2]
        save(name, np.vstack(rows), width, height, 1, kind(label, name, (width, height), False))
        path = Path("assets/sprites") / f"{name.lower()}.json"
        path.write_text(json.dumps({**json.loads(path.read_text("utf-8")), "looks": looks}, indent=4) + "\n", "utf-8")
