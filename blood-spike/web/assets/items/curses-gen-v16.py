#!/usr/bin/env python3
"""Paw & Bone — v0.16.0 curse icons.

Original 24x24 pixel art for the four new v0.16.0 curses:
  dullclaws.png       — Dull Claws        (blunt, chipped claws on a studded cuff)
  shortfuse.png       — Short Fuse        (stubby lit time-bomb with a short fuse)
  motheatenpurse.png  — Moth-eaten Purse  (tattered coin purse, moth holes + tiny moth)
  butterfingers.png   — Butterfingers     (buttered paw with a coin slipping away)

Also composes an eight-curse preview sheet (curses-v16-preview.png) with the
existing panflute.png / mirror.png / leadboots.png / loosetrigger.png icons.

Pillow only; deterministic (no randomness, no timestamps). Run from this folder:
    python3 web/assets/items/curses-gen-v16.py
"""
from PIL import Image, ImageDraw, ImageFont
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
N = 24

# Shared palette. Same dark plum outline (20, 27, 27) as the v0.14 curse icons
# and the rest of the item art; every icon keeps its own accent family.
PAL = {
    # outline + deep iron (short fuse bomb, moth holes)
    'K': (20, 27, 27, 255), 'k': (34, 38, 50, 255),
    # steel claws + bomb iron
    'H': (236, 240, 244, 255), 'a': (178, 190, 202, 255), 'A': (118, 132, 148, 255), 'D': (70, 82, 96, 255),
    # worn / dulled steel tips
    'M': (240, 234, 216, 255), 'u': (206, 199, 178, 255), 't': (168, 161, 144, 255),
    # leather
    'B': (122, 80, 46, 255), 'b': (170, 114, 62, 255), 'N': (78, 50, 34, 255),
    # gold, fuse fire, spark
    'Y': (247, 210, 88, 255), 'y': (255, 232, 158, 255), 'o': (176, 124, 44, 255), 'E': (255, 248, 208, 255),
    'F': (255, 112, 52, 255), 'R': (209, 75, 52, 255), 'r': (150, 62, 48, 255), 'O': (255, 173, 93, 255),
    # purple (purse ruffle / patch / moth, and moth-hole accents)
    'P': (124, 84, 168, 255), 'p': (76, 50, 104, 255), 'v': (178, 144, 216, 255),
    # cream / bone / white
    'C': (250, 240, 214, 255), 'c': (212, 192, 152, 255), 'W': (255, 252, 240, 255), 'w': (255, 255, 255, 255),
    # paw pinks + butter
    'Q': (244, 160, 178, 255), 'q': (196, 104, 132, 255), 'z': (255, 206, 214, 255),
    'X': (255, 234, 128, 255), 'x': (226, 170, 58, 255), 'e': (255, 250, 210, 255),
}


# --------------------------------------------------------------------------
# tiny pixel helpers
# --------------------------------------------------------------------------
def blank():
    return [['.'] * N for _ in range(N)]


def put(g, x, y, ch):
    if 0 <= x < N and 0 <= y < N:
        g[int(y)][int(x)] = ch


def grid_from_spans(spans):
    """spans: [(y, x0, 'chars...'), ...] painted left-to-right."""
    g = blank()
    for y, x0, s in spans:
        assert 0 <= x0 and x0 + len(s) <= N, (y, x0, s)
        for i, ch in enumerate(s):
            if ch != '.':
                g[y][x0 + i] = ch
    return g


def outline(g):
    """1px dark outline around every opaque pixel (4-neighbourhood), like v0.14."""
    add = []
    for y in range(N):
        for x in range(N):
            if g[y][x] == '.':
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < N and 0 <= ny < N and g[ny][nx] != '.':
                        add.append((x, y))
                        break
    for x, y in add:
        put(g, x, y, 'K')


