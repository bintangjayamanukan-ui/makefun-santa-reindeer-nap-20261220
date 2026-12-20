#!/usr/bin/env python3
"""Wordless Christmas Eve picture, drawn from scratch with the stdlib only.

Santa's reindeer has nodded off on the biggest night of the year: cheek
resting on a gift box, harness half on (the belly strap has slipped off
and pooled in the snow, the trace to the sleigh sags slack), while the
gift-laden sleigh waits beside him under the moon.

The scene is rasterised by hand (scanline ellipses, polygons and thick
strokes) at twice the output size and box-downscaled for clean edges,
then encoded as PNG with zlib + struct.  No letters anywhere.
"""

import math
import os
import struct
import zlib

W = H = 1024          # output size
SS = 2                # supersampling factor


def C(hexstr):
    return (int(hexstr[0:2], 16), int(hexstr[2:4], 16), int(hexstr[4:6], 16))


# palette -----------------------------------------------------------------
SKY_TOP = C("14234a")
SKY_BOT = C("41639b")
MOON = C("fdf3c9")
MOON_SHADE = C("ecd9a0")
STAR = C("fff6d8")
PINE_FAR = C("1d3a4a")
PINE = C("14532f")
PINE_DARK = C("0d3d22")
SNOW = C("f4f8ff")
SNOW_SHADE = C("c9dcf5")
SNOW_DEEP = C("a9c4e8")
FUR = C("a9713f")
FUR_DARK = C("7d4f27")
FUR_LIGHT = C("d9ab72")
CREAM = C("f3dfba")
MUZZLE = C("e8c491")
ANTLER = C("6e4520")
HOOF = C("3a2a1c")
NOSE = C("e5322d")
NOSE_HI = C("ff9a8a")
RED = C("c1272d")
RED_DARK = C("8f1a20")
RED_LIGHT = C("e04a3a")
GOLD = C("f2b53a")
GOLD_DARK = C("c9851d")
GREEN = C("2e7d46")
TEAL = C("1f7a8c")
PURPLE = C("6b4fa1")
PINK = C("e77fa2")
INK = C("2b1a10")
LAMP = C("ffd76e")


