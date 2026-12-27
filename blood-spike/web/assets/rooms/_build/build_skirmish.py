#!/usr/bin/env python3
"""Build the four skirmish ("approach") room backgrounds for Paw & Bone v0.19.0.

Two-room maps: each map opens in a skirmish chamber (maps 1-4) before the existing
guardian arena (combat1-forest.png .. combat4-vault.png, left untouched). v0.19:
every skirmish room has TWO bottom exits - the LEFT door x84..112 (SIDE -> optional
side room) and the RIGHT door x208..236 (NEXT -> guardian arena) - so both bottom
lanes read open/clear. The vault skirmish uses the guardian-style bottom wall with
BOTH gate mouths open (x82..114 and x206..238, 8 solids).

Sources (raw packs were pruned; everything is harvested from the repo itself):
  * _build/out/floor1-forest.png .. floor4-vault.png  - old rooms (tiles / props / hazards)
  * combat1-forest.png .. combat4-vault.png           - approved border strips (top / sides /
                                                        bottom), reused and adapted here
  * build_lib.py                                       - shared helpers

Each skirmish room keeps the SAME closed border strips as its guardian arena and
repaints only the open floor (x12..308, y38..154; vault y38..150) with a distinct
"approach" motif, plus one baked hazard patch at the exact rect/type wired in
skirmish.json:

  1 forest  "Glade Skirmish"      winding dirt trail + leaf litter; mire [36,108,44,22]
                                  (top border: small pond + stump)
  2 desert  "Oasis Skirmish"      wind-rippled sand + pebbles; quicksand [244,104,48,24]
                                  (top border: oasis pool + stone markers)
  3 ruins   "Ruins Skirmish"      temple-courtyard flagstones + gold runes + cracks + sand
                                  drifts; thorns [36,108,48,20] (top border: 2 extra columns;
                                  old thorn tile in the bottom border replaced by a boulder)
  4 vault   "Vault Antechamber"   carved slab grid + paw medallion + iron floor grates;
                                  spikes [246,102,32,32]; BOTH bottom gates open
                                  (x82..114 & x206..238); torches on the top wall)

Geometry is read from the authoritative skirmish.json (lead-owned; never edited here):
clear floor x12..308, closed top border [0,0,320,38], 12px sides, bottom border y154..180
(vault wall y150..180 with gate mouths x82..114 and x206..238), TWO bottom doors at
x84..112 (SIDE) and x208..236 (NEXT), vault corner columns [22,56,12,40] / [286,56,12,40],
runtime crate [160,84,16,16], player/enemy spawns.

No characters, enemies, pickups, crates, door leaves, UI or text are baked in.

Outputs (web/assets/rooms/):
  skirmish1-forest.png .. skirmish4-vault.png      320x180 opaque
  skirmish1-forest-preview.png ..                  1280x720 exact 4x nearest
  previews/skirmish-contact.png                    2x2 contact sheet 1280x720
  _build/out/skirmish-wired-debug.png              debug overlay from skirmish.json
Run:  python3 web/assets/rooms/_build/build_skirmish.py
"""
import json
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.dont_write_bytecode = True      # keep _build/ free of __pycache__

HERE = os.path.dirname(os.path.abspath(__file__))
ROOMS = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from build_lib import W, H, upscale, save_rgb, tile_fill, rect_mask  # noqa: E402

SRC = os.path.join(HERE, 'out')
OLD = {
    1: os.path.join(SRC, 'floor1-forest.png'),
    2: os.path.join(SRC, 'floor2-desert.png'),
    3: os.path.join(SRC, 'floor3-ruins.png'),
    4: os.path.join(SRC, 'floor4-vault.png'),
}
COMBAT = {
    1: os.path.join(ROOMS, 'combat1-forest.png'),
    2: os.path.join(ROOMS, 'combat2-desert.png'),
    3: os.path.join(ROOMS, 'combat3-ruins.png'),
    4: os.path.join(ROOMS, 'combat4-vault.png'),
}
OUT = {
    1: 'skirmish1-forest',
    2: 'skirmish2-desert',
    3: 'skirmish3-ruins',
    4: 'skirmish4-vault',
}
SKIRMISH_JSON = os.path.join(ROOMS, 'skirmish.json')
CONTACT = os.path.join(ROOMS, 'previews', 'skirmish-contact.png')

# ---- shared geometry (validated against skirmish.json by validate_skirmish.py)
TOP = (0, 0, 320, 38)                       # closed top border, all maps
SIDE_W = 12                                 # left/right border width
WALK = {                                    # clear arena (x0, y0, x1, y1)
    1: (12, 38, 308, 154),
    2: (12, 38, 308, 154),
    3: (12, 38, 308, 154),
    4: (12, 38, 308, 150),
}
BOTTOM_BORDER = {1: (0, 154, 320, 26), 2: (0, 154, 320, 26), 3: (0, 154, 320, 26)}
VAULT_BOTTOM = ((0, 150, 206, 30), (238, 150, 82, 30))    # one gate mouth x206..238
VAULT_COLUMNS = ((22, 56, 12, 40), (286, 56, 12, 40))     # solid props (only non-frame solids)
VAULT_COLUMN_ART = ((20, 48, 16, 48), (284, 48, 16, 48))  # full column sprites incl. overhang
RIGHT_LANE = (208, 136, 28, 18)             # right exit lane (trigger y136..150, floor to y154)
RIGHT_APPROACH = (208, 126, 28, 28)         # approach kept clear
LEFT_LANE = (84, 136, 28, 18)               # old left exit lane: CLOSED
CRATE = (160, 84, 16, 16)                   # runtime crate cover
GATE_MOUTH = (206, 150, 32, 30)             # vault: only open gate mouth (behind right lane)


def load_layout():
    with open(SKIRMISH_JSON, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return {int(fl['id']): fl for fl in data['floors']}


LAYOUT = load_layout()


def hazard_rect(fid):
    h = LAYOUT[fid]['hazards'][0]
    return int(h[0]), int(h[1]), int(h[2]), int(h[3]), int(h[4])


# =================================================================== generic helpers
def load_old(fid):
    return Image.open(OLD[fid]).convert('RGBA')


def load_combat(fid):
    return Image.open(COMBAT[fid]).convert('RGBA')


def crop(img, x0, y0, x1, y1):
    return img.crop((int(x0), int(y0), int(x1), int(y1)))


def paste(canvas, part, x, y):
    """Alpha-composite `part` at integer (x, y), clipping at the canvas edges."""
    x, y = int(x), int(y)
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W, x + part.width), min(H, y + part.height)
    if x1 <= x0 or y1 <= y0:
        return
    if (x0, y0, x1, y1) != (x, y, x + part.width, y + part.height):
        part = part.crop((x0 - x, y0 - y, x1 - x, y1 - y))
    canvas.alpha_composite(part, (x0, y0))


def specks(canvas, colors, density=0.04, seed=1, region=None, mask=None):
    """Deterministic single-pixel speckle (worn earth / sand grain / dune specks)."""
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
    tile_fill(canvas, Image.new('RGBA', (1, 1), color), x0, y0, x1, y1, mask=mask)


def floor_mask(fid):
    """True for pixels of the open floor rectangle."""
    m = np.zeros((H, W), bool)
    x0, y0, x1, yb = WALK[fid]
    m[y0:yb, x0:x1] = True
    return m


def tile_32_grid(canvas, tiles, x0, y0, x1, y1, seed=0):
    """Fill a rect with 32x32 harvested tiles (seeded, no identical neighbours, clipped)."""
    rng = random.Random(seed)
    hist = []
    for ty in range(y0, y1, 32):
        row = []
        for tx in range(x0, x1, 32):
            col_i = (tx - x0) // 32
            choices = [i for i in range(len(tiles))
                       if not (row and row[-1] == i)
                       and not (hist and len(hist[-1]) > col_i and hist[-1][col_i] == i)]
            i = rng.choice(choices) if choices else 0
            row.append(i)
            tx1, ty1 = min(tx + 32, x1), min(ty + 32, y1)
            canvas.alpha_composite(tiles[i].crop((0, 0, tx1 - tx, ty1 - ty)), (tx, ty))
        hist.append(row)


