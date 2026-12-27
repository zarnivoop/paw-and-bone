"""Build door.png - 64x24 transparent sheet, two 32x24 frames (closed / open).

Chunky wooden guild door with stone jambs, iron bands, teal+gold paw roundel.
Frame 0 = closed, frame 1 = open (dark passage with warm glow).
Original pixel art (no external assets), drawn for Paw & Bone v0.3.
"""
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOMS = os.path.dirname(HERE)

# palette
CLEAR = (0, 0, 0, 0)
OUT = (20, 15, 20, 255)
STONE_D = (58, 50, 56, 255)
STONE = (96, 84, 82, 255)
STONE_L = (140, 124, 108, 255)
STONE_H = (184, 164, 136, 255)
WOOD_D = (62, 38, 24, 255)
WOOD = (108, 66, 36, 255)
WOOD_L = (150, 96, 52, 255)
WOOD_H = (196, 134, 72, 255)
IRON_D = (38, 38, 52, 255)
IRON = (74, 78, 96, 255)
IRON_L = (130, 136, 156, 255)
RIVET = (196, 202, 216, 255)
GOLD_D = (126, 84, 26, 255)
GOLD = (212, 156, 48, 255)
GOLD_L = (250, 212, 98, 255)
GOLD_H = (255, 244, 182, 255)
TEAL_D = (14, 70, 78, 255)
TEAL = (28, 128, 126, 255)
TEAL_L = (92, 202, 186, 255)
TEAL_H = (170, 242, 226, 255)
PASS_D = (12, 10, 18, 255)
PASS = (22, 18, 34, 255)
PASS_W = (36, 26, 42, 255)
WARM_D = (96, 50, 28, 255)
WARM = (184, 102, 44, 255)
WARM_L = (248, 172, 78, 255)
WARM_H = (255, 232, 158, 255)


class Frame:
    def __init__(self):
        self.a = np.zeros((24, 32, 4), dtype=np.uint8)

    def px(self, x, y, c):
        if 0 <= x < 32 and 0 <= y < 24:
            self.a[y, x] = c

    def rect(self, x0, y0, x1, y1, c):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.px(x, y, c)

    def hline(self, y, x0, x1, c):
        self.rect(x0, y, x1, y, c)

    def vline(self, x, y0, y1, c):
        self.rect(x, y0, x, y1, c)

    def disc(self, cx, cy, r, c):
        for y in range(24):
            for x in range(32):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r * r + 0.2:
                    self.px(x, y, c)

    def ring(self, cx, cy, r0, r1, c):
        for y in range(24):
            for x in range(32):
                d2 = (x - cx) ** 2 + (y - cy) ** 2
                if r0 * r0 <= d2 <= r1 * r1:
                    self.px(x, y, c)

    def image(self):
        return Image.fromarray(self.a, 'RGBA')


def paw(f, cx, cy, scale=1, col=GOLD_L, shade=GOLD, hi=GOLD_H):
    """Chunky gold paw print centred on (cx, cy). scale 1 = big (11x9), 0 = tiny (7x5)."""
    if scale == 1:
        pad = [(14, 12), (15, 12), (16, 12), (17, 12), (18, 12),
               (13, 13), (14, 13), (15, 13), (16, 13), (17, 13), (18, 13), (19, 13),
               (12, 14), (13, 14), (14, 14), (15, 14), (16, 14), (17, 14), (18, 14), (19, 14), (20, 14),
               (13, 15), (14, 15), (15, 15), (16, 15), (17, 15), (18, 15), (19, 15)]
        toes = [(11, 9), (12, 9), (11, 10), (12, 10),
                (14, 7), (15, 7), (14, 8), (15, 8),
                (17, 7), (18, 7), (17, 8), (18, 8),
                (20, 9), (21, 9), (20, 10), (21, 10)]
        # soft shadow under the paw (teal-dark), then the gold shape
        for (x, y) in pad + toes:
            f.px(x, y + 1, TEAL_D)
        for (x, y) in toes:
            f.px(x, y, col)
        for (x, y) in pad:
            f.px(x, y, col)
        # shading / highlight pixels
        for (x, y) in ((12, 14), (13, 15), (11, 10), (14, 8), (17, 8), (20, 10)):
            f.px(x, y, shade)
        for (x, y) in ((14, 12), (15, 12), (14, 7), (17, 7), (11, 9)):
            f.px(x, y, hi)
    else:
        # tiny paw: 4 toes + small pad
        for (x, y) in ((13, 4), (15, 3), (17, 3), (19, 4)):
            f.px(x, y, col)
        for (x, y) in ((14, 5), (15, 5), (16, 5), (17, 5), (18, 5),
                       (14, 6), (15, 6), (16, 6), (17, 6), (18, 6),
                       (15, 7), (16, 7), (17, 7)):
            f.px(x, y, col)
        f.px(14, 6, shade)
        f.px(18, 6, shade)
        f.px(15, 5, hi)
        f.px(16, 5, hi)


