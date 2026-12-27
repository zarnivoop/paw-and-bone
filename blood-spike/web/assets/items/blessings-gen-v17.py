#!/usr/bin/env python3
"""Paw & Bone — v0.17.0 blessing icons.

Original 24x24 RGBA pixel art for the four new v0.17.0 blessings:
  quickwit.png       — Quick Wit       (gold lightning bolt on a teal stopwatch)
  surefooted.png     — Sure Footed     (cream paw print planted on an earth slab,
                                        with green leaves and a teal check)
  secondhelping.png  — Second Helping  (two steaming warm hearts on a gold plate)
  ninelives.png      — Nine Lives      (golden 9 with cat ears, violet-gold halo,
                                        sweeping tail)

Also composes a sixteen-blessing contact sheet (blessings-v17-preview.png): the
existing twelve blessing icons plus the four new ones, each with its name and
exact effect label. The four new cards are tagged "new in v0.17".

Every icon keeps the shared blessing style: 24x24, transparent background, 1px
dark ink outline (20, 27, 27), saturated readable fills with a small highlight
and a few sparkles. Pillow only; deterministic (no randomness, no timestamps).
Run from anywhere:
    python3 web/assets/items/blessings-gen-v17.py
"""
from PIL import Image, ImageDraw, ImageFont
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
N = 24

# Palette. The gold, teal, pink, red and ink slots are the shared item/blessing
# palette (items-gen-v12/v13.py, curses-gen-v16.py); the brown, leaf-green and
# violet slots extend it for the ground, leaves and halo of the new relics.
PAL = {
    'K': (20, 27, 27, 255),      # outline / deep ink
    # cream, bone, white
    'W': (250, 246, 236, 255), 'w': (255, 255, 255, 255), 'm': (242, 234, 241, 255),
    'c': (222, 202, 162, 255),
    # gold family
    'Y': (247, 210, 88, 255), 'y': (255, 232, 158, 255), 'o': (176, 124, 44, 255),
    'E': (255, 236, 170, 255), 'O': (255, 173, 93, 255),
    # teal / cyan family
    'T': (46, 184, 168, 255), 't': (124, 232, 212, 255), 'D': (16, 84, 92, 255),
    'I': (196, 250, 242, 255),
    # warm red / flame family
    'R': (209, 75, 52, 255), 'r': (150, 62, 48, 255), 'F': (255, 112, 52, 255),
    'f': (255, 190, 74, 255),
    # pink (inner ears, shine)
    'P': (242, 112, 158, 255), 'p': (255, 182, 206, 255),
    # earthy brown (sure-footed ground)
    'B': (122, 80, 46, 255), 'b': (170, 114, 62, 255), 'N': (78, 50, 34, 255),
# leaf green (leaf, moss)
    'L': (117, 168, 46, 255), 'l': (188, 214, 88, 255), 'd': (58, 112, 52, 255),
    # soft violet (halo)
    'V': (168, 140, 226, 255), 'u': (214, 198, 248, 255), 'U': (108, 84, 168, 255),
}


# --------------------------------------------------------------------------
# tiny pixel helpers
# --------------------------------------------------------------------------
def blank():
    return [['.'] * N for _ in range(N)]


def put(g, x, y, ch):
    if 0 <= x < N and 0 <= y < N:
        g[int(y)][int(x)] = ch


def paint(g, spans):
    """Paint (y, x0, 'chars') spans left-to-right. '.' leaves a cell empty."""
    for y, x0, s in spans:
        assert 0 <= x0 and x0 + len(s) <= N, (y, x0, s)
        for i, ch in enumerate(s):
            if ch != '.':
                g[y][x0 + i] = ch


def outline(g):
    """1px dark outline around every opaque pixel (4-neighbourhood), like v0.12-v0.16."""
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


def overlay(g, pixels):
    """Paint a badge on top of an already-outlined grid with its own 1px ink border."""
    pset = {(x, y) for x, y, _ in pixels}
    for x, y, _ in pixels:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if (nx, ny) not in pset and 0 <= nx < N and 0 <= ny < N:
                put(g, nx, ny, 'K')
    for x, y, ch in pixels:
        put(g, x, y, ch)


def save_icon(g, name):
    im = Image.new('RGBA', (N, N), (0, 0, 0, 0))
    for y in range(N):
        for x in range(N):
            ch = g[y][x]
            if ch != '.':
                assert ch in PAL, ch
                im.putpixel((x, y), PAL[ch])
    path = os.path.join(HERE, name)
    im.save(path)
    print('wrote', name, im.size, im.mode)


