"""Shared helpers for building the four Paw & Bone room backdrops.

All art comes from the selected free packs under art-research/complement/terrain/extracted/.
Nothing here draws characters, enemies, pickups or destructible crates.
"""
import glob
import math
import os
import random
import re

import numpy as np
from PIL import Image, ImageDraw

W, H = 320, 180
PLAY = (12, 26, 308, 154)  # playfield bounds x0,y0,x1,y1

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..', '..'))
EXTRACT = os.path.join(ROOT, 'art-research/complement/terrain/extracted')
PC = os.path.join(EXTRACT, 'Pixel_Crawler_-_Free_Pack__Exterior_0.1_/Pixel Crawler - Free Pack')
PC_ENV = os.path.join(PC, 'Environment')
PC_TILES = os.path.join(PC_ENV, 'Tilesets')
PC_PROPS = os.path.join(PC_ENV, 'Props/Static')
EIGHT = os.path.join(EXTRACT, '8bitadventure/Tiles')
OX72 = os.path.join(EXTRACT, '0x72_DungeonTilesetII_v1.7/0x72_DungeonTilesetII_v1.7')

# ---------------------------------------------------------------- 8-bit tiles
_8bit_cache = {}
for _f in glob.glob(os.path.join(EIGHT, 'Overworld', '*.png')):
    _m = re.search(r'\((\d+)\)', os.path.basename(_f))
    if _m:
        _8bit_cache[int(_m.group(1))] = _f


def eight(n):
    """Return one 16x16 tile from the 8-bit Adventure Pack Overworld set."""
    return Image.open(_8bit_cache[n]).convert('RGBA')


def eight_anim(name):
    return Image.open(os.path.join(EIGHT, 'Animated', name)).convert('RGBA')


# ---------------------------------------------------------------- 0x72 frames
def ox72(name):
    return Image.open(os.path.join(OX72, 'frames', name + '.png')).convert('RGBA')


# ---------------------------------------------------------------- Pixel Crawler
_pc_tiles = {}


def pc_tile(name):
    if name not in _pc_tiles:
        _pc_tiles[name] = Image.open(os.path.join(PC_TILES, name + '.png')).convert('RGBA')
    return _pc_tiles[name]


def pc_floor(c, r):
    """One 16x16 cell of a Pixel Crawler floor atlas (Floors_Tiles)."""
    return pc_tile('Floors_Tiles').crop((c * 16, r * 16, c * 16 + 16, r * 16 + 16))


_pc_sheets = {}


def pc_sheet(rel):
    """Load a PNG from anywhere under the Pixel Crawler Environment folder."""
    if rel not in _pc_sheets:
        _pc_sheets[rel] = Image.open(os.path.join(PC_ENV, rel)).convert('RGBA')
    return _pc_sheets[rel]


def pc_prop(sheet, box):
    """Extract a sprite box (x,y,w,h) from a Pixel Crawler prop sheet (Environment-relative path)."""
    im = pc_sheet(sheet)
    x, y, w, h = box
    return im.crop((x, y, x + w, y + h))


# ---------------------------------------------------------------- canvas helpers
def new_canvas(bg=(20, 20, 24)):
    return Image.new('RGBA', (W, H), bg + (255,) if len(bg) == 3 else bg)


def paste(canvas, sprite, x, y):
    """Alpha-paste a sprite at integer top-left (may be negative / off-canvas)."""
    canvas.alpha_composite(sprite, (int(x), int(y))) if (x >= 0 and y >= 0 and x + sprite.width <= W and y + sprite.height <= H) else _paste_clip(canvas, sprite, int(x), int(y))


def _paste_clip(canvas, sprite, x, y):
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W, x + sprite.width), min(H, y + sprite.height)
    if x1 <= x0 or y1 <= y0:
        return
    crop = sprite.crop((x0 - x, y0 - y, x1 - x, y1 - y))
    canvas.alpha_composite(crop, (x0, y0))


def tile_fill(canvas, tile, x0, y0, x1, y1, mask=None, seed=0):
    """Tile `tile` (any size) into the rect [x0,x1) x [y0,y1), optionally masked."""
    tw, th = tile.size
    x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
    for ty in range(y0, y1, th):
        for tx in range(x0, x1, tw):
            cx0, cy0 = max(tx, x0), max(ty, y0)
            cx1, cy1 = min(tx + tw, x1), min(ty + th, y1)
            part = tile.crop((cx0 - tx, cy0 - ty, cx1 - tx, cy1 - ty))
            if mask is not None:
                m = mask[cy0:cy1, cx0:cx1]
                if not m.any():
                    continue
                part = part.copy()
                a = np.array(part)
                a[..., 3] = (a[..., 3].astype(np.float32) * m.astype(np.float32)).astype(np.uint8)
                part = Image.fromarray(a, 'RGBA')
            canvas.alpha_composite(part, (cx0, cy0))


