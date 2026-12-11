#!/usr/bin/env python3
"""The Fridge at 3 A.M. - a guilty cake, caught in the milk guard's torchlight.

Pure standard library. Draws one deterministic 1024x1024 PNG with a small
scanline rasteriser (spans, ellipses, polygons, thick lines) and a hand
written PNG encoder, so it runs in any bare Python sandbox.
"""
import math
import os
import struct
import zlib

W = H = 1024

# palette: cold night kitchen vs. the warm fridge glow
INK = (24, 22, 44)          # cartoon outline, deep indigo
NIGHT_TOP = (10, 14, 38)
NIGHT_BOT = (28, 32, 66)
FLOOR = (18, 20, 44)
FRIDGE_OUT = (74, 116, 138)
FRIDGE_EDGE = (52, 88, 110)
GLOW_TOP = (255, 246, 205)
GLOW_BOT = (255, 205, 130)
SHELF = (214, 232, 238)
SHELF_EDGE = (150, 184, 198)
CAKE = (255, 122, 162)
CAKE_DARK = (232, 84, 128)
FROST = (255, 240, 246)
CREAM = (255, 214, 120)
CHERRY = (214, 32, 64)
MILK = (248, 250, 255)
MILK_BLUE = (64, 140, 220)
CHEESE = (255, 196, 48)
CARROT = (245, 124, 32)
LEAF = (72, 180, 92)
PICKLE = (96, 176, 84)
EGG = (255, 252, 244)
YOLK = (255, 178, 36)
SODA = (220, 48, 72)
JAR = (170, 220, 205)
WHITE = (255, 255, 255)
BLUSH = (255, 150, 160)
SWEAT = (120, 210, 255)
BEAM = (255, 244, 170)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self, w=W, h=H):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)

    def span(self, y, x0, x1, color, alpha=1.0):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        base = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 1.0:
            self.px[base:base + n * 3] = bytes(color) * n
        else:
            ia = 1.0 - alpha
            r, g, b = color
            for i in range(base, base + n * 3, 3):
                self.px[i] = int(self.px[i] * ia + r * alpha)
                self.px[i + 1] = int(self.px[i + 1] * ia + g * alpha)
                self.px[i + 2] = int(self.px[i + 2] * ia + b * alpha)

    def rect(self, x0, y0, x1, y1, color, alpha=1.0):
        for y in range(int(y0), int(y1) + 1):
            self.span(y, x0, x1, color, alpha)

    def vgrad(self, x0, y0, x1, y1, top, bot):
        span_h = max(1, y1 - y0)
        for y in range(int(y0), int(y1) + 1):
            self.span(y, x0, x1, lerp(top, bot, (y - y0) / span_h))

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(y, cx - dx, cx + dx, color, alpha)

    def circle(self, cx, cy, r, color, alpha=1.0):
        self.ellipse(cx, cy, r, r, color, alpha)

    def outlined_ellipse(self, cx, cy, rx, ry, color, ow=7):
        self.ellipse(cx, cy, rx + ow, ry + ow, INK)
        self.ellipse(cx, cy, rx, ry, color)

    def rrect(self, x0, y0, x1, y1, r, color, alpha=1.0):
        r = min(r, (x1 - x0) // 2, (y1 - y0) // 2)
        self.rect(x0 + r, y0, x1 - r, y1, color, alpha)
        self.rect(x0, y0 + r, x1, y1 - r, color, alpha)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, color, alpha)

    def outlined_rrect(self, x0, y0, x1, y1, r, color, ow=7):
        self.rrect(x0 - ow, y0 - ow, x1 + ow, y1 + ow, r + ow, INK)
        self.rrect(x0, y0, x1, y1, r, color)

    def polygon(self, pts, color, alpha=1.0):
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(len(pts)):
                x_a, y_a = pts[i]
                x_b, y_b = pts[(i + 1) % len(pts)]
                if y_a == y_b:
                    continue
                if min(y_a, y_b) <= y < max(y_a, y_b):
                    nodes.append(x_a + (y - y_a) * (x_b - x_a) / (y_b - y_a))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, nodes[i], nodes[i + 1], color, alpha)

    def line(self, x0, y0, x1, y1, width, color, alpha=1.0):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(2, int(dist / max(2.0, width * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                        width / 2, color, alpha)

    def outlined_line(self, x0, y0, x1, y1, width, color):
        self.line(x0, y0, x1, y1, width + 11, INK)
        self.line(x0, y0, x1, y1, width, color)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color):
        steps = 40
        prev = None
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.line(prev[0], prev[1], p[0], p[1], width, color)
            prev = p


def save_png(canvas, path):
    raw = bytearray()
    stride = canvas.w * 3
    for y in range(canvas.h):
        raw.append(0)
        raw += canvas.px[y * stride:(y + 1) * stride]

    def chunk(kind, data):
        c = struct.pack(">I", len(data)) + kind + data
        return c + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", canvas.w, canvas.h,
                                         8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)