def save_icon(g, name):
    im = Image.new('RGBA', (N, N), (0, 0, 0, 0))
    for y in range(N):
        for x in range(N):
            if g[y][x] != '.':
                im.putpixel((x, y), PAL[g[y][x]])
    path = os.path.join(HERE, name)
    im.save(path)
    print('wrote', name, im.size, im.mode)


# --------------------------------------------------------------------------
# 1. Dull Claws — three blunt, chipped steel claws on a leather cuff.
#    Palette: worn steel + warm cream/bone tips + brown leather + dull gold clasp.
# --------------------------------------------------------------------------
DULLCLAW_SPANS = [
    # left claw: tip leans out, base tucks into the cuff; a bite is chipped off the outer edge
    (4, 1, 'Mut'), (5, 1, 'MuaD'), (6, 1, 'HaAD'), (7, 1, 'HaAD'),
    (8, 2, 'HaAD'), (9, 2, 'HaAD'), (10, 2, 'HaAAD'), (11, 2, 'HaAAD'),
    (12, 3, 'HaAAD'), (13, 3, 'HaAAD'), (14, 3, 'HaAAD'), (15, 3, 'HaAAD'),
    # centre claw: flat worn tip, right edge chipped at y5-6, small crack below the chip
    (2, 10, 'Mut'), (3, 9, 'MuaD'), (4, 9, 'HaAD'), (5, 9, 'HaA'), (6, 9, 'HaA'),
    (7, 9, 'HaAD'), (8, 9, 'HaAAD'), (9, 9, 'HaAAD'), (10, 9, 'HaAAD'),
    (11, 9, 'HaAAD'), (12, 9, 'HaAAD'), (13, 9, 'HaAAD'), (14, 9, 'HaAAD'), (15, 9, 'HaAAD'),
    # right claw: mirror of the left, tip leans out, outer edge bitten at y11
    (4, 19, 'Mut'), (5, 18, 'MuaD'), (6, 18, 'HaAD'), (7, 18, 'HaAD'),
    (8, 17, 'HaAD'), (9, 17, 'HaAD'), (10, 16, 'HaAAD'), (11, 16, 'HaAA'),
    (12, 15, 'HaAAD'), (13, 15, 'HaAAD'), (14, 15, 'HaAAD'), (15, 15, 'HaAAD'),
    # rounded leather cuff with stitches and a dull gold clasp
    (16, 5, 'bBBBBBBBBBBBBN'),
    (17, 4, 'bBBBBBBBBBBBBBBN'),
    (18, 4, 'bBBBBBYYYYBBBBBN'),
    (19, 4, 'bBBBBBYooYBBBBBN'),
    (20, 5, 'bBBBBBBBBBBBBN'),
    (21, 6, 'NNNNNNNNNNNN'),
]


def dullclaws():
    return grid_from_spans(DULLCLAW_SPANS)


