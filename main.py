#!/usr/bin/env python3
"""No Comment: a golden retriever holds a press conference in exploded fluff.

Pure standard library. Draws at 2048x2048 and box-downsamples to 1024x1024
for smooth editorial-cartoon edges. Deterministic, no network.
"""
import math
import os
import struct
import zlib

S = 2            # supersample factor
W = 1024 * S
H = 1024 * S
px = bytearray(W * H * 3)

# Limited punchy palette
CREAM = (246, 231, 199)
WALL = (238, 214, 172)
FLOOR = (176, 112, 74)
FLOOR_D = (150, 92, 58)
TEAL = (28, 122, 126)
TEAL_D = (18, 92, 98)
TEAL_L = (52, 152, 154)
GOLD = (232, 164, 62)
GOLD_D = (196, 122, 38)
GOLD_L = (250, 198, 102)
CREAM_FUR = (252, 231, 184)
INK = (43, 32, 28)
WHITE = (255, 253, 248)
FLUFF_SH = (214, 220, 226)
RED = (214, 48, 49)
BLUE = (38, 84, 180)
YELLOW = (245, 183, 49)
PINK = (232, 120, 130)


def put(x, y, c):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        px[i:i + 3] = bytes(c)


def rect(x0, y0, x1, y1, c):
    x0, y0, x1, y1 = int(x0 * S), int(y0 * S), int(x1 * S), int(y1 * S)
    row = bytes(c) * max(0, x1 - x0)
    for y in range(max(0, y0), min(H, y1)):
        i = (y * W + max(0, x0)) * 3
        px[i:i + len(row)] = row


def ellipse(cx, cy, rx, ry, c):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    for y in range(int(cy - ry), int(cy + ry) + 1):
        if y < 0 or y >= H:
            continue
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        x0, x1 = max(0, int(cx - dx)), min(W, int(cx + dx))
        i = (y * W + x0) * 3
        px[i:i + (x1 - x0) * 3] = bytes(c) * (x1 - x0)


def circle(cx, cy, r, c):
    ellipse(cx, cy, r, r, c)


def poly(pts, c):
    pts = [(x * S, y * S) for x, y in pts]
    ys = [p[1] for p in pts]
    for y in range(max(0, int(min(ys))), min(H, int(max(ys)) + 1)):
        nodes = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            x0, x1 = max(0, int(nodes[i])), min(W, int(nodes[i + 1]))
            if x1 > x0:
                j = (y * W + x0) * 3
                px[j:j + (x1 - x0) * 3] = bytes(c) * (x1 - x0)


def line(x1, y1, x2, y2, w, c):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * S))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, c)


def arc(cx, cy, rx, ry, a0, a1, w, c):
    steps = 90
    prev = None
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], w, c)
        prev = p


def rrect(x0, y0, x1, y1, r, c):
    rect(x0 + r, y0, x1 - r, y1, c)
    rect(x0, y0 + r, x1, y1 - r, c)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, c)


def outline_ellipse(cx, cy, rx, ry, w, c):
    arc(cx, cy, rx, ry, 0, 360, w, c)


# Tiny 5x7 bitmap font, only the letters the speech bubble needs.
FONT = {
    'N': ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    'O': ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    'C': ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    'M': ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    'E': ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    'T': ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    '.': ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    ' ': ["00000"] * 7,
}


def text(x, y, s, scale, c):
    cx = x
    for ch in s:
        glyph = FONT[ch]
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == '1':
                    rect(cx + gx * scale, y + gy * scale,
                         cx + (gx + 1) * scale, y + (gy + 1) * scale, c)
        cx += 6 * scale


def fluff(cx, cy, s, seed=0):
    """One cloud of cushion stuffing: shadow lobes, white lobes, ink flecks."""
    lobes = [(-0.55, 0.12, 0.42), (-0.18, -0.22, 0.5), (0.28, -0.18, 0.46),
             (0.6, 0.14, 0.4), (0.05, 0.22, 0.48)]
    for dx, dy, r in lobes:
        circle(cx + dx * s, cy + dy * s + s * 0.09, r * s, FLUFF_SH)
    for dx, dy, r in lobes:
        circle(cx + dx * s, cy + dy * s, r * s, WHITE)
    # a few curl marks so it reads as stuffing, not snow
    arc(cx - 0.15 * s, cy, 0.16 * s, 0.11 * s, 200, 480, max(2.5, s * 0.045), FLUFF_SH)
    arc(cx + 0.3 * s, cy + 0.12 * s, 0.13 * s, 0.09 * s, 180, 450, max(2.5, s * 0.045), FLUFF_SH)


