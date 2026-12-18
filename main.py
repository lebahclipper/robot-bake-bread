#!/usr/bin/env python3
"""A tiny flour-dusted kitchen robot proudly holds a lopsided sourdough loaf.

Pure-stdlib procedural painting: shapes are rasterised into a 2x supersampled
RGB buffer, box-downsampled to 1024x1024, and encoded as PNG by hand.
Deterministic: every speckle comes from a fixed-seed generator.
"""
import math
import os
import struct
import zlib

W = 1024
S = 2                      # supersample factor
BW = W * S                 # buffer width/height


def hx(c):
    return (int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16))


# palette -----------------------------------------------------------------
INK      = hx("#3a2a33")   # soft outline
WALL_T   = hx("#f7e3c2")
WALL_B   = hx("#eecfa4")
FLOOR    = hx("#b97e4e")
FLOOR_D  = hx("#9c6538")
OVEN_D   = hx("#5b3a3a")
GLOW     = hx("#ff9a3d")
GLOW_Y   = hx("#ffd166")
TEAL     = hx("#2ea8a0")
TEAL_D   = hx("#1f7a76")
TEAL_L   = hx("#7fd8cf")
CREAM    = hx("#fff6e8")
METAL    = hx("#d9e6e8")
METAL_D  = hx("#9fb6ba")
SCREEN   = hx("#22304a")
EYE_W    = hx("#ffffff")
PINK     = hx("#ff8fab")
PINK_D   = hx("#f15c7e")
APRON    = hx("#fffaf0")
APRON_SH = hx("#e8dcc4")
CRUST    = hx("#d98a3d")
CRUST_D  = hx("#a85f22")
CRUST_L  = hx("#f2b25c")
CRUMB    = hx("#ffe9c4")
FLOUR    = hx("#ffffff")
WOOD     = hx("#8a5a33")


