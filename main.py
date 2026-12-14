#!/usr/bin/env python3
"""One 1024x1024 PNG: a flour-dusted kitchen robot proudly hoisting
a hilariously lopsided sourdough loaf.

Pure standard library, deterministic, no network. Flat shapes are drawn
at 2x supersampling and box-downsampled for anti-aliasing.
"""
import math
import os
import struct
import zlib
from pathlib import Path

SS = 2
W = H = 1024
SW = W * SS

INK = (74, 48, 38)
WALL_T = (250, 231, 199)
WALL_B = (238, 196, 152)
TILE = (240, 214, 182)
FLOOR = (183, 116, 76)
FLOOR_D = (158, 94, 58)
WINDOW = (255, 244, 205)
WOOD = (166, 106, 62)
WOOD_D = (128, 76, 42)
WOOD_L = (196, 138, 84)
METAL = (126, 178, 172)
METAL_D = (84, 134, 132)
METAL_L = (172, 214, 204)
FACE = (250, 238, 216)
FACE_SH = (238, 214, 182)
APRON = (233, 221, 199)
APRON_SH = (205, 188, 158)
RED = (201, 84, 70)
RED_D = (164, 60, 54)
GLOW = (255, 196, 84)
GLOW_C = (255, 236, 170)
CHEEK = (244, 150, 132)
CRUST = (214, 138, 64)
CRUST_D = (168, 96, 42)
CRUST_L = (240, 180, 98)
CRUMB = (252, 226, 172)
FLOUR = (252, 246, 232)
FLOUR_SH = (236, 226, 204)
SACK = (216, 188, 146)
SACK_D = (186, 154, 108)
COPPER = (196, 116, 72)
COPPER_D = (152, 82, 50)
SHADOW = (140, 92, 62)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self):
        self.px = bytearray(SW * SW * 3)

    def span(self, x0, x1, y, color, alpha=255):
        if y < 0 or y >= SW:
            return
        x0 = max(0, int(x0)); x1 = min(SW - 1, int(x1))
        if x1 < x0:
            return
        base = (y * SW + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.px[base:base + n * 3] = bytes(color) * n
        else:
            a = alpha / 255.0
            for i in range(base, base + n * 3, 3):
                self.px[i] = int(self.px[i] * (1 - a) + color[0] * a)
                self.px[i + 1] = int(self.px[i + 1] * (1 - a) + color[1] * a)
                self.px[i + 2] = int(self.px[i + 2] * (1 - a) + color[2] * a)

    def rect(self, x0, y0, x1, y1, color, alpha=255):
        for y in range(int(y0 * SS), int((y1 + 1) * SS)):
            self.span(x0 * SS, x1 * SS, y, color, alpha)

    def rrect(self, x0, y0, x1, y1, r, color, alpha=255):
        for yy in range(int(y0), int(y1) + 1):
            dy = 0
            if yy < y0 + r:
                dy = (y0 + r) - yy
            elif yy > y1 - r:
                dy = yy - (y1 - r)
            inset = r - math.sqrt(max(0.0, r * r - dy * dy)) if dy else 0
            for y in range(yy * SS, yy * SS + SS):
                self.span((x0 + inset) * SS, (x1 - inset) * SS, y, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            for y in range(yy * SS, yy * SS + SS):
                self.span((cx - dx) * SS, (cx + dx) * SS, y, color, alpha)

    def grad_ellipse(self, cx, cy, rx, ry, top, bot):
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            col = lerp(top, bot, (t + 1) / 2)
            for y in range(yy * SS, yy * SS + SS):
                self.span((cx - dx) * SS, (cx + dx) * SS, y, col)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def poly(self, pts, color, alpha=255):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if y1 == y2:
                    continue
                if min(y1, y2) <= yy < max(y1, y2):
                    xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                for y in range(yy * SS, yy * SS + SS):
                    self.span(xs[i] * SS, xs[i + 1] * SS, y, color, alpha)

    def grad_poly(self, pts, top, bot):
        ys = [p[1] for p in pts]
        y0, y1 = min(ys), max(ys)
        for yy in range(int(y0), int(y1) + 1):
            xs = []
            for i in range(len(pts)):
                xa, ya = pts[i]
                xb, yb = pts[(i + 1) % len(pts)]
                if ya == yb:
                    continue
                if min(ya, yb) <= yy < max(ya, yb):
                    xs.append(xa + (yy - ya) * (xb - xa) / (yb - ya))
            xs.sort()
            col = lerp(top, bot, (yy - y0) / max(1.0, y1 - y0))
            for i in range(0, len(xs) - 1, 2):
                for y in range(yy * SS, yy * SS + SS):
                    self.span(xs[i] * SS, xs[i + 1] * SS, y, col)

    def line(self, x0, y0, x1, y1, width, color, alpha=255):
        steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * 2))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                        width / 2, color, alpha)

    def path(self, pts, width, color, alpha=255):
        for a, b in zip(pts, pts[1:]):
            self.line(a[0], a[1], b[0], b[1], width, color, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=255):
        steps = 80
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.line(prev[0], prev[1], p[0], p[1], width, color, alpha)
            prev = p


