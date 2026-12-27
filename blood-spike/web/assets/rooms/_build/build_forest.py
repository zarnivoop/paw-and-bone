"""Floor 1 - FOREST room backdrop (Pixel Crawler Free Exterior).

Builds a 320x180 native-pixel room: lush Pixel Crawler grass clearing ringed by
trees and boulders, with a mud mire (hazard type 1) and a thorny bramble patch
(hazard type 0).  No characters, enemies, pickups or destructible crates are baked in.
"""
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_lib import *  # noqa

# ------------------------------------------------------------------ sprite library
TREES = {
    # name: (sprite, solid half-width, solid height, depth)
    'big_green': (pc_prop('Props/Static/Trees/Model_01/Size_03.png', (0, 0, 48, 96)), 15, 50),
    'big_yellow': (pc_prop('Props/Static/Trees/Model_01/Size_03.png', (48, 0, 48, 96)), 15, 50),
    'big_orange': (pc_prop('Props/Static/Trees/Model_01/Size_03.png', (0, 96, 48, 96)), 15, 50),
    'big_gold': (pc_prop('Props/Static/Trees/Model_01/Size_03.png', (48, 96, 48, 96)), 15, 50),
    'small_green': (pc_prop('Props/Static/Trees/Model_01/Size_02.png', (32, 2, 32, 62)), 11, 38),
    'small_yellow': (pc_prop('Props/Static/Trees/Model_01/Size_02.png', (96, 2, 32, 62)), 11, 38),
    'small_orange': (pc_prop('Props/Static/Trees/Model_01/Size_02.png', (32, 66, 32, 62)), 11, 38),
    'small_gold': (pc_prop('Props/Static/Trees/Model_01/Size_02.png', (96, 66, 32, 62)), 11, 38),
    'large_green': (pc_prop('Props/Static/Trees/Model_01/Size_04.png', (3, 2, 73, 126)), 17, 56),
    'pine': (pc_prop('Props/Static/Trees/Model_02/Size_03.png', (4, 84, 37, 76)), 11, 42),
    'pine_teal': (pc_prop('Props/Static/Trees/Model_02/Size_03.png', (4, 4, 37, 76)), 11, 42),
    'fir': (pc_prop('Props/Static/Trees/Model_03/Size_02.png', (0, 85, 30, 75)), 10, 38),
}
ROCKS = {
    'big_gray': (pc_prop('Props/Static/Rocks.png', (98, 19, 28, 43)), 12, 22),
    'big_brown': (pc_prop('Props/Static/Rocks.png', (2, 19, 28, 43)), 12, 22),
    'med_gray': (pc_prop('Props/Static/Rocks.png', (131, 19, 26, 27)), 11, 16),
    'med_brown': (pc_prop('Props/Static/Rocks.png', (35, 19, 26, 27)), 11, 16),
    'big_dark': (pc_prop('Props/Static/Rocks.png', (2, 115, 28, 43)), 12, 22),
}
VEG = {
    'bush_green': pc_prop('Props/Static/Vegetation.png', (2, 99, 43, 43)),
    'bush_lime': pc_prop('Props/Static/Vegetation.png', (50, 99, 43, 43)),
    'bush_gold': pc_prop('Props/Static/Vegetation.png', (98, 99, 43, 43)),
    'bush_rust': pc_prop('Props/Static/Vegetation.png', (146, 99, 43, 43)),
    'bush_s_green': pc_prop('Props/Static/Vegetation.png', (2, 5, 29, 27)),
    'bush_s_lime': pc_prop('Props/Static/Vegetation.png', (50, 5, 29, 27)),
    'bush_s_gold': pc_prop('Props/Static/Vegetation.png', (98, 5, 29, 27)),
    'bush_s_rust': pc_prop('Props/Static/Vegetation.png', (146, 5, 29, 27)),
    'fern_green': pc_prop('Props/Static/Vegetation.png', (194, 86, 39, 33)),
    'fern_lime': pc_prop('Props/Static/Vegetation.png', (242, 86, 39, 33)),
    'fern_gold': pc_prop('Props/Static/Vegetation.png', (290, 86, 39, 33)),
    'tall_green': pc_prop('Props/Static/Vegetation.png', (3, 32, 42, 64)),
    'tall_lime': pc_prop('Props/Static/Vegetation.png', (51, 32, 42, 64)),
    'tall_gold': pc_prop('Props/Static/Vegetation.png', (99, 32, 42, 64)),
    'tuft_a': pc_prop('Props/Static/Vegetation.png', (20, 149, 10, 10)),
    'tuft_b': pc_prop('Props/Static/Vegetation.png', (32, 149, 8, 9)),
    'tuft_c': pc_prop('Props/Static/Vegetation.png', (46, 149, 9, 9)),
    'leaf': pc_prop('Props/Static/Vegetation.png', (64, 144, 16, 16)),
    'leaf_big': pc_prop('Props/Static/Vegetation.png', (80, 147, 31, 25)),
    'flower_white': pc_prop('Props/Static/Vegetation.png', (26, 386, 10, 10)),
    'flower_cyan': pc_prop('Props/Static/Vegetation.png', (26, 405, 10, 10)),
    'flower_yellow': pc_prop('Props/Static/Vegetation.png', (26, 424, 10, 10)),
    'flower_orange': pc_prop('Props/Static/Vegetation.png', (30, 358, 9, 9)),
    'flower_purple': pc_prop('Props/Static/Vegetation.png', (194, 140, 12, 32)),
    'flower_violet': pc_prop('Props/Static/Vegetation.png', (195, 161, 11, 31)),
    'flower_violet2': pc_prop('Props/Static/Vegetation.png', (212, 165, 9, 27)),
    'flower_purple2': pc_prop('Props/Static/Vegetation.png', (212, 140, 10, 28)),
    'mushroom': pc_prop('Props/Static/Vegetation.png', (49, 338, 14, 14)),
    'pebbles': pc_prop('Props/Static/Vegetation.png', (224, 416, 11, 10)),
    'cattail': pc_prop('Props/Static/Vegetation.png', (145, 166, 15, 26)),
    'cattail2': pc_prop('Props/Static/Vegetation.png', (164, 176, 9, 16)),
    'branch_small': pc_prop('Props/Static/Vegetation.png', (213, 289, 34, 31)),
    'branch_big': pc_prop('Props/Static/Vegetation.png', (164, 290, 39, 46)),
}

