"""Build fence-camp.png - The Fence's evening guild camp (320x180 native).

A warm, safe forest-edge shop map for Paw & Bone v0.3:
  * Pixel Crawler forest edge (harvested from floor1-forest.png) around the perimeter,
    dusk-graded for evening; grass/dirt from the same room tiles.
  * A wooden relic-broker cart/stall at x60..138, y76..100 with teal/cream awning,
    hanging guild sign (paw + bone), crates, goods and corner lanterns.
  * The Fence NPC is NOT baked in (drawn at runtime around 98,68 behind the counter).
  * No door leaf baked in: the north gate has a framed dark passage at x144..176,
    y23..47; door.png (32x24) is drawn on top around (144,23) / centred on (160,35).
  * Open dirt path: bottom-centre entrance gap x146..174 (y154..180) -> clearing ->
    top-centre gate; the right glade (x146..300, y40..150) stays walkable except the
    optional campfire/log corner.
  * No characters, hazards, UI or text.

Original pixel work for the cart, awning, sign, lanterns, gate, campfire, goods, crates
layout and dusk lighting; forest tiles/props harvested from the project's own
floor1-forest.png (Pixel Crawler Free Exterior) and crate.png.
"""
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_lib import W, H, PLAY, upscale, save_rgb, ragged_mask, tile_fill, rect_mask, noise_pixels  # noqa

HERE = os.path.dirname(os.path.abspath(__file__))
ROOMS = os.path.dirname(HERE)
WEB = os.path.dirname(os.path.dirname(ROOMS))
FOREST = os.path.join(HERE, 'out', 'floor1-forest.png')
CRATE = os.path.join(WEB, 'assets', 'enemies', 'crate.png')

# palette (RGBA)
OUT = (22, 16, 20, 255)
WOOD_D = (64, 40, 26, 255)
WOOD = (110, 68, 36, 255)
WOOD_L = (152, 98, 52, 255)
WOOD_H = (200, 138, 74, 255)
IRON_D = (38, 38, 52, 255)
IRON = (76, 80, 98, 255)
IRON_L = (134, 140, 160, 255)
RIVET = (200, 206, 220, 255)
GOLD_D = (128, 84, 26, 255)
GOLD = (214, 158, 48, 255)
GOLD_L = (252, 214, 100, 255)
GOLD_H = (255, 246, 190, 255)
TEAL_D = (14, 72, 78, 255)
TEAL = (28, 128, 126, 255)
TEAL_L = (92, 202, 186, 255)
TEAL_H = (172, 244, 228, 255)
CREAM = (238, 220, 170, 255)
CREAM_L = (252, 240, 204, 255)
CREAM_D = (196, 170, 116, 255)
CREAM_DD = (150, 124, 84, 255)
STONE_D = (58, 50, 56, 255)
STONE = (98, 86, 84, 255)
STONE_L = (142, 126, 110, 255)
STONE_H = (188, 168, 140, 255)
PASS_D = (12, 10, 18, 255)
WARM_H = (255, 240, 170, 255)
WARM_L = (255, 206, 120, 255)
WARM = (232, 150, 70, 255)
RED = (190, 62, 44, 255)
VIOLET = (140, 92, 190, 255)
GLASS_D = (28, 46, 58, 255)
ASH = (74, 66, 64, 255)

# layout constants exposed for the notes / validation
CART_RECT = (54, 49, 92, 51)           # suggested solid: stall = awning + counter + wares (x54..146, y49..100)
CRATE_RECTS = [(36, 82, 26, 38)]       # suggested solid: both crates beside the cart
GATE_POST_RECTS = [(134, 0, 12, 48), (174, 0, 12, 48)]   # matches fence.json gate posts (y26..48)
FIRE_RECT = (226, 114, 26, 24)         # suggested optional solid (campfire ring)
LOG_RECT = (206, 130, 20, 9)           # suggested optional solid (log seat)
POST_RECTS = [(136, 148, 8, 16), (176, 148, 8, 16)]   # bottom lantern posts (optional)
TREE_RECT = (222, 38, 22, 24)          # big tree base right of the gate (optional)
FRAME_RECTS = [
    (0, 0, 54, 180),                   # left forest edge
    (266, 0, 54, 180),                 # right forest edge
    (54, 0, 80, 49),                   # top-left forest/sign above the stall
    (186, 0, 80, 34),                  # top-right canopy
    (0, 152, 146, 28),                 # bottom hedge L
    (174, 152, 146, 28),               # bottom hedge R
]
GATE_OPENING = (144, 23, 32, 24)       # framed dark passage at the north exit (fits the 32x24 door exactly)
DOOR_DRAW = (144, 23)                  # draw door.png 32x24 frame here -> centred on (160, 35)
DOOR_RECT_SPEC = (146, 26, 28, 18)     # centre of the doorway as given in the brief
BOTTOM_GAP = (146, 154, 28, 26)
FENCE_POS = (96, 66)                  # matches fence.json fence.x/y (sprite 16x16 -> x88..104, y58..74)
FENCE_INTERACT = (100, 108)            # matches fence.json approach (100,108)
PLAYER_SPAWNS = [(140, 132), (180, 132), (122, 120), (198, 120)]


# ------------------------------------------------------------------ helpers
def R(d, x0, y0, x1, y1, c):
    d.rectangle([x0, y0, x1, y1], fill=c)


def disc(px, cx, cy, r, c):
    for y in range(int(cy - r - 1), int(cy + r + 2)):
        for x in range(int(cx - r - 1), int(cx + r + 2)):
            if 0 <= x < W and 0 <= y < H and (x - cx) ** 2 + (y - cy) ** 2 <= r * r + 0.3:
                px[x, y] = c


def ring_px(px, cx, cy, r0, r1, c):
    for y in range(int(cy - r1 - 1), int(cy + r1 + 2)):
        for x in range(int(cx - r1 - 1), int(cx + r1 + 2)):
            if 0 <= x < W and 0 <= y < H:
                d2 = (x - cx) ** 2 + (y - cy) ** 2
                if r0 * r0 <= d2 <= r1 * r1:
                    px[x, y] = c


def px_line(px, x0, y0, x1, y1, c, thick=1):
    n = max(abs(x1 - x0), abs(y1 - y0), 1)
    for i in range(n + 1):
        x = round(x0 + (x1 - x0) * i / n)
        y = round(y0 + (y1 - y0) * i / n)
        for oy in range(thick):
            for ox in range(thick):
                if 0 <= x + ox < W and 0 <= y + oy < H:
                    px[x + ox, y + oy] = c


