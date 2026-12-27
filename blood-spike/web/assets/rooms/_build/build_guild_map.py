#!/usr/bin/env python3
"""Build the guild's overland map art (pixel art, 408x212 rendered at 2x).

The guild map is an original pixel-art map: sea, coast, forest, oasis, ruins and
vault regions, dotted roads between the seven scenario pins, landmarks at each
pin, a compass rose and a small ship. It is drawn at native 408x212 and
upscaled 2x to 816x424 so it stays crisp when the map canvas scales it.

Pin percentages live in web/js/data.js and are mirrored here only for art
placement and sanity checks (the smoke test verifies the interactive pins).

Usage: python3 web/assets/rooms/_build/build_guild_map.py
"""
from pathlib import Path
import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
ROOMS = HERE.parent
WEB = ROOMS.parent.parent
OUT = ROOMS / "guild-map.png"
PREVIEW = ROOMS / "guild-map-preview.png"
FONT = WEB / "assets" / "font" / "NormalFont.ttf"

W, H = 408, 212
SCALE = 2

# Pin percentages in data.js -> native map pixels.
PINS = {
    "sweep": (0.17, 0.36),
    "relics": (0.28, 0.69),
    "vault": (0.67, 0.38),
    "skirmish": (0.45, 0.24),
    "gauntlet": (0.63, 0.74),
    "descent": (0.86, 0.56),
    "guild-gauntlet": (0.47, 0.55),
}

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------
SEA = (10, 33, 43)
SEA_DARK = (7, 24, 33)
SEA_MID = (13, 41, 52)
SEA_LIGHT = (22, 66, 76)
WAVE = (33, 94, 104)
WAVE_HI = (104, 187, 186)
FOAM = (196, 231, 220)
COAST_DARK = (16, 15, 11)
COAST = (203, 173, 115)
COAST_LIGHT = (232, 206, 154)

FOREST = (27, 59, 42)
FOREST_DARK = (18, 42, 30)
FOREST_MID = (32, 69, 48)
FOREST_LIGHT = (40, 84, 57)
FOREST_HI = (58, 112, 72)
TRUNK = (62, 43, 28)
TRUNK_DARK = (37, 25, 16)
AUTUMN = (176, 118, 43)
AUTUMN_HI = (224, 164, 68)

OASIS = (215, 181, 111)
OASIS_LIGHT = (232, 204, 142)
OASIS_DARK = (192, 155, 88)
OASIS_HI = (244, 220, 163)
WATER = (20, 77, 86)
WATER_MID = (34, 122, 126)
WATER_HI = (106, 197, 188)
PALM = (47, 108, 61)
PALM_HI = (91, 157, 80)

RUINS = (103, 86, 61)
RUINS_DARK = (77, 63, 45)
RUINS_MID = (116, 97, 69)
RUINS_LIGHT = (139, 118, 86)
STONE = (164, 148, 117)
STONE_HI = (199, 183, 148)
STONE_DARK = (93, 82, 62)
MOSS = (73, 110, 69)
BANNER = (156, 55, 49)
BANNER_HI = (205, 83, 68)
GOLD = (224, 179, 92)
GOLD_HI = (255, 224, 154)

VAULT = (40, 31, 61)
VAULT_DARK = (26, 20, 42)
VAULT_MID = (52, 40, 79)
VAULT_LIGHT = (65, 51, 98)
CRYSTAL = (112, 82, 190)
CRYSTAL_HI = (181, 153, 255)
CRYSTAL_GLOW = (231, 214, 255)
OBSIDIAN = (21, 16, 33)
FISSURE = (88, 59, 155)
FISSURE_HI = (156, 122, 238)

ROCK = (89, 80, 66)
ROCK_DARK = (55, 50, 41)
ROCK_LIGHT = (132, 120, 99)
ROCK_HI = (170, 158, 134)
SNOW = (221, 214, 197)
SNOW_SHADE = (154, 164, 160)
VAULT_ROCK = (63, 49, 86)
VAULT_ROCK_DARK = (38, 29, 55)
VAULT_ROCK_LIGHT = (103, 82, 133)
VAULT_SNOW = (174, 151, 214)

CREAM = (247, 237, 216)
INK = (8, 15, 12)
GOLD_TEXT = (255, 224, 154)

# ---------------------------------------------------------------------------
# Small pixel helpers
# ---------------------------------------------------------------------------


def ellipse_mask(cx, cy, rx, ry):
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).ellipse([round(cx - rx), round(cy - ry), round(cx + rx), round(cy + ry)], fill=255)
    return m


def poly_mask(points):
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon([(round(x), round(y)) for x, y in points], fill=255)
    return m


def mask_or(*masks):
    out = masks[0]
    for m in masks[1:]:
        out = ImageChops.lighter(out, m)
    return out


def mask_and(a, b):
    return ImageChops.darker(a, b)


def mask_not(m):
    return ImageChops.invert(m)


def px(d, x, y, color, w=1, h=1):
    d.rectangle([round(x), round(y), round(x) + w - 1, round(y) + h - 1], fill=color)


def text_pixel(d, xy, text, size, fill=CREAM, shadow=INK, outline=True):
    font = ImageFont.truetype(str(FONT), size)
    x, y = round(xy[0]), round(xy[1])
    if outline:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)):
            d.text((x + dx, y + dy), text, font=font, fill=shadow)
    d.text((x, y), text, font=font, fill=fill)


def texture_layer(base, palette, seed, blobs=45, specks=900):
    img = Image.new("RGB", (W, H), base)
    d = ImageDraw.Draw(img)
    r = random.Random(seed)
    for _ in range(blobs):
        cx, cy = r.randint(-12, W + 12), r.randint(-12, H + 12)
        rx, ry = r.randint(2, 8), r.randint(2, 4)
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=palette[r.randrange(len(palette))])
    for _ in range(specks):
        x, y = r.randint(0, W - 1), r.randint(0, H - 1)
        c = palette[r.randrange(len(palette))]
        px(d, x, y, c, r.choice((1, 1, 2)), 1)
    return img


# ---------------------------------------------------------------------------
# Geometry
# ---------------------------------------------------------------------------

# Coastline: a continent with sea at the top, bottom-left and bottom-right.
LAND = [
    (11, 58), (17, 42), (30, 29), (47, 19), (66, 13), (88, 11), (108, 13),
    (126, 9), (146, 11), (168, 14), (192, 12), (215, 10), (239, 12),
    (262, 10), (283, 14), (307, 14), (328, 12), (350, 14), (371, 21),
    (388, 31), (400, 46), (406, 66), (406, 89), (401, 111), (395, 130),
    (389, 150), (380, 165), (368, 173), (358, 182), (344, 191), (327, 198),
    (309, 203), (289, 205), (270, 200), (250, 205), (229, 203), (210, 207),
    (188, 203), (168, 206), (148, 203), (129, 206), (111, 203), (94, 205),
    (75, 200), (58, 194), (43, 186), (31, 176), (21, 165), (13, 150),
    (8, 133), (5, 113), (4, 92), (5, 75),
]

LAND_MASK = poly_mask(LAND)