def bez(p0, p1, p2, p3, n=30):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        pts.append((u ** 3 * p0[0] + 3 * u * u * t * p1[0] +
                    3 * u * t * t * p2[0] + t ** 3 * p3[0],
                    u ** 3 * p0[1] + 3 * u * u * t * p1[1] +
                    3 * u * t * t * p2[1] + t ** 3 * p3[1]))
    return pts


def dust(c, cx, cy, rx, ry, n=80, alpha=170):
    """Flour dusted ON a surface: many tiny irregular low-alpha specks
    clustered denser at the centre, over a faint soft smear. Seeded
    LCG (from the cluster centre) keeps it fully deterministic."""
    for dx, dy, sx, sy in ((0, 0, 1.0, 1.0), (-0.35, 0.2, 0.7, 0.75),
                           (0.4, -0.15, 0.65, 0.7)):
        c.ellipse(cx + dx * rx, cy + dy * ry, rx * sx, ry * sy,
                  FLOUR, alpha=20)
    seed = (int(cx) * 73856093) ^ (int(cy) * 19349663) ^ (n * 83492791)
    for i in range(int(n * 1.7)):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        ang = (seed % 6283) / 1000.0
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        rad = math.sqrt((seed % 1000) / 1000.0)
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        r = 1.1 + (seed % 100) / 100.0 * 3.1
        x = cx + math.cos(ang) * rad * rx
        y = cy + math.sin(ang) * rad * ry
        a = int(alpha * 0.82 * (1.0 - 0.55 * rad) *
                (0.5 + (seed % 45) / 100.0))
        col = FLOUR if i % 4 else FLOUR_SH
        c.ellipse(x, y, r, r * (0.55 + (seed % 40) / 100.0), col, alpha=a)


def smear(c, cx, cy, rx, ry, alpha=80):
    """A wiped flour smear: overlapping translucent streaks + specks."""
    for dx, dy, sx in ((-0.45, 0.1, 0.62), (0, -0.08, 0.8), (0.45, 0.12, 0.6)):
        c.ellipse(cx + dx * rx, cy + dy * ry, rx * sx, ry * 0.72,
                  FLOUR, alpha=alpha)
    dust(c, cx, cy, rx, ry, n=46, alpha=150)


