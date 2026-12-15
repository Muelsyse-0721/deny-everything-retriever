#!/usr/bin/env python3
"""Deny Everything: a golden retriever, an exploded cushion, zero remorse.

Pure standard library: a small scanline rasteriser paints the scene at
twice size and a zlib PNG encoder writes /output/entry.png (1024x1024).
No assets, no fonts, no network -- every shape is drawn from coordinates
in this file, so it runs in a bare python image.
"""
import math
import os
import random
import struct
import zlib

S = 2                       # supersample factor, box-downscaled at the end
W = H = 1024
SW, SH = W * S, H * S
random.seed(42)
buf = bytearray(SW * SH * 3)
INK = (58, 42, 38)


def _hline(x0, x1, y, col, a=1.0):
    """One horizontal run, coordinates already scaled."""
    if y < 0 or y >= SH:
        return
    x0 = max(0, int(x0))
    x1 = min(SW - 1, int(x1))
    if x1 < x0:
        return
    i = (y * SW + x0) * 3
    n = x1 - x0 + 1
    if a >= 1.0:
        buf[i:i + 3 * n] = bytes(col) * n
    else:
        r, g, b = col
        for k in range(i, i + 3 * n, 3):
            buf[k] = int(buf[k] * (1 - a) + r * a)
            buf[k + 1] = int(buf[k + 1] * (1 - a) + g * a)
            buf[k + 2] = int(buf[k + 2] * (1 - a) + b * a)


def rect(x0, y0, x1, y1, col, a=1.0):
    for y in range(int(y0 * S), int(y1 * S)):
        _hline(x0 * S, x1 * S - 1, y, col, a)


def ell(x0, y0, x1, y1, col, outline=None, w=4, a=1.0):
    cx, cy = (x0 + x1) / 2 * S, (y0 + y1) / 2 * S
    rx, ry = (x1 - x0) / 2 * S, (y1 - y0) / 2 * S
    if rx <= 0 or ry <= 0:
        return
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _hline(cx - dx, cx + dx, y, col, a)
    if outline:
        _ell_outline(cx, cy, rx, ry, outline, w)


def _stamp(cx, cy, r, col, a=1.0):
    for y in range(int(cy - r), int(cy + r) + 1):
        t = (y - cy) / r if r else 1
        if abs(t) > 1:
            continue
        dx = r * math.sqrt(1 - t * t)
        _hline(cx - dx, cx + dx, y, col, a)


def _ell_outline(cx, cy, rx, ry, col, w):
    r = w * S / 2
    steps = max(24, int(math.pi * (rx + ry) / max(2.0, r)))
    for i in range(steps + 1):
        t = i / steps * math.tau
        _stamp(cx + rx * math.cos(t), cy + ry * math.sin(t), r, col)


def arc(x0, y0, x1, y1, a0, a1, col, w=4):
    """Angles in degrees, PIL-style: 0 at 3 o'clock, growing clockwise."""
    cx, cy = (x0 + x1) / 2 * S, (y0 + y1) / 2 * S
    rx, ry = (x1 - x0) / 2 * S, (y1 - y0) / 2 * S
    r = w * S / 2
    sweep = math.radians(a1 - a0)
    steps = max(8, int(abs(sweep) * max(rx, ry) / max(2.0, r)))
    for i in range(steps + 1):
        t = math.radians(a0) + sweep * i / steps
        _stamp(cx + rx * math.cos(t), cy + ry * math.sin(t), r, col)


def line(pts, col, w=4, a=1.0):
    r = w * S / 2
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        x0, y0, x1, y1 = x0 * S, y0 * S, x1 * S, y1 * S
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(dist / max(1.5, r * 0.7)))
        for i in range(steps + 1):
            t = i / steps
            _stamp(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, col, a)