# ------------------------------------------------------------------ layout
PLAYER_SPAWNS = [(140, 138), (180, 138), (122, 120), (198, 120)]

# (kind, base_x, base_y, variant)  base = bottom-centre of the trunk / rock
TREE_LIST = [
    # top tree line, bases near the playfield top edge
    ('big_green', 34, 70),
    ('small_yellow', 82, 58),
    ('big_gold', 158, 64),
    ('small_green', 232, 60),
    ('big_green', 286, 70),
    # middle grove / island
    ('small_orange', 160, 104),
    # left cluster
    ('big_gray', 40, 92),
    ('small_orange', 34, 134),
    # right cluster
    ('big_brown', 292, 100),
    ('small_yellow', 288, 134),
    # mid-field boulders
    ('med_gray', 96, 84),
    ('med_brown', 226, 86),
]
# additional tall vegetation for the frame (not solid)
BORDER_VEG = [
    ('tall_green', 6, 96), ('bush_green', 4, 128), ('fern_gold', 10, 150),
    ('tall_lime', 296, 120), ('bush_lime', 300, 88), ('fern_green', 286, 150),
    ('bush_green', 4, 36), ('fern_lime', 16, 58),
    ('bush_lime', 300, 40), ('fern_gold', 292, 60),
    ('bush_green', 60, 12), ('bush_gold', 122, 8), ('bush_lime', 196, 8), ('bush_green', 262, 10),
]
HEDGE_BOTTOM = [
    # (kind, x, y) drawn along the bottom frame, y is top-left
    ('bush_green', 8, 150), ('fern_lime', 40, 150), ('bush_lime', 68, 148), ('bush_s_green', 100, 150),
    ('bush_green', 126, 146), ('fern_green', 156, 148), ('bush_gold', 184, 148), ('bush_lime', 214, 148),
    ('fern_gold', 244, 150), ('bush_green', 268, 148), ('bush_s_lime', 292, 150),
    ('bush_green', 22, 164), ('bush_gold', 78, 166), ('bush_lime', 138, 166), ('bush_green', 196, 166),
    ('bush_gold', 252, 166), ('bush_lime', 300, 164),
]

