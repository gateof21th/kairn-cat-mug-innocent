#!/usr/bin/env python3
"""The Cat Clearly Did Not Knock Over That Mug.

A stdlib-only procedural illustration: a ginger cat sits with enormous
innocent eyes (glancing pointedly away) beside a toppled coffee mug,
a glossy spill, coffee paw-prints and numbered evidence markers.
Renders one 1024x1024 PNG to /output/entry.png.
"""
import math
import os
import struct
import zlib

S = 2                      # supersample factor for anti-aliasing
W = H = 1024
CW = CH = W * S


def hx(c):
    return (int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16))


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)

    def span(self, y, x0, x1, col, a=1.0):
        if y < 0 or y >= CH:
            return
        x0 = max(0, int(x0)); x1 = min(CW - 1, int(x1))
        if x1 < x0:
            return
        i0 = (y * CW + x0) * 3
        i1 = (y * CW + x1) * 3 + 3
        if a >= 0.999:
            self.px[i0:i1] = bytes(col) * (x1 - x0 + 1)
        else:
            b = 1.0 - a
            r, g, bl = col
            p = self.px
            for i in range(i0, i1, 3):
                p[i] = int(p[i] * b + r * a)
                p[i + 1] = int(p[i + 1] * b + g * a)
                p[i + 2] = int(p[i + 2] * b + bl * a)

    def rect(self, x, y, w, h, col, a=1.0):
        for yy in range(int(y * S), int((y + h) * S)):
            self.span(yy, x * S, (x + w) * S - 1, col, a)

    def vgrad(self, x, y, w, h, top, bot):
        y0, y1 = int(y * S), int((y + h) * S)
        for yy in range(y0, y1):
            t = (yy - y0) / max(1, y1 - y0 - 1)
            col = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
            self.span(yy, x * S, (x + w) * S - 1, col)

    def ellipse(self, cx, cy, rx, ry, col, a=1.0):
        y0, y1 = int((cy - ry) * S), int((cy + ry) * S)
        for yy in range(y0, y1 + 1):
            dy = (yy / S - cy) / ry
            if abs(dy) >= 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            self.span(yy, (cx - dx) * S, (cx + dx) * S, col, a)

    def rot_ellipse(self, cx, cy, rx, ry, deg, col, a=1.0):
        th = math.radians(deg)
        ct, st = math.cos(th), math.sin(th)
        ext = math.hypot(rx, ry)
        for yy in range(int((cy - ext) * S), int((cy + ext) * S) + 1):
            for xx in range(int((cx - ext) * S), int((cx + ext) * S) + 1):
                dx, dy = xx / S - cx, yy / S - cy
                u = (dx * ct + dy * st) / rx
                v = (-dx * st + dy * ct) / ry
                if u * u + v * v <= 1:
                    self.span(yy, xx, xx, col, a)

    def polygon(self, pts, col, a=1.0):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
            y = yy / S
            xs = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(yy, xs[i] * S, xs[i + 1] * S, col, a)

    def capsule(self, x1, y1, x2, y2, r, col, a=1.0):
        vx, vy = x2 - x1, y2 - y1
        L2 = vx * vx + vy * vy or 1.0
        for yy in range(int((min(y1, y2) - r) * S), int((max(y1, y2) + r) * S) + 1):
            y = yy / S
            for xx in range(int((min(x1, x2) - r) * S), int((max(x1, x2) + r) * S) + 1):
                x = xx / S
                t = max(0.0, min(1.0, ((x - x1) * vx + (y - y1) * vy) / L2))
                dx, dy = x - (x1 + t * vx), y - (y1 + t * vy)
                if dx * dx + dy * dy <= r * r:
                    self.span(yy, xx, xx, col, a)

    def polyline(self, pts, r, col, a=1.0):
        for i in range(len(pts) - 1):
            self.capsule(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], r, col, a)

    def arc(self, cx, cy, rx, ry, a0, a1, r, col, a=1.0, n=40):
        pts = [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
                cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
               for i in range(n + 1)]
        self.polyline(pts, r, col, a)

    def bezier(self, p0, p1, p2, p3, r, col, a=1.0, n=36):
        pts = []
        for i in range(n + 1):
            t = i / n; u = 1 - t
            pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                        u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
        self.polyline(pts, r, col, a)
        return pts


