"""Floor 2 - DESERT/OASIS room backdrop (8-bit Adventure Pack, 16px tiles).

Yellow-sand arena with an oasis pond, palms, cacti, rocks and a sun idol, two
quicksand mires (hazard type 1) and a central thorn patch (hazard type 0).
No characters, enemies, pickups or destructible crates are baked in.
"""
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_lib import *  # noqa

# ------------------------------------------------------------------ sprite helpers
def sand_tile():
    return eight(53)


def palm_sprite(crown=130, trunk=152):
    s = Image.new('RGBA', (16, 32), (0, 0, 0, 0))
    s.alpha_composite(eight(crown), (0, 0))
    s.alpha_composite(eight(trunk), (0, 16))
    return s


def big_tree_sprite():
    """32x32 8-bit shade tree: tiles 34,35 on top, 54,55 base."""
    s = Image.new('RGBA', (32, 32), (0, 0, 0, 0))
    s.alpha_composite(eight(34), (0, 0))
    s.alpha_composite(eight(35), (16, 0))
    s.alpha_composite(eight(54), (0, 16))
    s.alpha_composite(eight(55), (16, 16))
    return s


ROCK_SPRITES = {298: eight(298), 299: eight(299), 300: eight(300)}

# ------------------------------------------------------------------ layout
PLAYER_SPAWNS = [(140, 138), (180, 138), (122, 120), (198, 120)]

POND_ORIGIN = (36, 24)   # 4x4 tiles, top-left
POND_TILES = [
    [12, 51, 51, 13],
    [31, None, None, 30],
    [31, None, None, 30],
    [32, 10, 10, 33],
]
POND_DECOR = [(156, 52, 40), (157, 68, 56)]   # 8-bit water plant + swirl inside the water

# palms: (crown tile, x, y)
PALMS = [
    (130, 8, 20),    # top-left corner
    (131, 98, 44),   # right of the pond
    (171, 8, 88),    # left edge below the pond
    (172, 14, 120),  # left edge lower
    (130, 294, 58),  # right edge upper
    (131, 294, 128), # right edge lower
]
BIG_TREES = [(148, 18), (218, 18), (280, 20)]   # top tree line (32x32 sprites)
ROCKS = [(126, 52, 298), (198, 72, 300)]        # (x, y, tile)
CACTI = [(258, 80, 129), (30, 130, 129)]        # (x, y, tile) solid round cacti
IDOL = (160, 60)                                # 8-bit sun idol (tile 165), solid

QUICKSAND_1 = (52, 102, 48, 24)   # hazard type 1
QUICKSAND_2 = None  # (right-hand dune is decorative; hazards are kept to 2 per floor)
THORNS = (138, 82, 48, 20)        # hazard type 0
COVERS = [
    (114, 94, 16, 16, 3),
    (192, 94, 16, 16, 3),
    (152, 108, 16, 16, 3),
]
ENEMY_SPAWNS = [[120, 42], [198, 44], [262, 44], [38, 100], [60, 142], [266, 143]]

# ground decoration (non-solid 16px tiles)
# tile 45 = sprout sand, 46 = flower sand, 137 = orange sand, 127 = ripple sand
PATCH_SPROUTS = (166, 56, 40, 20)
PATCH_FLOWERS = (158, 136, 48, 19)
PATCH_ORANGE_1 = (76, 114, 44, 27)
PATCH_ORANGE_2 = (254, 114, 44, 27)
RIPPLE_FIELDS = [(104, 32, 3, 2), (16, 141, 3, 1), (212, 139, 3, 1), (264, 60, 1, 2)]
SCATTER_TILES = [
    # (tile, x, y)
    (110, 84, 136), (110, 160, 148), (110, 274, 62),
    (168, 84, 142), (169, 72, 70), (170, 116, 78), (168, 214, 132), (170, 206, 140),
    (187, 146, 148), (187, 288, 108), (187, 272, 96),
    (148, 78, 84), (149, 112, 88), (150, 76, 70), (173, 224, 60), (174, 236, 64),
    (127, 128, 100), (127, 288, 132),
]


def pond_solid():
    """Bounding box of the water + green rim pixels -> exact solid rect."""
    return (40, 28, 56, 56)   # refined at build time by scanning the pixels