# --------------------------------------------------------------------------
# 1. Quick Wit — a gold lightning bolt blazing across a teal stopwatch dial.
#    Teal case + gold bezel + deep-teal dial + gold crown and side pusher.
#    Palette: teal/cyan, gold, cream. Reads "fast abilities / shorter cooldowns".
# --------------------------------------------------------------------------
def quickwit():
    g = blank()
    cx, cy = 11.5, 13.0
    for y in range(N):
        for x in range(N):
            dx, dy = x - cx, y - cy
            d = math.hypot(dx, dy)
            if d <= 9.35:
                # teal case, lit from the upper left
                ch = 'T'
                if dx + dy < -4.2:
                    ch = 't'
                if dx + dy > 3.8:
                    ch = 'D'
                if d > 8.35 and dx + dy > -0.5:
                    ch = 'D'
                put(g, x, y, ch)
            if d <= 7.85:
                # gold bezel ring
                ch = 'Y'
                if dx + dy < -3.0:
                    ch = 'y'
                if dx + dy > 2.4:
                    ch = 'o'
                if d > 7.25 and dx + dy > -0.5:
                    ch = 'o'
                put(g, x, y, ch)
            if d <= 6.55:
                # deep-teal dial
                put(g, x, y, 'D')
    # case highlights (small specular arc, upper left)
    for x, y, ch in [(4, 10, 'I'), (5, 8, 't'), (6, 7, 'I'), (7, 6, 't'), (16, 5, 'T')]:
        put(g, x, y, ch)
    # gold crown at 12 o'clock
    for x, y, ch in [(11, 1, 'E'), (12, 1, 'y'),
                     (10, 2, 'y'), (11, 2, 'Y'), (12, 2, 'Y'), (13, 2, 'o'),
                     (10, 3, 'Y'), (11, 3, 'y'), (12, 3, 'Y'), (13, 3, 'o')]:
        put(g, x, y, ch)
    # gold side pusher at 2 o'clock
    for x, y, ch in [(20, 7, 'y'), (21, 7, 'Y'),
                     (20, 8, 'Y'), (21, 8, 'o'),
                     (21, 9, 'o')]:
        put(g, x, y, ch)
    # lightning bolt on the dial (bright gold, lit from the upper left)
    bolt = {
        8: (12, 'wEy'),
        9: (11, 'EEy'),
        10: (10, 'Eyy'),
        11: (9, 'yyY'),
        12: (8, 'Yyy'),
        13: (8, 'yyYY'),
        14: (9, 'yyYYo'),
        15: (10, 'YyYYo'),
        16: (11, 'YYYo'),
        17: (12, 'YyY'),
        18: (11, 'YyY'),
        19: (10, 'Yyo'),
    }
    for y, (x0, s) in bolt.items():
        paint(g, [(y, x0, s)])
    # dial glints
    for x, y, ch in [(7, 11, 't'), (16, 16, 'T')]:
        put(g, x, y, ch)
    # sparkles: gold four-point star upper left, cyan plus lower left, gold dot upper right
    for x, y, ch in [(2, 2, 'E'), (1, 3, 'Y'), (2, 3, 'w'), (3, 3, 'Y'), (2, 4, 'Y')]:
        put(g, x, y, ch)
    for x, y, ch in [(2, 19, 'I'), (1, 20, 't'), (2, 20, 'I'), (3, 20, 't'), (2, 21, 'I')]:
        put(g, x, y, ch)
    for x, y, ch in [(21, 3, 'y'), (22, 4, 'Y')]:
        put(g, x, y, ch)
    return g


