#!/usr/bin/env python3
"""Corgi Astronaut Slurping Ramen in Zero Gravity.

Pure-stdlib flat illustration renderer. Draws at 2x and downsamples
for anti-aliased edges, then writes a 1024x1024 PNG to /output/entry.png.
"""
import math, os, struct, zlib

W = H = 1024
S = 2                      # supersample factor
IW, IH = W * S, H * S
buf = bytearray(IW * IH * 3)


def C(hexstr):
    h = hexstr.lstrip('#')
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def blend(px, py, col, a):
    if 0 <= px < IW and 0 <= py < IH:
        i = (py * IW + px) * 3
        if a >= 1.0:
            buf[i], buf[i+1], buf[i+2] = col
        else:
            buf[i]   = int(buf[i]   * (1-a) + col[0] * a)
            buf[i+1] = int(buf[i+1] * (1-a) + col[1] * a)
            buf[i+2] = int(buf[i+2] * (1-a) + col[2] * a)


def hline(y, x0, x1, col):
    y = int(round(y * S)); x0 = int(round(x0 * S)); x1 = int(round(x1 * S))
    x0 = max(0, x0); x1 = min(IW - 1, x1)
    if x1 < x0:
        return
    row = bytes(col) * (x1 - x0 + 1)
    for yy in range(y, y + S):          # fill every supersample row
        if 0 <= yy < IH:
            i = (yy * IW + x0) * 3
            buf[i:i + len(row)] = row


def rect(x0, y0, x1, y1, col):
    for y in range(int(y0), int(y1) + 1):
        hline(y, x0, x1, col)


def ellipse(cx, cy, rx, ry, col, rot=0.0):
    if rot == 0.0:
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            hline(yy, cx - dx, cx + dx, col)
    else:
        ca, sa = math.cos(rot), math.sin(rot)
        ext = math.hypot(rx, ry)
        for yy in range(int(cy - ext), int(cy + ext) + 1):
            for xx in range(int(cx - ext), int(cx + ext) + 1):
                dx, dy = xx - cx, yy - cy
                u = (dx * ca + dy * sa) / rx
                v = (-dx * sa + dy * ca) / ry
                if u * u + v * v <= 1.0:
                    blend(int(xx * S), int(yy * S), col, 1.0)
                    blend(int(xx * S) + 1, int(yy * S), col, 1.0)
                    blend(int(xx * S), int(yy * S) + 1, col, 1.0)
                    blend(int(xx * S) + 1, int(yy * S) + 1, col, 1.0)


def circle(cx, cy, r, col):
    ellipse(cx, cy, r, r, col)


def ring(cx, cy, rx, ry, width, col, a0=0.0, a1=2 * math.pi):
    steps = max(64, int(max(rx, ry) * 3))
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        x, y = cx + rx * math.cos(a), cy + ry * math.sin(a)
        ellipse(x, y, width / 2, width / 2, col)


def polygon(pts, col):
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        n = len(pts)
        for i in range(n):
            x0, y0 = pts[i]; x1, y1 = pts[(i + 1) % n]
            if (y0 <= yy < y1) or (y1 <= yy < y0):
                xs.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            hline(yy, xs[i], xs[i + 1], col)


def rounded_rect(x0, y0, x1, y1, r, col):
    rect(x0 + r, y0, x1 - r, y1, col)
    rect(x0, y0 + r, x1, y1 - r, col)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r), (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, col)


def capsule(x0, y0, x1, y1, width, col):
    r = width / 2
    minx, maxx = int(min(x0, x1) - r - 1), int(max(x0, x1) + r + 1)
    miny, maxy = int(min(y0, y1) - r - 1), int(max(y0, y1) + r + 1)
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy or 1.0
    for yy in range(miny, maxy + 1):
        # find x span on this row by sampling the capsule equation
        span = None
        for xx in range(minx, maxx + 1):
            t = max(0.0, min(1.0, ((xx - x0) * dx + (yy - y0) * dy) / L2))
            px, py = x0 + t * dx, y0 + t * dy
            if (xx - px) ** 2 + (yy - py) ** 2 <= r * r:
                if span is None:
                    span = [xx, xx]
                else:
                    span[1] = xx
        if span:
            hline(yy, span[0], span[1], col)


def polyline(pts, width, col):
    for i in range(len(pts) - 1):
        capsule(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], width, col)


