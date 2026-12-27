"""Build the four OPEN combat arenas for Paw & Bone v0.5.

Sources: the project's own rendered rooms in _build/out/ (floor1-forest.png,
floor2-desert.png, floor3-ruins.png, floor4-vault.png) - raw packs were pruned.
Everything else (layout, closed top borders, side borders, bottom gate openings,
dirt clearing, edge shading) is composed here.

Design (v0.5): OPEN arena with the walkable floor enlarged to x12..308, y38..152
(vault y38..150) = 296x114 (about 23% more floor than v0.4's 264x104).
  * top border   : y0..38, one closed solid [0,0,320,38] on every map - continuous
                   canopy/hedge, dune/trees/boulders, temple wall, vault brick wall;
                   no top opening, no north gate. HUD covers y0..~26, so the lower
                   ~12px strip of the border (y26..38) carries the read.
  * side borders : 12px wide - x0..12 / x308..320, y38..116 tall (vault 112).
  * bottom border: y154..180 (vault wall y150..180 with two gate mouths
                   [82,150,32,30] / [206,150,32,30] behind the two bottom exits).
  * two bottom exits (left x84..112 / right x208..236, y136..150), clear lanes.
  * at most two prop solids: only the vault corner columns [22,56,12,40] and
    [286,56,12,40]. Forest/desert/ruins have exactly 4 solids (frames only);
    all corner decor lives inside the top 38px / side 12px borders.
  * one baked hazard patch per map at its far edge; no other decor in the arena.

Outputs (blood-spike/web/assets/rooms/):
  combat1-forest.png .. combat4-vault.png       320x180 native
  combat1-forest-preview.png ..                 1280x720 exact 4x nearest
  previews/arenas-contact.png                   2x2 contact sheet
  _build/out/arenas-wired-debug.png             wired-layout overlay (debug)
  _build/out/arena-top-combat*.png              6x top-border close-ups (debug)
No characters / enemies / pickups / crates / door leaves / UI / text are baked in.
Existing floorN PNGs are left untouched; rooms.json is read for the debug overlay
(and is updated separately to the same geometry).
"""
import json
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOMS = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from build_lib import W, H, upscale, save_rgb, ragged_mask, tile_fill, rect_mask  # noqa

SRC = os.path.join(HERE, 'out')
OLD = {
    1: os.path.join(SRC, 'floor1-forest.png'),
    2: os.path.join(SRC, 'floor2-desert.png'),
    3: os.path.join(SRC, 'floor3-ruins.png'),
    4: os.path.join(SRC, 'floor4-vault.png'),
}

OUT = {
    1: 'combat1-forest',
    2: 'combat2-desert',
    3: 'combat3-ruins',
    4: 'combat4-vault',
}

# ---- shared design data (reported in ARENA_NOTES.md; validated by validate_arenas.py)
PLAYER_SPAWNS = [(140, 138), (180, 138), (122, 120), (198, 120)]
# v0.5: enemy spawns spread along the top and side edges, no centre spawn, all >=12px inside borders
ENEMY_SPAWNS = [(64, 56), (128, 54), (192, 54), (256, 56), (64, 92), (256, 92)]
CRATE_SPOTS = [(96, 64, 16, 16), (208, 64, 16, 16)]
EXIT_LEFT = (84, 136, 28, 18)
EXIT_RIGHT = (208, 136, 28, 18)

TOP_H = 38          # closed top border height
SIDE_W = 12         # left/right border width
# walkable floor rectangle per map (x0, y0, x1, y1); the bottom border starts at y1
WALK = {1: (12, 38, 308, 154), 2: (12, 38, 308, 154), 3: (12, 38, 308, 154), 4: (12, 38, 308, 150)}