def paw(px, cx, cy, col=GOLD_L, shade=GOLD, hi=GOLD_H, scale=1):
    """Gold paw print; cx,cy = pad centre. scale 1 = 11x9, 0 = 7x5, 2 = 8x7."""
    if scale == 1:
        pad = [(14, 12), (15, 12), (16, 12), (17, 12), (18, 12),
               (13, 13), (14, 13), (15, 13), (16, 13), (17, 13), (18, 13), (19, 13),
               (12, 14), (13, 14), (14, 14), (15, 14), (16, 14), (17, 14), (18, 14), (19, 14), (20, 14),
               (13, 15), (14, 15), (15, 15), (16, 15), (17, 15), (18, 15), (19, 15)]
        toes = [(11, 9), (12, 9), (11, 10), (12, 10),
                (14, 7), (15, 7), (14, 8), (15, 8),
                (17, 7), (18, 7), (17, 8), (18, 8),
                (20, 9), (21, 9), (20, 10), (21, 10)]
        ox, oy = cx - 16, cy - 12
        for (x, y) in pad + toes:
            px[x + ox, y + oy + 1] = TEAL_D
        for (x, y) in pad + toes:
            px[x + ox, y + oy] = col
        for (x, y) in ((12, 14), (13, 15), (11, 10), (14, 8), (17, 8), (20, 10)):
            px[x + ox, y + oy] = shade
        for (x, y) in ((14, 12), (15, 12), (14, 7), (17, 7), (11, 9)):
            px[x + ox, y + oy] = hi
    elif scale == 0:
        toes = ((13, 4), (15, 3), (17, 3), (19, 4))
        pad = [(14, 5), (15, 5), (16, 5), (17, 5), (18, 5),
               (14, 6), (15, 6), (16, 6), (17, 6), (18, 6),
               (15, 7), (16, 7), (17, 7)]
        ox, oy = cx - 16, cy - 6
        for (x, y) in pad:
            px[x + ox, y + oy + 1] = TEAL_D
        for (x, y) in toes:
            px[x + ox, y + oy] = col
        for (x, y) in pad:
            px[x + ox, y + oy] = col
        px[14 + ox, 6 + oy] = shade
        px[18 + ox, 6 + oy] = shade
        px[15 + ox, 5 + oy] = hi
        px[16 + ox, 5 + oy] = hi
    else:
        # compact roundel paw (7x7)
        toes = ((cx - 3, cy - 2), (cx - 1, cy - 4), (cx + 1, cy - 4), (cx + 3, cy - 2))
        for (x, y) in toes:
            px[x, y] = col
            px[x + 1, y] = col
        for y in range(cy - 1, cy + 3):
            for x in range(cx - 2, cx + 3):
                if abs(x - cx) + abs(y - (cy + 0.5)) < 3.6:
                    px[x, y] = col
        px[cx - 1, cy + 0] = hi
        px[cx - 2, cy + 1] = shade
        px[cx + 2, cy + 1] = shade