# Regions (rough organic unions; the land mask clips the coast).
OASIS_MASK = mask_or(
    ellipse_mask(193, 43, 66, 38),
    ellipse_mask(164, 57, 38, 24),
    ellipse_mask(230, 55, 36, 25),
    ellipse_mask(204, 29, 46, 27),
    ellipse_mask(145, 42, 22, 24),
)
RUINS_MASK = mask_or(
    ellipse_mask(235, 120, 76, 51),
    ellipse_mask(215, 165, 66, 41),
    ellipse_mask(276, 105, 46, 41),
    ellipse_mask(184, 150, 36, 31),
    ellipse_mask(262, 166, 41, 36),
    ellipse_mask(150, 122, 24, 24),
)
VAULT_MASK = mask_or(
    poly_mask([(282, 0), (408, 0), (408, 212), (260, 212), (270, 180), (280, 160),
               (295, 140), (290, 110), (275, 85), (281, 55), (275, 30)]),
    ellipse_mask(345, 90, 62, 72),
    ellipse_mask(351, 140, 51, 52),
    ellipse_mask(310, 80, 36, 36),
    ellipse_mask(333, 165, 42, 36),
    ellipse_mask(382, 105, 30, 55),
    ellipse_mask(300, 150, 26, 34),
)
FOREST_MASK = poly_mask([
    (0, 0), (168, 0), (160, 24), (152, 48), (158, 74), (168, 98), (162, 118),
    (152, 136), (148, 158), (156, 180), (170, 200), (168, 212), (0, 212),
])

FOREST_ONLY = mask_and(mask_and(LAND_MASK, mask_not(mask_or(OASIS_MASK, RUINS_MASK, VAULT_MASK))), FOREST_MASK)


def inside(mask, x, y):
    if x < 0 or y < 0 or x >= W or y >= H:
        return False
    return mask.getpixel((int(x), int(y))) > 0


def native_pin(name):
    px_, py_ = PINS[name]
    return round(px_ * W), round(py_ * H)


# ---------------------------------------------------------------------------
# Path helper
# ---------------------------------------------------------------------------

ROAD_POINTS = [
    [("sweep", "skirmish"), [(69, 76), (94, 65), (126, 56), (154, 51), (184, 51)]],
    [("sweep", "relics"), [(69, 76), (75, 100), (88, 122), (104, 136), (114, 146)]],
    [("relics", "guild-gauntlet"), [(114, 146), (143, 141), (166, 131), (184, 122), (192, 117)]],
    [("guild-gauntlet", "vault"), [(192, 117), (218, 112), (244, 98), (262, 88), (273, 81)]],
    [("skirmish", "vault"), [(184, 51), (207, 62), (234, 71), (255, 76), (273, 81)]],
    [("guild-gauntlet", "gauntlet"), [(192, 117), (214, 133), (234, 146), (248, 153), (257, 157)]],
    [("vault", "descent"), [(273, 81), (298, 88), (322, 98), (338, 108), (351, 119)]],
    [("gauntlet", "descent"), [(257, 157), (282, 160), (305, 152), (326, 136), (351, 119)]],
]


def catmull(points, steps=10):
    pts = [points[0]] + list(points) + [points[-1]]
    out = []
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        for s in range(steps):
            t = s / steps
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, y))
    out.append(points[-1])
    return out


def build_roads():
    roads = []
    for _, pts in ROAD_POINTS:
        roads.append(catmull(pts, 12))
    return roads


ROADS = build_roads()


def near_road(x, y, dist=5.0):
    for road in ROADS:
        for rx, ry in road[::2]:
            if (rx - x) ** 2 + (ry - y) ** 2 <= dist * dist:
                return True
    return False


# ---------------------------------------------------------------------------
# Art pieces
# ---------------------------------------------------------------------------