def draw():
    c = Canvas()
    # ---- cosy kitchen: warm wall, faint tiles, floor -------------------
    for yy in range(0, 812):
        c.rect(0, yy, 1023, yy, lerp(WALL_T, WALL_B, yy / 811))
    for x in range(64, 1024, 128):                     # tile grout, subtle
        c.rect(x, 0, x + 3, 811, TILE)
    for y in range(96, 812, 128):
        c.rect(0, y, 1023, y + 3, TILE)
    c.rect(0, 812, 1023, 1023, FLOOR)
    for y in (872, 936, 992):
        c.rect(0, y, 1023, y + 5, FLOOR_D)
    for x in (180, 520, 850):
        c.rect(x, 812, x + 5, 1023, FLOOR_D)
    c.rect(0, 788, 1023, 812, (246, 226, 192))         # skirting

    # arched window, left, spilling soft morning light
    c.rrect(56, 92, 252, 470, 90, WOOD)
    c.rrect(74, 110, 234, 452, 76, WINDOW)
    c.ellipse(150, 210, 58, 58, (255, 226, 150))       # low sun
    c.rect(148, 110, 160, 452, WOOD)
    c.rect(74, 276, 234, 288, WOOD)
    c.poly([(252, 470), (560, 812), (300, 812), (120, 470)],
           (255, 240, 200), alpha=30)                  # light shaft

    # hanging copper pans, right
    c.rect(800, 78, 976, 92, WOOD_D)
    for cx, r in ((846, 52), (938, 42)):
        c.line(cx, 92, cx, 128, 9, INK)
        c.circle(cx, 128 + r, r, COPPER)
        c.circle(cx, 128 + r, r - 14, COPPER_D)
        c.circle(cx, 128 + r, r - 26, COPPER)
        c.ellipse(cx - r * 0.35, 128 + r * 0.6, r * 0.28, r * 0.16,
                  (232, 166, 116))
    # little shelf with jars, right-mid
    c.rect(792, 452, 986, 468, WOOD)
    for cx, h, col in ((832, 74, (214, 160, 96)), (892, 96, (188, 110, 84)),
                       (950, 64, (150, 172, 140))):
        c.rrect(cx - 26, 452 - h, cx + 26, 452, 12, col)
        c.rect(cx - 28, 452 - h - 12, cx + 28, 452 - h, WOOD_D)

    # warm halo behind the hero, floor shadow
    c.ellipse(512, 520, 360, 400, (252, 238, 206), alpha=38)
    c.ellipse(512, 936, 300, 44, SHADOW, alpha=110)
    c.ellipse(196, 922, 150, 30, SHADOW, alpha=90)

    # ---- arms first (shoulders tuck behind torso), raised high ---------
    for s in (-1, 1):
        shoulder = (512 + s * 150, 648)
        elbow = (512 + s * 248, 500)
        hand = (512 + s * 262, 258)
        arm = (bez(shoulder, (512 + s * 238, 600), elbow, elbow) +
               bez(elbow, (512 + s * 262, 400), hand, hand)[1:])
        c.path(arm, 66, INK)
        c.path(arm, 54, METAL)
        c.path([(x - s * 12, y) for x, y in arm], 16, METAL_L)
        c.circle(elbow[0], elbow[1], 34, METAL_D)      # elbow joint
        c.circle(elbow[0], elbow[1], 15, METAL_L)
        dust(c, elbow[0] + s * 8, elbow[1] - 14, 26, 18, n=55)

    # ---- torso: round belly, apron, neckerchief ------------------------
    c.grad_ellipse(512, 748, 196, 196, METAL_L, METAL_D)
    c.arc(512, 748, 196, 196, 0, 2 * math.pi, 7, INK)
    c.ellipse(448, 668, 66, 92, (196, 228, 218), alpha=120)   # sheen
    # apron: bib + skirt, flour-whitened
    apron = (bez((424, 618), (408, 740), (402, 830), (428, 912)) +
             bez((428, 912), (512, 938), (596, 912), (596, 912)) +
             bez((596, 912), (622, 830), (616, 740), (600, 618))[1:])
    c.poly(apron + [(600, 618), (424, 618)], APRON)
    c.path(apron, 6, APRON_SH)
    c.line(424, 618, 600, 618, 6, APRON_SH)
    c.rrect(452, 786, 572, 876, 18, APRON)             # pocket
    c.path([(452, 800), (572, 800)], 7, SACK_D)
    c.path([(452, 800), (452, 868), (572, 868), (572, 800)], 5, APRON_SH)
    c.arc(512, 786, 60, 20, 0, math.pi, 6, APRON_SH)
    # rolling pin peeking from the pocket
    c.line(540, 806, 596, 716, 30, WOOD_L)
    c.line(596, 716, 612, 690, 14, WOOD_D)
    # flour dusted across the apron: speck clusters + wiped smears,
    # heaviest at the bib top and the hem where hands wipe
    dust(c, 478, 700, 62, 48, n=130)
    smear(c, 562, 752, 44, 26)
    dust(c, 456, 850, 42, 34, n=90)
    smear(c, 512, 902, 78, 20, alpha=95)               # hem smear
    dust(c, 546, 882, 36, 26, n=70)
    for x, y in ((430, 660), (590, 680), (512, 820), (470, 760), (576, 830)):
        dust(c, x, y, 18, 13, n=34, alpha=150)
    # neckerchief knot
    c.poly([(452, 596), (572, 596), (512, 668)], RED)
    c.path([(452, 596), (572, 596), (512, 668), (452, 596)], 6, RED_D)
    c.circle(512, 612, 17, RED_D)

    # stubby legs and boots, planted wide with pride
    for s in (-1, 1):
        c.rrect(512 + s * 92 - 34, 884, 512 + s * 92 + 34, 934, 16, METAL_D)
        c.rrect(512 + s * 104 - 62, 918, 512 + s * 104 + 62, 952, 16, INK)
        c.rrect(512 + s * 104 - 56, 914, 512 + s * 104 + 56, 946, 15, RED_D)
        dust(c, 512 + s * 84, 928, 30, 13, n=48)

    # ---- head: teal metal helmet shell, cream face panel inset in it ---
    # side antenna first (stem tucks behind the shell rim), angled out
    # to the left so its glowing tip clears both board and raised arm
    c.line(348, 356, 304, 304, 13, INK)
    c.line(348, 356, 304, 304, 7, METAL_D)
    c.circle(298, 298, 30, GLOW, alpha=80)             # tip halo
    c.circle(298, 298, 17, GLOW)
    c.circle(292, 292, 7, GLOW_C)
    c.arc(298, 298, 17, 17, 0, 2 * math.pi, 4, INK)
    # helmet shell
    c.grad_ellipse(512, 452, 202, 174, METAL_L, METAL_D)
    c.arc(512, 452, 202, 174, 0, 2 * math.pi, 7, INK)
    c.ellipse(420, 356, 92, 44, (205, 236, 226), alpha=110)   # shell sheen
    # panel seams pressed into the shell rim
    c.arc(512, 452, 186, 158, math.pi * 1.12, math.pi * 1.88, 5, METAL_D)
    c.arc(512, 452, 186, 158, math.pi * 0.14, math.pi * 0.86, 5, METAL_D)
    c.line(330, 392, 326, 512, 5, METAL_D)
    c.line(694, 392, 698, 512, 5, METAL_D)
    # ear discs, pushed outward and drawn over the shell sides so they
    # read clear of the raised arms: dark housing, lit core, bolt ring
    for s in (-1, 1):
        ex = 512 + s * 212
        c.circle(ex, 452, 43, METAL_D)
        c.arc(ex, 452, 43, 43, 0, 2 * math.pi, 6, INK)
        c.circle(ex, 452, 30, METAL)
        c.arc(ex, 452, 30, 30, 0, 2 * math.pi, 4, METAL_D)
        c.circle(ex, 452, 17, GLOW)
        c.circle(ex - 5, 447, 6, GLOW_C)
        for a in (0.6, 2.2, 3.8, 5.4):                 # housing bolts
            c.circle(ex + 36 * math.cos(a), 452 + 36 * math.sin(a), 5, INK)
    c.circle(350, 360, 13, METAL_D)                    # antenna mount
    c.arc(350, 360, 13, 13, 0, 2 * math.pi, 4, INK)
    # inset cream face panel with a visible shell rim all round
    c.grad_ellipse(512, 464, 164, 140, (255, 246, 226), FACE_SH)
    c.arc(512, 464, 164, 140, 0, 2 * math.pi, 6, INK)
    c.arc(512, 464, 154, 130, math.pi * 1.15, math.pi * 1.85, 5,
          (255, 252, 240))                             # panel top highlight
    # big rivets marching round the shell rim
    for x, y in ((392, 326), (632, 326), (512, 296), (344, 560),
                 (680, 560), (428, 612), (596, 612)):
        c.circle(x, y, 11, METAL_D)
        c.arc(x, y, 11, 11, 0, 2 * math.pi, 3, INK)
        c.circle(x - 3, y - 3, 4, METAL_L)
    # speaker-grille slits low on the shell, under the panel
    for dx in (-30, -10, 10, 30):
        c.rrect(512 + dx - 6, 612, 512 + dx + 6, 620, 4, METAL_D)
    # flour dusted on: along the forehead rim, a cheek wipe, sparse
    # specks low on the panel — dusted on, never stuck on in blobs
    dust(c, 448, 338, 74, 24, n=110)
    smear(c, 622, 520, 40, 22, alpha=65)
    dust(c, 470, 584, 52, 16, n=55, alpha=140)
    dust(c, 366, 448, 20, 44, n=55, alpha=150)
    for x, y in ((552, 330), (596, 356), (412, 556), (640, 430)):
        dust(c, x, y, 20, 14, n=36, alpha=150)
    # eyes: left wide and glowing, right squinting with pride
    c.circle(438, 460, 47, GLOW, alpha=90)             # halo
    c.circle(438, 460, 36, INK)
    c.circle(438, 460, 27, GLOW)
    c.circle(438, 464, 15, (120, 72, 30))
    c.circle(428, 448, 10, GLOW_C)
    c.arc(438, 416, 44, 26, math.pi * 1.15, math.pi * 1.85, 10, INK)  # brow
    c.arc(592, 464, 46, 34, math.pi * 1.08, math.pi * 1.92, 17, GLOW,
          alpha=110)
    c.arc(592, 464, 42, 30, math.pi * 1.08, math.pi * 1.92, 13, INK)
    c.arc(592, 422, 44, 24, math.pi * 1.2, math.pi * 1.8, 10, INK)    # brow
    # LED cheek lights (three lit dots a side) instead of human blush,
    # a tiny sensor stud for a nose, and the proud little smile
    for cx in (400, 628):
        c.ellipse(cx, 528, 34, 18, CHEEK, alpha=55)
        for dx in (-20, 0, 20):
            c.circle(cx + dx, 528, 8, (240, 120, 96))
            c.circle(cx + dx - 2, 525, 3, (255, 214, 190))
    c.circle(514, 512, 6, METAL_D)
    c.circle(512, 510, 2, METAL_L)
    c.arc(514, 530, 40, 30, math.pi * 0.12, math.pi * 0.88, 10, INK)
    # ---- the board, tilted, hoisted clear of the helmet -----------------
    # soft shadow the board casts into the gap above the shell, so the
    # loaf reads as held overhead, never as a hat
    c.ellipse(500, 296, 300, 30, SHADOW, alpha=70)
    c.ellipse(500, 292, 230, 20, SHADOW, alpha=55)
    # thick board, ends extending well past the loaf on both sides
    board = [(150, 216), (886, 262), (886, 308), (150, 262)]
    c.poly(board, WOOD)
    c.path(board + [board[0]], 7, WOOD_D)
    c.line(150, 238, 886, 284, 6, WOOD_L)              # grain
    c.line(150, 250, 886, 296, 5, WOOD_D)
    c.line(156, 220, 156, 258, 8, WOOD_D)              # end grain caps
    c.line(880, 266, 880, 304, 8, WOOD_D)
    c.circle(196, 240, 10, WOOD_D)                     # hanging hole
    c.circle(196, 240, 5, (238, 196, 152))
    dust(c, 330, 234, 58, 14, n=80)                    # flour on the board
    dust(c, 712, 274, 52, 13, n=70)
    smear(c, 520, 252, 90, 12, alpha=60)

    # lopsided loaf: tall proud dome on the left, right flank sagging
    # and melting down past the board's edge like it may slide off
    loaf = (bez((262, 224), (252, 124), (330, 48), (452, 40)) +
            bez((452, 40), (580, 34), (676, 84), (724, 152))[1:] +
            bez((724, 152), (762, 206), (788, 254), (778, 308))[1:] +
            bez((778, 308), (772, 354), (728, 366), (704, 340))[1:] +
            bez((704, 340), (682, 316), (686, 286), (660, 272))[1:] +
            bez((664, 272), (540, 248), (380, 236), (262, 224))[1:])
    c.grad_poly(loaf, CRUST_L, CRUST_D)
    c.path(loaf + [loaf[0]], 7, CRUST_D)
    # golden sheen and toasted patches
    c.ellipse(420, 106, 130, 52, (250, 204, 128), alpha=150)
    c.ellipse(640, 176, 84, 44, CRUST, alpha=130)
    c.ellipse(736, 284, 36, 56, CRUST, alpha=140)      # the drooping flank
    # scored slashes opening pale along the dome
    for cx, cy, tilt in ((386, 102, -0.5), (512, 80, -0.3),
                         (632, 114, -0.05)):
        slash = bez((cx - 52, cy + 16 * tilt), (cx - 18, cy - 20),
                    (cx + 24, cy - 16), (cx + 56, cy + 22 * tilt))
        c.path(slash, 26, CRUMB)
        c.path(slash, 6, (236, 196, 132))
    # flour dusting on the crust: specks only, no crown blob
    dust(c, 492, 66, 86, 24, n=95, alpha=155)
    dust(c, 330, 152, 46, 34, n=75, alpha=150)
    dust(c, 720, 224, 38, 30, n=60, alpha=145)

    # hands gripping the board from below
    for s in (-1, 1):
        hx, hy = 512 + s * 272, 256 + (20 if s > 0 else -8)
        c.circle(hx, hy, 34, METAL)
        c.arc(hx, hy, 34, 34, 0, 2 * math.pi, 6, INK)
        for dx in (-20, 0, 20):                        # fingers over edge
            c.line(hx + dx, hy - 6, hx + dx, hy - 34, 15, METAL_L)
            c.circle(hx + dx, hy - 36, 8, METAL_L)
        dust(c, hx - s * 8, hy + 14, 30, 18, n=60)

    # ---- flour cloud: the punchline's puff ------------------------------
    for x, y, r, a in ((238, 214, 44, 150), (806, 240, 48, 150),
                       (856, 330, 36, 130), (176, 330, 34, 130),
                       (512, 58, 40, 120), (330, 96, 30, 120),
                       (706, 92, 32, 120)):
        c.ellipse(x, y, r * 1.35, r * 0.58, FLOUR, alpha=int(a * 0.55))
    for x, y, r in ((268, 150, 9), (780, 160, 10), (880, 420, 8),
                    (150, 440, 9), (620, 52, 8), (420, 44, 7),
                    (900, 560, 8), (120, 600, 8)):
        c.circle(x, y, r, FLOUR, alpha=170)

    # ---- tipped flour sack at the feet, spill and scoop -----------------
    c.ellipse(214, 934, 128, 26, FLOUR)                # spill puddle
    c.ellipse(300, 946, 70, 18, FLOUR)
    sack = (bez((96, 918), (78, 838), (120, 788), (176, 784)) +
            bez((176, 784), (238, 782), (272, 828), (258, 884))[1:] +
            bez((258, 884), (248, 924), (150, 936), (96, 918))[1:])
    c.grad_poly(sack, (230, 204, 162), SACK_D)
    c.path(sack + [sack[0]], 6, SACK_D)
    c.poly([(128, 790), (104, 756), (150, 768)], SACK)  # sack corner ears
    c.poly([(264, 790), (290, 758), (244, 768)], SACK)
    c.rrect(128, 776, 264, 812, 14, SACK_D)            # folded cuff
    c.ellipse(196, 782, 56, 20, FLOUR)                 # flour heaped inside
    c.line(128, 812, 264, 812, 6, SACK_D)
    dust(c, 160, 862, 46, 36, n=95)
    c.line(120, 830, 236, 842, 5, SACK_D)              # seam
    # scoop resting in the spill
    c.line(330, 928, 398, 884, 15, WOOD_L)
    c.ellipse(336, 930, 34, 20, WOOD)
    c.ellipse(336, 926, 26, 14, FLOUR)
    # a few proud footprints in the flour
    for x, y in ((420, 962), (606, 966), (512, 982)):
        c.ellipse(x, y, 26, 12, FLOUR, alpha=190)
    return c


def png_bytes(c):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        r0 = (2 * y) * SW * 3
        r1 = (2 * y + 1) * SW * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            for ch in range(3):
                raw.append((c.px[i0 + ch] + c.px[i0 + 3 + ch] +
                            c.px[i1 + ch] + c.px[i1 + 3 + ch] + 2) // 4)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


def main():
    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / "entry.png"
    target.write_bytes(png_bytes(draw()))
    os.chmod(target, 0o644)


if __name__ == "__main__":
    main()
