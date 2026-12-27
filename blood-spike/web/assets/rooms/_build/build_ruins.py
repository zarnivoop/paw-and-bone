"""Floor 3 - MOUNTAIN RUINS room backdrop (8-bit Adventure Pack, 16px tiles).

A purple temple courtyard ringed by sand and overgrown masonry: orange temple
block at the top, purple wall slabs, purple pillars, a sun-idol shrine and a
cat statue.  Two thorny overgrowth patches are the hazards (type 0).
No characters, enemies, pickups or destructible crates are baked in.
"""
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_lib import *  # noqa

# ------------------------------------------------------------------ layout
PLAYER_SPAWNS = [(140, 138), (180, 138), (122, 120), (198, 120)]

# solids: (x, y, w, h)  -- drawn visuals noted in comments
SOLIDS = [
    [0, 0, 320, 26],       # frame top
    [0, 154, 320, 26],     # frame bottom
    [0, 26, 12, 128],      # frame left
    [308, 26, 12, 128],    # frame right
    [136, 26, 48, 32],     # orange temple block (309,310,311 x2 rows @ 136,26)
    [28, 26, 48, 16],      # purple wall slab top-left (301,302,303 @ 28,26)
    [244, 26, 48, 16],     # purple wall slab top-right (301,302,303 @ 244,26)
    [118, 30, 12, 13],     # cat statue 290 @ 116,28
    [31, 70, 10, 24],      # pillar 291/292 @ 28,62
    [31, 110, 10, 24],     # pillar 291/292 @ 28,102
    [280, 68, 12, 13],     # shrine 314 @ 278,66
    [281, 104, 10, 24],    # pillar 291/292 @ 276,94
    [66, 80, 44, 16],      # green brick ruin @ 64,80 (321,322,323)
    [204, 72, 44, 16],     # green brick ruin @ 202,72 (321,322,323)
    [130, 65, 12, 12],     # boulder 298 @ 128,62
    [178, 71, 12, 12],     # boulder 300 @ 176,68
]

THORNS_1 = (50, 110, 48, 20)     # hazard type 0
THORNS_2 = (214, 110, 48, 20)    # hazard type 0
COVERS = [
    (116, 90, 16, 16, 3),
    (180, 92, 16, 16, 3),
    (152, 106, 16, 16, 3),
]
ENEMY_SPAWNS = [[104, 44], [214, 44], [296, 52], [58, 58], [58, 142], [276, 142]]


# ------------------------------------------------------------------ drawing
def draw_thorns(canvas, rect, seed=9):
    """Thorny overgrowth patch (hazard type 0): 8-bit thorn vines over a dark mossy bed."""
    x, y, w, h = rect
    cx, cy = x + w / 2.0, y + h / 2.0
    yy, xx = np.mgrid[0:H, 0:W]
    ang = np.arctan2((yy + 0.5 - cy) / (h / 2.0), (xx + 0.5 - cx) / (w / 2.0))
    wob = 1.0 + 0.06 * np.sin(ang * 5 + 0.9) + 0.04 * np.sin(ang * 8 + 2.4) + 0.02 * np.sin(ang * 13 + 0.5)
    d = np.sqrt(((xx + 0.5 - cx) / (w / 2.0 - 0.5)) ** 2 + ((yy + 0.5 - cy) / (h / 2.0 - 0.5)) ** 2) / wob
    bed = (d < 1.0) & rect_mask(x, y, x + w, y + h)
    rng = random.Random(seed)

    def kt(n):
        a = np.array(eight(n)).astype(np.uint8)
        r, g, b = a[..., 0], a[..., 1], a[..., 2]
        yellow = (r > 240) & (g > 240) & (b > 110) & (b < 170)
        black = (r < 12) & (g < 12) & (b < 12)
        a[yellow] = (156, 123, 164, 255)   # purple stone shows between the vines
        a[black] = (40, 32, 46, 255)       # dark purple soil
        return a

    strip = np.zeros((16, 48, 4), dtype=np.uint8)
    for i, n in enumerate((320, 324, 320)):
        strip[:, i * 16:(i + 1) * 16] = kt(n)
    sx, sy = x + (w - 48) // 2, y + (h - 16) // 2
    arr = np.array(canvas)
    for py in range(y, y + h):
        for pxx in range(x, x + w):
            if not bed[py, pxx]:
                continue
            ux, uy = pxx - sx, py - sy
            if 0 <= ux < 48 and 0 <= uy < 16 and strip[uy, ux, 3] > 0:
                arr[py, pxx] = strip[uy, ux]
            else:
                arr[py, pxx] = rng.choice([(44, 34, 48, 255), (36, 28, 42, 255), (52, 40, 54, 255), (40, 48, 30, 255)])
    inner = bed & np.roll(bed, 1, 0) & np.roll(bed, -1, 0) & np.roll(bed, 1, 1) & np.roll(bed, -1, 1)
    arr[bed & ~inner] = (28, 22, 34, 255)
    return Image.fromarray(arr, 'RGBA')


def tile_patch(canvas, tile, cx, cy, rx, ry, seed=1, roughness=1.3, smooth=0.13):
    m = ragged_mask(cx, cy, rx, ry, seed=seed, roughness=roughness, smooth=smooth)
    s = tile if isinstance(tile, Image.Image) else eight(tile)
    tile_fill(canvas, s, 0, 0, W, H, mask=m)