def eye(c, cx, cy, r, look_x=0, look_y=0, wide=False):
    """One cartoon eye; pupils offset toward whatever it is staring at."""
    c.outlined_ellipse(cx, cy, r * (1.25 if wide else 1.0), r * 1.3, WHITE, 5)
    c.circle(cx + look_x, cy + look_y, r * 0.48, INK)
    c.circle(cx + look_x - r * 0.16, cy + look_y - r * 0.18, r * 0.16, WHITE)


def brow(c, x0, y0, x1, y1):
    c.line(x0, y0, x1, y1, 9, INK)


def open_mouth(c, cx, cy, rx, ry):
    c.outlined_ellipse(cx, cy, rx, ry, (120, 30, 50), 5)
    c.ellipse(cx, cy + ry * 0.45, rx * 0.62, ry * 0.42, (235, 110, 130))


def sweat_drop(c, cx, cy, s=1.0):
    c.polygon([(cx, cy - 26 * s), (cx - 15 * s, cy + 8 * s),
               (cx + 15 * s, cy + 8 * s)], INK)
    c.polygon([(cx, cy - 19 * s), (cx - 10 * s, cy + 7 * s),
               (cx + 10 * s, cy + 7 * s)], SWEAT)
    c.circle(cx, cy + 9 * s, 12 * s, SWEAT)
    c.circle(cx - 4 * s, cy + 4 * s, 3.5 * s, WHITE)


def sparkle(c, cx, cy, s, color):
    c.polygon([(cx, cy - s), (cx + s * 0.28, cy - s * 0.28),
               (cx + s, cy), (cx + s * 0.28, cy + s * 0.28),
               (cx, cy + s), (cx - s * 0.28, cy + s * 0.28),
               (cx - s, cy), (cx - s * 0.28, cy - s * 0.28)], color)


def draw_room(c):
    c.vgrad(0, 0, W - 1, H - 1, NIGHT_TOP, NIGHT_BOT)
    # floor boards catching a spill of fridge light
    c.rect(0, 920, W - 1, H - 1, FLOOR)
    c.polygon([(250, 920), (780, 920), (920, 1024), (110, 1024)],
              (255, 214, 140), alpha=0.20)
    for x in range(60, W, 150):
        c.line(x, 928, x - 40, 1024, 5, (12, 14, 34))
    # sleepy stars / dust in the dark kitchen
    for x, y, s in ((70, 300, 9), (120, 470, 7), (60, 640, 8), (150, 760, 6),
                    (965, 120, 8), (940, 760, 7), (90, 90, 6)):
        sparkle(c, x, y, s, (150, 170, 230))
    # wall clock: both hands say it is exactly 3 a.m.
    c.outlined_ellipse(112, 150, 62, 62, (238, 240, 248), 8)
    for a in range(0, 360, 30):
        rad = math.radians(a)
        c.circle(112 + 48 * math.sin(rad), 150 - 48 * math.cos(rad), 4, INK)
    c.line(112, 150, 112, 108, 10, INK)          # minute hand up
    c.line(112, 150, 146, 150, 12, CHERRY)       # hour hand on three
    c.circle(112, 150, 8, INK)
    # crescent moon in a little window, top right
    c.outlined_rrect(880, 52, 982, 176, 14, (16, 22, 58), 7)
    c.line(931, 52, 931, 176, 6, INK)
    c.circle(948, 104, 30, (250, 226, 140))
    c.circle(962, 96, 26, (16, 22, 58))
    sparkle(c, 902, 82, 9, (250, 226, 140))