def mic(x, y, ang_deg, foam, flag):
    """A reporter's microphone thrust in from the foreground toward the dog.
    (x, y) is the foam head centre; ang points from handle to head."""
    a = math.radians(ang_deg)
    ux, uy = math.cos(a), math.sin(a)      # toward head
    vx, vy = -uy, ux                       # perpendicular
    # handle: long dark bar trailing away from the head, off-frame
    hx, hy = x - ux * 330, y - uy * 330
    poly([(hx + vx * 17, hy + vy * 17), (x - ux * 30 + vx * 17, y - uy * 30 + vy * 17),
          (x - ux * 30 - vx * 17, y - uy * 30 - vy * 17),
          (hx - vx * 17, hy - vy * 17)], INK)
    # white station flag cube below the foam
    fx, fy = x - ux * 78, y - uy * 78
    poly([(fx + vx * 44 - ux * 34, fy + vy * 44 - uy * 34),
          (fx + vx * 44 + ux * 34, fy + vy * 44 + uy * 34),
          (fx - vx * 44 + ux * 34, fy - vy * 44 + uy * 34),
          (fx - vx * 44 - ux * 34, fy - vy * 44 - uy * 34)], WHITE)
    # coloured stripe on the flag
    line(fx + vx * 44, fy + vy * 44, fx - vx * 44, fy - vy * 44, 20, flag)
    # foam windscreen head
    ellipse(x, y, 52, 62, foam)
    ellipse(x - 14, y - 18, 20, 26, tuple(min(255, v + 45) for v in foam))