# --------------------------------------------------------------------------
# 2. Short Fuse — dark iron time-bomb: gold cap, short red-orange fuse, bright
#    spark, and a cream clock face with a red hour hand.
#    Palette: dark navy iron + gold + fuse red/orange + cream clock + yellow spark.
# --------------------------------------------------------------------------
def shortfuse():
    g = blank()
    cx, cy = 11.5, 14.5
    # round iron body, lit from the upper left
    for y in range(N):
        for x in range(N):
            d = math.hypot(x - cx, y - cy)
            if d <= 7.6:
                ch = 'D'
                if x + y <= 23:
                    ch = 'A'
                if x + y <= 20:
                    ch = 'a'
                if x + y >= 35:
                    ch = 'k'
                if d > 6.9 and x + y >= 30:
                    ch = 'k'
                put(g, x, y, ch)
    # specular glints on the iron
    for x, y, ch in [(7, 10, 'H'), (8, 10, 'a'), (7, 11, 'H'), (6, 12, 'a')]:
        put(g, x, y, ch)
    # brass cap / fuse collar
    for x, y, ch in [(10, 4, 'y'), (11, 4, 'Y'), (12, 4, 'Y'), (13, 4, 'o'),
                     (9, 5, 'y'), (10, 5, 'y'), (11, 5, 'Y'), (12, 5, 'Y'), (13, 5, 'o'), (14, 5, 'o'),
                     (9, 6, 'o'), (10, 6, 'Y'), (11, 6, 'Y'), (12, 6, 'Y'), (13, 6, 'Y'), (14, 6, 'o')]:
        put(g, x, y, ch)
    # short stubby fuse, curling right
    for x, y, ch in [(11, 3, 'r'), (12, 3, 'R'), (13, 3, 'F'), (14, 3, 'F'),
                     (14, 2, 'R'), (15, 2, 'F'), (16, 2, 'O')]:
        put(g, x, y, ch)
    # bright spark at the fuse tip (white-hot core, gold rays)
    for x, y, ch in [(18, 1, 'E'),
                     (16, 2, 'O'), (17, 2, 'Y'), (18, 2, 'w'), (19, 2, 'Y'), (20, 2, 'O'),
                     (17, 3, 'E'), (18, 3, 'E'), (19, 3, 'E'),
                     (18, 4, 'O')]:
        put(g, x, y, ch)
    # clock: gold rim + cream face + a red hour hand (12:15-ish)
    for y in range(N):
        for x in range(N):
            d = math.hypot(x - cx, y - cy)
            if d <= 5.35:
                ch = 'Y'
                if x + y <= 22:
                    ch = 'y'
                if x + y >= 30:
                    ch = 'o'
                put(g, x, y, ch)
            if d <= 4.35:
                ch = 'C'
                if x + y >= 29:
                    ch = 'c'
                put(g, x, y, ch)
    # clock-face glint
    put(g, 9, 12, 'W')
    put(g, 9, 13, 'W')
    # hands: long minute hand up, short red hour hand right, dark 2x2 centre
    for x, y in [(11, 14), (12, 14), (11, 15), (12, 15), (11, 13), (11, 12), (11, 11)]:
        put(g, x, y, 'k')
    for x, y in [(13, 15), (14, 15)]:
        put(g, x, y, 'R')
    return g


# --------------------------------------------------------------------------
# 3. Moth-eaten Purse — purple-ruffled drawstring coin purse, peeking gold
#    coin, ragged cream-fringed moth holes, a stitched purple patch and a
#    tiny moth. Palette: brown leather, purple ruffle/patch, gold, cream.
# --------------------------------------------------------------------------
PURSE_BODY = [
    (8, 7, 15), (9, 7, 16), (10, 6, 17), (11, 5, 18), (12, 4, 18), (13, 4, 18),
    (14, 4, 18), (15, 4, 18), (16, 4, 17), (17, 4, 18), (18, 4, 18), (19, 4, 17),
    (20, 5, 16), (21, 6, 15),
]