def draw_lantern(d, px, x, y, w=9, h=11):
    """Warm hanging lantern with x,y = top-left of body."""
    # hook / cap
    R(d, x + w // 2 - 1, y - 2, x + w // 2, y - 1, IRON)
    R(d, x + 1, y, x + w - 2, y + 1, IRON_D)
    R(d, x, y + 1, x + w - 1, y + 2, IRON)
    # glass body
    R(d, x, y + 2, x + w - 1, y + h - 3, OUT)
    R(d, x + 1, y + 2, x + w - 2, y + h - 3, WARM)
    R(d, x + 2, y + 3, x + w - 3, y + h - 5, WARM_L)
    R(d, x + 3, y + 3, x + w - 4, y + 5, WARM_H)
    # frame bars
    R(d, x + w // 2, y + 2, x + w // 2, y + h - 3, IRON_D)
    R(d, x, y + h // 2, x + w - 1, y + h // 2, IRON_D)
    # base
    R(d, x, y + h - 3, x + w - 1, y + h - 2, IRON)
    R(d, x + 1, y + h - 2, x + w - 2, y + h - 1, IRON_D)
    R(d, x + w // 2 - 1, y + h, x + w // 2, y + h + 1, IRON_D)


# ------------------------------------------------------------------ scene pieces
def build_base(forest):
    """Grass + dirt clearing/path from the forest room's own tiles."""
    canvas = Image.new('RGBA', (W, H), (51, 121, 3, 255))
    grass_tile = forest.crop((179, 63, 211, 95))       # clean 32x32 grass patch
    tile_fill(canvas, grass_tile, 0, 0, W, H)
    rng = random.Random(3)
    px = canvas.load()
    for y in range(H):
        for x in range(W):
            if rng.random() < 0.045:
                px[x, y] = rng.choice([(44, 112, 34, 255), (58, 138, 44, 255), (52, 128, 40, 255)])

    # dirt masks: camp clearing, front yard, gate path, bottom entry, campfire bay
    clear = ragged_mask(150, 116, 92, 40, seed=5, roughness=1.4, smooth=0.11)
    yard = ragged_mask(160, 142, 52, 20, seed=9, roughness=1.2, smooth=0.10)
    path_up = ragged_mask(160, 74, 14, 42, seed=11, roughness=1.0, smooth=0.06)
    path_down = ragged_mask(160, 160, 14, 24, seed=13, roughness=0.8, smooth=0.05)
    fire_patch = ragged_mask(244, 128, 22, 12, seed=17, roughness=1.2, smooth=0.10)
    gap = rect_mask(146, 148, 175, 180)
    dirt = clear | yard | path_up | path_down | fire_patch | gap

    dirt_tile = forest.crop((135, 108, 159, 132))      # clean 24x24 dirt patch
    tile_fill(canvas, dirt_tile, 0, 0, W, H, mask=dirt)
    # dirt speckle
    rng = random.Random(21)
    px = canvas.load()
    for y in range(H):
        for x in range(W):
            if dirt[y, x] and rng.random() < 0.10:
                px[x, y] = rng.choice([(176, 116, 62, 255), (132, 80, 42, 255), (150, 100, 56, 255), (182, 124, 68, 255)])
    # darker ragged rim
    arr = np.array(canvas)
    inner = dirt & np.roll(dirt, 1, 0) & np.roll(dirt, -1, 0) & np.roll(dirt, 1, 1) & np.roll(dirt, -1, 1)
    rim = dirt & ~inner
    arr[rim] = (arr[rim].astype(np.float32) * 0.74).astype(np.uint8)
    # cart ruts along the central path
    for y in range(54, 176):
        for off in (-4, 4):
            xx = 160 + off + int(round(1.8 * math.sin(y * 0.10 + (0.0 if off < 0 else 1.4))))
            for w in (0, 1):
                x = xx + w
                if 0 <= x < W and dirt[y, x]:
                    c = arr[y, x, :3].astype(np.float32) * 0.80
                    arr[y, x, :3] = np.clip(c, 0, 255).astype(np.uint8)
    canvas = Image.frombytes('RGBA', (W, H), arr.tobytes())
    px = canvas.load()
    # pebbles + tiny stones on the dirt
    pebbles = [(150, 92), (173, 100), (141, 126), (158, 146), (187, 137), (168, 112),
               (150, 116), (176, 84), (137, 140), (203, 145), (116, 140), (196, 126),
               (162, 60), (156, 68), (168, 62), (220, 134), (128, 132), (154, 122),
               (183, 120), (206, 112), (146, 160), (166, 170), (158, 164)]
    for i, (x, y) in enumerate(pebbles):
        c1 = (176, 150, 124, 255) if i % 2 else (150, 126, 104, 255)
        c2 = (108, 86, 66, 255)
        px[x, y] = c1
        px[x + 1, y] = c1
        px[x, y + 1] = c2
        px[x + 1, y + 1] = c2
        if i % 3 == 0:
            px[x + 2, y + 1] = c2
            px[x + 2, y] = c1
    # a few tiny grass tufts where dirt meets grass
    tufts = [(240, 104), (250, 146), (214, 86), (72, 92), (82, 146), (228, 146), (244, 100), (208, 70)]
    for (x, y) in tufts:
        for dx, dy in ((0, 0), (1, 0), (2, -1), (3, 0), (1, -1)):
            px[x + dx, y + dy] = (74, 150, 40, 255)
        px[x + 1, y - 1] = (104, 178, 58, 255)
    return canvas, dirt


def paste_crops(canvas, forest):
    """Harvest the forest edge from floor1-forest.png for a matching dusk boundary."""
    crops = [(0, 0, 60, 180), (264, 0, 320, 180),
             (60, 0, 134, 58), (184, 0, 264, 64),
             (134, 0, 184, 26),
             (60, 148, 146, 180), (174, 148, 264, 180)]
    for (x0, y0, x1, y1) in crops:
        canvas.alpha_composite(forest.crop((x0, y0, x1, y1)), (x0, y0))


def draw_gate(canvas):
    """North gate: framed dark passage x146..174, y0..47 with chunky posts + lanterns.

    Posts sit at x134..146 / x174..186 (matching fence.json solids [134,26,12,22] and
    [174,26,12,22]).  door.png (32x24) is drawn at (144,23) and overlays the inner 2px
    of each post + the passage, exactly as the renderer's drawDoor() places it.
    """
    d = ImageDraw.Draw(canvas)
    px = canvas.load()
    # dark passage (behind the door overlay)
    for y in range(0, 48):
        for x in range(146, 174):
            if y < 22:
                c = (13, 11, 19)
            elif y < 38:
                c = (18, 14, 24)
            else:
                t = (y - 38) / 10.0
                c = (int(18 + 46 * t), int(14 + 22 * t), int(24 + 8 * t))
            px[x, y] = c + (255,)
    # outer arch shadow behind the posts (blends into canopy)
    R(d, 132, 0, 188, 15, (20, 15, 18, 255))

    # stone plinths
    for x0 in (130, 170):
        R(d, x0, 44, x0 + 20, 51, OUT)
        R(d, x0 + 1, 45, x0 + 19, 47, STONE_L)
        R(d, x0 + 1, 48, x0 + 19, 50, STONE)
        R(d, x0 + 1, 50, x0 + 19, 50, STONE_D)
        R(d, x0 + 2, 45, x0 + 18, 45, STONE_H)
        for sx in (x0 + 5, x0 + 14):
            px[sx, 48] = STONE_D
            px[sx, 49] = STONE_D

    # posts x134..146 / x174..186, y0..46
    for x0 in (134, 174):
        R(d, x0, 0, x0 + 11, 46, OUT)
        R(d, x0 + 1, 0, x0 + 10, 45, WOOD)
        R(d, x0 + 1, 0, x0 + 3, 45, WOOD_L)
        R(d, x0 + 1, 0, x0 + 2, 45, WOOD_H)
        R(d, x0 + 9, 0, x0 + 10, 45, WOOD_D)
        for yy in (6, 13, 20, 30, 40):
            px[x0 + 6, yy] = WOOD_D
            px[x0 + 7, yy] = WOOD_D
        # iron bands
        for by in (9, 34):
            R(d, x0, by, x0 + 11, by + 2, OUT)
            R(d, x0 + 1, by, x0 + 10, by, IRON_L)
            R(d, x0 + 1, by + 1, x0 + 10, by + 1, IRON)
            R(d, x0 + 1, by + 2, x0 + 10, by + 2, IRON_D)
            for rx in (x0 + 3, x0 + 8):
                px[rx, by + 1] = RIVET
        # teal/gold ribbon
        R(d, x0, 42, x0 + 11, 44, TEAL_D)
        R(d, x0 + 1, 42, x0 + 10, 43, TEAL)
        R(d, x0 + 1, 42, x0 + 10, 42, TEAL_L)
        px[x0 + 3, 43] = GOLD_L
        px[x0 + 8, 43] = GOLD_L
        px[x0 + 5, 43] = GOLD
        px[x0 + 6, 43] = GOLD

    # lintel beam (mostly under the HUD, but frames the gap in the backdrop preview)
    R(d, 133, 15, 187, 25, OUT)
    R(d, 134, 16, 186, 17, WOOD_H)
    R(d, 134, 18, 186, 21, WOOD_L)
    R(d, 134, 19, 186, 21, WOOD)
    R(d, 134, 22, 186, 23, WOOD_D)
    R(d, 134, 24, 186, 24, OUT)
    for sx in (140, 148, 166, 176, 183):
        px[sx, 19] = RIVET
        px[sx, 20] = IRON
        px[sx, 21] = IRON_D
    # guild crest on the lintel: teal shield with gold paw
    R(d, 154, 14, 165, 24, OUT)
    R(d, 155, 15, 164, 23, TEAL_D)
    R(d, 156, 16, 163, 22, TEAL)
    R(d, 156, 16, 163, 16, TEAL_L)
    px[156, 17] = TEAL_H
    paw(px, 160, 19, col=GOLD_L, shade=GOLD, hi=GOLD_H, scale=2)
    R(d, 155, 24, 164, 24, OUT)

    # threshold slab in front of the opening
    R(d, 143, 46, 177, 51, OUT)
    R(d, 144, 47, 176, 48, STONE_L)
    R(d, 146, 47, 174, 47, STONE_H)
    R(d, 144, 49, 176, 50, STONE)
    R(d, 144, 51, 176, 51, STONE_D)
    for sx in (148, 154, 166, 172):
        px[sx, 49] = STONE_D
        px[sx + 1, 50] = STONE_D

    # gate lanterns hanging on the posts
    draw_lantern(d, px, 136, 24, 9, 11)
    draw_lantern(d, px, 175, 24, 9, 11)


def draw_bottom_gate(canvas):
    d = ImageDraw.Draw(canvas)
    px = canvas.load()
    # soften the hedge cut at the entrance gap with a few leaf/grass pixels
    rng = random.Random(41)
    for (ex, ey) in ((145, 150), (144, 152), (145, 155), (144, 158), (145, 161),
                     (174, 150), (175, 153), (174, 156), (175, 159), (174, 162)):
        for k in range(3):
            x, y = ex + rng.choice((-1, 0, 0, 1)), ey + rng.choice((-2, -1, 0, 1, 2))
            if 0 <= x < W and 0 <= y < H:
                px[x, y] = rng.choice([(30, 62, 22, 255), (44, 86, 30, 255), (60, 110, 38, 255)])
    # short lantern posts flanking the entrance
    for x0 in (136, 176):
        R(d, x0, 150, x0 + 7, 168, OUT)
        R(d, x0 + 1, 151, x0 + 6, 167, WOOD)
        R(d, x0 + 1, 151, x0 + 2, 167, WOOD_L)
        R(d, x0 + 5, 151, x0 + 6, 167, WOOD_D)
        R(d, x0, 158, x0 + 7, 160, OUT)
        R(d, x0 + 1, 158, x0 + 6, 159, TEAL)
        px[x0 + 3, 159] = GOLD_L
        R(d, x0 - 1, 150, x0 + 8, 151, OUT)
        R(d, x0, 150, x0 + 7, 150, IRON)
        draw_lantern(d, px, x0 - 1, 141, 9, 11)


def draw_sign(canvas):
    """Hanging guild sign above the awning: paw + bone on a teal field (no text)."""
    d = ImageDraw.Draw(canvas)
    px = canvas.load()
    # iron brackets down to the awning ridge
    for bx in (88, 111):
        R(d, bx, 49, bx + 1, 53, OUT)
        R(d, bx, 49, bx, 52, IRON)
        px[bx, 53] = RIVET
    # board
    R(d, 81, 35, 118, 51, OUT)
    R(d, 82, 36, 117, 50, WOOD_L)
    R(d, 82, 36, 117, 37, WOOD_H)
    R(d, 82, 49, 117, 50, WOOD_D)
    R(d, 83, 38, 116, 48, OUT)
    R(d, 84, 39, 115, 47, TEAL_D)
    R(d, 84, 39, 115, 40, TEAL)
    R(d, 84, 41, 115, 45, TEAL)
    R(d, 84, 46, 115, 47, TEAL_D)
    # gold inlay border
    for x in range(85, 115, 2):
        px[x, 39] = GOLD
        px[x, 47] = GOLD_D
    px[84, 40] = GOLD
    px[115, 40] = GOLD
    px[84, 46] = GOLD_D
    px[115, 46] = GOLD_D
    # paw print (left) + bone (right)
    paw(px, 94, 43, col=GOLD_L, shade=GOLD, hi=GOLD_H, scale=2)
    # bone
    for (x, y) in ((104, 41), (105, 41), (111, 41), (112, 41), (104, 46), (105, 46), (111, 46), (112, 46)):
        px[x, y] = CREAM
    for x in range(105, 112):
        px[x, 43] = CREAM
        px[x, 44] = CREAM_L
        px[x, 42] = CREAM_D
        px[x, 45] = CREAM_D
    px[104, 42] = CREAM_D
    px[112, 42] = CREAM_D
    px[105, 40] = CREAM_L
    px[111, 40] = CREAM_L
    # tiny corner studs
    for (x, y) in ((84, 37), (115, 37), (84, 50), (115, 50)):
        px[x, y] = RIVET


def draw_wheel(canvas, cx, cy, r=9):
    d = ImageDraw.Draw(canvas)
    px = canvas.load()
    disc(px, cx, cy, r + 1, OUT)
    ring_px(px, cx, cy, r - 2.2, r, WOOD)
    ring_px(px, cx, cy, r - 3.4, r - 2.2, WOOD_L)
    ring_px(px, cx, cy, r - 1.2, r, WOOD_D)
    disc(px, cx, cy, r - 3.6, (60, 42, 30, 255))
    # spokes
    for ang in range(0, 360, 45):
        a = math.radians(ang)
        px_line(px, cx, cy, round(cx + math.cos(a) * (r - 3)), round(cy + math.sin(a) * (r - 3)), WOOD_L)
    disc(px, cx, cy, 2.4, OUT)
    disc(px, cx, cy, 1.6, IRON)
    px[cx - 1, cy - 1] = RIVET
    # rim studs
    for ang in range(22, 360, 45):
        a = math.radians(ang)
        x, y = round(cx + math.cos(a) * (r - 1)), round(cy + math.sin(a) * (r - 1))
        px[x, y] = IRON_L


def draw_bottle(px, x, y, liquid, liquid_l, liquid_d, glass=GLASS_D, w=6, h=11):
    """Small potion bottle with cork, x,y = top-left of body (bottle is w x h)."""
    # cork
    px[x + 2, y] = OUT
    px[x + 3, y] = OUT
    px[x + 2, y + 1] = (150, 108, 64, 255)
    px[x + 3, y + 1] = (108, 72, 42, 255)
    # neck
    for yy in (y + 2, y + 3):
        px[x + 1, yy] = OUT
        px[x + 2, yy] = glass
        px[x + 3, yy] = glass
        px[x + 4, yy] = OUT
    # body
    for yy in range(y + 4, y + h):
        for xx in range(x, x + w):
            px[xx, yy] = OUT
    for yy in range(y + 5, y + h - 1):
        for xx in range(x + 1, x + w - 1):
            px[xx, yy] = liquid
    # shoulder highlight + shading
    for xx in range(x + 2, x + w - 2):
        px[xx, y + 5] = liquid_l
    for yy in range(y + 6, y + h - 2):
        px[x + 1, yy] = liquid_l
        px[x + 2, yy] = liquid_l if (yy < y + h - 4) else liquid
        px[x + w - 2, yy] = liquid_d
    px[x + 2, y + 6] = (255, 255, 255, 255)
    px[x + 1, y + h - 2] = liquid_d
    px[x + w - 2, y + h - 2] = liquid_d
    # base
    for xx in range(x + 1, x + w - 1):
        px[xx, y + h - 1] = OUT


def draw_goods(canvas):
    """Relics and wares on the counter top (left and right of The Fence's spot)."""
    d = ImageDraw.Draw(canvas)
    px = canvas.load()
    # ---- left cluster: teal bottle, scroll, coins, gold cat idol
    # (kept left of x88 so The Fence sprite at (96,66) -> x88..104, y58..74 stays clear)
    draw_bottle(px, 63, 69, (40, 150, 140, 255), (120, 226, 208, 255), (20, 96, 96, 255), w=6, h=12)
    # scroll (rolled, cream with teal ribbon)
    R(d, 69, 75, 80, 81, OUT)
    R(d, 70, 76, 79, 80, CREAM)
    R(d, 70, 76, 79, 76, CREAM_L)
    R(d, 70, 80, 79, 80, CREAM_D)
    R(d, 70, 77, 71, 79, CREAM_D)
    R(d, 78, 77, 79, 79, CREAM_D)
    R(d, 74, 76, 75, 80, TEAL)
    px[74, 76] = TEAL_L
    px[75, 80] = TEAL_D
    # coins stack (on the top, above the scroll)
    for i, (cx, cy) in enumerate(((71, 72), (74, 72), (77, 72), (72, 71), (75, 71), (73, 70))):
        px[cx, cy] = GOLD if i % 2 else GOLD_L
        px[cx, cy + 1] = GOLD_D
    px[71, 71] = GOLD_D
    px[74, 71] = GOLD_L
    # small gold cat idol (sitting, 9x14) at x79..87, y66..80
    ix, iy = 79, 66
    R(d, ix + 2, iy, ix + 3, iy + 2, OUT)       # left ear
    R(d, ix + 5, iy, ix + 6, iy + 2, OUT)       # right ear
    R(d, ix + 1, iy + 1, ix + 7, iy + 7, OUT)   # head
    R(d, ix + 2, iy + 2, ix + 6, iy + 6, GOLD)
    R(d, ix + 2, iy + 2, ix + 6, iy + 3, GOLD_L)
    px[ix + 2, iy + 1] = GOLD
    px[ix + 5, iy + 1] = GOLD
    px[ix + 3, iy + 4] = OUT
    px[ix + 5, iy + 4] = OUT
    px[ix + 4, iy + 5] = GOLD_D
    px[ix + 3, iy + 5] = GOLD_D
    px[ix + 5, iy + 5] = GOLD_D
    R(d, ix + 1, iy + 7, ix + 7, iy + 13, OUT)  # body
    R(d, ix + 2, iy + 8, ix + 6, iy + 12, GOLD)
    R(d, ix + 2, iy + 8, ix + 3, iy + 11, GOLD_L)
    R(d, ix + 6, iy + 9, ix + 6, iy + 12, GOLD_D)
    R(d, ix + 3, iy + 9, ix + 5, iy + 10, TEAL)  # teal collar
    px[ix + 4, iy + 10] = GOLD_L                  # tag
    px[ix + 1, iy + 12] = GOLD
    px[ix + 7, iy + 12] = GOLD_D
    # tail curl
    px[ix + 7, iy + 11] = GOLD
    px[ix + 8, iy + 9] = GOLD
    px[ix + 8, iy + 8] = GOLD_L
    px[ix + 7, iy + 8] = GOLD_D

    # ---- right cluster: relic tray with gem, hourglass, red bottle
    # open velvet tray 13x9 at x108..120, y74..82
    R(d, 107, 73, 121, 83, OUT)
    R(d, 108, 74, 120, 82, WOOD_L)
    R(d, 108, 74, 120, 75, WOOD_H)
    R(d, 108, 81, 120, 82, WOOD_D)
    R(d, 109, 76, 119, 80, (66, 30, 54, 255))
    R(d, 109, 76, 119, 76, (96, 42, 72, 255))
    # glowing teal gem in the tray
    for (x, y, c) in ((114, 76, TEAL_L), (115, 76, TEAL_H), (113, 77, TEAL), (114, 77, TEAL_H), (115, 77, TEAL_H),
                      (116, 77, TEAL_L), (113, 78, TEAL), (114, 78, TEAL_L), (115, 78, TEAL_L), (116, 78, TEAL),
                      (114, 79, TEAL_D), (115, 79, TEAL_D), (116, 79, TEAL_D)):
        px[x, y] = c
    px[112, 75] = GOLD_L
    px[117, 79] = GOLD
    # hourglass 7x12 at x123..129, y69..80
    hx, hy = 123, 69
    R(d, hx, hy, hx + 6, hy + 1, OUT)
    R(d, hx + 1, hy, hx + 5, hy, WOOD_L)
    R(d, hx, hy + 2, hx + 6, hy + 9, OUT)
    R(d, hx + 1, hy + 2, hx + 5, hy + 9, GLASS_D)
    R(d, hx + 1, hy + 2, hx + 5, hy + 3, (80, 100, 112, 255))
    # sand
    for (x, y, c) in ((hx + 2, hy + 4, GOLD), (hx + 3, hy + 4, GOLD_L), (hx + 4, hy + 4, GOLD),
                      (hx + 3, hy + 5, GOLD), (hx + 3, hy + 6, GOLD_L),
                      (hx + 2, hy + 8, GOLD), (hx + 3, hy + 8, GOLD_L), (hx + 4, hy + 8, GOLD)):
        px[x, y] = c
    px[hx + 2, hy + 2] = (200, 220, 230, 255)
    R(d, hx, hy + 10, hx + 6, hy + 11, OUT)
    R(d, hx + 1, hy + 10, hx + 5, hy + 10, WOOD_L)
    # red bottle at x132..137, y69..80
    draw_bottle(px, 132, 69, (200, 62, 54, 255), (255, 150, 120, 255), (120, 30, 30, 255), w=6, h=12)
    # little gold bowl of trinkets near the Fence's right (x 90..92? keep clear) -> skip


def draw_cart(canvas, crect=CRATE):
    d = ImageDraw.Draw(canvas)
    px = canvas.load()

    # ---------------- wheels (drawn first, counter covers their tops)
    draw_wheel(canvas, 62, 100, 10)
    draw_wheel(canvas, 136, 100, 10)

    # ---------------- counter / cart body
    # outline + top surface x58..140, y76..84
    R(d, 57, 75, 141, 101, OUT)
    R(d, 58, 76, 140, 83, WOOD_L)
    R(d, 58, 76, 140, 76, WOOD_H)
    R(d, 58, 77, 140, 78, WOOD_L)
    R(d, 59, 79, 139, 82, WOOD)
    R(d, 59, 83, 139, 83, WOOD_D)
    for sx in range(64, 140, 9):
        R(d, sx, 79, sx, 82, WOOD_D)
        px[sx - 1, 79] = WOOD_L
        px[sx - 1, 80] = WOOD_L
    R(d, 59, 76, 59, 83, WOOD_H)
    R(d, 139, 77, 139, 83, WOOD_D)
    # front panel x60..138, y84..100
    R(d, 60, 84, 138, 100, OUT)
    R(d, 61, 85, 137, 99, WOOD)
    R(d, 61, 85, 137, 85, WOOD_D)
    R(d, 61, 86, 137, 86, WOOD_L)
    for sx in range(67, 138, 8):
        R(d, sx, 86, sx, 99, WOOD_D)
        R(d, sx + 1, 87, sx + 1, 98, WOOD_L if (sx // 8) % 2 == 0 else WOOD)
    # nail dots
    for nx in (64, 74, 84, 94, 104, 114, 124, 134):
        px[nx, 87] = IRON
        px[nx, 98] = IRON_D
    # iron corner brackets
    for x0, x1 in ((61, 66), (132, 137)):
        R(d, x0, 95, x1, 99, IRON_D)
        R(d, x0, 95, x1, 96, IRON)
        px[x0, 95] = IRON_L
        px[x1 - 1, 95] = RIVET
    # teal/gold guild emblem on the cart front (paw print on a teal roundel)
    # roundel centre (99, 92), r 8
    disc(px, 99, 92, 8.2, OUT)
    disc(px, 99, 92, 7.2, GOLD)
    disc(px, 99, 92, 6.1, TEAL)
    ring_px(px, 99, 92, 6.2, 7.2, GOLD_L)
    for y in range(84, 101):
        for x in range(90, 109):
            d2 = (x - 99) ** 2 + (y - 92) ** 2
            if 36 < d2 <= 52:
                if x < 99 and y < 93:
                    px[x, y] = GOLD_L
                elif x > 99 and y > 92:
                    px[x, y] = GOLD_D
            elif d2 <= 36:
                if (x - 99) + (y - 92) > 5:
                    px[x, y] = TEAL_D
                elif (x - 99) + (y - 92) < -5:
                    px[x, y] = TEAL_L
    paw(px, 99, 92, col=GOLD_L, shade=GOLD, hi=GOLD_H, scale=2)
    px[94, 87] = TEAL_H
    px[95, 86] = TEAL_H

    # ---------------- awning: x56..144, ridge y50..53, canopy 54..66, trim 66..67, valance 68..76
    # dark outline block
    R(d, 54, 49, 145, 77, OUT)
    # ridge pole
    R(d, 55, 50, 144, 52, WOOD_L)
    R(d, 55, 50, 144, 50, WOOD_H)
    R(d, 55, 52, 144, 52, WOOD_D)
    for x in range(58, 144, 6):
        px[x, 51] = WOOD_D
    # canopy stripes 8px: x56..143 -> 11 stripes
    for i in range(11):
        x0 = 56 + i * 8
        x1 = x0 + 7
        if i % 2 == 0:
            base_c, hi_c, sh_c, edge_c = TEAL, TEAL_L, TEAL_D, TEAL_H
        else:
            base_c, hi_c, sh_c, edge_c = CREAM, CREAM_L, CREAM_D, CREAM_DD
        # body y53..66
        R(d, x0, 53, x1, 66, base_c)
        R(d, x0, 53, x1, 54, hi_c)
        R(d, x0, 53, x0 + 1, 66, hi_c if i % 2 else TEAL_L)
        R(d, x1 - 1, 57, x1, 66, sh_c)
        R(d, x0, 63, x1, 66, sh_c) if i % 2 else R(d, x0, 64, x1, 66, sh_c)
        R(d, x0, 63, x1, 63, base_c)
        # scallop valance tab y68..76
        R(d, x0, 68, x1, 73, base_c)
        R(d, x0, 68, x1, 68, hi_c)
        R(d, x0, 68, x0, 73, hi_c if i % 2 else TEAL_L)
        R(d, x1, 68, x1, 73, sh_c)
        # rounded tab bottom
        R(d, x0 + 1, 74, x1 - 1, 74, base_c)
        R(d, x0 + 2, 75, x1 - 2, 75, base_c)
        R(d, x0 + 3, 76, x0 + 4, 76, base_c)
        # outline under the tabs
        R(d, x0 + 1, 74, x0 + 1, 74, OUT) if False else None
        R(d, x0 + 2, 75, x0 + 2, 75, OUT) if False else None
        px[x0 + 2, 75] = OUT
        px[x1 - 2, 75] = OUT
        px[x0 + 3, 76] = OUT
        px[x0 + 4, 76] = OUT
        px[x0 + 2, 74] = OUT
        px[x1 - 2, 74] = OUT
        # gold trim beads at the stripe top
        px[x0 + 3, 67] = GOLD_L
        px[x0 + 4, 67] = GOLD
    # gold braid line between canopy and valance
    R(d, 55, 67, 144, 67, GOLD_D)
    for x in range(56, 144, 3):
        px[x, 67] = GOLD
    for x in range(57, 144, 6):
        px[x, 67] = GOLD_L
    # outline the canopy edges
    for y in range(53, 77):
        px[55, y] = OUT
        px[144, y] = OUT
    # scallop outline on the bottom edge
    for i in range(11):
        x0 = 56 + i * 8
        for x in range(x0, x0 + 8):
            px[x, 74] = OUT
        px[x0 + 2, 75] = OUT
        px[x0 + 3, 76] = OUT
        px[x0 + 4, 76] = OUT
        px[x0 + 5, 75] = OUT
    # little teal/gold pennant hanging from the awning's right end
    R(d, 141, 60, 149, 76, OUT)
    R(d, 142, 61, 148, 74, TEAL)
    R(d, 142, 61, 148, 62, TEAL_L)
    R(d, 142, 63, 143, 73, TEAL_L)
    R(d, 147, 63, 148, 73, TEAL_D)
    px[144, 75] = TEAL
    px[145, 75] = TEAL
    px[146, 75] = TEAL_D
    paw(px, 145, 68, col=GOLD_L, shade=GOLD, hi=GOLD_H, scale=0)

    # ---------------- front posts + hanging lanterns
    for x0 in (55, 139):
        R(d, x0, 54, x0 + 7, 89, OUT)
        R(d, x0 + 1, 55, x0 + 6, 88, WOOD)
        R(d, x0 + 1, 55, x0 + 2, 88, WOOD_L)
        R(d, x0 + 1, 55, x0 + 1, 88, WOOD_H)
        R(d, x0 + 5, 55, x0 + 6, 88, WOOD_D)
        for by in (60, 86):
            R(d, x0, by, x0 + 7, by + 2, OUT)
            R(d, x0 + 1, by, x0 + 6, by, IRON_L)
            R(d, x0 + 1, by + 1, x0 + 6, by + 1, IRON)
            R(d, x0 + 1, by + 2, x0 + 6, by + 2, IRON_D)
            px[x0 + 3, by + 1] = RIVET
    # lanterns hanging in front of the posts at the awning corners
    draw_lantern(d, px, 52, 62, 10, 12)
    draw_lantern(d, px, 139, 62, 10, 12)

    # ---------------- goods on the counter
    draw_goods(canvas)

    # ---------------- crates (in-game crate art) beside the cart
    crate = Image.open(crect).convert('RGBA')
    for (x, y) in ((36, 82), (46, 96)):
        canvas.alpha_composite(crate, (x, y))
    # rope/tie and small tag on the top crate
    R(d, 40, 90, 47, 90, (150, 120, 80, 255))
    R(d, 40, 91, 47, 91, (110, 86, 56, 255))
    px[44, 90] = CREAM_L
    px[45, 90] = CREAM
    px[44, 91] = CREAM_D
    px[45, 91] = CREAM_D


def draw_campfire(canvas):
    d = ImageDraw.Draw(canvas)
    px = canvas.load()
    cx, cy = 238, 127
    # ring of stones (ellipse rx 12, ry 9), back half first
    stones = []
    for ang in range(0, 360, 26):
        a = math.radians(ang + 8)
        sx = cx + math.cos(a) * 12.5
        sy = cy + math.sin(a) * 9.0
        stones.append((sx, sy, ang))
    stones.sort(key=lambda s: s[1])
    for sx, sy, ang in stones:
        if sy < cy:
            continue
        disc(px, sx, sy, 3.6, OUT)
        disc(px, sx, sy, 2.8, STONE)
        disc(px, sx - 0.6, sy - 0.6, 1.6, STONE_L)
        px[int(sx) - 1, int(sy) - 2] = STONE_H
    # ash bed
    disc(px, cx, cy, 9.0, OUT)
    disc(px, cx, cy, 8.0, (48, 40, 38, 255))
    disc(px, cx, cy + 1, 6.2, ASH)
    # crossed logs
    for (x0, y0, x1, y1) in ((cx - 8, cy + 4, cx + 5, cy - 3), (cx + 8, cy + 4, cx - 5, cy - 3),
                             (cx - 7, cy - 2, cx + 6, cy + 5)):
        px_line(px, x0, y0, x1, y1, OUT, thick=4)
        px_line(px, x0, y0, x1, y1, WOOD, thick=2)
        px_line(px, x0, y0, x1, y1, WOOD_L, thick=1)
    # embers
    rng = random.Random(31)
    for _ in range(26):
        ex = cx + rng.randint(-6, 6)
        ey = cy + rng.randint(-2, 5)
        px[ex, ey] = rng.choice([WARM, WARM_L, (255, 120, 50, 255), WARM_H])
    # flame (teardrop) rising from the logs
    flame = [
        (0, -10, WARM), (0, -9, WARM), (-1, -9, WARM_L), (1, -9, WARM_L),
        (0, -8, WARM_L), (-1, -8, WARM_L), (1, -8, WARM_L), (-2, -8, WARM), (2, -8, WARM),
        (0, -7, WARM_H), (-1, -7, WARM_H), (1, -7, WARM_H), (-2, -7, WARM_L), (2, -7, WARM_L),
        (-3, -7, WARM), (3, -7, WARM),
        (-1, -6, WARM_H), (0, -6, WARM_H), (1, -6, WARM_H), (-2, -6, WARM_L), (2, -6, WARM_L),
        (-3, -6, WARM_L), (3, -6, WARM_L), (-4, -6, WARM), (4, -6, WARM),
        (-2, -5, WARM_H), (-1, -5, WARM_H), (0, -5, WARM_H), (1, -5, WARM_H), (2, -5, WARM_H),
        (-3, -5, WARM_L), (3, -5, WARM_L), (-4, -5, WARM_L), (4, -5, WARM_L),
        (-3, -4, WARM_L), (-2, -4, WARM_H), (-1, -4, WARM_H), (0, -4, WARM_H), (1, -4, WARM_H), (2, -4, WARM_H), (3, -4, WARM_L),
        (-4, -4, WARM), (4, -4, WARM),
        (-2, -3, WARM_L), (-1, -3, WARM_H), (0, -3, WARM_H), (1, -3, WARM_H), (2, -3, WARM_L),
        (-3, -3, WARM), (3, -3, WARM),
        (-1, -2, WARM_L), (0, -2, WARM_H), (1, -2, WARM_L),
    ]
    for fx, fy, c in flame:
        px[cx + fx, cy + fy] = c
    # warm embers on the stones facing the fire
    for sx, sy, ang in stones:
        if abs(int(sx) - cx) < 10 and abs(int(sy) - cy) < 9:
            px[int(sx), int(sy) - 1] = (255, 170, 90, 255)
    # front stones
    for sx, sy, ang in stones:
        if sy < cy:
            continue
        disc(px, sx, sy, 3.6, OUT)
        disc(px, sx, sy, 2.8, STONE)
        disc(px, sx - 0.6, sy - 0.6, 1.6, STONE_L)
        px[int(sx) - 1, int(sy) - 2] = STONE_H
        if abs(sx - cx) < 8:
            px[int(sx), int(sy) - 1] = (226, 150, 84, 255)
    # a few sparks above the fire
    for (sx, sy) in ((cx - 4, cy - 12), (cx + 3, cy - 14), (cx + 1, cy - 16), (cx - 1, cy - 13)):
        px[sx, sy] = WARM_H

    # log seat (left of the fire)
    lx0, ly0, lx1, ly1 = 206, 130, 225, 138
    R(d, lx0, ly0, lx1, ly1, OUT)
    R(d, lx0 + 1, ly0 + 1, lx1 - 1, ly1 - 1, WOOD)
    R(d, lx0 + 1, ly0 + 1, lx1 - 1, ly0 + 2, WOOD_L)
    R(d, lx0 + 1, ly0 + 4, lx1 - 1, ly0 + 4, WOOD_D)
    R(d, lx0 + 1, ly1 - 2, lx1 - 1, ly1 - 1, WOOD_D)
    # end rings
    R(d, lx0, ly0 + 1, lx0 + 2, ly1 - 1, OUT)
    R(d, lx0 + 1, ly0 + 2, lx0 + 2, ly1 - 2, WOOD_L)
    px[lx0 + 1, ly0 + 3] = WOOD_D
    px[lx0 + 2, ly0 + 5] = WOOD_D
    px[lx0 + 1, ly0 + 6] = WOOD_D
    px[lx1 - 2, ly0 + 3] = WOOD_D
    px[lx1 - 3, ly0 + 6] = WOOD_D
    # knot + moss
    px[lx0 + 10, ly0 + 3] = WOOD_D
    px[lx0 + 11, ly0 + 3] = WOOD_D
    px[lx0 + 9, ly0 + 5] = (78, 104, 44, 255)
    px[lx0 + 10, ly0 + 5] = (98, 124, 52, 255)


def draw_string_lights(canvas):
    """Warm bulb string from the right gate post to the right-hand tree."""
    px = canvas.load()
    x0, y0, x1, y1 = 187, 38, 264, 46
    bulbs = []
    for x in range(x0, x1 + 1):
        t = (x - x0) / (x1 - x0)
        y = y0 + (y1 - y0) * t + 17.0 * math.sin(math.pi * t)
        yi = round(y)
        px[x, yi] = (40, 30, 26, 255)
        px[x, yi + 1] = (28, 22, 20, 255) if x % 2 else (40, 30, 26, 255)
        if (x - x0) % 9 == 4:
            bulbs.append((x, yi + 2))
    for (bx, by) in bulbs:
        px[bx, by] = OUT
        px[bx + 1, by] = OUT
        px[bx, by + 1] = WARM_L
        px[bx + 1, by + 1] = WARM_L
        px[bx, by + 2] = WARM_H
        px[bx + 1, by + 2] = WARM_L
        px[bx, by + 3] = WARM
        px[bx + 1, by + 3] = WARM
    return bulbs


def draw_decor(canvas, forest):
    """Small flowers/tufts (harvested from the forest room) + original bits on the glade."""
    # harvested 12x14 patches (their surrounding grass matches the camp's grass tile)
    patches = [
        ((126, 60, 140, 72), (196, 54)),    # white flower, right of the gate
        ((196, 68, 210, 82), (214, 68)),    # yellow flower, top of the right glade
        ((108, 88, 122, 102), (238, 90)),   # cyan flower, right glade
        ((116, 74, 130, 88), (250, 74)),    # tuft, right edge
        ((204, 102, 218, 116), (250, 100)), # orange flower, right glade
        ((116, 74, 130, 88), (204, 72)),    # tuft, right of the stall
        ((126, 60, 140, 72), (228, 72)),    # white flower, right glade
        ((196, 68, 210, 82), (188, 46)),    # yellow flower, right of gate
    ]
    for (box, (dx, dy)) in patches:
        canvas.alpha_composite(forest.crop(box), (dx, dy))
    px = canvas.load()
    # original tiny blue/white flowers and pebbles in the right glade
    for (x, y) in ((244, 108), (257, 112), (234, 100), (242, 84), (246, 70), (256, 84), (200, 68)):
        px[x, y] = CREAM
        px[x + 1, y] = CREAM_L
        px[x, y + 1] = TEAL
        px[x + 1, y + 1] = (140, 180, 90, 255)
    for (x, y) in ((112, 140), (200, 148), (96, 120), (176, 136), (152, 128)):
        px[x, y] = (150, 126, 104, 255)
        px[x + 1, y] = (176, 150, 124, 255)
        px[x, y + 1] = (108, 86, 66, 255)
        px[x + 1, y + 1] = (132, 108, 82, 255)


# ------------------------------------------------------------------ dusk lighting
LIGHTS = [
    # (x, y, rx, ry, strength, colour)
    (160, 112, 120, 70, 0.20, (255, 174, 106)),   # broad warm wash over the camp clearing
    (100, 84, 64, 40, 0.42, (255, 166, 86)),      # stall glow
    (57, 73, 22, 22, 0.34, (255, 188, 110)),      # stall lantern L
    (144, 73, 22, 22, 0.34, (255, 188, 110)),     # stall lantern R
    (140, 34, 16, 16, 0.34, (255, 186, 108)),     # gate lantern L
    (180, 34, 16, 16, 0.34, (255, 186, 108)),     # gate lantern R
    (160, 40, 28, 24, 0.24, (255, 156, 88)),      # doorway glow
    (140, 150, 18, 18, 0.38, (255, 186, 108)),    # bottom lantern L
    (180, 150, 18, 18, 0.38, (255, 186, 108)),    # bottom lantern R
    (238, 127, 54, 46, 0.50, (255, 148, 68)),     # campfire
    (238, 124, 18, 16, 0.22, (255, 196, 116)),    # campfire core
    (234, 78, 74, 52, 0.12, (236, 170, 118)),     # right glade fill
]


def dusk(canvas, bulbs):
    arr = np.array(canvas.convert('RGB')).astype(np.float32)
    ambient = np.array([0.60, 0.62, 0.76], dtype=np.float32)
    out = arr * ambient
    # cool blue lift in the deepest shadows so the forest never goes muddy black
    lum = out.mean(axis=2, keepdims=True) / 255.0
    out += np.array([3, 5, 13], dtype=np.float32) * (1.0 - np.clip(lum * 3.2, 0, 1))
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    for (lx, ly, rx, ry, s, col) in LIGHTS:
        dd = ((xx - lx) / rx) ** 2 + ((yy - ly) / ry) ** 2
        t = np.clip(1.0 - dd, 0.0, 1.0)
        f = t ** 1.7
        out += f[..., None] * np.array(col, dtype=np.float32) * s
    for (bx, by) in bulbs:
        dd = ((xx - bx) / 12.0) ** 2 + ((yy - (by + 1)) / 12.0) ** 2
        t = np.clip(1.0 - dd, 0.0, 1.0)
        out += (t ** 1.8)[..., None] * np.array([255, 200, 125], dtype=np.float32) * 0.34
    # gentle vignette
    v = 1.0 - 0.22 * np.clip(((xx - 160) / 190.0) ** 2 + ((yy - 96) / 118.0) ** 2, 0, 1)
    out *= v[..., None]
    out = np.clip(out, 0, 255)
    # restore some punch after the ambient multiply
    out = 255.0 * np.power(out / 255.0, 0.94)
    out = np.clip(out, 0, 255).astype(np.uint8)
    img = Image.fromarray(out, 'RGB').convert('RGBA')
    return img


def fireflies(canvas):
    px = canvas.load()
    # (x, y, bright?)  warm-green motes in the dark forest edge + around the track
    pts = [(18, 58, 1), (44, 34, 0), (72, 28, 1), (106, 30, 0), (128, 52, 0), (30, 92, 0),
           (12, 126, 1), (24, 146, 0), (80, 156, 0), (196, 32, 1), (246, 30, 0), (286, 40, 1),
           (304, 74, 0), (298, 104, 1), (308, 140, 0), (270, 150, 0), (214, 60, 0), (228, 46, 1),
           (250, 120, 0), (202, 112, 0), (166, 44, 0), (150, 58, 0)]
    for (x, y, b) in pts:
        c = (245, 244, 150, 255) if b else (190, 214, 110, 255)
        px[x, y] = c
        if b:
            px[x - 1, y] = (96, 108, 58, 255)
            px[x + 1, y] = (96, 108, 58, 255)
            px[x, y - 1] = (96, 108, 58, 255)
            px[x, y + 1] = (96, 108, 58, 255)


# ------------------------------------------------------------------ build
def build():
    forest = Image.open(FOREST).convert('RGBA')
    canvas, dirt = build_base(forest)
    paste_crops(canvas, forest)
    draw_gate(canvas)
    draw_bottom_gate(canvas)
    draw_cart(canvas)
    draw_sign(canvas)
    draw_campfire(canvas)
    bulbs = draw_string_lights(canvas)
    draw_decor(canvas, forest)
    canvas = dusk(canvas, bulbs)
    fireflies(canvas)
    return canvas


def debug(canvas, path):
    dbg = canvas.copy()
    d = ImageDraw.Draw(dbg, 'RGBA')
    for (x, y, w, h) in [CART_RECT] + CRATE_RECTS + GATE_POST_RECTS:
        d.rectangle([x, y, x + w - 1, y + h - 1], outline=(255, 255, 0, 255), fill=(255, 255, 0, 60))
    for (x, y, w, h) in [FIRE_RECT, LOG_RECT, TREE_RECT] + POST_RECTS:
        d.rectangle([x, y, x + w - 1, y + h - 1], outline=(255, 160, 0, 255), fill=(255, 160, 0, 40))
    for (x, y, w, h) in FRAME_RECTS:
        d.rectangle([x, y, x + w - 1, y + h - 1], outline=(255, 60, 60, 255))
    d.rectangle([DOOR_RECT_SPEC[0], DOOR_RECT_SPEC[1], DOOR_RECT_SPEC[0] + DOOR_RECT_SPEC[2] - 1, DOOR_RECT_SPEC[1] + DOOR_RECT_SPEC[3] - 1],
                outline=(0, 255, 255, 255))
    d.rectangle([DOOR_DRAW[0], DOOR_DRAW[1], DOOR_DRAW[0] + 31, DOOR_DRAW[1] + 23], outline=(0, 160, 255, 255))
    for (px_, py_) in PLAYER_SPAWNS:
        d.ellipse([px_ - 7, py_ - 7, px_ + 7, py_ + 7], outline=(0, 255, 120, 255), width=2)
    d.ellipse([FENCE_POS[0] - 8, FENCE_POS[1] - 8, FENCE_POS[0] + 8, FENCE_POS[1] + 8], outline=(255, 0, 255, 255), width=2)
    d.ellipse([FENCE_INTERACT[0] - 4, FENCE_INTERACT[1] - 4, FENCE_INTERACT[0] + 4, FENCE_INTERACT[1] + 4], outline=(255, 120, 255, 255), width=2)
    d.rectangle([146, 154, 174, 180], outline=(255, 120, 0, 255))
    d.rectangle([146, 0, 174, 26], outline=(255, 120, 0, 255))
    save_rgb(upscale(dbg, 4), path)


if __name__ == '__main__':
    out_dir = os.path.join(HERE, 'out')
    os.makedirs(out_dir, exist_ok=True)
    img = build()
    save_rgb(img, os.path.join(ROOMS, 'fence-camp.png'))
    save_rgb(upscale(img, 4), os.path.join(ROOMS, 'fence-camp-preview.png'))
    debug(img, os.path.join(out_dir, 'fence-camp-debug.png'))
    # quick test: door overlay on the north gate + at the forest bottom centre
    door = Image.open(os.path.join(ROOMS, 'door.png')).convert('RGBA')
    test = img.copy()
    test.alpha_composite(door.crop((0, 0, 32, 24)), (144, 23))
    save_rgb(upscale(test, 4), os.path.join(out_dir, 'fence-camp-door-closed-preview.png'))
    test2 = img.copy()
    test2.alpha_composite(door.crop((32, 0, 64, 24)), (144, 23))
    save_rgb(upscale(test2, 4), os.path.join(out_dir, 'fence-camp-door-open-preview.png'))
    print('camp built')
