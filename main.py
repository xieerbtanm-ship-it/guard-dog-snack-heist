#!/usr/bin/env python3
"""World's Worst Guard Dog: The Snack Heist.

Draws one original, wordless cartoon scene with nothing but the Python
standard library and writes it as a 1024x1024 PNG to /output/entry.png.
The PNG encoder (zlib + struct) and the tiny rasteriser below are written
from scratch for this entry; no image libraries are used.
"""

import math
import os
import struct
import zlib

W = H = 1024

# ---------------------------------------------------------------- palette
INK = (74, 44, 32)          # warm dark-brown outline
CREAM = (255, 243, 214)
WALL_TOP = (255, 233, 196)
WALL_BOT = (255, 205, 150)
MINT = (168, 216, 190)
MINT_D = (128, 186, 158)
FLOOR = (183, 115, 71)
FLOOR_D = (150, 88, 52)
WOOD = (222, 158, 96)
WOOD_D = (176, 112, 62)
TEAL = (47, 128, 128)
TEAL_D = (34, 99, 103)
NAVY = (38, 54, 102)
NAVY_D = (26, 38, 76)
GOLD = (255, 196, 64)
RED = (214, 64, 64)
PINK = (255, 150, 165)
DOG = (232, 164, 92)
DOG_D = (196, 122, 62)
EAR = (146, 90, 52)
GREY = (128, 136, 148)
GREY_D = (88, 96, 110)
GREY_L = (205, 212, 220)
TAN = (216, 178, 120)
COOKIE = (214, 150, 84)
CHOCO = (92, 54, 34)
GLASS = (196, 230, 238)
WHITE = (255, 255, 255)
BLACK = (40, 34, 36)