def draw_tree(d, x, y, size, kind="oak", autumn=False):
    """x,y is the trunk base. Small chunky pixel tree with shadow + highlights."""
    r = random.Random(x * 131 + y * 17)
    shadow = (11, 26, 19)
    d.ellipse([x - size // 2 - 1, y - 2, x + size // 2 + 1, y + 2], fill=shadow)
    px(d, x - 1, y - size // 2, TRUNK, 2, size // 2 + 1)
    px(d, x + 1, y - size // 2, TRUNK_DARK, 1, size // 2)
    if kind == "pine":
        dark = (19, 48, 38) if not autumn else (86, 59, 24)
        mid = (27, 67, 49) if not autumn else (120, 82, 28)
        hi = (42, 92, 60) if not autumn else (162, 112, 38)
        for i, tier in enumerate((size, int(size * 0.78), int(size * 0.56))):
            yy = y - size // 2 - i * 3
            half = max(2, tier // 2)
            d.polygon([(x, yy - 4), (x - half, yy + 2), (x + half, yy + 2)], fill=dark)
            d.polygon([(x, yy - 4), (x - half + 2, yy + 2), (x, yy + 2)], fill=mid)
            px(d, x - 1, yy - 3, hi, 2, 2)
        return
    dark = (17, 42, 30) if not autumn else (108, 70, 25)
    mid = (27, 63, 44) if not autumn else (156, 104, 34)
    hi = (42, 88, 57) if not autumn else (207, 148, 58)
    top = (60, 112, 71) if not autumn else (235, 182, 82)
    # canopy: overlapping blocky blobs
    for ox, oy, rr in ((0, -size // 2 - 2, size // 2), (-size // 3, -size // 3 - 1, max(2, size // 3)), (size // 3, -size // 3 - 1, max(2, size // 3))):
        d.ellipse([x + ox - rr, y + oy - rr, x + ox + rr, y + oy + rr], fill=dark)
    d.ellipse([x - size // 3, y - size // 2 - 4, x + size // 3 - 1, y - 2], fill=mid)
    d.ellipse([x - size // 4 - 1, y - size // 2 - 4, x + 1, y - size // 3], fill=hi)
    r2 = r.randint(0, max(1, size // 3))
    px(d, x - r2, y - size // 2 - 2, top, 1, 1)
    px(d, x + 1, y - size // 2, top, 1, 1)


def draw_bush(d, x, y, size=5):
    d.ellipse([x - size, y - size // 2, x + size, y + size // 2], fill=FOREST_DARK)
    d.ellipse([x - size + 2, y - size // 2 - 1, x + size - 2, y + 1], fill=FOREST_MID)
    px(d, x - 1, y - 2, FOREST_HI, 2, 1)


def draw_palm(d, x, y, height=13, lean=0):
    # curved trunk
    for i in range(height):
        xx = x + int(lean * (i / height) ** 2)
        yy = y - i
        px(d, xx, yy, (92, 66, 40) if i % 3 else (66, 47, 28), 2, 1)
    top_x, top_y = x + lean, y - height
    d.ellipse([top_x - 4, top_y - 2, top_x + 4, top_y + 2], fill=PALM)
    for ang in (-150, -110, -70, -30, 10, 190, 170):
        a = math.radians(ang)
        for t in range(1, 7):
            fx = top_x + round(math.cos(a) * t)
            fy = top_y + round(math.sin(a) * t * 0.55) + (1 if t > 3 else 0)
            px(d, fx, fy, PALM if t < 4 else PALM_HI, 2, 1)
    px(d, top_x - 1, top_y - 1, PALM_HI, 2, 1)


def draw_pillar(d, x, y, height=13, broken=False, moss=True):
    # base
    px(d, x - 3, y, STONE_DARK, 8, 2)
    px(d, x - 2, y - 1, STONE, 6, 1)
    # shaft
    px(d, x - 2, y - height, STONE, 5, height - 1)
    px(d, x - 2, y - height, STONE_HI, 1, height - 1)
    px(d, x + 2, y - height, STONE_DARK, 1, height - 1)
    for yy in range(y - height + 2, y - 1, 4):
        px(d, x - 1, yy, STONE_DARK, 3, 1)
    if not broken:
        px(d, x - 3, y - height - 2, STONE, 7, 2)
        px(d, x - 3, y - height - 2, STONE_HI, 7, 1)
    else:
        px(d, x - 2, y - height, STONE_HI, 3, 2)
        px(d, x + 1, y - height + 1, STONE_DARK, 2, 1)
    if moss:
        px(d, x - 2, y - 2, MOSS, 2, 2)
        px(d, x + 1, y - 4, MOSS, 1, 2)


def draw_crystal(d, x, y, height=9, hue=0):
    base = CRYSTAL if hue == 0 else (126, 86, 176)
    hi = CRYSTAL_HI if hue == 0 else (214, 171, 255)
    px(d, x, y - height, hi, 1, 2)
    px(d, x - 1, y - height + 2, base, 3, height - 2)
    px(d, x - 2, y - height + 4, base, 5, max(1, height - 4))
    px(d, x - 1, y - height + 2, hi, 1, max(1, height - 3))
    px(d, x + 1, y - height + 4, (75, 54, 133), 2, max(1, height - 5))


def draw_rock(d, x, y, size=5, pal=ROCK):
    dark = tuple(max(0, c - 28) for c in pal)
    light = tuple(min(255, c + 26) for c in pal)
    d.ellipse([x - size, y - size // 2, x + size, y + size // 2], fill=dark)
    d.ellipse([x - size + 2, y - size // 2 - 1, x + size - 2, y + size // 2 - 2], fill=pal)
    px(d, x - size + 3, y - 2, light, max(1, size - 2), 1)


def draw_mountain(d, x, y, w, h, pal="north", snow=True):
    if pal == "north":
        dark, mid, light, snow_c, snow_s = ROCK_DARK, ROCK, ROCK_LIGHT, SNOW, SNOW_SHADE
    else:
        dark, mid, light, snow_c, snow_s = VAULT_ROCK_DARK, VAULT_ROCK, VAULT_ROCK_LIGHT, VAULT_SNOW, (120, 101, 158)
    base_y = y
    peak_y = y - h
    half = w // 2
    # shadow face
    d.polygon([(x - half, base_y), (x, peak_y), (x + half, base_y)], fill=dark)
    # lit face (left)
    d.polygon([(x - half + 2, base_y), (x, peak_y), (x - 1, base_y)], fill=mid)
    d.polygon([(x - half + 5, base_y - 1), (x, peak_y + 2), (x - 2, base_y - 1)], fill=light)
    # shadow shimmer
    d.polygon([(x + 2, peak_y + 4), (x + 2, base_y), (x + half - 3, base_y - 1)], fill=dark)
    if snow:
        sh = max(3, h // 3)
        d.polygon([(x, peak_y), (x - sh, peak_y + sh), (x - 1, peak_y + sh - 1)], fill=snow_c)
        d.polygon([(x, peak_y), (x + 1, peak_y + sh - 1), (x + sh - 1, peak_y + sh)], fill=snow_s)


def draw_wave(d, x, y, big=False):
    col = WAVE if not big else SEA_LIGHT
    px(d, x, y, col, 3, 1)
    px(d, x + 2, y - 1, WAVE, 3, 1)
    px(d, x + 5, y, WAVE_HI if big else col, 2, 1)
    if big:
        px(d, x + 1, y + 2, WAVE, 4, 1)


# ---------------------------------------------------------------------------
# Region art
# ---------------------------------------------------------------------------

LABEL_BOXES = [
    ("FOREST", (31, 32, 86, 52)),
    ("OASIS", (147, 12, 196, 34)),
    ("RUINS", (168, 177, 224, 199)),
    ("VAULT", (295, 14, 346, 36)),
]


def in_label_box(x, y, pad=3):
    for _, (x0, y0, x1, y1) in LABEL_BOXES:
        if x0 - pad <= x <= x1 + pad and y0 - pad <= y <= y1 + pad:
            return True
    return False


EXCLUSIONS = [
    (69, 76, 27),   # sweep clearing
    (114, 146, 27),  # relics clearing
    (184, 51, 23),   # oasis pin
    (192, 117, 24),  # guild crossroads
    (273, 81, 22),   # vault bridge
    (257, 157, 25),  # colosseum
    (351, 119, 26),  # vault keep
]


def excluded(x, y, pad=0):
    for cx, cy, r in EXCLUSIONS:
        if (x - cx) ** 2 + (y - cy) ** 2 <= (r + pad) ** 2:
            return True
    return False


def draw_forest_art(canvas, d):
    r = random.Random(4207)
    trees = []
    # deterministic scattered forest, avoiding clearings, labels, roads and the coast
    for _ in range(520):
        x, y = r.randint(6, 180), r.randint(9, 204)
        if not inside(FOREST_ONLY, x, y):
            continue
        if excluded(x, y, 4) or in_label_box(x, y, 4):
            continue
        if near_road(x, y, 8):
            continue
        if any((x - tx) ** 2 + (y - ty) ** 2 < 49 for tx, ty in trees):
            continue
        trees.append((x, y))
        if len(trees) >= 86:
            break
    # explicit edge tree clusters around the clearings and the forest rim
    edges = [(22, 62), (28, 96), (36, 132), (46, 164), (66, 186), (92, 190), (48, 46), (72, 30), (98, 38),
             (128, 26), (148, 40), (144, 62), (166, 80), (148, 96), (176, 102), (44, 188), (84, 198)]
    for x, y in edges:
        if not inside(FOREST_ONLY, x, y) or in_label_box(x, y, 2) or excluded(x, y, 1):
            continue
        if near_road(x, y, 7):
            continue
        trees.append((x, y))
    trees = sorted(set(trees), key=lambda p: p[1])
    for x, y in trees:
        roll = r.random()
        kind = "pine" if roll < 0.38 else "oak"
        autumn = roll > 0.9
        size = r.randint(9, 15) if kind == "oak" else r.randint(10, 16)
        draw_tree(d, x, y, size, kind=kind, autumn=autumn)
    # bushes and flower specks around clearings/edges
    for _ in range(55):
        x, y = r.randint(8, 180), r.randint(12, 202)
        if not inside(FOREST_ONLY, x, y) or excluded(x, y, 2) or in_label_box(x, y, 2):
            continue
        if near_road(x, y, 6):
            continue
        if r.random() < 0.68:
            draw_bush(d, x, y, r.randint(3, 5))
        else:
            px(d, x, y, (222, 214, 166), 1, 1)
            px(d, x + 2, y + 1, (176, 150, 232), 1, 1)

    # Small forest pond (decorative) and reeds.
    pond = (40, 120)
    d.ellipse([pond[0] - 11, pond[1] - 5, pond[0] + 11, pond[1] + 5], fill=(32, 45, 29))
    d.ellipse([pond[0] - 9, pond[1] - 4, pond[0] + 9, pond[1] + 4], fill=WATER)
    d.ellipse([pond[0] - 5, pond[1] - 2, pond[0] + 6, pond[1] + 2], fill=WATER_MID)
    px(d, pond[0] - 4, pond[1] - 2, WATER_HI, 6, 1)
    px(d, pond[0] + 4, pond[1] + 2, WATER_HI, 3, 1)
    for rx, ry in ((27, 116), (30, 124), (51, 117), (54, 125)):
        px(d, rx, ry - 4, PALM, 1, 5)
        px(d, rx + 1, ry - 2, PALM_HI, 1, 2)

    # Forest glade around the Mosslight Sweep pin: lighter grass, stones and flowers.
    gx, gy = native_pin("sweep")
    for ox, oy, rx, ry in ((0, 2, 29, 18), (-8, 5, 20, 13), (10, 0, 18, 12)):
        d.ellipse([gx + ox - rx, gy + oy - ry, gx + ox + rx, gy + oy + ry], fill=(45, 82, 52))
    for _ in range(16):
        fx, fy = gx + r.randint(-22, 22), gy + r.randint(-11, 13)
        px(d, fx, fy, r.choice(((224, 210, 154), (198, 172, 226), (255, 239, 189))), 1, 1)
    for sx, sy in ((gx - 22, gy + 11), (gx + 20, gy + 13), (gx + 5, gy + 16)):
        draw_rock(d, sx, sy, 3, ROCK)


def draw_oasis_art(canvas, d):
    r = random.Random(9901)
    # dunes / sand ripples
    for cx, cy, rw in ((156, 54, 17), (170, 70, 20), (224, 66, 19), (240, 46, 14), (196, 24, 18), (150, 34, 12), (232, 30, 12)):
        d.arc([cx - rw, cy - 5, cx + rw, cy + 6], 195, 345, fill=OASIS_DARK, width=1)
        d.arc([cx - rw + 4, cy - 4, cx + rw - 4, cy + 5], 195, 340, fill=OASIS_HI, width=1)
    # pool to the right of the skirmish pin
    px0, py0, rx, ry = 213, 40, 28, 12
    d.ellipse([px0 - rx - 3, py0 - ry - 2, px0 + rx + 3, py0 + ry + 2], fill=(144, 120, 73))
    d.ellipse([px0 - rx - 1, py0 - ry - 1, px0 + rx + 1, py0 + ry + 1], fill=(28, 77, 71))
    d.ellipse([px0 - rx + 1, py0 - ry + 1, px0 + rx - 1, py0 + ry - 1], fill=WATER)
    d.ellipse([px0 - rx + 7, py0 - ry + 3, px0 + rx - 5, py0 + ry - 3], fill=WATER_MID)
    for ox, oy, w in ((-14, -2, 10), (-4, 3, 13), (7, -3, 8), (2, 0, 5)):
        px(d, px0 + ox, py0 + oy, WATER_HI, w, 1)
    # little island / reeds in the pool
    d.ellipse([px0 - 3, py0 + 1, px0 + 4, py0 + 4], fill=(122, 99, 60))
    px(d, px0, py0, PALM, 1, 3)
    px(d, px0 + 2, py0 + 1, PALM_HI, 1, 2)
    # palms around the pool
    for x, y, h, lean in ((190, 39, 14, -3), (242, 31, 15, 3), (247, 52, 12, 4), (201, 58, 11, -2), (169, 65, 10, -2)):
        draw_palm(d, x, y, h, lean)
    # dry scrub and stones
    for x, y in ((160, 44), (173, 34), (148, 52), (230, 72), (214, 69), (172, 72), (252, 38), (140, 58)):
        px(d, x, y - 2, (94, 112, 61), 1, 3)
        px(d, x - 1, y - 1, (127, 138, 74), 1, 2)
        px(d, x + 1, y - 1, (76, 95, 51), 1, 2)
    for x, y, s in ((153, 66, 3), (232, 58, 2), (165, 28, 2), (246, 64, 3), (137, 38, 2)):
        draw_rock(d, x, y, s, ROCK_LIGHT)
    # small desert tents left of the pin
    tx, ty = 154, 71
    d.polygon([(tx - 8, ty), (tx, ty - 8), (tx + 8, ty)], fill=(166, 126, 73))
    d.polygon([(tx - 8, ty), (tx, ty - 8), (tx - 1, ty)], fill=(224, 190, 130))
    d.polygon([(tx, ty - 8), (tx + 8, ty), (tx + 1, ty)], fill=(122, 90, 52))
    px(d, tx - 1, ty - 4, (66, 45, 27), 2, 4)
    px(d, tx, ty - 11, GOLD, 1, 4)
    px(d, tx, ty - 12, BANNER, 2, 2)
    # small sun-bleached obelisk on the right dune
    ox, oy = 254, 64
    px(d, ox - 2, oy - 12, STONE, 5, 12)
    px(d, ox - 2, oy - 12, STONE_HI, 1, 12)
    px(d, ox + 2, oy - 12, STONE_DARK, 1, 12)
    px(d, ox - 1, oy - 15, GOLD, 3, 3)
    px(d, ox, oy - 14, GOLD_HI, 1, 1)
    px(d, ox - 3, oy - 1, STONE_DARK, 7, 2)
    px(d, ox - 2, oy - 6, GOLD, 1, 4)


def draw_ruins_art(canvas, d):
    r = random.Random(7331)
    # flagstone fragments / old paving
    for _ in range(40):
        x, y = r.randint(150, 300), r.randint(86, 200)
        if not inside(RUINS_MASK, x, y) or inside(VAULT_MASK, x, y):
            continue
        if excluded(x, y, 2) or in_label_box(x, y, 2) or near_road(x, y, 6):
            continue
        w, h = r.choice(((4, 2), (5, 3), (3, 2), (6, 2)))
        col = r.choice((RUINS_DARK, RUINS_LIGHT, STONE_DARK, RUINS_MID))
        px(d, x, y, col, w, h)
        if r.random() < 0.4:
            px(d, x + 1, y, STONE, max(1, w - 2), 1)
    # moss patches and cracks
    for _ in range(22):
        x, y = r.randint(150, 296), r.randint(92, 198)
        if not inside(RUINS_MASK, x, y) or inside(VAULT_MASK, x, y) or in_label_box(x, y, 2):
            continue
        if excluded(x, y, 2):
            continue
        px(d, x, y, MOSS, r.randint(2, 4), 1)
        px(d, x + 1, y + 1, (56, 86, 55), 2, 1)
    for _ in range(14):
        x, y = r.randint(160, 290), r.randint(100, 198)
        if not inside(RUINS_MASK, x, y) or in_label_box(x, y, 2) or excluded(x, y, 2):
            continue
        px(d, x, y, (65, 53, 37), r.randint(3, 6), 1)
        px(d, x + 2, y + 1, (72, 60, 42), 2, 1)
    # broken columns around the ruins
    for x, y, h, broken in ((146, 114, 12, True), (160, 104, 15, False), (229, 111, 12, True),
                            (236, 140, 15, False), (283, 128, 13, True), (219, 182, 14, False),
                            (275, 186, 11, True), (200, 92, 12, False)):
        if inside(RUINS_MASK, x, y) and not inside(VAULT_MASK, x, y) and not in_label_box(x, y, 2):
            draw_pillar(d, x, y, h, broken=broken)

    # Guild crossroads: worn paving disc + tents + signpost (the guild-gauntlet pin)
    gx, gy = native_pin("guild-gauntlet")
    for rx, ry, col in ((22, 15, (128, 111, 83)), (19, 13, (156, 138, 105)), (15, 10, (169, 151, 116))):
        d.ellipse([gx - rx, gy - ry + 3, gx + rx, gy + ry + 3], fill=col)
    for _ in range(10):
        px(d, gx + r.randint(-15, 12), gy + r.randint(-8, 10), (128, 111, 83), 2, 1)
    # striped guild tent to the left
    tx, ty = gx - 22, gy - 3
    d.polygon([(tx - 10, ty + 8), (tx, ty - 6), (tx + 10, ty + 8)], fill=(206, 184, 143))
    d.polygon([(tx - 10, ty + 8), (tx, ty - 6), (tx - 3, ty + 8)], fill=BANNER)
    d.polygon([(tx + 1, ty + 8), (tx, ty - 6), (tx + 4, ty + 8)], fill=(240, 226, 194))
    d.polygon([(tx + 5, ty + 8), (tx, ty - 6), (tx + 10, ty + 8)], fill=BANNER)
    px(d, tx - 1, ty + 3, (44, 31, 20), 3, 5)
    px(d, tx, ty - 9, GOLD, 1, 4)
    px(d, tx + 1, ty - 10, BANNER_HI, 3, 2)
    # supply crates and a small campfire on the right/front
    px(d, gx + 17, gy - 10, (124, 87, 48), 6, 5)
    px(d, gx + 17, gy - 10, (170, 126, 73), 6, 1)
    px(d, gx + 18, gy - 8, (71, 48, 25), 1, 3)
    px(d, gx + 25, gy - 4, (116, 82, 45), 5, 4)
    px(d, gx + 25, gy - 4, (158, 117, 66), 5, 1)
    # signpost with two little boards
    sx, sy = gx + 28, gy + 2
    px(d, sx, sy - 14, TRUNK, 2, 15)
    px(d, sx - 6, sy - 12, GOLD, 9, 3)
    px(d, sx - 5, sy - 11, (98, 72, 38), 7, 1)
    px(d, sx - 2, sy - 7, GOLD, 9, 3)
    px(d, sx - 1, sy - 6, (98, 72, 38), 7, 1)
    px(d, sx - 6, sy - 12, BANNER, 2, 3)
    # torch/coin detail at the crossroads
    px(d, gx + 10, gy + 6, GOLD, 1, 4)
    px(d, gx + 9, gy + 5, GOLD_HI, 3, 2)

    # Colosseum at the Ruins Gauntlet pin.
    cx, cy = native_pin("gauntlet")
    d.ellipse([cx - 27, cy - 16, cx + 27, cy + 16], fill=RUINS_DARK)
    d.ellipse([cx - 25, cy - 14, cx + 25, cy + 14], fill=STONE)
    d.ellipse([cx - 22, cy - 11, cx + 22, cy + 11], fill=(124, 106, 77))
    d.ellipse([cx - 17, cy - 8, cx + 17, cy + 8], fill=(184, 160, 116))
    d.ellipse([cx - 11, cy - 5, cx + 11, cy + 5], fill=(205, 180, 130))
    # dark arena openings in the ring, top and sides
    for ox, oy, w, h in ((-20, -6, 4, 6), (-8, -12, 5, 4), (7, -12, 5, 4), (18, -5, 4, 6), (-19, 6, 4, 5), (17, 6, 4, 5)):
        px(d, cx + ox, cy + oy, (44, 35, 25), w, h)
    # broken pillars and red banners on the rim
    for ox, oy, h in ((-29, -1, 10), (24, -6, 11), (-8, -17, 8), (10, -18, 9)):
        draw_pillar(d, cx + ox, cy + oy + 8, h, broken=True, moss=False)
    for ox, oy in ((-31, -8), (28, -12)):
        px(d, cx + ox, cy + oy, TRUNK_DARK, 2, 10)
        px(d, cx + ox - 4, cy + oy, BANNER, 10, 6)
        px(d, cx + ox - 2, cy + oy + 1, BANNER_HI, 5, 2)
        px(d, cx + ox - 1, cy + oy + 3, GOLD, 3, 2)
    # glowing relic / cracks in the arena floor
    px(d, cx - 6, cy + 1, (153, 127, 73), 12, 1)
    px(d, cx, cy - 2, GOLD_HI, 2, 5)

    # Broken aqueduct / bridge toward the vault.
    vx, vy = native_pin("vault")
    d.polygon([(vx + 8, vy + 6), (vx + 26, vy + 4), (vx + 42, vy + 12), (vx + 50, vy + 16), (vx + 42, vy + 20), (vx + 24, vy + 12), (vx + 8, vy + 14)], fill=(20, 16, 12))
    d.polygon([(vx + 9, vy + 6), (vx + 26, vy + 4), (vx + 42, vy + 11), (vx + 42, vy + 15), (vx + 24, vy + 9), (vx + 9, vy + 11)], fill=STONE)
    d.line([(vx + 10, vy + 6), (vx + 26, vy + 4), (vx + 42, vy + 11)], fill=STONE_HI, width=1)
    for bx, by in ((vx + 15, vy + 11), (vx + 27, vy + 8), (vx + 39, vy + 14)):
        draw_pillar(d, bx, by + 9, 9, broken=True, moss=False)
    for ox, oy in ((vx + 12, vy + 12), (vx + 20, vy + 9), (vx + 32, vy + 10), (vx + 45, vy + 17)):
        px(d, ox, oy, FISSURE, 3, 1)
        px(d, ox + 1, oy + 1, FISSURE_HI, 2, 1)
    # gate posts at the vault side of the bridge
    px(d, vx + 46, vy + 4, STONE_DARK, 4, 12)
    px(d, vx + 46, vy + 4, STONE, 4, 1)
    px(d, vx + 47, vy + 2, GOLD, 2, 3)
    px(d, vx + 48, vy + 3, CRYSTAL_HI, 1, 1)


def draw_vault_art(canvas, d):
    r = random.Random(5521)
    # crystalline ground and corruption cracks
    for _ in range(28):
        x, y = r.randint(285, 398), r.randint(22, 204)
        if not inside(VAULT_MASK, x, y):
            continue
        if excluded(x, y, 2) or in_label_box(x, y, 3):
            continue
        if r.random() < 0.5:
            px(d, x, y, CRYSTAL, r.randint(2, 4), 1)
        else:
            px(d, x, y, FISSURE, r.randint(2, 6), 1)
            px(d, x + 2, y + 1, (57, 39, 102), r.randint(2, 4), 1)
    # jagged obsidian rocks and crystal clusters
    for x, y, s in ((304, 109, 5), (318, 132, 6), (327, 104, 4), (374, 146, 6), (389, 86, 5),
                    (335, 170, 5), (314, 184, 4), (368, 62, 5), (393, 140, 5), (332, 52, 4),
                    (388, 182, 5), (300, 138, 4), (360, 190, 4)):
        if inside(VAULT_MASK, x, y) and not in_label_box(x, y, 2):
            draw_rock(d, x, y, s, ROCK if x < 320 else VAULT_ROCK)
    for x, y, h in ((306, 122, 10), (317, 114, 8), (323, 143, 11), (371, 154, 9), (384, 171, 10),
                    (398, 112, 9), (342, 68, 8), (362, 78, 9), (329, 176, 8), (318, 60, 8)):
        if inside(VAULT_MASK, x, y) and not in_label_box(x, y, 2):
            draw_crystal(d, x, y, h, hue=1 if x > 350 else 0)
    # dead, twisted trees near the border
    for x, y, h in ((291, 104, 10), (300, 74, 9), (325, 90, 8)):
        if not inside(VAULT_MASK, x, y):
            continue
        px(d, x, y - h, (42, 30, 42), 2, h)
        px(d, x - 4, y - h + 2, (42, 30, 42), 4, 1)
        px(d, x + 2, y - h + 4, (33, 24, 34), 4, 1)
        px(d, x - 3, y - h, (74, 54, 86), 2, 1)

    # The Long Descent: vault citadel + gate.
    cx, cy = native_pin("descent")
    # plateau
    d.ellipse([cx - 40, cy - 6, cx + 40, cy + 26], fill=VAULT_DARK)
    d.ellipse([cx - 36, cy - 10, cx + 36, cy + 20], fill=VAULT_MID)
    # outer walls and towers
    px(d, cx - 25, cy - 22, (46, 35, 68), 50, 28)
    px(d, cx - 25, cy - 22, VAULT_ROCK_LIGHT, 50, 2)
    for bx in range(cx - 24, cx + 25, 6):
        px(d, bx, cy - 25, (46, 35, 68), 3, 3)
    for side in (-1, 1):
        tx = cx + side * 28
        px(d, tx - 5, cy - 34, (56, 42, 83), 11, 40)
        px(d, tx - 5, cy - 34, VAULT_ROCK_LIGHT, 11, 2)
        px(d, tx - 5, cy - 34, VAULT_ROCK_LIGHT, 1, 40)
        for bx in range(tx - 5, tx + 6, 4):
            px(d, bx, cy - 37, (56, 42, 83), 2, 3)
        # conical roof
        d.polygon([(tx - 6, cy - 34), (tx, cy - 46), (tx + 6, cy - 34)], fill=(37, 28, 55))
        d.polygon([(tx - 6, cy - 34), (tx, cy - 46), (tx - 2, cy - 34)], fill=(80, 61, 112))
        px(d, tx, cy - 48, CRYSTAL_HI, 1, 3)
        px(d, tx - 1, cy - 47, CRYSTAL, 3, 1)
        # window glow
        px(d, tx - 1, cy - 24, GOLD, 2, 3)
        px(d, tx, cy - 23, GOLD_HI, 1, 1)
    # central keep and gate
    px(d, cx - 13, cy - 34, (66, 51, 96), 26, 38)
    px(d, cx - 13, cy - 34, VAULT_ROCK_LIGHT, 26, 2)
    for bx in range(cx - 13, cx + 14, 5):
        px(d, bx, cy - 37, (66, 51, 96), 3, 3)
    d.polygon([(cx - 15, cy - 34), (cx, cy - 48), (cx + 15, cy - 34)], fill=(46, 35, 68))
    d.polygon([(cx - 15, cy - 34), (cx, cy - 48), (cx - 3, cy - 34)], fill=(92, 71, 127))
    px(d, cx, cy - 52, GOLD_HI, 1, 4)
    px(d, cx - 1, cy - 51, GOLD, 3, 2)
    # gold-trimmed arch gate (above the pin)
    d.rectangle([cx - 10, cy - 20, cx + 10, cy + 6], fill=(23, 17, 36))
    d.ellipse([cx - 10, cy - 27, cx + 10, cy - 9], fill=(23, 17, 36))
    d.arc([cx - 12, cy - 29, cx + 12, cy - 7], 180, 360, fill=GOLD, width=3)
    px(d, cx - 13, cy - 20, GOLD, 3, 26)
    px(d, cx + 10, cy - 20, GOLD, 3, 26)
    px(d, cx - 13, cy - 20, GOLD_HI, 1, 26)
    px(d, cx + 12, cy - 20, (150, 112, 55), 1, 26)
    # glowing inner door
    px(d, cx - 5, cy - 14, (88, 61, 143), 10, 20)
    px(d, cx - 3, cy - 12, (140, 103, 215), 6, 18)
    px(d, cx - 1, cy - 10, (215, 184, 255), 2, 16)
    px(d, cx, cy - 13, GOLD_HI, 1, 4)
    # gold medallion over the gate
    px(d, cx - 3, cy - 29, GOLD, 7, 2)
    px(d, cx - 2, cy - 28, GOLD_HI, 5, 1)
    px(d, cx - 2, cy - 32, GOLD, 5, 4)
    px(d, cx, cy - 31, GOLD_HI, 1, 2)
    # stairs descending to the pin and the front plateau
    for i, wdt in enumerate((22, 20, 18, 16, 14)):
        px(d, cx - wdt // 2, cy + 6 + i * 2, (49, 38, 70) if i % 2 else (61, 47, 86), wdt, 2)
        px(d, cx - wdt // 2, cy + 6 + i * 2, (90, 70, 122), wdt, 1)
    # purple braziers at the stairs
    for ox in (-17, 17):
        px(d, cx + ox, cy + 1, (38, 28, 55), 4, 6)
        px(d, cx + ox, cy - 1, CRYSTAL_HI, 4, 2)
        px(d, cx + ox + 1, cy - 2, CRYSTAL_GLOW, 2, 1)
    # forecourt runes and chains of gold studs
    for ox in (-22, -12, 12, 22):
        px(d, cx + ox, cy + 18, GOLD, 2, 1)
        px(d, cx + ox, cy + 21, (94, 72, 137), 2, 1)
    px(d, cx - 6, cy + 23, (30, 23, 47), 12, 2)

    # Vault Breaker bridge side: corruption tendrils leak toward the ruins.
    vx, vy = native_pin("vault")
    for ox, oy, w in ((22, 18, 12), (34, 22, 8), (16, 24, 10), (44, 26, 6)):
        px(d, vx + ox, vy + oy, FISSURE, w, 1)
        px(d, vx + ox + 2, vy + oy + 1, (61, 42, 107), max(2, w - 4), 1)


def draw_roads(d):
    for road in ROADS:
        pts = [(round(x), round(y)) for x, y in road]
        d.line(pts, fill=(23, 17, 10), width=5, joint="curve")
        d.line(pts, fill=(66, 49, 26), width=3, joint="curve")
    # dashed golden trail over the paths
    for road in ROADS:
        dist = 0.0
        prev = road[0]
        for pt in road[1:]:
            seg = math.hypot(pt[0] - prev[0], pt[1] - prev[1])
            if seg <= 0:
                continue
            steps = max(1, int(seg))
            for i in range(steps):
                t = i / steps
                x = prev[0] + (pt[0] - prev[0]) * t
                y = prev[1] + (pt[1] - prev[1]) * t
                if dist % 10 < 5:
                    px(d, round(x), round(y), (239, 207, 140), 2, 2)
                    px(d, round(x), round(y), GOLD_HI, 1, 1)
                dist += seg / steps
            prev = pt
    # little start/end pebbles near the pins
    for road in ROADS:
        for x, y in (road[3], road[-4]):
            px(d, round(x) - 1, round(y) + 3, (112, 88, 52), 3, 1)


def draw_landmarks(d):
    # Mosslight Sweep glade lodge
    gx, gy = native_pin("sweep")
    lx, ly = gx - 21, gy - 1
    d.rectangle([lx - 8, ly - 8, lx + 8, ly + 5], fill=(100, 72, 42))
    d.rectangle([lx - 8, ly - 8, lx + 8, ly + 5], outline=(56, 37, 21))
    d.polygon([(lx - 11, ly - 8), (lx, ly - 17), (lx + 11, ly - 8)], fill=(143, 55, 46))
    d.polygon([(lx - 11, ly - 8), (lx, ly - 17), (lx - 3, ly - 8)], fill=(191, 82, 64))
    d.rectangle([lx + 4, ly - 23, lx + 7, ly - 17], fill=(82, 74, 62))
    px(d, lx + 5, ly - 24, (188, 185, 170), 3, 2)
    px(d, lx + 1, ly - 4, (250, 207, 117), 4, 4)
    px(d, lx + 1, ly - 4, GOLD_HI, 4, 1)
    px(d, lx + 3, ly - 4, (57, 38, 22), 1, 4)
    px(d, lx - 5, ly - 3, (63, 43, 27), 3, 6)
    px(d, lx - 4, ly - 2, (41, 27, 16), 1, 4)
    # lantern / fence posts
    px(d, gx - 33, gy - 2, TRUNK_DARK, 2, 9)
    px(d, gx - 34, gy - 4, GOLD, 4, 3)
    px(d, gx - 33, gy - 3, GOLD_HI, 2, 1)
    px(d, gx + 19, gy + 10, TRUNK_DARK, 2, 7)
    px(d, gx + 18, gy + 8, GOLD, 4, 3)
    # a little signpost at the glade
    px(d, gx + 27, gy + 2, TRUNK, 2, 9)
    px(d, gx + 22, gy + 2, GOLD, 10, 3)
    px(d, gx + 23, gy + 3, (89, 63, 32), 7, 1)

    # Stone circle at The Cursed Relics Job
    cx, cy = native_pin("relics")
    d.ellipse([cx - 20, cy - 12, cx + 20, cy + 12], fill=(33, 64, 44))
    d.ellipse([cx - 14, cy - 8, cx + 14, cy + 8], fill=(69, 59, 79))
    d.ellipse([cx - 10, cy - 6, cx + 10, cy + 6], fill=(40, 31, 55))
    for ox, oy in ((0, 0), (-6, -2), (6, -1), (0, 5)):
        px(d, cx + ox, cy + oy, CRYSTAL_HI, 2, 2)
        px(d, cx + ox, cy + oy, CRYSTAL_GLOW, 1, 1)
    for a, h, brk in ((-150, 13, False), (-92, 14, False), (-28, 12, True), (25, 13, True), (90, 14, False), (152, 12, True)):
        rad = math.radians(a)
        sx, sy = cx + round(math.cos(rad) * 21), cy + round(math.sin(rad) * 12) + 5
        draw_pillar(d, sx, sy, h, broken=brk, moss=True)
        px(d, sx, sy - h + 1, CRYSTAL, 2, 2)
        px(d, sx, sy - h + 1, CRYSTAL_HI, 1, 1)
    # glowing runes around the circle
    for ox, oy in ((-16, -7), (15, 8), (-12, 9), (12, -8)):
        px(d, cx + ox, cy + oy, FISSURE_HI, 2, 1)

    # Guild camp marker at guild-gauntlet is drawn with the ruins crossroads;
    # add a small banner pole right at the pin for extra readability.


# ---------------------------------------------------------------------------
# Sea details, compass, ship, frame
# ---------------------------------------------------------------------------


def draw_sea_details(canvas, d):
    r = random.Random(31)
    # sea specks and waves only (the base bands are painted before the land is
    # composited so they never wash over the regions)
    for _ in range(210):
        x, y = r.randint(0, W - 1), r.randint(0, H - 1)
        if not inside(LAND_MASK, x, y):
            px(d, x, y, r.choice((SEA_DARK, SEA_MID, SEA_LIGHT)), r.choice((1, 2, 2, 3)), 1)
    # waves only in the sea
    for _ in range(130):
        x, y = r.randint(4, W - 10), r.randint(4, H - 6)
        if inside(LAND_MASK, x, y):
            continue
        draw_wave(d, x, y, big=r.random() < 0.18)
    # foam flecks just off the coast
    near = LAND_MASK.filter(ImageFilter.MaxFilter(7))
    for _ in range(280):
        x, y = r.randint(2, W - 3), r.randint(2, H - 3)
        if inside(LAND_MASK, x, y) or not inside(near, x, y):
            continue
        if r.random() < 0.55:
            px(d, x, y, FOAM if r.random() < 0.45 else (102, 172, 173), r.choice((1, 2)), 1)

    # little ship in the bottom-left sea
    sx, sy = 33, 198
    # wake
    px(d, sx - 13, sy + 4, WAVE, 9, 1)
    px(d, sx + 9, sy + 4, WAVE, 10, 1)
    px(d, sx - 18, sy + 6, WAVE_HI, 6, 1)
    # hull
    d.polygon([(sx - 12, sy), (sx + 11, sy), (sx + 8, sy + 4), (sx - 8, sy + 4)], fill=(91, 59, 35))
    d.polygon([(sx - 12, sy), (sx + 11, sy), (sx + 9, sy + 1), (sx - 10, sy + 1)], fill=GOLD)
    px(d, sx - 9, sy + 3, (135, 88, 47), 17, 1)
    px(d, sx - 9, sy + 4, (52, 33, 20), 17, 1)
    # mast and sails
    px(d, sx - 1, sy - 16, TRUNK_DARK, 2, 17)
    d.polygon([(sx + 1, sy - 15), (sx + 12, sy - 10), (sx + 1, sy - 4)], fill=(236, 222, 192))
    d.polygon([(sx + 1, sy - 14), (sx + 8, sy - 11), (sx + 1, sy - 7)], fill=(251, 240, 211))
    d.polygon([(sx - 2, sy - 13), (sx - 9, sy - 9), (sx - 2, sy - 5)], fill=(224, 206, 173))
    px(d, sx + 5, sy - 11, BANNER, 3, 2)
    px(d, sx - 2, sy - 21, BANNER, 5, 3)
    px(d, sx, sy - 20, GOLD_HI, 1, 1)
    # tiny foam at the bow/stern
    px(d, sx - 14, sy + 3, FOAM, 2, 1)
    px(d, sx + 11, sy + 3, FOAM, 2, 1)

    # compass rose in the bottom-right sea
    cx, cy, rad = 386, 191, 17
    d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(8, 25, 32), outline=GOLD, width=2)
    d.ellipse([cx - rad + 4, cy - rad + 4, cx + rad - 4, cy + rad - 4], outline=(105, 82, 45), width=1)
    # 8-point star: diagonals first, then cardinals
    for dx, dy, ln, col in ((1, 1, 9, (112, 100, 82)), (-1, 1, 9, (112, 100, 82)), (1, -1, 9, (112, 100, 82)), (-1, -1, 9, (112, 100, 82))):
        d.line([(cx, cy), (cx + dx * ln, cy + dy * ln)], fill=col, width=1)
    for dx, dy, ln, col in ((0, -1, 14, CREAM), (0, 1, 11, (183, 166, 132)), (-1, 0, 11, (183, 166, 132)), (1, 0, 11, (183, 166, 132))):
        px0, py0 = cx + dx * ln, cy + dy * ln
        if dx == 0:
            d.polygon([(cx, cy), (cx - 3, cy), (px0, py0)], fill=col)
            d.polygon([(cx, cy), (cx + 3, cy), (px0, py0)], fill=(255, 224, 154) if dy < 0 else col)
        else:
            d.polygon([(cx, cy), (cx, cy - 3), (px0, py0)], fill=col)
            d.polygon([(cx, cy), (cx, cy + 3), (px0, py0)], fill=col)
    px(d, cx - 2, cy - 2, GOLD, 5, 5)
    px(d, cx - 1, cy - 1, GOLD_HI, 3, 3)
    text_pixel(d, (cx - 3, 4 + cy - rad - 13), "N", 9, fill=GOLD_HI, shadow=INK, outline=True)


def draw_frame(canvas, d):
    # dark outer frame with a thin gold inner line and corner studs
    d.rectangle([0, 0, W - 1, H - 1], outline=(7, 16, 13), width=3)
    d.rectangle([3, 3, W - 4, H - 4], outline=(109, 84, 44), width=1)
    d.rectangle([4, 4, W - 5, H - 5], outline=(28, 43, 32), width=1)
    for x, y in ((4, 4), (W - 12, 4), (4, H - 12), (W - 12, H - 12)):
        px(d, x, y, GOLD, 8, 8)
        px(d, x + 2, y + 2, (110, 85, 45), 4, 4)
        px(d, x + 3, y + 3, GOLD_HI, 2, 2)
    # corner diamonds
    for x, y in ((2, 2), (W - 4, 2), (2, H - 4), (W - 4, H - 4)):
        px(d, x, y, GOLD_HI, 2, 2)


def draw_labels(d):
    labels = [
        ("FOREST", (34, 34)),
        ("OASIS", (150, 14)),
        ("RUINS", (171, 179)),
        ("VAULT", (298, 16)),
    ]
    font = ImageFont.truetype(str(FONT), 10)
    for name, (x, y) in labels:
        text_pixel(d, (x, y), name, 10, fill=CREAM, shadow=INK, outline=True)
        w = font.getbbox(name)[2] - font.getbbox(name)[0]
        # cartographic underline with little diamond ends
        uy = y + 12
        px(d, x, uy, (112, 86, 45), w, 2)
        px(d, x + 1, uy, GOLD, w - 2, 1)
        px(d, x - 2, uy, GOLD_HI, 2, 2)
        px(d, x + w, uy, GOLD_HI, 2, 2)


def draw_mountains(d):
    # north forest/oasis ridge
    for x, y, w, h in ((96, 29, 24, 18), (111, 26, 28, 21), (126, 30, 22, 16), (138, 26, 20, 15)):
        draw_mountain(d, x, y, w, h, "north")
    # top-right vault rim
    for x, y, w, h in ((348, 38, 28, 22), (364, 33, 32, 25), (380, 39, 24, 18), (394, 32, 22, 16)):
        draw_mountain(d, x, y, w, h, "vault")
    # southern cliffs near the coast
    for x, y, w, h in ((100, 200, 24, 15), (117, 202, 28, 17), (134, 199, 22, 14),
                       (296, 204, 26, 16), (314, 205, 28, 18), (332, 202, 22, 14)):
        draw_mountain(d, x, y, w, h, "north")
    # a few rocks at the feet of the peaks
    for x, y, s in ((90, 34, 4), (146, 34, 4), (342, 41, 4), (401, 40, 4), (96, 203, 3), (300, 207, 3)):
        draw_rock(d, x, y, s, ROCK)


def build():
    # Start with sea and land.
    sea = texture_layer(SEA, (SEA, SEA_MID, SEA_DARK, (14, 44, 55)), 117, blobs=40, specks=260)
    sd = ImageDraw.Draw(sea)
    for y in range(0, H, 7):
        col = SEA_MID if (y // 7) % 3 == 0 else SEA_DARK
        px(sd, 0, y, col, W, 3)
    canvas = sea.copy()
    land = texture_layer(FOREST, ((29, 63, 45), (28, 61, 43), (30, 65, 46), (27, 59, 42)), 101, blobs=50, specks=820)
    oasis_layer = texture_layer(OASIS, ((218, 184, 115), (214, 180, 110), (220, 187, 118), (215, 181, 111)), 102, blobs=45, specks=560)
    ruins_layer = texture_layer(RUINS, ((105, 88, 62), (102, 85, 60), (107, 89, 63), (104, 86, 61)), 103, blobs=50, specks=700)
    vault_layer = texture_layer(VAULT, ((42, 32, 64), (39, 30, 60), (44, 34, 66), (40, 31, 61)), 104, blobs=45, specks=580)
    land.paste(oasis_layer, (0, 0), OASIS_MASK)
    land.paste(ruins_layer, (0, 0), RUINS_MASK)
    land.paste(vault_layer, (0, 0), VAULT_MASK)
    # a few sandy / mossy transition patches to soften the region joins
    tr = random.Random(77)
    trd = ImageDraw.Draw(land)
    for _ in range(36):
        x, y = tr.randint(130, 300), tr.randint(70, 190)
        if inside(LAND_MASK, x, y) and (inside(RUINS_MASK, x, y) or inside(OASIS_MASK, x, y)):
            edge = inside(FOREST_ONLY, x + 8, y) or inside(FOREST_ONLY, x - 8, y) or inside(VAULT_MASK, x + 12, y) or inside(VAULT_MASK, x - 12, y)
            if edge:
                col = tr.choice((RUINS_LIGHT, RUINS_MID, OASIS_DARK, (91, 77, 54)))
                trd.ellipse([x - 6, y - 2, x + 6, y + 3], fill=col)
    # corruption creep around the vault border
    for _ in range(18):
        x, y = tr.randint(270, 315), tr.randint(70, 180)
        if inside(LAND_MASK, x, y) and not inside(VAULT_MASK, x, y):
            px(trd, x, y, FISSURE, tr.randint(2, 4), 1)
            px(trd, x + 1, y + 1, CRYSTAL, 2, 1)

    canvas.paste(land, (0, 0), LAND_MASK)
    d = ImageDraw.Draw(canvas)

    # sea texture/waves/foam first (land covers anything inside)
    draw_sea_details(canvas, d)

    # terrain art
    draw_mountains(d)
    draw_forest_art(canvas, d)
    draw_oasis_art(canvas, d)
    draw_ruins_art(canvas, d)
    draw_vault_art(canvas, d)

    # coastline strokes over edge details
    closed = [(round(x), round(y)) for x, y in LAND]
    closed.append(closed[0])
    d.line(closed, fill=COAST_DARK, width=7, joint="curve")
    d.line(closed, fill=COAST, width=4, joint="curve")
    d.line(closed, fill=COAST_LIGHT, width=1, joint="curve")

    # roads and landmark structures
    draw_roads(d)
    draw_landmarks(d)

    # labels and frame on top
    draw_labels(d)
    draw_frame(canvas, d)

    # Upscale 2x nearest for the final map + 2x preview.
    final = canvas.resize((W * SCALE, H * SCALE), Image.NEAREST)
    final.save(OUT, optimize=True)
    preview = final.resize((W * SCALE * 2, H * SCALE * 2), Image.NEAREST)
    preview.save(PREVIEW, optimize=True)

    # sanity checks: pins must sit inside the land and inside the frame
    problems = []
    for name, (px_, py_) in PINS.items():
        x, y = native_pin(name)
        if not inside(LAND_MASK, x, y):
            problems.append(f"pin {name} at {x},{y} is not on land")
    if problems:
        raise SystemExit("guild map checks failed: " + "; ".join(problems))
    print(f"guild map: {OUT} ({OUT.stat().st_size} bytes, {final.size[0]}x{final.size[1]})")
    print(f"preview:   {PREVIEW} ({PREVIEW.stat().st_size} bytes, {preview.size[0]}x{preview.size[1]})")
    print("pins (native x,y):", ", ".join(f"{k}={native_pin(k)}" for k in PINS))


if __name__ == "__main__":
    build()