def roundel(f, cx, cy, r_out, r_ring, r_field, paw_scale=1):
    f.disc(cx, cy, r_out, OUT)
    f.disc(cx, cy, r_ring, GOLD)
    f.disc(cx, cy, r_field, TEAL)
    # ring highlight (top-left) and field shading (bottom-right)
    for y in range(24):
        for x in range(32):
            d2 = (x - cx) ** 2 + (y - cy) ** 2
            if r_field ** 2 < d2 <= r_ring ** 2:
                if x < cx and y < cy + 1:
                    f.px(x, y, GOLD_L)
                elif x > cx and y > cy:
                    f.px(x, y, GOLD_D)
            elif d2 <= r_field ** 2:
                if (x - cx) + (y - cy) > r_field * 0.95:
                    f.px(x, y, TEAL_D)
                elif (x - cx) + (y - cy) < -r_field * 0.95:
                    f.px(x, y, TEAL_L)
    paw(f, cx, cy, scale=paw_scale)
    f.px(cx - r_field + 1, cy - r_field + 2, TEAL_H)
    f.px(cx - r_field + 2, cy - r_field + 1, TEAL_H)


def shell(f, mode):
    """Outer silhouette + stone jambs + wooden lintel + threshold (shared)."""
    # rounded arch silhouette: dark outline
    f.rect(2, 0, 29, 0, OUT)
    f.rect(1, 1, 30, 1, OUT)
    f.rect(0, 2, 31, 2, OUT)
    f.rect(0, 3, 0, 22, OUT)
    f.rect(31, 3, 31, 22, OUT)
    f.hline(23, 1, 30, OUT)
    f.px(0, 23, OUT)
    f.px(31, 23, OUT)

    # stone jambs x0..3 / x28..31 (blocky, 4px)
    for y in range(3, 23):
        blk = (y // 5) % 2
        for x0, x1 in ((0, 3), (28, 31)):
            left = x0 == 0
            # base stone
            for x in range(x0, x1 + 1):
                if x == (0 if left else 31):
                    c = OUT
                elif x == (1 if left else 30):
                    c = STONE_L if (blk or y % 5 != 0) else STONE
                elif x == (2 if left else 29):
                    c = STONE
                else:
                    c = STONE_D
                f.px(x, y, c)
        # mortar seams in the jambs
        if y % 5 == 0:
            f.px(1, y, STONE_D)
            f.px(30, y, STONE_D)
            f.px(2, y, STONE_D)
            f.px(29, y, STONE_D)
        if y % 5 == 1:
            f.px(1, y, STONE_H)
            f.px(30, y, STONE_H)
    # top of jambs highlight
    f.px(1, 3, STONE_H)
    f.px(2, 3, STONE_L)
    f.px(29, 3, STONE_L)
    f.px(30, 3, STONE_H)

    # wooden lintel y0..3 between jambs
    for y in range(0, 4):
        for x in range(4, 28):
            if y == 0:
                c = OUT if 4 <= x <= 27 else OUT
            elif y == 1:
                c = WOOD_H
            elif y == 2:
                c = WOOD_L if (x // 4) % 2 == 0 else WOOD
            else:
                c = WOOD_D
            f.px(x, y, c)
    # lintel grain + iron studs
    for x in (5, 9, 22, 26):
        f.px(x, 2, RIVET)
        f.px(x, 1, IRON_L)
    # teal/gold diamond crest at lintel centre
    f.px(15, 1, GOLD_L)
    f.px(16, 1, GOLD_L)
    f.px(14, 2, GOLD)
    f.px(15, 2, TEAL_L)
    f.px(16, 2, TEAL_L)
    f.px(17, 2, GOLD)
    f.px(15, 3, TEAL)
    f.px(16, 3, TEAL)

    # threshold y22..23
    f.hline(22, 1, 30, STONE)
    f.hline(22, 3, 28, STONE_L)
    f.hline(23, 1, 30, STONE_D)
    f.px(2, 23, OUT)
    f.px(29, 23, OUT)
    # warm wear on threshold
    if mode == 'open':
        for x in range(12, 21):
            f.px(x, 22, WARM if x in (13, 19) else WARM_L)
            f.px(x, 23, WARM_D if x in (13, 14, 18, 19) else WARM)
    else:
        for x in range(14, 18):
            f.px(x, 22, STONE_L)


def draw_closed():
    f = Frame()
    shell(f, 'closed')
    # door leaves fill x4..27, y4..21
    for y in range(4, 22):
        for x in range(4, 28):
            c = WOOD
            # planks of 4px with seams
            if x in (7, 11, 15, 19, 23):
                c = WOOD_D
            elif x in (5, 9, 13, 17, 21, 25):
                c = WOOD_L
            if y == 4:
                c = WOOD_D
            elif y == 21:
                c = WOOD_D
            f.px(x, y, c)
    # subtle top highlight and bottom wear
    for x in range(4, 28):
        if x not in (7, 11, 15, 19, 23):
            f.px(x, 5, WOOD_L)
    # iron bands y7..9 and y15..17
    for y0, y1 in ((7, 9), (15, 17)):
        f.hline(y0, 4, 27, IRON_L)
        f.hline(y0 + 1, 4, 27, IRON)
        f.hline(y1, 4, 27, IRON_D)
        for x in (5, 10, 21, 26):
            f.px(x, y0 + 1, RIVET)
            f.px(x, y0, IRON_L)
    # iron corner brackets bottom
    for x0, x1 in ((4, 6), (25, 27)):
        f.rect(x0, 19, x1, 21, IRON_D)
        f.px(x0, 19, IRON)
        f.px(x1, 19, IRON)
        f.px(x0 + 1, 20, IRON_L)
    # big teal + gold paw roundel
    roundel(f, 16, 12, 8, 7, 6, paw_scale=1)
    # small gold ring pulls either side of the roundel
    for cx in (8, 23):
        f.px(cx, 17, GOLD_L)
        f.px(cx + 1, 17, GOLD_L)
        f.px(cx - 1, 18, GOLD)
        f.px(cx + 2, 18, GOLD)
        f.px(cx - 1, 19, GOLD_D)
        f.px(cx + 2, 19, GOLD_D)
        f.px(cx, 20, GOLD_D)
        f.px(cx + 1, 20, GOLD_D)
    return f.image()


def draw_open():
    f = Frame()
    shell(f, 'open')
    # dark passage x8..23, y4..21 with warm glow rising from the floor
    for y in range(4, 22):
        for x in range(8, 24):
            dx = (x - 16) / 8.0
            dy = (y - 22) / 9.0
            d = (dx * dx + dy * dy) ** 0.5
            t = max(0.0, min(1.0, 1.0 - d))
            t = t ** 1.5
            # vertical darkening toward the top
            depth = max(0.0, min(1.0, (y - 3) / 13.0))
            base = tuple(int(PASS_D[i] * (0.55 + 0.45 * depth)) for i in range(3))
            col = tuple(int(base[i] + (WARM[i] - base[i]) * t) for i in range(3))
            # hot core near the bottom centre
            if y >= 18 and abs(x - 16) <= 4:
                ht = (1.0 - abs(x - 16) / 5.0) * (0.35 + 0.65 * (y - 18) / 3.0)
                col = tuple(int(col[i] + (WARM_L[i] - col[i]) * ht * 0.9) for i in range(3))
            if y == 4:
                col = (10, 8, 16)
            f.a[y, x] = (col[0], col[1], col[2], 255)
    # bright floor spill at the bottom edge of the passage
    for x in range(10, 22):
        if abs(x - 16) <= 3:
            f.px(x, 21, WARM_H)
        elif abs(x - 16) <= 6:
            f.px(x, 21, WARM_L)
        else:
            f.px(x, 21, WARM)
    # floating warm motes
    for (mx, my) in ((12, 10), (20, 9), (14, 14), (19, 13), (16, 8), (22, 15), (10, 16)):
        f.px(mx, my, WARM_H if (mx + my) % 2 else WARM_L)
    # side walls of the passage (interior jambs, 1px dark stone)
    f.vline(8, 4, 21, STONE_D)
    f.vline(23, 4, 21, STONE_D)
    f.px(8, 4, OUT)
    f.px(23, 4, OUT)

    # opened door leaves: thin wooden panels x4..7 and x24..27
    for y in range(4, 22):
        for x in range(4, 8):
            c = WOOD_L if x == 4 else (WOOD if x == 5 else (WOOD_D if x == 6 else WOOD))
            if y in (4, 21):
                c = WOOD_D
            if y in (8, 16):
                c = IRON
            if y in (7, 15):
                c = IRON_L
            if x == 7:
                c = WOOD_L if y not in (8, 16, 7, 15) else IRON_L
            f.px(x, y, c)
        for x in range(24, 28):
            c = WOOD_L if x == 27 else (WOOD if x == 26 else (WOOD_D if x == 25 else WOOD))
            if y in (4, 21):
                c = WOOD_D
            if y in (8, 16):
                c = IRON
            if y in (7, 15):
                c = IRON_L
            if x == 24:
                c = WOOD_L if y not in (8, 16, 7, 15) else IRON_L
            f.px(x, y, c)
    # rivets on open leaves
    for x in (5, 26):
        f.px(x, 8, RIVET)
        f.px(x, 16, RIVET)
    # warm rim light on inner leaf edges and lower part
    for y in range(13, 21):
        f.px(7, y, WARM_L if y >= 15 else WARM)
        f.px(24, y, WARM_L if y >= 15 else WARM)
    for x in (5, 6, 25, 26):
        f.px(x, 20, WARM)
        f.px(x, 19, WARM_D)
    # small guild roundel above the passage (on the lintel / top of opening)
    roundel(f, 16, 6, 5, 4, 3, paw_scale=0)
    return f.image()


def build():
    sheet = Image.new('RGBA', (64, 24), (0, 0, 0, 0))
    sheet.alpha_composite(draw_closed(), (0, 0))
    sheet.alpha_composite(draw_open(), (32, 0))
    return sheet


def preview(sheet, bg, scale=8):
    """Composite the two frames onto a background colour for eyeballing."""
    big = Image.new('RGBA', (sheet.width * scale + 16, sheet.height * scale + 16), bg + (255,))
    up = sheet.resize((sheet.width * scale, sheet.height * scale), Image.NEAREST)
    big.alpha_composite(up, (8, 8))
    return big.convert('RGB')


if __name__ == '__main__':
    out_dir = os.path.join(HERE, 'out')
    os.makedirs(out_dir, exist_ok=True)
    sheet = build()
    sheet.save(os.path.join(ROOMS, 'door.png'))
    # reference previews (not deliverables, kept in _build/out)
    preview(sheet, (46, 48, 62), 8).save(os.path.join(out_dir, 'door-preview-dark.png'))
    preview(sheet, (150, 120, 80), 8).save(os.path.join(out_dir, 'door-preview-light.png'))
    print('door built', sheet.size, 'opaque px', int((np.array(sheet)[..., 3] > 0).sum()))