# decor scatter: (kind, x, y) - small non-colliding plants
DECOR = [
    ('tuft_a', 26, 62), ('tuft_b', 56, 70), ('leaf', 60, 86), ('tuft_c', 118, 76),
    ('flower_white', 128, 62), ('tuft_a', 178, 56), ('flower_yellow', 198, 70),
    ('tuft_b', 250, 78), ('flower_white', 262, 56),
    ('tuft_c', 276, 88), ('flower_cyan', 70, 108), ('tuft_a', 108, 112),
    ('tuft_b', 190, 110), ('flower_orange', 206, 104), ('tuft_c', 250, 106),
    ('flower_purple', 138, 74), ('flower_purple2', 176, 78),
    ('mushroom', 48, 144), ('pebbles', 104, 146), ('tuft_a', 216, 142),
    ('flower_white', 236, 146), ('leaf', 274, 142), ('tuft_b', 284, 112),
    ('tuft_a', 16, 148), ('tuft_c', 300, 138), ('tuft_b', 140, 148),
    ('flower_yellow', 196, 146), ('pebbles', 176, 148), ('tuft_a', 46, 54),
    ('flower_cyan', 110, 90), ('tuft_c', 278, 48),
    ('flower_white', 100, 38), ('tuft_b', 124, 40), ('tuft_a', 184, 38),
    ('flower_yellow', 206, 40), ('tuft_c', 174, 94), ('tuft_a', 140, 86),
    ('flower_cyan', 214, 96), ('tuft_b', 230, 102), ('flower_white', 84, 122),
    ('tuft_a', 106, 128), ('tuft_c', 220, 146), ('flower_orange', 240, 140),
    ('pebbles', 292, 150), ('tuft_b', 12, 90), ('flower_yellow', 302, 70),
]
# drawn after the hazards so they sit on the mud / bramble edges
EDGE_DECOR = [
    ('flower_violet', 46, 102), ('flower_violet2', 94, 100), ('leaf', 60, 94),
    ('cattail', 52, 114), ('cattail2', 88, 120),
    ('tuft_a', 84, 138), ('tuft_b', 212, 134), ('tuft_c', 276, 132),
    ('tuft_a', 216, 102), ('leaf', 276, 100),
    ('tuft_b', 224, 136), ('tuft_c', 250, 98), ('leaf', 264, 136), ('tuft_a', 236, 104),
]

MUD = (56, 108, 44, 22)       # x,y,w,h  hazard type 1 (slowing mire)
BRAMBLE = (220, 108, 52, 24)  # x,y,w,h  hazard type 0 (damaging thorns)
COVERS = [
    (116, 94, 16, 16, 3),
    (188, 94, 16, 16, 3),
    (152, 112, 16, 16, 3),
]
ENEMY_SPAWNS = [[112, 46], [196, 46], [66, 96], [252, 92], [66, 142], [256, 142]]

# ------------------------------------------------------------------ build
def compute_solids():
    solids = [
        [0, 0, 320, 26],      # frame: top
        [0, 154, 320, 26],    # frame: bottom
        [0, 26, 12, 128],     # frame: left
        [308, 26, 12, 128],   # frame: right
    ]
    for kind, bx, by in TREE_LIST:
        if kind in TREES:
            _, hw, sh = TREES[kind]
        else:
            _, hw, sh = ROCKS[kind]
        solids.append([bx - hw, by - sh, hw * 2, sh])
    return solids