def draw_fridge_shell(c):
    # (no halo rings: they banded against the dark room)
    # body
    c.outlined_rrect(205, 62, 792, 946, 34, FRIDGE_OUT, 9)
    c.rrect(205, 62, 792, 118, 34, FRIDGE_EDGE)
    # glowing interior
    c.rrect(238, 96, 760, 912, 24, GLOW_TOP)
    # vertical warm gradient inside, clipped by re-drawing rounded corners
    for y in range(120, 912):
        c.span(y, 244, 754, lerp(GLOW_TOP, GLOW_BOT, (y - 96) / 816))
    c.rrect(238, 96, 760, 140, 24, GLOW_TOP)
    # bulb at the top of the cavity
    for r, a in ((120, 0.16), (84, 0.20), (52, 0.26)):
        c.ellipse(500, 128, r, r * 0.62, (255, 252, 220), alpha=a)
    c.rrect(488, 96, 512, 116, 5, INK)
    c.outlined_ellipse(500, 134, 24, 26, (255, 250, 205), 6)
    sparkle(c, 500, 134, 13, (255, 196, 64))
    # shelves: top witnesses, the cake's stage, bottom audience
    for y in (372, 726, 888):
        c.rrect(246, y, 752, y + 17, 8, SHELF_EDGE)
        c.rrect(246, y - 7, 752, y + 6, 7, SHELF)
    # open door swung toward the viewer on the right
    c.polygon([(792, 86), (962, 150), (962, 884), (792, 946)], INK)
    c.polygon([(798, 98), (948, 158), (948, 872), (798, 932)], FRIDGE_OUT)
    c.polygon([(816, 140), (930, 190), (930, 836), (816, 888)],
              (255, 232, 180))
    # door racks with bottles that are also awake
    for y in (330, 540, 748):
        c.polygon([(822, y), (926, y - 34), (926, y - 14), (822, y + 22)],
                  SHELF_EDGE)
    c.line(792, 240, 792, 330, 16, INK)   # hinge shadow / handle side
    c.rrect(766, 430, 784, 600, 9, FRIDGE_EDGE)

def draw_milk_guard(c):
    """Milk carton on the top shelf, standing guard with a torch."""
    x, base = 318, 365
    # carton body + folded gable top
    c.outlined_rrect(x - 52, base - 150, x + 52, base, 10, MILK, 7)
    c.polygon([(x - 59, base - 148), (x, base - 205), (x + 59, base - 148)],
              INK)
    c.polygon([(x - 50, base - 150), (x, base - 196), (x + 50, base - 150)],
              MILK_BLUE)
    c.rect(x - 52, base - 58, x + 52, base - 34, MILK_BLUE)
    c.circle(x, base - 46, 10, WHITE)
    # guard cap brim
    c.rrect(x - 58, base - 162, x + 58, base - 146, 8, INK)
    # stern face, eyes locked on the cake (down-right)
    eye(c, x - 24, base - 112, 13, look_x=6, look_y=6)
    eye(c, x + 24, base - 112, 13, look_x=6, look_y=6)
    brow(c, x - 40, base - 140, x - 10, base - 128)
    brow(c, x + 40, base - 140, x + 10, base - 128)
    c.line(x - 14, base - 72, x + 14, base - 72, 8, INK)
    # one arm on hip, the other holding the torch out
    c.outlined_line(x - 50, base - 92, x - 68, base - 52, 15, MILK)
    c.circle(x - 68, base - 48, 12, MILK)
    c.outlined_line(x + 50, base - 96, x + 82, base - 112, 15, MILK)
    # chunky torch aimed down at the cake
    c.polygon([(x + 74, base - 134), (x + 118, base - 116),
               (x + 108, base - 84), (x + 70, base - 100)], INK)
    c.polygon([(x + 80, base - 128), (x + 112, base - 114),
               (x + 104, base - 90), (x + 76, base - 102)], SODA)
    c.ellipse(x + 108, base - 102, 10, 15, (255, 250, 205))
    # little boots
    c.rrect(x - 46, base - 4, x - 8, base + 10, 6, INK)
    c.rrect(x + 8, base - 4, x + 46, base + 10, 6, INK)