def build():
    canvas = new_canvas((156, 123, 164))
    # 1) purple temple floor
    tile_fill(canvas, eight(154), 0, 0, W, H)
    noise_pixels(canvas, 0, 0, W, H, [(140, 110, 148), (168, 136, 176), (120, 96, 132)], density=0.04, seed=3)

    # 2) dark purple frame bands
    frame = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    fd = ImageDraw.Draw(frame)
    fd.rectangle([0, 0, W, 25], fill=(70, 54, 82, 255))
    fd.rectangle([0, 154, W, 180], fill=(70, 54, 82, 255))
    fd.rectangle([0, 26, 11, 154], fill=(78, 60, 90, 255))
    fd.rectangle([308, 26, 320, 154], fill=(78, 60, 90, 255))
    canvas.alpha_composite(frame)
    darkp = darken(eight(154), 0.55, tint=(64, 48, 78), tint_amt=0.4)
    m = rect_mask(0, 0, W, 26) | rect_mask(0, 154, W, H) | rect_mask(0, 26, 12, 154) | rect_mask(308, 26, W, 154)
    tile_fill(canvas, darkp, 0, 0, W, H, mask=m)

    # 3) sand drifts around the courtyard edges (mountainside sand spilling in)
    tile_patch(canvas, 53, 32, 100, 19, 56, seed=5)
    tile_patch(canvas, 53, 288, 100, 19, 56, seed=7)
    tile_patch(canvas, 53, 160, 28, 130, 13, seed=11)
    tile_patch(canvas, 53, 160, 154, 134, 11, seed=13)
    # sand grain
    sand_m = np.array(canvas.convert('RGB'))
    ym = ((sand_m[..., 0] > 240) & (sand_m[..., 1] > 240) & (sand_m[..., 2] > 110) & (sand_m[..., 2] < 170))
    noise_pixels(canvas, 0, 0, W, H, [(250, 250, 166), (240, 238, 120)], density=0.05, seed=21, mask=ym)

    # 4) hazards
    canvas = draw_thorns(canvas, THORNS_1, seed=9)
    canvas = draw_thorns(canvas, THORNS_2, seed=12)

    # 5) solids and dressing, painter-sorted by base y
    items = []
    # top wall slabs
    for base_x in (28, 244):
        for i, n in enumerate((301, 302, 303)):
            items.append((26 + 16, eight(n), base_x + i * 16, 26, 'slab'))
    # orange temple block (2 rows)
    for row, (y, tiles) in enumerate(((26, (309, 310, 311)), (42, (309, 310, 311)))):
        for i, n in enumerate(tiles):
            items.append((y + 16, eight(n), 136 + i * 16, y, 'temple'))
    # cat statue
    items.append((28 + 16, eight(290), 116, 28, 'statue'))
    # pillars (291 over 292)
    for px, py in ((28, 62), (28, 102), (276, 94)):
        pil = Image.new('RGBA', (16, 32), (0, 0, 0, 0))
        pil.alpha_composite(eight(291), (0, 0))
        pil.alpha_composite(eight(292), (0, 16))
        items.append((py + 32, pil, px, py, 'pillar'))
    # shrine
    items.append((66 + 16, eight(314), 278, 66, 'shrine'))
    # green brick ruins
    for base_x, base_y in ((64, 80), (202, 72)):
        for i, n in enumerate((321, 322, 323)):
            items.append((base_y + 16, eight(n), base_x + i * 16, base_y, 'green'))
    # boulders
    items.append((62 + 16, eight(298), 128, 62, 'rock'))
    items.append((68 + 16, eight(300), 176, 68, 'rock'))

    items.sort(key=lambda it: (it[0], it[2]))
    for base, spr, sx, sy, kind in items:
        sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(sh)
        cx = sx + spr.width // 2
        d.ellipse([cx - spr.width // 3, base - 6, cx + spr.width // 3, base + 1], fill=(34, 24, 40, 70))
        canvas.alpha_composite(sh)
        paste(canvas, spr, sx, sy)

    # 6) small 8-bit decor on the sand drifts
    for t, x, y in [(169, 14, 68), (170, 14, 118), (110, 30, 130), (168, 290, 126), (169, 292, 74),
                    (170, 292, 148), (274, 42, 48), (273, 84, 30), (169, 228, 148), (170, 118, 146),
                    (110, 222, 150), (273, 196, 32)]:
        paste(canvas, eight(t), x, y)
    # 7) bottom border ruin/stones
    for t, x, y in [(321, 112, 152), (322, 128, 152), (323, 144, 152), (298, 176, 150), (300, 208, 152),
                    (321, 232, 152), (322, 248, 152), (324, 264, 152), (298, 36, 150), (300, 84, 152),
                    (299, 168, 152), (299, 288, 150)]:
        paste(canvas, eight(t), x, y)

    return canvas


def data():
    return {
        'id': 3,
        'name': 'Moonlit Temple Ruins',
        'biome': 'ruins',
        'bg': 'assets/rooms/floor3-ruins.png',
        'solids': [list(s) for s in SOLIDS],
        'covers': [list(c) for c in COVERS],
        'hazards': [
            [THORNS_1[0], THORNS_1[1], THORNS_1[2], THORNS_1[3], 0],
            [THORNS_2[0], THORNS_2[1], THORNS_2[2], THORNS_2[3], 0],
        ],
        'enemySpawns': [list(p) for p in ENEMY_SPAWNS],
        'playerSpawns': [list(p) for p in PLAYER_SPAWNS],
    }


if __name__ == '__main__':
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out')
    os.makedirs(out_dir, exist_ok=True)
    img = build()
    save_rgb(img, os.path.join(out_dir, 'floor3-ruins.png'))
    save_rgb(upscale(img, 4), os.path.join(out_dir, 'floor3-ruins-preview.png'))
    d = data()
    debug_overlay(img, [s for s in SOLIDS], COVERS, d['hazards'], ENEMY_SPAWNS, PLAYER_SPAWNS,
                  os.path.join(out_dir, 'floor3-debug.png'))
    print('ruins built')
