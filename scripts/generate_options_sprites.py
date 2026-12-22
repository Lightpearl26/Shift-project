# -*- coding: utf-8 -*-

"""
scripts.generate_options_sprites
___________________________________________________________________________________________________
Description:
    Generates the gamepad of the options, drawn small then enlarged like the rest of the game.
    Its buttons are where game_libs.rendering.pad_view links them.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import cv2
import numpy as np

PIXEL: int = 4
WIDTH, HEIGHT = 184, 124                    # before it is enlarged
EDGE, BODY, LIGHT, SHADE = (30, 20, 18, 255), (88, 64, 58, 255), (124, 94, 86, 255), (68, 48, 44, 255)     # BGRA
HOLE, STICK, SHINE, METAL = (36, 24, 22, 255), (128, 98, 90, 255), (162, 130, 120, 255), (104, 78, 72, 255)
COLORS = {"Y": (80, 200, 240, 255), "B": (80, 90, 230, 255), "A": (110, 210, 110, 255), "X": (240, 150, 90, 255)}


def at(x: float, y: float) -> tuple[int, int]:
    """A place from the centre, in pixels of the screen."""
    return round(WIDTH / 2 + x / PIXEL), round(HEIGHT / 2 + y / PIXEL)


def shape() -> np.ndarray:
    """Where the body is."""
    mask = np.zeros((HEIGHT, WIDTH), np.uint8)
    half = [(0, -186), (120, -186), (190, -196), (262, -176), (306, -120), (330, -30), (346, 70), (348, 150), (330, 204),
            (296, 222), (258, 210), (226, 176), (190, 142), (150, 130), (0, 130)]
    points = [at(x, y) for x, y in half] + [at(-x, y) for x, y in reversed(half)]
    cv2.fillPoly(mask, [np.array(points)], 255)
    return cv2.threshold(cv2.GaussianBlur(mask, (9, 9), 0), 127, 255, cv2.THRESH_BINARY)[1]


def gamepad() -> np.ndarray:
    image = np.zeros((HEIGHT, WIDTH, 4), np.uint8)
    for side in (-1, 1):                    # the bumpers, behind
        a, b = at(side * 200 - 80, -232), at(side * 200 + 80, -160)
        cv2.rectangle(image, a, b, METAL, -1)
        cv2.rectangle(image, a, b, EDGE, 1)
        cv2.line(image, (a[0] + 1, a[1] + 1), (b[0] - 1, a[1] + 1), SHINE, 1)
    mask = shape()
    image[mask > 0] = BODY
    inner = cv2.erode(mask, np.ones((3, 3), np.uint8))
    up, down = np.roll(inner, 2, axis=0), np.roll(inner, -3, axis=0)
    image[(inner > 0) & (up == 0)] = LIGHT
    image[(inner > 0) & (down == 0)] = SHADE
    image[(mask > 0) & (inner == 0)] = EDGE
    for x, y in ((-200, -58), (75, 66)):    # the sticks
        cv2.circle(image, at(x, y), 13, HOLE, -1)
        cv2.circle(image, at(x, y), 9, STICK, -1)
        cv2.circle(image, at(x, y), 6, METAL, 1)
        cv2.ellipse(image, at(x, y), (8, 8), 0, 200, 320, SHINE, 1)
    x, y = at(-105, 66)                     # the cross
    for w, h in ((5, 15), (15, 5)):
        cv2.rectangle(image, (x - w, y - h), (x + w, y + h), HOLE, -1)
    for w, h in ((3, 13), (13, 3)):
        cv2.rectangle(image, (x - w, y - h), (x + w, y + h), METAL, -1)
    for dx, dy in ((0, -9), (0, 9), (-9, 0), (9, 0)):
        cv2.rectangle(image, (x + dx - 1, y + dy - 1), (x + dx + 1, y + dy + 1), SHINE, -1)
    for x in (-48, 48):                     # Select and Start
        px, py = at(x, -58)
        cv2.rectangle(image, (px - 5, py - 3), (px + 5, py + 3), HOLE, -1)
        cv2.rectangle(image, (px - 4, py - 2), (px + 4, py + 2), SHINE, -1)
    for (x, y), color in zip(((200, -108), (250, -58), (200, -8), (150, -58)), COLORS.values()):
        cv2.circle(image, at(x, y), 7, HOLE, -1)
        cv2.circle(image, at(x, y), 5, color, -1)
        cv2.ellipse(image, at(x, y), (4, 4), 0, 200, 300, (245, 245, 245, 255), 1)
    return cv2.resize(image, None, fx=PIXEL, fy=PIXEL, interpolation=cv2.INTER_NEAREST)


if __name__ == "__main__":
    cv2.imwrite("assets/sprites/manette.png", gamepad())
