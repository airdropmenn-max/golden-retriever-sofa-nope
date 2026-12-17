#!/usr/bin/env python3
"""Deny Everything: golden retriever in an exploded sofa cushion.

Fresh deterministic editorial-cartoon renderer, Python stdlib only.
Draws at 2048x2048 (2x supersample), box-downsamples to 1024x1024,
writes entry.png into MAKEFUN_OUTPUT_DIR or /output.
"""
import math
import os
import random
import struct
import zlib

W = 1024
SS = 2
S = W * SS

INK = (74, 42, 28)
WALL_TOP = (253, 233, 201)
WALL_BOT = (243, 192, 143)
FLOOR_TOP = (176, 116, 72)
FLOOR_BOT = (128, 78, 46)
SOFA = (22, 112, 110)
SOFA_DARK = (14, 82, 84)
SOFA_LIGHT = (42, 146, 140)
SOFA_PALE = (120, 196, 184)
CRATER = (38, 30, 34)
GOLD_TOP = (246, 184, 92)
GOLD_BOT = (222, 138, 52)
GOLD_DARK = (176, 98, 36)
CREAM = (255, 238, 205)
FLUFF = (255, 252, 244)
FLUFF_SHADE = (226, 216, 198)
FIBER = (178, 166, 148)


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


class Canvas:
    def __init__(self):
        self.px = bytearray(S * S * 3)

    def _row_span(self, y, x0, x1, color):
        if y < 0 or y >= S:
            return
        x0 = max(0, x0)
        x1 = min(S - 1, x1)
        if x1 < x0:
            return
        off = (y * S + x0) * 3
        self.px[off:off + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            self._row_span(y, int(x0 * SS), int(x1 * SS), color)

    def vgrad(self, y0, y1, top, bot):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            t = (y / SS - y0) / max(1.0, (y1 - y0))
            self._row_span(y, 0, S - 1, lerp(top, bot, min(1.0, max(0.0, t))))

    def poly(self, pts, color):
        p = [(x * SS, y * SS) for x, y in pts]
        ys = [q[1] for q in p]
        y_lo, y_hi = int(math.floor(min(ys))), int(math.ceil(max(ys)))
        n = len(p)
        for y in range(y_lo, y_hi + 1):
            yc = y + 0.5
            nodes = []
            for i in range(n):
                x1, y1 = p[i]
                x2, y2 = p[(i + 1) % n]
                if (y1 <= yc < y2) or (y2 <= yc < y1):
                    nodes.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._row_span(y, int(math.ceil(nodes[i])), int(math.floor(nodes[i + 1])), color)

    def ellipse(self, cx, cy, rx, ry, color, outline=0, grad=None):
        if outline:
            self.ellipse(cx, cy, rx + outline, ry + outline, INK)
        y_lo = int((cy - ry) * SS)
        y_hi = int((cy + ry) * SS)
        for y in range(y_lo, y_hi + 1):
            dy = (y / SS - cy) / ry
            if abs(dy) > 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            c = color
            if grad:
                c = lerp(grad[0], grad[1], (dy + 1) / 2)
            self._row_span(y, int((cx - dx) * SS), int((cx + dx) * SS), c)

    def line(self, x1, y1, x2, y2, width, color):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(dist * SS / max(1.0, width * SS * 0.35)))
        r = width / 2
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, r, color)

    def polyline(self, pts, width, color, closed=False):
        seq = list(pts) + ([pts[0]] if closed else [])
        for i in range(len(seq) - 1):
            self.line(seq[i][0], seq[i][1], seq[i + 1][0], seq[i + 1][1], width, color)

    def curve(self, pts, width, color):
        # Catmull-Rom through pts
        p = [pts[0]] + list(pts) + [pts[-1]]
        out = []
        for i in range(1, len(p) - 2):
            for j in range(16):
                t = j / 16
                t2, t3 = t * t, t * t * t
                out.append(tuple(
                    0.5 * ((2 * p[i][k]) + (-p[i - 1][k] + p[i + 1][k]) * t
                           + (2 * p[i - 1][k] - 5 * p[i][k] + 4 * p[i + 1][k] - p[i + 2][k]) * t2
                           + (-p[i - 1][k] + 3 * p[i][k] - 3 * p[i + 1][k] + p[i + 2][k]) * t3)
                    for k in (0, 1)))
        out.append(pts[-1])
        self.polyline(out, width, color)