def compute_solids():
    solids = [
        [0, 0, 320, 26],
        [0, 154, 320, 26],
        [0, 26, 12, 128],
        [308, 26, 12, 128],
    ]
    solids.append(list(pond_solid()))
    for crown, x, y in PALMS:
        if y < 26:   # top-row palms join the top frame
            solids.append([x + 3, 26, 10, y + 32 - 26])
        else:
            solids.append([x + 3, y + 18, 10, 14])
    for x, y in BIG_TREES:
        if y < 26:   # top tree line joins the top frame
            solids.append([x + 4, 26, 24, y + 32 - 26])
        else:
            solids.append([x + 4, y + 11, 24, 21])
    for x, y, t in ROCKS:
        solids.append([x + 2, y + 3, 12, 12])
    for x, y, t in CACTI:
        solids.append([x + 2, y + 2, 12, 13])
    ix, iy = IDOL
    solids.append([ix + 2, iy + 2, 12, 13])
    return solids


# ------------------------------------------------------------------ drawing
def draw_pond(canvas, ox, oy):
    ox, oy = ox, oy
    # fill with pond tiles
    for r in range(4):
        for c in range(4):
            n = POND_TILES[r][c]
            if n is not None:
                paste(canvas, eight(n), ox + c * 16, oy + r * 16)
    # water fill: 2x2 interior, drawn under the pond tiles
    water = Image.new('RGBA', (32, 32), (65, 90, 255, 255))
    canvas.alpha_composite(water, (ox + 16, oy + 16))
    # re-paste the edge tiles over the fill (they carry the rim)
    for r in range(4):
        for c in range(4):
            n = POND_TILES[r][c]
            if n is not None:
                paste(canvas, eight(n), ox + c * 16, oy + r * 16)
    for n, tx, ty in POND_DECOR:
        paste(canvas, eight(n), tx, ty)


def water_bbox(canvas, region):
    a = np.array(canvas.convert('RGB'))
    x0, y0, x1, y1 = region
    sub = a[y0:y1, x0:x1]
    blue = (np.abs(sub[..., 0].astype(int) - 65) < 6) & (np.abs(sub[..., 1].astype(int) - 90) < 6) & (sub[..., 2] > 245)
    green = ((np.abs(sub[..., 0].astype(int) - 32) < 6) & (np.abs(sub[..., 1].astype(int) - 176) < 6) & (np.abs(sub[..., 2].astype(int) - 72) < 6)) | \
            ((np.abs(sub[..., 0].astype(int) - 98) < 6) & (np.abs(sub[..., 1].astype(int) - 189) < 6) & (np.abs(sub[..., 2].astype(int) - 32) < 8)) | \
            ((np.abs(sub[..., 0].astype(int) - 41) < 6) & (np.abs(sub[..., 1].astype(int) - 98) < 6) & (np.abs(sub[..., 2].astype(int) - 32) < 8))
    m = blue | green
    ys, xs = np.where(m)
    return (int(xs.min()) + x0, int(ys.min()) + y0, int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1))


def tile_patch(canvas, tile, cx, cy, rx, ry, seed=1, roughness=1.3, smooth=0.13):
    m = ragged_mask(cx, cy, rx, ry, seed=seed, roughness=roughness, smooth=smooth)
    s = tile if isinstance(tile, Image.Image) else eight(tile)
    tile_fill(canvas, s, 0, 0, W, H, mask=m)


def draw_ripple_field(canvas, x0, y0, cols, rows):
    for r in range(rows):
        for c in range(cols):
            paste(canvas, eight(127), x0 + c * 16, y0 + r * 16)