ARENAS = {
    1: {
        'name': 'Mosslight Glade',
        'biome': 'forest',
        'hazard': (36, 108, 44, 22, 1),      # mud mire (slow)
        'solids': [
            (0, 0, 320, 38),                  # closed top forest border (canopy + hedge belt, no opening)
            (0, 38, 12, 116), (308, 38, 12, 116),   # 12px side forest edges
            (0, 154, 320, 26),                      # bottom hedge border
        ],
    },
    2: {
        'name': 'Sunscorch Oasis',
        'biome': 'desert',
        'hazard': (244, 104, 48, 24, 1),     # quicksand pool (slow)
        'solids': [
            (0, 0, 320, 38),                  # closed top dune wall (trees + dune/boulders, no opening)
            (0, 38, 12, 116), (308, 38, 12, 116),
            (0, 154, 320, 26),
        ],
    },
    3: {
        'name': 'Moonlit Temple Ruins',
        'biome': 'ruins',
        'hazard': (36, 108, 48, 20, 0),      # thorn patch (damage)
        'solids': [
            (0, 0, 320, 38),                  # closed top temple wall (no gateway)
            (0, 38, 12, 116), (308, 38, 12, 116),
            (0, 154, 320, 26),
        ],
    },
    4: {
        'name': 'The Cursed Vault',
        'biome': 'vault',
        'hazard': (246, 102, 32, 32, 0),     # 2x2 floor spikes (damage)
        'solids': [
            (0, 0, 320, 38),                  # closed top wall (no north gate)
            (0, 38, 12, 112), (308, 38, 12, 112),   # 12px side walls
            (0, 150, 82, 30), (114, 150, 92, 30), (238, 150, 82, 30),  # bottom wall between the 2 gates
            (22, 56, 12, 40), (286, 56, 12, 40),     # 2 corner columns (the only non-frame props)
        ],
        'gates': [(82, 150, 32, 30), (206, 150, 32, 30)],   # bottom gate openings behind the 2 exits
    },
}


# ------------------------------------------------------------------ helpers
def crop(img, x0, y0, x1, y1):
    return img.crop((x0, y0, x1, y1))


def paste(canvas, part, x, y):
    canvas.alpha_composite(part, (int(x), int(y)))


def specks(canvas, colors, density=0.04, seed=1, region=None, mask=None):
    rng = random.Random(seed)
    px = canvas.load()
    x0, y0, x1, y1 = region if region else (0, 0, W, H)
    for y in range(y0, y1):
        for x in range(x0, x1):
            if mask is not None and not mask[y, x]:
                continue
            if rng.random() < density:
                px[x, y] = rng.choice(colors)


def fill_flat(canvas, color, x0, y0, x1, y1, mask=None):
    tile = Image.new('RGBA', (1, 1), color)
    tile_fill(canvas, tile, x0, y0, x1, y1, mask=mask)


def R(d, x0, y0, x1, y1, c):
    d.rectangle([x0, y0, x1, y1], fill=c)