def draw_beam(c):
    """Torchlight cone from the milk guard onto the guilty cake.
    Drawn over the cake at low alpha so the spotlight actually reads."""
    c.polygon([(428, 258), (668, 520), (352, 712)], (255, 186, 64),
              alpha=0.26)
    c.polygon([(428, 262), (600, 545), (410, 690)], (255, 214, 110),
              alpha=0.22)
    c.polygon([(428, 258), (640, 540), (380, 700)], (255, 226, 150),
              alpha=0.20)


def draw_cheese(c):
    """Cheese wedge gasping and pointing down at the cake."""
    x, base = 498, 365
    # upright triangular wedge, like a slice of cheese standing on its rind
    c.polygon([(x - 82, base), (x + 82, base), (x, base - 138)], INK)
    c.polygon([(x - 71, base - 7), (x + 71, base - 7),
               (x, base - 126)], CHEESE)
    for hx, hy, r in ((x - 42, base - 34, 13), (x + 46, base - 30, 11),
                      (x + 8, base - 104, 9)):
        c.circle(hx, hy, r, (232, 158, 28))
    eye(c, x - 22, base - 72, 12, look_x=-3, look_y=7, wide=True)
    eye(c, x + 22, base - 72, 12, look_x=-3, look_y=7, wide=True)
    brow(c, x - 38, base - 98, x - 10, base - 104)
    brow(c, x + 10, base - 104, x + 38, base - 98)
    open_mouth(c, x, base - 34, 13, 16)
    # (no arm: a diagonal one kept reading as a pencil against the wedge)


def draw_pickle_jar(c):
    """Pickles in a jar, pressed to the glass, scandalised."""
    x, base = 652, 365
    c.outlined_rrect(x - 56, base - 168, x + 56, base, 18, JAR, 7)
    c.rrect(x - 60, base - 190, x + 60, base - 162, 9, SODA)
    c.rrect(x - 60, base - 190, x + 60, base - 178, 9, (240, 110, 130))
    for px, py, tilt in ((x - 26, base - 78, -8), (x + 24, base - 84, 8),
                         (x - 2, base - 40, 0)):
        c.ellipse(px, py, 21, 62, PICKLE)
        c.ellipse(px - 6, py - 18, 6, 26, (150, 214, 130))
    eye(c, x - 26, base - 96, 10, look_x=-4, look_y=5, wide=True)
    eye(c, x + 24, base - 102, 10, look_x=-4, look_y=5, wide=True)
    open_mouth(c, x - 26, base - 62, 9, 12)
    open_mouth(c, x + 24, base - 68, 9, 12)
    # glass shine
    c.line(x - 38, base - 150, x - 38, base - 40, 10, WHITE, alpha=0.45)


def draw_eggs(c):
    """Two eggs in the door rack, one covering the other's eyes."""
    for cx, cy in ((850, 288), (898, 282)):
        c.outlined_ellipse(cx, cy, 22, 34, EGG, 6)
    eye(c, 843, 288, 7, look_x=-3, look_y=3, wide=True)
    eye(c, 859, 288, 7, look_x=-3, look_y=3, wide=True)
    open_mouth(c, 851, 308, 7, 9)
    eye(c, 891, 282, 7, look_x=-3, look_y=3, wide=True)
    eye(c, 907, 282, 7, look_x=-3, look_y=3, wide=True)
    open_mouth(c, 899, 302, 7, 9)


def draw_door_bottles(c):
    # ketchup + soda on the door racks, leaning in to watch
    c.outlined_rrect(848, 428, 896, 522, 14, SODA, 6)
    c.rrect(862, 402, 882, 432, 6, INK)
    eye(c, 862, 462, 9, look_x=-5, look_y=4, wide=True)
    eye(c, 884, 462, 9, look_x=-5, look_y=4, wide=True)
    open_mouth(c, 873, 490, 9, 11)
    c.outlined_rrect(846, 640, 894, 730, 12, MILK_BLUE, 6)
    c.rect(846, 676, 894, 700, WHITE)
    eye(c, 860, 662, 8, look_x=-4, look_y=3)
    eye(c, 880, 662, 8, look_x=-4, look_y=3)
    c.arc(870, 690, 12, 9, 15, 165, 6, INK)

def cherry(c, cx, cy):
    c.arc(cx + 8, cy - 26, 16, 20, 200, 330, 6, (90, 60, 40))
    c.outlined_ellipse(cx, cy, 24, 22, CHERRY, 6)
    c.circle(cx - 8, cy - 8, 6, (255, 170, 180))