def draw_mud(canvas, rect):
    """Wet mud mire (hazard type 1): dark glossy mud with ripples and bubbles, inside `rect`."""
    x, y, w, h = rect
    cx, cy = x + w / 2.0, y + h / 2.0
    yy, xx = np.mgrid[0:H, 0:W]
    # two-lobed organic pool, fully inside the hazard rect
    def ellipse(ex, ey, rx, ry):
        return ((xx + 0.5 - ex) / rx) ** 2 + ((yy + 0.5 - ey) / ry) ** 2
    a = np.arctan2((yy + 0.5 - cy) / (h / 2.0), (xx + 0.5 - cx) / (w / 2.0))
    wob = 1.0 + 0.06 * np.sin(a * 4 + 0.6) + 0.035 * np.sin(a * 7 + 2.1)
    pool = ellipse(cx - 4, cy, w / 2.0 - 1.5, h / 2.0 - 1.0) / (wob * wob)
    pool = np.minimum(pool, ellipse(cx + 9, cy - 1, w * 0.30, h * 0.40) / (wob * wob))
    mask = pool < 1.0
    # keep strictly within the rect
    box = rect_mask(x, y, x + w, y + h)
    mask = mask & box
    rng = random.Random(17)
    arr = np.array(canvas)
    for py in range(y, y + h):
        for pxx in range(x, x + w):
            if not mask[py, pxx]:
                continue
            r = rng.random()
            if r < 0.35:
                c = (62, 48, 26)
            elif r < 0.60:
                c = (78, 60, 32)
            elif r < 0.78:
                c = (92, 72, 38)
            elif r < 0.90:
                c = (48, 38, 20)
            else:
                c = (70, 68, 34)
            arr[py, pxx] = c + (255,)
    # concentric ripple arcs (dark) and a wet top highlight
    for py in range(y, y + h):
        for pxx in range(x, x + w):
            if not mask[py, pxx]:
                continue
            u = (pxx + 0.5 - (cx - 2)) / (w * 0.36)
            v = (py + 0.5 - (cy + 1)) / (h * 0.36)
            rr = np.sqrt(u * u + v * v)
            if 0.62 < rr < 0.72 or 0.34 < rr < 0.42:
                c = arr[py, pxx][:3].astype(np.float32) * 0.62
                arr[py, pxx, :3] = np.clip(c, 0, 255).astype(np.uint8)
    inner = mask & np.roll(mask, 1, 0) & np.roll(mask, -1, 0) & np.roll(mask, 1, 1) & np.roll(mask, -1, 1)
    inner2 = inner & np.roll(inner, 1, 0) & np.roll(inner, -1, 0) & np.roll(inner, 1, 1) & np.roll(inner, -1, 1)
    arr[mask & ~inner] = (28, 24, 12, 255)
    arr[inner & ~inner2] = (52, 42, 22, 255)
    # wet glints on the top-left inner rim
    for pxx in range(x + 5, x + w - 6):
        col = [py for py in range(y + 1, y + h - 1) if inner2[py, pxx]]
        if col:
            py = col[0]
            if (pxx + py) % 3 != 0:
                c = arr[py, pxx][:3].astype(np.float32)
                arr[py, pxx, :3] = np.clip(c + np.array([36, 30, 14]), 0, 255).astype(np.uint8)
    # bubbles: small rings with pale highlights
    for bx, by, br in ((68, 120, 2), (79, 123, 2), (88, 117, 2), (73, 113, 1), (61, 125, 1), (95, 122, 1)):
        for dy in range(-br, br + 1):
            for dx in range(-br, br + 1):
                if dx * dx + dy * dy > br * br + 0.6:
                    continue
                pxx, py = bx + dx, by + dy
                if x <= pxx < x + w and y <= py < y + h and mask[py, pxx]:
                    if dx * dx + dy * dy == 0:
                        arr[py, pxx] = (184, 158, 96, 255)
                    elif dx * dx + dy * dy <= br * br * 0.45:
                        arr[py, pxx] = (140, 118, 66, 255)
                    else:
                        arr[py, pxx] = (42, 34, 18, 255)
    canvas = Image.fromarray(arr, 'RGBA')
    return canvas