def scene():
    # --- room ---
    rect(0, 0, 1024, 770, WALL)
    rect(0, 770, 1024, 1024, FLOOR)
    for i in range(6):  # floor boards
        line(0, 800 + i * 42, 1024, 800 + i * 42, 4, FLOOR_D)
    # tilted picture frame, knocked askew by the blast
    poly([(96, 84), (300, 58), (322, 232), (118, 258)], INK)
    poly([(112, 98), (288, 76), (306, 218), (130, 240)], CREAM)
    ellipse(208, 158, 62, 40, TEAL_L)          # the cushion, in happier days
    line(150, 158, 266, 158, 5, TEAL_D)
    circle(208, 158, 9, TEAL_D)

    # --- sofa ---
    rrect(84, 292, 940, 726, 74, INK)
    rrect(96, 304, 928, 714, 66, TEAL)
    line(374, 330, 374, 690, 7, TEAL_D)        # back cushion seams
    line(650, 330, 650, 690, 7, TEAL_D)
    rrect(140, 648, 884, 856, 40, INK)
    rrect(152, 658, 872, 846, 34, TEAL_D)      # seat base
    # left seat cushion, slid sideways and tilted
    poly([(168, 676), (428, 648), (452, 742), (192, 776)], INK)
    poly([(180, 682), (420, 656), (442, 734), (202, 766)], TEAL_L)
    # right seat cushion: burst shell with fabric flaps
    poly([(596, 652), (856, 676), (838, 780), (580, 748)], INK)
    poly([(606, 662), (844, 684), (828, 768), (592, 740)], TEAL_L)
    poly([(640, 668), (716, 700), (648, 736)], TEAL)       # torn flaps
    poly([(800, 684), (742, 716), (812, 752)], TEAL)
    poly([(716, 660), (770, 706), (700, 724)], TEAL_D)
    # jagged burst seam across the right cushion
    seam = [(612, 700), (656, 676), (688, 712), (724, 682), (758, 718),
            (792, 690), (826, 716)]
    for a, b in zip(seam, seam[1:]):
        line(a[0], a[1], b[0], b[1], 9, INK)
    # arms
    rrect(52, 512, 216, 842, 58, INK)
    rrect(64, 524, 204, 830, 50, TEAL)
    rrect(808, 512, 972, 842, 58, INK)
    rrect(820, 524, 960, 830, 50, TEAL)
    ellipse(134, 560, 58, 34, TEAL_L)
    ellipse(890, 560, 58, 34, TEAL_L)

    # --- the exploded cushion itself: two torn halves flanking the dog,
    # jagged ripped edges up, stuffing spilling over them ---
    poly([(176, 792), (188, 548), (248, 602), (292, 534), (340, 598),
          (388, 552), (406, 792)], INK)
    poly([(190, 782), (200, 566), (250, 616), (294, 554), (340, 614),
          (382, 572), (394, 782)], TEAL_L)
    poly([(618, 792), (636, 552), (684, 598), (732, 534), (776, 602),
          (824, 548), (848, 792)], INK)
    poly([(632, 782), (642, 572), (686, 614), (732, 554), (774, 616),
          (816, 566), (834, 782)], TEAL_L)
    for a, b in zip([(200, 566), (250, 616), (294, 554), (340, 614), (382, 572)],
                    [(250, 616), (294, 554), (340, 614), (382, 572), (394, 640)]):
        line(a[0], a[1], b[0], b[1], 8, INK)
    for a, b in zip([(642, 572), (686, 614), (732, 554), (774, 616), (816, 566)],
                    [(686, 614), (732, 554), (774, 616), (816, 566), (834, 640)]):
        line(a[0], a[1], b[0], b[1], 8, INK)

    # --- fluff drifts on the sofa, behind the dog ---
    fluff(268, 646, 96)
    fluff(756, 640, 100)
    fluff(512, 700, 190)
    fluff(372, 730, 120)
    fluff(660, 734, 120)

    # --- the defendant: golden retriever, sitting proudly ---
    # tail sweeping out to the right, tip buried in fluff
    arc(650, 780, 150, 74, -30, 130, 52, GOLD_D)
    arc(650, 780, 150, 74, -30, 130, 34, GOLD)
    # haunches and body
    ellipse(372, 742, 96, 118, GOLD_D)
    ellipse(652, 742, 96, 118, GOLD_D)
    ellipse(512, 628, 178, 198, GOLD)
    ellipse(512, 648, 104, 152, CREAM_FUR)     # chest
    # front legs planted straight, press-conference posture
    rrect(416, 668, 486, 842, 32, GOLD)
    rrect(538, 668, 608, 842, 32, GOLD)
    ellipse(451, 848, 52, 30, CREAM_FUR)       # paws
    ellipse(573, 848, 52, 30, CREAM_FUR)
    for px_ in (451, 573):
        line(px_ - 18, 834, px_ - 18, 856, 5, GOLD_D)
        line(px_ + 18, 834, px_ + 18, 856, 5, GOLD_D)
    # ears: long, darker, unmistakably retriever
    ellipse(372, 402, 58, 122, GOLD_D)
    ellipse(652, 402, 58, 122, GOLD_D)
    ellipse(380, 420, 34, 92, GOLD)
    ellipse(644, 420, 34, 92, GOLD)
    # head held high
    ellipse(512, 382, 156, 142, GOLD)
    ellipse(512, 330, 120, 84, GOLD_L)         # forehead light
    # muzzle
    ellipse(512, 462, 92, 64, CREAM_FUR)
    ellipse(512, 434, 38, 27, INK)             # nose
    ellipse(498, 424, 13, 8, WHITE)
    line(512, 460, 512, 482, 6, INK)
    arc(512, 472, 44, 26, 15, 150, 7, INK)     # small smug smirk
    # eyes serenely closed, brows raised: nothing happened
    arc(446, 372, 40, 24, 15, 165, 10, INK)
    arc(578, 372, 40, 24, 15, 165, 10, INK)
    arc(446, 330, 42, 20, 200, 340, 9, GOLD_D)  # raised brows
    arc(578, 330, 42, 20, 200, 340, 9, GOLD_D)
    ellipse(402, 448, 30, 17, PINK)            # cheek blush
    ellipse(622, 448, 30, 17, PINK)
    # red collar with a gold tag, dressed for the cameras
    arc(512, 486, 118, 66, 25, 155, 30, RED)
    circle(512, 556, 24, YELLOW)
    circle(512, 556, 24, YELLOW)
    outline_ellipse(512, 556, 24, 24, 5, GOLD_D)
    circle(512, 556, 7, GOLD_D)
    # evidence stuck to the accused: fluff wig, ear puff, chest puff
    fluff(512, 238, 104)
    fluff(646, 318, 62)
    fluff(430, 612, 66)
    fluff(612, 700, 58)

    # --- speech bubble: the whole statement ---
    poly([(700, 196), (606, 330), (764, 210)], INK)
    poly([(706, 192), (624, 316), (756, 204)], WHITE)
    rrect(596, 52, 986, 208, 44, INK)
    rrect(606, 62, 976, 198, 38, WHITE)
    text(648, 80, "NO", 8, INK)
    text(648, 146, "COMMENT.", 6, INK)

    # --- reporters' microphones thrust in from the foreground ---
    mic(196, 724, -52, RED, RED)
    mic(832, 714, -128, BLUE, BLUE)
    mic(322, 866, -72, YELLOW, RED)
    mic(706, 872, -108, RED, BLUE)
    mic(512, 936, -90, INK, YELLOW)

    # --- fluff everywhere else: floor drifts and airborne bits ---
    fluff(118, 946, 104)
    fluff(912, 952, 110)
    fluff(648, 982, 52)
    for cx, cy, s in ((150, 330, 54), (884, 300, 60), (252, 470, 44),
                      (790, 452, 48), (120, 620, 58), (916, 610, 54),
                      (430, 150, 46), (330, 250, 38)):
        fluff(cx, cy, s)
    for cx, cy, r in ((210, 540, 13), (820, 540, 15), (470, 110, 11),
                      (140, 430, 11), (900, 430, 12), (620, 250, 10),
                      (300, 820, 14), (740, 826, 13)):
        circle(cx, cy, r, WHITE)


def write_png(path):
    # box downsample 2048 -> 1024
    out_w, out_h = W // S, H // S
    raw = bytearray()
    for y in range(out_h):
        raw.append(0)
        row0 = (2 * y) * W * 3
        row1 = (2 * y + 1) * W * 3
        for x in range(out_w):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            for ch in range(3):
                raw.append((px[i0 + ch] + px[i0 + 3 + ch] +
                            px[i1 + ch] + px[i1 + 3 + ch] + 2) // 4)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", out_w, out_h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def main():
    scene()
    try:
        os.makedirs("/output", exist_ok=True)
        write_png("/output/entry.png")
    except OSError:
        write_png(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "entry.png"))


if __name__ == "__main__":
    main()