def motheatenpurse():
    g = blank()
    # gold coin peeking out of the opening (drawn first; the ruffle overlaps its base)
    for x, y, ch in [(10, 2, 'y'), (11, 2, 'y'),
                     (9, 3, 'y'), (10, 3, 'Y'), (11, 3, 'Y'), (12, 3, 'o'),
                     (9, 4, 'y'), (10, 4, 'E'), (11, 4, 'y'), (12, 4, 'o'),
                     (9, 5, 'Y'), (10, 5, 'y'), (11, 5, 'Y'), (12, 5, 'o')]:
        put(g, x, y, ch)
    # brown leather body (lit upper left, shaded lower right); y16 right edge is nicked
    for y, x0, x1 in PURSE_BODY:
        for x in range(x0, x1 + 1):
            ch = 'B'
            if x >= x1 - 1 or y >= 19:
                ch = 'N'
            if x <= x0 + 1 and y <= 17:
                ch = 'b'
            put(g, x, y, ch)
    # leather shading touches
    for x, y, ch in [(6, 10, 'b'), (7, 10, 'b'), (8, 9, 'b'), (9, 9, 'b'), (10, 9, 'b'), (6, 11, 'b'), (5, 11, 'b'),
                     (5, 12, 'b'), (5, 13, 'b'), (5, 14, 'b'), (6, 12, 'b'),
                     (16, 10, 'N'), (17, 11, 'N'), (17, 12, 'N'), (17, 13, 'N'), (17, 14, 'N'), (17, 15, 'N'),
                     (17, 16, 'N'), (17, 17, 'N'), (16, 17, 'N'), (15, 18, 'N'), (14, 18, 'N'), (16, 18, 'N'),
                     (15, 19, 'N'), (16, 19, 'N'), (10, 20, 'N'), (11, 20, 'N'), (12, 20, 'N'), (13, 20, 'N'),
                     (14, 20, 'N'), (15, 20, 'N'), (9, 20, 'N'), (8, 20, 'N'), (7, 20, 'N'),
                     (5, 18, 'N'), (5, 15, 'N'), (5, 16, 'N'), (5, 17, 'N')]:
        put(g, x, y, ch)
    # purple ruffle top, with a dip so the coin sits in the opening
    for x, y, ch in [(6, 4, 'P'), (7, 4, 'v'), (8, 4, 'p'),
                     (13, 4, 'P'), (14, 4, 'v'), (15, 4, 'p'),
                     (5, 5, 'p'), (6, 5, 'P'), (7, 5, 'v'), (8, 5, 'P'),
                     (13, 5, 'P'), (14, 5, 'v'), (15, 5, 'P'), (16, 5, 'p'), (17, 5, 'P'),
                     (5, 6, 'p'), (6, 6, 'P'), (7, 6, 'v'), (8, 6, 'P'), (9, 6, 'p'), (10, 6, 'P'),
                     (11, 6, 'v'), (12, 6, 'P'), (13, 6, 'p'), (14, 6, 'P'), (15, 6, 'v'),
                     (16, 6, 'P'), (17, 6, 'p'),
                     (6, 7, 'p'), (7, 7, 'P'), (8, 7, 'p'), (9, 7, 'P'), (10, 7, 'v'), (11, 7, 'P'),
                     (12, 7, 'p'), (13, 7, 'P'), (14, 7, 'v'), (15, 7, 'P'), (16, 7, 'p')]:
        put(g, x, y, ch)
    # gold drawstring cord, knot and dangling tail
    for x, y, ch in [(6, 8, 'o'), (7, 8, 'y'), (8, 8, 'Y'), (9, 8, 'Y'), (10, 8, 'Y'), (11, 8, 'Y'), (12, 8, 'Y'),
                     (13, 8, 'y'), (14, 8, 'Y'), (15, 8, 'y'), (16, 8, 'E'),
                     (15, 9, 'o'), (16, 9, 'Y'), (17, 9, 'y'),
                     (17, 10, 'Y'), (18, 10, 'o'), (18, 11, 'y'), (18, 12, 'o'), (17, 12, 'o')]:
        put(g, x, y, ch)

    def hole(pixels, core, seed):
        """Dark moth hole with a ragged 1px cream/tan fringe."""
        rim = set()
        for (x, y) in pixels:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    p = (x + dx, y + dy)
                    if p not in pixels:
                        rim.add(p)
        for (x, y) in sorted(rim):
            if 0 <= x < N and 0 <= y < N and g[y][x] not in ('.',):
                h = (x * 7 + y * 13 + seed) % 11
                if h == 0:
                    continue  # leave a gap so the fringe reads as torn, not a frame
                put(g, x, y, 'C' if ((x + y) <= 24 and h <= 6) else 'c')
        for (x, y) in pixels:
            put(g, x, y, 'k')
        for (x, y), ch in core.items():
            put(g, x, y, ch)

    # big ragged hole on the right flank, with coins glimpsed inside
    big = {(14, 12), (15, 12),
           (12, 13), (13, 13), (14, 13), (15, 13), (16, 13),
           (11, 14), (12, 14), (13, 14), (14, 14), (15, 14), (16, 14),
           (12, 15), (13, 15), (14, 15), (15, 15), (16, 15),
           (13, 16), (14, 16), (15, 16)}
    hole(big, {(13, 16): 'o', (14, 16): 'Y', (15, 16): 'y', (15, 15): 'o'}, 3)
    # small hole on the upper-left flank
    small = {(6, 14), (7, 14), (6, 15)}
    hole(small, {}, 8)
    # purple stitched patch, lower left (cream stitch dots at the corners)
    for x, y, ch in [(6, 18, 'P'), (7, 18, 'v'), (8, 18, 'p'),
                     (6, 19, 'P'), (7, 19, 'P'), (8, 19, 'p'),
                     (6, 20, 'p'), (7, 20, 'P'), (8, 20, 'p')]:
        put(g, x, y, ch)
    for x, y, ch in [(6, 17, 'c'), (8, 17, 'c'), (6, 21, 'c'), (8, 21, 'c')]:
        put(g, x, y, ch)
    # tiny moth, upper right: cream wings with purple spots, dark body + antennae
    for x, y, ch in [(18, 1, 'N'), (20, 1, 'N'),
                     (17, 2, 'C'), (18, 2, 'v'), (19, 2, 'p'), (20, 2, 'v'), (21, 2, 'C'),
                     (17, 3, 'c'), (18, 3, 'w'), (19, 3, 'N'), (20, 3, 'w'), (21, 3, 'c'),
                     (18, 4, 'C'), (19, 4, 'p'), (20, 4, 'C'),
                     (19, 5, 'N')]:
        put(g, x, y, ch)
    return g