def thorn_tile(n):
    """8-bit thorn-vine tile (320/324) keyed for a forest floor: yellow corners -> dark moss."""
    im = np.array(eight(n)).astype(np.uint8)
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    yellow = (r > 240) & (g > 240) & (b > 110) & (b < 170)
    black = (r < 12) & (g < 12) & (b < 12)
    out = im.copy()
    out[yellow] = (46, 68, 28, 255)
    out[black] = (22, 30, 16, 255)
    return Image.fromarray(out, 'RGBA')


def draw_bramble(canvas, rect, seed=11):
    """Thorny bramble patch (hazard type 0): 8-bit thorn vines over an organic mossy thicket bed."""
    x, y, w, h = rect
    cx, cy = x + w / 2.0, y + h / 2.0
    yy, xx = np.mgrid[0:H, 0:W]
    a = np.arctan2((yy + 0.5 - cy) / (h / 2.0), (xx + 0.5 - cx) / (w / 2.0))
    wob = 1.0 + 0.06 * np.sin(a * 5 + 0.9) + 0.04 * np.sin(a * 8 + 2.4) + 0.02 * np.sin(a * 13 + 0.5)
    d = np.sqrt(((xx + 0.5 - cx) / (w / 2.0 - 0.5)) ** 2 + ((yy + 0.5 - cy) / (h / 2.0 - 0.5)) ** 2) / wob
    bed = (d < 1.0) & rect_mask(x, y, x + w, y + h)
    rng = random.Random(seed)
    # vine strip, 48x16, keyed
    strip = Image.new('RGBA', (48, 16), (0, 0, 0, 0))
    for i, n in enumerate((320, 324, 320)):
        strip.alpha_composite(thorn_tile(n), (i * 16, 0))
    sx, sy = x + (w - 48) // 2, y + (h - 16) // 2
    sa = np.array(strip)
    arr = np.array(canvas)
    for py in range(y, y + h):
        for pxx in range(x, x + w):
            if not bed[py, pxx]:
                continue
            ux, uy = pxx - sx, py - sy
            if 0 <= ux < 48 and 0 <= uy < 16 and sa[uy, ux, 3] > 0:
                c = sa[uy, ux]
                # tint the 8-bit dark background a touch greener so it merges with the thicket
                if c[0] < 40 and c[1] < 48 and c[2] < 30:
                    arr[py, pxx] = (28, 40, 20, 255)
                else:
                    arr[py, pxx] = c
            else:
                arr[py, pxx] = rng.choice([(38, 58, 26, 255), (32, 50, 22, 255), (46, 62, 28, 255), (28, 42, 20, 255)])
    inner = bed & np.roll(bed, 1, 0) & np.roll(bed, -1, 0) & np.roll(bed, 1, 1) & np.roll(bed, -1, 1)
    arr[bed & ~inner] = (18, 26, 12, 255)
    canvas = Image.fromarray(arr, 'RGBA')
    return canvas


