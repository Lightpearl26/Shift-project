# Couleur de la flèche directionnelle
ARROW_COLOR = (255, 255, 255)  # White arrow

def draw_arrow(surface, rect):
    # Draw a simple right-pointing triangle (arrow) on the right side of the frame
    cx = rect.x + rect.width - 8
    cy = rect.y + rect.height // 2
    points = [
        (cx, cy),
        (cx - 12, cy - 8),
        (cx - 12, cy + 8)
    ]
    pygame.draw.polygon(surface, ARROW_COLOR, points)
import pygame
import os

# Output path for the test player sprite
OUTPUT_PATH = "assets/sprites/player_test.png"

# Sprite parameters
FRAME_WIDTH = 48
FRAME_HEIGHT = 48
FRAMES_PER_ANIMATION = 4
ANIMATION_LINES = 9

# Colors for each animation line (distinct for visual debug)
COLORS = [
    (255, 0, 0),      # idle - red
    (0, 255, 0),      # running - green
    (0, 0, 255),      # falling - blue
    (255, 255, 0),    # jumping - yellow
    (255, 0, 255),    # crouching - magenta
    (0, 255, 255),    # hanging - cyan
    (128, 128, 128),  # wall - gray
    (255, 128, 0),    # climbing - orange
    (0, 0, 0)         # dashing - black
]

def main():
    pygame.init()
    sheet = pygame.Surface((FRAME_WIDTH * FRAMES_PER_ANIMATION, FRAME_HEIGHT * ANIMATION_LINES), pygame.SRCALPHA)
    for line in range(ANIMATION_LINES):
        color = COLORS[line % len(COLORS)]
        for col in range(FRAMES_PER_ANIMATION):
            rect = pygame.Rect(col * FRAME_WIDTH, line * FRAME_HEIGHT, FRAME_WIDTH, FRAME_HEIGHT)
            pygame.draw.rect(sheet, color, rect)
            # Dessiner la flèche directionnelle
            draw_arrow(sheet, rect)
            # Optionnel: dessiner le numéro de frame
            font = pygame.font.SysFont(None, 24)
            img = font.render(f"{line},{col}", True, (0,0,0))
            sheet.blit(img, (rect.x+4, rect.y+4))
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    pygame.image.save(sheet, OUTPUT_PATH)
    print(f"Test player sprite saved to {OUTPUT_PATH}")

if __name__ == "__main__":
    main()