# --------------------------------------------------------------------------
# 4. Butterfingers — a cream paw with pink pads, a pat of butter melting over
#    the left toe, and a gold coin slipping away up-right with motion dashes.
#    Palette: pink/cream paw, lemon butter, gold coin + white glint.
# --------------------------------------------------------------------------
def butterfingers():
    g = blank()
    # cream fur silhouette: three toes (left, middle, right) + rounded palm
    rows = [
        (9, 7, 8),
        (10, 3, 4), (10, 6, 8), (10, 11, 12),
        (11, 2, 4), (11, 6, 8), (11, 10, 12),
        (12, 2, 4), (12, 6, 8), (12, 10, 12),
        (13, 2, 12), (14, 2, 12), (15, 2, 12), (16, 2, 12), (17, 2, 12),
        (18, 2, 12), (19, 2, 12), (20, 3, 11), (21, 4, 10),
    ]
    for y, x0, x1 in rows:
        for x in range(x0, x1 + 1):
            ch = 'C'
            if x == x1 or y >= 19:
                ch = 'c'
            if x == x0 and y <= 18:
                ch = 'W'
            put(g, x, y, ch)
    # fur shading touches
    for x, y, ch in [(2, 15, 'W'), (2, 16, 'W'), (3, 19, 'c'), (4, 19, 'c'), (11, 13, 'c'), (11, 14, 'c'),
                     (11, 15, 'c'), (11, 16, 'c'), (11, 17, 'c'), (11, 18, 'c'), (10, 19, 'c'), (9, 19, 'c'),
                     (8, 19, 'c'), (11, 11, 'c'), (11, 12, 'c'), (12, 11, 'c'), (12, 12, 'c')]:
        put(g, x, y, ch)
    # pink toe beans (2x2 each)
    for x, y, ch in [(3, 11, 'z'), (4, 11, 'Q'), (3, 12, 'Q'), (4, 12, 'q'),
                     (7, 10, 'z'), (8, 10, 'Q'), (7, 11, 'Q'), (8, 11, 'q'),
                     (11, 11, 'z'), (12, 11, 'Q'), (11, 12, 'Q'), (12, 12, 'q')]:
        put(g, x, y, ch)
    # big pink paw pad
    for x, y, ch in [(6, 15, 'z'), (7, 15, 'z'), (8, 15, 'Q'), (9, 15, 'Q'),
                     (5, 16, 'z'), (6, 16, 'Q'), (7, 16, 'z'), (8, 16, 'Q'), (9, 16, 'Q'), (10, 16, 'q'),
                     (5, 17, 'Q'), (6, 17, 'Q'), (7, 17, 'Q'), (8, 17, 'q'), (9, 17, 'q'), (10, 17, 'q'),
                     (6, 18, 'Q'), (7, 18, 'q'), (8, 18, 'q'), (9, 18, 'q')]:
        put(g, x, y, ch)
    # pat of butter melting over the left toe (drip runs down the toe gap)
    for x, y, ch in [(3, 7, 'e'), (4, 7, 'e'), (5, 7, 'X'),
                     (2, 8, 'e'), (3, 8, 'X'), (4, 8, 'X'), (5, 8, 'X'), (6, 8, 'x'),
                     (2, 9, 'X'), (3, 9, 'X'), (4, 9, 'X'), (5, 9, 'x'), (6, 9, 'x'),
                     (3, 10, 'x'), (4, 10, 'X'), (5, 10, 'x'),
                     (5, 11, 'x'), (5, 12, 'x')]:
        put(g, x, y, ch)
    # gold coin slipping to the upper right (7x7 disc)
    cx, cy, r = 18.0, 5.0, 3.3
    for y in range(N):
        for x in range(N):
            if math.hypot(x - cx, y - cy) <= r:
                ch = 'Y'
                if x + y >= 25:
                    ch = 'o'
                if x + y <= 20:
                    ch = 'y'
                put(g, x, y, ch)
    # coin specular + embossed sparkle
    for x, y, ch in [(16, 3, 'E'), (17, 3, 'y'), (16, 4, 'y'), (17, 4, 'E'), (18, 4, 'y'), (16, 5, 'y')]:
        put(g, x, y, ch)
    for x, y, ch in [(18, 4, 'o'), (17, 5, 'o'), (18, 5, 'y'), (19, 5, 'o'), (18, 6, 'o')]:
        put(g, x, y, ch)
    # two motion dashes trailing under the coin
    for x, y, ch in [(15, 10, 'W'), (16, 10, 'y'), (17, 11, 'W'), (18, 11, 'y')]:
        put(g, x, y, ch)
    return g