def draw_cake(c):
    """The culprit: a big pink cake with a slice missing, frosting round
    its mouth, whistling and looking anywhere but at the torch."""
    cx, top, bot = 454, 472, 706
    # plate
    c.outlined_ellipse(cx, 720, 212, 30, (240, 246, 250), 7)
    c.ellipse(cx, 714, 182, 22, (205, 226, 236))
    # shrugging arm (left) drawn behind the body
    c.outlined_line(322, 600, 258, 552, 20, CAKE)
    c.circle(252, 546, 17, FROST)
    c.line(252, 546, 232, 522, 9, INK)
    c.line(252, 546, 252, 518, 9, INK)
    c.line(252, 546, 272, 524, 9, INK)
    # body: sponge layers with cream bands
    c.outlined_rrect(312, top, 596, bot, 26, CAKE, 8)
    c.rect(320, 566, 588, 592, CREAM)
    c.rect(320, 646, 588, 668, CREAM)
    c.rrect(312, top, 596, top + 58, 26, FROST)
    for dx in range(336, 588, 46):            # frosting drips
        c.circle(dx, top + 56, 17, FROST)
        c.ellipse(dx, top + 74, 12, 20, FROST)
    # pale cut face down the right side, where the slice used to be
    c.rect(566, top + 8, 590, bot - 8, (255, 230, 185))
    c.rect(566, 566, 590, 592, CREAM)
    c.rect(566, 646, 590, 668, CREAM)
    c.line(566, top + 10, 566, bot - 10, 6, INK)
    # cherries on top, plus one bare stem where a cherry used to be
    cherry(c, 372, 458)
    cherry(c, 462, 448)
    c.arc(548, 452, 16, 22, 200, 335, 6, (90, 60, 40))
    c.circle(534, 468, 7, FROST)
    # guilty face: eyes slid away from the torch, brows up
    eye(c, 398, 596, 26, look_x=-13, look_y=-8, wide=True)
    eye(c, 478, 596, 26, look_x=-13, look_y=-8, wide=True)
    brow(c, 366, 548, 424, 536)
    brow(c, 450, 536, 508, 548)
    c.ellipse(348, 648, 26, 15, BLUSH, alpha=0.8)
    c.ellipse(530, 648, 24, 15, BLUSH, alpha=0.8)
    # frosting smeared all round the whistling mouth - the evidence
    for dx, dy, r in ((-34, -6, 17), (34, -8, 16), (-20, 18, 15),
                      (22, 18, 16), (0, -24, 14), (-42, 12, 12),
                      (44, 10, 12)):
        c.circle(444 + dx, 654 + dy, r, FROST)
    c.outlined_ellipse(444, 654, 13, 16, (140, 40, 70), 5)
    # innocent whistle notes
    for nx, ny, s in ((520, 522, 0.85), (562, 486, 0.6)):
        c.ellipse(nx, ny, 13 * s, 10 * s, INK)
        c.line(nx + 12 * s, ny, nx + 12 * s, ny - 44 * s, 7 * s, INK)
        c.polygon([(nx + 12 * s, ny - 44 * s), (nx + 34 * s, ny - 34 * s),
                   (nx + 12 * s, ny - 22 * s)], INK)
    # sweat flying off
    sweat_drop(c, 330, 512, 1.1)
    sweat_drop(c, 292, 578, 0.85)
    sweat_drop(c, 614, 470, 0.9)
    # fork poking out from behind the slice - somebody forgot to hide it
    c.line(716, 646, 748, 586, 10, (130, 150, 172))
    for fx in (-13, 0, 13):
        c.line(748 + fx * 0.4, 586, 756 + fx, 552, 7, (130, 150, 172))
    # the stolen slice, pulled away from the cake onto its own plate,
    # its layers lining up with the cake it came from
    c.outlined_ellipse(688, 726, 78, 18, (240, 246, 250), 6)
    # a chunky rectangular slice: same pink, same cream bands, same frosting
    c.outlined_rrect(646, 594, 732, 712, 12, CAKE, 7)
    c.rect(652, 646, 726, 668, CREAM)
    c.rrect(646, 594, 732, 632, 12, FROST)
    for dx in (664, 694, 720):
        c.ellipse(dx, 640, 10, 15, FROST)
    c.rect(646, 594, 664, 712, (255, 230, 185))   # pale cut face
    c.line(664, 600, 664, 706, 5, INK)
    cherry(c, 700, 580)
    # crumb trail from slice to cake
    for px, py, r in ((560, 730, 7), (596, 738, 6), (528, 740, 5),
                      (486, 732, 6), (640, 742, 5)):
        c.circle(px, py, r, (214, 150, 90))


