"""Floor 4 - VAULT room backdrop (0x72 DungeonTileset II, 16px tiles).

A dark stone vault: brick wall band at the top with banners, side and bottom
walls, cracked stone floor, four stone columns, two floor-spike traps
(hazard type 0) and wall/floor details.  Crates are not baked in (covers are
placed dynamically by the engine).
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

WALL_TOP = 48          # top wall band 0..48 (3 tile rows)
WALL_BOT = 150         # bottom wall band 150..180 (4px above the nominal 154 bound)
WALL_SIDE = 16

# columns: sprite top-left (16x48 sprite) and their solid rects
COLUMNS = [
    ((84, 58), (86, 68, 12, 38)),
    ((220, 58), (222, 68, 12, 38)),
    ((72, 102), (74, 112, 12, 38)),
    ((232, 102), (234, 112, 12, 38)),
]
SPIKES = [
    (36, 92, 32, 32),    # hazard type 0 (floor spikes, 2x2 tiles)
    (252, 92, 32, 32),   # hazard type 0
]
COVERS = [
    (114, 88, 16, 16, 3),
    (190, 88, 16, 16, 3),
    (152, 108, 16, 16, 3),
]
ENEMY_SPAWNS = [[48, 62], [160, 62], [272, 62], [160, 84], [44, 138], [276, 138]]

SOLIDS = (
    [[0, 0, 320, WALL_TOP], [0, WALL_BOT, 320, 180 - WALL_BOT],
     [0, WALL_TOP, WALL_SIDE, WALL_BOT - WALL_TOP],
     [304, WALL_TOP, WALL_SIDE, WALL_BOT - WALL_TOP]]
    + [list(c[1]) for c in COLUMNS]
)
BANNERS = [(44, 26, 'red'), (60, 26, 'blue'), (244, 26, 'green'), (260, 26, 'yellow')]
SKULLS = [(104, 128), (212, 130), (128, 74), (196, 70), (288, 84), (70, 136)]
WALL_HOLES = [(144, 20), (176, 20)]


# ------------------------------------------------------------------ build
FLOORS = [1, 1, 1, 2, 2, 3, 3, 4, 5, 5, 6, 7, 8]


def build():
    rng = random.Random(20261226)
    canvas = new_canvas((44, 38, 40))
    # 1) cracked stone floor everywhere (under the walls too)
    for ty in range(0, H, 16):
        for tx in range(0, W, 16):
            n = rng.choice(FLOORS)
            paste(canvas, ox72('floor_%d' % n), tx, ty)

    # 2) top wall band: brick rows + top trim
    for ty in range(0, WALL_TOP, 16):
        for tx in range(0, W, 16):
            if tx == 0:
                t = 'wall_left'
            elif tx == 304:
                t = 'wall_right'
            else:
                t = 'wall_mid'
            paste(canvas, ox72(t), tx, ty)
    paste(canvas, ox72('wall_top_left'), 0, 0)
    for tx in range(16, 304, 16):
        paste(canvas, ox72('wall_top_mid'), tx, 0)
    paste(canvas, ox72('wall_top_right'), 304, 0)

    # 3) side walls (below the top band)
    for ty in range(WALL_TOP, H, 16):
        paste(canvas, ox72('wall_left'), 0, ty)
        paste(canvas, ox72('wall_right'), 304, ty)
    # 4) bottom wall band
    for ty in range(WALL_BOT, H, 16):
        for tx in range(16, 304, 16):
            paste(canvas, ox72('wall_mid'), tx, ty)

    # 5) wall dressing: banners, dark brick holes
    for bx, by, col in BANNERS:
        paste(canvas, ox72('wall_banner_' + col), bx, by)
    for hx, hy in WALL_HOLES:
        paste(canvas, ox72('wall_hole_1'), hx, hy)

    # 6) floor-spike traps (2x2 tiles each) - drawn as extended spikes (f2)
    for (sx, sy, sw, sh) in SPIKES:
        for ty in range(sy, sy + sh, 16):
            for tx in range(sx, sx + sw, 16):
                paste(canvas, ox72('floor_spikes_anim_f2'), tx, ty)

    # 7) columns
    for (cx, cy), solid in COLUMNS:
        # contact shadow under the column base
        sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(sh)
        d.ellipse([cx - 1, cy + 40, cx + 17, cy + 49], fill=(14, 10, 12, 110))
        canvas.alpha_composite(sh)
        paste(canvas, ox72('column'), cx, cy)

    # 8) skulls + floor detail
    for sx, sy in SKULLS:
        paste(canvas, ox72('skull'), sx, sy)

    # 9) subtle wall-base shadow on the floor line (1-2px darker strip under the wall)
    px = canvas.load()
    for x in range(16, 304):
        for y in (48, 49):
            r, g, b, a = px[x, y]
            f = 0.74 if y == 48 else 0.86
            px[x, y] = (int(r * f), int(g * f), int(b * f), a)
    # darkness toward the very bottom wall top edge
    for x in range(16, 304):
        for y in (148, 149):
            r, g, b, a = px[x, y]
            f = 0.80 if y == 149 else 0.90
            px[x, y] = (int(r * f), int(g * f), int(b * f), a)

    return canvas


def data():
    return {
        'id': 4,
        'name': 'The Cursed Vault',
        'biome': 'vault',
        'bg': 'assets/rooms/floor4-vault.png',
        'solids': [list(s) for s in SOLIDS],
        'covers': [list(c) for c in COVERS],
        'hazards': [[s[0], s[1], s[2], s[3], 0] for s in SPIKES],
        'enemySpawns': [list(p) for p in ENEMY_SPAWNS],
        'playerSpawns': [list(p) for p in PLAYER_SPAWNS],
    }


if __name__ == '__main__':
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out')
    os.makedirs(out_dir, exist_ok=True)
    img = build()
    save_rgb(img, os.path.join(out_dir, 'floor4-vault.png'))
    save_rgb(upscale(img, 4), os.path.join(out_dir, 'floor4-vault-preview.png'))
    d = data()
    debug_overlay(img, [s for s in SOLIDS], COVERS, d['hazards'], ENEMY_SPAWNS, PLAYER_SPAWNS,
                  os.path.join(out_dir, 'floor4-debug.png'))
    print('vault built')