def draw_quicksand(canvas, rect, seed=3):
    """Swirling quicksand pool (hazard type 1) strictly inside `rect`."""
    x, y, w, h = rect
    cx, cy = x + w / 2.0, y + h / 2.0
    yy, xx = np.mgrid[0:H, 0:W]
    u = (xx + 0.5 - cx) / (w / 2.0 - 0.5)
    v = (yy + 0.5 - cy) / (h / 2.0 - 0.5)
    ang = np.arctan2(v, u)
    wob = 1.0 + 0.05 * np.sin(ang * 4 + 0.5) + 0.03 * np.sin(ang * 7 + 1.9)
    d = np.sqrt(u * u + v * v) / wob
    mask = (d < 1.0) & rect_mask(x, y, x + w, y + h)
    arr = np.array(canvas)
    rng = random.Random(seed)
    # spiral colour bands
    spiral = (d * 2.7 - ang / (2 * np.pi) + 10.0) % 1.0
    for py in range(y, y + h):
        for pxx in range(x, x + w):
            if not mask[py, pxx]:
                continue
            s = spiral[py, pxx]
            if s < 0.20:
                c = (112, 52, 30)
            elif s < 0.34:
                c = (150, 76, 34)
            elif s < 0.60:
                c = (208, 118, 44)
            elif s < 0.78:
                c = (226, 140, 52)
            else:
                c = (240, 164, 66)
            # fine grain + sand flecks
            n = rng.random()
            if n < 0.12:
                c = tuple(max(0, v - 22) for v in c)
            elif n < 0.17:
                c = (255, 236, 170)
            arr[py, pxx] = c + (255,)
    inner = mask & np.roll(mask, 1, 0) & np.roll(mask, -1, 0) & np.roll(mask, 1, 1) & np.roll(mask, -1, 1)
    arr[mask & ~inner] = (96, 44, 26, 255)
    arr[inner & ~(np.roll(inner, 1, 0) & np.roll(inner, -1, 0) & np.roll(inner, 1, 1) & np.roll(inner, -1, 1))] = (140, 68, 32, 255)
    canvas = Image.fromarray(arr, 'RGBA')
    return canvas


def draw_thorns(canvas, rect, seed=9):
    """Thorny bramble/crevice (hazard type 0): 8-bit thorn vines over a dark bed."""
    x, y, w, h = rect
    cx, cy = x + w / 2.0, y + h / 2.0
    yy, xx = np.mgrid[0:H, 0:W]
    ang = np.arctan2((yy + 0.5 - cy) / (h / 2.0), (xx + 0.5 - cx) / (w / 2.0))
    wob = 1.0 + 0.06 * np.sin(ang * 5 + 0.9) + 0.04 * np.sin(ang * 8 + 2.4) + 0.02 * np.sin(ang * 13 + 0.5)
    d = np.sqrt(((xx + 0.5 - cx) / (w / 2.0 - 0.5)) ** 2 + ((yy + 0.5 - cy) / (h / 2.0 - 0.5)) ** 2) / wob
    bed = (d < 1.0) & rect_mask(x, y, x + w, y + h)
    rng = random.Random(seed)
    # keyed 8-bit thorn tiles: black -> dark brown, yellow corners stay sand
    def kt(n):
        a = np.array(eight(n)).astype(np.uint8)
        r, g, b = a[..., 0], a[..., 1], a[..., 2]
        black = (r < 12) & (g < 12) & (b < 12)
        a[black] = (60, 40, 22, 255)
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
                arr[py, pxx] = rng.choice([(64, 46, 26, 255), (52, 40, 24, 255), (74, 62, 30, 255)])
    inner = bed & np.roll(bed, 1, 0) & np.roll(bed, -1, 0) & np.roll(bed, 1, 1) & np.roll(bed, -1, 1)
    arr[bed & ~inner] = (44, 32, 18, 255)
    return Image.fromarray(arr, 'RGBA')