def tile_32_grid(canvas, tiles, x0, y0, x1, y1, seed=0, avoid=None):
    """Tile a 32x32 grid with a set of 32x32 tile images (seeded choice)."""
    rng = random.Random(seed)
    hist = []
    for ty in range(y0, y1, 32):
        row = []
        for tx in range(x0, x1, 32):
            choices = [i for i in range(len(tiles)) if not (row and row[-1] == i) and not (hist and len(hist[-1]) > (tx - x0) // 32 and hist[-1][(tx - x0) // 32] == i)]
            i = rng.choice(choices) if choices else 0
            row.append(i)
            paste(canvas, tiles[i], tx, ty)
        hist.append(row)


def contact_shadow(canvas, fid, first=0.86, second=0.93):
    """1-2px contact shadow just inside the walkable floor, so the thin borders read 'in front'."""
    x0, y0, x1, yb = WALK[fid]
    arr = np.array(canvas)

    def shade(xs, ys, f):
        for yy in ys:
            if not (0 <= yy < H):
                continue
            for xx in xs:
                if 0 <= xx < W:
                    arr[yy, xx, :3] = (arr[yy, xx, :3].astype(np.float32) * f).astype(np.uint8)

    shade(range(x0, x1), (y0,), first)
    shade(range(x0, x1), (y0 + 1,), second)
    shade(range(x0, x1), (yb - 1,), first)
    shade(range(x0, x1), (yb - 2,), second)
    shade((x0,), range(y0, yb), first)
    shade((x0 + 1,), range(y0, yb), second)
    shade((x1 - 1,), range(y0, yb), first)
    shade((x1 - 2,), range(y0, yb), second)
    return Image.frombytes('RGBA', (W, H), arr.tobytes())


def draw_mud(canvas, rect, dirt_src):
    """Clean wet mud mire (slow hazard) inside rect: darkened dirt + rim + bubbles."""
    x, y, w, h = rect
    cx, cy = x + w / 2.0, y + h / 2.0
    yy, xx = np.mgrid[0:H, 0:W]
    def ellipse(ex, ey, rx, ry):
        return ((xx + 0.5 - ex) / rx) ** 2 + ((yy + 0.5 - ey) / ry) ** 2
    a = np.arctan2((yy + 0.5 - cy) / (h / 2.0), (xx + 0.5 - cx) / (w / 2.0))
    wob = 1.0 + 0.06 * np.sin(a * 4 + 0.6) + 0.035 * np.sin(a * 7 + 2.1)
    pool = ellipse(cx - 4, cy, w / 2.0 - 1.5, h / 2.0 - 1.0) / (wob * wob)
    pool = np.minimum(pool, ellipse(cx + 9, cy - 1, w * 0.30, h * 0.40) / (wob * wob))
    mask = (pool < 1.0) & rect_mask(x, y, x + w, y + h)
    # darkened dirt texture for the mud base
    dt = np.array(dirt_src).astype(np.float32)
    dt[..., :3] = np.clip(dt[..., :3] * 0.60 * 0.60 + np.array([92, 78, 40]) * 0.40 * 0.60, 0, 255)
    mudtile = Image.frombytes('RGBA', dirt_src.size, dt.astype(np.uint8).tobytes())
    tile_fill(canvas, mudtile, x, y, x + w, y + h, mask=mask)
    arr = np.array(canvas)
    rng = random.Random(17)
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
    # concentric ripple arcs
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
    # bubbles
    for bx, by, br in ((x + 12, y + 12, 2), (x + 23, y + 15, 2), (x + 32, y + 9, 2),
                       (x + 17, y + 5, 1), (x + 5, y + 17, 1), (x + 39, y + 14, 1)):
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
    return Image.frombytes('RGBA', (W, H), arr.tobytes())


# ------------------------------------------------------------------ 1 FOREST
def build_forest():
    old = Image.open(OLD[1]).convert('RGBA')
    canvas = Image.new('RGBA', (W, H), (51, 121, 3, 255))
    # grass floor (clean tile harvested from the old forest), covering the full 296x114 arena
    grass = crop(old, 181, 63, 213, 95)
    tile_fill(canvas, grass, 0, 0, W, H)
    specks(canvas, [(44, 112, 34, 255), (58, 138, 44, 255), (52, 128, 40, 255)], density=0.045, seed=3)

    # worn dirt clearing along the bottom only (links the two bottom exits; no path to the top)
    clear = ragged_mask(160, 143, 64, 13, seed=5, roughness=1.2, smooth=0.09)
    dirt_tile = crop(old, 149, 113, 181, 145)
    tile_fill(canvas, dirt_tile, 0, 0, W, H, mask=clear)
    specks(canvas, [(150, 92, 48, 255), (176, 116, 62, 255), (132, 80, 42, 255)], density=0.10, seed=21, mask=clear)
    arr = np.array(canvas)
    inner = clear & np.roll(clear, 1, 0) & np.roll(clear, -1, 0) & np.roll(clear, 1, 1) & np.roll(clear, -1, 1)
    arr[clear & ~inner] = (arr[clear & ~inner].astype(np.float32) * 0.74).astype(np.uint8)
    canvas = Image.frombytes('RGBA', (W, H), arr.tobytes())

    # hazard: clean wet mud mire (slow) at its exact rect, over the harvested dirt texture
    hx, hy, hw, hh, _ = ARENAS[1]['hazard']
    canvas = draw_mud(canvas, (hx, hy, hw, hh), crop(old, 149, 113, 181, 145))

    # ---- closed top forest border y0..38: the old room's own tree line (T1..T5 canopies + frame) with
    # every dark/grass gap between the canopies patched with clean foliage chunks, so the full width
    # reads as one continuous canopy whose lower edge is the trees'/bushes' natural leafy bottom on y38.
    paste(canvas, crop(old, 0, 0, 320, 38), 0, 0)
    # clean foliage chunks (old bottom-hedge rows y155..173; stone/dirt/sand-free windows only)
    hedge_src = [44, 52, 60, 68, 106, 118, 130, 142, 154, 164, 218, 224, 280, 286]

    def hedge(dx, dy, si):
        sx = hedge_src[si % len(hedge_src)]
        ww = min(26, 320 - dx)
        if ww > 0:
            paste(canvas, crop(old, sx, 155, sx + ww, 173), dx, dy)

    # gap x-ranges in the old tree line (measured): corners x0..16 / x306..320, and x46..66,
    # x98..127, x165..199 (incl. the T3 trunk stub), x246..264. Cover each with 1-2 chunks at y20..38.
    for i, dx in enumerate((0, 12, 44, 52, 98, 104, 164, 176, 242, 248, 282, 294)):
        hedge(dx, 20, i)

    # ---- 12px side forest borders: the old room's lush right-edge foliage column; mirrored on the left
    side_col = crop(old, 308, 38, 320, 154)
    paste(canvas, side_col.transpose(Image.FLIP_LEFT_RIGHT), 0, 38)
    paste(canvas, side_col, 308, 38)

    # bottom hedge border (old bottom border shifted down 4px so it starts at y154)
    paste(canvas, crop(old, 0, 150, 320, 176), 0, 154)
    canvas = contact_shadow(canvas, 1)
    return canvas


# ------------------------------------------------------------------ 2 DESERT
DUNE_D = (157, 91, 35, 255)
DUNE_DD = (132, 76, 28, 255)
DUNE_L = (176, 104, 42, 255)
SAND = (255, 255, 139, 255)


def build_desert():
    old = Image.open(OLD[2]).convert('RGBA')
    canvas = Image.new('RGBA', (W, H), SAND)
    specks(canvas, [(250, 250, 166, 255), (240, 238, 120, 255), (255, 255, 150, 255)], density=0.035, seed=3)

    # subtle dune shading toward the arena edges (depth without clutter; kept light so sand stays floor)
    x0, y0, x1, yb = WALK[2]
    arr0 = np.array(canvas)
    for y in range(y0 - 2, yb):
        for x in range(x0 - 2, x1 + 2):
            edge = max(0.0, 1.0 - min(x - x0, x1 - x, yb - y) / 20.0)
            if edge > 0 and 0 <= x < W and 0 <= y < H:
                f = 1.0 - 0.06 * (edge ** 1.5)
                arr0[y, x, :3] = (arr0[y, x, :3].astype(np.float32) * f).astype(np.uint8)
    canvas = Image.frombytes('RGBA', (W, H), arr0.tobytes())

    # ---- closed top border y0..38: one continuous dark-dune bank (organic wavy lower edge) topped by a
    # varied rocky/cactus/plant base and the two corner palms. Prop sprites are keyed (old sand removed)
    # so they sit cleanly on the dune; no repeated sprite, no gaps.
    import math

    def key_sand(img):
        """Return a copy of an old sand-background prop crop with the sand made transparent."""
        a = np.array(img.convert('RGBA'))
        r, g, b = a[..., 0].astype(int), a[..., 1].astype(int), a[..., 2].astype(int)
        sand = (r >= 210) & (g >= 200) & (b >= 70) & (b <= 205) & (np.abs(r - g) <= 16)
        sand |= (np.abs(r - 172) <= 18) & (np.abs(g - 131) <= 18) & (np.abs(b - 106) <= 18)
        a[..., 3] = np.where(sand, 0, 255).astype(np.uint8)
        return Image.frombytes('RGBA', img.size, a.tobytes())

    yy, xx = np.mgrid[0:H, 0:W]
    rb = np.array([max(33, min(38, 36 + int(round(2.0 * math.sin(x / 15.0 + 0.6) + 1.0 * math.sin(x / 5.5 + 1.7) + 0.8 * math.sin(x / 29.0 + 2.4))))) for x in range(W)])
    ridge = (yy < rb[None, :]) & (yy < 38)
    fill_flat(canvas, DUNE_D, 0, 0, 320, 38, mask=ridge)
    specks(canvas, [DUNE_DD, DUNE_L, (166, 98, 38, 255)], density=0.12, seed=11, mask=ridge)
    arr = np.array(canvas)                                  # darker rim along the ridge's lower edge
    for x in range(320):
        for k, f in ((3, 0.90), (2, 0.82), (1, 0.74)):
            y = rb[x] - k
            if 0 <= y < 38:
                arr[y, x, :3] = (arr[y, x, :3].astype(np.float32) * f).astype(np.uint8)
    canvas = Image.frombytes('RGBA', (W, H), arr.tobytes())
    apron = (yy >= rb[None, :]) & (yy < 38)
    specks(canvas, [(250, 250, 166, 255), (240, 238, 120, 255), (172, 131, 106, 255)], density=0.08, seed=13, mask=apron)
    specks(canvas, [(41, 98, 32, 255), (60, 120, 42, 255), (48, 56, 8, 255)], density=0.05, seed=17, mask=apron)

    rock_a = key_sand(crop(old, 126, 52, 142, 68))         # boulder
    rock_b = key_sand(crop(old, 198, 72, 214, 88))
    cactus = key_sand(crop(old, 30, 130, 46, 146))         # tall cactus
    cactus_col = crop(old, 32, 130, 44, 146)               # 12px-wide cactus for the thin side borders
    cactus_s = key_sand(crop(old, 248, 110, 264, 126))     # small cacti

    # varied rocky/cactus base along the dune bank (keyed sprites, uneven spacing, two heights:
    # some sit on the dune at y20..36, most on the border line at y22..38); no repeated plant sprite.
    base_row = ((rock_b, 16, 22), (cactus, 38, 20), (rock_a, 56, 22), (rock_b, 74, 20), (cactus_s, 92, 22),
                (rock_a, 108, 20), (rock_b, 126, 22), (cactus, 144, 20), (rock_a, 162, 22), (rock_b, 180, 20),
                (cactus_s, 198, 22), (rock_a, 214, 20), (rock_b, 232, 22), (cactus, 250, 20), (rock_a, 268, 22),
                (rock_b, 286, 20))
    for part, bx, by in base_row:
        paste(canvas, part, bx, by)

    # 2 corner palms, keyed and placed inside the top border at the corners (bases on y38)
    paste(canvas, key_sand(crop(old, 14, 120, 30, 152)), 0, 6)      # left palm x0..16, y6..38
    paste(canvas, key_sand(crop(old, 294, 58, 310, 90)), 304, 6)    # right palm x304..320, y6..38

    # ---- 12px side borders: dark dune edge + specks + a few tall cacti (12px wide, fully inside the strip)
    for bx in (0, 308):
        fill_flat(canvas, DUNE_D, bx, 38, bx + 12, 154)
        specks(canvas, [DUNE_DD, DUNE_L, (166, 98, 38, 255)], density=0.12, seed=23 + bx,
               mask=rect_mask(bx, 38, bx + 12, 154))
    for bx, by in ((0, 46), (0, 88), (0, 128), (308, 64), (308, 104), (308, 140)):
        paste(canvas, cactus_col, bx, by)

    # ---- hazard: quicksand pool harvested from the old room (orange rim + spiral), far right edge
    hx, hy, hw, hh, _ = ARENAS[2]['hazard']
    paste(canvas, crop(old, 52, 102, 100, 126), hx, hy)

    # ---- bottom border: old bottom border band shifted down 4px (starts at y154, behind the exits)
    paste(canvas, crop(old, 0, 150, 320, 176), 0, 154)
    canvas = contact_shadow(canvas, 2, first=0.88, second=0.95)
    return canvas


# ------------------------------------------------------------------ 3 RUINS
PURPLE_D = (77, 59, 85, 255)
SAND8 = (255, 255, 139, 255)


def build_ruins():
    old = Image.open(OLD[3]).convert('RGBA')
    canvas = Image.new('RGBA', (W, H), (156, 123, 164, 255))
    # purple temple floor from two clean 32x32 crops of the old floor (covers the full 296x114 arena)
    tile_a = crop(old, 142, 98, 174, 130)
    tile_b = crop(old, 144, 73, 176, 105)
    tile_32_grid(canvas, [tile_a, tile_b], 0, 0, W, H, seed=7)

    # ---- closed top temple wall y0..38: continuous dark dotted frame + clean sand strip + a
    # continuous row of purple wall slabs + two complete orange columns and the cat plaque.
    paste(canvas, crop(old, 0, 0, 320, 10), 0, 0)          # dark dotted temple frame, full width
    fill_flat(canvas, SAND8, 0, 10, 320, 22)               # clean sand strip, full width
    specks(canvas, [(250, 250, 166, 255), (240, 238, 120, 255), (172, 131, 106, 255)], density=0.06, seed=33,
           region=(0, 10, 320, 22))
    arr = np.array(canvas)                                  # soft shadow under the frame on the sand
    for x in range(320):
        for y, f in ((10, 0.90), (11, 0.95)):
            arr[y, x, :3] = (arr[y, x, :3].astype(np.float32) * f).astype(np.uint8)
    canvas = Image.frombytes('RGBA', (W, H), arr.tobytes())
    # continuous wall slab row y22..38 (48x16 slabs from the old wall on a dark-purple mortar base)
    fill_flat(canvas, (57, 24, 82, 255), 0, 22, 320, 38)
    for x in range(0, 320, 48):
        w = min(48, 320 - x)
        paste(canvas, crop(old, 28, 26, 28 + w, 42), x, 22)
    # two complete orange temple columns (32 tall: capitals up at y6, bases on the border line y38)
    paste(canvas, crop(old, 136, 26, 152, 58), 136, 6)
    paste(canvas, crop(old, 168, 26, 184, 58), 168, 6)
    # cat plaque on the wall (14x16, complete, ends on y38)
    paste(canvas, crop(old, 116, 28, 130, 44), 116, 22)

    # ---- 12px side borders: 4px dark temple frame + 8px sand strip (no protruding props)
    paste(canvas, crop(old, 0, 38, 4, 154), 0, 38)         # left dark frame x0..4
    fill_flat(canvas, SAND8, 4, 38, 12, 154)               # left sand strip x4..12
    specks(canvas, [(250, 250, 166, 255), (240, 238, 120, 255), (172, 131, 106, 255)], density=0.07, seed=29,
           region=(4, 38, 12, 154))
    fill_flat(canvas, SAND8, 308, 38, 316, 154)            # right sand strip x308..316
    specks(canvas, [(250, 250, 166, 255), (240, 238, 120, 255), (172, 131, 106, 255)], density=0.07, seed=37,
           region=(308, 38, 316, 154))
    paste(canvas, crop(old, 316, 38, 320, 154), 316, 38)   # right dark frame x316..320

    # hazard: thorn patch harvested from the old room at its exact rect
    hx, hy, hw, hh, _ = ARENAS[3]['hazard']
    paste(canvas, crop(old, 50, 110, 98, 130), hx, hy)

    # bottom border: old bottom border shifted down 4px (starts at y154)
    paste(canvas, crop(old, 0, 150, 320, 180), 0, 154)
    canvas = contact_shadow(canvas, 3)
    return canvas


# ------------------------------------------------------------------ 4 VAULT
V_OUT = (22, 17, 19, 255)
V_D = (34, 34, 34, 255)
V_M = (72, 59, 58, 255)
V_L = (119, 92, 85, 255)
V_H = (176, 146, 126, 255)
V_HI = (211, 191, 169, 255)
V_PASS = (16, 13, 15, 255)
V_PASS_W = (40, 30, 28, 255)


def build_vault():
    old = Image.open(OLD[4]).convert('RGBA')
    canvas = Image.new('RGBA', (W, H), V_M)
    # floor from three clean 32x32 crops of the old cracked floor (full arena)
    tiles = [crop(old, 144, 60, 176, 92), crop(old, 112, 92, 144, 124), crop(old, 160, 96, 192, 128)]
    tile_32_grid(canvas, tiles, 0, 0, W, H, seed=11)

    # hazard: 2x2 floor-spike trap harvested from the old room (its own cracked floor bg)
    hx, hy, hw, hh, _ = ARENAS[4]['hazard']
    paste(canvas, crop(old, 252, 92, 284, 124), hx, hy)

    # ---- closed top wall y0..38: old wall rows 10..48 across the full width (no north gate, no gap)
    paste(canvas, crop(old, 0, 10, 140, 48), 0, 0)
    paste(canvas, crop(old, 100, 10, 140, 48), 140, 0)     # plain brick chunk closing x140..180
    paste(canvas, crop(old, 180, 10, 320, 48), 180, 0)

    # ---- 12px side walls x0..12 / x308..320, y38..150 (old wall columns) with a finished inner edge
    px = canvas.load()
    paste(canvas, crop(old, 0, 38, 12, 150), 0, 38)
    paste(canvas, crop(old, 308, 38, 320, 150), 308, 38)
    for y in range(38, 150):
        px[10, y] = V_H            # inner bevel highlight, left wall
        px[11, y] = V_D            # inner outline, left wall
        px[308, y] = V_D           # inner outline, right wall
        px[309, y] = V_H           # inner bevel highlight, right wall

    # ---- bottom wall y150..180 + the two gate mouths
    paste(canvas, crop(old, 0, 150, 320, 180), 0, 150)

    d = ImageDraw.Draw(canvas)
    px = canvas.load()

    # ---- two bottom gate openings in the wall (behind the left/right exit rects)
    for (gx, gy, gw, gh) in ARENAS[4]['gates']:
        # chunky stone jambs framing each gate opening (x-3..x and x+gw..x+gw+2)
        for jx in (gx - 3, gx + gw):
            R(d, jx, gy, jx + 2, gy + 10, V_OUT)
            R(d, jx + 1, gy + 1, jx + 1, gy + 9, V_L)
            R(d, jx + 2, gy + 1, jx + 2, gy + 9, V_D)
            px[jx + 1, gy + 2] = V_H
            px[jx + 1, gy + 6] = V_H
        R(d, gx, gy, gx + gw - 1, gy + gh - 1, V_OUT)
        R(d, gx + 1, gy + 1, gx + gw - 2, gy + 2, V_L)       # stone step lip
        R(d, gx + 1, gy + 1, gx + gw - 2, gy + 1, V_H)
        R(d, gx + 1, gy + 3, gx + gw - 2, gy + 3, V_D)
        R(d, gx + 2, gy + 4, gx + gw - 3, gy + gh - 2, V_PASS)
        # warm glow at the mouth (visible below the door art)
        for x in range(gx + 6, gx + gw - 6):
            px[x, gy + 4] = V_PASS_W
            if abs(x - (gx + gw // 2)) < 6:
                px[x, gy + 5] = (52, 36, 30, 255)

    # ---- 2 corner columns (the only non-frame props; solids [22,56,12,40] / [286,56,12,40])
    paste(canvas, crop(old, 84, 58, 100, 106), 20, 48)     # left column x20..36, y48..96
    paste(canvas, crop(old, 220, 58, 236, 106), 284, 48)   # right column x284..300, y48..96

    canvas = contact_shadow(canvas, 4)
    return canvas


# ------------------------------------------------------------------ build all
BUILDERS = {1: build_forest, 2: build_desert, 3: build_ruins, 4: build_vault}


def contact(images):
    sheet = Image.new('RGB', (1280, 720), (18, 18, 22))
    d = ImageDraw.Draw(sheet)
    labels = ['1 FOREST - open arena (296x114)', '2 DESERT - open arena (296x114)',
              '3 RUINS - open arena (296x114)', '4 VAULT - open arena (296x112)']
    for i, im in enumerate(images):
        half = im.convert('RGB').resize((640, 360), Image.NEAREST)
        x, y = (i % 2) * 640, (i // 2) * 360
        sheet.paste(half, (x, y))
        d.rectangle([x, y, x + 639, y + 14], fill=(12, 12, 16))
        d.text((x + 6, y + 2), labels[i], fill=(255, 226, 120))
    return sheet


def debug_overlay(images):
    """Overlay the wired rooms.json layout (fallback: suggested) on all four maps + 6x top-border close-ups."""
    wired = {}
    path = os.path.join(ROOMS, 'rooms.json')
    if os.path.exists(path):
        try:
            data = json.load(open(path))
            for fl in data.get('floors', []):
                for fid in (1, 2, 3, 4):
                    if str(fl.get('bg', '')).endswith(OUT[fid] + '.png'):
                        wired[fid] = fl
        except Exception:
            wired = {}
    sheet = Image.new('RGB', (1280, 720), (18, 18, 22))
    dr2 = ImageDraw.Draw(sheet)
    for i, fid in enumerate((1, 2, 3, 4)):
        im = images[fid - 1].convert('RGB')
        z = 4
        up = im.resize((W * z, H * z), Image.NEAREST)
        dr = ImageDraw.Draw(up, 'RGBA')
        fl = wired.get(fid)
        solids = fl['solids'] if fl else ARENAS[fid]['solids']
        for (x, y, w, h) in solids:
            dr.rectangle([x * z, y * z, (x + w) * z - 1, (y + h) * z - 1], outline=(255, 60, 60, 255), width=2)
            dr.rectangle([x * z, y * z, (x + w) * z - 1, (y + h) * z - 1], fill=(255, 40, 40, 45))
        hz = fl['hazards'] if fl else [list(ARENAS[fid]['hazard'])]
        for h in hz:
            x, y, w, hh = h[:4]
            dr.rectangle([x * z, y * z, (x + w) * z - 1, (y + hh) * z - 1], outline=(255, 170, 0, 255), width=2)
        covers = fl.get('covers', []) if fl else [list(c) + [3] for c in CRATE_SPOTS]
        for c in covers:
            x, y, w, h = c[:4]
            dr.rectangle([x * z, y * z, (x + w) * z - 1, (y + h) * z - 1], outline=(0, 220, 255, 255), width=2)
        for d in (fl.get('doors', []) if fl else []):
            dr.rectangle([d['x'] * z, d['y'] * z, (d['x'] + d['w']) * z - 1, (d['y'] + d['h']) * z - 1],
                         outline=(0, 255, 80, 255), width=3)
        for (x, y) in (fl.get('enemySpawns', ENEMY_SPAWNS) if fl else ENEMY_SPAWNS):
            dr.rectangle([x * z - 8, y * z - 8, x * z + 8, y * z + 8], outline=(255, 0, 255, 255), width=2)
        for (x, y) in (fl.get('playerSpawns', PLAYER_SPAWNS) if fl else PLAYER_SPAWNS):
            dr.ellipse([x * z - 10, y * z - 10, x * z + 10, y * z + 10], outline=(0, 255, 0, 255), width=2)
        for (x, y) in (fl.get('pickupSpawns', []) if fl else []):
            dr.ellipse([x * z - 8, y * z - 8, x * z + 8, y * z + 8], outline=(255, 255, 0, 255), width=2)
        half = up.resize((640, 360), Image.LANCZOS)
        px0, py0 = (i % 2) * 640, (i // 2) * 360
        sheet.paste(half, (px0, py0))
        dr2.rectangle([px0, py0, px0 + 639, py0 + 13], fill=(12, 12, 16))
        dr2.text((px0 + 6, py0 + 2),
                 f'{fid} {ARENAS[fid]["biome"]}: solids red, hazard orange, covers cyan, doors green, players green, enemies magenta, pickups yellow',
                 fill=(255, 226, 120))
    save_rgb(sheet, os.path.join(HERE, 'out', 'arenas-wired-debug.png'))
    for fid in (1, 2, 3, 4):
        im = images[fid - 1].convert('RGB').crop((100, 0, 220, 70))
        save_rgb(im.resize((im.width * 6, im.height * 6), Image.NEAREST),
                 os.path.join(HERE, 'out', 'arena-top-' + OUT[fid] + '.png'))
    print('wrote _build/out/arenas-wired-debug.png + arena-top-combat*.png')


def main():
    os.makedirs(os.path.join(ROOMS, 'previews'), exist_ok=True)
    os.makedirs(os.path.join(HERE, 'out'), exist_ok=True)
    images = []
    for fid in (1, 2, 3, 4):
        img = BUILDERS[fid]()
        save_rgb(img, os.path.join(ROOMS, OUT[fid] + '.png'))
        prev = upscale(img, 4)
        save_rgb(prev, os.path.join(ROOMS, OUT[fid] + '-preview.png'))
        images.append(img)
        print('built', OUT[fid])
    save_rgb(contact(images), os.path.join(ROOMS, 'previews', 'arenas-contact.png'))
    print('wrote previews/arenas-contact.png')
    debug_overlay(images)


if __name__ == '__main__':
    main()