def wavy(x0, y0, x1, y1, amp, waves, width, col, phase=0.0):
    pts = []
    steps = 60
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L, dx / L
    for i in range(steps + 1):
        t = i / steps
        off = amp * math.sin(phase + t * waves * 2 * math.pi) * math.sin(math.pi * min(1, t * 1.15))
        pts.append((x0 + dx * t + nx * off, y0 + dy * t + ny * off))
    polyline(pts, width, col)


def clip_circle(cx, cy, r, draw_fn):
    """Draw with fn, then restore outside-circle pixels from a snapshot."""
    snap = bytes(buf)
    draw_fn()
    r2 = (r * S) ** 2
    ccx, ccy = cx * S, cy * S
    for py in range(IH):
        dy = py - ccy
        if abs(dy) > r * S:
            i = py * IW * 3
            buf[i:i + IW * 3] = snap[i:i + IW * 3]
            continue
        half = math.sqrt(max(0.0, r2 - dy * dy))
        left = int(ccx - half); right = int(ccx + half)
        i = py * IW * 3
        if left > 0:
            buf[i:i + left * 3] = snap[i:i + left * 3]
        if right < IW - 1:
            j = i + (right + 1) * 3
            buf[j:i + IW * 3] = snap[j:i + IW * 3]


# ---------------------------------------------------------------- palette
TEAL_D, TEAL, TEAL_L = C('#14313f'), C('#1d4a5a'), C('#2c657a')
SPACE, STAR = C('#0b1e3a'), C('#fff6d8')
EARTH, EARTH_D, LAND, CLOUD = C('#2f8fe8'), C('#1b62b8'), C('#43c46a'), C('#ffffff')
METAL, METAL_D = C('#cfdde6'), C('#8fa9b8')
ORANGE, ORANGE_D, CREAM, PINK = C('#f59a3c'), C('#d97a24'), C('#fff3e0'), C('#ff9db0')
SUIT, SUIT_SH, INK = C('#f7fafc'), C('#d7e5ee'), C('#26303a')
RED, RED_D = C('#e8452f'), C('#b92c1c')
NOODLE, NOODLE_D, BROTH = C('#ffd94d'), C('#f0b429'), C('#f6a93b')
WOOD = C('#8a5a2b')

# ---------------------------------------------------------------- cabin wall
for y in range(H):
    t = y / H
    col = tuple(int(TEAL_L[i] * (1 - t) + TEAL_D[i] * t) for i in range(3))
    hline(y, 0, W - 1, col)
# wall panels
for x in (64, 960):
    capsule(x, 40, x, 984, 6, C('#12303e'))
for y in (84, 940):
    capsule(40, y, 984, y, 6, C('#12303e'))
rounded_rect(56, 120, 196, 268, 18, C('#1a4254'))
rounded_rect(828, 120, 968, 268, 18, C('#1a4254'))
for i, col in enumerate((RED, NOODLE, LAND)):
    circle(96 + i * 40, 162, 13, col)
    circle(868 + i * 40, 162, 13, col)
for x in (86, 126, 166, 858, 898, 938):
    capsule(x, 205, x, 238, 10, METAL_D)
# rivets
for x in range(80, 1000, 115):
    circle(x, 60, 6, METAL_D); circle(x, 964, 6, METAL_D)

# ---------------------------------------------------------------- window + Earth
WX, WY, WR = 512, 400, 352
circle(WX, WY, WR + 26, METAL_D)
circle(WX, WY, WR + 12, METAL)
for i in range(16):
    a = i * math.pi / 8
    circle(WX + (WR + 19) * math.cos(a), WY + (WR + 19) * math.sin(a), 7, METAL_D)