# --------------------------------------------------------------------------
# 2. Sure Footed — a cream paw print planted squarely on an earthy slab, with
#    a green leaf at the left and a teal check on the right. Reads "steady,
#    rooted, ignores slows". Palette: green/teal, cream, earthy brown.
# --------------------------------------------------------------------------
def surefooted():
    g = blank()
    paint(g, [
        # inner toes (cream, warm gold-tan shade)
        (2, 8, 'wW'), (3, 7, 'wWWE'), (4, 7, 'WWEE'), (5, 8, 'Ec'),
        (2, 14, 'wW'), (3, 13, 'wWWE'), (4, 13, 'WWEE'), (5, 14, 'Ec'),
        # outer toes
        (6, 3, 'wW'), (7, 2, 'wWWE'), (8, 2, 'WWEE'), (9, 3, 'Ec'),
        (6, 19, 'wW'), (7, 18, 'wWWE'), (8, 18, 'WWEE'), (9, 19, 'Ec'),
        # big pad
        (9, 10, 'wWWE'),
        (10, 8, 'wWWWWWEE'),
        (11, 7, 'wWWWWWWWEE'),
        (12, 5, 'wWWWWWWWWWWWEE'),
        (13, 5, 'wWWWWWWWWWWEEc'),
        (14, 6, 'wWWWWWWWWEEc'),
        (15, 8, 'wWWWWWEE'),
        (16, 10, 'WEcc'),
    ])
    # earthy ground slab (y 18..21), lit from the upper left
    paint(g, [
        (18, 4, 'bbbbbbbbbbbbBBBB'),
        (19, 2, 'bbBBBBBBBBBBBBBBBBBB'),
        (20, 2, 'BBBBBBBBBBBBBBB' + 'NNNNN'),
        (21, 5, 'BBB' + 'N' * 11),
    ])
    # green moss on the slab's left end, and a leaf sprig rooted in it
    paint(g, [
        (18, 4, 'lLLd'),
        (19, 2, 'lLLd'),
        (11, 2, 'lL'),
        (12, 1, 'lLL'),
        (13, 1, 'LLd'),
        (14, 2, 'Ld'),
        (15, 3, 'd'),
        (16, 3, 'L'),
        (17, 3, 'd'),
        (18, 3, 'd'),
    ])
    # little teal sparkles either side of the paw (ground grip / steady balance)
    for x, y, ch in [(2, 2, 'I'), (1, 3, 't'), (2, 3, 'I'), (3, 3, 't'), (2, 4, 'I'),
                     (21, 2, 'I'), (20, 3, 't'), (21, 3, 'I'), (22, 3, 't'), (21, 4, 'I')]:
        put(g, x, y, ch)
    return g


# Teal check badge, overlaid after the outline so it keeps its own ink border
# while it sits on the right end of the slab: "ignores mire & stone-shard slows".
# Teal (not leaf green) keeps it distinct from the green leaf and moss.
CHECK_PIXELS = [
    (21, 16, 't'), (22, 16, 'T'),
    (20, 17, 't'), (21, 17, 'T'),
    (14, 18, 'T'), (15, 18, 't'), (19, 18, 't'), (20, 18, 'T'),
    (15, 19, 'T'), (16, 19, 't'), (17, 19, 't'), (18, 19, 't'), (19, 19, 'T'),
    (17, 20, 'T'), (18, 20, 'T'),
]


def surefooted_check(g):
    overlay(g, CHECK_PIXELS)
    return g


# --------------------------------------------------------------------------
# 3. Second Helping — two warm hearts (a big one and a second, smaller one)
#    resting on a gold-rimmed cream plate, with steam curls rising. Reads
#    "extra healing / a second portion". Palette: warm gold/cream/red-orange,
#    a little teal in the steam.
# --------------------------------------------------------------------------
def secondhelping():
    g = blank()
    # steam curls: left, centre (out of the heart's dip), right (above the second heart)
    steam = [
        (5, 3, 'W'), (4, 2, 'E'), (5, 1, 'W'),
        (8, 4, 'W'), (9, 3, 'E'), (8, 2, 'W'), (9, 1, 'I'),
        (18, 9, 'W'), (19, 8, 'E'), (18, 7, 'W'), (19, 6, 'I'), (18, 5, 'W'), (17, 4, 'E'),
    ]
    for x, y, ch in steam:
        put(g, x, y, ch)
    # big heart (13 wide x 11 tall, x 2..14, y 5..15)
    paint(g, [
        (5, 4, 'fOF'), (5, 10, 'fOF'),
        (6, 3, 'fwOFF'), (6, 9, 'fOFRR'),
        (7, 2, 'fFFFFFFFFFFRR'),
        (8, 2, 'FFFFFFFFFFRRR'),
        (9, 2, 'FFFFFFFFFRRRR'),
        (10, 3, 'FFFFFFFFRRRR'),
        (11, 4, 'FFFFFRRRR'),
        (12, 5, 'FFFRRRR'),
        (13, 6, 'FFRRR'),
        (14, 7, 'FFR'),
        (15, 8, 'r'),
    ])
    # second, smaller heart (10 wide x 6 tall, x 15..22, y 11..16)
    paint(g, [
        (11, 16, 'fF'), (11, 20, 'FR'),
        (12, 15, 'fwOFFFFRR'),
        (13, 15, 'FFFFFFRRR'),
        (14, 16, 'FFFRRR'),
        (15, 17, 'FFRR'),
        (16, 18, 'FR'),
    ])
    # gold-rimmed plate: back rim, outer rim and cream well
    paint(g, [
        (17, 6, 'yYYYYYYYooo'),
        # y=18: outer rim + cream well
        (18, 3, 'yY'), (18, 5, 'wWWWWWWWWEEEE'), (18, 19, 'Yo'),
        # y=19: outer rim + cream well
        (19, 2, 'yY'), (19, 4, 'wWWWWWWWWEEEEmm'), (19, 20, 'Yo'),
        # y=20: outer rim + cream well + outer rim
        (20, 3, 'yYY'), (20, 6, 'WWWWWWEEEEmmmm'), (20, 18, 'Yoo'),
        # y=21: front rim
        (21, 6, 'YYYYYYoooooo'),
    ])
    # plate highlights
    for x, y, ch in [(6, 18, 'w'), (3, 19, 'E'), (7, 17, 'E'), (5, 21, 'Y')]:
        put(g, x, y, ch)
    # gold sparkle upper right, teal sparkle at the big heart's left
    for x, y, ch in [(21, 3, 'E'), (20, 4, 'y'), (21, 4, 'w'), (22, 4, 'y'), (21, 5, 'y')]:
        put(g, x, y, ch)
    for x, y, ch in [(2, 11, 'I'), (1, 12, 't'), (2, 12, 'I'), (3, 12, 't'), (2, 13, 'I')]:
        put(g, x, y, ch)
    return g


