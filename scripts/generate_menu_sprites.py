# -*- coding: utf-8 -*-

"""
scripts.generate_menu_sprites
___________________________________________________________________________________________________
Description:
    Draws the scenery of the title screen and of the main menu: a hall of the prison, open on the
    night. Run it from the root of the project: python scripts/generate_menu_sprites.py
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import cv2
import numpy as np

WIDTH, HEIGHT, TILE = 400, 180, 48
MIDDLE, HALF = 240, 90                      # of the opening
SPRING, RISE, FLOOR = 72, 62, 138           # where its arch starts, how high it is, and the floor
MOON, MOON_RADIUS = (246, 84), 32.6
FOLDER: str = "assets/sprites/"
GRID = np.mgrid[0:HEIGHT, 0:WIDTH]
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16


def bgr(text: str) -> np.ndarray:
    """A colour written as in a web page."""
    return np.array([int(text[i:i + 2], 16) for i in (4, 2, 0)], float)


def bands(value: np.ndarray, colors: list[str]) -> np.ndarray:
    """Values from 0 to 1 as a few colours, mixed by a pattern of points."""
    ys, xs = GRID
    steps = np.clip(value, 0, 1) * (len(colors) - 1) + BAYER[ys % 4, xs % 4] * 0.999
    return np.array([bgr(c) for c in colors])[np.minimum(steps.astype(int), len(colors) - 1)]


def solid(color: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """A picture that is only there where the mask is."""
    return np.dstack((color, np.where(mask, 255, 0))).astype(np.uint8)


def sky() -> np.ndarray:
    ys, xs = GRID
    far = np.hypot(xs - MOON[0], ys - MOON[1])
    image = bands(0.62 * ys / FLOOR + 0.55 * np.exp(-(far / 85) ** 2),
                  ["0b0d24", "13163a", "1d2050", "2c2b68", "433b82", "5f519c", "8069b2"])
    rng = np.random.default_rng(7)
    for x, y, light in zip(rng.integers(0, WIDTH, 170), rng.integers(0, 120, 170), rng.random(170)):
        if far[y, x] > MOON_RADIUS + 9:
            image[y, x] = bgr("fff6dc" if light > 0.8 else "a9a4dc" if light > 0.4 else "6a64a8")
    disc = far <= MOON_RADIUS
    shade = np.hypot(xs - MOON[0] + 10, ys - MOON[1] + 11) / (MOON_RADIUS * 1.55)
    moon = bands(shade ** 2, ["fffbe6", "f9efcb", "ecdcb4", "cdbb9f"])
    for x, y, size in ((-14, -8, 6), (8, -17, 4), (14, 4, 7), (-6, 12, 5), (-20, 6, 3), (2, -3, 3), (6, 20, 4)):
        crater = np.hypot(xs - MOON[0] - x, ys - MOON[1] - y)
        moon[crater <= size] = bgr("dccba6")
        moon[(crater <= size) & (np.hypot(xs - MOON[0] - x + 1, ys - MOON[1] - y + 1) > size)] = bgr("fffbe6")
    image[disc] = moon[disc]
    return image.astype(np.uint8)


def ridge(seed: int, base: float, height: float) -> np.ndarray:
    """The height of the ground, all along."""
    rng, xs = np.random.default_rng(seed), np.arange(WIDTH)
    line = sum(np.interp(xs, np.linspace(0, WIDTH, 2 ** n + 1), rng.random(2 ** n + 1)) / 2 ** (n - 3) for n in range(3, 7))
    return np.round(base - (line - line.min()) / np.ptp(line) * height)


def mountains() -> np.ndarray:
    """The mountains, and the towers of the prison in front."""
    ys, xs = GRID
    top = ridge(11, 130, 28)[None, :]
    color, mask = bands((ys - top) / 45, ["4a4288", "393470", "2a2859"]), ys >= top
    near = ridge(23, 142, 22)[None, :]
    color[ys >= near], mask = bgr("201f47"), mask | (ys >= near)
    dark, light = bgr("17173a"), bgr("ffc067")
    for left, wide, high in ((158, 13, 78), (171, 26, 104), (184, 9, 92), (290, 15, 68), (305, 20, 97), (318, 9, 84),
                             (20, 18, 80), (70, 12, 92), (352, 16, 76)):
        body = (xs >= left) & (xs < left + wide) & (ys >= high)
        teeth = (xs >= left - 1) & (xs <= left + wide) & (ys >= high - 4) & (ys < high) & ((ys >= high - 2) | ((xs - left) % 4 < 2))
        color[body | teeth], mask = dark, mask | body | teeth
        color[(xs == left + wide - 1 if left < MIDDLE else xs == left) & (ys >= high)] = bgr("3a3772")
        for row in range(high + 6, 132, 13):
            place = left + 3 + (row * 7 + left) % max(1, wide - 6)
            if (row + left) % 3:
                color[row:row + 3, place:place + 2] = light
    return solid(color, mask)


def mist() -> np.ndarray:
    """Long clouds; the picture goes on where it started."""
    image, rng = np.zeros((HEIGHT, WIDTH, 4), np.uint8), np.random.default_rng(5)
    ys, xs = GRID
    for _ in range(16):
        x, y = rng.integers(0, WIDTH), rng.integers(104, 136)
        wide, high = rng.integers(26, 70), rng.integers(2, 5)
        away = np.minimum(abs(xs - x), WIDTH - abs(xs - x))
        cloud = (away / wide) ** 2 + ((ys - y) / high) ** 2 <= 1
        image[cloud] = (*bgr("7c70b8"), np.uint8(60))
    return image


def hall() -> np.ndarray:
    """The wall and the floor, in front of the night."""
    ys, xs = GRID
    brick = cv2.imread("assets/tilesets/graphics/prison.png")[:TILE, :TILE].astype(float)
    color = np.tile(brick, (HEIGHT // TILE + 1, WIDTH // TILE + 1, 1))[:HEIGHT, :WIDTH]
    away = np.hypot((xs - MIDDLE) / HALF, np.minimum(ys - SPRING, 0) / RISE)     # 1: the edge of the opening
    color *= np.clip(1.25 - 0.32 * np.maximum(away - 1, 0), 0.62, 1.25)[..., None]
    color *= np.clip(0.62 + ys / 90, 0.62, 1)[..., None]

    hole = (away < 1) & (ys < FLOOR)
    near = (hole | (np.hypot((xs - MIDDLE) / (HALF + 9), np.minimum(ys - SPRING, 0) / (RISE + 9)) < 1)) & (ys < FLOOR)
    stones = near & ~hole                                                       # the frame, stone by stone
    turn = np.where(ys < SPRING, np.degrees(np.arctan2(SPRING - ys, xs - MIDDLE)), 0)
    joint = np.where(ys < SPRING, turn % 11.25 < 0.9, (ys - SPRING) % 14 == 13)
    color[stones] = bgr("4d5070")
    color[stones & (np.hypot((xs - MIDDLE) / (HALF + 2), np.minimum(ys - SPRING, 0) / (RISE + 2)) < 1)] = bgr("8d8cba")
    color[stones & joint] = bgr("20223a")
    rim = near & ~cv2.erode(near.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) & stones & (ys < FLOOR - 1)
    color[rim] = bgr("171929")

    mask = ~hole
    iron, shine = bgr("23253a"), bgr("6f74a0")
    for x, high, low in ((160, 0, 0), (176, 0, 0), (192, 46, 126), (208, 27, 131), (224, 20, 134), (240, 17, 133),
                         (256, 19, 135), (272, 24, 130), (288, 41, 128), (304, 0, 0), (320, 0, 0)):
        whole = not high
        for dx in range(3):                                                     # broken where they went through
            bar = (xs == x - 1 + dx) & hole & (whole | (ys < high + (dx * 2) % 3) | (ys > low - (dx * 3) % 4))
            color[bar], mask = shine if dx == (2 if x < MIDDLE else 0) else iron, mask | bar
    for y in (58, 104):
        for left, right in ((MIDDLE - HALF, 181), (300, MIDDLE + HALF)):
            bar = (ys >= y) & (ys < y + 3) & (xs >= left) & (xs < right) & hole
            color[bar], mask = iron, mask | bar
            color[bar & (ys == y)] = shine

    floor = ys >= FLOOR
    row = (ys - FLOOR) // 14
    slab = ((ys - FLOOR) % 14 == 0) | ((xs + row * 17) % 40 == 0)
    lit = np.clip(1 - abs(xs - MIDDLE) / (74 + (ys - FLOOR) * 0.9), 0, 1) * np.clip(1.15 - (ys - FLOOR) / 44, 0, 1)
    ground = bands(lit * 1.5, ["14151f", "1b1d2d", "26283f", "34365a", "474877"])
    color[floor] = np.where((slab & floor)[..., None], ground * 0.62, ground)[floor]
    color[ys == FLOOR] = np.where(abs(xs - MIDDLE) < HALF, 1, 0)[0][:, None] * bgr("a5a1d6") + \
        np.where(abs(xs - MIDDLE) < HALF, 0, 1)[0][:, None] * bgr("3a3d58")
    rng = np.random.default_rng(3)                                              # rubble under the bars
    for x in rng.integers(MIDDLE - HALF + 6, MIDDLE + HALF - 6, 26):
        size = rng.integers(1, 4)
        color[FLOOR - size:FLOOR, x:x + size + 1], mask[FLOOR - size:FLOOR, x:x + size + 1] = bgr("3c3e5c"), True
        color[FLOOR - size, x:x + size + 1] = bgr("8d8cba")
    return solid(np.clip(color, 0, 255), mask)


def glow() -> np.ndarray:
    """A round light, to be coloured."""
    ys, xs = np.mgrid[0:128, 0:128] - 63.5
    light = np.clip(1 - np.hypot(xs, ys) / 63.5, 0, 1) ** 2
    return np.dstack([np.full((128, 128, 3), 255.0), light * 255]).astype(np.uint8)


if __name__ == "__main__":
    for name, picture in (("menu_ciel", sky()), ("menu_monts", mountains()), ("menu_brume", mist()), ("menu_salle", hall()),
                          ("lueur", glow())):
        cv2.imwrite(f"{FOLDER}{name}.png", picture)