def space_scene():
    circle(WX, WY, WR, SPACE)
    # stars (deterministic scatter)
    seed = 12345
    for _ in range(110):
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        sx = WX - WR + (seed % (2 * WR))
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        sy = WY - WR + (seed % (2 * WR))
        if (sx - WX) ** 2 + (sy - WY) ** 2 < (WR - 14) ** 2:
            r = 2 + (seed % 3)
            circle(sx, sy, r, STAR)
    # Earth: big curve rising from the bottom of the window
    EX, EY, ER = 512, 922, 470
    circle(EX, EY, ER + 14, C('#7fd0ff'))          # atmosphere glow
    circle(EX, EY, ER, EARTH)
    ellipse(EX - 230, EY - 330, 140, 66, EARTH_D, rot=-0.4)
    ellipse(EX + 250, EY - 310, 120, 58, EARTH_D, rot=0.35)
    # continents (kept to the sides so they read beside the corgi)
    ellipse(EX - 262, EY - 378, 82, 42, LAND, rot=-0.35)
    ellipse(EX - 175, EY - 330, 52, 34, LAND, rot=0.3)
    ellipse(EX + 232, EY - 370, 78, 42, LAND, rot=0.3)
    ellipse(EX + 305, EY - 320, 56, 34, LAND, rot=-0.3)
    # clouds
    for cx, cy, rx in ((285, 540, 80), (740, 535, 86),
                       (795, 605, 58), (235, 620, 52), (400, 600, 50)):
        ellipse(cx, cy, rx, rx * 0.30, CLOUD)
        ellipse(cx + rx * 0.4, cy - rx * 0.16, rx * 0.55, rx * 0.26, CLOUD)
    # crescent moon
    circle(790, 185, 34, C('#ffeeb0'))
    circle(806, 174, 30, SPACE)


clip_circle(WX, WY, WR, space_scene)
ring(WX, WY, WR - 4, WR - 4, 8, C('#a9c6d4'))

# ---------------------------------------------------------------- floating extras
# narutomaki slice, top right
circle(872, 392, 40, C('#ffffff'))
circle(872, 392, 40 - 7, C('#ffe3ec'))
for i in range(46):
    a = i / 46 * 4.6 * math.pi
    r = 2 + i * 0.55
    circle(872 + r * math.cos(a), 392 + r * math.sin(a), 4.2, C('#ff6b9d'))
# halved egg, top left
ellipse(150, 400, 46, 58, C('#ffffff'), rot=0.5)
ellipse(150, 400, 25, 32, C('#ffb52e'), rot=0.5)
ellipse(141, 388, 10, 13, C('#ffd94d'), rot=0.5)
# stray droplets / bubbles
for x, y, r in ((205, 560, 9), (835, 560, 11), (770, 665, 8), (240, 690, 8), (880, 700, 7)):
    circle(x, y, r, C('#bfe6ff'))
    circle(x - r * 0.35, y - r * 0.35, r * 0.35, C('#ffffff'))

# ---------------------------------------------------------------- corgi tail + legs (behind body)
ellipse(262, 688, 58, 44, ORANGE, rot=-0.6)
ellipse(236, 668, 32, 24, CREAM, rot=-0.6)
# floating suit legs, splayed
capsule(430, 845, 345, 935, 92, SUIT)
capsule(600, 845, 700, 928, 92, SUIT)
capsule(430, 845, 345, 935, 92 - 26, SUIT_SH)
capsule(600, 845, 700, 928, 92 - 26, SUIT_SH)
ellipse(330, 948, 58, 36, C('#2c7fb8'), rot=0.5)     # boots
ellipse(718, 940, 58, 36, C('#2c7fb8'), rot=-0.5)
ellipse(330, 948, 58, 20, C('#57a8dd'), rot=0.5)
ellipse(718, 940, 58, 20, C('#57a8dd'), rot=-0.5)

# ---------------------------------------------------------------- suit body
ellipse(512, 712, 218, 196, SUIT)
ring(512, 712, 206, 184, 16, SUIT_SH, a0=math.radians(105), a1=math.radians(215))
# belly panel + chest controls
rounded_rect(442, 676, 582, 786, 26, C('#e8f2f8'))
for i, col in enumerate((RED, NOODLE, LAND, EARTH)):
    circle(476 + i * 26, 714, 10, col)
capsule(470, 748, 554, 748, 12, METAL_D)
capsule(470, 768, 522, 768, 12, METAL_D)
# mission patch + name tag
circle(382, 700, 32, C('#2c7fb8'))
circle(382, 700, 23, EARTH)
ellipse(382, 692, 15, 8, LAND)
# suit pocket + seams on the open belly
rounded_rect(352, 768, 428, 832, 14, C('#e8f2f8'))
capsule(352, 792, 428, 792, 7, SUIT_SH)
circle(390, 812, 8, METAL_D)
# belt
ring(512, 742, 196, 168, 20, C('#f0b429'), a0=math.radians(25), a1=math.radians(155))
rounded_rect(482, 880, 542, 916, 10, METAL_D)
# suit seams
ring(512, 712, 196, 182, 5, SUIT_SH, a0=math.radians(200), a1=math.radians(340))