# 5x7 bitmap glyphs for the few letters the scene needs
FONT = {
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    " ": ["00000"] * 7,
}


def text(cv, s, x, y, scale, col, a=1.0):
    cx = x
    for ch in s:
        glyph = FONT[ch]
        for row, line in enumerate(glyph):
            for col_i, bit in enumerate(line):
                if bit == "1":
                    cv.rect(cx + col_i * scale, y + row * scale, scale, scale, col, a)
        cx += 6 * scale


def paw_print(cv, cx, cy, scale, col, a):
    cv.ellipse(cx, cy, 13 * scale, 10 * scale, col, a)
    for dx, dy in [(-16, -12), (-6, -17), (6, -17), (16, -12)]:
        cv.ellipse(cx + dx * scale, cy + dy * scale, 5.5 * scale, 7 * scale, col, a)


def evidence_tent(cv, x, y, digit):
    # little yellow crime-scene marker, folded-card look
    cv.polygon([(x, y + 46), (x + 26, y), (x + 52, y + 46)], hx("#f6c945"))
    cv.polygon([(x + 26, y), (x + 52, y + 46), (x + 38, y + 46)], hx("#d9a92e"))
    text(cv, digit, x + 16, y + 16, 3.4, hx("#3a2c10"))


def draw():
    cv = Canvas()
    cream, ink = hx("#fff6e3"), hx("#33241a")

    # ---- kitchen wall, morning light -------------------------------------
    cv.vgrad(0, 0, 1024, 712, hx("#f9ecca"), hx("#eecfa0"))
    for gx in range(0, 1025, 128):                       # faint tile grout
        cv.rect(gx, 0, 3, 712, hx("#e3c491"), 0.55)
    for gy in range(0, 713, 128):
        cv.rect(0, gy, 1024, 3, hx("#e3c491"), 0.55)
    cv.polygon([(60, 0), (430, 0), (640, 712), (180, 712)], hx("#fff3cf"), 0.35)
    # crooked framed fish picture: something happened here recently
    cv.polygon([(96, 84), (292, 60), (312, 196), (116, 222)], hx("#7a4a2b"))
    cv.polygon([(112, 98), (278, 78), (294, 182), (130, 204)], hx("#bfe0dd"))
    cv.ellipse(202, 142, 52, 24, hx("#e88f4a"))
    cv.polygon([(248, 142), (282, 120), (282, 164)], hx("#e88f4a"))
    cv.ellipse(178, 134, 6, 6, ink)
    # sticky-note defence statement, pinned high and proud
    cv.polygon([(742, 76), (946, 58), (958, 238), (754, 258)], hx("#ffe36e"))
    cv.polygon([(754, 258), (958, 238), (930, 268), (790, 282)], hx("#e8c94e"), 0.7)
    cv.ellipse(850, 76, 13, 13, hx("#d64541"))
    cv.ellipse(846, 72, 4, 4, cream)
    text(cv, "NOT", 786, 104, 9, hx("#4a3a12"))
    text(cv, "ME.", 786, 180, 9, hx("#4a3a12"))

    # ---- wooden counter ----------------------------------------------------
    cv.vgrad(0, 700, 1024, 324, hx("#b97e4e"), hx("#8a5a33"))
    cv.rect(0, 700, 1024, 14, hx("#d29a63"))
    for gy in (782, 864, 946):
        cv.rect(0, gy, 1024, 4, hx("#7c4f2a"), 0.65)
    for gx, gy, ln in [(80, 750, 190), (560, 742, 240), (150, 826, 260),
                       (700, 900, 220), (90, 982, 300), (620, 988, 260)]:
        cv.capsule(gx, gy, gx + ln, gy + 3, 2.2, hx("#96683c"), 0.6)

    # soft contact shadows
    cv.ellipse(402, 884, 268, 52, hx("#5d3a1e"), 0.35)
    cv.ellipse(812, 838, 190, 40, hx("#5d3a1e"), 0.35)

    # ---- coffee spill (drawn before mug so mug sits in it) ----------------
    coffee, coffee_hi = hx("#4a2a16"), hx("#7a4a26")
    for cx, cy, rx, ry in [(858, 858, 168, 54), (760, 884, 130, 42),
                           (930, 812, 92, 34), (668, 916, 74, 26), (972, 900, 62, 24)]:
        cv.ellipse(cx, cy, rx, ry, coffee, 0.96)
    for cx, cy, rx, ry in [(820, 848, 96, 24), (716, 878, 62, 15), (916, 804, 44, 12)]:
        cv.ellipse(cx, cy, rx, ry, coffee_hi, 0.75)
    cv.arc(806, 856, 108, 34, 195, 320, 5, cream, 0.35)     # glossy sheen
    cv.arc(700, 900, 58, 18, 200, 315, 4, cream, 0.30)
    for cx, cy, r in [(612, 872, 13), (986, 782, 11), (640, 948, 9),
                      (1010, 852, 8), (586, 920, 7), (950, 952, 10)]:
        cv.ellipse(cx, cy, r, r * 0.62, coffee, 0.95)      # droplets
    # chalk outline around the scene of the crime
    for a0 in range(0, 360, 24):
        cv.arc(826, 866, 206, 76, a0, a0 + 13, 3.2, cream, 0.75, n=8)
    # incriminating paw-print trail across the foreground: spill -> cat
    paw_print(cv, 716, 956, 1.0, coffee, 0.9)
    paw_print(cv, 632, 986, 0.92, coffee, 0.72)
    paw_print(cv, 470, 972, 0.85, coffee, 0.45)

    # ---- the cat ------------------------------------------------------------
    fur, fur_dark, fur_light = hx("#ef9b45"), hx("#cf7226"), hx("#ffd9a8")
    # haunches and body
    cv.ellipse(238, 742, 118, 168, fur)
    cv.ellipse(566, 742, 118, 168, fur)
    cv.ellipse(402, 668, 232, 258, fur)
    cv.ellipse(402, 716, 138, 196, cream)                    # chest bib
    for sx, sy, ex, ey in [(222, 600, 268, 632), (214, 676, 262, 700),
                           (582, 600, 536, 632), (590, 676, 542, 700)]:
        cv.capsule(sx, sy, ex, ey, 10, fur_dark, 0.8)        # flank stripes
    # tail curled round the front, tip dipped in the evidence
    cv.bezier((596, 812), (716, 892), (612, 962), (468, 940), 33, fur)
    for tx, ty in [(652, 876), (596, 924), (528, 942)]:
        cv.capsule(tx - 6, ty - 27, tx + 12, ty + 23, 9, fur_dark, 0.85)
    cv.ellipse(462, 938, 40, 29, fur_light)
    cv.ellipse(438, 950, 22, 13, coffee, 0.85)               # coffee on the tip
    # front legs, placed together with exaggerated neatness
    cv.capsule(348, 720, 344, 856, 40, fur)
    cv.capsule(456, 720, 460, 856, 40, fur)
    cv.ellipse(344, 868, 52, 30, fur_light)
    cv.ellipse(460, 868, 52, 30, fur_light)
    for px in (344, 460):                                    # toe lines
        for off in (-18, 0, 18):
            cv.capsule(px + off, 852, px + off, 878, 3, fur_dark, 0.75)
    paw_print(cv, 474, 876, 0.62, coffee, 0.8)               # ...on the paw, too
    # ears
    cv.polygon([(252, 300), (238, 128), (386, 208)], fur)
    cv.polygon([(552, 300), (566, 128), (418, 208)], fur)
    cv.polygon([(272, 272), (264, 168), (356, 218)], hx("#f6a8a0"))
    cv.polygon([(532, 272), (540, 168), (448, 218)], hx("#f6a8a0"))
    # head
    cv.ellipse(402, 372, 204, 178, fur)
    cv.ellipse(402, 452, 128, 92, cream)                     # muzzle
    for sx in (336, 380, 424, 468):                          # forehead stripes
        cv.capsule(sx, 214, sx + (sx - 402) // 6, 262, 8, fur_dark, 0.85)
    cv.capsule(232, 392, 292, 404, 8, fur_dark, 0.7)         # cheek stripes
    cv.capsule(572, 392, 512, 404, 8, fur_dark, 0.7)
    # raised brows: the universal sign of innocence
    cv.arc(322, 292, 56, 30, 195, 335, 7, fur_dark)
    cv.arc(482, 292, 56, 30, 205, 345, 7, fur_dark)
    # enormous eyes, glancing away from the mug (to the left, naturally)
    for ex in (322, 482):
        cv.ellipse(ex, 362, 52, 62, hx("#ffffff"))
        cv.ellipse(ex - 17, 344, 30, 38, hx("#3f9e63"))
        cv.ellipse(ex - 19, 342, 15, 27, ink)
        cv.ellipse(ex - 27, 326, 10, 13, hx("#ffffff"))
        cv.ellipse(ex - 6, 362, 5, 6, hx("#ffffff"), 0.9)
        cv.arc(ex, 362, 52, 62, 180, 360, 5, ink, 0.85)      # upper lid line
    # nose and tiny unbothered mouth
    cv.polygon([(384, 448), (420, 448), (402, 470)], hx("#e56b7a"))
    cv.arc(384, 468, 20, 15, 15, 165, 4.5, ink)
    cv.arc(420, 468, 20, 15, 15, 165, 4.5, ink)
    cv.ellipse(306, 452, 34, 20, hx("#f6a8a0"), 0.55)        # blush
    cv.ellipse(498, 452, 34, 20, hx("#f6a8a0"), 0.55)
    # whiskers
    for x1, y1, x2, y2 in [(300, 448, 168, 420), (298, 468, 172, 472),
                           (304, 488, 196, 522), (504, 448, 636, 420),
                           (506, 468, 632, 472), (500, 488, 608, 522)]:
        cv.capsule(x1, y1, x2, y2, 3, hx("#fffaf0"), 0.95)

    # ---- the toppled mug -----------------------------------------------------
    mug, mug_dark = hx("#d64541"), hx("#a92f2c")
    cv.arc(806, 700, 74, 58, 180, 360, 17, mug)              # handle, up in the air
    cv.arc(806, 700, 74, 58, 200, 340, 6, hx("#f0857f"), 0.8)
    cv.rot_ellipse(812, 766, 118, 72, -6, mug)               # body on its side
    cv.rot_ellipse(812, 736, 104, 34, -6, hx("#e86a64"), 0.85)   # top sheen
    cv.rot_ellipse(812, 806, 100, 30, -6, mug_dark, 0.8)     # underside shade
    cv.rot_ellipse(716, 778, 30, 66, -6, mug_dark)           # base
    cv.rot_ellipse(716, 778, 19, 50, -6, hx("#c23b37"))
    cv.rot_ellipse(908, 754, 40, 70, -6, cream)              # rim
    cv.rot_ellipse(910, 754, 31, 59, -6, coffee)             # coffee inside
    cv.rot_ellipse(918, 730, 14, 26, -6, coffee_hi, 0.9)
    cv.capsule(742, 716, 884, 700, 7, cream, 0.9)            # painted stripe
    paw_print(cv, 806, 772, 1.15, cream, 0.95)               # logo? or evidence?
    # last drips escaping the rim
    cv.capsule(934, 800, 946, 848, 7, coffee, 0.95)
    cv.ellipse(948, 856, 10, 8, coffee, 0.95)
    # steam curls, still warm, freshly done (by someone else)
    for sx in (880, 930):
        cv.bezier((sx, 668), (sx - 26, 616), (sx + 26, 576), (sx - 6, 522),
                  6, hx("#ffffff"), 0.55)

    # ---- evidence markers ----------------------------------------------------
    evidence_tent(cv, 688, 700, "1")
    evidence_tent(cv, 896, 918, "2")
    evidence_tent(cv, 548, 958, "3")
    return cv


def write_png(cv, path):
    raw = bytearray()
    p = cv.px
    for y in range(H):
        raw.append(0)
        row0 = (2 * y) * CW * 3
        row1 = (2 * y + 1) * CW * 3
        for x in range(W):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            for c in range(3):
                raw.append((p[i0 + c] + p[i0 + 3 + c] + p[i1 + c] + p[i1 + 3 + c]) // 4)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    size = write_png(draw(), out)
    print(f"wrote {out}: {W}x{H}, {size} bytes")


if __name__ == "__main__":
    main()