class Canvas:
    def __init__(self):
        self.buf = bytearray(BW * BW * 3)

    def _blend(self, i, col, a):
        if a >= 255:
            self.buf[i] = col[0]; self.buf[i + 1] = col[1]; self.buf[i + 2] = col[2]
        elif a > 0:
            inv = 255 - a
            self.buf[i]     = (col[0] * a + self.buf[i] * inv) // 255
            self.buf[i + 1] = (col[1] * a + self.buf[i + 1] * inv) // 255
            self.buf[i + 2] = (col[2] * a + self.buf[i + 2] * inv) // 255

    def vgrad(self, y0, y1, c0, c1):
        for y in range(int(y0 * S), int(y1 * S)):
            t = (y / S - y0) / max(1.0, y1 - y0)
            col = tuple(int(c0[k] + (c1[k] - c0[k]) * t) for k in range(3))
            row = bytes(col) * BW
            self.buf[y * BW * 3:(y + 1) * BW * 3] = row

    def rect(self, x0, y0, x1, y1, col, a=255):
        xa, xb = max(0, int(x0 * S)), min(BW, int(x1 * S))
        for y in range(max(0, int(y0 * S)), min(BW, int(y1 * S))):
            base = (y * BW + xa) * 3
            if a >= 255:
                self.buf[base:base + (xb - xa) * 3] = bytes(col) * (xb - xa)
            else:
                for x in range(xa, xb):
                    self._blend((y * BW + x) * 3, col, a)

    def ellipse(self, cx, cy, rx, ry, col, a=255, rot=0.0):
        cr, sr = math.cos(rot), math.sin(rot)
        ext = math.hypot(rx, ry)
        x0 = max(0, int((cx - ext) * S)); x1 = min(BW, int((cx + ext) * S) + 1)
        y0 = max(0, int((cy - ext) * S)); y1 = min(BW, int((cy + ext) * S) + 1)
        for y in range(y0, y1):
            dy = y / S - cy
            for x in range(x0, x1):
                dx = x / S - cx
                u = (dx * cr + dy * sr) / rx
                v = (-dx * sr + dy * cr) / ry
                if u * u + v * v <= 1.0:
                    self._blend((y * BW + x) * 3, col, a)

    def rrect(self, cx, cy, hw, hh, r, col, a=255, rot=0.0):
        cr, sr = math.cos(rot), math.sin(rot)
        ext = math.hypot(hw, hh)
        x0 = max(0, int((cx - ext) * S)); x1 = min(BW, int((cx + ext) * S) + 1)
        y0 = max(0, int((cy - ext) * S)); y1 = min(BW, int((cy + ext) * S) + 1)
        ix, iy = hw - r, hh - r
        for y in range(y0, y1):
            dy = y / S - cy
            for x in range(x0, x1):
                dx = x / S - cx
                u = abs(dx * cr + dy * sr) - ix
                v = abs(-dx * sr + dy * cr) - iy
                if max(u, v) <= 0 or (u > 0 and v > 0 and u * u + v * v <= r * r) \
                        or (u <= 0 and v <= r) or (v <= 0 and u <= r):
                    self._blend((y * BW + x) * 3, col, a)

    def poly(self, pts, col, a=255):
        ys = [p[1] for p in pts]
        y0 = max(0, int(min(ys) * S)); y1 = min(BW, int(max(ys) * S) + 1)
        n = len(pts)
        for y in range(y0, y1):
            py = y / S
            nodes = []
            for i in range(n):
                x1, yy1 = pts[i]; x2, yy2 = pts[(i + 1) % n]
                if (yy1 <= py < yy2) or (yy2 <= py < yy1):
                    nodes.append(x1 + (py - yy1) / (yy2 - yy1) * (x2 - x1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                xa = max(0, int(nodes[i] * S)); xb = min(BW, int(nodes[i + 1] * S))
                if a >= 255:
                    base = (y * BW + xa) * 3
                    self.buf[base:base + (xb - xa) * 3] = bytes(col) * (xb - xa)
                else:
                    for x in range(xa, xb):
                        self._blend((y * BW + x) * 3, col, a)

    def capsule(self, x1, y1, x2, y2, r, col, a=255):
        vx, vy = x2 - x1, y2 - y1
        L2 = vx * vx + vy * vy or 1.0
        x0 = max(0, int((min(x1, x2) - r) * S)); x1b = min(BW, int((max(x1, x2) + r) * S) + 1)
        y0 = max(0, int((min(y1, y2) - r) * S)); y1b = min(BW, int((max(y1, y2) + r) * S) + 1)
        for y in range(y0, y1b):
            py = y / S
            for x in range(x0, x1b):
                px = x / S
                t = max(0.0, min(1.0, ((px - x1) * vx + (py - y1) * vy) / L2))
                dx = px - (x1 + t * vx); dy = py - (y1 + t * vy)
                if dx * dx + dy * dy <= r * r:
                    self._blend((y * BW + x) * 3, col, a)

    def curve(self, pts, r, col, a=255):
        """Thick polyline through pts (already densely sampled)."""
        for i in range(len(pts) - 1):
            self.capsule(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], r, col, a)

    def arc(self, cx, cy, rx, ry, a0, a1, r, col, alpha=255):
        pts = []
        steps = max(8, int(abs(a1 - a0) * 40))
        for i in range(steps + 1):
            t = a0 + (a1 - a0) * i / steps
            pts.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
        self.curve(pts, r, col, alpha)

    def heart(self, cx, cy, size, col, a=255):
        pts = []
        for i in range(48):
            t = 2 * math.pi * i / 48
            x = 16 * math.sin(t) ** 3
            y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
            pts.append((cx + x * size / 16, cy - y * size / 16))
        self.poly(pts, col, a)


def bez(p0, p1, p2, p3, n=28):
    pts = []
    for i in range(n + 1):
        t = i / n; u = 1 - t
        pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
    return pts


class Rng:
    def __init__(self, seed):
        self.s = seed & 0xFFFFFFFF

    def next(self):
        self.s = (self.s * 1664525 + 1013904223) & 0xFFFFFFFF
        return self.s / 4294967296.0

    def between(self, lo, hi):
        return lo + (hi - lo) * self.next()


def paint():
    c = Canvas()
    rng = Rng(20261218)

    # ---- kitchen backdrop ------------------------------------------------
    c.vgrad(0, 830, WALL_T, WALL_B)
    c.rect(0, 830, W, W, FLOOR)
    for i, y in enumerate(range(862, 1024, 40)):          # floor boards
        c.rect(0, y, W, y + 5, FLOOR_D, 160)
    for x in (140, 420, 700, 940):
        c.rect(x, 830, x + 5, W, FLOOR_D, 90)
    c.rect(0, 818, W, 834, WOOD)                          # skirting line

    # brick oven with a warm mouth, right background
    c.rrect(878, 585, 112, 232, 40, hx("#b07a52"))
    for by in range(420, 800, 46):                        # brick courses
        c.rect(772, by, 984, by + 5, hx("#96633f"), 150)
    arch = [(878 + 84 * math.cos(t), 520 + 84 * math.sin(t))
            for t in [math.pi + i * math.pi / 20 for i in range(21)]]
    arch += [(962, 790), (794, 790)]
    c.poly(arch, OVEN_D)
    c.ellipse(878, 748, 64, 36, GLOW, 220)                # fire glow
    c.ellipse(878, 758, 40, 24, GLOW_Y, 235)
    for fx, fh in ((838, 52), (878, 68), (918, 48)):      # flame tongues
        c.poly([(fx - 15, 762), (fx, 762 - fh), (fx + 15, 762)], GLOW, 200)
    for ry in (600, 652, 704):                            # rack bars
        c.rect(806, ry, 950, ry + 6, hx("#2e2126"), 170)
    c.rect(760, 806, 996, 826, WOOD)

    # round window, left background
    c.ellipse(150, 240, 104, 104, WOOD)
    c.ellipse(150, 240, 88, 88, hx("#bfe6ef"))
    c.ellipse(118, 205, 34, 22, hx("#ffffff"), 190)
    c.rect(144, 152, 156, 328, WOOD)
    c.rect(62, 234, 238, 246, WOOD)

    # soft vignette glow behind hero
    c.ellipse(512, 500, 470, 500, hx("#fff3d6"), 55)

    # floor shadow + flour footprints
    c.ellipse(512, 945, 270, 42, hx("#7c4f2a"), 130)
    for fx, fy, fr in ((372, 962, 26), (330, 990, 22), (660, 966, 24), (706, 992, 20)):
        c.ellipse(fx, fy, fr, fr * 0.45, FLOUR, 150)

    # tipped flour bowl, lower left
    c.ellipse(196, 922, 96, 30, FLOUR, 200)               # spilled flour
    c.ellipse(150, 905, 60, 20, FLOUR, 220)
    bowl = bez((104, 858), (112, 928), (150, 950), (182, 950)) + \
           bez((182, 950), (218, 950), (250, 924), (256, 858)) + \
           bez((256, 858), (210, 876), (150, 876), (104, 858))
    c.poly([(x, y + 5) for x, y in bowl], INK)
    c.poly(bowl, TEAL_D)
    c.ellipse(180, 860, 78, 19, TEAL_L)
    c.ellipse(180, 858, 62, 14, FLOUR)
    c.ellipse(180, 848, 34, 16, FLOUR)                    # flour mound

    # ---- arms (behind body, raised to the tray) --------------------------
    for sx, ex, hx_ in ((392, 282, 292), (632, 742, 732)):
        c.capsule(sx, 700, ex, 520, 40, INK)
        c.capsule(ex, 520, hx_, 372, 36, INK)
        c.capsule(sx, 700, ex, 520, 32, TEAL)
        c.capsule(ex, 520, hx_, 372, 28, TEAL)
        c.ellipse(ex, 520, 40, 40, TEAL_D)                # elbow joint
        c.ellipse(ex, 520, 16, 16, METAL)
        c.ellipse(hx_, 362, 34, 30, METAL)                # mitten hand
        c.ellipse(hx_, 362, 34, 30, INK, 0)

    # ---- legs & wobbling feet -------------------------------------------
    for lx, tilt in ((452, -0.10), (572, 0.10)):
        c.capsule(lx, 828, lx + tilt * 60, 902, 30, TEAL_D)
        c.ellipse(lx + tilt * 80, 922, 62, 30, INK, rot=tilt)
        c.ellipse(lx + tilt * 80, 916, 56, 26, PINK_D, rot=tilt)
        c.ellipse(lx + tilt * 80 - 18, 906, 22, 10, hx("#ff9db4"), 200, rot=tilt)
    for cx, a0, a1 in ((352, 2.6, 3.6), (672, -0.5, 0.55)):   # wobble arcs
        c.arc(cx, 905, 46, 46, a0, a1, 6, INK, 120)

    # ---- body ------------------------------------------------------------
    c.rrect(512, 738, 158, 128, 74, INK)
    c.rrect(512, 738, 148, 118, 68, TEAL)
    c.ellipse(452, 668, 66, 40, TEAL_L, 130)              # shoulder light
    # apron
    apron = [(428, 648), (596, 648), (630, 846), (394, 846)]
    c.poly([(x + (6 if x > 512 else -6), y + 6) for x, y in apron], INK)
    c.poly(apron, APRON)
    c.poly([(428, 648), (596, 648), (604, 700), (420, 700)], APRON_SH)
    c.capsule(428, 652, 452, 606, 11, APRON)              # straps
    c.capsule(596, 652, 572, 606, 11, APRON)
    c.rrect(512, 782, 62, 42, 16, APRON_SH)               # pocket
    c.heart(512, 778, 30, PINK)
    c.ellipse(512, 640, 17, 17, GLOW_Y)                   # neck button light
    c.ellipse(512, 640, 17, 17, INK, 0)

    # ---- head ------------------------------------------------------------
    c.ellipse(348, 552, 34, 48, TEAL_D)                   # ear knobs
    c.ellipse(676, 552, 34, 48, TEAL_D)
    c.ellipse(348, 552, 16, 26, GLOW_Y)
    c.ellipse(676, 552, 16, 26, GLOW_Y)
    c.rrect(512, 532, 178, 148, 96, INK)
    c.rrect(512, 532, 168, 138, 90, CREAM)
    c.ellipse(428, 448, 84, 42, hx("#ffffff"), 170)       # head sheen
    # face screen
    c.rrect(512, 548, 132, 104, 62, SCREEN)
    c.ellipse(452, 486, 52, 26, hx("#3d5480"), 160)
    # eyes looking proudly UP at the loaf
    for ex in (462, 562):
        c.ellipse(ex, 528, 37, 46, EYE_W)
        c.ellipse(ex, 510, 21, 27, hx("#1b2436"))         # pupil high
        c.ellipse(ex - 7, 498, 8, 10, EYE_W)
        c.ellipse(ex + 9, 522, 5, 6, EYE_W, 220)
    # raised happy brows
    c.arc(462, 486, 40, 26, math.pi * 1.12, math.pi * 1.88, 8, TEAL_L)
    c.arc(562, 486, 40, 26, math.pi * 1.12, math.pi * 1.88, 8, TEAL_L)
    # open proud smile
    mouth = bez((472, 592), (492, 640), (532, 640), (552, 592)) + \
            bez((552, 592), (532, 606), (492, 606), (472, 592))
    c.poly(mouth, hx("#7a2e3f"))
    c.ellipse(512, 620, 24, 12, PINK)
    # LED blush cheeks
    for bx in (404, 620):
        c.ellipse(bx, 590, 30, 19, PINK, 215)
        for dx in (-14, 0, 14):
            c.ellipse(bx + dx, 590, 4, 4, hx("#ffd3de"), 230)

    # flour handprint stamped on the teal flank + dusting
    c.ellipse(392, 768, 24, 28, FLOUR, 215, rot=-0.35)
    for ang in (-0.85, -0.42, 0.0, 0.42):
        c.capsule(392 + 18 * math.sin(ang), 746,
                  392 + 40 * math.sin(ang), 746 - 30 * math.cos(ang), 7, FLOUR, 215)
    c.ellipse(408, 448, 44, 22, FLOUR, 190, rot=-0.3)     # flour on head
    c.ellipse(622, 452, 38, 20, FLOUR, 180, rot=0.35)
    c.ellipse(382, 672, 40, 20, FLOUR, 170, rot=0.4)     # shoulder dust
    c.ellipse(646, 676, 36, 18, FLOUR, 160, rot=-0.4)
    # one brave sweat drop of effort
    drop = bez((700, 452), (724, 492), (724, 520), (700, 528)) + \
           bez((700, 528), (676, 520), (676, 492), (700, 452))
    c.poly(drop, hx("#7fd4f2"), 225)
    c.ellipse(692, 502, 6, 10, EYE_W, 220)

    # ---- tilted chef hat, squished under the tray ------------------------
    hat_rot = -0.52
    hat_cx, hat_cy = 332, 478
    for dx, dy, r in ((-52, -30, 48), (0, -52, 58), (52, -26, 46)):
        hx2 = hat_cx + dx * math.cos(hat_rot) - dy * math.sin(hat_rot)
        hy2 = hat_cy + dx * math.sin(hat_rot) + dy * math.cos(hat_rot)
        c.ellipse(hx2, hy2, r + 6, r * 0.86 + 6, INK, rot=hat_rot)
        c.ellipse(hx2, hy2, r, r * 0.86, APRON, rot=hat_rot)
    c.rrect(hat_cx, hat_cy, 88, 28, 15, INK, rot=hat_rot)
    c.rrect(hat_cx, hat_cy, 82, 23, 13, APRON, rot=hat_rot)
    c.ellipse(292, 428, 28, 15, FLOUR, 200, rot=-0.5)     # flour on hat

    # ---- the hilariously lopsided sourdough ------------------------------
    # silhouette: tall proud dome on the left, sad droop spilling right
    loaf = []
    loaf += bez((188, 332), (176, 196), (250, 84), (392, 66))     # tall proud side
    loaf += bez((392, 66), (500, 54), (576, 108), (648, 178))
    loaf += bez((648, 178), (760, 222), (848, 282), (838, 352))   # sagging slope
    loaf += bez((838, 352), (832, 402), (776, 424), (742, 392))   # droop over rim
    loaf += bez((742, 392), (700, 356), (700, 344), (640, 352))
    loaf += bez((640, 352), (440, 374), (280, 366), (188, 332))
    c.poly([(x, y + 10) for x, y in loaf], INK)
    c.poly(loaf, CRUST)
    # darker baked underside
    under = bez((210, 322), (420, 356), (660, 356), (800, 336)) + \
            bez((800, 336), (640, 374), (360, 374), (210, 322))
    c.poly(under, CRUST_D, 190)
    # golden top light on the tall side
    top = bez((238, 300), (240, 190), (330, 118), (440, 112)) + \
          bez((440, 112), (540, 108), (612, 158), (650, 216)) + \
          bez((650, 216), (520, 268), (340, 292), (238, 300))
    c.poly(top, CRUST_L, 200)
    c.ellipse(392, 158, 92, 40, hx("#ffd08a"), 190, rot=-0.18)
    # droopy fold crease
    c.curve(bez((668, 218), (730, 252), (782, 292), (800, 332)), 9, CRUST_D, 200)
    c.curve(bez((640, 196), (706, 226), (756, 262), (782, 300)), 7, CRUST_D, 140)
    # scoring slashes opening on the dome
    for sx, sy, ln, ang in ((330, 196, 118, -0.5), (428, 158, 128, -0.42),
                            (522, 176, 104, -0.3)):
        dx, dy = math.cos(ang) * ln / 2, math.sin(ang) * ln / 2
        c.curve(bez((sx - dx, sy - dy), (sx - dx * 0.3, sy - dy - 16),
                    (sx + dx * 0.3, sy + dy - 16), (sx + dx, sy + dy)), 15, CRUMB)
        c.curve(bez((sx - dx, sy - dy), (sx - dx * 0.3, sy - 22),
                    (sx + dx * 0.3, sy - 22), (sx + dx, sy + dy)), 6, hx("#fff7e0"))
    # flour dusting + speckles on crust
    c.ellipse(300, 150, 58, 26, FLOUR, 150, rot=-0.35)
    c.ellipse(560, 128, 44, 20, FLOUR, 130, rot=0.2)
    for _ in range(90):
        x = rng.between(230, 790); y = rng.between(120, 340)
        c.ellipse(x, y, rng.between(2, 5), rng.between(2, 4), CRUST_D, 90)

    # tray under the loaf (hands grip its rim)
    c.ellipse(512, 372, 318, 42, INK)
    c.ellipse(512, 366, 318, 42, METAL_D)
    c.ellipse(512, 359, 294, 34, METAL)
    c.ellipse(512, 354, 264, 25, hx("#eef5f6"))
    for fx in (292, 732):                                  # fingers over rim
        for d in (-22, 0, 22):
            c.capsule(fx + d, 344, fx + d, 372, 10, TEAL_D)

    # the droopy end flops in front of the tray rim
    flop = bez((726, 330), (800, 322), (852, 366), (838, 412)) + \
           bez((838, 412), (824, 448), (764, 452), (738, 416)) + \
           bez((738, 416), (722, 384), (720, 352), (726, 330))
    c.poly([(x, y + 7) for x, y in flop], INK)
    c.poly(flop, CRUST)
    c.ellipse(786, 372, 42, 26, CRUST_L, 190, rot=0.5)
    c.curve(bez((742, 352), (786, 376), (814, 402), (826, 428)), 8, CRUST_D, 190)

    # heart-shaped steam wisps
    for sx, sy, sz, al in ((150, 150, 34, 215), (884, 128, 40, 225), (806, 66, 26, 190)):
        c.heart(sx, sy, sz, PINK, al)
        c.ellipse(sx - sz * 0.32, sy - sz * 0.34, sz * 0.2, sz * 0.13, EYE_W, 200)

    # drifting flour motes
    for _ in range(70):
        x = rng.between(60, 964); y = rng.between(60, 900)
        c.ellipse(x, y, rng.between(2, 6), rng.between(2, 5), FLOUR, 110)

    return c


def downsample(buf):
    out = bytearray(W * W * 3)
    stride = BW * 3
    for y in range(W):
        r0 = (2 * y) * stride
        r1 = r0 + stride
        o = y * W * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            out[o]     = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3] + 2) >> 2
            out[o + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4] + 2) >> 2
            out[o + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5] + 2) >> 2
            o += 3
    return out


def write_png(path, rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(W):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    canvas = paint()
    write_png(os.path.join(out_dir, "entry.png"), downsample(canvas.buf))


if __name__ == "__main__":
    main()