# --------------------------------------------------------------------------
# 4. Nine Lives — a golden 9 with cat ears, a violet-and-gold halo and a
#    sweeping tail. Reads "nine lives / a second chance". Palette: warm gold,
#    cream, soft violet halo, teal counter.
# --------------------------------------------------------------------------
def ninelives():
    g = blank()
    # halo: violet crown arc over a gold underside
    paint(g, [
        (1, 7, 'uVVVVVVVVu'),
        (2, 5, 'uVV'), (2, 16, 'VVu'),
        (3, 5, 'VVV'), (3, 16, 'VVU'),
        (4, 7, 'VYYYYyyyyV'),
    ])
    # cat ears (cream, pink inner), attached to the top corners of the 9
    paint(g, [
        (7, 6, 'wW'), (7, 16, 'Ww'),
        (8, 5, 'WPPW'), (8, 15, 'WPPW'),
        (9, 5, 'WpPY'), (9, 15, 'YPpW'),
        (10, 6, 'WY'), (10, 16, 'YW'),
    ])
    # the golden 9 (10 wide, x 7..16, y 9..21)
    paint(g, [
        (9, 9, 'wEyyYo'),
        (10, 8, 'EyyYYYoo'),
        (11, 7, 'yYY'), (11, 14, 'YYo'),
        (12, 7, 'yYY'), (12, 14, 'Yoo'),
        (13, 7, 'YYo'), (13, 14, 'Yoo'),
        (14, 8, 'yYYYYYoo'),
        (15, 9, 'YYYYYYoo'),
        (16, 13, 'YYYo'),
        (17, 13, 'YYYo'),
        (18, 12, 'YYYYo'),
        (19, 11, 'YYYYo'),
        (20, 9, 'YyYoo'),
        (21, 8, 'YyYo'),
    ])
    # teal counter of the 9 (the loop hole), with a small glint
    paint(g, [
        (11, 10, 'tTDD'),
        (12, 10, 'TDDD'),
        (13, 10, 'DDDD'),
    ])
    # gold specular on the loop's upper-left shoulder
    for x, y, ch in [(8, 10, 'E'), (8, 11, 'w'), (9, 10, 'E'), (7, 12, 'y')]:
        put(g, x, y, ch)
    # sparkles: gold star upper left, violet star upper right, teal plus lower left
    for x, y, ch in [(2, 8, 'E'), (1, 9, 'Y'), (2, 9, 'w'), (3, 9, 'Y'), (2, 10, 'Y')]:
        put(g, x, y, ch)
    for x, y, ch in [(21, 2, 'u'), (20, 3, 'V'), (21, 3, 'u'), (22, 3, 'V'), (21, 4, 'V')]:
        put(g, x, y, ch)
    for x, y, ch in [(2, 16, 'I'), (1, 17, 't'), (2, 17, 'I'), (3, 17, 't'), (2, 18, 'I')]:
        put(g, x, y, ch)
    return g