class Canvas:
    """Tiny RGB rasteriser working in design coordinates (1024 space)."""

    # gentle zoom so the actors fill the frame instead of huddling low
    K = 1.08
    OX = -40
    OY = -110

    def __init__(self):
        self.w = W * SS
        self.h = H * SS
        self.buf = bytearray(self.w * self.h * 3)

    def tx(self, x):
        return x * self.K + self.OX

    def ty(self, y):
        return y * self.K + self.OY

    # -- low level --------------------------------------------------------
    def span(self, y, x0, x1, col):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        self.buf[i:i + n * 3] = bytes(col) * n

    def blend_span(self, y, x0, x1, col, alpha):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        buf = self.buf
        base = (y * self.w) * 3
        ia = 1.0 - alpha
        r, g, b = col
        for x in range(x0, x1 + 1):
            i = base + x * 3
            buf[i] = int(buf[i] * ia + r * alpha)
            buf[i + 1] = int(buf[i + 1] * ia + g * alpha)
            buf[i + 2] = int(buf[i + 2] * ia + b * alpha)

    # -- shapes (design coords) ------------------------------------------
    def ellipse(self, cx, cy, rx, ry, col, rot=0.0, alpha=1.0):
        cx, cy = self.tx(cx) * SS, self.ty(cy) * SS
        rx, ry = rx * self.K * SS, ry * self.K * SS
        cosr, sinr = math.cos(rot), math.sin(rot)
        ext = math.sqrt((rx * cosr) ** 2 + (ry * sinr) ** 2)
        exty = math.sqrt((rx * sinr) ** 2 + (ry * cosr) ** 2)
        # quadratic coefficients for x at a given y
        a = (cosr / rx) ** 2 + (sinr / ry) ** 2
        for yy in range(int(cy - exty), int(cy + exty) + 1):
            dy = yy - cy
            b = 2 * dy * (cosr * sinr / rx ** 2 - sinr * cosr / ry ** 2)
            c = (dy * sinr / rx) ** 2 + (dy * cosr / ry) ** 2 - 1
            disc = b * b - 4 * a * c
            if disc < 0:
                continue
            sq = math.sqrt(disc)
            x0 = int(cx + (-b - sq) / (2 * a))
            x1 = int(cx + (-b + sq) / (2 * a))
            if alpha >= 1.0:
                self.span(yy, x0, x1, col)
            else:
                self.blend_span(yy, x0, x1, col, alpha)

    def circle(self, cx, cy, r, col, alpha=1.0):
        self.ellipse(cx, cy, r, r, col, 0.0, alpha)

    def ring(self, cx, cy, r, width, col, alpha=1.0):
        """Hollow circle outline (for sleep bubbles / pooled strap)."""
        steps = max(24, int(r * 2))
        for i in range(steps + 1):
            t = 2 * math.pi * i / steps
            self.circle(cx + r * math.cos(t), cy + r * math.sin(t),
                        width / 2, col, alpha)

    def polygon(self, pts, col, alpha=1.0):
        pts = [(self.tx(x) * SS, self.ty(y) * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= yy < y1) or (y1 <= yy < y0):
                    xs.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                if alpha >= 1.0:
                    self.span(yy, int(xs[i]), int(xs[i + 1]), col)
                else:
                    self.blend_span(yy, int(xs[i]), int(xs[i + 1]), col, alpha)

    def thick_line(self, p0, p1, width, col, alpha=1.0):
        (x0, y0), (x1, y1) = p0, p1
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        self.polygon([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                      (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], col, alpha)
        self.circle(x0, y0, width / 2, col, alpha)
        self.circle(x1, y1, width / 2, col, alpha)

    def polyline(self, pts, width, col, alpha=1.0, taper=1.0):
        for i in range(len(pts) - 1):
            w = width * (1 - (1 - taper) * i / max(1, len(pts) - 2))
            self.thick_line(pts[i], pts[i + 1], w, col, alpha)

    def bezier(self, p0, p1, p2, width, col, alpha=1.0, taper=1.0):
        pts = []
        steps = 40
        for i in range(steps + 1):
            t = i / steps
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
            pts.append((x, y))
        self.polyline(pts, width, col, alpha, taper)

    def arc(self, cx, cy, rx, ry, a0, a1, width, col, alpha=1.0):
        pts = []
        steps = 36
        for i in range(steps + 1):
            t = a0 + (a1 - a0) * i / steps
            pts.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
        self.polyline(pts, width, col, alpha)

    def ellipse_ring(self, cx, cy, rx, ry, width, col, alpha=1.0):
        steps = 64
        for i in range(steps + 1):
            t = 2 * math.pi * i / steps
            self.circle(cx + rx * math.cos(t), cy + ry * math.sin(t),
                        width / 2, col, alpha)

    def rect(self, x, y, w, h, col, alpha=1.0):
        self.polygon([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], col, alpha)

    def rrect(self, x, y, w, h, r, col, alpha=1.0):
        self.rect(x + r, y, w - 2 * r, h, col, alpha)
        self.rect(x, y + r, w, h - 2 * r, col, alpha)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.circle(cx, cy, r, col, alpha)

    # -- output -----------------------------------------------------------
    def downscale(self):
        """Box-average SS x SS blocks down to the output size."""
        sw, buf = self.w, self.buf
        out = bytearray(W * H * 3)
        for y in range(H):
            r0 = (2 * y) * sw * 3
            r1 = r0 + sw * 3
            o = y * W * 3
            for x in range(W):
                i = r0 + x * 6
                j = r1 + x * 6
                out[o] = (buf[i] + buf[i + 3] + buf[j] + buf[j + 3]) >> 2
                out[o + 1] = (buf[i + 1] + buf[i + 4] + buf[j + 1] + buf[j + 4]) >> 2
                out[o + 2] = (buf[i + 2] + buf[i + 5] + buf[j + 2] + buf[j + 5]) >> 2
                o += 3
        return bytes(out)


def write_png(path, pixels):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


# scene pieces -------------------------------------------------------------

def pine(cv, x, base, height, col, snow=True):
    w = height * 0.42
    cv.rect(x - height * 0.03, base - height * 0.12, height * 0.06,
            height * 0.12, C("4a3220"))
    for i, frac in enumerate((1.0, 0.74, 0.48)):
        top = base - height * (0.30 + 0.28 * i)
        bot = base - height * (0.06 + 0.28 * i)
        half = w * frac / 2
        cv.polygon([(x, top), (x - half, bot), (x + half, bot)], col)
        if snow:
            cv.polygon([(x, top), (x - half * 0.45, top + (bot - top) * 0.42),
                        (x + half * 0.45, top + (bot - top) * 0.42)], SNOW)


def gift(cv, x, y, w, h, box, ribbon):
    cv.rrect(x, y, w, h, 6, box)
    cv.rect(x, y, w, h * 0.22, box)                       # lid shading base
    cv.rect(x + w / 2 - w * 0.07, y, w * 0.14, h, ribbon)
    cv.rect(x, y + h * 0.40, w, h * 0.14, ribbon)
    cv.ellipse(x + w * 0.36, y - h * 0.05, w * 0.16, h * 0.11, ribbon, -0.5)
    cv.ellipse(x + w * 0.64, y - h * 0.05, w * 0.16, h * 0.11, ribbon, 0.5)


def bell(cv, x, y, r=13):
    cv.circle(x, y, r, GOLD)
    cv.circle(x - r * 0.35, y - r * 0.35, r * 0.32, C("ffe9a8"))
    cv.arc(x, y + r * 0.15, r * 0.72, r * 0.55, 0.25, math.pi - 0.25, 3.5,
           GOLD_DARK)
    cv.circle(x, y + r * 0.62, r * 0.22, GOLD_DARK)


def antler(cv, base, lean, scale=1.0):
    """Branching antler growing up and back from `base`."""
    bx, by = base
    main = [(bx, by),
            (bx + lean * 26 * scale, by - 62 * scale),
            (bx + lean * 58 * scale, by - 118 * scale),
            (bx + lean * 96 * scale, by - 158 * scale)]
    cv.polyline(main, 17 * scale, ANTLER, taper=0.35)
    tines = [((bx + lean * 14 * scale, by - 34 * scale),
              (bx - lean * 26 * scale, by - 84 * scale)),
             ((bx + lean * 40 * scale, by - 88 * scale),
              (bx + lean * 6 * scale, by - 146 * scale)),
             ((bx + lean * 74 * scale, by - 134 * scale),
              (bx + lean * 52 * scale, by - 196 * scale))]
    for p0, p1 in tines:
        mid = ((p0[0] + p1[0]) / 2 + lean * 6, (p0[1] + p1[1]) / 2)
        cv.bezier(p0, mid, p1, 11 * scale, ANTLER, taper=0.3)


def draw(cv):
    # sky gradient
    for y in range(H):
        t = y / H
        col = tuple(int(SKY_TOP[i] + (SKY_BOT[i] - SKY_TOP[i]) * t)
                    for i in range(3))
        cv.span(y * SS, 0, cv.w - 1, col)
        cv.span(y * SS + 1, 0, cv.w - 1, col)

    # stars (fixed pseudo-random scatter, deterministic)
    seed = 1234567
    for _ in range(150):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        x = seed % 1024
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        y = seed % 560
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        r = 1.6 + (seed % 3)
        cv.circle(x, y, r, STAR)
        if seed % 9 == 0:                      # a few sparkle crosses
            cv.thick_line((x - 9, y), (x + 9, y), 2.4, STAR)
            cv.thick_line((x, y - 9), (x, y + 9), 2.4, STAR)

    # aurora ribbons drifting across the top right (single-alpha polygons,
    # so the fill stays smooth instead of beading up)
    for off, col, a in ((0, C("3fd9a4"), 0.30), (48, C("39b8d9"), 0.23),
                        (96, C("8a6fe0"), 0.18)):
        top = []
        for i in range(41):
            x = 330 + i * 18
            y = 205 + off + 55 * math.sin(i / 6.5) - i * 1.6
            top.append((x, y))
        ribbon = top + [(x, y + 36) for x, y in reversed(top)]
        cv.polygon(ribbon, col, a)

    # moon with a soft halo, top left
    for i in range(13):
        cv.circle(185, 222, 146 - i * 6, MOON, 0.020)
    cv.circle(185, 222, 70, MOON)
    cv.circle(158, 198, 13, MOON_SHADE)
    cv.circle(212, 244, 10, MOON_SHADE)
    cv.circle(186, 260, 8, MOON_SHADE)

    # far pines on the horizon
    for x, hgt in ((40, 210), (105, 150), (985, 250)):
        pine(cv, x, 712, hgt, PINE_FAR, snow=False)


    # snow ground: big soft hill
    cv.ellipse(512, 1150, 900, 470, SNOW)
    cv.ellipse(180, 1080, 520, 330, SNOW_SHADE)
    cv.ellipse(512, 1180, 900, 470, SNOW)
    # drifts
    cv.ellipse(120, 900, 260, 90, SNOW)
    cv.ellipse(920, 920, 280, 100, SNOW)

    # soft shadows under the actors
    cv.ellipse(430, 838, 330, 46, SNOW_DEEP)
    cv.ellipse(800, 838, 215, 40, SNOW_DEEP)

    # ---------------- sleigh (right, waiting) ----------------
    # runners
    cv.bezier((618, 812), (700, 852), (880, 852), 13, GOLD_DARK)
    cv.bezier((880, 852), (952, 852), (968, 792), 13, GOLD_DARK)
    cv.arc(946, 782, 30, 30, -1.2, 2.4, 12, GOLD_DARK)     # curled front
    cv.thick_line((700, 838), (706, 772), 11, GOLD_DARK)
    cv.thick_line((872, 838), (866, 772), 11, GOLD_DARK)
    # body: sweeping red hull
    cv.polygon([(648, 640), (700, 760), (760, 792), (880, 792),
                 (946, 742), (962, 648), (920, 700), (700, 700),
                 (664, 668)], RED)
    cv.ellipse(805, 706, 158, 92, RED)
    cv.polygon([(648, 640), (700, 760), (760, 792), (880, 792),
                 (946, 742), (962, 648), (936, 690), (880, 752),
                 (730, 752), (676, 676)], RED_DARK)
    cv.ellipse(805, 692, 150, 80, RED)
    # gold trim along the top edge + curved ribs down the hull
    cv.bezier((650, 644), (800, 724), (960, 650), 12, GOLD)
    for rx in (716, 788, 860):
        cv.bezier((rx, 688), (rx + 6, 736), (rx + 22, 776), 7, GOLD)
    bell(cv, 660, 668, 14)
    bell(cv, 950, 668, 14)
    # gift sack + presents piled in the sleigh
    cv.ellipse(742, 618, 86, 78, C("8a5a33"))
    cv.ellipse(716, 640, 52, 52, C("9c6a3d"))
    cv.ellipse(742, 556, 34, 30, C("8a5a33"))
    cv.ellipse(724, 538, 18, 22, C("9c6a3d"), -0.4)
    cv.ellipse(762, 538, 18, 22, C("9c6a3d"), 0.4)
    cv.thick_line((706, 584), (780, 584), 10, RED_DARK)
    cv.circle(742, 576, 12, RED)
    gift(cv, 806, 556, 104, 92, TEAL, GOLD)
    gift(cv, 884, 600, 84, 76, PURPLE, PINK)
    gift(cv, 664, 612, 76, 66, RED_LIGHT, CREAM)
    # a candy cane poking out of the pile
    cv.arc(852, 512, 30, 34, math.pi, 2.05 * math.pi, 17, SNOW)
    cv.thick_line((822, 512), (822, 580), 17, SNOW)
    for cy in (524, 552):
        cv.thick_line((813, cy), (831, cy - 10), 8, RED)
    cv.arc(852, 512, 30, 34, 1.15 * math.pi, 1.45 * math.pi, 8, RED)
    cv.arc(852, 512, 30, 34, 1.65 * math.pi, 1.95 * math.pi, 8, RED)
    # lantern hanging off the sleigh front, still lit, still waiting
    cv.thick_line((940, 640), (956, 696), 7, GOLD_DARK)
    cv.circle(956, 732, 58, LAMP, 0.18)
    cv.rrect(933, 698, 46, 64, 10, GOLD_DARK)
    cv.rrect(941, 708, 30, 44, 8, LAMP)
    cv.circle(956, 730, 11, C("fff3b0"))

    # slack trace running under the belly to the sleigh, sagging in the snow
    cv.bezier((372, 806), (520, 892), (676, 748), 10, RED_DARK)

    # ---------------- reindeer (big, centre-left, fast asleep) ---------
    # far-side legs, darker, sprawled
    cv.polyline([(300, 742), (196, 792), (118, 800)], 44, FUR_DARK)
    cv.ellipse(102, 802, 34, 20, HOOF, 0.15)
    cv.polyline([(560, 756), (648, 806), (716, 800)], 46, FUR_DARK)
    cv.ellipse(734, 798, 34, 20, HOOF, -0.1)

    # tail puff, up where it can be seen
    cv.circle(652, 566, 38, CREAM)
    cv.circle(630, 544, 28, CREAM)

    # body: one big horizontal loaf, sunk into the snow
    cv.ellipse(438, 668, 252, 152, FUR, -0.06)
    cv.ellipse(452, 716, 208, 104, FUR_LIGHT, -0.05)       # belly
    cv.ellipse(470, 742, 150, 66, CREAM, -0.04)
    # haunch shading
    cv.ellipse(584, 664, 96, 108, FUR, 0.25)
    cv.arc(584, 664, 96, 108, 2.4, 4.4, 7, FUR_DARK, 0.55)

    # near legs: front pair stretched straight out in front, hind kicked back
    cv.polyline([(318, 758), (214, 818), (128, 826)], 50, FUR)
    cv.ellipse(110, 828, 38, 22, HOOF, 0.1)
    cv.polyline([(540, 786), (618, 838), (700, 840)], 52, FUR)
    cv.ellipse(720, 840, 38, 22, HOOF, -0.05)
    # knee creases
    cv.arc(214, 818, 26, 26, -1.2, 1.0, 6, FUR_DARK, 0.6)
    cv.arc(618, 838, 27, 27, -2.2, -0.2, 6, FUR_DARK, 0.6)

    # ---- harness, half on ----
    # chest collar still around the shoulders, tilted askew
    cv.bezier((338, 556), (392, 686), (368, 812), 42, RED)
    for bx, by in ((366, 620), (382, 692), (376, 760)):
        bell(cv, bx, by, 15)
    # back band still on, sliding toward the tail
    cv.bezier((540, 548), (596, 668), (578, 790), 34, RED)
    bell(cv, 592, 640, 14)
    # the belly strap has slipped right off: a flat pooled loop lying in
    # the snow, buckle loose beside it, one end trailing from the collar
    cv.bezier((380, 800), (430, 868), (500, 862), 19, RED_DARK)
    cv.ellipse_ring(492, 852, 74, 27, 19, RED)
    cv.ellipse_ring(492, 852, 74, 27, 7, RED_LIGHT)
    cv.rrect(556, 824, 36, 27, 6, GOLD)                     # loose buckle
    cv.rrect(567, 832, 15, 11, 3, SNOW_SHADE)
    bell(cv, 438, 886, 14)                                  # bell in the snow

    # neck flowing into the head, cheek down on a gift-box pillow
    cv.ellipse(292, 622, 108, 92, FUR, 0.5)
    gift(cv, 96, 724, 196, 118, RED, GOLD)                  # the pillow gift
    # head, big and heavy with sleep
    cv.ellipse(228, 628, 118, 102, FUR, 0.28)
    cv.ellipse(150, 676, 74, 56, MUZZLE, 0.35)              # muzzle
    cv.ellipse(238, 700, 82, 52, FUR_LIGHT, 0.2)            # jaw / cheek
    # glowing red nose, squished against the gift
    cv.circle(96, 660, 46, NOSE, 0.22)
    cv.circle(96, 660, 30, NOSE)
    cv.circle(84, 648, 10, NOSE_HI)
    # closed eye: one blissful curve, plus lashes
    cv.arc(216, 624, 34, 26, 0.15 * math.pi, 0.95 * math.pi, 9, INK)
    for dx, dy in ((-26, 16), (0, 24), (26, 16)):
        cv.thick_line((216 + dx, 624 + dy), (216 + dx * 1.25, 624 + dy + 13),
                      6, INK)
    # rosy cheek, open smiling mouth with tongue lolling out
    cv.circle(196, 688, 24, PINK, 0.55)
    cv.arc(140, 700, 30, 22, 0.1 * math.pi, 0.8 * math.pi, 8, INK)
    cv.ellipse(126, 734, 17, 26, PINK, 0.25)
    cv.thick_line((126, 716), (124, 748), 4, C("c95d84"))
    # flopped ear, drooping beside the hat
    cv.ellipse(356, 592, 56, 25, FUR_DARK, 0.95)
    cv.ellipse(356, 592, 36, 14, PINK, 0.95)
    # antlers: far one behind, near one proud, both clear of the hat
    antler(cv, (282, 544), 1, 0.95)
    antler(cv, (232, 536), 1, 1.08)
    # Santa hat slipped down over the forehead, pom-pom over one eye
    cv.polygon([(196, 548), (300, 516), (392, 420), (420, 452),
                (330, 566), (232, 584)], RED)
    cv.bezier((196, 556), (272, 516), (338, 546), 40, SNOW)  # fluffy brim
    cv.circle(428, 452, 34, SNOW)                             # pom-pom
    cv.circle(418, 442, 12, SNOW_SHADE)

    # sleep bubbles drifting up from the nose (no letters, just breath)
    for cx, cy, r in ((70, 596, 13), (52, 548, 19), (66, 488, 27),
                      (98, 414, 37)):
        cv.circle(cx, cy, r, C("dcefff"), 0.35)
        cv.ring(cx, cy, r, 4, C("ffffff"), 0.75)
        cv.circle(cx - r * 0.35, cy - r * 0.35, r * 0.22, C("ffffff"), 0.8)

    # one stretched-out front leg draped in front of the pillow gift
    cv.polyline([(330, 786), (238, 852), (150, 862)], 48, FUR)
    cv.ellipse(130, 864, 38, 22, HOOF, 0.08)
    cv.arc(238, 852, 25, 25, -1.2, 1.0, 6, FUR_DARK, 0.6)

    # hoofprint trail wandering off through the foreground snow
    for hx, hy, s in ((300, 946, 0.8), (392, 968, 0.9), (492, 952, 0.8),
                      (596, 976, 0.95), (706, 958, 0.85)):
        cv.ellipse(hx - 8 * s, hy, 8 * s, 13 * s, SNOW_SHADE, 0.35)
        cv.ellipse(hx + 8 * s, hy + 6, 8 * s, 13 * s, SNOW_SHADE, -0.35)
    # two little gifts that tumbled into the snow by the runner
    gift(cv, 806, 884, 66, 56, GREEN, RED_LIGHT)
    gift(cv, 884, 902, 52, 44, GOLD, RED)

    # falling snow, a few big soft flakes in front
    seed = 987654
    for _ in range(90):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        x = seed % 1024
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        y = seed % 1024
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        cv.circle(x, y, 2.5 + seed % 4, SNOW, 0.85)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    cv = Canvas()
    draw(cv)
    write_png(os.path.join(out_dir, "entry.png"), cv.downscale())


if __name__ == "__main__":
    main()