def ragged_mask(cx, cy, rx, ry, seed=0, roughness=2.0, smooth=0.16, base=None):
    """Organic blob mask (float 0/1) centred on cx,cy with radii rx,ry."""
    rng = random.Random(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = (xx - cx) / float(rx)
    v = (yy - cy) / float(ry)
    d = np.sqrt(u * u + v * v)
    # low-frequency wobble from a handful of sine terms so edges read hand-placed
    wob = np.zeros((H, W), dtype=np.float32)
    for _ in range(7):
        kx = rng.uniform(0.04, 0.16)
        ky = rng.uniform(0.04, 0.16)
        ph = rng.uniform(0, 6.28)
        wob += np.sin(xx * kx + yy * ky + ph) * rng.uniform(0.35, 1.0)
    wob /= 4.0
    thr = 1.0 + wob * smooth
    mask = d < thr
    if base is not None:
        mask = base | mask
    # pixel-level fringe so the edge is 1px ragged, not aliased
    edge = mask
    fringe = np.zeros_like(mask)
    for _ in range(int(roughness * 3)):
        ox, oy = rng.randint(-1, 1), rng.randint(-1, 1)
        fringe |= np.roll(np.roll(edge, oy, axis=0), ox, axis=1)
    rng_u = np.random.default_rng(seed + 101).random((H, W))
    mask = np.where(edge, True, fringe & (rng_u < 0.35))
    return mask


def rect_mask(x0, y0, x1, y1):
    m = np.zeros((H, W), dtype=bool)
    m[int(y0):int(y1), int(x0):int(x1)] = True
    return m


def rounded_mask(x0, y0, x1, y1, r=3):
    m = np.zeros((H, W), dtype=bool)
    yy, xx = np.mgrid[0:H, 0:W]
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    hx, hy = (x1 - x0) / 2.0, (y1 - y0) / 2.0
    dx = np.maximum(np.abs(xx - cx) - (hx - r), 0)
    dy = np.maximum(np.abs(yy - cy) - (hy - r), 0)
    m = (dx * dx + dy * dy) <= r * r + 0.5
    return m


def darken(sprite, factor=0.6, tint=None, tint_amt=0.0):
    a = np.array(sprite).astype(np.float32)
    rgb = a[..., :3] * factor
    if tint is not None and tint_amt > 0:
        rgb = rgb * (1 - tint_amt) + np.array(tint, dtype=np.float32) * tint_amt
    a[..., :3] = np.clip(rgb, 0, 255)
    return Image.fromarray(a.astype(np.uint8), 'RGBA')


def noise_pixels(canvas, x0, y0, x1, y1, colors, density=0.08, seed=0, size=1, mask=None):
    """Deterministic single-pixel speckle inside a rect (for worn earth/moss)."""
    rng = random.Random(seed)
    px = canvas.load()
    for y in range(int(y0), int(y1)):
        for x in range(int(x0), int(x1)):
            if mask is not None and not mask[y, x]:
                continue
            if rng.random() < density:
                c = rng.choice(colors)
                for oy in range(size):
                    for ox in range(size):
                        if x + ox < W and y + oy < H and px[x + ox, y + oy][3] > 0:
                            px[x + ox, y + oy] = (c[0], c[1], c[2], 255)


# ---------------------------------------------------------------- previews / debug
def upscale(img, scale=4):
    return img.resize((img.width * scale, img.height * scale), Image.NEAREST)


def save_rgb(img, path):
    img.convert('RGB').save(path, optimize=True)


def debug_overlay(canvas, solids, covers, hazards, enemy_spawns, player_spawns, path=None, scale=4, labels=True):
    """Draw collision rects over the backdrop so the layout can be eyeballed."""
    dbg = canvas.copy()
    d = ImageDraw.Draw(dbg, 'RGBA')
    d.rectangle([PLAY[0], PLAY[1], PLAY[2] - 1, PLAY[3] - 1], outline=(255, 255, 255, 160))
    for (x, y, w, h) in solids:
        d.rectangle([x, y, x + w - 1, y + h - 1], outline=(255, 40, 40, 255), fill=(255, 40, 40, 50))
    for hz in hazards:
        x, y, w, h = hz[:4]
        col = (255, 160, 0, 255) if hz[4] == 0 else (0, 180, 255, 255)
        d.rectangle([x, y, x + w - 1, y + h - 1], outline=col, fill=col[:3] + (60,))
    for c in covers:
        x, y, w, h = c[:4]
        d.rectangle([x, y, x + w - 1, y + h - 1], outline=(255, 255, 0, 255), fill=(255, 255, 0, 70))
    for (x, y) in enemy_spawns:
        d.ellipse([x - 4, y - 4, x + 4, y + 4], outline=(255, 0, 255, 255), width=2)
    for (x, y) in player_spawns:
        d.ellipse([x - 5, y - 5, x + 5, y + 5], outline=(0, 255, 120, 255), width=2)
    out = upscale(dbg, scale)
    if path:
        save_rgb(out, path)
    return out