# ---------------------------------------------------------------- raster
class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)

    def blend(self, x, y, color, alpha=1.0):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            if alpha >= 1.0:
                self.px[i:i + 3] = bytes(color)
            else:
                for k in range(3):
                    self.px[i + k] = int(self.px[i + k] * (1 - alpha)
                                         + color[k] * alpha)

    def fill_rect(self, x0, y0, x1, y1, color, alpha=1.0):
        x0, y0 = max(0, int(x0)), max(0, int(y0))
        x1, y1 = min(self.w, int(x1)), min(self.h, int(y1))
        if alpha >= 1.0:
            row = bytes(color) * (x1 - x0)
            for y in range(y0, y1):
                i = (y * self.w + x0) * 3
                self.px[i:i + len(row)] = row
        else:
            for y in range(y0, y1):
                for x in range(x0, x1):
                    self.blend(x, y, color, alpha)

    def gradient(self, top, bottom):
        for y in range(self.h):
            t = y / (self.h - 1)
            c = tuple(int(top[k] + (bottom[k] - top[k]) * t)
                      for k in range(3))
            row = bytes(c) * self.w
            self.px[y * self.w * 3:(y + 1) * self.w * 3] = row

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0, alpha=1.0,
                outline=None, ow=7):
        if outline is not None:
            self.ellipse(cx, cy, rx + ow, ry + ow, outline, rot, alpha)
        ca, sa = math.cos(rot), math.sin(rot)
        reach = int(math.hypot(rx, ry)) + 2
        for y in range(int(cy - reach), int(cy + reach) + 1):
            for x in range(int(cx - reach), int(cx + reach) + 1):
                dx, dy = x - cx, y - cy
                u = (dx * ca + dy * sa) / rx
                v = (-dx * sa + dy * ca) / ry
                if u * u + v * v <= 1.0:
                    self.blend(x, y, color, alpha)

    def circle(self, cx, cy, r, color, alpha=1.0, outline=None, ow=7):
        self.ellipse(cx, cy, r, r, color, 0.0, alpha, outline, ow)

    def polygon(self, pts, color, alpha=1.0, outline=None, ow=7):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            for x in range(int(min(xs)), int(max(xs)) + 1):
                inside = False
                j = len(pts) - 1
                for i in range(len(pts)):
                    xi, yi = pts[i]
                    xj, yj = pts[j]
                    if (yi > y) != (yj > y) and \
                            x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                        inside = not inside
                    j = i
                if inside:
                    self.blend(x, y, color, alpha)
        if outline is not None:
            for i in range(len(pts)):
                self.line(pts[i], pts[(i + 1) % len(pts)], ow, outline)

    def line(self, a, b, width, color, alpha=1.0, outline=None, ow=6):
        if outline is not None:
            self.line(a, b, width + 2 * ow, outline, alpha)
        (x0, y0), (x1, y1) = a, b
        r = width / 2.0
        dx, dy = x1 - x0, y1 - y0
        length2 = dx * dx + dy * dy or 1.0
        for y in range(int(min(y0, y1) - r - 1), int(max(y0, y1) + r + 2)):
            for x in range(int(min(x0, x1) - r - 1),
                           int(max(x0, x1) + r + 2)):
                t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy)
                                 / length2))
                px, py = x0 + t * dx, y0 + t * dy
                if (x - px) ** 2 + (y - py) ** 2 <= r * r:
                    self.blend(x, y, color, alpha)

    def polyline(self, pts, width, color, alpha=1.0, outline=None, ow=6):
        for i in range(len(pts) - 1):
            self.line(pts[i], pts[i + 1], width, color, alpha, outline, ow)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=1.0):
        steps = max(12, int(abs(a1 - a0) * 40))
        pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
                cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
               for i in range(steps + 1)]
        self.polyline(pts, width, color, alpha)

    def rounded_rect(self, x0, y0, x1, y1, r, color, alpha=1.0,
                     outline=None, ow=7):
        if outline is not None:
            self.rounded_rect(x0 - ow, y0 - ow, x1 + ow, y1 + ow, r + ow,
                              outline, alpha)
        for y in range(int(y0), int(y1) + 1):
            for x in range(int(x0), int(x1) + 1):
                qx = max(x0 + r, min(x, x1 - r))
                qy = max(y0 + r, min(y, y1 - r))
                if (x - qx) ** 2 + (y - qy) ** 2 <= r * r:
                    self.blend(x, y, color, alpha)

    def star(self, cx, cy, r, color, rot=-math.pi / 2, outline=None, ow=5):
        pts = []
        for i in range(10):
            rad = r if i % 2 == 0 else r * 0.45
            a = rot + i * math.pi / 5
            pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
        self.polygon(pts, color, outline=outline, ow=ow)

    def heart(self, cx, cy, s, color, alpha=1.0):
        self.circle(cx - s * 0.42, cy - s * 0.25, s * 0.5, color, alpha)
        self.circle(cx + s * 0.42, cy - s * 0.25, s * 0.5, color, alpha)
        self.polygon([(cx - s * 0.88, cy - s * 0.05),
                      (cx + s * 0.88, cy - s * 0.05),
                      (cx, cy + s)], color, alpha)


def cookie(c, cx, cy, r, rot=0.0):
    c.circle(cx, cy, r, COOKIE, outline=INK, ow=5)
    chips = [(-0.4, -0.3), (0.25, -0.45), (0.45, 0.2), (-0.15, 0.35),
             (0.05, 0.0), (-0.5, 0.25)]
    ca, sa = math.cos(rot), math.sin(rot)
    for ux, uy in chips:
        c.circle(cx + r * (ux * ca - uy * sa), cy + r * (ux * sa + uy * ca),
                 max(4, r * 0.14), CHOCO)


def jar(c, x0, y0, x1, y1, lid, treats):
    """Glass snack jar; treats is a list of (ux, uy, r, colour) in jar space."""
    c.rounded_rect(x0, y0, x1, y1, 26, GLASS, alpha=0.85,
                   outline=INK, ow=6)
    for ux, uy, r, col in treats:
        c.circle(x0 + ux * (x1 - x0), y0 + uy * (y1 - y0), r, col,
                 outline=INK, ow=4)
    c.rounded_rect(x0 - 8, y0 - 26, x1 + 8, y0 + 8, 14, lid,
                   outline=INK, ow=6)
    c.line((x0 + 18, y0 + 26), (x0 + 18, y1 - 30), 10, WHITE, alpha=0.55)


def sparkle(c, cx, cy, s, color=GOLD):
    c.polygon([(cx, cy - s), (cx + s * 0.28, cy - s * 0.28),
               (cx + s, cy), (cx + s * 0.28, cy + s * 0.28),
               (cx, cy + s), (cx - s * 0.28, cy + s * 0.28),
               (cx - s, cy), (cx - s * 0.28, cy - s * 0.28)], color)


