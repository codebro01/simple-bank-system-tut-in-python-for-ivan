import random
import pygame

# ---------- Settings ----------
COLS, ROWS, CELL = 10, 20, 30
SIDE = 180                      # width of the info panel on the right
WIDTH, HEIGHT = COLS * CELL + SIDE, ROWS * CELL
FPS = 60

BG = (25, 25, 35)
GRID_LINE = (45, 45, 60)
TEXT = (230, 230, 240)

# Each block kind: its shape (1 = filled square) and its colour
PIECES = {
    "I": ([[1, 1, 1, 1]],             (0, 220, 230)),
    "O": ([[1, 1], [1, 1]],           (240, 220, 60)),
    "T": ([[0, 1, 0], [1, 1, 1]],     (170, 90, 220)),
    "S": ([[0, 1, 1], [1, 1, 0]],     (80, 210, 100)),
    "Z": ([[1, 1, 0], [0, 1, 1]],     (230, 70, 70)),
    "J": ([[1, 0, 0], [1, 1, 1]],     (70, 100, 230)),
    "L": ([[0, 0, 1], [1, 1, 1]],     (240, 150, 50)),
}


class Piece:
    def __init__(self, kind):
        shape, color = PIECES[kind]
        self.shape = [row[:] for row in shape]
        self.color = color
        self.x = COLS // 2 - len(self.shape[0]) // 2
        self.y = 0

    def rotated(self):
        # turn the shape 90 degrees clockwise
        return [list(row) for row in zip(*self.shape[::-1])]


def new_bag():
    """Shuffle all 7 kinds so you get a fair mix of blocks."""
    bag = list(PIECES.keys())
    random.shuffle(bag)
    return bag


def fits(shape, x, y, grid):
    """True if the shape can sit at (x, y) without hitting walls or blocks."""
    for r, row in enumerate(shape):
        for c, filled in enumerate(row):
            if not filled:
                continue
            nx, ny = x + c, y + r
            if nx < 0 or nx >= COLS or ny >= ROWS:
                return False
            if ny >= 0 and grid[ny][nx] is not None:
                return False
    return True