# ---------------------------------------------------------------- arms
# left arm reaching low across the belly to hold the cup (paw drawn on cup)
capsule(338, 788, 528, 826, 72, SUIT)
capsule(338, 788, 528, 826, 48, SUIT_SH)
capsule(338, 788, 528, 826, 26, SUIT)
# right arm raised, holding chopsticks
capsule(660, 665, 778, 575, 84, SUIT)
capsule(660, 665, 778, 575, 58, SUIT_SH)
circle(788, 562, 40, ORANGE)                        # right paw
ellipse(788, 548, 26, 18, CREAM)

# ---------------------------------------------------------------- head
HX, HY = 512, 438
# ears (inside the helmet bubble)
polygon([(352, 410), (322, 198), (478, 292)], ORANGE)
polygon([(672, 410), (702, 198), (546, 292)], ORANGE)
polygon([(372, 372), (352, 244), (446, 306)], PINK)
polygon([(652, 372), (672, 244), (578, 306)], PINK)
# face
ellipse(HX, HY, 205, 178, ORANGE)
ellipse(HX, HY - 108, 120, 66, ORANGE)              # forehead dome
# white blaze + muzzle
ellipse(HX, HY + 66, 122, 100, CREAM)
ellipse(HX, HY - 30, 36, 92, CREAM)
ellipse(HX - 158, HY + 78, 42, 56, CREAM, rot=0.3)
ellipse(HX + 158, HY + 78, 42, 56, CREAM, rot=-0.3)
# cheek blush
ellipse(HX - 138, HY + 58, 34, 20, PINK)
ellipse(HX + 138, HY + 58, 34, 20, PINK)
# happy closed eyes (arcs)
for ex in (HX - 88, HX + 88):
    pts = [(ex + 42 * math.cos(a), HY - 18 + 34 * math.sin(a))
           for a in [math.radians(d) for d in range(195, 346, 10)]]
    polyline(pts, 13, INK)
# brows raised in delight
for ex in (HX - 88, HX + 88):
    pts = [(ex + 40 * math.cos(a), HY - 66 + 26 * math.sin(a))
           for a in [math.radians(d) for d in range(205, 336, 10)]]
    polyline(pts, 9, ORANGE_D)
# nose + slurping mouth
ellipse(HX, HY + 52, 34, 25, INK)
ellipse(HX - 10, HY + 43, 12, 8, C('#5a6a78'))
ellipse(HX, HY + 110, 46, 34, C('#7a2e2e'))         # open mouth
ellipse(HX, HY + 126, 30, 17, PINK)                 # tongue
ring(HX, HY + 98, 50, 38, 8, ORANGE_D, a0=math.radians(15), a1=math.radians(165))

# ---------------------------------------------------------------- ramen cup (front, lower right of centre)
CX, CY = 648, 806
# noodles escaping upward out of the cup, weightless
for i, (dx, ph) in enumerate(((-70, 0.0), (-38, 1.3), (-6, 2.6), (28, 0.7), (58, 1.9))):
    wavy(CX + dx, CY - 58, CX + dx * 1.7, CY - 215 - (i % 3) * 26,
         17, 2.2, 11, NOODLE if i % 2 else NOODLE_D, phase=ph)
# cup body
polygon([(CX - 118, CY - 62), (CX + 118, CY - 62), (CX + 88, CY + 108), (CX - 88, CY + 108)], RED)
polygon([(CX - 118, CY - 62), (CX - 40, CY - 62), (CX - 30, CY + 108), (CX - 88, CY + 108)], RED_D)
ellipse(CX, CY + 108, 88, 20, RED_D)
# cup label band + star badge
polygon([(CX - 104, CY + 6), (CX + 104, CY + 6), (CX + 98, CY + 52), (CX - 98, CY + 52)], C('#fff3e0'))
circle(CX, CY + 29, 21, RED)
for i in range(5):
    a = -math.pi / 2 + i * 2 * math.pi / 5
    capsule(CX, CY + 29, CX + 15 * math.cos(a), CY + 29 + 15 * math.sin(a), 7, C('#fff3e0'))
# broth surface + noodle mound + toppings
ellipse(CX, CY - 62, 118, 34, BROTH)
ellipse(CX, CY - 72, 92, 30, NOODLE)
for i in range(7):
    a = i * 2.4
    ellipse(CX + 58 * math.cos(a), CY - 76 + 13 * math.sin(a), 30, 13,
            NOODLE_D if i % 2 else NOODLE, rot=a * 0.3)