# --------------------------------------------------------------------------
# preview sheet: all sixteen blessings, 4 x 4 cards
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


def _wrap(d, text, font, maxw):
    """Greedy word wrap; never alters the words themselves."""
    words = text.split(' ')
    lines, cur = [], ''
    for w in words:
        trial = w if not cur else cur + ' ' + w
        if cur and d.textlength(trial, font=font) > maxw:
            lines.append(cur)
            cur = w
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


# (file, name, exact effect label, origin tag, is_new)
BLESSINGS = [
    ('heart.png', 'Extra Heart', '+1 max heart, heal 1', 'original', None),
    ('feather.png', 'Quick Feet', '+15% move speed', 'original', None),
    ('scroll.png', 'Long Shot', '+25% projectile speed & flight', 'original', None),
    ('hourglass.png', 'Rapid Fire', '\u221222% shot cooldown', 'original', None),
    ('upgrade.png', 'Big Shot', '+1 damage, fatter shots', 'original', None),
    ('clover.png', 'Lucky Clover', 'absorbs the next hit', 'original', None),
    ('bell.png', 'Lucky Bell', '+2 shields', 'added in v0.12', None),
    ('hawkeye.png', 'Hawk Eye', '+15% projectile speed, +10% move speed', 'added in v0.12', None),
    ('warmmilk.png', 'Warm Milk', 'heal 2 hearts', 'added in v0.13', None),
    ('magnet.png', 'Magnet Paws', '+20px pickup reach/stack (cap +60)', 'added in v0.13', None),
    ('fury.png', 'Fury', 'below half HP: +25% fire rate, +15% speed', 'added in v0.13', None),
    ('glasscannon.png', 'Glass Cannon', '+2 damage, fatter shots, \u22121 max heart', 'added in v0.13', None),
    ('quickwit.png', 'Quick Wit', '\u221215% ability recharge/stack (max \u221245%)', 'new in v0.17', True),
    ('surefooted.png', 'Sure Footed', 'ignore mire & stone-shard slows', 'new in v0.17', True),
    ('secondhelping.png', 'Second Helping', 'Warm Milk/First Aid/camp revive heal +1/stack (max +2)', 'new in v0.17', True),
    ('ninelives.png', 'Nine Lives', 'survive a lethal hit at 1 heart, once per stack per map (max 3)', 'new in v0.17', True),
]


