"""
PIXEL QUEST - a small top-down action RPG made with pygame.
No image files needed: everything is drawn with code.

Run:  python pixel_quest.py

Controls
  Move   : WASD or Arrow keys
  Attack : SPACE or J
  Restart: R (after you die)
  Quit   : ESC
"""
import math
import random
import sys

import pygame

# ----------------------------------------------------------------- settings
TILE = 32
MAP_W, MAP_H = 50, 40
SCREEN_W, SCREEN_H = 960, 640
FPS = 60

GRASS, TREE, WATER, FLOWER = 0, 1, 2, 3
SOLID = (TREE, WATER)


# ------------------------------------------------------------- world helpers
def generate_map():
    tiles = [[GRASS] * MAP_W for _ in range(MAP_H)]

    for y in range(MAP_H):
        for x in range(MAP_W):
            r = random.random()
            if r < 0.08:
                tiles[y][x] = TREE
            elif r < 0.14:
                tiles[y][x] = FLOWER

    # ponds
    for _ in range(9):
        cx, cy = random.randint(4, MAP_W - 5), random.randint(4, MAP_H - 5)
        rad = random.randint(2, 4)
        for y in range(cy - rad, cy + rad + 1):
            for x in range(cx - rad, cx + rad + 1):
                if 0 <= x < MAP_W and 0 <= y < MAP_H:
                    if (x - cx) ** 2 + (y - cy) ** 2 <= rad * rad:
                        tiles[y][x] = WATER

    # forest border
    for x in range(MAP_W):
        tiles[0][x] = tiles[MAP_H - 1][x] = TREE
    for y in range(MAP_H):
        tiles[y][0] = tiles[y][MAP_W - 1] = TREE

    # keep the spawn area clear
    cx, cy = MAP_W // 2, MAP_H // 2
    for y in range(cy - 4, cy + 5):
        for x in range(cx - 4, cx + 5):
            tiles[y][x] = GRASS
    return tiles


def render_world(tiles):
    """Draw the whole map once onto a big surface (fast to blit each frame)."""
    surf = pygame.Surface((MAP_W * TILE, MAP_H * TILE))
    for y in range(MAP_H):
        for x in range(MAP_W):
            px, py = x * TILE, y * TILE
            shade = random.randint(-7, 7)
            pygame.draw.rect(surf, (86 + shade, 160 + shade, 76 + shade),
                             (px, py, TILE, TILE))
            t = tiles[y][x]
            if t == WATER:
                pygame.draw.rect(surf, (52, 110, 190), (px, py, TILE, TILE))
                for i in range(2):
                    wy = py + 9 + i * 12
                    pygame.draw.line(surf, (120, 170, 235),
                                     (px + 5, wy), (px + 14, wy), 2)
                    pygame.draw.line(surf, (120, 170, 235),
                                     (px + 17, wy + 3), (px + 26, wy + 3), 2)
            elif t == TREE:
                pygame.draw.ellipse(surf, (60, 120, 55),
                                    (px + 4, py + 24, 24, 8))          # shadow
                pygame.draw.rect(surf, (110, 72, 40), (px + 13, py + 16, 7, 14))
                pygame.draw.circle(surf, (36, 110, 52), (px + 16, py + 12), 13)
                pygame.draw.circle(surf, (50, 140, 66), (px + 12, py + 9), 8)
                pygame.draw.circle(surf, (62, 160, 78), (px + 20, py + 8), 5)
            elif t == FLOWER:
                col = random.choice([(250, 220, 90), (240, 120, 160),
                                     (250, 250, 250), (170, 130, 240)])
                for _ in range(3):
                    fx, fy = px + random.randint(6, 26), py + random.randint(6, 26)
                    pygame.draw.circle(surf, col, (fx, fy), 3)
                    pygame.draw.circle(surf, (240, 200, 60), (fx, fy), 1)
    return surf


def rect_hits_solid(tiles, rect):
    x0, x1 = rect.left // TILE, rect.right // TILE
    y0, y1 = rect.top // TILE, rect.bottom // TILE
    for ty in range(y0, y1 + 1):
        for tx in range(x0, x1 + 1):
            if tx < 0 or ty < 0 or tx >= MAP_W or ty >= MAP_H:
                return True
            if tiles[ty][tx] in SOLID:
                return True
    return False


def normalize(dx, dy):
    d = math.hypot(dx, dy)
    return (dx / d, dy / d) if d else (0.0, 0.0)