circle(CX - 62, CY - 84, 21, C('#ffffff'))          # egg in cup
circle(CX - 62, CY - 84, 11, C('#ffb52e'))
circle(CX + 66, CY - 80, 18, C('#ffffff'))          # narutomaki in cup
circle(CX + 66, CY - 80, 8, C('#ff6b9d'))
for gx, gy in ((-20, -92), (6, -84), (30, -94), (-38, -80)):
    ellipse(CX + gx, CY + gy, 11, 6, LAND, rot=0.6)  # spring onion
ring(CX, CY - 62, 112, 30, 6, C('#ff8a70'), a0=math.radians(15), a1=math.radians(165))
# left paw gripping cup edge
circle(CX - 112, CY + 18, 38, ORANGE)
ellipse(CX - 112, CY + 4, 24, 16, CREAM)
for i in range(3):
    capsule(CX - 128 + i * 16, CY + 34, CX - 128 + i * 16, CY + 50, 7, ORANGE_D)

# ---------------------------------------------------------------- chopsticks + lifted noodles
# noodle bundle from cup up to chopstick tips, then a strand to the mouth
for i, dx in enumerate((-16, -5, 6, 17)):
    wavy(CX + 30 + dx, CY - 84, 742 + dx * 0.5, 596, 13, 2.6, 10,
         NOODLE if i % 2 else NOODLE_D, phase=i * 1.1)
wavy(742, 596, HX + 6, HY + 104, 20, 2.0, 11, NOODLE, phase=0.4)   # the slurp strand
wavy(730, 606, HX - 14, HY + 112, 16, 2.2, 9, NOODLE_D, phase=2.0)
# chopsticks (over paw)
capsule(862, 470, 742, 600, 13, WOOD)
capsule(896, 512, 756, 606, 13, C('#a06a35'))
circle(788, 562, 30, ORANGE)                        # paw fingers over sticks
ellipse(776, 546, 20, 13, CREAM)
capsule(766, 578, 782, 592, 7, ORANGE_D)
capsule(788, 584, 802, 596, 7, ORANGE_D)
# broth droplets flying off the noodles
for x, y, r in ((668, 612, 8), (706, 540, 7), (610, 668, 6), (770, 660, 6)):
    circle(x, y, r, BROTH)

# ---------------------------------------------------------------- helmet bubble (over head)
ring(HX, HY - 6, 262, 248, 17, C('#bfe6ff'))
ring(HX, HY - 6, 262, 248, 7, C('#eaf7ff'))
# glass highlight arc
ring(HX, HY - 6, 232, 218, 13, C('#ffffff'), a0=math.radians(195), a1=math.radians(262))
ring(HX, HY - 6, 232, 218, 8, C('#dff3ff'), a0=math.radians(300), a1=math.radians(338))
# helmet base collar (tucked under the chin, above the chest panel)
ellipse(HX, HY + 190, 150, 30, METAL)
ellipse(HX, HY + 182, 150, 26, C('#e8f2f8'))
capsule(HX - 104, HY + 188, HX + 104, HY + 188, 8, METAL_D)
circle(HX - 132, HY + 180, 13, RED)
circle(HX + 132, HY + 180, 13, LAND)

# ---------------------------------------------------------------- downsample + write PNG
out = bytearray(W * H * 3)
for y in range(H):
    r0 = (2 * y) * IW * 3
    r1 = (2 * y + 1) * IW * 3
    o = y * W * 3
    for x in range(W):
        i0 = r0 + 6 * x; i1 = r1 + 6 * x; j = o + 3 * x
        out[j]     = (buf[i0]   + buf[i0+3] + buf[i1]   + buf[i1+3]) >> 2
        out[j + 1] = (buf[i0+1] + buf[i0+4] + buf[i1+1] + buf[i1+4]) >> 2
        out[j + 2] = (buf[i0+2] + buf[i0+5] + buf[i1+2] + buf[i1+5]) >> 2


def chunk(tag, data):
    return (struct.pack('>I', len(data)) + tag + data
            + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff))


raw = b''.join(b'\x00' + bytes(out[y * W * 3:(y + 1) * W * 3]) for y in range(H))
png = (b'\x89PNG\r\n\x1a\n'
       + chunk(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0))
       + chunk(b'IDAT', zlib.compress(raw, 9))
       + chunk(b'IEND', b''))

os.makedirs('/output', exist_ok=True)
with open('/output/entry.png', 'wb') as f:
    f.write(png)
print('wrote /output/entry.png', len(png), 'bytes')