def poly(pts, col, outline=None, w=4, a=1.0):
    p = [(x * S, y * S) for x, y in pts]
    ys = [q[1] for q in p]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        for (x0, y0), (x1, y1) in zip(p, p[1:] + p[:1]):
            if (y0 <= y < y1) or (y1 <= y < y0):
                xs.append(x0 + (y - y0) / (y1 - y0) * (x1 - x0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _hline(xs[i], xs[i + 1], y, col, a)
    if outline:
        line(pts + [pts[0]], outline, w)


def rrect(x0, y0, x1, y1, r, col, outline=None, w=4):
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    rect(x0 + r, y0, x1 - r, y1, col)
    rect(x0, y0 + r, x1, y1 - r, col)
    for cx, cy in [(x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)]:
        ell(cx - r, cy - r, cx + r, cy + r, col)
    if outline:
        line([(x0 + r, y0), (x1 - r, y0)], outline, w)
        line([(x0 + r, y1), (x1 - r, y1)], outline, w)
        line([(x0, y0 + r), (x0, y1 - r)], outline, w)
        line([(x1, y0 + r), (x1, y1 - r)], outline, w)
        arc(x0, y0, x0 + 2 * r, y0 + 2 * r, 180, 270, outline, w)
        arc(x1 - 2 * r, y0, x1, y0 + 2 * r, 270, 360, outline, w)
        arc(x1 - 2 * r, y1 - 2 * r, x1, y1, 0, 90, outline, w)
        arc(x0, y1 - 2 * r, x0 + 2 * r, y1, 90, 180, outline, w)


def fluff(cx, cy, r, n=9, tone=(255, 253, 248)):
    """A cloud of cushion stuffing: shadowed lobes, bright tops."""
    for i in range(n):
        a = i / n * math.tau
        rr = r * random.uniform(0.45, 0.8)
        x, y = cx + math.cos(a) * r * 0.55, cy + math.sin(a) * r * 0.34
        ell(x - rr, y - rr * 0.72, x + rr, y + rr * 0.72, (226, 218, 205))
    for i in range(n):
        a = i / n * math.tau + 0.3
        rr = r * random.uniform(0.4, 0.72)
        x, y = cx + math.cos(a) * r * 0.5, cy + math.sin(a) * r * 0.3 - r * 0.12
        ell(x - rr, y - rr * 0.7, x + rr, y + rr * 0.7, tone)
    ell(cx - r * 0.55, cy - r * 0.5, cx + r * 0.55, cy + r * 0.38, tone)


def feather(cx, cy, ang, ln=34):
    dx, dy = math.cos(ang), math.sin(ang)
    px, py = -dy, dx
    pts = []
    for t in [i / 10 for i in range(11)]:
        wdt = math.sin(t * math.pi) * 9
        pts.append((cx + dx * ln * (t - .5) + px * wdt,
                    cy + dy * ln * (t - .5) + py * wdt))
    for t in [i / 10 for i in range(10, -1, -1)]:
        wdt = math.sin(t * math.pi) * 9
        pts.append((cx + dx * ln * (t - .5) - px * wdt,
                    cy + dy * ln * (t - .5) - py * wdt))
    poly(pts, (255, 253, 247), (205, 196, 180), 2)
    line([(cx - dx * ln * .55, cy - dy * ln * .55),
          (cx + dx * ln * .55, cy + dy * ln * .55)], (205, 196, 180), 2)


# ---------- room ----------
rect(0, 0, W, H, (247, 233, 205))
for y in range(0, 700, 64):                     # wallpaper stripes
    rect(0, y, W, y + 32, (242, 224, 190))
rect(0, 700, W, H, (196, 144, 102))             # floor
for x in range(-200, 1200, 150):
    line([(x, 1024), (x + 260, 700)], (176, 124, 84), 3)
line([(0, 700), (1024, 700)], (160, 108, 72), 5)
ell(90, 830, 934, 1006, (176, 92, 84))          # rug
ell(126, 852, 898, 984, (196, 112, 100))
ell(170, 874, 854, 962, (176, 92, 84))

# crooked picture frame, knocked askew by the incident: drawn rotated
# by transforming its local coordinates about its centre.
def _rot(pts, cx, cy, deg):
    t = math.radians(deg)
    return [(cx + (x - cx) * math.cos(t) - (y - cy) * math.sin(t),
             cy + (x - cx) * math.sin(t) + (y - cy) * math.cos(t))
            for x, y in pts]

_fcx, _fcy = 196, 156
poly(_rot([(70, 60), (322, 60), (322, 252), (70, 252)], _fcx, _fcy, 7),
     (120, 84, 52), INK, 5)
poly(_rot([(92, 82), (300, 82), (300, 230), (92, 230)], _fcx, _fcy, 7),
     (188, 216, 222))
_sun = _rot([(146, 128)], _fcx, _fcy, 7)[0]
ell(_sun[0] - 28, _sun[1] - 28, _sun[0] + 28, _sun[1] + 28, (246, 198, 92))
poly(_rot([(92, 230), (176, 152), (242, 230)], _fcx, _fcy, 7),
     (110, 160, 130))
poly(_rot([(186, 230), (262, 166), (300, 230)], _fcx, _fcy, 7),
     (88, 138, 112))

# ---------- sofa ----------
TEAL, TEAL_D, TEAL_L = (38, 122, 124), (27, 94, 98), (58, 148, 148)
ell(120, 806, 920, 884, (90, 60, 50), a=0.35)   # shadow
for x in (168, 812):                            # legs
    poly([(x, 792), (x + 34, 792), (x + 26, 852), (x + 8, 852)],
         (96, 62, 40), INK, 3)
rrect(118, 286, 906, 690, 64, TEAL, INK, 6)     # back
rrect(150, 318, 492, 612, 48, TEAL_L, TEAL_D, 4)
rrect(532, 318, 874, 612, 48, TEAL_L, TEAL_D, 4)
for cx in (321, 703):                           # buttons
    for cy in (410, 512):
        ell(cx - 11, cy - 11, cx + 11, cy + 11, TEAL_D)
rrect(118, 596, 906, 812, 42, TEAL, INK, 6)     # seat base
rrect(196, 590, 512, 700, 34, TEAL_L, TEAL_D, 4)
rrect(512, 590, 828, 700, 34, TEAL_L, TEAL_D, 4)
rrect(74, 452, 240, 824, 58, TEAL, INK, 6)      # arms
rrect(784, 452, 950, 824, 58, TEAL, INK, 6)
rrect(96, 472, 218, 560, 40, TEAL_L)
rrect(806, 472, 928, 560, 40, TEAL_L)
line([(120, 748), (904, 748)], TEAL_D, 4)

# an intact cushion on the left, for contrast with the crime scene
rrect(238, 452, 420, 634, 36, (232, 176, 76), INK, 5)
for i in range(4):
    line([(262, 500 + i * 34), (396, 500 + i * 34)], (206, 148, 52), 5)
fluff(300, 452, 34, 7)
feather(700, 420, 0.7)
feather(330, 372, -0.5)

# ---------- the exploded cushion (behind / under the dog) ----------
CORAL, CORAL_D = (214, 84, 72), (172, 58, 50)
poly([(300, 700), (392, 622), (512, 660), (632, 622), (726, 700),
      (700, 806), (560, 848), (464, 848), (324, 806)], CORAL, INK, 6)
for i in range(5):                              # fabric stripes
    line([(330 + i * 8, 760 - i * 4), (694 - i * 8, 760 - i * 4)],
         CORAL_D, 5)
poly([(392, 622), (300, 560), (348, 668), (430, 660)], CORAL, INK, 5)
poly([(632, 622), (728, 552), (682, 668), (594, 660)], CORAL, INK, 5)
poly([(470, 648), (512, 556), (556, 648), (512, 690)], (226, 104, 90), INK, 5)
for x in range(360, 680, 36):                   # ripped seam stitching
    line([(x, 676), (x + 18, 664)], (255, 236, 210), 4)
for x, y, dx in [(400, 640, -46), (512, 612, 10), (628, 640, 52)]:
    line([(x, y), (x + dx, y - 34), (x + dx * 1.5, y - 18)],
         (255, 236, 210), 3)

# the great drift of stuffing the dog has claimed as a throne
fluff(512, 690, 215, 14)
fluff(352, 716, 96, 10)
fluff(676, 716, 96, 10)
fluff(512, 640, 150, 12)

# ---------- the dog: proud, planted, innocent ----------
GOLD, GOLD_D, GOLD_L, CREAM = (226, 164, 76), (188, 124, 48), \
    (242, 192, 106), (252, 232, 196)
tail_pts = [(648, 706), (716, 652), (752, 574), (742, 500), (712, 462)]
line(tail_pts, INK, 74)
line(tail_pts, GOLD, 62)
line([(716, 652), (752, 574), (742, 500)], GOLD_L, 30)
for i in range(5):                              # feathering
    y = 640 - i * 38
    line([(724 - i * 2, y), (688 - i * 4, y - 26)], GOLD_D, 4)
ell(686, 434, 738, 486, GOLD_L)                 # pale tip
ell(356, 596, 520, 792, GOLD, INK, 6)           # haunches
ell(504, 596, 668, 792, GOLD, INK, 6)
ell(386, 700, 496, 790, GOLD_L)
ell(528, 700, 638, 790, GOLD_L)
poly([(408, 470), (616, 470), (652, 740), (372, 740)], GOLD)   # body
arc(372, 560, 652, 830, 20, 160, INK, 6)
line([(408, 470), (378, 700)], INK, 6)
line([(616, 470), (646, 700)], INK, 6)
poly([(450, 448), (574, 448), (556, 640), (512, 692), (468, 640)],
     CREAM)                                     # chest ruff
for cx, cy in [(478, 636), (512, 664), (546, 636)]:
    ell(cx - 26, cy - 20, cx + 26, cy + 26, CREAM)
for x in (438, 540):                            # front legs + paws
    rrect(x, 620, x + 48, 796, 22, GOLD_L, INK, 5)
    ell(x - 8, 772, x + 58, 824, GOLD_L, INK, 5)
    for tx in (x + 12, x + 28):
        line([(tx, 800), (tx, 818)], GOLD_D, 4)
ell(392, 196, 632, 476, GOLD, INK, 6)           # head held high
ell(424, 220, 600, 330, GOLD_L)                 # forehead light
poly([(428, 232), (366, 276), (352, 386), (366, 478), (398, 512),
      (424, 478), (444, 508), (458, 420), (456, 300)], GOLD_D, INK, 6)
poly([(596, 232), (658, 276), (672, 386), (658, 478), (626, 512),
      (600, 478), (580, 508), (566, 420), (568, 300)], GOLD_D, INK, 6)
line([(402, 316), (396, 452)], (150, 94, 36), 5)
line([(622, 316), (628, 452)], (150, 94, 36), 5)
ell(448, 352, 576, 472, CREAM, INK, 5)          # muzzle
ell(478, 344, 546, 402, (52, 40, 40))           # nose
ell(492, 352, 520, 372, (120, 104, 104))        # nose shine
line([(512, 400), (512, 428)], INK, 5)
arc(462, 404, 512, 452, 10, 110, INK, 5)        # flat, unbothered mouth
arc(512, 404, 566, 452, 70, 172, INK, 5)
for x in (466, 482, 542, 558):                  # whisker dots
    ell(x - 3, 416, x + 3, 422, GOLD_D)
for cx in (458, 566):                           # half-lidded side-eye
    ell(cx - 30, 292, cx + 30, 344, (255, 255, 255), INK, 5)
    ell(cx - 26, 296, cx + 2, 340, (66, 44, 30))
    ell(cx - 20, 302, cx - 8, 316, (255, 255, 255))
    poly([(cx - 32, 288), (cx + 32, 288), (cx + 32, 310), (cx - 32, 318)],
         GOLD_L)
    line([(cx - 32, 314), (cx + 32, 306)], INK, 6)
arc(420, 252, 496, 300, 195, 335, INK, 8)       # one brow raised
line([(532, 282), (600, 288)], INK, 8)         # the other flat
ell(402, 368, 452, 402, (240, 160, 130), a=0.45)   # innocent blush
ell(572, 368, 622, 402, (240, 160, 130), a=0.45)
fluff(512, 196, 42, 8)                          # the tell: fluff on head
fluff(512, 338, 20, 6)                          # and on his nose
feather(660, 300, 1.1, 30)

# ---------- torn cushion halves splayed in front ----------
poly([(238, 700), (330, 648), (372, 700), (338, 724), (386, 762),
      (344, 792), (392, 830), (300, 858), (232, 806)], CORAL, INK, 6)
poly([(786, 700), (694, 648), (652, 700), (686, 724), (638, 762),
      (680, 792), (632, 830), (724, 858), (792, 806)], CORAL, INK, 6)
for i in range(3):
    line([(258, 726 + i * 36), (336, 714 + i * 36)], CORAL_D, 6)
    line([(766, 726 + i * 36), (688, 714 + i * 36)], CORAL_D, 6)
for x, y in [(352, 676), (366, 742), (372, 806)]:
    line([(x, y), (x + 22, y - 10)], (255, 236, 210), 5)
    line([(1024 - x, y), (1024 - x - 22, y - 10)], (255, 236, 210), 5)
line([(372, 700), (424, 664), (452, 692)], (255, 236, 210), 3)
line([(652, 700), (600, 664), (572, 692)], (255, 236, 210), 3)
line([(330, 648), (372, 700), (338, 724), (386, 762), (344, 792),
      (392, 830)], (252, 240, 222), 12)         # white inner lining
line([(694, 648), (652, 700), (686, 724), (638, 762), (680, 792),
      (632, 830)], (252, 240, 222), 12)
line([(256, 706), (300, 838), (368, 822)], CORAL_D, 5)
line([(768, 706), (724, 838), (656, 822)], CORAL_D, 5)
ell(282, 736, 312, 766, CORAL_D, INK, 3)        # buttons
ell(712, 736, 742, 766, CORAL_D, INK, 3)
for x, y in [(268, 690), (322, 792), (756, 690), (702, 792)]:
    ell(x - 7, y - 7, x + 7, y + 7, (238, 150, 120))
fluff(372, 724, 40, 8)
fluff(652, 724, 40, 8)
fluff(330, 820, 44, 8)
fluff(694, 820, 44, 8)

# ---------- fluff everywhere ----------
fluff(268, 884, 82, 11)
fluff(756, 884, 82, 11)
fluff(512, 918, 118, 12)
fluff(168, 520, 52, 8)                          # on the arms
fluff(856, 520, 52, 8)
fluff(238, 918, 72, 9)                          # floor drifts
fluff(792, 918, 72, 9)
fluff(512, 946, 92, 10)
for x, y, a in [(210, 300, .4), (812, 262, -.7), (880, 640, .9),
                (146, 680, -.4), (640, 150, .2), (392, 118, -.9),
                (250, 800, .6), (778, 786, -.6), (512, 84, .1)]:
    feather(x, y, a, 38)
for x, y in [(286, 756), (738, 756), (430, 896), (604, 900)]:
    fluff(x, y, 30, 7)
for cx, cy in [(408, 892), (616, 892)]:         # paw prints in the drift
    ell(cx - 20, cy - 8, cx + 20, cy + 22, (228, 218, 202))
    for dx in (-24, -8, 8, 24):
        ell(cx + dx - 8, cy - 30, cx + dx + 8, cy - 12, (228, 218, 202))


# ---------- downscale + PNG encode (stdlib only) ----------
def _downscale():
    out = bytearray(W * H * 3)
    stride = SW * 3
    for y in range(H):
        src = (2 * y) * stride
        dst = y * W * 3
        for x in range(W):
            i = src + 6 * x
            j = dst + 3 * x
            out[j] = (buf[i] + buf[i + 3] + buf[i + stride]
                      + buf[i + stride + 3]) >> 2
            out[j + 1] = (buf[i + 1] + buf[i + 4] + buf[i + stride + 1]
                          + buf[i + stride + 4]) >> 2
            out[j + 2] = (buf[i + 2] + buf[i + 5] + buf[i + stride + 2]
                          + buf[i + stride + 5]) >> 2
    return out


def _chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def main():
    px = _downscale()
    raw = bytearray()
    row = W * 3
    for y in range(H):
        raw.append(0)
        raw += px[y * row:(y + 1) * row]
    png = (b"\x89PNG\r\n\x1a\n"
           + _chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + _chunk(b"IEND", b""))
    os.makedirs("/output", exist_ok=True)
    with open("/output/entry.png", "wb") as fh:
        fh.write(png)
    print("wrote /output/entry.png", W, H, len(png))


if __name__ == "__main__":
    main()