# ----------------------------------------------------------------- entities
class Entity:
    def __init__(self, x, y, size):
        self.x, self.y, self.size = x, y, size
        self.kx = self.ky = 0.0  # knockback velocity

    def rect(self):
        s = self.size
        return pygame.Rect(self.x - s / 2, self.y - s / 2, s, s)

    def move(self, tiles, dx, dy):
        self.x += dx
        if rect_hits_solid(tiles, self.rect()):
            self.x -= dx
        self.y += dy
        if rect_hits_solid(tiles, self.rect()):
            self.y -= dy

    def apply_knockback(self, tiles):
        if abs(self.kx) > 0.2 or abs(self.ky) > 0.2:
            self.move(tiles, self.kx, self.ky)
            self.kx *= 0.82
            self.ky *= 0.82


class Player(Entity):
    def __init__(self, x, y):
        super().__init__(x, y, 22)
        self.max_hp = 100
        self.hp = 100
        self.damage = 12
        self.level = 1
        self.xp = 0
        self.speed = 3.0
        self.facing = (0.0, 1.0)
        self.attack_time = 0.0      # seconds left in current swing
        self.attack_cooldown = 0.0
        self.invuln = 0.0
        self.coins = 0

    def xp_needed(self):
        return 20 + self.level * 15

    def update(self, game, keys, dt):
        dx = (keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (keys[pygame.K_a] or keys[pygame.K_LEFT])
        dy = (keys[pygame.K_s] or keys[pygame.K_DOWN]) - (keys[pygame.K_w] or keys[pygame.K_UP])
        nx, ny = normalize(dx, dy)
        if nx or ny:
            self.facing = (nx, ny)
        self.move(game.tiles, nx * self.speed, ny * self.speed)
        self.apply_knockback(game.tiles)

        self.attack_time = max(0.0, self.attack_time - dt)
        self.attack_cooldown = max(0.0, self.attack_cooldown - dt)
        self.invuln = max(0.0, self.invuln - dt)

        if (keys[pygame.K_SPACE] or keys[pygame.K_j]) and self.attack_cooldown <= 0:
            self.attack(game)

    def attack(self, game):
        self.attack_time = 0.2
        self.attack_cooldown = 0.38
        hx = self.x + self.facing[0] * 30
        hy = self.y + self.facing[1] * 30
        for e in game.enemies:
            if math.hypot(e.x - hx, e.y - hy) < 34 + e.size / 2:
                e.hurt(game, self.damage, self)

    def hurt(self, game, amount, source):
        if self.invuln > 0:
            return
        self.hp -= amount
        self.invuln = 0.8
        game.shake = 8
        game.add_text(self.x, self.y - 20, f"-{amount}", (255, 90, 90))
        nx, ny = normalize(self.x - source.x, self.y - source.y)
        self.kx, self.ky = nx * 7, ny * 7
        game.burst(self.x, self.y, (230, 60, 60), 8)
        if self.hp <= 0:
            self.hp = 0
            game.state = "dead"

    def gain_xp(self, game, amount):
        self.xp += amount
        while self.xp >= self.xp_needed():
            self.xp -= self.xp_needed()
            self.level += 1
            self.max_hp += 15
            self.damage += 3
            self.hp = min(self.max_hp, self.hp + 40)
            game.add_text(self.x, self.y - 40, "LEVEL UP!", (255, 230, 90), big=True)
            game.burst(self.x, self.y, (255, 230, 90), 22)

    def draw(self, surf, cam):
        if self.invuln > 0 and int(self.invuln * 20) % 2 == 0:
            return
        sx, sy = int(self.x - cam[0]), int(self.y - cam[1])
        pygame.draw.ellipse(surf, (40, 90, 40), (sx - 12, sy + 6, 24, 10))      # shadow
        pygame.draw.rect(surf, (50, 90, 200), (sx - 9, sy - 4, 18, 16), border_radius=4)  # body
        pygame.draw.rect(surf, (220, 190, 60), (sx - 9, sy + 4, 18, 3))        # belt
        pygame.draw.circle(surf, (245, 205, 170), (sx, sy - 9), 8)             # head
        pygame.draw.circle(surf, (170, 175, 190), (sx, sy - 11), 8, 4)         # helmet rim
        pygame.draw.rect(surf, (170, 175, 190), (sx - 8, sy - 19, 16, 7), border_radius=4)
        ex, ey = self.facing[0] * 3, self.facing[1] * 2
        pygame.draw.circle(surf, (30, 30, 40), (int(sx - 3 + ex), int(sy - 8 + ey)), 1)
        pygame.draw.circle(surf, (30, 30, 40), (int(sx + 3 + ex), int(sy - 8 + ey)), 1)

        # sword swing
        if self.attack_time > 0:
            progress = 1 - self.attack_time / 0.2
            base = math.atan2(self.facing[1], self.facing[0])
            ang = base - 1.0 + progress * 2.0
            tip = (sx + math.cos(ang) * 38, sy + math.sin(ang) * 38)
            hilt = (sx + math.cos(ang) * 10, sy + math.sin(ang) * 10)
            pygame.draw.line(surf, (235, 240, 250), hilt, tip, 5)
            pygame.draw.line(surf, (150, 160, 180), hilt, tip, 1)
            pygame.draw.circle(surf, (210, 170, 60), (int(hilt[0]), int(hilt[1])), 4)


class Enemy(Entity):
    def __init__(self, x, y, kind, wave):
        size = 24 if kind == "slime" else 22
        super().__init__(x, y, size)
        self.kind = kind
        if kind == "slime":
            self.max_hp = 20 + wave * 4
            self.speed = 1.1
            self.dmg = 8
            self.xp = 8
        else:
            self.max_hp = 35 + wave * 5
            self.speed = 1.7
            self.dmg = 12
            self.xp = 15
        self.hp = self.max_hp
        self.wander = (0.0, 0.0)
        self.wander_timer = 0.0
        self.phase = random.random() * 6.28
        self.flash = 0.0

    def hurt(self, game, amount, source):
        self.hp -= amount
        self.flash = 0.12
        game.add_text(self.x, self.y - 18, str(amount), (255, 255, 255))
        nx, ny = normalize(self.x - source.x, self.y - source.y)
        self.kx, self.ky = nx * 6, ny * 6
        game.burst(self.x, self.y, (255, 255, 255), 5)
        if self.hp <= 0:
            self.die(game)

    def die(self, game):
        if self in game.enemies:
            game.enemies.remove(self)
        game.burst(self.x, self.y, (120, 220, 100) if self.kind == "slime" else (200, 80, 60), 14)
        game.player.gain_xp(game, self.xp)
        r = random.random()
        if r < 0.6:
            game.pickups.append(Pickup(self.x, self.y, "coin"))
        elif r < 0.85:
            game.pickups.append(Pickup(self.x, self.y, "potion"))

    def update(self, game, dt):
        p = game.player
        self.flash = max(0.0, self.flash - dt)
        dist = math.hypot(p.x - self.x, p.y - self.y)
        if dist < 240:
            dx, dy = normalize(p.x - self.x, p.y - self.y)
        else:
            self.wander_timer -= dt
            if self.wander_timer <= 0:
                self.wander_timer = random.uniform(0.8, 2.0)
                a = random.random() * 6.28
                self.wander = (math.cos(a) * 0.4, math.sin(a) * 0.4) if random.random() < 0.7 else (0, 0)
            dx, dy = self.wander
        self.move(game.tiles, dx * self.speed, dy * self.speed)
        self.apply_knockback(game.tiles)
        if self.rect().colliderect(p.rect()):
            p.hurt(game, self.dmg, self)

    def draw(self, surf, cam, t):
        sx, sy = int(self.x - cam[0]), int(self.y - cam[1])
        squish = math.sin(t * 6 + self.phase) * 2
        pygame.draw.ellipse(surf, (40, 90, 40), (sx - 12, sy + 6, 24, 9))
        flash = self.flash > 0
        if self.kind == "slime":
            col = (255, 255, 255) if flash else (90, 200, 90)
            w, h = 26 + squish, 20 - squish
            body = pygame.Rect(0, 0, w, h)
            body.midbottom = (sx, sy + 10)
            pygame.draw.ellipse(surf, col, body)
            pygame.draw.ellipse(surf, (150, 240, 150), (body.x + 5, body.y + 3, 8, 5))
            pygame.draw.circle(surf, (20, 40, 20), (sx - 5, body.centery), 3)
            pygame.draw.circle(surf, (20, 40, 20), (sx + 5, body.centery), 3)
        else:  # goblin
            col = (255, 255, 255) if flash else (70, 140, 60)
            pygame.draw.rect(surf, (120, 70, 40), (sx - 8, sy - 2, 16, 14), border_radius=3)
            pygame.draw.circle(surf, col, (sx, sy - 8), 9)
            pygame.draw.polygon(surf, col, [(sx - 8, sy - 10), (sx - 17, sy - 16), (sx - 7, sy - 5)])
            pygame.draw.polygon(surf, col, [(sx + 8, sy - 10), (sx + 17, sy - 16), (sx + 7, sy - 5)])
            pygame.draw.circle(surf, (255, 60, 40), (sx - 3, sy - 9), 2)
            pygame.draw.circle(surf, (255, 60, 40), (sx + 3, sy - 9), 2)
        if self.hp < self.max_hp:
            pygame.draw.rect(surf, (60, 20, 20), (sx - 14, sy - 26, 28, 4))
            pygame.draw.rect(surf, (220, 60, 60),
                             (sx - 14, sy - 26, 28 * self.hp / self.max_hp, 4))


class Pickup:
    def __init__(self, x, y, kind):
        self.x, self.y, self.kind = x, y, kind
        self.phase = random.random() * 6.28

    def rect(self):
        return pygame.Rect(self.x - 8, self.y - 8, 16, 16)

    def draw(self, surf, cam, t):
        sx = int(self.x - cam[0])
        sy = int(self.y - cam[1] + math.sin(t * 4 + self.phase) * 3)
        pygame.draw.ellipse(surf, (40, 90, 40), (sx - 7, sy + 8, 14, 5))
        if self.kind == "coin":
            pygame.draw.circle(surf, (240, 190, 40), (sx, sy), 7)
            pygame.draw.circle(surf, (255, 235, 120), (sx, sy), 7, 2)
            pygame.draw.line(surf, (200, 140, 20), (sx, sy - 3), (sx, sy + 3), 2)
        else:
            pygame.draw.rect(surf, (200, 200, 220), (sx - 2, sy - 9, 4, 5))
            pygame.draw.circle(surf, (220, 40, 70), (sx, sy + 1), 8)
            pygame.draw.circle(surf, (255, 150, 170), (sx - 3, sy - 2), 2)


# -------------------------------------------------------------------- game
class Game:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
        pygame.display.set_caption("Pixel Quest")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("arial", 18, bold=True)
        self.small = pygame.font.SysFont("arial", 14, bold=True)
        self.big = pygame.font.SysFont("arial", 64, bold=True)
        self.reset()

    def reset(self):
        self.tiles = generate_map()
        self.world = render_world(self.tiles)
        self.player = Player(MAP_W * TILE / 2, MAP_H * TILE / 2)
        self.enemies, self.pickups, self.texts, self.particles = [], [], [], []
        self.wave = 0
        self.kills_banner = 0.0
        self.shake = 0.0
        self.time = 0.0
        self.state = "play"
        self.cam = (0, 0)

    # ---- effects
    def add_text(self, x, y, text, color, big=False):
        self.texts.append({"x": x, "y": y, "t": 1.0, "text": text,
                           "color": color, "big": big})

    def burst(self, x, y, color, n):
        for _ in range(n):
            a = random.random() * 6.28
            s = random.uniform(1, 4)
            self.particles.append({"x": x, "y": y, "vx": math.cos(a) * s,
                                   "vy": math.sin(a) * s, "t": random.uniform(0.3, 0.6),
                                   "color": color})

    # ---- waves
    def spawn_wave(self):
        self.wave += 1
        self.kills_banner = 2.0
        count = 4 + self.wave * 2
        tries = 0
        while count > 0 and tries < 500:
            tries += 1
            tx, ty = random.randint(1, MAP_W - 2), random.randint(1, MAP_H - 2)
            if self.tiles[ty][tx] in SOLID:
                continue
            x, y = tx * TILE + TILE / 2, ty * TILE + TILE / 2
            if math.hypot(x - self.player.x, y - self.player.y) < 300:
                continue
            kind = "goblin" if self.wave >= 3 and random.random() < 0.35 else "slime"
            e = Enemy(x, y, kind, self.wave)
            if rect_hits_solid(self.tiles, e.rect()):
                continue
            self.enemies.append(e)
            count -= 1

    # ---- update / draw
    def update(self, keys):
        dt = 1 / FPS
        self.time += dt
        if self.state != "play":
            return
        self.player.update(self, keys, dt)
        for e in list(self.enemies):
            e.update(self, dt)
        if not self.enemies:
            self.spawn_wave()

        p = self.player
        for pk in list(self.pickups):
            if pk.rect().colliderect(p.rect()):
                self.pickups.remove(pk)
                if pk.kind == "coin":
                    p.coins += 1
                    self.add_text(p.x, p.y - 20, "+1 coin", (255, 220, 80))
                else:
                    heal = min(25, p.max_hp - p.hp)
                    p.hp += heal
                    self.add_text(p.x, p.y - 20, f"+{heal} HP", (120, 255, 140))

        for t in self.texts:
            t["t"] -= dt
            t["y"] -= 0.7
        self.texts = [t for t in self.texts if t["t"] > 0]
        for pt in self.particles:
            pt["x"] += pt["vx"]
            pt["y"] += pt["vy"]
            pt["vx"] *= 0.93
            pt["vy"] *= 0.93
            pt["t"] -= dt
        self.particles = [pt for pt in self.particles if pt["t"] > 0]
        self.shake = max(0.0, self.shake - 0.6)
        self.kills_banner = max(0.0, self.kills_banner - dt)

    def draw_bar(self, x, y, w, h, frac, fg, bg, label=None):
        pygame.draw.rect(self.screen, bg, (x, y, w, h), border_radius=5)
        pygame.draw.rect(self.screen, fg, (x, y, max(0, w * frac), h), border_radius=5)
        pygame.draw.rect(self.screen, (20, 20, 30), (x, y, w, h), 2, border_radius=5)
        if label:
            img = self.small.render(label, True, (255, 255, 255))
            self.screen.blit(img, (x + w / 2 - img.get_width() / 2,
                                   y + h / 2 - img.get_height() / 2))

    def draw_text(self, text, x, y, color=(255, 255, 255), font=None, center=False):
        font = font or self.font
        shadow = font.render(text, True, (0, 0, 0))
        img = font.render(text, True, color)
        if center:
            x -= img.get_width() / 2
        self.screen.blit(shadow, (x + 2, y + 2))
        self.screen.blit(img, (x, y))

    def draw(self):
        p = self.player
        cx = max(0, min(p.x - SCREEN_W / 2, MAP_W * TILE - SCREEN_W))
        cy = max(0, min(p.y - SCREEN_H / 2, MAP_H * TILE - SCREEN_H))
        ox = random.uniform(-self.shake, self.shake) if self.shake else 0
        oy = random.uniform(-self.shake, self.shake) if self.shake else 0
        cam = (cx + ox, cy + oy)

        self.screen.blit(self.world, (0, 0), pygame.Rect(cam[0], cam[1], SCREEN_W, SCREEN_H))

        for pk in self.pickups:
            pk.draw(self.screen, cam, self.time)

        # draw things back-to-front so lower objects overlap higher ones
        drawables = [(e.y, e) for e in self.enemies] + [(p.y, p)]
        for _, obj in sorted(drawables, key=lambda d: d[0]):
            if obj is p:
                p.draw(self.screen, cam)
            else:
                obj.draw(self.screen, cam, self.time)

        for pt in self.particles:
            pygame.draw.circle(self.screen, pt["color"],
                               (int(pt["x"] - cam[0]), int(pt["y"] - cam[1])), 3)
        for t in self.texts:
            font = self.big if t["big"] else self.font
            if t["big"]:
                font = pygame.font.SysFont("arial", 26, bold=True)
            self.draw_text(t["text"], t["x"] - cam[0], t["y"] - cam[1],
                           t["color"], font, center=True)

        # HUD
        panel = pygame.Surface((300, 108), pygame.SRCALPHA)
        panel.fill((10, 12, 25, 160))
        self.screen.blit(panel, (10, 10))
        self.draw_bar(20, 20, 280, 22, p.hp / p.max_hp, (210, 50, 60), (70, 20, 25),
                      f"HP {p.hp}/{p.max_hp}")
        self.draw_bar(20, 48, 280, 14, p.xp / p.xp_needed(), (80, 160, 255), (25, 40, 70),
                      f"XP {p.xp}/{p.xp_needed()}")
        self.draw_text(f"Level {p.level}", 20, 70, (255, 230, 120))
        self.draw_text(f"Wave {self.wave}", 120, 70, (200, 220, 255))
        self.draw_text(f"Coins {p.coins}", 215, 70, (255, 210, 60))
        self.draw_text(f"Enemies left: {len(self.enemies)}", 20, 92, (230, 230, 230), self.small)

        if self.kills_banner > 0:
            self.draw_text(f"WAVE {self.wave}", SCREEN_W / 2, 80, (255, 255, 255),
                           pygame.font.SysFont("arial", 44, bold=True), center=True)

        if self.state == "dead":
            veil = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            veil.fill((0, 0, 0, 170))
            self.screen.blit(veil, (0, 0))
            self.draw_text("YOU FELL", SCREEN_W / 2, 200, (230, 60, 60), self.big, center=True)
            self.draw_text(f"Reached wave {self.wave}  |  Level {p.level}  |  {p.coins} coins",
                           SCREEN_W / 2, 290, (255, 255, 255), center=True)
            self.draw_text("Press R to try again", SCREEN_W / 2, 330, (200, 200, 200), center=True)

    def run(self):
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        pygame.quit()
                        sys.exit()
                    if event.key == pygame.K_r and self.state == "dead":
                        self.reset()
            self.update(pygame.key.get_pressed())
            self.draw()
            pygame.display.flip()
            self.clock.tick(FPS)


if __name__ == "__main__":
    Game().run()