# --------------------------------------------------------------------------
# preview sheet
# --------------------------------------------------------------------------
def _font(size, bold=False):
    names = ['DejaVuSans-Bold.ttf', 'DejaVuSans.ttf'] if bold else ['DejaVuSans.ttf']
    for d in ('/usr/share/fonts/truetype/dejavu', '/usr/share/fonts/TTF', '/usr/share/fonts/noto'):
        for n in names:
            p = os.path.join(d, n)
            if os.path.exists(p):
                try:
                    return ImageFont.truetype(p, size)
                except Exception:
                    pass
    return ImageFont.load_default()


def build_preview():
    # (file, title, effect lines, tag, tag colour)
    new_tag = 'new in v0.16'
    old_tag = 'added in v0.14'
    orig_tag = 'original'
    gold = (247, 210, 88, 255)
    muted_gold = (190, 170, 116, 255)
    grey = (150, 160, 172, 255)
    data = [
        ('panflute.png', 'Haunted Pan Flute', ['monsters notice you', 'from farther away'], orig_tag, grey),
        ('mirror.png', 'Cursed Mirror', ['zaps nearby guildmates', 'every 2.4s'], orig_tag, grey),
        ('leadboots.png', 'Lead Boots', ['\u221215% move speed'], old_tag, muted_gold),
        ('loosetrigger.png', 'Loose Trigger', ['+20% shot cooldown'], old_tag, muted_gold),
        ('dullclaws.png', 'Dull Claws', ['\u22121 weapon damage (min 1)'], new_tag, gold),
        ('shortfuse.png', 'Short Fuse', ['+35% ability cooldown'], new_tag, gold),
        ('motheatenpurse.png', 'Moth-eaten Purse', ['\u221225% coin rewards (min 1)'], new_tag, gold),
        ('butterfingers.png', 'Butterfingers', ['\u221212px pickup reach'], new_tag, gold),
    ]
    W, H = 1240, 562
    M, GAP, CW, CH = 24, 16, 286, 200
    CARD_TOP = 108
    im = Image.new('RGBA', (W, H), (24, 26, 32, 255))
    d = ImageDraw.Draw(im)

    # header
    d.text((M, 22), 'PAW & BONE', font=_font(32, True), fill=(244, 229, 196, 255))
    title_w = d.textlength('PAW & BONE', font=_font(32, True))
    d.text((M + title_w + 24, 32), 'CURSE POOL 4 \u2192 8', font=_font(18, True), fill=(92, 214, 190, 255))
    d.text((M, 76), 'Four new original 24x24 curse icons. All eight curses are risk 2 each; '
                    'the new relics join the map 2 and map 3 caches.',
           font=_font(13), fill=(178, 188, 198, 255))

    # header pills (right aligned): RISK 2 EACH + v0.16.0
    def pill(right, text, size, fg, border, fill_bg, y=28, h=26):
        f = _font(size, True)
        tw = d.textlength(text, font=f)
        w = int(round(tw)) + 24
        x0 = right - w
        d.rounded_rectangle([x0, y, right, y + h], 8, fill=fill_bg, outline=border)
        # centre the text vertically using its bbox
        bb = d.textbbox((0, 0), text, font=f)
        th = bb[3] - bb[1]
        d.text((x0 + 12 - bb[0], y + (h - th) // 2 - bb[1]), text, font=f, fill=fg)
        return x0

    risk_left = pill(W - M, 'RISK 2 EACH', 11, (92, 214, 190, 255), (72, 150, 140, 255), (30, 42, 46, 255))
    pill(risk_left - 8, 'v0.16.0', 13, (247, 210, 88, 255), (150, 120, 56, 255), (42, 38, 30, 255))

    # 8 cards, 4 x 2
    for i, (fname, name, lines, tag, tag_col) in enumerate(data):
        col, row = i % 4, i // 4
        x = M + col * (CW + GAP)
        y = CARD_TOP + row * (CH + GAP)
        d.rounded_rectangle([x, y, x + CW, y + CH], 10, fill=(34, 37, 45, 255), outline=(70, 76, 90, 255))
        icon = Image.open(os.path.join(HERE, fname)).convert('RGBA')
        # equal 96px display box: 24px icons at 4x, the 16px panflute at 6x
        scale = 96 // icon.width
        big = icon.resize((icon.width * scale, icon.height * scale), Image.NEAREST)
        im.alpha_composite(big, (x + 14, y + 30))
        d.text((x + 118, y + 34), name, font=_font(15, True), fill=(250, 244, 232, 255))
        for j, line in enumerate(lines):
            d.text((x + 118, y + 64 + j * 17), line, font=_font(11), fill=(160, 220, 210, 255))
        d.text((x + 118, y + 122), tag, font=_font(11, True), fill=tag_col)
        d.text((x + 14, y + 168), fname, font=_font(11), fill=(130, 140, 150, 255))

    d.text((M, 540), 'Original pixel art for Paw & Bone. Generated by web/assets/items/curses-gen-v16.py (Pillow only).',
           font=_font(11), fill=(120, 128, 140, 255))
    out = os.path.join(HERE, 'curses-v16-preview.png')
    im.convert('RGB').save(out)
    print('wrote curses-v16-preview.png', im.size)


if __name__ == '__main__':
    # icons
    for fn, name in ((dullclaws, 'dullclaws.png'),
                     (shortfuse, 'shortfuse.png'),
                     (motheatenpurse, 'motheatenpurse.png'),
                     (butterfingers, 'butterfingers.png')):
        g = fn()
        outline(g)
        save_icon(g, name)
    build_preview()