def build_preview():
    W = 1240
    M, GAP, CW, CH = 24, 14, 286, 166
    CARD_TOP = 108
    rows = 4
    H = CARD_TOP + rows * CH + (rows - 1) * GAP + 38
    im = Image.new('RGBA', (W, H), (24, 26, 32, 255))
    d = ImageDraw.Draw(im)

    gold = (247, 210, 88, 255)
    muted_gold = (190, 170, 116, 255)
    grey = (146, 156, 168, 255)
    teal = (92, 214, 190, 255)
    effect_col = (196, 228, 220, 255)

    # header
    title_f = _font(32, True)
    d.text((M, 22), 'PAW & BONE', font=title_f, fill=(244, 229, 196, 255))
    title_w = d.textlength('PAW & BONE', font=title_f)
    d.text((M + title_w + 24, 32), 'BLESSING POOL 12 \u2192 16', font=_font(18, True), fill=teal)
    d.text((M, 76), 'All sixteen blessings: the existing twelve plus four original v0.17.0 relics. '
                    'New cards are tagged new in v0.17; every icon is original 24\u00d724 pixel art.',
           font=_font(13), fill=(178, 188, 198, 255))

    # header pills (right aligned): 4 NEW BLESSINGS + v0.17.0
    def pill(right, text, size, fg, border, fill_bg, y=28, h=26):
        f = _font(size, True)
        tw = d.textlength(text, font=f)
        w = int(round(tw)) + 24
        x0 = right - w
        d.rounded_rectangle([x0, y, right, y + h], 8, fill=fill_bg, outline=border)
        bb = d.textbbox((0, 0), text, font=f)
        th = bb[3] - bb[1]
        d.text((x0 + 12 - bb[0], y + (h - th) // 2 - bb[1]), text, font=f, fill=fg)
        return x0

    new_left = pill(W - M, '4 NEW BLESSINGS', 11, teal, (72, 150, 140, 255), (30, 42, 46, 255))
    pill(new_left - 8, 'v0.17.0', 13, gold, (150, 120, 56, 255), (42, 38, 30, 255))

    # 4 x 4 cards
    for i, (fname, name, effect, tag, is_new) in enumerate(BLESSINGS):
        col, row = i % 4, i // 4
        x = M + col * (CW + GAP)
        y = CARD_TOP + row * (CH + GAP)
        if is_new:
            d.rounded_rectangle([x, y, x + CW, y + CH], 10, fill=(37, 40, 49, 255), outline=(158, 126, 60, 255))
            d.rounded_rectangle([x + 2, y + 2, x + CW - 2, y + CH - 2], 9, outline=(74, 66, 44, 255))
        else:
            d.rounded_rectangle([x, y, x + CW, y + CH], 10, fill=(34, 37, 45, 255), outline=(70, 76, 90, 255))

        # icon in a 96px display box (24px icons at 4x; older small icons scaled to fit)
        icon = Image.open(os.path.join(HERE, fname)).convert('RGBA')
        scale = max(1, 96 // max(icon.width, icon.height))
        big = icon.resize((icon.width * scale, icon.height * scale), Image.NEAREST)
        im.alpha_composite(big, (x + 14 + (96 - big.width) // 2, y + 14 + (96 - big.height) // 2))

        # name, tag, slot + filename
        d.text((x + 118, y + 21), name, font=_font(16, True), fill=(250, 244, 232, 255))
        tag_col = gold if is_new else (muted_gold if tag != 'original' else grey)
        d.text((x + 118, y + 48), tag, font=_font(11, True), fill=tag_col)
        slot_col = (222, 196, 128, 255) if is_new else grey
        d.text((x + 118, y + 70), f'blessing {i + 1}', font=_font(11), fill=slot_col)
        d.text((x + 118, y + 88), fname, font=_font(10), fill=(124, 134, 146, 255))

        # divider + exact effect label (wrapped, up to 2 lines at 11px)
        d.line([x + 14, y + 116, x + CW - 14, y + 116], fill=(58, 63, 76, 255))
        lines = _wrap(d, effect, _font(11), CW - 28)
        assert ' '.join(lines) == effect, (effect, lines)
        if len(lines) > 2:
            raise SystemExit(f'effect label wraps past 2 lines: {effect!r} -> {lines}')
        for j, line in enumerate(lines):
            d.text((x + 14, y + 123 + j * 16), line, font=_font(11), fill=effect_col)

    # footer
    fy = H - 28
    d.text((M, fy), 'Original pixel art for Paw & Bone. Generated by web/assets/items/blessings-gen-v17.py (Pillow only).',
           font=_font(11), fill=(120, 128, 140, 255))
    right_txt = '16 blessings \u00b7 4 new in v0.17.0 \u00b7 12 existing'
    rt_w = d.textlength(right_txt, font=_font(11))
    d.text((W - M - rt_w, fy), right_txt, font=_font(11), fill=(120, 128, 140, 255))

    out = os.path.join(HERE, 'blessings-v17-preview.png')
    im.convert('RGB').save(out)
    print('wrote blessings-v17-preview.png', im.size)
    return im.size


def verify_icons():
    for fname in ('quickwit.png', 'surefooted.png', 'secondhelping.png', 'ninelives.png'):
        p = os.path.join(HERE, fname)
        im = Image.open(p)
        assert im.size == (24, 24), (fname, im.size)
        assert im.mode == 'RGBA', (fname, im.mode)
        alphas = im.getchannel('A').tobytes()
        assert min(alphas) == 0 and max(alphas) == 255, fname
        corners = [im.getpixel((0, 0))[3], im.getpixel((23, 0))[3], im.getpixel((0, 23))[3], im.getpixel((23, 23))[3]]
        assert corners == [0, 0, 0, 0], (fname, corners)
        opaque = sum(1 for a in alphas if a == 255)
        print(f'verified {fname}: 24x24 RGBA, transparent background, {opaque} opaque pixels')


if __name__ == '__main__':
    for fn, name, post in ((quickwit, 'quickwit.png', None),
                           (surefooted, 'surefooted.png', surefooted_check),
                           (secondhelping, 'secondhelping.png', None),
                           (ninelives, 'ninelives.png', None)):
        g = fn()
        outline(g)
        if post is not None:
            g = post(g)
        save_icon(g, name)
    build_preview()
    verify_icons()
