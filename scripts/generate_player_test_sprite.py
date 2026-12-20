# -*- coding: utf-8 -*-

"""
scripts.generate_player_test_sprite
___________________________________________________________________________________________________
Description:
    Generates assets/sprites/player_test.png: one coloured row per animation state, one
    column per frame, each frame marked "row,col" with an arrow showing the facing side.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import os
import cv2
import numpy as np

OUTPUT_PATH = "assets/sprites/player_test.png"
FRAME_WIDTH = FRAME_HEIGHT = 48
FRAMES_PER_ANIMATION = 4
# idle, running, falling, jumping, crouching, hanging, wall, climbing, dashing (RGB)
COLORS = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0), (255, 0, 255),
          (0, 255, 255), (128, 128, 128), (255, 128, 0), (0, 0, 0)]


def main() -> None:
    """Draw and save the sheet."""
    sheet = np.zeros((FRAME_HEIGHT * len(COLORS), FRAME_WIDTH * FRAMES_PER_ANIMATION, 4), np.uint8)
    for line, (r, g, b) in enumerate(COLORS):
        for col in range(FRAMES_PER_ANIMATION):
            x, y = col * FRAME_WIDTH, line * FRAME_HEIGHT
            sheet[y:y + FRAME_HEIGHT, x:x + FRAME_WIDTH] = (b, g, r, 255)
            cx, cy = x + FRAME_WIDTH - 8, y + FRAME_HEIGHT // 2
            arrow = np.array([(cx, cy), (cx - 12, cy - 8), (cx - 12, cy + 8)], np.int32)
            cv2.fillPoly(sheet, [arrow], (255, 255, 255, 255))
            cv2.putText(sheet, f"{line},{col}", (x + 4, y + 16), cv2.FONT_HERSHEY_SIMPLEX, 0.4,
                        (0, 0, 0, 255), 1, cv2.LINE_AA)
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    cv2.imwrite(OUTPUT_PATH, sheet)
    print(f"Test player sprite saved to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