def key_sand(img):
    """Make the old 8-bit sand background transparent (keeps existing transparency)."""
    a = np.array(img.convert('RGBA'))
    r, g, b = a[..., 0].astype(int), a[..., 1].astype(int), a[..., 2].astype(int)
    sand = (r >= 210) & (g >= 200) & (b >= 70) & (b <= 205) & (np.abs(r - g) <= 16)
    sand |= (np.abs(r - 172) <= 18) & (np.abs(g - 131) <= 18) & (np.abs(b - 106) <= 18)
    a[..., 3] = np.where(sand | (a[..., 3] == 0), 0, 255).astype(np.uint8)
    return Image.frombytes('RGBA', img.size, a.tobytes())


def key_grass(img):
    """Make the old Pixel Crawler grass background transparent (for harvested props)."""
    a = np.array(img.convert('RGBA'))
    r, g, b = a[..., 0].astype(int), a[..., 1].astype(int), a[..., 2].astype(int)
    grass = (g > r + 10) & (g > b + 10) & (g > 36)
    a[..., 3] = np.where(grass, 0, 255).astype(np.uint8)
    return Image.frombytes('RGBA', img.size, a.tobytes())


def contact_shadow(canvas, fid, first=0.86, second=0.93):
    """1-2px contact shadow just inside the floor edge, so the thin borders read 'in front'."""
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


def detail_allowed(fid, spawn_clear=10, crate_clear=6, door_clear=6, hazard_clear=4):
    """Floor pixels where flat decorative detail (leaves / ripples / pebbles) may go:
    open floor only, clear of spawns, crate spot, BOTH door approaches/lanes and the
    hazard."""
    m = floor_mask(fid)
    yy, xx = np.mgrid[0:H, 0:W]
    for (sx, sy) in list(LAYOUT[fid].get('playerSpawns', [])) + list(LAYOUT[fid].get('enemySpawns', [])):
        m &= ((xx + 0.5 - sx) ** 2 + (yy + 0.5 - sy) ** 2) > spawn_clear ** 2
    for c in LAYOUT[fid].get('covers', []):
        x, y, w, h = [int(v) for v in c[:4]]
        m[max(0, y - crate_clear):y + h + crate_clear, max(0, x - crate_clear):x + w + crate_clear] = False
    for d in LAYOUT[fid].get('doors', []):
        x, y, w, h = int(d['x']), int(d['y']), int(d['w']), int(d['h'])
        m[max(0, y - 12):min(H, y + h + 6), max(0, x - door_clear):x + w + door_clear] = False
    hx, hy, hw, hh, _ = hazard_rect(fid)
    m[max(0, hy - hazard_clear):hy + hh + hazard_clear, max(0, hx - hazard_clear):hx + hw + hazard_clear] = False
    return m


def pick_points(mask, n, rng, min_dist=4):
    """Pick up to n well-spaced pixels from a boolean mask (deterministic via rng)."""
    ys, xs = np.where(mask)
    idx = list(range(len(xs)))
    rng.shuffle(idx)
    pts = []
    md2 = min_dist * min_dist
    for i in idx:
        x, y = int(xs[i]), int(ys[i])
        if all((x - px) ** 2 + (y - py) ** 2 >= md2 for px, py in pts):
            pts.append((x, y))
            if len(pts) >= n:
                break
    return pts