def build():
    canvas = new_canvas((255, 255, 139))
    # 1) flat yellow sand base
    tile_fill(canvas, sand_tile(), 0, 0, W, H)
    noise_pixels(canvas, 0, 0, W, H, [(250, 250, 166), (240, 238, 120), (255, 255, 150)], density=0.035, seed=3)

    # 2) ground patches
    tile_patch(canvas, 45, *PATCH_SPROUTS, seed=5)
    tile_patch(canvas, 46, *PATCH_FLOWERS, seed=8)
    tile_patch(canvas, 137, *PATCH_ORANGE_1, seed=11)
    tile_patch(canvas, 137, *PATCH_ORANGE_2, seed=13)
    for (fx, fy, fc, fr) in RIPPLE_FIELDS:
        draw_ripple_field(canvas, fx, fy, fc, fr)
    for t, x, y in SCATTER_TILES:
        paste(canvas, eight(t), x, y)

    # 3) dark dune frame bands
    frame = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    fd = ImageDraw.Draw(frame)
    fd.rectangle([0, 0, W, 25], fill=(150, 82, 34, 255))
    fd.rectangle([0, 154, W, 180], fill=(150, 82, 34, 255))
    fd.rectangle([0, 26, 11, 154], fill=(160, 90, 38, 255))
    fd.rectangle([308, 26, 320, 154], fill=(160, 90, 38, 255))
    canvas.alpha_composite(frame)
    dark_o = darken(eight(137), 0.78, tint=(112, 60, 26), tint_amt=0.25)
    m = rect_mask(0, 0, W, 26) | rect_mask(0, 154, W, H) | rect_mask(0, 26, 12, 154) | rect_mask(308, 26, W, 154)
    tile_fill(canvas, dark_o, 0, 0, W, H, mask=m)

    # 4) border set dressing (kept low so they sit in the frame band)
    for t, x, y in [(298, 48, 152), (300, 76, 154), (299, 100, 150), (298, 282, 154), (300, 228, 156),
                    (299, 160, 154), (129, 136, 150), (168, 180, 150), (298, 196, 12), (129, 122, 10),
                    (168, 238, 10), (298, 268, 12), (299, 86, 10), (298, 12, 150)]:
        if t == 300:
            paste(canvas, ROCK_SPRITES[300], x, y)
        else:
            paste(canvas, eight(t), x, y)

    # 5) oasis pond
    draw_pond(canvas, *POND_ORIGIN)
    bbox = water_bbox(canvas, (POND_ORIGIN[0] - 2, POND_ORIGIN[1] - 2, POND_ORIGIN[0] + 66, POND_ORIGIN[1] + 66))
    globals()['_POND_BBOX'] = bbox

    # 6) hazards
    canvas = draw_quicksand(canvas, QUICKSAND_1, seed=3)
    canvas = draw_thorns(canvas, THORNS, seed=9)

    # decorative plants on the right-hand orange dune (no hazard there)
    for t, x, y in [(168, 248, 110), (170, 270, 114), (110, 236, 118), (169, 260, 122), (170, 244, 128)]:
        paste(canvas, eight(t), x, y)

    # 7) solids: trees, palms, rocks, cacti, idol (painter order by base y)
    items = []
    for x, y in BIG_TREES:
        spr = big_tree_sprite()
        items.append((y + 32, spr, x, y, 'tree'))
    for crown, x, y in PALMS:
        spr = palm_sprite(crown, 152)
        items.append((y + 32, spr, x, y, 'palm'))
    for x, y, t in ROCKS:
        items.append((y + 16, ROCK_SPRITES[t], x, y, 'rock'))
    for x, y, t in CACTI:
        items.append((y + 16, eight(t), x, y, 'cactus'))
    ix, iy = IDOL
    items.append((iy + 16, eight(165), ix, iy, 'idol'))
    items.sort(key=lambda it: (it[0], it[2]))
    for base, spr, sx, sy, kind in items:
        # soft contact shadow
        sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(sh)
        cx = sx + spr.width // 2
        if kind in ('tree', 'palm'):
            d.ellipse([cx - spr.width // 3, base - 6, cx + spr.width // 3, base + 1], fill=(120, 62, 28, 70))
        else:
            d.ellipse([cx - spr.width // 3, base - 5, cx + spr.width // 3, base + 1], fill=(120, 62, 28, 70))
        canvas.alpha_composite(sh)
        paste(canvas, spr, sx, sy)

    return canvas


def data(solids, pond_bbox):
    return {
        'id': 2,
        'name': 'Sunscorch Oasis',
        'biome': 'desert',
        'bg': 'assets/rooms/floor2-desert.png',
        'solids': solids,
        'covers': [list(c) for c in COVERS],
        'hazards': [
            [THORNS[0], THORNS[1], THORNS[2], THORNS[3], 0],
            [QUICKSAND_1[0], QUICKSAND_1[1], QUICKSAND_1[2], QUICKSAND_1[3], 1],
        ],
        'enemySpawns': [list(p) for p in ENEMY_SPAWNS],
        'playerSpawns': [list(p) for p in PLAYER_SPAWNS],
        'pondSolid': list(pond_bbox),
    }


def actual_solids(pond_bbox):
    solids = compute_solids()
    solids[4] = list(pond_bbox)
    return solids


if __name__ == '__main__':
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out')
    os.makedirs(out_dir, exist_ok=True)
    img = build()
    pond_bbox = globals().get('_POND_BBOX')
    solids = actual_solids(pond_bbox)
    print('pond bbox', pond_bbox)
    save_rgb(img, os.path.join(out_dir, 'floor2-desert.png'))
    save_rgb(upscale(img, 4), os.path.join(out_dir, 'floor2-desert-preview.png'))
    d = data(solids, pond_bbox)
    debug_overlay(img, solids, COVERS, d['hazards'], ENEMY_SPAWNS, PLAYER_SPAWNS,
                  os.path.join(out_dir, 'floor2-debug.png'))
    print('desert built')