def rot(pts, cx, cy, deg):
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    return [(cx + (x - cx) * ca - (y - cy) * sa,
             cy + (x - cx) * sa + (y - cy) * ca) for x, y in pts]


def jagged_pts(cx, cy, rx, ry, seed, spikes=15, rough=0.30):
    rng = random.Random(seed)
    pts = []
    for i in range(spikes * 2):
        ang = math.pi * i / spikes + rng.uniform(-0.05, 0.05)
        if i % 2 == 0:
            f = rng.uniform(0.86, 1.08)
        else:
            f = 1.0 - rough * rng.uniform(0.6, 1.25)
        pts.append((cx + math.cos(ang) * rx * f, cy + math.sin(ang) * ry * f))
    return pts


def fluff(cv, cx, cy, rx, ry, seed, spikes=21):
    """Torn fibrous fluff mass: irregular ripped silhouette, never a round puff."""
    if rx > 95:  # big masses are clusters of torn clumps, not one radial star
        fluff(cv, cx - rx * 0.42, cy + ry * 0.12, rx * 0.62, ry * 0.82, seed + 1)
        fluff(cv, cx + rx * 0.42, cy + ry * 0.1, rx * 0.62, ry * 0.82, seed + 2)
        fluff(cv, cx, cy - ry * 0.22, rx * 0.66, ry * 0.85, seed + 3)
        return
    pts = jagged_pts(cx, cy, rx, ry, seed, spikes, rough=0.24)
    cv.poly([(x, y + 8) for x, y in pts], FLUFF_SHADE)
    cv.poly(pts, FLUFF)
    inner = jagged_pts(cx - rx * 0.12, cy - ry * 0.18, rx * 0.62, ry * 0.6, seed + 55, 13)
    cv.poly(inner, (255, 255, 250))
    cv.polyline(pts, 4.5, FIBER, closed=True)
    rng = random.Random(seed + 999)
    for _ in range(max(6, int(rx / 7))):
        ang = rng.uniform(0, math.tau)
        r0 = rng.uniform(0.1, 0.5)
        x0, y0 = cx + math.cos(ang) * rx * r0, cy + math.sin(ang) * ry * r0
        bend = ang + rng.uniform(-0.5, 0.5)
        x1 = x0 + math.cos(bend) * rx * rng.uniform(0.25, 0.45)
        y1 = y0 + math.sin(bend) * ry * rng.uniform(0.25, 0.45)
        cv.line(x0, y0, x1, y1, 3, FLUFF_SHADE)


def shard(cv, cx, cy, length, width, deg, seed):
    """One torn fluff clump: elongated jagged mass, fibers along its length."""
    pts = jagged_pts(0, 0, length / 2, width / 2, seed, spikes=12, rough=0.36)
    pts = rot([(cx + x, cy + y) for x, y in pts], cx, cy, deg)
    cv.poly([(x, y + 5) for x, y in pts], FLUFF_SHADE)
    cv.poly(pts, FLUFF)
    cv.polyline(pts, 4, FIBER, closed=True)
    rng = random.Random(seed + 77)
    a = math.radians(deg)
    for _ in range(5):
        t = rng.uniform(-0.32, 0.32)
        off = rng.uniform(-0.22, 0.22) * width
        x0 = cx + math.cos(a) * length * t - math.sin(a) * off
        y0 = cy + math.sin(a) * length * t + math.cos(a) * off
        cv.line(x0, y0, x0 + math.cos(a) * length * 0.28,
                y0 + math.sin(a) * length * 0.28, 3, FLUFF_SHADE)


FONT = {
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
}


def draw_text(cv, text, cx, cy, cell, color, deg=0):
    w = len(text) * 6 * cell - cell
    x = cx - w / 2
    for ch in text:
        glyph = FONT[ch]
        for r, row in enumerate(glyph):
            for c, bit in enumerate(row):
                if bit == "1":
                    px, py = x + c * cell, cy - 3.5 * cell + r * cell
                    sq = [(px, py), (px + cell, py), (px + cell, py + cell), (px, py + cell)]
                    cv.poly(rot(sq, cx, cy, deg), color)
        x += 6 * cell