# ---------------------------------------------------------------- scene
def draw():
    c = Canvas(W, H)
    c.gradient(WALL_TOP, WALL_BOT)

    # mint tile backsplash behind the counter
    c.fill_rect(500, 300, 1024, 560, MINT)
    for x in range(500, 1025, 65):
        c.line((x, 300), (x, 560), 4, MINT_D)
    for y in range(300, 561, 65):
        c.line((500, y), (1024, y), 4, MINT_D)

    # night window, top left
    c.rounded_rect(48, 48, 302, 308, 18, WOOD_D, outline=INK, ow=7)
    c.fill_rect(70, 70, 280, 286, (34, 48, 96))
    c.circle(222, 128, 40, (255, 232, 150))
    c.circle(244, 114, 36, (34, 48, 96))          # crescent bite
    for sx, sy, sr in [(105, 105, 6), (150, 165, 5), (100, 225, 6),
                       (205, 235, 5), (255, 200, 5), (135, 262, 4)]:
        sparkle(c, sx, sy, sr * 2.2, (255, 240, 190))
    c.line((175, 70), (175, 286), 12, WOOD_D)
    c.line((70, 178), (280, 178), 12, WOOD_D)
    c.polygon([(48, 48), (112, 48), (92, 308), (48, 308)], RED,
              outline=INK, ow=6)
    c.polygon([(302, 48), (248, 48), (264, 308), (302, 308)], RED,
              outline=INK, ow=6)
    c.rounded_rect(36, 300, 314, 330, 10, WOOD, outline=INK, ow=6)

    # wall clock (hands only, no numerals)
    c.circle(432, 128, 62, CREAM, outline=INK, ow=8)
    for i in range(12):
        a = i * math.pi / 6
        c.circle(432 + 48 * math.cos(a), 128 + 48 * math.sin(a), 4, INK)
    c.line((432, 128), (432, 88), 9, INK)
    c.line((432, 128), (464, 144), 9, INK)
    c.circle(432, 128, 8, RED)

    # hanging lamp with a warm glow
    c.circle(640, 190, 150, (255, 224, 140), alpha=0.35)
    c.line((640, 0), (640, 96), 8, INK)
    c.polygon([(572, 168), (708, 168), (668, 92), (612, 92)], TEAL,
               outline=INK, ow=7)
    c.circle(640, 176, 26, (255, 236, 160), outline=INK, ow=5)

    # shelf of jars, top right
    jar(c, 796, 92, 862, 196, RED,
        [(0.35, 0.45, 15, COOKIE), (0.65, 0.62, 15, COOKIE),
         (0.4, 0.78, 15, COOKIE)])
    jar(c, 886, 108, 946, 196, TEAL,
        [(0.35, 0.5, 11, RED), (0.65, 0.45, 11, GOLD),
         (0.5, 0.72, 11, (120, 200, 120)), (0.3, 0.82, 11, PINK)])
    c.rounded_rect(770, 196, 992, 222, 10, WOOD, outline=INK, ow=6)

    # floor
    c.fill_rect(0, 838, 1024, 1024, FLOOR)
    for y in (884, 932, 980):
        c.line((0, y), (1024, y), 5, FLOOR_D)
    for x, y in [(150, 838), (420, 884), (700, 838), (250, 932),
                 (580, 932), (880, 884), (120, 980), (760, 980)]:
        c.line((x, y), (x, y + 46), 5, FLOOR_D)
    c.fill_rect(0, 812, 1024, 840, CREAM)
    c.line((0, 812), (1024, 812), 5, INK)
    c.ellipse(330, 952, 300, 56, (196, 92, 84))          # rug
    c.ellipse(330, 952, 252, 42, (222, 130, 104))
    c.ellipse(330, 952, 196, 30, (238, 172, 128))

    # soft shadows
    c.ellipse(320, 938, 240, 34, (90, 50, 30), alpha=0.30)
    c.ellipse(760, 902, 270, 30, (90, 50, 30), alpha=0.25)

    # ---- kitchen counter (right) -------------------------------------
    c.fill_rect(548, 592, 1024, 884, TEAL)
    for x0 in (566, 716, 866):
        c.rounded_rect(x0, 622, x0 + 132, 852, 14, TEAL_D,
                       outline=INK, ow=6)
        c.circle(x0 + 112, 740, 10, GOLD, outline=INK, ow=4)
    c.rounded_rect(512, 540, 1030, 598, 24, WOOD, outline=INK, ow=7)
    c.line((530, 566), (1010, 566), 5, WOOD_D)

    # snacks waiting on the counter
    jar(c, 548, 428, 632, 544, GOLD,
        [(0.35, 0.4, 17, (240, 170, 90)), (0.65, 0.55, 17, (240, 170, 90)),
         (0.4, 0.75, 17, (240, 170, 90))])
    # purple chip bag (plain shapes, no lettering)
    c.polygon([(946, 544), (952, 420), (1016, 408), (1022, 544)],
              (146, 96, 196), outline=INK, ow=6)
    c.line((952, 438), (1016, 426), 12, (116, 70, 160))
    c.circle(986, 486, 26, GOLD, outline=INK, ow=5)
    cookie(c, 986, 486, 17)
    # cheese wedge
    c.polygon([(648, 544), (724, 544), (724, 492)], GOLD,
              outline=INK, ow=6)
    for hx, hy, hr in [(700, 528, 9), (676, 536, 7), (712, 508, 6)]:
        c.circle(hx, hy, hr, (232, 168, 40))

    # ---- ladder the dog is helpfully holding --------------------------
    def rail(t, side):
        # t: 0 at floor, 1 at counter top
        x = (452 + 176 * t) if side == 0 else (562 + 160 * t)
        return (x, 950 - 408 * t)
    for i in range(1, 6):
        t = i / 6.0
        c.line(rail(t, 0), rail(t, 1), 36, (240, 190, 120), outline=INK, ow=6)
    for side in (0, 1):
        c.line(rail(0, side), rail(1, side), 34, WOOD_D,
               outline=INK, ow=7)

    # ---- the world's worst guard dog ---------------------------------
    # wagging tail
    c.polyline([(170, 740), (66, 700), (34, 580), (62, 468)], 58, DOG,
               outline=INK, ow=7)
    c.circle(64, 458, 42, CREAM, outline=INK, ow=7)
    for a in (-0.5, 0.0, 0.5):                            # wag motion lines
        c.arc(120, 540, 108, 108, math.pi + a - 0.35, math.pi + a + 0.35,
              9, INK, alpha=0.55)

    # hind legs and big feet
    c.line((238, 800), (206, 902), 92, DOG, outline=INK, ow=7)
    c.line((392, 800), (424, 902), 92, DOG, outline=INK, ow=7)
    for fx in (196, 436):
        c.ellipse(fx, 924, 82, 40, DOG, outline=INK, ow=7)
        for tx in (-38, 0, 38):
            c.line((fx + tx, 900), (fx + tx, 928), 7, INK)

    # body and belly
    c.ellipse(302, 656, 172, 218, DOG, rot=0.10, outline=INK, ow=8)
    c.ellipse(330, 700, 108, 152, CREAM, rot=0.10)
    c.circle(252, 742, 34, DOG_D, alpha=0.55)             # a spot

    # arms reaching out to steady the ladder
    c.line((404, 592), (584, 632), 84, DOG, outline=INK, ow=7)
    c.line((392, 700), (524, 786), 84, DOG, outline=INK, ow=7)
    for px, py in [(592, 632), (530, 790)]:               # gripping paws
        c.circle(px, py, 48, DOG, outline=INK, ow=7)
        for tx in (-24, 0, 24):
            c.line((px + tx, py - 30), (px + tx, py + 6), 7, INK)

    # head
    c.ellipse(168, 386, 56, 122, EAR, rot=0.32, outline=INK, ow=7)
    c.ellipse(452, 372, 52, 112, EAR, rot=-0.30, outline=INK, ow=7)
    c.circle(308, 368, 158, DOG, outline=INK, ow=8)
    c.circle(212, 300, 40, DOG_D, alpha=0.5)              # eye patch spot
    # proud, adoring eyes gazing up at the thief
    for ex, ey in [(252, 338), (376, 330)]:
        c.ellipse(ex, ey, 34, 40, WHITE, outline=INK, ow=6)
        c.circle(ex + 13, ey - 14, 16, BLACK)
        c.circle(ex + 18, ey - 20, 6, WHITE)
    c.arc(252, 306, 40, 26, math.pi * 1.08, math.pi * 1.72, 11, INK)
    c.arc(376, 298, 40, 26, math.pi * 1.15, math.pi * 1.85, 11, INK)
    c.ellipse(196, 432, 34, 20, PINK, alpha=0.65)         # blush
    # muzzle, nose, grin, lolling tongue
    c.ellipse(368, 444, 108, 78, CREAM, outline=INK, ow=7)
    c.ellipse(438, 418, 40, 30, BLACK, rot=-0.2)
    c.ellipse(426, 406, 13, 8, WHITE, alpha=0.8)
    c.arc(372, 448, 66, 46, math.pi * 0.08, math.pi * 0.78, 10, INK)

    # guard cap with a gold star badge (no lettering)
    cap = [(308 + 150 * math.cos(a), 262 + 96 * math.sin(a))
           for a in [math.pi + i * math.pi / 24 for i in range(25)]]
    c.polygon(cap + [(458, 262), (158, 262)], NAVY, outline=INK, ow=7)
    c.ellipse(392, 272, 138, 30, NAVY_D, rot=0.06, outline=INK, ow=7)
    c.line((196, 240), (420, 240), 10, GOLD)
    c.star(308, 206, 34, GOLD, outline=INK, ow=5)
    c.circle(308, 162, 13, GOLD, outline=INK, ow=5)

    # collar and tag
    c.arc(308, 478, 128, 74, math.pi * 0.12, math.pi * 0.88, 34, RED)
    c.circle(372, 562, 26, GOLD, outline=INK, ow=6)
    c.star(372, 562, 15, (255, 226, 130))
    c.line((330, 556), (306, 596), 7, INK)                # whistle cord
    c.rounded_rect(282, 592, 330, 624, 12, GREY_L, outline=INK, ow=6)
    c.circle(318, 608, 9, GREY_D, outline=INK, ow=4)
    c.ellipse(402, 530, 34, 58, PINK, rot=0.22, outline=INK, ow=6)
    c.line((404, 478), (416, 556), 6, (222, 110, 130))

    c.heart(150, 300, 30, (240, 110, 130), alpha=0.9)
    c.heart(508, 250, 22, (240, 110, 130), alpha=0.85)

    # ---- the delighted raccoon thief ---------------------------------
    # big striped tail curling up behind
    tail = [(770, 536), (884, 548), (946, 486), (940, 392), (888, 336)]
    c.polyline(tail, 92, GREY, outline=INK, ow=7)
    for tx, ty, a in [(884, 540, 0.9), (944, 462, 0.2), (926, 380, -0.5)]:
        c.line((tx - 34 * math.cos(a), ty - 34 * math.sin(a)),
               (tx + 34 * math.cos(a), ty + 34 * math.sin(a)), 30, GREY_D)
    c.circle(884, 330, 46, GREY_D, outline=INK, ow=7)

    # body perched on the ladder top / counter edge
    c.ellipse(712, 466, 82, 100, GREY, rot=-0.12, outline=INK, ow=8)
    c.ellipse(726, 492, 52, 68, GREY_L, rot=-0.12)
    c.ellipse(664, 566, 44, 22, GREY_D, outline=INK, ow=6)   # feet
    c.ellipse(756, 566, 44, 22, GREY_D, outline=INK, ow=6)

    # bulging loot sack clutched to its chest, cookies poking out
    c.ellipse(622, 502, 84, 98, TAN, rot=0.18, outline=INK, ow=8)
    c.polygon([(586, 424), (650, 410), (636, 452), (596, 458)], TAN,
              outline=INK, ow=7)
    c.line((590, 446), (642, 438), 12, RED)
    cookie(c, 606, 408, 30, rot=0.4)
    cookie(c, 652, 396, 26, rot=-0.3)
    c.circle(622, 520, 30, COOKIE, alpha=0.45)            # bulge shading
    c.circle(588, 566, 24, COOKIE, alpha=0.4)
    c.line((676, 452), (640, 500), 44, GREY, outline=INK, ow=6)  # clutching arm
    c.circle(636, 506, 27, GREY_D, outline=INK, ow=6)

    # head with bandit mask and a thoroughly pleased grin
    c.polygon([(648, 318), (664, 252), (706, 300)], GREY,
              outline=INK, ow=7)
    c.polygon([(770, 306), (762, 240), (722, 292)], GREY,
              outline=INK, ow=7)
    c.polygon([(662, 306), (670, 272), (692, 300)], PINK)
    c.polygon([(758, 294), (754, 262), (734, 290)], PINK)
    c.circle(710, 352, 84, GREY, outline=INK, ow=8)
    c.ellipse(710, 346, 82, 40, BLACK, rot=-0.04)         # mask band
    for ex in (676, 744):                                 # sly happy eyes
        c.ellipse(ex, 346, 20, 22, WHITE)
        c.circle(ex + 6, 350, 10, BLACK)
        c.circle(ex + 9, 345, 4, WHITE)
        c.arc(ex, 330, 22, 14, math.pi * 1.1, math.pi * 1.9, 8, GREY_L)
    c.ellipse(716, 402, 52, 38, GREY_L, outline=INK, ow=6)
    c.ellipse(748, 388, 17, 13, BLACK, rot=-0.2)
    c.arc(714, 398, 34, 24, math.pi * 0.05, math.pi * 0.72, 8, INK)

    # arm deep in the big cookie jar on the counter
    jar(c, 822, 404, 944, 546, RED,
        [(0.32, 0.55, 24, COOKIE), (0.68, 0.62, 24, COOKIE),
         (0.45, 0.82, 24, COOKIE), (0.78, 0.36, 22, COOKIE)])
    c.ellipse(958, 528, 54, 18, RED, rot=-0.28, outline=INK, ow=6)  # lid ajar on counter
    c.line((778, 438), (862, 420), 46, GREY, outline=INK, ow=6)
    c.circle(868, 418, 27, GREY_D, outline=INK, ow=6)
    cookie(c, 884, 398, 26, rot=0.5)                      # the prize cookie

    # spilled cookies, crumbs and a falling cookie with motion arcs
    cookie(c, 772, 530, 24, rot=0.2)
    cookie(c, 560, 524, 20, rot=-0.5)
    for cx, cy in [(740, 548), (800, 552), (596, 550), (910, 552)]:
        c.circle(cx, cy, 6, CHOCO)
    cookie(c, 512, 428, 26, rot=0.9)
    for r in (44, 66):
        c.arc(512, 428, r, r, math.pi * 0.95, math.pi * 1.45, 8, INK,
              alpha=0.5)

    # sparkles of pure criminal joy
    for sx, sy, ss in [(586, 330, 26), (806, 250, 22), (540, 250, 18),
                       (948, 330, 20), (470, 470, 16)]:
        sparkle(c, sx, sy, ss)

    # a trail of dropped snacks leading away from the counter
    cookie(c, 884, 920, 30, rot=0.3)
    c.polygon([(640, 958), (712, 958), (712, 910)], GOLD, outline=INK, ow=6)
    c.circle(688, 940, 8, (232, 168, 40))
    c.circle(664, 950, 6, (232, 168, 40))

    # paw-print trail across the floor
    for px, py, a in [(120, 972, 0.4), (700, 962, -0.3), (800, 986, 0.2)]:
        c.ellipse(px, py, 20, 15, FLOOR_D, rot=a, alpha=0.8)
        for tx, ty in [(-22, -16), (0, -22), (22, -16)]:
            c.circle(px + tx, py + ty, 8, FLOOR_D, alpha=0.8)

    return c


# ---------------------------------------------------------------- PNG out
def write_png(canvas, path):
    raw = bytearray()
    stride = canvas.w * 3
    for y in range(canvas.h):
        raw.append(0)                                     # filter: none
        raw += canvas.px[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", canvas.w, canvas.h,
                                        8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    os.makedirs("/output", exist_ok=True)
    size = write_png(draw(), "/output/entry.png")
    print("wrote /output/entry.png  %dx%d  %d bytes" % (W, H, size))


if __name__ == "__main__":
    main()