def draw_cell(surface, color, gx, gy, ox=0, oy=0):
    rect = pygame.Rect(ox + gx * CELL, oy + gy * CELL, CELL, CELL)
    pygame.draw.rect(surface, color, rect.inflate(-2, -2), border_radius=4)


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Block Stacker")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("arial", 22)
    big_font = pygame.font.SysFont("arial", 40, bold=True)
    pygame.key.set_repeat(160, 55)   # holding a key repeats it

    def reset():
        state = {
            "grid": [[None] * COLS for _ in range(ROWS)],
            "bag": new_bag(),
            "score": 0,
            "lines": 0,
            "level": 1,
            "over": False,
            "fall_timer": 0,
        }
        state["piece"] = Piece(state["bag"].pop())
        state["next"] = Piece(state["bag"].pop())
        return state

    def spawn(s):
        s["piece"] = s["next"]
        if not s["bag"]:
            s["bag"] = new_bag()
        s["next"] = Piece(s["bag"].pop())
        if not fits(s["piece"].shape, s["piece"].x, s["piece"].y, s["grid"]):
            s["over"] = True

    def lock(s):
        p = s["piece"]
        for r, row in enumerate(p.shape):
            for c, filled in enumerate(row):
                if filled and p.y + r >= 0:
                    s["grid"][p.y + r][p.x + c] = p.color
        # clear full rows
        full = [i for i, row in enumerate(s["grid"]) if all(cell is not None for cell in row)]
        for i in full:
            del s["grid"][i]
            s["grid"].insert(0, [None] * COLS)
        if full:
            s["score"] += {1: 100, 2: 300, 3: 500, 4: 800}[len(full)] * s["level"]
            s["lines"] += len(full)
            s["level"] = s["lines"] // 10 + 1
        spawn(s)

    def move(s, dx, dy):
        p = s["piece"]
        if fits(p.shape, p.x + dx, p.y + dy, s["grid"]):
            p.x += dx
            p.y += dy
            return True
        return False

    def rotate(s):
        p = s["piece"]
        new_shape = p.rotated()
        # try rotating in place, then nudge left/right if near a wall
        for kick in (0, -1, 1, -2, 2):
            if fits(new_shape, p.x + kick, p.y, s["grid"]):
                p.shape = new_shape
                p.x += kick
                return

    def hard_drop(s):
        dropped = 0
        while move(s, 0, 1):
            dropped += 1
        s["score"] += dropped * 2
        lock(s)

    s = reset()
    running = True

    while running:
        dt = clock.tick(FPS)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif s["over"]:
                    if event.key == pygame.K_r:
                        s = reset()
                else:
                    if event.key == pygame.K_LEFT:
                        move(s, -1, 0)
                    elif event.key == pygame.K_RIGHT:
                        move(s, 1, 0)
                    elif event.key == pygame.K_DOWN:
                        if move(s, 0, 1):
                            s["score"] += 1
                    elif event.key == pygame.K_UP:
                        rotate(s)
                    elif event.key == pygame.K_SPACE:
                        hard_drop(s)

        # gravity: blocks fall faster as the level goes up
        if not s["over"]:
            s["fall_timer"] += dt
            delay = max(80, 700 - (s["level"] - 1) * 60)
            if s["fall_timer"] >= delay:
                s["fall_timer"] = 0
                if not move(s, 0, 1):
                    lock(s)

        # ---------- Drawing ----------
        screen.fill(BG)

        # grid lines
        for x in range(COLS + 1):
            pygame.draw.line(screen, GRID_LINE, (x * CELL, 0), (x * CELL, HEIGHT))
        for y in range(ROWS + 1):
            pygame.draw.line(screen, GRID_LINE, (0, y * CELL), (COLS * CELL, y * CELL))

        # settled blocks
        for gy, row in enumerate(s["grid"]):
            for gx, color in enumerate(row):
                if color:
                    draw_cell(screen, color, gx, gy)

        if not s["over"]:
            p = s["piece"]

            # ghost: shows where the block will land
            ghost_y = p.y
            while fits(p.shape, p.x, ghost_y + 1, s["grid"]):
                ghost_y += 1
            for r, row in enumerate(p.shape):
                for c, filled in enumerate(row):
                    if filled:
                        rect = pygame.Rect((p.x + c) * CELL, (ghost_y + r) * CELL, CELL, CELL)
                        pygame.draw.rect(screen, p.color, rect.inflate(-2, -2), 2, border_radius=4)

            # the falling block
            for r, row in enumerate(p.shape):
                for c, filled in enumerate(row):
                    if filled:
                        draw_cell(screen, p.color, p.x + c, p.y + r)

        # side panel
        px = COLS * CELL + 20
        screen.blit(font.render(f"Score: {s['score']}", True, TEXT), (px, 20))
        screen.blit(font.render(f"Lines: {s['lines']}", True, TEXT), (px, 55))
        screen.blit(font.render(f"Level: {s['level']}", True, TEXT), (px, 90))
        screen.blit(font.render("Next:", True, TEXT), (px, 150))
        nxt = s["next"]
        for r, row in enumerate(nxt.shape):
            for c, filled in enumerate(row):
                if filled:
                    draw_cell(screen, nxt.color, c, r, ox=px, oy=190)

        small = pygame.font.SysFont("arial", 16)
        help_lines = ["Left/Right: move", "Up: rotate", "Down: soft drop", "Space: hard drop", "Esc: quit"]
        for i, line in enumerate(help_lines):
            screen.blit(small.render(line, True, (150, 150, 170)), (px, 400 + i * 22))

        if s["over"]:
            overlay = pygame.Surface((COLS * CELL, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 170))
            screen.blit(overlay, (0, 0))
            t1 = big_font.render("GAME OVER", True, (255, 90, 90))
            t2 = font.render("Press R to restart", True, TEXT)
            screen.blit(t1, (COLS * CELL // 2 - t1.get_width() // 2, HEIGHT // 2 - 40))
            screen.blit(t2, (COLS * CELL // 2 - t2.get_width() // 2, HEIGHT // 2 + 15))

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()