def draw_bottom_audience(c):
    """Bottom shelf: carrots and a leftover box who saw everything."""
    base = 881
    # carrot bunch leaning together, whispering
    for dx, tilt, h in ((-54, -12, 112), (0, 0, 136), (54, 12, 106)):
        x = 372 + dx
        for lx in (-14, 0, 14):
            c.line(x, base - h, x + lx + tilt, base - h - 40, 10, LEAF)
        c.polygon([(x - 27, base - h), (x + 27, base - h),
                   (x + tilt, base)], INK)
        c.polygon([(x - 20, base - h + 6), (x + 20, base - h + 6),
                   (x + tilt, base - 8)], CARROT)
        c.line(x - 14, base - h + 44, x + 12, base - h + 44, 6,
               (198, 88, 20))
    eye(c, 360, base - 96, 10, look_x=5, look_y=-5, wide=True)
    eye(c, 388, base - 96, 10, look_x=5, look_y=-5, wide=True)
    open_mouth(c, 374, base - 66, 10, 13)
    # leftover takeaway box, noodles escaping, pointing up
    x = 580
    c.polygon([(x - 74, base - 118), (x + 74, base - 118),
               (x + 56, base), (x - 56, base)], INK)
    c.polygon([(x - 65, base - 110), (x + 65, base - 110),
               (x + 49, base - 7), (x - 49, base - 7)], (250, 246, 238))
    c.rect(x - 62, base - 76, x + 62, base - 52, SODA)
    for nx in range(-48, 56, 24):            # noodle strands over the rim
        c.arc(x + nx, base - 118, 13, 22, 180, 360, 8, (250, 204, 110))
    eye(c, x - 24, base - 92, 11, look_x=0, look_y=-6, wide=True)
    eye(c, x + 24, base - 92, 11, look_x=0, look_y=-6, wide=True)
    open_mouth(c, x, base - 28, 12, 14)
    c.outlined_line(x + 56, base - 64, x + 88, base - 116, 15,
                    (250, 246, 238))
    c.line(x + 88, base - 116, x + 84, base - 142, 9, INK)
    # soda can doubled over laughing
    x = 712
    c.outlined_rrect(x - 34, base - 104, x + 34, base, 12, MILK_BLUE, 6)
    c.rect(x - 34, base - 62, x + 34, base - 36, WHITE)
    c.ellipse(x, base - 104, 30, 9, (200, 214, 226))
    c.arc(x - 16, base - 82, 11, 9, 180, 360, 7, INK)   # squeezed-shut eyes
    c.arc(x + 16, base - 82, 11, 9, 180, 360, 7, INK)
    open_mouth(c, x, base - 24, 15, 13)
    c.ellipse(x - 24, base - 48, 10, 7, BLUSH, alpha=0.8)
    c.ellipse(x + 24, base - 48, 10, 7, BLUSH, alpha=0.8)

def render():
    c = Canvas()
    draw_room(c)
    draw_fridge_shell(c)
    draw_milk_guard(c)       # beam first, witnesses, then the culprit
    draw_cheese(c)
    draw_pickle_jar(c)
    draw_cake(c)
    draw_beam(c)
    draw_bottom_audience(c)
    draw_eggs(c)
    draw_door_bottles(c)
    # a few sparkles in the glow for night-life magic
    for x, y, s in ((282, 430, 10), (728, 420, 9), (300, 800, 8),
                    (452, 150, 8), (556, 162, 7)):
        sparkle(c, x, y, s, (255, 240, 190))
    return c


def main():
    canvas = render()
    try:
        os.makedirs("/output", exist_ok=True)
        path = "/output/entry.png"
        size = save_png(canvas, path)
    except OSError:
        os.makedirs("output", exist_ok=True)
        path = os.path.join("output", "entry.png")
        size = save_png(canvas, path)
    print(f"wrote {path} ({canvas.w}x{canvas.h}, {size} bytes)")


if __name__ == "__main__":
    main()