def polyline_mask(points, seed=0, wobble=0.10, clip=None):
    """Organic capsule-chain mask from [(x, y, radius), ...] with low-frequency edge wobble."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    px_, py_ = xx + 0.5, yy + 0.5
    rng = random.Random(seed)
    terms = [(rng.uniform(0.09, 0.2), rng.uniform(0.09, 0.2), rng.uniform(0, 6.28), rng.uniform(0.4, 1.0))
             for _ in range(4)]
    wob = np.zeros((H, W), np.float32)
    for kx, ky, ph, amp in terms:
        wob += np.sin(px_ * kx + py_ * ky + ph) * amp
    wob = wob / 2.0
    field = np.full((H, W), 1e9, np.float32)
    for (ax, ay, ar), (bx, by, br) in zip(points[:-1], points[1:]):
        dx, dy = bx - ax, by - ay
        t = np.clip(((px_ - ax) * dx + (py_ - ay) * dy) / (dx * dx + dy * dy + 1e-6), 0, 1)
        cx, cy = ax + t * dx, ay + t * dy
        r = ar + (br - ar) * t
        d = np.sqrt((px_ - cx) ** 2 + (py_ - cy) ** 2)
        field = np.minimum(field, d / r)
    m = field < (1.0 + wob * wobble)
    if clip is not None:
        m &= clip
    return m


def dilate(mask, n=1):
    m = mask.copy()
    for _ in range(n):
        m = m | np.roll(m, 1, 0) | np.roll(m, -1, 0) | np.roll(m, 1, 1) | np.roll(m, -1, 1)
    return m


def tint_slabs(canvas, xs, ys, factors):
    """Multiply each slab rectangle by a small deterministic brightness factor."""
    arr = np.array(canvas)
    for r in range(len(ys) - 1):
        for c in range(len(xs) - 1):
            f = float(factors[r][c])
            if f == 1.0:
                continue
            ya, yb, xa, xb = ys[r], ys[r + 1], xs[c], xs[c + 1]
            arr[ya:yb, xa:xb, :3] = np.clip(arr[ya:yb, xa:xb, :3].astype(np.float32) * f, 0, 255).astype(np.uint8)
    return Image.frombytes('RGBA', (W, H), arr.tobytes())


def carve_grid(canvas, x_seams, y_seams, x0, y0, x1, y1, groove, shadow, highlight, seed=0, wear=0.12):
    """Carve a beveled flagstone grid: 2px dark groove, 1px shadow above/left, 1px
    highlight below/right (light from top-left), with deterministic wear breaks."""
    arr = np.array(canvas)
    rng = random.Random(seed)

    def darken_col(x, y, f):
        arr[y, x, :3] = np.clip(arr[y, x, :3].astype(np.float32) * f, 0, 255).astype(np.uint8)

    def darken_row(y, x, f):
        arr[y, x, :3] = np.clip(arr[y, x, :3].astype(np.float32) * f, 0, 255).astype(np.uint8)

    for sx in x_seams:
        for y in range(y0, y1):
            if rng.random() < wear:
                continue
            darken_col(sx - 1, y, shadow)
            arr[y, sx] = groove
            arr[y, sx + 1] = groove
            if rng.random() > wear * 0.7:
                arr[y, sx + 2] = highlight
            else:
                darken_col(sx + 2, y, 0.9)
    for sy in y_seams:
        for x in range(x0, x1):
            if rng.random() < wear:
                continue
            darken_row(sy - 1, x, shadow)
            arr[sy, x] = groove
            arr[sy + 1, x] = groove
            if rng.random() > wear * 0.7:
                arr[sy + 2, x] = highlight
            else:
                darken_row(sy + 2, x, 0.9)
    for sx in x_seams:
        for sy in y_seams:
            arr[sy:sy + 2, sx:sx + 2] = groove
            if rng.random() < 0.6:
                arr[sy - 1, sx - 1] = groove
            if rng.random() < 0.6:
                arr[sy + 2, sx + 2] = highlight
    return Image.frombytes('RGBA', (W, H), arr.tobytes())


# =================================================================== hazard art
def draw_mud(canvas, rect, dirt_src):
    """Clean wet mud mire (slow hazard) strictly inside rect: darkened dirt + rim + bubbles.
    Reused from the approved forest arenas (see ARENA_NOTES.md)."""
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
    for pxx in range(x + 5, x + w - 6):
        col = [py for py in range(y + 1, y + h - 1) if inner2[py, pxx]]
        if col:
            py = col[0]
            if (pxx + py) % 3 != 0:
                c = arr[py, pxx][:3].astype(np.float32)
                arr[py, pxx, :3] = np.clip(c + np.array([36, 30, 14]), 0, 255).astype(np.uint8)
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


# =================================================================== 1 FOREST
FOREST_PATH = [(54, 60, 2.5), (57, 70, 6.0), (62, 82, 8.5), (70, 94, 10.0), (82, 102, 11.0),
               (96, 107, 12.0),
               (112, 111, 13.0), (134, 117, 13.5), (156, 124, 14.0), (178, 132, 14.5),
               (198, 140, 15.5), (214, 148, 17.0), (226, 158, 20.0)]

LEAF_SHAPES = [
    ((0, 0), (1, 0), (2, 0), (1, 1)),
    ((0, 0), (1, 0), (2, 0), (2, 1)),
    ((0, 0), (1, 0), (1, 1)),
    ((0, 0), (1, 0), (2, 0)),
    ((0, 0), (0, 1), (1, 1)),
    ((0, 0), (1, -1), (1, 0), (2, 0)),
]
LEAF_COLORS = [(208, 128, 46), (232, 168, 72), (172, 98, 38), (148, 80, 32),
               (218, 150, 60), (194, 112, 42), (240, 192, 92), (188, 132, 52)]


def draw_leaf(px, x, y, rng, allow):
    shape = rng.choice(LEAF_SHAPES)
    col = rng.choice(LEAF_COLORS)
    flip = rng.random() < 0.5
    pts = [(x + (-dx if flip else dx), y + dy) for dx, dy in shape]
    if not all(0 <= px_ < W and 0 <= py_ < H and allow[py_, px_] for px_, py_ in pts):
        return False
    for i, (px_, py_) in enumerate(pts):
        c = col
        if i == 0 and rng.random() < 0.6:
            c = tuple(min(255, v + 24) for v in col)
        px[px_, py_] = c + (255,)
    sx_, sy_ = x + 1, y + 2
    if 0 <= sx_ < W and 0 <= sy_ < H and allow[sy_, sx_]:
        cur = px[sx_, sy_]
        px[sx_, sy_] = (int(cur[0] * 0.82), int(cur[1] * 0.82), int(cur[2] * 0.82), 255)
    return True


def scatter_leaves(canvas, fid, path, seed=13):
    """Leaf litter on the grass near the trail, on open grass and on the trail itself."""
    px = canvas.load()
    rng = random.Random(seed)
    allowed = detail_allowed(fid)
    near = dilate(path, 7) & ~path
    for mask, n, md in ((allowed & near, 30, 5), (allowed & ~path & ~near, 20, 9), (allowed & path, 14, 7)):
        pts = pick_points(mask, n, rng, min_dist=md)
        for (x, y) in pts:
            draw_leaf(px, x, y, rng, allowed)


def draw_reed(px, x, base_y, height, seed):
    top = max(1, base_y - height)
    for y in range(top, base_y + 1):
        if 0 <= x < W:
            px[x, y] = (72, 114, 40, 255) if (y + seed) % 3 else (98, 142, 54, 255)
    for y in range(top, top + 4):
        if 0 <= y < H:
            if x - 1 >= 0:
                px[x - 1, y] = (122, 82, 40, 255)
            px[x, y] = (150, 102, 48, 255)
    for k in range(3):
        y0 = base_y - 4 - k * 2
        for j in range(3):
            xx_ = x + 1 + k // 2 + j
            yy_ = y0 - j
            if 0 <= xx_ < W and 0 <= yy_ < H and yy_ >= top:
                px[xx_, yy_] = (86, 128, 44, 255)


def draw_forest_pond(canvas, cx=33.0, cy=27.5, rx=26.0, ry=8.0):
    """Small forest pond nestled in the closed top border: mossy bank, teal water,
    ripples, lily pads and reeds."""
    arr = np.array(canvas)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = (xx + 0.5 - cx) / rx
    v = (yy + 0.5 - cy) / ry
    ang = np.arctan2(v, u)
    wob = 1.0 + 0.075 * np.sin(ang * 3 + 0.4) + 0.04 * np.sin(ang * 5 + 2.2)
    d = np.sqrt(u * u + v * v) / wob
    in_top = yy < 37.5
    bank_m = (d < 1.32) & in_top
    pond_m = (d < 1.0) & (yy < 36)
    arr[bank_m, :3] = (37, 58, 26)
    canvas = Image.frombytes('RGBA', (W, H), arr.tobytes())
    px = canvas.load()
    rng = random.Random(31)
    for y in range(15, 38):
        for x in range(0, 68):
            if bank_m[y, x] and not pond_m[y, x]:
                if d[y, x] > 1.22:
                    px[x, y] = rng.choice([(28, 44, 20, 255), (33, 52, 23, 255), (40, 62, 27, 255)])
                elif rng.random() < 0.55:
                    px[x, y] = rng.choice([(46, 72, 30, 255), (30, 48, 22, 255), (58, 84, 34, 255), (70, 98, 42, 255)])
    for y in range(16, 37):
        for x in range(0, 68):
            if not pond_m[y, x]:
                continue
            dd = d[y, x]
            if dd > 0.88:
                c = (25, 54, 54, 255)
            elif dd > 0.74:
                lit = -(u[y, x] + v[y, x]) / (math.hypot(u[y, x], v[y, x]) + 1e-6)
                if lit > 0.35 and (x + y) % 3:
                    c = (92, 138, 122, 255)
                elif lit < -0.1:
                    c = (36, 76, 72, 255)
                else:
                    c = (44, 88, 84, 255)
            else:
                c = (48, 98, 94, 255) if dd < 0.5 else (44, 90, 88, 255)
            px[x, y] = c
    for (rx0, rx1, ry_) in ((16, 24, 26), (34, 42, 24), (26, 33, 30), (44, 52, 29), (20, 27, 32)):
        for x in range(rx0, rx1):
            if pond_m[ry_, x] and d[ry_, x] < 0.74:
                px[x, ry_] = (100, 150, 132, 255)
                if x % 2 == 0:
                    px[x, ry_ - 1] = (74, 122, 112, 255)
    for (lx, ly) in ((19, 27), (33, 31), (43, 25)):
        for dx, dy in ((-2, 0), (-1, -1), (0, -1), (1, -1), (2, 0), (-1, 0), (0, 0), (1, 0), (0, 1)):
            x_, y_ = lx + dx, ly + dy
            if 0 <= x_ < W and 0 <= y_ < H and pond_m[y_, x_]:
                if (dx, dy) in ((-1, -1), (0, -1)):
                    px[x_, y_] = (92, 148, 58, 255)
                elif (dx, dy) == (0, 1):
                    px[x_, y_] = (52, 104, 38, 255)
                else:
                    px[x_, y_] = (72, 126, 46, 255)
        if 0 <= ly < H and lx + 2 < W and pond_m[ly, lx + 2]:
            px[lx + 2, ly] = (48, 98, 94, 255)
    for (bx, hgt, sd) in ((56, 16, 1), (59, 20, 2), (62, 13, 3), (5, 17, 4), (8, 12, 5)):
        draw_reed(px, bx, 33, hgt, sd)
    return canvas


def draw_stump(canvas, cx, base_y):
    """Cut tree stump with a ringed top, bark, roots and moss (top-right of the top border)."""
    px = canvas.load()
    top_y = base_y - 13
    ty = top_y + 3
    for y in range(top_y + 3, base_y + 1):
        t = (y - (top_y + 3)) / max(1, base_y - (top_y + 3))
        hw = int(round(4.0 + 2.8 * t))
        for x in range(cx - hw, cx + hw + 1):
            if x < 0 or x >= W:
                continue
            if x <= cx - hw + 1:
                c = (42, 27, 14)
            elif x < cx - hw + 3:
                c = (128, 90, 48) if (x + y) % 4 else (108, 74, 40)
            elif x > cx + hw - 2:
                c = (42, 27, 14)
            elif x > cx + hw - 4:
                c = (72, 46, 25) if (x + y) % 3 else (58, 36, 20)
            else:
                c = (100, 68, 36) if (x + y) % 5 else (84, 56, 30)
            px[x, y] = c + (255,)
    for dy in range(-3, 4):
        for dx in range(-8, 9):
            vv = (dx / 6.2) ** 2 + (dy / 2.8) ** 2
            if vv > 1.0:
                continue
            x, y = cx + dx, ty + dy
            if not (0 <= x < W and 0 <= y < H):
                continue
            if vv > 0.72:
                c = (44, 28, 14)
            elif vv > 0.42:
                c = (146, 104, 58) if (dx + dy) < 0 else (118, 82, 44)
            elif vv > 0.12:
                c = (176, 132, 80) if (dx + dy) < 0 else (152, 112, 64)
            else:
                c = (116, 80, 42)
            px[x, y] = c + (255,)
    # roots flaring at the base
    for dx, dy, c in ((-9, 0, (42, 27, 14)), (-8, 0, (98, 66, 34)), (-8, -1, (42, 27, 14)),
                      (8, 0, (42, 27, 14)), (9, 0, (42, 27, 14)), (7, 0, (72, 46, 25)),
                      (-7, 1, (42, 27, 14)), (8, 1, (42, 27, 14)), (-9, 1, (42, 27, 14))):
        x, y = cx + dx, base_y + dy
        if 0 <= x < W and 0 <= y < H:
            px[x, y] = c + (255,)
    # moss on the lower-left of the trunk
    for dx, dy in ((-5, -2), (-4, -1), (-6, -1), (-5, -3), (-7, 0), (-4, -2)):
        x, y = cx + dx, base_y + dy
        if 0 <= x < W and 0 <= y < H:
            px[x, y] = (86, 128, 46, 255) if (dx + dy) % 2 else (64, 104, 38, 255)


def draw_mushroom(px, x, y, cap=(236, 162, 64)):
    for dx, dy, c in ((1, 0, cap), (2, 0, (255, 204, 104)), (3, 0, cap),
                      (0, 1, cap), (1, 1, cap), (2, 1, cap), (3, 1, (196, 124, 48)), (4, 1, cap),
                      (2, 2, (226, 208, 162)), (2, 3, (198, 180, 136))):
        x_, y_ = x + dx, y + dy
        if 0 <= x_ < W and 0 <= y_ < H:
            px[x_, y_] = c + (255,)


def build_forest():
    fid = 1
    old = load_old(fid)
    canvas = load_combat(fid)
    x0, y0, x1, yb = WALK[fid]
    floor = floor_mask(fid)

    grass = crop(old, 181, 63, 213, 95)
    tile_fill(canvas, grass, 0, 0, W, H, mask=floor)
    specks(canvas, [(44, 112, 34, 255), (58, 138, 44, 255), (52, 128, 40, 255)], density=0.045, seed=3, mask=floor)

    # winding dirt trail through the grass (worn patch at the top-left, sweeps to the right exit)
    path = polyline_mask(FOREST_PATH, seed=5, wobble=0.11) & floor
    dirt = crop(old, 149, 113, 181, 145)
    tile_fill(canvas, dirt, 0, 0, W, H, mask=path)
    specks(canvas, [(150, 92, 48, 255), (176, 116, 62, 255), (132, 80, 42, 255)], density=0.10, seed=21, mask=path)
    arr = np.array(canvas)
    inner = path & np.roll(path, 1, 0) & np.roll(path, -1, 0) & np.roll(path, 1, 1) & np.roll(path, -1, 1)
    rim = path & ~inner
    arr[rim, :3] = (arr[rim, :3].astype(np.float32) * 0.74).astype(np.uint8)
    canvas = Image.frombytes('RGBA', (W, H), arr.tobytes())

    # leaf litter
    scatter_leaves(canvas, fid, path)

    # hazard: wet mud mire at its exact rect (left of the trail bend)
    hx, hy, hw, hh, _ = hazard_rect(fid)
    canvas = draw_mud(canvas, (hx, hy, hw, hh), dirt)

    # border overlays (all inside the closed borders)
    canvas = draw_forest_pond(canvas)
    draw_stump(canvas, 297, 37)
    px = canvas.load()
    draw_mushroom(px, 281, 34)
    draw_mushroom(px, 276, 34, cap=(226, 148, 56))

    canvas = contact_shadow(canvas, fid)
    return canvas


# =================================================================== 2 DESERT
SAND = (255, 255, 139, 255)
DUNE_D = (157, 91, 35, 255)
DUNE_DD = (132, 76, 28, 255)
DUNE_L = (176, 104, 42, 255)

# wind ripples: (x0, x1, y0, amplitude, wavelength, phase)
DESERT_RIPPLES = [
    (40, 300, 50, 3.2, 26, 0.4),
    (28, 286, 61, 2.6, 22, 1.5),
    (62, 300, 90, 3.0, 28, 2.3),
    (26, 196, 112, 2.8, 24, 0.9),
    (26, 190, 121, 2.2, 20, 2.9),
    (30, 200, 141, 2.4, 26, 1.2),
    (232, 300, 93, 2.2, 20, 2.0),
    (246, 300, 141, 2.4, 22, 0.5),
    (160, 220, 130, 2.0, 18, 1.7),
]


def draw_wind_ripples(canvas, allowed, specs):
    """Thin wind-ripple crests on open sand: pale crest line over a soft tan shadow."""
    px = canvas.load()
    for (x0, x1, y0, amp, wave, phase) in specs:
        for x in range(x0, x1):
            y = (y0 + amp * math.sin((x - x0) / wave + phase)
                 + 0.55 * amp * math.sin((x - x0) / (wave * 0.47) + phase * 2.0 + 0.8))
            yi = int(round(y))
            for dy, col in ((-1, (255, 251, 176, 255)), (0, (232, 211, 126, 255)), (1, (224, 202, 118, 255))):
                yy_ = yi + dy
                if 0 <= yy_ < H and 0 <= x < W and allowed[yy_, x]:
                    cur = px[x, yy_]
                    if cur[0] > 225 and cur[1] > 205 and 90 < cur[2] < 190:
                        px[x, yy_] = col


def draw_pebbles(canvas, allowed, n=26, seed=27):
    """Sparse tiny sand pebbles / flecks (flat floor detail)."""
    rng = random.Random(seed)
    px = canvas.load()
    for (x, y) in pick_points(allowed, n, rng, min_dist=9):
        kind = rng.randrange(3)
        if kind == 0:
            px[x, y] = (198, 162, 112, 255)
        elif kind == 1 and x + 1 < W and allowed[y, x + 1]:
            px[x, y] = (214, 180, 124, 255)
            px[x + 1, y] = (176, 140, 96, 255)
            if y + 1 < H and allowed[y + 1, x]:
                px[x, y + 1] = (240, 222, 136, 255)
        else:
            if y + 1 < H and allowed[y + 1, x]:
                px[x, y] = (190, 152, 104, 255)
                px[x, y + 1] = (224, 200, 124, 255)
                if x + 1 < W and allowed[y, x + 1]:
                    px[x + 1, y] = (204, 170, 114, 255)


def make_oasis(old):
    """64x32 (4x2 tile) oasis pond composed from the old desert room's 8-bit pond
    tiles, keyed off their sand background, with the reed and swirl tiles inside."""
    pond = Image.new('RGBA', (64, 32), (0, 0, 0, 0))
    for c, (sx, sy) in enumerate(((36, 24), (52, 24), (52, 24), (84, 24))):
        pond.alpha_composite(crop(old, sx, sy, sx + 16, sy + 16), (c * 16, 0))
    for c, (sx, sy) in enumerate(((36, 72), (52, 72), (52, 72), (84, 72))):
        pond.alpha_composite(crop(old, sx, sy, sx + 16, sy + 16), (c * 16, 16))
    pond = key_sand(pond)
    pond.alpha_composite(key_sand(crop(old, 52, 40, 68, 56)), (16, 8))   # reed
    pond.alpha_composite(key_sand(crop(old, 68, 56, 84, 72)), (32, 8))   # swirl
    return pond


def dune_drop(canvas, x0, x1, y0=20, y1=38, seed=0):
    """Re-create the closed dune-bank background (same ridge line as the arena strip)
    inside a rect so a new prop can sit there without old props peeking through."""
    arr = np.array(canvas)
    rng = random.Random(seed)
    for x in range(x0, x1):
        rb = max(33, min(38, 36 + int(round(2.0 * math.sin(x / 15.0 + 0.6) + 1.0 * math.sin(x / 5.5 + 1.7)
                                              + 0.8 * math.sin(x / 29.0 + 2.4)))))
        for y in range(y0, y1):
            if y < rb:
                c = (157, 91, 35)
                r = rng.random()
                if r < 0.12:
                    c = rng.choice([(132, 76, 28), (176, 104, 42), (166, 98, 38)])
                if y == rb - 1:
                    c = tuple(int(v * 0.74) for v in c)
                elif y == rb - 2:
                    c = tuple(int(v * 0.82) for v in c)
                elif y == rb - 3:
                    c = tuple(int(v * 0.90) for v in c)
                arr[y, x, :3] = c
            else:
                c = (255, 255, 139)
                r = rng.random()
                if r < 0.08:
                    c = rng.choice([(250, 250, 166), (240, 238, 120), (172, 131, 106)])
                elif r < 0.11:
                    c = rng.choice([(41, 98, 32), (60, 120, 42), (48, 56, 8)])
                arr[y, x, :3] = c
    return Image.frombytes('RGBA', (W, H), arr.tobytes())


MARKER_OUT = (78, 48, 26)
MARKER_HI = (255, 242, 178)
MARKER_FACE = (238, 210, 134)
MARKER_F2 = (222, 190, 114)
MARKER_SH = (198, 160, 90)
MARKER_DEEP = (158, 120, 66)
MARKER_GLYPH = (102, 66, 34)
MARKER_SAND = (220, 190, 122)
MARKER_SAND2 = (198, 166, 100)
PAW_GLYPH = ["#.#.#.#", ".......", ".#####.", ".#####."]


def marker_sprite(height=18, bg=None, art_oy=None):
    """Weathered sandstone stele with a carved paw rune, as a 16px-wide RGBA sprite.
    `bg` may be None (transparent), 'dune' (brown dune fill) or 'bottom' (4px sand lip
    over brown dune, matching the old desert bottom border)."""
    w = 16
    im = Image.new('RGBA', (w, height), (0, 0, 0, 0))
    px = im.load()
    if bg is not None:
        rng = random.Random(77)
        for y in range(height):
            for x in range(w):
                if bg == 'bottom' and y < 4:
                    c = (255, 255, 139)
                    r = rng.random()
                    if r < 0.10:
                        c = rng.choice([(250, 250, 166), (240, 238, 120), (172, 131, 106)])
                else:
                    c = (157, 91, 35)
                    r = rng.random()
                    if r < 0.10:
                        c = rng.choice([(176, 104, 42), (132, 76, 28), (166, 98, 38)])
                    elif r < 0.13:
                        c = rng.choice([(41, 98, 32), (60, 120, 42), (48, 56, 8)])
                px[x, y] = c + (255,)
    oy = (height - 17) if art_oy is None else art_oy

    def P(x, y, c):
        if 0 <= x < w and 0 <= oy + y < height:
            px[x, oy + y] = c + (255,)

    # stele silhouette: rounded cap (rows 1-3), 10px body (rows 4-11), 12px base (row 12)
    spans = {1: (6, 9), 2: (5, 10), 3: (4, 11)}
    for r in range(4, 12):
        spans[r] = (3, 12)
    spans[12] = (2, 13)
    for r, (xa, xb) in spans.items():
        for x in range(xa, xb + 1):
            if x == xa or x == xb or r == 1:
                c = MARKER_OUT
            elif r == 12:
                c = MARKER_DEEP if x > 8 else MARKER_SH
            elif x == xa + 1:
                c = MARKER_HI if r >= 3 else MARKER_FACE
            elif x == xb - 1:
                c = MARKER_DEEP
            elif x == xb - 2:
                c = MARKER_SH
            else:
                c = MARKER_F2 if (x * 3 + r * 5) % 7 == 0 else MARKER_FACE
            P(x, r, c)
    # carved paw rune + underline
    for gi, row in enumerate(PAW_GLYPH):
        for gx, ch in enumerate(row):
            if ch == '#':
                P(4 + gx, 5 + gi, MARKER_GLYPH)
    for x in range(5, 10):
        P(x, 10, MARKER_GLYPH)
    # sand mound at the foot (rows 13-16) with a couple of pebbles
    for (r, xa, xb, c) in ((13, 1, 14, MARKER_SAND), (14, 1, 14, MARKER_SAND),
                           (15, 2, 13, MARKER_SAND2), (16, 3, 12, MARKER_SAND2)):
        for x in range(xa, xb + 1):
            cc = MARKER_SAND2 if (r == 13 and (x == 1 or x == 14)) else c
            P(x, r, cc)
    P(4, 14, (176, 136, 86))
    P(11, 15, (176, 136, 86))
    return im


def build_desert():
    fid = 2
    old = load_old(fid)
    canvas = load_combat(fid)
    x0, y0, x1, yb = WALK[fid]
    floor = floor_mask(fid)

    fill_flat(canvas, SAND, x0, y0, x1, yb)
    specks(canvas, [(250, 250, 166, 255), (240, 238, 120, 255), (255, 255, 150, 255)], density=0.035, seed=3, mask=floor)

    # subtle dune shading toward the floor edges
    arr = np.array(canvas)
    for y in range(y0, yb):
        for x in range(x0, x1):
            edge = max(0.0, 1.0 - min(x - x0, x1 - 1 - x, yb - 1 - y) / 20.0)
            if edge > 0:
                f = 1.0 - 0.06 * (edge ** 1.5)
                arr[y, x, :3] = (arr[y, x, :3].astype(np.float32) * f).astype(np.uint8)
    canvas = Image.frombytes('RGBA', (W, H), arr.tobytes())

    allowed = detail_allowed(fid)
    draw_wind_ripples(canvas, allowed, DESERT_RIPPLES)
    draw_pebbles(canvas, allowed, 26, seed=27)

    # hazard: quicksand pool at its exact rect (far right edge)
    hx, hy, hw, hh, _ = hazard_rect(fid)
    paste(canvas, crop(old, 52, 102, 100, 126), hx, hy)

    # ---- top border overlay: oasis pool replaces part of the dark dune bank
    canvas = dune_drop(canvas, 16, 92, 0, 38, seed=51)
    pond = make_oasis(old)
    paste(canvas, pond, 24, 3)                         # 64x32 -> x24..88, y3..35

    # stone markers on the dune bank (dune background re-created under each, then the stele)
    for cx in (108, 214):
        canvas = dune_drop(canvas, cx, cx + 16, 20, 38, seed=60 + cx)
        paste(canvas, marker_sprite(18), cx, 20)

    canvas = contact_shadow(canvas, fid, first=0.88, second=0.95)
    return canvas


# =================================================================== 3 RUINS
SAND8 = (255, 255, 139, 255)
RUINS_XS = [12, 71, 130, 190, 249, 308]      # 5 x 3 courtyard flagstones
RUINS_YS = [38, 75, 113, 150]
RUINS_TINTS = [
    [1.00, 0.975, 1.02, 1.00, 1.015],
    [0.97, 1.015, 1.00, 1.02, 1.00],
    [1.01, 1.00, 0.975, 1.015, 1.00],
]
# gold inlay runes: (cx, cy, glyph, seed)
RUNES = [
    (42, 56, 'spiral', 1),
    (160, 56, 'sun', 2),
    (278, 56, 'eye', 3),
    (42, 94, 'eye', 4),
    (220, 94, 'diamond', 5),
    (278, 94, 'paw', 6),
    (124, 98, 'chevrons', 7),
    (278, 132, 'spiral', 8),
]
RUNES_GLYPHS = {
    'paw': [
        "X.X.X.X",
        ".......",
        ".XXXXX.",
        "XXXXXXX",
        ".XXXXX.",
    ],
    'sun': [
        "...X...",
        ".X.X.X.",
        "..XXX..",
        "XXXXXXX",
        "..XXX..",
        ".X.X.X.",
        "...X...",
    ],
    'eye': [
        ".XXXXX.",
        "X.....X",
        "X..X..X",
        "X.....X",
        ".XXXXX.",
    ],
    'spiral': [
        ".XXXXX.",
        "X.....X",
        "X.XXX.X",
        "X.X.X.X",
        "X.XXX.X",
        "X.....X",
        ".XXXXX.",
    ],
    'diamond': [
        "...X...",
        "..XXX..",
        ".X.X.X.",
        "X..X..X",
        ".X.X.X.",
        "..XXX..",
        "...X...",
    ],
    'chevrons': [
        "X.....X",
        ".X...X.",
        "..X.X..",
        "...X...",
        "..X.X..",
        ".X...X.",
        "X.....X",
    ],
}
RUNE_DARK = (76, 54, 88, 255)
RUNE_MID = (212, 182, 112, 255)
RUNE_HI = (248, 228, 164, 255)

# hairline cracks: (x0, y0, dx, dy, length, seed, wiggle)
RUINS_CRACKS = [
    (90, 44, 1.2, 0.55, 16, 3, 2.2),
    (92, 86, 1.1, 0.8, 14, 5, 2.0),
    (208, 46, 1.2, 0.6, 16, 7, 2.4),
    (250, 132, 1.1, -0.7, 11, 9, 1.8),
    (164, 124, 0.9, 0.8, 12, 11, 1.9),
]


def draw_runes(canvas):
    px = canvas.load()
    for (cx, cy, glyph, seed) in RUNES:
        rows = RUNES_GLYPHS[glyph]
        gh, gw = len(rows), len(rows[0])
        ox, oy = int(round(cx - gw / 2.0)), int(round(cy - gh / 2.0))
        rng = random.Random(seed)
        # soft dark inlay shadow (lower-right offset)
        for gy, row in enumerate(rows):
            for gx, ch in enumerate(row):
                if ch == 'X':
                    x_, y_ = ox + gx + 1, oy + gy + 1
                    if 0 <= x_ < W and 0 <= y_ < H:
                        px[x_, y_] = RUNE_DARK
        for gy, row in enumerate(rows):
            for gx, ch in enumerate(row):
                if ch != 'X':
                    continue
                x_, y_ = ox + gx, oy + gy
                if not (0 <= x_ < W and 0 <= y_ < H):
                    continue
                top_left = (gy == 0 or rows[gy - 1][gx] != 'X') or (gx == 0 or rows[gy][gx - 1] != 'X')
                px[x_, y_] = RUNE_HI if (top_left and rng.random() < 0.7) else RUNE_MID


def draw_cracks(canvas):
    px = canvas.load()
    for (x, y, dx, dy, length, seed, wiggle) in RUINS_CRACKS:
        rng = random.Random(seed)
        n = math.hypot(dx, dy)
        ux, uy = dx / n, dy / n
        fx, fy = float(x), float(y)
        for i in range(length):
            jx = rng.uniform(-wiggle, wiggle) * 0.35
            jy = rng.uniform(-wiggle, wiggle) * 0.35
            xi, yi = int(round(fx + jx)), int(round(fy + jy))
            if 0 <= xi < W and 0 <= yi < H:
                px[xi, yi] = (72, 52, 88, 255)
                if 0 <= xi + 1 < W and 0 <= yi + 1 < H:
                    px[xi + 1, yi + 1] = (178, 152, 190, 255)
            fx += ux
            fy += uy
            if i and i % 5 == 0:
                # short side branch
                bx = int(round(fx + (-uy) * 2))
                by = int(round(fy + ux * 2))
                if 0 <= bx < W and 0 <= by < H:
                    px[bx, by] = (72, 52, 88, 255)


def draw_sand_drift(canvas, cx, cy, rx, ry, seed=0, floor=None):
    """Ragged sand drift spilling into a courtyard corner (flat floor detail)."""
    arr = np.array(canvas)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rng = random.Random(seed)
    u = (xx + 0.5 - cx) / rx
    v = (yy + 0.5 - cy) / ry
    ang = np.arctan2(v, u)
    wob = (1.0 + 0.16 * np.sin(ang * 3 + seed) + 0.10 * np.sin(ang * 5 + seed * 1.7)
           + 0.06 * np.sin(ang * 7 + seed * 0.9))
    d = np.sqrt(u * u + v * v) / wob
    m = d < 1.0
    fringe = dilate(m, 1) & ~m
    rnd = np.random.default_rng(seed + 500).random((H, W))
    m = m | (fringe & (rnd < 0.45))
    if floor is not None:
        m &= floor
    # sand base + grain
    arr[m, :3] = (255, 255, 139)
    canvas = Image.frombytes('RGBA', (W, H), arr.tobytes())
    px = canvas.load()
    ys, xs = np.where(m)
    for (x, y) in zip(xs, ys):
        r = rng.random()
        if r < 0.10:
            px[int(x), int(y)] = rng.choice([(250, 250, 166, 255), (240, 238, 120, 255), (172, 131, 106, 255)])
        elif r < 0.16:
            px[int(x), int(y)] = (224, 200, 130, 255)
    # darker lower/right edge so the drift sits on the courtyard
    edge = m & ~(np.roll(m, -1, 0) & np.roll(m, -1, 1))
    inner = m & ~(np.roll(m, 1, 0) & np.roll(m, -1, 0) & np.roll(m, 1, 1) & np.roll(m, -1, 1))
    arr2 = np.array(canvas)
    arr2[edge, :3] = (arr2[edge, :3].astype(np.float32) * 0.76).astype(np.uint8)
    arr2[inner, :3] = np.clip(arr2[inner, :3].astype(np.float32) * 1.03, 0, 255).astype(np.uint8)
    canvas = Image.frombytes('RGBA', (W, H), arr2.tobytes())
    # a few loose sand grains scattered just outside the drift
    px = canvas.load()
    for _ in range(8):
        a = rng.uniform(0, 2 * math.pi)
        rad = rng.uniform(1.0, 1.5)
        x_ = int(round(cx + math.cos(a) * rx * rad))
        y_ = int(round(cy + math.sin(a) * ry * rad))
        if 0 <= x_ < W and 0 <= y_ < H and (floor is None or floor[y_, x_]):
            cur = px[x_, y_]
            if cur[0] < 200:                      # only on the purple floor, not on the sand
                px[x_, y_] = rng.choice([(250, 250, 166, 255), (240, 238, 120, 255),
                                         (255, 255, 139, 255), (172, 131, 106, 255)])
    return canvas


def draw_ruins_pebbles(canvas, allowed, n=10, seed=57):
    """A few tiny stone chips on the courtyard slabs (flat floor detail)."""
    rng = random.Random(seed)
    px = canvas.load()
    for (x, y) in pick_points(allowed, n, rng, min_dist=14):
        if rng.random() < 0.5:
            px[x, y] = (176, 150, 190, 255)
        elif x + 1 < W and allowed[y, x + 1]:
            px[x, y] = (214, 190, 224, 255)
            px[x + 1, y] = (112, 88, 128, 255)
        else:
            px[x, y] = (112, 88, 128, 255)


def build_ruins():
    fid = 3
    old = load_old(fid)
    canvas = load_combat(fid)
    x0, y0, x1, yb = WALK[fid]
    floor = floor_mask(fid)

    tiles = [crop(old, 142, 98, 174, 130), crop(old, 144, 73, 176, 105)]
    tile_32_grid(canvas, tiles, x0, y0, x1, yb, seed=7)

    # temple-courtyard flagstone grid (5 x 3 slabs, symmetric; seams clear the right lane)
    canvas = tint_slabs(canvas, RUINS_XS, RUINS_YS, RUINS_TINTS)
    canvas = carve_grid(canvas, RUINS_XS[1:-1], RUINS_YS[1:-1], x0, y0, x1, yb,
                        groove=(60, 44, 80, 255), shadow=0.82, highlight=(182, 156, 196, 255),
                        seed=17, wear=0.14)
    draw_cracks(canvas)
    draw_runes(canvas)

    # ragged sand drifts in the four corners of the courtyard + a few loose stone chips
    for (cx, cy, rx, ry, seed) in ((17, 40, 13, 5.0, 31), (303, 40, 13, 5.0, 32),
                                   (303, 149, 13, 5.0, 33), (17, 149, 13, 5.0, 34)):
        canvas = draw_sand_drift(canvas, cx, cy, rx, ry, seed=seed, floor=floor)
    draw_ruins_pebbles(canvas, detail_allowed(fid))

    # hazard: thorn patch at its exact rect (far left edge)
    hx, hy, hw, hh, _ = hazard_rect(fid)
    paste(canvas, crop(old, 50, 110, 98, 130), hx, hy)

    # ---- border overlays
    # two extra orange columns turn the top wall into a four-column colonnade
    paste(canvas, crop(old, 136, 26, 152, 58), 48, 6)
    paste(canvas, crop(old, 168, 26, 184, 58), 256, 6)

    # bottom border: the old room's thorn-vine tile is replaced by a boulder, so no second
    # hazard visual exists outside the wired rect
    paste(canvas, crop(old, 176, 150, 192, 166), 264, 156)

    canvas = contact_shadow(canvas, fid)
    return canvas


# =================================================================== 4 VAULT
VAULT_XS = [12, 76, 160, 244, 308]         # carved slab grid (seams at 76/160/244 keep BOTH lanes clear)
VAULT_YS = [38, 75, 113, 150]
VAULT_TINTS = [
    [1.00, 0.965, 1.03, 0.99],
    [0.96, 1.025, 0.99, 1.035],
    [1.02, 0.975, 1.01, 0.965],
]


def ellipse_mask(xx, yy, cx, cy, rx, ry):
    return ((xx + 0.5 - cx) / rx) ** 2 + ((yy + 0.5 - cy) / ry) ** 2 <= 1.0


def draw_paw_seal(canvas, cx, cy, r=22.0):
    """Inlaid circular paw medallion on the antechamber floor: raised field, beveled
    ring, inner groove and a pale stone paw print (flat inlay, not an obstacle)."""
    arr = np.array(canvas)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = xx + 0.5 - cx
    v = yy + 0.5 - cy
    d = np.sqrt(u * u + v * v)
    lit = -(u + v) / (d * 1.41421356 + 1e-6)
    t = np.clip((lit + 1.0) * 0.5, 0.0, 1.0)

    field = d <= r
    # field: slightly lifted stone with a subtle deterministic mottle
    mottle = (np.sin(xx * 0.83 + 0.7) + np.sin(yy * 1.37 + 0.2)) * 2.5
    col = np.array([86, 72, 68], np.float32)[None, None, :] + mottle[..., None]
    arr[field, :3] = np.clip(col[field], 0, 255).astype(np.uint8)

    lo = np.array([92, 74, 68], np.float32)
    hi = np.array([176, 146, 126], np.float32)
    bev = lo[None, None, :] * (1.0 - t[..., None]) + hi[None, None, :] * t[..., None]

    ring_outer = field & (d > r - 2.0)
    arr[ring_outer, :3] = (22, 17, 19)
    ring_bev = field & (d > r - 4.0) & (d <= r - 2.0)
    arr[ring_bev, :3] = np.clip(bev[ring_bev], 0, 255).astype(np.uint8)
    ring_inner = field & (d > r - 9.5) & (d <= r - 8.0)
    arr[ring_inner, :3] = (40, 31, 32)
    ring_inner_bev = field & (d > r - 11.0) & (d <= r - 9.5)
    arr[ring_inner_bev, :3] = np.clip(bev[ring_inner_bev] * 0.82, 0, 255).astype(np.uint8)

    # paw print: main pad + four toes (union), embossed in pale stone
    paw = ellipse_mask(xx, yy, cx, cy + 4.6, 7.0, 5.0)
    paw |= ellipse_mask(xx, yy, cx - 7.8, cy - 3.6, 2.9, 3.6)
    paw |= ellipse_mask(xx, yy, cx - 2.9, cy - 7.3, 2.7, 3.4)
    paw |= ellipse_mask(xx, yy, cx + 2.9, cy - 7.3, 2.7, 3.4)
    paw |= ellipse_mask(xx, yy, cx + 7.8, cy - 3.6, 2.9, 3.6)
    paw &= field & ~ring_outer & ~ring_bev & ~ring_inner & ~ring_inner_bev

    outl = dilate(paw, 1) & ~paw
    arr[outl, :3] = (38, 30, 30)
    base = np.array([176, 146, 126], np.float32)
    paw_hi = np.array([211, 191, 169], np.float32)
    paw_lo = np.array([120, 94, 86], np.float32)
    pw = paw_lo[None, None, :] * (1.0 - t[..., None]) + paw_hi[None, None, :] * t[..., None]
    arr[paw, :3] = np.clip(pw[paw], 0, 255).astype(np.uint8)
    # small centre glint on the main pad
    for dx, dy in ((-2, 3), (-1, 3), (-2, 4)):
        x_, y_ = int(cx) + dx, int(cy) + dy
        arr[y_, x_, :3] = base.astype(np.uint8)
    return Image.frombytes('RGBA', (W, H), arr.tobytes())


def draw_grate(canvas, x, y, w=32, h=12):
    """Recessed iron floor grate (flat floor detail): stone frame, dark maw, iron bars."""
    px = canvas.load()
    for yy_ in range(y + h, min(H, y + h + 2)):
        for xx_ in range(x + 1, x + w - 1):
            cur = px[xx_, yy_]
            px[xx_, yy_] = (int(cur[0] * 0.82), int(cur[1] * 0.82), int(cur[2] * 0.82), 255)
    for yy_ in range(y, y + h):
        for xx_ in range(x, x + w):
            px[xx_, yy_] = (34, 28, 28, 255)
    for yy_ in range(y + 1, y + h - 1):
        for xx_ in range(x + 1, x + w - 1):
            px[xx_, yy_] = (14, 12, 14, 255)
    for bx in range(x + 4, x + w - 3, 4):
        for yy_ in range(y + 1, y + h - 1):
            px[bx, yy_] = (72, 59, 58, 255)
            px[bx + 1, yy_] = (44, 36, 36, 255)
        px[bx, y + 1] = (119, 92, 85, 255)
    for xx_ in range(x + 1, x + w - 1):
        px[xx_, y + 5] = (58, 47, 46, 255)
        px[xx_, y + 6] = (38, 31, 31, 255)
    for xx_ in range(x, x + w):
        px[xx_, y] = (140, 112, 100, 255) if xx_ % 3 else (100, 80, 72, 255)
        px[xx_, y + h - 1] = (24, 19, 21, 255)
    for yy_ in range(y, y + h):
        px[x, yy_] = (119, 92, 85, 255)
        px[x + w - 1, yy_] = (24, 19, 21, 255)
    return canvas


def draw_torch(canvas, cx, cy=29.0):
    """Wall torch with warm glow on the brick wall (antechamber read, visible below the HUD)."""
    arr = np.array(canvas).astype(np.int16)
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt((xx + 0.5 - cx) ** 2 + (yy + 0.5 - cy) ** 2)
    glow = np.clip(1.0 - d / 17.0, 0.0, 1.0) ** 2
    mask = (yy < 38) & (glow > 0.01)
    add = np.stack([glow * 110.0, glow * 62.0, glow * 20.0], axis=-1)
    arr[..., :3] = np.where(mask[..., None],
                            np.clip(arr[..., :3].astype(np.float32) + add, 0, 255), arr[..., :3])
    canvas = Image.frombytes('RGBA', (W, H), arr.astype(np.uint8).tobytes())
    px = canvas.load()
    # iron bracket on the wall
    for x in range(cx - 5, cx + 6):
        px[x, 37] = (30, 23, 21, 255)
        px[x, 36] = (58, 44, 40, 255)
        px[x, 35] = (72, 59, 58, 255) if abs(x - cx) <= 3 else (34, 26, 24, 255)
    for x in (cx - 5, cx + 5):
        px[x, 33] = (58, 44, 40, 255)
        px[x, 34] = (34, 26, 24, 255)
    # handle
    for y in range(30, 36):
        px[cx - 1, y] = (70, 46, 28, 255)
        px[cx, y] = (112, 78, 44, 255)
        px[cx + 1, y] = (52, 34, 20, 255)
    # flame (drawn last, over the handle top)
    for y, w in ((30, 6), (29, 6), (28, 5), (27, 5), (26, 4), (25, 4), (24, 3), (23, 3), (22, 2), (21, 1)):
        x0 = cx - (w - 1) // 2
        for k in range(w):
            x = x0 + k
            edge = abs(k - (w - 1) / 2.0)
            if y >= 29:
                c = (220, 92, 32)
            elif edge > 1.0:
                c = (226, 100, 34)
            elif y >= 26:
                c = (255, 150, 46)
            elif y >= 24:
                c = (255, 192, 74)
            else:
                c = (255, 228, 136)
            px[x, y] = c + (255,)
    px[cx - 1, 19] = (240, 140, 48, 255)
    px[cx + 2, 20] = (230, 110, 38, 255)
    return canvas


def build_vault():
    fid = 4
    old = load_old(fid)
    canvas = load_combat(fid)
    x0, y0, x1, yb = WALK[fid]
    floor = floor_mask(fid)

    tiles = [crop(old, 144, 60, 176, 92), crop(old, 112, 92, 144, 124), crop(old, 160, 96, 192, 128)]
    tile_32_grid(canvas, tiles, x0, y0, x1, yb, seed=11)

    # antechamber slab grid
    canvas = tint_slabs(canvas, VAULT_XS, VAULT_YS, VAULT_TINTS)
    canvas = carve_grid(canvas, VAULT_XS[1:-1], VAULT_YS[1:-1], x0, y0, x1, yb,
                        groove=(24, 19, 21, 255), shadow=0.80, highlight=(134, 108, 98, 255),
                        seed=23, wear=0.12)

    # central paw medallion
    canvas = draw_paw_seal(canvas, 160.0, 120.0, 22.0)

    # iron floor grates flanking the central aisle at the base of the top wall
    canvas = draw_grate(canvas, 112, 40)
    canvas = draw_grate(canvas, 176, 40)

    # hazard: 2x2 floor-spike trap at its exact rect (far right edge)
    hx, hy, hw, hh, _ = hazard_rect(fid)
    paste(canvas, crop(old, 252, 92, 284, 124), hx, hy)

    # corner columns (the only interior props; wired solids [22,56,12,40] / [286,56,12,40])
    paste(canvas, crop(old, 84, 58, 100, 106), 20, 48)
    paste(canvas, crop(old, 220, 58, 236, 106), 284, 48)

    # torch-lit top wall
    canvas = draw_torch(canvas, 100)
    canvas = draw_torch(canvas, 220)

    canvas = contact_shadow(canvas, fid)
    return canvas


# =================================================================== contact sheet / debug
def contact_sheet(images):
    sheet = Image.new('RGB', (1280, 720), (18, 18, 22))
    d = ImageDraw.Draw(sheet)
    labels = [
        '1 FOREST - Glade Skirmish (two exits: left SIDE / right NEXT)',
        '2 DESERT - Oasis Skirmish (two exits: left SIDE / right NEXT)',
        '3 RUINS - Ruins Skirmish (two exits: left SIDE / right NEXT)',
        '4 VAULT - Vault Antechamber (two gates: left SIDE / right NEXT)',
    ]
    try:
        font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 13)
    except Exception:
        font = ImageFont.load_default()
    for i, im in enumerate(images):
        half = im.convert('RGB').resize((640, 360), Image.NEAREST)
        x, y = (i % 2) * 640, (i // 2) * 360
        sheet.paste(half, (x, y))
        d.rectangle([x, y, x + 639, y + 17], fill=(12, 12, 16))
        d.text((x + 6, y + 2), labels[i], fill=(255, 226, 120), font=font)
    return sheet


def debug_overlay(images):
    """Overlay the wired skirmish.json layout on all four maps (debug, _build/out/ only)."""
    sheet = Image.new('RGB', (1280, 720), (18, 18, 22))
    d2 = ImageDraw.Draw(sheet)
    for i, fid in enumerate((1, 2, 3, 4)):
        fl = LAYOUT[fid]
        im = images[fid - 1].convert('RGB')
        z = 2
        up = im.resize((W * z, H * z), Image.NEAREST)
        dr = ImageDraw.Draw(up, 'RGBA')
        for (x, y, w, h) in fl.get('solids', []):
            dr.rectangle([x * z, y * z, (x + w) * z - 1, (y + h) * z - 1], outline=(255, 60, 60, 255), width=2)
            dr.rectangle([x * z, y * z, (x + w) * z - 1, (y + h) * z - 1], fill=(255, 40, 40, 45))
        for hz in fl.get('hazards', []):
            x, y, w, hh = hz[:4]
            dr.rectangle([x * z, y * z, (x + w) * z - 1, (y + hh) * z - 1], outline=(255, 170, 0, 255), width=2)
        for c in fl.get('covers', []):
            x, y, w, h = c[:4]
            dr.rectangle([x * z, y * z, (x + w) * z - 1, (y + h) * z - 1], outline=(0, 220, 255, 255), width=2)
        for dd in fl.get('doors', []):
            dr.rectangle([dd['x'] * z, dd['y'] * z, (dd['x'] + dd['w']) * z - 1, (dd['y'] + dd['h']) * z - 1],
                         outline=(0, 255, 80, 255), width=3)
        for (x, y) in fl.get('enemySpawns', []):
            dr.rectangle([x * z - 8, y * z - 8, x * z + 8, y * z + 8], outline=(255, 0, 255, 255), width=2)
        for (x, y) in fl.get('playerSpawns', []):
            dr.ellipse([x * z - 10, y * z - 10, x * z + 10, y * z + 10], outline=(0, 255, 0, 255), width=2)
        px0, py0 = (i % 2) * 640, (i // 2) * 360
        sheet.paste(up, (px0, py0))
        d2.rectangle([px0, py0, px0 + 639, py0 + 15], fill=(12, 12, 16))
        d2.text((px0 + 6, py0 + 2),
                f'{fid} {OUT[fid]}: solids red, hazard orange, crate cyan, doors green, players green, enemies magenta',
                fill=(255, 226, 120))
    save_rgb(sheet, os.path.join(SRC, 'skirmish-wired-debug.png'))


def main():
    os.makedirs(os.path.join(ROOMS, 'previews'), exist_ok=True)
    os.makedirs(SRC, exist_ok=True)
    builders = {1: build_forest, 2: build_desert, 3: build_ruins, 4: build_vault}
    images = []
    for fid in (1, 2, 3, 4):
        img = builders[fid]()
        save_rgb(img, os.path.join(ROOMS, OUT[fid] + '.png'))
        save_rgb(upscale(img, 4), os.path.join(ROOMS, OUT[fid] + '-preview.png'))
        images.append(img)
        print('built', OUT[fid])
    save_rgb(contact_sheet(images), CONTACT)
    print('wrote previews/skirmish-contact.png')
    debug_overlay(images)
    print('wrote _build/out/skirmish-wired-debug.png')


if __name__ == '__main__':
    main()