def build():
    canvas = new_canvas((36, 58, 28))
    # 1) grass base
    grass = pc_floor(1, 10)
    tile_fill(canvas, grass, 0, 0, W, H)
    # subtle darker grass mottling for depth
    noise_pixels(canvas, 0, 0, W, H, [(44, 112, 34), (58, 138, 44), (52, 128, 40)], density=0.045, seed=3)

    # 2) dirt clearing + trail (Pixel Crawler brown path fill, ragged edge)
    clearing = ragged_mask(160, 138, 68, 25, seed=5, roughness=1.4, smooth=0.14)
    trail = ragged_mask(158, 106, 27, 17, seed=9, roughness=1.2, smooth=0.12)
    dirtmask = clearing | trail
    # keep the bottom hedge zone green
    dirtmask[156:, :] = False
    brown = pc_floor(11, 10)
    tile_fill(canvas, brown, 0, 0, W, H, mask=dirtmask)
    noise_pixels(canvas, 0, 0, W, H, [(150, 92, 48), (176, 116, 62), (132, 80, 42)], density=0.10, seed=21, mask=dirtmask)
    # darken a 1px rim of the dirt for readability
    edge = dirtmask & ~(
        np.roll(dirtmask, 1, 0) & np.roll(dirtmask, -1, 0) & np.roll(dirtmask, 1, 1) & np.roll(dirtmask, -1, 1)
    )
    arr = np.array(canvas)
    arr[edge] = (arr[edge].astype(np.float32) * 0.72).astype(np.uint8)
    canvas = Image.fromarray(arr, 'RGBA')

    # 3) dark frame bands under the top/side/bottom decorations
    frame_dark = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    fd = ImageDraw.Draw(frame_dark)
    fd.rectangle([0, 0, W, 25], fill=(26, 48, 24, 255))
    fd.rectangle([0, 154, W, 180], fill=(24, 44, 22, 255))
    fd.rectangle([0, 26, 11, 154], fill=(30, 54, 26, 255))
    fd.rectangle([308, 26, 320, 154], fill=(30, 54, 26, 255))
    canvas.alpha_composite(frame_dark)
    # texture the frame bands with PC grass, darkened
    dgrass = darken(grass, 0.62, tint=(22, 40, 20), tint_amt=0.35)
    topm = rect_mask(0, 0, W, 26)
    botm = rect_mask(0, 154, W, H)
    leftm = rect_mask(0, 26, 12, 154)
    rightm = rect_mask(308, 26, W, 154)
    tile_fill(canvas, dgrass, 0, 0, W, H, mask=topm | botm | leftm | rightm)

    # 4) hazards
    canvas = draw_mud(canvas, MUD)
    canvas = draw_bramble(canvas, BRAMBLE)

    # 5) bottom hedge, behind the bottom frame trees / bushes
    for kind, hx, hy in HEDGE_BOTTOM:
        paste(canvas, VEG[kind], hx, hy)

    # 6) border vegetation on the sides + behind top trees
    for kind, vx, vy in BORDER_VEG:
        paste(canvas, VEG[kind], vx, vy)

    # 7) trees & rocks sorted by base y (painter's order)
    items = []
    for kind, bx, by in TREE_LIST:
        if kind in TREES:
            spr, hw, sh = TREES[kind]
            solid = [bx - hw, by - sh, hw * 2, sh]
        else:
            spr, hw, sh = ROCKS[kind]
            solid = [bx - hw, by - sh, hw * 2, sh]
        items.append((by, spr, bx - spr.width // 2, by - spr.height, kind, solid))
    items.sort(key=lambda t: (t[0], t[2]))
    for by, spr, sx, sy, kind, solid in items:
        # soft shadow under the trunk / rock
        sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(sh)
        cx = sx + spr.width // 2
        d.ellipse([cx - spr.width // 3, by - 7, cx + spr.width // 3, by + 2], fill=(14, 30, 14, 90))
        canvas.alpha_composite(sh)
        paste(canvas, spr, sx, sy)

    # 8) small plants and flowers (after the big shapes so they sit on top)
    for kind, dx, dy in DECOR:
        paste(canvas, VEG[kind], dx, dy)
    for kind, dx, dy in EDGE_DECOR:
        paste(canvas, VEG[kind], dx, dy)

    return canvas


def data(solids):
    return {
        'id': 1,
        'name': 'Mosslight Glade',
        'biome': 'forest',
        'bg': 'assets/rooms/floor1-forest.png',
        'solids': solids,
        'covers': [list(c) for c in COVERS],
        'hazards': [
            [BRAMBLE[0], BRAMBLE[1], BRAMBLE[2], BRAMBLE[3], 0],
            [MUD[0], MUD[1], MUD[2], MUD[3], 1],
        ],
        'enemySpawns': [list(p) for p in ENEMY_SPAWNS],
        'playerSpawns': [list(p) for p in PLAYER_SPAWNS],
    }


if __name__ == '__main__':
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out')
    os.makedirs(out_dir, exist_ok=True)
    img = build()
    save_rgb(img, os.path.join(out_dir, 'floor1-forest.png'))
    save_rgb(upscale(img, 4), os.path.join(out_dir, 'floor1-forest-preview.png'))
    solids = compute_solids()
    debug_overlay(img, solids, COVERS, data(solids)['hazards'], data(solids)['enemySpawns'], PLAYER_SPAWNS,
                  os.path.join(out_dir, 'floor1-debug.png'))
    print('forest built')