def spring(cv, x1, y1, x2, y2, amp, coils):
    """Coil spring as overlapping elliptical rings along its axis."""
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy)
    ux, uy = dx / length, dy / length
    pxn, pyn = -uy, ux
    spacing = length / coils
    for i in range(coils + 1):
        t = i / coils
        cx, cy = x1 + dx * t, y1 + dy * t
        r_across = amp * (0.5 + 0.5 * t)
        r_along = spacing * 0.34
        ring = []
        for j in range(25):
            a = math.tau * j / 24
            ring.append((cx + pxn * math.cos(a) * r_across + ux * math.sin(a) * r_along,
                         cy + pyn * math.cos(a) * r_across + uy * math.sin(a) * r_along))
        cv.polyline(ring, 12, INK, closed=True)
        cv.polyline(ring, 7, (172, 180, 188), closed=True)
        cv.polyline([(x - 2, y - 3) for x, y in ring[:13]], 3, (236, 242, 246))


def scene():
    cv = Canvas()
    # --- room: warm bright wall, wood floor, rug ---
    cv.vgrad(0, 706, WALL_TOP, WALL_BOT)
    cv.vgrad(706, 1024, FLOOR_TOP, FLOOR_BOT)
    cv.rect(0, 690, 1024, 712, (214, 158, 104))
    cv.line(0, 690, 1024, 690, 5, (150, 98, 58))
    for i, fx in enumerate(range(-200, 1300, 150)):
        cv.line(fx, 1024, fx + (512 - fx) * 0.35, 712, 4, (110, 66, 38))
    for fy in (760, 828, 912):
        cv.line(0, fy, 1024, fy, 3, (110, 66, 38))
    cv.ellipse(512, 912, 438, 104, (196, 84, 60), outline=6)
    cv.ellipse(512, 912, 372, 80, (214, 116, 76))
    cv.ellipse(512, 912, 300, 58, (196, 84, 60))

    # tilted picture, knocked crooked by the blast
    frame = rot([(105, 120), (300, 120), (300, 300), (105, 300)], 202, 210, -9)
    cv.poly(frame, (120, 72, 40))
    cv.polyline(frame, 7, INK, closed=True)
    art = rot([(128, 143), (277, 143), (277, 277), (128, 277)], 202, 210, -9)
    cv.poly(art, (168, 216, 228))
    sun = rot([(238, 182)], 202, 210, -9)[0]
    cv.ellipse(sun[0], sun[1], 26, 26, (250, 196, 72))
    hills = rot([(128, 277), (128, 232), (190, 196), (240, 238), (277, 214), (277, 277)], 202, 210, -9)
    cv.poly(hills, (96, 160, 96))
    cv.line(202, 108, 202, 92, 5, INK)

    # floor lamp, leaning away, warm glow
    cv.ellipse(872, 238, 128, 118, (252, 224, 160))
    cv.line(884, 640, 862, 300, 11, INK)
    cv.line(884, 640, 862, 300, 6, (96, 64, 44))
    cv.ellipse(888, 648, 52, 14, (96, 64, 44), outline=5)
    shade = rot([(798, 292), (824, 196), (906, 196), (932, 292)], 865, 244, 13)
    cv.poly(shade, (250, 178, 92))
    cv.polyline(shade, 7, INK, closed=True)
    cv.line(*rot([(798, 292)], 865, 244, 13)[0], *rot([(932, 292)], 865, 244, 13)[0], 6, (214, 132, 60))

    # --- sofa: wide, plush, rounded ---
    cv.ellipse(512, 848, 400, 34, (120, 72, 44))
    for lx, tilt in ((196, -14), (828, 14)):
        leg = [(lx - 17, 782), (lx + 17, 782), (lx + 17 + tilt, 862), (lx - 17 + tilt, 862)]
        cv.poly(leg, (110, 66, 38))
        cv.polyline(leg, 6, INK, closed=True)
    # backrest
    cv.rect(128, 420, 896, 668, SOFA)
    cv.ellipse(512, 428, 384, 92, SOFA)
    cv.polyline([(128, 668), (128, 470)], 8, INK)
    cv.polyline([(896, 668), (896, 470)], 8, INK)
    arc = [(512 + 384 * math.cos(math.radians(a)), 428 + 92 * math.sin(math.radians(a)))
           for a in range(180, 361, 6)]
    cv.polyline(arc, 8, INK)
    cv.ellipse(512, 452, 352, 70, SOFA_LIGHT)
    cv.ellipse(512, 468, 352, 62, SOFA)
    for bx in range(240, 800, 93):
        for by in (500, 566):
            cv.ellipse(bx + (23 if by == 566 else 0), by, 9, 9, SOFA_DARK)
            cv.curve([(bx - 26, by - 16), (bx, by - 4), (bx + 26, by - 16)], 4, SOFA_DARK)
    # arms (rolled)
    for ax in (152, 872):
        cv.ellipse(ax, 612, 92, 172, SOFA, outline=8)
        cv.ellipse(ax, 490, 96, 54, SOFA_LIGHT, outline=8)
        cv.curve([(ax - 66, 478), (ax, 458), (ax + 66, 478)], 7, SOFA_PALE)
        cv.curve([(ax - 62, 556), (ax - 72, 660), (ax - 40, 748)], 6, SOFA_DARK)
        cv.curve([(ax + 58, 560), (ax + 66, 664), (ax + 38, 744)], 5, SOFA_DARK)
    # seat front panel
    panel = [(168, 656), (856, 656), (872, 796), (152, 796)]
    cv.poly(panel, SOFA)
    cv.polyline(panel, 8, INK, closed=True)
    cv.line(176, 700, 848, 700, 5, SOFA_DARK)
    for bx in range(270, 790, 104):
        cv.ellipse(bx, 744, 8, 8, SOFA_DARK)

    # --- exploded cushion crater: two halves split apart ---
    cv.ellipse(512, 648, 216, 104, CRATER, outline=7)
    # left cushion half, kicked outward, jagged torn inner edge
    left_c = [(204, 626), (326, 592), (436, 600), (408, 630), (446, 652), (406, 678),
              (440, 704), (396, 726), (298, 738), (212, 714)]
    cv.poly(left_c, SOFA_LIGHT)
    cv.polyline(left_c, 8, INK, closed=True)
    cv.polyline([(226, 624), (330, 592), (420, 606)], 6, SOFA_PALE)
    # cushion thickness: darker front face + button
    cv.poly([(212, 714), (298, 738), (396, 726), (388, 756), (286, 766), (220, 742)], SOFA_DARK)
    cv.ellipse(306, 668, 10, 10, SOFA_DARK)
    cv.curve([(238, 646), (306, 660), (382, 648)], 5, SOFA)
    cv.curve([(252, 700), (320, 712), (388, 700)], 5, SOFA)
    # cream torn lining strip along the ripped inner edge
    cv.polyline([(436, 600), (408, 630), (446, 652), (406, 678), (440, 704)], 13, (240, 226, 196))
    right_c = [(1024 - x, y) for x, y in reversed(left_c)]
    cv.poly(right_c, SOFA_LIGHT)
    cv.polyline(right_c, 8, INK, closed=True)
    cv.polyline([(798, 624), (694, 592), (604, 606)], 6, SOFA_PALE)
    cv.poly([(812, 714), (726, 738), (628, 726), (636, 756), (738, 766), (804, 742)], SOFA_DARK)
    cv.ellipse(718, 668, 10, 10, SOFA_DARK)
    cv.polyline([(588, 600), (616, 630), (578, 652), (618, 678), (584, 704)], 13, (240, 226, 196))
    # torn lining flaps folded outward from the seam
    flap_l = [(420, 596), (352, 548), (330, 596), (372, 612), (344, 648), (404, 656)]
    cv.poly(flap_l, (240, 226, 196))
    cv.polyline(flap_l, 6, INK, closed=True)
    flap_r = [(1024 - x, y) for x, y in reversed(flap_l)]
    cv.poly(flap_r, (240, 226, 196))
    cv.polyline(flap_r, 6, INK, closed=True)

    # (big springs are drawn later, in front of the arms, so they read)

    # --- dog body sunk into the crater ---
    cv.ellipse(512, 618, 182, 196, GOLD_BOT, outline=8, grad=(GOLD_TOP, GOLD_BOT))
    cv.ellipse(512, 652, 94, 146, CREAM)
    for fx in (452, 512, 572):
        cv.curve([(fx - 30, 600), (fx, 640), (fx - 24, 690)], 5, (232, 196, 140))
    # ruff of neck fur (jagged cream)
    ruff = jagged_pts(512, 536, 156, 58, 41, spikes=17, rough=0.30)
    cv.poly(ruff, CREAM)
    cv.polyline(ruff, 5, (222, 182, 124), closed=True)

    # --- head: the focal point, tilted, smug side-glance ---
    for side in (-1, 1):  # floppy dark ears behind head, rounded with wavy tips
        ex, ey = 512 + side * 172, 402
        ear = []
        for i in range(28):
            a = math.tau * i / 28
            wob = 1.0 + 0.07 * math.sin(a * 5 + side)
            taper = 1.0 - 0.34 * max(0.0, math.sin(a))  # narrower wavy tip
            ear.append((ex + math.cos(a) * 60 * wob * taper, ey + math.sin(a) * 138 * wob))
        ear = rot(ear, ex, ey, side * 10)
        cv.poly(ear, GOLD_DARK)
        cv.polyline(ear, 8, INK, closed=True)
        cv.curve([(ex + side * 18, 322), (ex + side * 30, 430), (ex + side * 4, 502)],
                 6, (140, 74, 28))
    cv.ellipse(512, 368, 188, 172, GOLD_BOT, outline=9, grad=(GOLD_TOP, GOLD_BOT))
    cv.ellipse(512, 300, 150, 104, (250, 200, 116))          # forehead light
    cv.ellipse(398, 452, 62, 52, (240, 168, 84))             # cheek shading crescents
    cv.ellipse(626, 452, 62, 52, (240, 168, 84))
    # muzzle
    cv.ellipse(512, 456, 110, 80, CREAM, outline=7)
    cv.ellipse(512, 424, 42, 29, (52, 36, 34), outline=5)    # nose
    cv.ellipse(496, 414, 13, 8, (150, 128, 120))
    cv.line(512, 452, 512, 474, 6, INK)
    # smug asymmetric smirk, curling up on one side
    cv.curve([(512, 474), (478, 492), (448, 486), (436, 466)], 8, INK)
    cv.curve([(512, 474), (548, 494), (584, 484), (596, 458)], 8, INK)
    cv.ellipse(574, 502, 20, 13, (238, 128, 138), outline=4)  # tongue tip
    # eyes: half-lidded, pupils slid sideways toward the torn cushion
    for side in (-1, 1):
        ex = 512 + side * 82
        cv.ellipse(ex, 366, 34, 30, (255, 252, 246), outline=6)
        cv.ellipse(ex - 15, 372, 15, 16, (74, 44, 24))       # iris, glancing left
        cv.ellipse(ex - 15, 372, 7, 8, (24, 16, 12))
        cv.ellipse(ex - 19, 365, 4, 4, (255, 255, 255))
        lid = [(ex - 36, 352), (ex + 36, 344), (ex + 34, 362), (ex - 34, 368)]
        cv.poly(lid, GOLD_TOP)
        cv.curve([(ex - 36, 356), (ex, 346), (ex + 36, 350)], 7, INK)   # lid line
        cv.curve([(ex - 38, 318), (ex, 300), (ex + 40, 312)], 9, GOLD_DARK)  # raised brow
    cv.curve([(470, 282), (512, 272), (554, 282)], 5, (222, 156, 76))  # forehead wrinkle

    # shrug arms in front: both front paws raised palms-up, "who, me?"
    for side in (-1, 1):
        sh = (512 + side * 140, 584)
        el = (512 + side * 252, 540)
        paw = (512 + side * 282, 428)
        cv.line(sh[0], sh[1], el[0], el[1], 78, INK)
        cv.line(el[0], el[1], paw[0], paw[1] + 30, 68, INK)
        cv.line(sh[0], sh[1], el[0], el[1], 62, GOLD_BOT)
        cv.line(el[0], el[1], paw[0], paw[1] + 30, 52, GOLD_TOP)
        cv.ellipse(paw[0], paw[1], 50, 58, GOLD_TOP, outline=7)
        cv.ellipse(paw[0], paw[1] + 15, 26, 20, (196, 110, 96))       # main pad
        for toe in (-29, 0, 29):
            cv.ellipse(paw[0] + toe, paw[1] - 27, 11, 14, (196, 110, 96))

    # --- halo of jagged fluff clumps floating over the head ---
    for i in range(11):
        ang = math.tau * i / 11
        hx = 512 + math.cos(ang) * 152
        hy = 136 + math.sin(ang) * 40 - math.cos(ang) * 12
        fluff(cv, hx, hy, 48, 31, 700 + i, spikes=12)

    # --- jagged fluff: crater rim, strands to shards, floor drifts ---
    fluff(cv, 372, 668, 128, 74, 11)
    fluff(cv, 652, 668, 128, 74, 12)
    fluff(cv, 512, 726, 196, 66, 13, spikes=19)
    fluff(cv, 268, 846, 132, 52, 14)
    fluff(cv, 764, 858, 142, 54, 15)
    fluff(cv, 512, 886, 104, 40, 16)
    fluff(cv, 128, 952, 110, 46, 17)
    fluff(cv, 906, 958, 108, 44, 18)
    # airborne torn clumps near the burst, short fiber wisps trailing to the seam
    for (sx, sy, deg, seed) in ((286, 392, -38, 21), (742, 366, 34, 22),
                                (188, 548, -70, 23), (846, 566, 66, 24)):
        shard(cv, sx, sy, 96, 56, deg, seed)
    # hind paws poking out of the fluff at the crater rim, toe bumps on top
    for hx in (338, 686):
        cv.ellipse(hx, 760, 58, 32, GOLD_TOP, outline=7)
        for toe in (-34, -12, 12, 34):
            cv.ellipse(hx + toe, 736, 14, 15, GOLD_TOP, outline=5)
        cv.ellipse(hx, 766, 30, 13, (240, 196, 130))
    # two BIG springs boinging out of the crater, front layer, unmissable
    spring(cv, 384, 668, 218, 508, 34, 8)
    spring(cv, 640, 662, 810, 500, 38, 8)
    # tail plume spilling over the left arm, cushion scrap caught in the feathering
    tail = []
    for i in range(36):
        a = math.tau * i / 36
        wob = 1.0 + 0.09 * math.sin(a * 7)
        tail.append((252 + math.cos(a) * 138 * wob, 776 + math.sin(a) * 56 * wob))
    tail = rot(tail, 252, 776, -10)
    cv.poly(tail, GOLD_BOT)
    cv.polyline(tail, 7, INK, closed=True)
    for tx, ty in ((318, 752), (246, 766), (306, 798), (228, 806)):
        cv.curve([(tx + 52, ty - 12), (tx, ty), (tx - 56, ty + 2)], 5, GOLD_DARK)
    scrap = [(196, 724), (258, 706), (272, 754), (220, 780), (202, 752)]
    cv.poly(scrap, SOFA_LIGHT)
    cv.polyline(scrap, 6, INK, closed=True)
    fluff(cv, 330, 838, 54, 34, 35, spikes=12)
    # fluff stuck to the culprit: head, ear, paw, tail
    fluff(cv, 612, 238, 52, 36, 31, spikes=11)
    fluff(cv, 676, 486, 44, 58, 32, spikes=11)
    fluff(cv, 756, 382, 40, 32, 33, spikes=10)
    fluff(cv, 852, 788, 48, 34, 34, spikes=11)

    # --- NOPE. sign hanging crooked on the right arm ---
    cv.line(812, 586, 800, 662, 5, INK)
    cv.line(928, 586, 936, 662, 5, INK)
    sign = rot([(782, 662), (954, 662), (954, 752), (782, 752)], 868, 707, -6)
    cv.poly(sign, (150, 96, 56))
    cv.polyline(sign, 7, INK, closed=True)
    inner = rot([(794, 674), (942, 674), (942, 740), (794, 740)], 868, 707, -6)
    cv.poly(inner, (232, 196, 148))
    draw_text(cv, "NOPE.", 868, 709, 4.9, (74, 42, 28), deg=-6)
    return cv


def downsample(cv):
    out = bytearray(W * W * 3)
    src = cv.px
    for y in range(W):
        r0 = (2 * y) * S * 3
        r1 = r0 + S * 3
        for x in range(W):
            o = (y * W + x) * 3
            i = r0 + x * 6
            j = r1 + x * 6
            out[o] = (src[i] + src[i + 3] + src[j] + src[j + 3]) >> 2
            out[o + 1] = (src[i + 1] + src[i + 4] + src[j + 1] + src[j + 4]) >> 2
            out[o + 2] = (src[i + 2] + src[i + 5] + src[j + 2] + src[j + 5]) >> 2
    return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(W):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), downsample(scene()))


if __name__ == "__main__":
    main()
