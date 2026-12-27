#!/usr/bin/env python3
"""Build the four optional side-room backgrounds for Paw & Bone v0.19.0.

side.json wires four optional treasure/elite chambers (Briar Cache, Sunscorch
Reliquary, Ruin Treasury, Vault Treasury) reached through the LEFT skirmish door
(SIDE/SHOP) and left again through the LEFT door (SHOP); the RIGHT door goes on
(NEXT). Each room keeps the same closed border strips as its biome, repaints the
open floor (x12..308, y38..154; vault y38..150) with a treasure-chamber motif and
bakes one hazard patch at the exact side.json rect/type:

  1 forest  "Briar Cache"          mossy hidden glade, clover/flowers, leaf litter and an
                                   ancient mossy stone dais with a gold paw crest at the
                                   treasure spot (160,64); briar vines + mossy rocks in the
                                   borders; mire [36,108,44,22]
  2 desert  "Sunscorch Reliquary"  sunburst inlaid dais with a gold paw crest at (160,64),
                                   radial sand rays, four terracotta sun-glyph tiles;
                                   sealed sun-shrine tablet + two steles on the dune bank;
                                   quicksand [244,104,48,24]
  3 ruins   "Ruin Treasury"        gilded flagstone grid + gold treasury medallion at
                                   (160,64), gold rune inlays, cracks, sand drifts; two
                                   green-brick treasure niches in the temple wall + gold
                                   studs on the side borders; thorns [36,108,48,20]
  4 vault   "Vault Treasury"       gilded slab grid + brass/stone vault crest dais at
                                   (160,64), gold studs, sealed vault-door relief + two
                                   torches on the top wall, both bottom gates open;
                                   spikes [246,102,32,32]

Sources: _build/out/floorN-*.png (old rooms), combatN-*.png (approved border strips),
build_lib.py and the helper library in build_skirmish.py (same _build/ folder). Raw
packs were pruned; no network. Outputs (web/assets/rooms/):
  side1-forest.png .. side4-vault.png              320x180 opaque RGB
  side1-forest-preview.png ..                      1280x720 exact 4x nearest
  previews/side-contact.png                        2x2 contact sheet 1280x720
  _build/out/side-wired-debug.png                  debug overlay from side.json
No crates, chests, characters, pickups, door leaves, UI or text are baked in.
Run:  python3 web/assets/rooms/_build/build_side.py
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
from build_lib import W, H, upscale, save_rgb, tile_fill, rect_mask, ragged_mask, darken  # noqa: E402
from build_skirmish import (  # noqa: E402
    paste, specks, fill_flat, floor_mask, tile_32_grid, key_sand, key_grass, contact_shadow,
    dilate, tint_slabs, carve_grid, pick_points, draw_mud, draw_mushroom, marker_sprite,
    dune_drop, draw_sand_drift, draw_ruins_pebbles, draw_torch, draw_wind_ripples,
    draw_pebbles, draw_leaf, LEAF_SHAPES, LEAF_COLORS, RUNES_GLYPHS,
    SAND, SAND8, DUNE_D, DUNE_DD, DUNE_L,
)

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
    1: 'side1-forest',
    2: 'side2-desert',
    3: 'side3-ruins',
    4: 'side4-vault',
}
SIDE_JSON = os.path.join(ROOMS, 'side.json')
CONTACT = os.path.join(ROOMS, 'previews', 'side-contact.png')

WALK = {1: (12, 38, 308, 154), 2: (12, 38, 308, 154), 3: (12, 38, 308, 154), 4: (12, 38, 308, 150)}
PLAYER = [(140, 138), (180, 138), (122, 120), (198, 120)]
ENEMY = [(64, 56), (256, 56), (160, 92)]
CRATES = [(96, 64, 16, 16), (208, 64, 16, 16)]
TREASURE = (160, 64)
LEFT_LANE, RIGHT_LANE = (84, 136, 28, 18), (208, 136, 28, 18)
LEFT_APPROACH, RIGHT_APPROACH = (84, 126, 28, 24), (208, 126, 28, 24)
GATE_LEFT, GATE_RIGHT = (82, 150, 32, 30), (206, 150, 32, 30)


def load_layout():
    with open(SIDE_JSON, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return {int(fl['id']): fl for fl in data['floors']}


LAYOUT = load_layout()


def hazard_rect(fid):
    h = LAYOUT[fid]['hazards'][0]
    return int(h[0]), int(h[1]), int(h[2]), int(h[3]), int(h[4])


def load_old(fid):
    return Image.open(OLD[fid]).convert('RGBA')


def load_combat(fid):
    return Image.open(COMBAT[fid]).convert('RGBA')


def crop(img, x0, y0, x1, y1):
    return img.crop((int(x0), int(y0), int(x1), int(y1)))


def side_allowed(fid):
    """Floor pixels where scattered flat detail may go: open floor only, clear of spawns,
    both crates, BOTH exits/approaches, the hazard and the treasure dais."""
    m = floor_mask(fid)
    yy, xx = np.mgrid[0:H, 0:W]
    for (sx, sy) in PLAYER + ENEMY:
        m &= ((xx + 0.5 - sx) ** 2 + (yy + 0.5 - sy) ** 2) > 10 * 10
    for c in LAYOUT[fid].get('covers', []):
        x, y, w, h = [int(v) for v in c[:4]]
        m[max(0, y - 6):y + h + 6, max(0, x - 6):x + w + 6] = False
    for d in LAYOUT[fid].get('doors', []):
        x, y, w, h = int(d['x']), int(d['y']), int(d['w']), int(d['h'])
        m[max(0, y - 12):min(H, y + h + 6), max(0, x - 6):x + w + 6] = False
    hx, hy, hw, hh, _ = hazard_rect(fid)
    m[max(0, hy - 4):hy + hh + 4, max(0, hx - 4):hx + hw + 4] = False
    m &= ((xx + 0.5 - TREASURE[0]) ** 2 + (yy + 0.5 - TREASURE[1]) ** 2) > 23 * 23
    return m


# =================================================================== dais / medallion helpers
def polar(cx, cy):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = xx + 0.5 - cx
    v = yy + 0.5 - cy
    d = np.sqrt(u * u + v * v)
    ang = np.arctan2(v, u)
    lit = -(u + v) / (d * 1.41421356 + 1e-6)
    t = np.clip((lit + 1.0) * 0.5, 0.0, 1.0)
    return xx, yy, u, v, d, ang, t


def paw_mask(xx, yy, cx, cy, sc=1.0):
    def em(ex, ey, rx, ry):
        return ((xx + 0.5 - ex) / rx) ** 2 + ((yy + 0.5 - ey) / ry) ** 2 <= 1.0
    m = em(cx, cy + 4.2 * sc, 6.2 * sc, 4.4 * sc)
    m |= em(cx - 7.1 * sc, cy - 3.4 * sc, 2.6 * sc, 3.2 * sc)
    m |= em(cx - 2.6 * sc, cy - 6.6 * sc, 2.4 * sc, 3.1 * sc)
    m |= em(cx + 2.6 * sc, cy - 6.6 * sc, 2.4 * sc, 3.1 * sc)
    m |= em(cx + 7.1 * sc, cy - 3.4 * sc, 2.6 * sc, 3.2 * sc)
    return m


def fill_paw(arr, xx, yy, cx, cy, sc, lo, hi, outline):
    """Embossed paw print: dark warm outline, shaded fill (light from top-left)."""
    u = xx + 0.5 - cx
    v = yy + 0.5 - cy
    d = np.sqrt(u * u + v * v)
    t = np.clip((-(u + v) / (d * 1.41421356 + 1e-6) + 1.0) * 0.5, 0.0, 1.0)
    m = paw_mask(xx, yy, cx, cy, sc)
    outl = dilate(m, 1) & ~m
    arr[outl, :3] = outline
    lo_a = np.array(lo, np.float32)
    hi_a = np.array(hi, np.float32)
    col = lo_a[None, None, :] * (1.0 - t[..., None]) + hi_a[None, None, :] * t[..., None]
    arr[m, :3] = np.clip(col[m], 0, 255).astype(np.uint8)


def draw_cache_dais(canvas, cx=160.0, cy=64.0, r=22.0):
    """Ancient mossy stone dais (Briar Cache) with radial joints, moss and a gold paw crest."""
    arr = np.array(canvas)
    xx, yy, u, v, d, ang, t = polar(cx, cy)
    field = d <= r
    mott = (np.sin(xx * 0.71 + 0.4) + np.sin(yy * 1.13 + 1.1)) * 5.0
    col = np.array([112, 116, 96], np.float32)[None, None, :] + mott[..., None]
    arr[field, :3] = np.clip(col[field], 0, 255).astype(np.uint8)
    m_ang = np.sin(ang * 5.0 + 0.9) + 0.6 * np.sin(ang * 9.0 + 2.1)
    moss = field & (d > r - 9.5) & (d < r - 4.0) & (m_ang > 0.22)
    arr[moss, :3] = (74, 112, 48)
    for k in range(8):
        a = k * math.pi / 4.0 + 0.2
        for rad in np.arange(r - 10.0, r - 4.0, 0.7):
            x_ = int(round(cx + math.cos(a) * rad))
            y_ = int(round(cy + math.sin(a) * rad))
            if 0 <= x_ < W and 0 <= y_ < H and field[y_, x_] and not moss[y_, x_]:
                arr[y_, x_, :3] = (58, 66, 44)
    arr[field & (d > r - 2.0), :3] = (44, 54, 38)
    lo = np.array([96, 102, 82], np.float32)
    hi = np.array([176, 172, 144], np.float32)
    bev = lo[None, None, :] * (1.0 - t[..., None]) + hi[None, None, :] * t[..., None]
    ring_bev = field & (d > r - 4.0) & (d <= r - 2.0)
    arr[ring_bev, :3] = np.clip(bev[ring_bev], 0, 255).astype(np.uint8)
    arr[field & (d > r - 12.5) & (d <= r - 11.5), :3] = (50, 60, 42)
    ring_bev2 = field & (d > r - 13.5) & (d <= r - 12.5)
    arr[ring_bev2, :3] = np.clip(bev[ring_bev2] * 0.92, 0, 255).astype(np.uint8)
    for k in range(8):
        a = k * math.pi / 4.0 + math.pi / 8.0
        x_ = int(round(cx + math.cos(a) * (r - 7.5)))
        y_ = int(round(cy + math.sin(a) * (r - 7.5)))
        for dx, dy, c in ((0, 0, (252, 232, 166)), (1, 0, (224, 188, 104)),
                          (1, 1, (150, 116, 60)), (0, 1, (200, 164, 86))):
            arr[y_ + dy, x_ + dx, :3] = c
    disc = field & (d <= r - 11.5)
    arr[disc, :3] = (150, 148, 116)
    fill_paw(arr, xx, yy, cx, cy, 0.98, (176, 142, 72), (252, 232, 166), (86, 70, 40))
    return Image.frombytes('RGBA', (W, H), arr.astype(np.uint8).tobytes())


def draw_sun_dais(canvas, cx=160.0, cy=64.0, r=22.0):
    """Sunburst reliquary dais (Sunscorch Reliquary): terracotta/gold rays + gold paw crest."""
    arr = np.array(canvas)
    xx, yy, u, v, d, ang, t = polar(cx, cy)
    field = d <= r
    arr[field, :3] = (176, 108, 48)
    sector = (ang + math.pi) / (2.0 * math.pi / 16.0)
    ray = (np.floor(sector).astype(int) % 2 == 0)
    arr[field & ray, :3] = (226, 166, 70)
    frac = sector - np.floor(sector)
    arr[field & ((frac < 0.07) | (frac > 0.93)), :3] = (112, 68, 36)
    # outer groove, outer band + studs, gold ring, groove, ray field, groove, disc
    arr[field & (d > r - 2.0), :3] = (92, 56, 32)
    band = field & (d > r - 4.0) & (d <= r - 2.0)
    arr[band, :3] = (196, 124, 52)
    for k in range(8):
        a = k * math.pi / 4.0 + math.pi / 8.0
        x_ = int(round(cx + math.cos(a) * (r - 3.0)))
        y_ = int(round(cy + math.sin(a) * (r - 3.0)))
        for dx, dy, c in ((0, 0, (255, 240, 180)), (1, 0, (250, 214, 116)),
                          (1, 1, (196, 142, 66)), (0, 1, (226, 174, 88))):
            arr[y_ + dy, x_ + dx, :3] = c
    lo = np.array([196, 142, 66], np.float32)
    hi = np.array([255, 240, 180], np.float32)
    bev = lo[None, None, :] * (1.0 - t[..., None]) + hi[None, None, :] * t[..., None]
    ring = field & (d > r - 5.0) & (d <= r - 4.0)
    arr[field & (d > r - 5.0) & (d <= r - 4.0), :3] = (104, 64, 36)
    gold_ring = field & (d > r - 6.0) & (d <= r - 5.0)
    arr[gold_ring, :3] = np.clip(bev[gold_ring], 0, 255).astype(np.uint8)
    arr[field & (d > r - 6.5) & (d <= r - 6.0), :3] = (104, 64, 36)
    # central terracotta disc with beveled rim + gold paw
    disc = field & (d <= r - 9.5)
    arr[disc, :3] = (196, 124, 52)
    rim = field & (d > r - 10.5) & (d <= r - 9.5)
    arr[rim, :3] = np.clip(bev[rim] * 0.95, 0, 255).astype(np.uint8)
    arr[field & (d > r - 11.5) & (d <= r - 10.5), :3] = (104, 64, 36)
    inner = field & (d <= r - 11.5)
    arr[inner, :3] = (186, 112, 46)
    fill_paw(arr, xx, yy, cx, cy, 1.02, (214, 156, 70), (255, 240, 180), (92, 56, 32))
    return Image.frombytes('RGBA', (W, H), arr.astype(np.uint8).tobytes())


def draw_treasury_seal(canvas, cx=160.0, cy=64.0, r=22.0):
    """Gilded temple-treasury medallion (Ruin Treasury): gold rings, studs and a gold paw."""
    arr = np.array(canvas)
    xx, yy, u, v, d, ang, t = polar(cx, cy)
    field = d <= r
    arr[field, :3] = (112, 86, 126)
    arr[field & (d > r - 2.0), :3] = (50, 36, 72)
    lo = np.array([150, 116, 76], np.float32)
    hi = np.array([252, 232, 168], np.float32)
    bev = lo[None, None, :] * (1.0 - t[..., None]) + hi[None, None, :] * t[..., None]
    band = field & (d > r - 5.0) & (d <= r - 2.0)
    arr[band, :3] = np.clip(bev[band], 0, 255).astype(np.uint8)
    for k in range(8):
        a = k * math.pi / 4.0 + math.pi / 8.0
        x_ = int(round(cx + math.cos(a) * (r - 3.5)))
        y_ = int(round(cy + math.sin(a) * (r - 3.5)))
        for dx, dy, c in ((0, 0, (255, 240, 176)), (1, 0, (230, 194, 116)),
                          (1, 1, (120, 90, 56)), (0, 1, (200, 164, 92))):
            arr[y_ + dy, x_ + dx, :3] = c
    arr[field & (d > r - 6.0) & (d <= r - 5.0), :3] = (60, 44, 80)
    inner = field & (d > r - 10.5) & (d <= r - 6.0)
    arr[inner, :3] = (104, 80, 118)
    for k in range(12):
        a = k * math.pi / 6.0 + 0.1
        x_ = int(round(cx + math.cos(a) * (r - 8.5)))
        y_ = int(round(cy + math.sin(a) * (r - 8.5)))
        if 0 <= x_ < W and 0 <= y_ < H:
            arr[y_, x_, :3] = (252, 232, 168)
            arr[y_ + 1, x_, :3] = (200, 164, 92)
    arr[field & (d > r - 11.5) & (d <= r - 10.5), :3] = (60, 44, 80)
    disc = field & (d <= r - 11.5)
    arr[disc, :3] = (92, 72, 106)
    fill_paw(arr, xx, yy, cx, cy, 0.96, (186, 150, 78), (252, 232, 168), (66, 46, 80))
    return Image.frombytes('RGBA', (W, H), arr.astype(np.uint8).tobytes())


def draw_vault_treasury_seal(canvas, cx=160.0, cy=64.0, r=22.0):
    """Gilded vault-crest dais (Vault Treasury): brass ring, rivets, tick marks, gold paw."""
    arr = np.array(canvas)
    xx, yy, u, v, d, ang, t = polar(cx, cy)
    field = d <= r
    arr[field, :3] = (98, 82, 76)
    arr[field & (d > r - 2.0), :3] = (24, 19, 21)
    lo = np.array([150, 112, 60], np.float32)
    hi = np.array([250, 226, 150], np.float32)
    bev = lo[None, None, :] * (1.0 - t[..., None]) + hi[None, None, :] * t[..., None]
    ring = field & (d > r - 5.0) & (d <= r - 2.0)
    arr[ring, :3] = np.clip(bev[ring], 0, 255).astype(np.uint8)
    for k in range(8):
        a = k * math.pi / 4.0 + math.pi / 8.0
        x_ = int(round(cx + math.cos(a) * (r - 3.5)))
        y_ = int(round(cy + math.sin(a) * (r - 3.5)))
        for dx, dy, c in ((0, 0, (255, 238, 170)), (1, 0, (222, 184, 98)),
                          (1, 1, (120, 88, 48)), (0, 1, (188, 148, 78))):
            arr[y_ + dy, x_ + dx, :3] = c
    arr[field & (d > r - 6.0) & (d <= r - 5.0), :3] = (44, 34, 32)
    band = field & (d > r - 10.0) & (d <= r - 6.0)
    arr[band, :3] = (86, 72, 68)
    for k in range(12):
        a = k * math.pi / 6.0 + 0.1
        for rad in (r - 8.8, r - 8.0, r - 7.2):
            x_ = int(round(cx + math.cos(a) * rad))
            y_ = int(round(cy + math.sin(a) * rad))
            if 0 <= x_ < W and 0 <= y_ < H:
                arr[y_, x_, :3] = (214, 178, 96)
    arr[field & (d > r - 11.0) & (d <= r - 10.0), :3] = (44, 34, 32)
    disc = field & (d <= r - 11.0)
    arr[disc, :3] = (84, 70, 66)
    fill_paw(arr, xx, yy, cx, cy, 0.98, (170, 134, 68), (255, 238, 170), (54, 40, 36))
    return Image.frombytes('RGBA', (W, H), arr.astype(np.uint8).tobytes())


def draw_vault_wall_seal(canvas, cx=160, cy=21, r=12):
    """Sealed brass/iron vault-door relief on the top wall (Vault Treasury; closed decor)."""
    arr = np.array(canvas)
    xx, yy, u, v, d, ang, t = polar(float(cx), float(cy))
    field = d <= r
    lo = np.array([150, 112, 60], np.float32)
    hi = np.array([250, 226, 150], np.float32)
    bev = lo[None, None, :] * (1.0 - t[..., None]) + hi[None, None, :] * t[..., None]
    arr[field, :3] = (38, 30, 28)
    ring = field & (d > r - 3.0) & (d <= r - 1.0)
    arr[ring, :3] = np.clip(bev[ring], 0, 255).astype(np.uint8)
    for k in range(8):
        a = k * math.pi / 4.0
        x_ = int(round(cx + math.cos(a) * (r - 2.0)))
        y_ = int(round(cy + math.sin(a) * (r - 2.0)))
        arr[y_, x_, :3] = (255, 240, 176)
    face = field & (d <= r - 3.0)
    arr[face, :3] = (86, 70, 64)
    for k in range(8):
        a = k * math.pi / 4.0 + math.pi / 8.0
        for rad in np.arange(3.0, r - 3.0, 0.6):
            x_ = int(round(cx + math.cos(a) * rad))
            y_ = int(round(cy + math.sin(a) * rad))
            if 0 <= x_ < W and 0 <= y_ < H and face[y_, x_]:
                arr[y_, x_, :3] = (214, 178, 96) if rad > 4.2 else (180, 144, 76)
    hub = field & (d <= 3.2)
    arr[hub, :3] = np.clip(bev[hub], 0, 255).astype(np.uint8)
    for dx, dy, c in ((0, 0, (255, 240, 176)), (1, 0, (222, 184, 98)),
                      (0, 1, (150, 112, 60)), (1, 1, (86, 70, 64))):
        arr[cy + dy, cx + dx, :3] = c
    return Image.frombytes('RGBA', (W, H), arr.astype(np.uint8).tobytes())


# =================================================================== small inlays / decor
def draw_glyph(px, cx, cy, glyph, mid=(212, 182, 112), hi=(248, 228, 164), dark=(76, 54, 88), rng=None):
    """Gold inlaid rune glyph (7x7 max) with a dark lower-right inlay shadow."""
    rows = RUNES_GLYPHS[glyph]
    gh, gw = len(rows), len(rows[0])
    ox, oy = int(round(cx - gw / 2.0)), int(round(cy - gh / 2.0))
    for gy, row in enumerate(rows):
        for gx, ch in enumerate(row):
            if ch == 'X':
                x_, y_ = ox + gx + 1, oy + gy + 1
                if 0 <= x_ < W and 0 <= y_ < H:
                    px[x_, y_] = dark + (255,)
    for gy, row in enumerate(rows):
        for gx, ch in enumerate(row):
            if ch != 'X':
                continue
            x_, y_ = ox + gx, oy + gy
            if not (0 <= x_ < W and 0 <= y_ < H):
                continue
            top_left = (gy == 0 or rows[gy - 1][gx] != 'X') or (gx == 0 or rows[gy][gx - 1] != 'X')
            px[x_, y_] = (hi if (top_left and (rng is None or rng.random() < 0.7)) else mid) + (255,)


def draw_sun_tile(canvas, x, y, glyph):
    """9x9 terracotta inlaid tile with a pale-gold glyph (flat floor detail)."""
    px = canvas.load()
    for yy_ in range(9):
        for xx_ in range(9):
            edge = xx_ in (0, 8) or yy_ in (0, 8)
            c = (92, 56, 32) if edge else ((196, 124, 52) if (xx_ + yy_) % 4 else (176, 108, 48))
            px[x + xx_, y + yy_] = c + (255,)
    rows = RUNES_GLYPHS[glyph]
    ox, oy = x + 1, y + 1
    for gy, row in enumerate(rows):
        for gx, ch in enumerate(row):
            if ch != 'X':
                continue
            x_, y_ = ox + gx, oy + gy
            if (gx == 0 or row[gx - 1] != 'X') or (gy == 0 or rows[gy - 1][gx] != 'X'):
                px[x_, y_] = (255, 240, 180, 255)
            else:
                px[x_, y_] = (250, 214, 116, 255)


def draw_gold_stud(canvas, x, y, hi=(255, 238, 170), a=(222, 184, 98), b=(120, 88, 48), c=(188, 148, 78)):
    px = canvas.load()
    for dx, dy, col in ((0, 0, hi), (1, 0, a), (1, 1, b), (0, 1, c)):
        if 0 <= x + dx < W and 0 <= y + dy < H:
            px[x + dx, y + dy] = col + (255,)


def draw_flower(px, x, y, petal=(240, 236, 208), center=(250, 214, 96)):
    for dx, dy, c in ((-1, 0, petal), (1, 0, petal), (0, -1, petal), (0, 1, petal), (0, 0, center)):
        xx_, yy_ = x + dx, y + dy
        if 0 <= xx_ < W and 0 <= yy_ < H:
            px[xx_, yy_] = c + (255,)


def draw_vine(canvas, x0, y0, x1, y1, amp=2.0, wave=9.0, seed=0,
              color=(52, 64, 32), hi=(92, 108, 50), thorn=(36, 46, 26), leaf=(72, 96, 44)):
    px = canvas.load()
    rng = random.Random(seed)
    n = int(max(abs(x1 - x0), abs(y1 - y0)))
    for i in range(n + 1):
        t = i / max(1, n)
        x = x0 + (x1 - x0) * t
        y = y0 + (y1 - y0) * t + amp * math.sin(t * (abs(x1 - x0) + abs(y1 - y0)) / wave + seed)
        xi, yi = int(round(x)), int(round(y))
        if 0 <= xi < W and 0 <= yi < H:
            px[xi, yi] = color + (255,)
            if i % 4 < 2 and 0 <= yi - 1 < H:
                px[xi, yi - 1] = hi + (255,)
        if i % 7 == 3:
            lx, ly = xi + rng.choice((-1, 1)), yi + rng.choice((-1, 0, 1))
            if 0 <= lx < W and 0 <= ly < H:
                px[lx, ly] = leaf + (255,)
        if i % 11 == 6 and 0 <= yi + 1 < H:
            px[xi, yi + 1] = thorn + (255,)


def draw_sun_tablet(canvas, x0=146, y0=12, w=28, h=26):
    """Carved sandstone shrine tablet with a gold sun disc (Sunscorch Reliquary top wall)."""
    px = canvas.load()
    OUT, HI, FACE, F2, SH, DEEP = (86, 54, 30), (255, 242, 178), (232, 200, 124), (214, 178, 104), (196, 158, 88), (150, 112, 64)
    for y in range(h):
        for x in range(w):
            if x == 0 or x == w - 1 or y == 0 or y == h - 1:
                c = OUT
            elif x == 1 or y == 1:
                c = HI
            elif x == w - 2 or y == h - 2:
                c = DEEP
            elif x == w - 3 or y == h - 3:
                c = SH
            else:
                c = F2 if (x * 5 + y * 3) % 11 == 0 else FACE
            px[x0 + x, y0 + y] = c + (255,)
    for y in range(4, h - 6):
        for x in range(4, w - 4):
            px[x0 + x, y0 + y] = (206, 170, 100, 255)
    for x in range(6, w - 6, 3):
        px[x0 + x, y0 + 4] = (150, 112, 64, 255)
        px[x0 + x, y0 + h - 7] = (150, 112, 64, 255)
    cx, cy = x0 + w // 2, y0 + 12
    for dy in range(-7, 8):
        for dx in range(-7, 8):
            rr = math.hypot(dx, dy)
            if rr > 6.6:
                continue
            if rr > 5.6:
                c = (120, 72, 38)
            elif rr > 4.8:
                c = (250, 206, 104) if (dx + dy) < 0 else (196, 142, 66)
            elif rr > 2.2:
                c = (255, 228, 140) if (dx + dy) < -1 else ((250, 206, 104) if (dx + dy) < 1 else (226, 166, 70))
            else:
                c = (196, 126, 52)
            px[cx + dx, cy + dy] = c + (255,)
    for k in range(8):
        a = k * math.pi / 4.0
        for rad in (7.4, 8.6):
            x_ = int(round(cx + math.cos(a) * rad))
            y_ = int(round(cy + math.sin(a) * rad))
            if x0 + 4 <= x_ < x0 + w - 4 and y0 + 4 <= y_ < y0 + h - 6:
                px[x_, y_] = ((255, 240, 180) if k % 2 == 0 else (250, 214, 116)) + (255,)
    for y in (h - 2, h - 1):
        for x in range(-1, w + 1):
            xx_ = x0 + x
            if 0 <= xx_ < W:
                c = OUT if (x < 0 or x >= w or y == h - 1) else (DEEP if x in (0, w - 1) else SH)
                px[xx_, y0 + y] = c + (255,)
    return canvas


def draw_side_cracks(canvas, cracks):
    """Hairline cracks: (x, y, dx, dy, length, seed, wiggle)."""
    px = canvas.load()
    for (x, y, dx, dy, length, seed, wiggle) in cracks:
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
                bx = int(round(fx + (-uy) * 2))
                by = int(round(fy + ux * 2))
                if 0 <= bx < W and 0 <= by < H:
                    px[bx, by] = (72, 52, 88, 255)


def scatter_leaves(canvas, allowed, n=32, seed=13, min_dist=6):
    rng = random.Random(seed)
    px = canvas.load()
    for (x, y) in pick_points(allowed, n, rng, min_dist=min_dist):
        draw_leaf(px, x, y, rng, allowed)


def scatter_chips(canvas, allowed, colors, n=14, seed=41, min_dist=11):
    """Tiny 1-2px inlay chips / flecks (flat floor detail)."""
    rng = random.Random(seed)
    px = canvas.load()
    for (x, y) in pick_points(allowed, n, rng, min_dist=min_dist):
        if rng.random() < 0.5:
            px[x, y] = rng.choice(colors) + (255,)
        elif x + 1 < W and allowed[y, x + 1]:
            c = rng.choice(colors)
            px[x, y] = c + (255,)
            px[x + 1, y] = tuple(max(0, v - 36) for v in c) + (255,)
        else:
            px[x, y] = rng.choice(colors) + (255,)


# =================================================================== 1 FOREST - Briar Cache
def build_side1():
    fid = 1
    old = load_old(1)
    canvas = load_combat(1)
    x0, y0, x1, yb = WALK[fid]
    floor = floor_mask(fid)
    allowed = side_allowed(fid)

    grass = crop(old, 181, 63, 213, 95)
    tile_fill(canvas, grass, 0, 0, W, H, mask=floor)
    specks(canvas, [(44, 112, 34, 255), (58, 138, 44, 255), (52, 128, 40, 255)], density=0.05, seed=3, mask=floor)

    # mossy patches (flat, darker green glade)
    moss_tile = darken(grass, 0.86, tint=(46, 96, 34), tint_amt=0.35)
    moss_any = np.zeros((H, W), bool)
    for (mx, my, rx, ry, sd) in ((108, 98, 25, 12, 5), (214, 100, 25, 12, 7), (58, 82, 18, 10, 9),
                                 (262, 84, 17, 9, 11), (164, 122, 21, 8, 13)):
        blob = ragged_mask(mx, my, rx, ry, seed=sd, roughness=1.4, smooth=0.14) & allowed & floor
        tile_fill(canvas, moss_tile, 0, 0, W, H, mask=blob)
        specks(canvas, [(48, 96, 34, 255), (62, 112, 42, 255), (38, 84, 28, 255)], density=0.12, seed=sd + 50, mask=blob)
        arr = np.array(canvas)
        inner = blob & np.roll(blob, 1, 0) & np.roll(blob, -1, 0) & np.roll(blob, 1, 1) & np.roll(blob, -1, 1)
        rim = blob & ~inner
        arr[rim, :3] = (arr[rim, :3].astype(np.float32) * 0.88).astype(np.uint8)
        canvas = Image.frombytes('RGBA', (W, H), arr.tobytes())
        moss_any |= blob

    # clover clusters on the glade
    rng = random.Random(11)
    px = canvas.load()
    for (x, y) in pick_points(allowed, 30, rng, min_dist=9):
        for dx, dy, c in ((0, 0, (72, 146, 48)), (1, 0, (60, 132, 42)), (0, 1, (48, 112, 34)), (1, 1, (84, 158, 56))):
            if 0 <= x + dx < W and 0 <= y + dy < H and allowed[y + dy, x + dx]:
                px[x + dx, y + dy] = c + (255,)

    # autumn leaf litter
    scatter_leaves(canvas, allowed, n=36, seed=13)

    # small glade flowers (three colour variants), kept clear of spawns/crates/lanes
    rng = random.Random(17)
    px = canvas.load()
    variants = [((240, 236, 208), (250, 214, 96)), ((250, 226, 116), (236, 162, 64)), ((222, 184, 234), (250, 214, 96))]
    for i, (x, y) in enumerate(pick_points(allowed, 11, rng, min_dist=22)):
        petal, center = variants[i % len(variants)]
        draw_flower(px, x, y, petal, center)
        if i % 2 == 0 and allowed[y + 1, x] if y + 1 < H else False:
            px[x, y + 1] = (44, 96, 34, 255)

    # treasure dais (mossy ancient stone ring with a gold paw crest)
    canvas = draw_cache_dais(canvas, 160.0, 64.0, 22.0)
    # a loose ring of tiny flowers / clover just outside the dais rim
    px = canvas.load()
    for k in range(8):
        a = k * math.pi / 4.0 + 0.35
        x_, y_ = int(round(160 + math.cos(a) * 26.0)), int(round(64 + math.sin(a) * 26.0))
        if 0 <= x_ < W and 0 <= y_ < H and allowed[y_, x_]:
            if k % 2 == 0:
                draw_flower(px, x_, y_, (240, 236, 208), (250, 214, 96))
            else:
                px[x_, y_] = (84, 158, 56, 255)
                if x_ + 1 < W and allowed[y_, x_ + 1]:
                    px[x_ + 1, y_] = (60, 132, 42, 255)

    # hazard: wet mud mire at its exact rect
    hx, hy, hw, hh, _ = hazard_rect(fid)
    dirt = crop(old, 149, 113, 181, 145)
    canvas = draw_mud(canvas, (hx, hy, hw, hh), dirt)

    # ---- border overlays (Briar Cache: mossy boulders + briar vines in the closed borders)
    rock_g = key_grass(crop(old, 82, 56, 112, 86))
    rock_b = key_grass(crop(old, 212, 60, 242, 88))
    paste(canvas, rock_g, 18, 7)
    paste(canvas, rock_b, 272, 9)
    for seg in ((44, 23, 118, 31, 2.0, 9, 1), (112, 28, 200, 32, 1.8, 10, 2), (190, 30, 264, 23, 2.0, 9, 3),
                (70, 20, 72, 33, 1.2, 7, 4), (248, 21, 250, 33, 1.2, 7, 5), (150, 26, 180, 29, 1.0, 8, 6),
                (5, 48, 8, 100, 1.6, 9, 7), (8, 96, 4, 148, 1.8, 9, 8),
                (314, 52, 311, 104, 1.6, 9, 9), (312, 100, 316, 148, 1.8, 9, 10),
                (16, 160, 70, 168, 1.8, 9, 11), (250, 164, 304, 158, 1.8, 9, 12)):
        draw_vine(canvas, *seg)
    px = canvas.load()
    draw_mushroom(px, 58, 33)
    draw_mushroom(px, 63, 34, cap=(226, 148, 56))
    for (fx, fy, petal, center) in ((82, 34, (240, 236, 208), (250, 214, 96)),
                                    (256, 35, (222, 184, 234), (250, 214, 96)),
                                    (30, 34, (250, 226, 116), (236, 162, 64))):
        draw_flower(px, fx, fy, petal, center)

    canvas = contact_shadow(canvas, fid)
    return canvas


# =================================================================== 2 DESERT - Sunscorch Reliquary
def build_side2():
    fid = 2
    old = load_old(2)
    canvas = load_combat(2)
    x0, y0, x1, yb = WALK[fid]
    floor = floor_mask(fid)
    allowed = side_allowed(fid)

    fill_flat(canvas, SAND, x0, y0, x1, yb)
    specks(canvas, [(250, 250, 166, 255), (240, 238, 120, 255), (255, 255, 150, 255)], density=0.035, seed=3, mask=floor)
    arr = np.array(canvas)
    for y in range(y0, yb):
        for x in range(x0, x1):
            edge = max(0.0, 1.0 - min(x - x0, x1 - 1 - x, yb - 1 - y) / 20.0)
            if edge > 0:
                f = 1.0 - 0.06 * (edge ** 1.5)
                arr[y, x, :3] = (arr[y, x, :3].astype(np.float32) * f).astype(np.uint8)
    canvas = Image.frombytes('RGBA', (W, H), arr.tobytes())

    # radial sun rays pressed into the sand around the dais (16 sectors, subtle lighter sand)
    px = canvas.load()
    yy, xx = np.mgrid[0:H, 0:W]
    u = xx + 0.5 - 160.0
    v = yy + 0.5 - 64.0
    d = np.hypot(u, v)
    ang = np.arctan2(v, u)
    sector = (ang + math.pi) / (2.0 * math.pi / 16.0)
    ray = (np.floor(sector).astype(int) % 2 == 0)
    rays = (d > 24.0) & (d < 36.0) & ray & allowed
    for y_, x_ in zip(*np.where(rays)):
        cur = px[int(x_), int(y_)]
        if cur[0] > 225 and cur[1] > 205 and 90 < cur[2] < 190:
            px[int(x_), int(y_)] = (247, 237, 150, 255)
    # a few short wind ripples in the corners
    draw_wind_ripples(canvas, allowed, [(24, 118, 142, 2.4, 22, 0.6), (200, 296, 142, 2.2, 24, 1.4),
                                       (28, 108, 102, 2.0, 20, 2.2), (210, 300, 108, 2.0, 22, 0.2)])
    draw_pebbles(canvas, allowed, 16, seed=29)

    # four terracotta sun-glyph inlay tiles flanking the dais
    for (gx, gy, glyph) in ((122, 44, 'sun'), (190, 44, 'diamond'), (122, 80, 'eye'), (190, 80, 'chevrons')):
        draw_sun_tile(canvas, gx, gy, glyph)

    # treasure dais: sunburst with gold paw crest
    canvas = draw_sun_dais(canvas, 160.0, 64.0, 22.0)

    # tiny terracotta/gold chips
    scatter_chips(canvas, allowed, [(226, 166, 70), (196, 124, 52), (250, 214, 116), (176, 108, 48)], n=16, seed=39)

    # hazard: quicksand pool at its exact rect
    hx, hy, hw, hh, _ = hazard_rect(fid)
    paste(canvas, crop(old, 52, 102, 100, 126), hx, hy)

    # ---- top border overlay: sealed sun-shrine tablet + two steles on the dune bank
    canvas = dune_drop(canvas, 88, 248, 8, 38, seed=71)
    paste(canvas, marker_sprite(18), 112, 20)
    paste(canvas, marker_sprite(18), 192, 20)
    canvas = draw_sun_tablet(canvas, 146, 12, 28, 26)
    # two small gold studs on the bottom border, away from both exits
    draw_gold_stud(canvas, 34, 164)
    draw_gold_stud(canvas, 282, 164)

    canvas = contact_shadow(canvas, fid, first=0.88, second=0.95)
    return canvas


# =================================================================== 3 RUINS - Ruin Treasury
SIDE3_XS = [12, 64, 116, 160, 204, 256, 308]
SIDE3_YS = [38, 86, 118, 150]
SIDE3_TINTS = [
    [1.00, 0.97, 1.02, 0.99, 1.01, 0.98],
    [0.96, 1.02, 0.99, 1.03, 0.97, 1.01],
    [1.02, 0.98, 1.01, 0.96, 1.02, 0.99],
]
SIDE3_CRACKS = [
    (188, 44, 1.1, 0.6, 12, 3, 1.8),
    (80, 86, 1.0, 0.7, 13, 5, 1.8),
    (238, 90, 1.0, 0.7, 12, 7, 1.8),
    (148, 104, 0.9, 0.6, 9, 11, 1.6),
]
SIDE3_RUNES = [
    (124, 48, 'sun', 1),
    (196, 48, 'diamond', 2),
    (124, 84, 'chevrons', 3),
    (196, 84, 'eye', 4),
    (100, 110, 'paw', 5),
    (220, 110, 'spiral', 6),
]


def build_side3():
    fid = 3
    old = load_old(3)
    canvas = load_combat(3)
    x0, y0, x1, yb = WALK[fid]
    floor = floor_mask(fid)
    allowed = side_allowed(fid)

    tiles = [crop(old, 142, 98, 174, 130), crop(old, 144, 73, 176, 105)]
    tile_32_grid(canvas, tiles, x0, y0, x1, yb, seed=7)
    # slightly deeper treasury purple
    arr = np.array(canvas)
    arr[floor, :3] = np.clip(arr[floor, :3].astype(np.float32) * 0.95, 0, 255).astype(np.uint8)
    canvas = Image.frombytes('RGBA', (W, H), arr.tobytes())

    # gilded flagstone grid (6 x 3; seams clear both lanes, both crates and the dais centre)
    canvas = tint_slabs(canvas, SIDE3_XS, SIDE3_YS, SIDE3_TINTS)
    canvas = carve_grid(canvas, SIDE3_XS[1:-1], SIDE3_YS[1:-1], x0, y0, x1, yb,
                        groove=(56, 40, 78, 255), shadow=0.80, highlight=(218, 188, 120, 255),
                        seed=29, wear=0.12)
    draw_side_cracks(canvas, SIDE3_CRACKS)

    # gold rune inlays
    rng = random.Random(7)
    px = canvas.load()
    for (cx, cy, glyph, sd) in SIDE3_RUNES:
        draw_glyph(px, cx, cy, glyph, rng=random.Random(sd))

    # ragged sand drifts in the corners + stone chips
    for (cx, cy, rx, ry, sd) in ((17, 40, 11, 5.0, 31), (303, 40, 11, 5.0, 32),
                                 (303, 149, 11, 5.0, 33), (17, 149, 11, 5.0, 34)):
        canvas = draw_sand_drift(canvas, cx, cy, rx, ry, seed=sd, floor=floor)
    draw_ruins_pebbles(canvas, allowed, n=8, seed=57)

    # gold treasury medallion at the treasure spot
    canvas = draw_treasury_seal(canvas, 160.0, 64.0, 22.0)
    # four gold studs around the medallion
    for (sx, sy) in ((128, 48), (192, 48), (128, 80), (192, 80)):
        draw_gold_stud(canvas, sx, sy)

    # hazard: thorn patch at its exact rect
    hx, hy, hw, hh, _ = hazard_rect(fid)
    paste(canvas, crop(old, 50, 110, 98, 130), hx, hy)

    # ---- border overlays
    # green-brick treasure niches with gold panels in the closed temple wall
    paste(canvas, crop(old, 112, 152, 160, 168), 56, 22)
    paste(canvas, crop(old, 112, 152, 160, 168), 216, 22)
    # bottom border: replace the old room's thorn-vine tile with a boulder (no second hazard visual)
    paste(canvas, crop(old, 176, 150, 192, 166), 264, 156)
    # gold studs along the side borders (sand strips)
    for ys_ in (54, 82, 110, 138):
        for xs_ in (6, 312):
            draw_gold_stud(canvas, xs_, ys_)

    canvas = contact_shadow(canvas, fid)
    return canvas


# =================================================================== 4 VAULT - Vault Treasury
SIDE4_XS = [12, 64, 116, 160, 204, 256, 308]
SIDE4_YS = [38, 86, 118, 150]
SIDE4_TINTS = [
    [1.00, 0.965, 1.03, 0.99, 1.025, 0.97],
    [0.96, 1.02, 0.99, 1.035, 0.975, 1.01],
    [1.02, 0.975, 1.01, 0.965, 1.02, 0.99],
]


def build_side4():
    fid = 4
    old = load_old(4)
    canvas = load_combat(4)
    x0, y0, x1, yb = WALK[fid]
    floor = floor_mask(fid)

    tiles = [crop(old, 144, 60, 176, 92), crop(old, 112, 92, 144, 124), crop(old, 160, 96, 192, 128)]
    tile_32_grid(canvas, tiles, x0, y0, x1, yb, seed=11)

    # gilded slab grid (seams clear both lanes, both crates and the dais centre)
    canvas = tint_slabs(canvas, SIDE4_XS, SIDE4_YS, SIDE4_TINTS)
    canvas = carve_grid(canvas, SIDE4_XS[1:-1], SIDE4_YS[1:-1], x0, y0, x1, yb,
                        groove=(24, 19, 21, 255), shadow=0.80, highlight=(198, 164, 88, 255),
                        seed=31, wear=0.11)

    # gilded vault-crest dais at the treasure spot
    canvas = draw_vault_treasury_seal(canvas, 160.0, 64.0, 22.0)
    for (sx, sy) in ((128, 48), (192, 48), (128, 80), (192, 80)):
        draw_gold_stud(canvas, sx, sy)

    # hazard: 2x2 floor-spike trap at its exact rect (far right edge)
    hx, hy, hw, hh, _ = hazard_rect(fid)
    paste(canvas, crop(old, 252, 92, 284, 124), hx, hy)

    # corner columns (the only interior props; wired solids [22,56,12,40] / [286,56,12,40])
    paste(canvas, crop(old, 84, 58, 100, 106), 20, 48)
    paste(canvas, crop(old, 220, 58, 236, 106), 284, 48)

    # top wall: sealed brass/iron vault-door relief + two flanking torches (banners kept)
    canvas = draw_vault_wall_seal(canvas, 160, 21, 12)
    canvas = draw_torch(canvas, 124)
    canvas = draw_torch(canvas, 196)

    canvas = contact_shadow(canvas, fid)
    return canvas


# =================================================================== contact sheet / debug
def contact_sheet(images):
    sheet = Image.new('RGB', (1280, 720), (18, 18, 22))
    d = ImageDraw.Draw(sheet)
    labels = [
        '1 FOREST - Briar Cache (side room: left SHOP / right NEXT)',
        '2 DESERT - Sunscorch Reliquary (side room: left SHOP / right NEXT)',
        '3 RUINS - Ruin Treasury (side room: left SHOP / right NEXT)',
        '4 VAULT - Vault Treasury (side room: two gates: left SHOP / right NEXT)',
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
    """Overlay the wired side.json layout on all four maps (debug, _build/out/ only)."""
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
        if 'treasureSpawn' in fl:
            tx, ty = fl['treasureSpawn']
            dr.ellipse([tx * z - 14, ty * z - 14, tx * z + 14, ty * z + 14], outline=(255, 226, 90, 255), width=3)
        for (x, y) in fl.get('enemySpawns', []):
            dr.rectangle([x * z - 8, y * z - 8, x * z + 8, y * z + 8], outline=(255, 0, 255, 255), width=2)
        for (x, y) in fl.get('playerSpawns', []):
            dr.ellipse([x * z - 10, y * z - 10, x * z + 10, y * z + 10], outline=(0, 255, 0, 255), width=2)
        px0, py0 = (i % 2) * 640, (i // 2) * 360
        sheet.paste(up, (px0, py0))
        d2.rectangle([px0, py0, px0 + 639, py0 + 15], fill=(12, 12, 16))
        d2.text((px0 + 6, py0 + 2),
                f'{fid} {OUT[fid]}: solids red, hazard orange, crates cyan, doors green, treasure gold, players green, enemies magenta',
                fill=(255, 226, 120))
    save_rgb(sheet, os.path.join(SRC, 'side-wired-debug.png'))


def main():
    os.makedirs(os.path.join(ROOMS, 'previews'), exist_ok=True)
    os.makedirs(SRC, exist_ok=True)
    builders = {1: build_side1, 2: build_side2, 3: build_side3, 4: build_side4}
    images = []
    for fid in (1, 2, 3, 4):
        img = builders[fid]()
        save_rgb(img, os.path.join(ROOMS, OUT[fid] + '.png'))
        save_rgb(upscale(img, 4), os.path.join(ROOMS, OUT[fid] + '-preview.png'))
        images.append(img)
        print('built', OUT[fid])
    save_rgb(contact_sheet(images), CONTACT)
    print('wrote previews/side-contact.png')
    debug_overlay(images)
    print('wrote _build/out/side-wired-debug.png')


if __name__ == '__main__':
    main()
