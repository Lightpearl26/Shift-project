# -*- coding: utf-8 -*-

"""
scripts.generate_numbers_sprites
___________________________________________________________________________________________________
Description:
    Generates the provisional images of the signs that number the rooms of a trial level, with their
    type of entity.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import json
from pathlib import Path

# import external modules
import cv2
import numpy as np

from generate_devices_sprites import BOARD, kind
from generate_perils_sprites import EDGE, SIZE, save

LAST, LIT = 11, (120, 220, 250, 255)            # BGRA


def sign(text: str) -> np.ndarray:
    """A board with a number, or an arrow that leads back."""
    image = np.zeros((SIZE, SIZE, 4), np.uint8)
    cv2.rectangle(image, (2, 6), (45, 41), EDGE, -1)
    cv2.rectangle(image, (4, 8), (43, 39), BOARD, -1)
    if text == "retour":
        cv2.arrowedLine(image, (37, 24), (11, 24), LIT, 4, tipLength=0.45)
        return image
    (width, height), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.9, 2)
    cv2.putText(image, text, ((SIZE - width) // 2, (SIZE + height) // 2), cv2.FONT_HERSHEY_SIMPLEX, 0.9, LIT, 2)
    return image


if __name__ == "__main__":
    looks = ["retour", *(str(number) for number in range(1, LAST + 1))]
    data = kind("Numero de salle", "Numero", (SIZE, SIZE), False)
    save("Numero", np.vstack([sign(look) for look in looks]), SIZE, SIZE, 1, data)
    path = Path("assets/sprites/numero.json")
    path.write_text(json.dumps({**json.loads(path.read_text("utf-8")), "looks": looks}, indent=4) + "\n", "utf-8")
