#!/usr/bin/env python3
"""Paw & Bone — v0.15.0 ability icons.

Original 16x16 pixel art (transparent background, hard pixels, alpha 0/255) for
the four new guild abilities:
  ability-snipe.png      Snipe      (Pickle)  - hawk-eye crosshair + bright dart
  ability-firstaid.png   First Aid  (Tofu)    - heart + medic bandage
  ability-watchdog.png   Watchdog   (Bramble) - round watch shield with a bell
  ability-tailspin.png   Tail Spin  (Pepper)  - curled orange tail spiral + whoosh

Each icon is drawn with a strong dark outline, bright fills and a few soft
glow/glint pixels so it stays readable at HUD size (16px-32px).  The hero
accent colours (violet, teal, pink, orange) tie the icons to the four v0.15.0
heroes; the shared palette matches the existing item icons.

Run:  python3 abilities-gen-v15.py
Deps: Pillow only.  Writes the four icons plus abilities-v15-preview.png.
"""
from PIL import Image, ImageDraw, ImageFont
import math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
N = 16

PAL = {
    'K': (20, 27, 27, 255),      # outline
    'W': (250, 246, 236, 255), 'w': (255, 255, 255, 255),   # cream / white glint
    'Y': (247, 210, 88, 255), 'y': (255, 232, 158, 255), 'o': (176, 124, 44, 255),  # gold
    'T': (46, 184, 168, 255), 't': (124, 232, 212, 255), 'D': (16, 84, 92, 255), 'C': (196, 250, 242, 255),  # teal glow
    'R': (226, 88, 80, 255), 'r': (156, 54, 52, 255), 'F': (255, 126, 82, 255), 'P': (255, 172, 176, 255),   # heart reds
    'V': (167, 139, 250, 255), 'v': (110, 84, 196, 255), 'L': (224, 214, 255, 255), 'l': (84, 62, 148, 255), # scout violet
    'B': (244, 114, 182, 255), 'b': (176, 70, 132, 255), 'q': (255, 198, 226, 255),  # watch pink
    'A': (255, 159, 67, 255), 'a': (196, 106, 36, 255), 'N': (255, 216, 146, 255),   # courier orange
}

ABILITIES = [
    {
        'id': 'snipe', 'file': 'ability-snipe.png', 'name': 'Snipe', 'hero': 'Pickle', 'role': 'Guild scout',
        'hex': '#a78bfa', 'color_key': 'V',
        'desc': 'One fast piercing shot: 3 damage, passes through 2 enemies.',
        'art': 'Hawk-eye crosshair + bright violet dart/sting',
    },
    {
        'id': 'firstaid', 'file': 'ability-firstaid.png', 'name': 'First Aid', 'hero': 'Tofu', 'role': 'Guild medic',
        'hex': '#5fd4c4', 'color_key': 'T',
        'desc': 'Heal yourself 2 hearts and living guildmates within 70px 1 heart each.',
        'art': 'Red heart + cream/teal medic bandage',
    },
    {
        'id': 'watchdog', 'file': 'ability-watchdog.png', 'name': 'Watchdog', 'hero': 'Bramble', 'role': 'Night watch',
        'hex': '#f472b6', 'color_key': 'B',
        'desc': 'Gain 1 shield; guildmates within 64px gain 1 shield; nearby foes take 1.',
        'art': 'Round pink shield with a gold watch bell',
    },
    {
        'id': 'tailspin', 'file': 'ability-tailspin.png', 'name': 'Tail Spin', 'hero': 'Pepper', 'role': 'Guild courier',
        'hex': '#ff9f43', 'color_key': 'A',
        'desc': 'Spin out a ring of eight pellets (1 damage each) in every direction.',
        'art': 'Curled orange tail spiral + cream tip + whoosh marks',
    },
]


# ----------------------------------------------------------------------------
# Pixel helpers
# ----------------------------------------------------------------------------
def blank():
    return [['.'] * N for _ in range(N)]

def put(g, x, y, ch):
    if 0 <= x < N and 0 <= y < N:
        g[int(y)][int(x)] = ch

def get(g, x, y):
    return g[int(y)][int(x)] if 0 <= x < N and 0 <= y < N else '.'

def outline_pixels(g, pixels, ch='K', only_if=lambda c: c == '.', bounds=True):
    """Put `ch` on 4-neighbours of `pixels` (a set of (x, y)) that pass only_if."""
    for (x, y) in list(pixels):
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if not (0 <= nx < N and 0 <= ny < N):
                continue
            if (nx, ny) in pixels:
                continue
            if only_if(g[ny][nx]):
                g[ny][nx] = ch

def to_img(g):
    im = Image.new('RGBA', (N, N), (0, 0, 0, 0))
    for y in range(N):
        for x in range(N):
            if g[y][x] != '.':
                im.putpixel((x, y), PAL[g[y][x]])
    return im


# ----------------------------------------------------------------------------
# Icon 1 — Snipe: gold crosshair ring + bright violet dart (Pickle, #a78bfa)
# ----------------------------------------------------------------------------
def ability_snipe():
    g = blank()
    # gold crosshair ring (centred on the 16x16 cell)
    for y in range(N):
        for x in range(N):
            d = math.hypot(x - 7.5, y - 7.5)
            if 4.7 <= d <= 5.7:
                col = 'Y'
                if x <= 7 and y <= 7:
                    col = 'y'
                elif x >= 8 and y >= 8:
                    col = 'o'
                put(g, x, y, col)
    # bright cardinal tick marks
    for (x, y) in [(7, 1), (8, 1), (7, 2), (8, 2), (7, 13), (8, 13), (7, 14), (8, 14),
                   (1, 7), (1, 8), (2, 7), (2, 8), (13, 7), (13, 8), (14, 7), (14, 8)]:
        put(g, x, y, 'W')
    # violet dart, tail bottom-left -> tip top-right, brightest at the point
    dart = {}
    for y in range(N):
        for x in range(N):
            t = ((x - 2.5) + (12.5 - y)) / 20.0
            s = abs((x - 2.5) - (12.5 - y)) / math.sqrt(2)
            if -0.02 <= t <= 1.02:
                w = 0.6 + 0.95 * math.sin(math.pi * max(0.0, min(1.0, t)))
                if s <= w:
                    dart[(x, y)] = t
    outline_pixels(g, set(dart.keys()), 'K', only_if=lambda c: True)
    for (x, y), t in dart.items():
        if t > 0.88:
            col = 'W'
        elif t > 0.72:
            col = 'L'
        elif t > 0.42:
            col = 'V'
        else:
            col = 'v'
        put(g, x, y, col)
    # little violet flights at the tail
    for (x, y, c) in [(1, 13, 'L'), (1, 12, 'V'), (2, 14, 'V'), (3, 13, 'L')]:
        put(g, x, y, c)
    # glow at the point and a couple of sparkles
    for (x, y, c) in [(13, 1, 'C'), (14, 2, 'W'), (14, 3, 'C'), (12, 1, 'C')]:
        put(g, x, y, c)
    return g


# ----------------------------------------------------------------------------
# Icon 2 — First Aid: red/coral heart + cream/teal bandage (Tofu, #5fd4c4)
# ----------------------------------------------------------------------------
FA_ROWS = [
    "................",
    "................",
    "...KKKK..KKKK...",
    "..KPPFRKKRRRRK..",
    ".KPPFFRRRRRRrrK.",
    ".KFFRRRRRRRRrrK.",
    ".KRRRRRRRRRRrrK.",
    "..KRRRRRRRRrrK..",
    "...KRRRRRRrrK...",
    "....KRRRRrrK....",
    ".....KRRrrK.....",
    "......KRrK......",
    "......KRrK......",
    ".......KK.......",
    "................",
    "................",
]
# cream/teal bandage strip diagonally across the lower-right of the heart
FA_BAND = [
    (11, 5, 'T'), (12, 5, 'T'),
    (10, 6, 'W'), (11, 6, 'W'), (12, 6, 'T'),
    (9, 7, 'W'), (10, 7, 'W'), (11, 7, 'W'),
    (8, 8, 'W'), (9, 8, 't'), (10, 8, 'W'),
    (7, 9, 'W'), (8, 9, 't'), (9, 9, 'W'),
    (6, 10, 'T'), (7, 10, 'T'), (8, 10, 'W'),
]

def ability_firstaid():
    g = blank()
    for y, row in enumerate(FA_ROWS):
        for x, ch in enumerate(row):
            if ch != '.':
                put(g, x, y, ch)
    band_set = {(x, y) for (x, y, c) in FA_BAND}
    # dark outline where the bandage sits on the heart
    for (x, y, c) in FA_BAND:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < N and 0 <= ny < N and (nx, ny) not in band_set and g[ny][nx] in 'RrFP':
                g[ny][nx] = 'K'
    for (x, y, c) in FA_BAND:
        put(g, x, y, c)
    # teal glow sparkles around the heart
    for (x, y, c) in [(13, 2, 'C'), (14, 3, 'C'), (1, 11, 'T'), (1, 12, 'C'), (12, 13, 'C'), (13, 12, 'T')]:
        put(g, x, y, c)
    return g


# ----------------------------------------------------------------------------
# Icon 3 — Watchdog: round pink shield + gold watch bell (Bramble, #f472b6)
# ----------------------------------------------------------------------------
def ability_watchdog():
    g = blank()
    shield = set()
    for y in range(N):
        for x in range(N):
            d = math.hypot(x - 7.5, y - 7.5)
            if d <= 6.9:
                shield.add((x, y))
                if d > 5.85:
                    col = 'Y'
                    if x + y < 13:
                        col = 'y'
                    elif x + y > 17:
                        col = 'o'
                else:
                    col = 'B'
                    if x + y < 11:
                        col = 'q'
                    elif x + y > 20:
                        col = 'b'
                put(g, x, y, col)
    # rim rivets
    for (x, y) in [(12, 3), (3, 3), (3, 11), (12, 11)]:
        put(g, x, y, 'W')
    # gold bell emblem (mask -> dark outline -> fill)
    bell = set()
    for (x, y) in [(7, 3), (8, 3),
                   (6, 4), (7, 4), (8, 4), (9, 4),
                   (5, 5), (6, 5), (7, 5), (8, 5), (9, 5), (10, 5),
                   (5, 6), (6, 6), (7, 6), (8, 6), (9, 6), (10, 6),
                   (4, 7), (5, 7), (6, 7), (7, 7), (8, 7), (9, 7), (10, 7), (11, 7),
                   (7, 9), (8, 9), (7, 10), (8, 10)]:
        bell.add((x, y))
    outline_pixels(g, bell, 'K', only_if=lambda c: c in 'BqbYyoW')
    for (x, y) in bell:
        if y >= 9:
            col = 'o'
        elif x <= 6 and y <= 6:
            col = 'y'
        elif x >= 9 and y >= 6:
            col = 'o'
        else:
            col = 'Y'
        put(g, x, y, col)
    # bright glints on the bell
    put(g, 6, 5, 'W'); put(g, 7, 4, 'W'); put(g, 5, 6, 'y')
    # soft pink/cream sparkles around the shield
    for (x, y, c) in [(14, 1, 'C'), (14, 2, 'q'), (13, 1, 'C'), (1, 14, 'C'), (2, 14, 'q'), (1, 13, 'C')]:
        put(g, x, y, c)
    return g


# ----------------------------------------------------------------------------
# Icon 4 — Tail Spin: curled orange tail spiral + cream tip + whoosh (Pepper)
# ----------------------------------------------------------------------------
def ability_tailspin():
    g = blank()
    TMAX = 2.35 * math.pi
    # spiral runs outer -> inner; outer end flicks up toward the top-right
    samples = []
    for i in range(0, 361):
        th = TMAX * i / 360.0
        r = 0.6 + 4.8 * (1.0 - th / TMAX)
        ang = -0.75 - th
        samples.append((7.5 + r * math.cos(ang), 7.5 + r * math.sin(ang)))

    def nearest(x, y):
        best_d = 99.0
        for (sx, sy) in samples:
            dd = math.hypot(x - sx, y - sy)
            if dd < best_d:
                best_d = dd
        return best_d

    # dark outline pass, then orange body pass with warm shading
    for y in range(N):
        for x in range(N):
            if nearest(x, y) <= 1.8:
                put(g, x, y, 'K')
    for y in range(N):
        for x in range(N):
            d = nearest(x, y)
            if d <= 1.0:
                col = 'A'
                if x + y < 11:
                    col = 'N'       # warm rim light, upper-left arcs
                elif x + y > 20:
                    col = 'a'       # shaded lower-right arcs
                put(g, x, y, col)
    # cream tail tip flicking out of the outer end (top-right)
    tip = [(11, 3), (12, 3), (12, 2), (13, 2), (13, 3)]
    for (x, y) in tip:
        put(g, x, y, 'N')
    outline_pixels(g, set(tip), 'K', only_if=lambda c: c == '.')
    for (x, y) in tip:
        put(g, x, y, 'N')
    for (x, y) in [(13, 2), (13, 3)]:
        put(g, x, y, 'W')
    put(g, 12, 2, 'N')
    # whoosh / spin arcs (teal + cream) sweeping around the spiral
    for (x, y, c) in [(3, 1, 't'), (2, 2, 'C'), (1, 3, 'C'), (1, 4, 't'),
                      (14, 6, 'C'), (14, 7, 't'), (14, 8, 'C'),
                      (2, 12, 't'), (3, 13, 'C'), (4, 14, 't'),
                      (14, 11, 't'), (13, 12, 'C'), (12, 13, 't'), (11, 14, 'C')]:
        put(g, x, y, c)
    return g


ICONS = {
    'snipe': ability_snipe,
    'firstaid': ability_firstaid,
    'watchdog': ability_watchdog,
    'tailspin': ability_tailspin,
}


# ----------------------------------------------------------------------------
# Validation + preview sheet
# ----------------------------------------------------------------------------
def validate(images):
    problems = []
    allowed = set(PAL.values())
    for ab in ABILITIES:
        im = images[ab['id']]
        if im.size != (N, N):
            problems.append(f"{ab['file']}: size {im.size} != {(N, N)}")
        if im.mode != 'RGBA':
            problems.append(f"{ab['file']}: mode {im.mode} != RGBA")
        px = im.load()
        opaque = 0
        transparent = 0
        for y in range(N):
            for x in range(N):
                p = px[x, y]
                if p[3] == 0:
                    transparent += 1
                else:
                    opaque += 1
                    if p[3] != 255:
                        problems.append(f"{ab['file']}: semi-transparent pixel at {x},{y}")
                    if p not in allowed:
                        problems.append(f"{ab['file']}: colour {p} outside icon palette at {x},{y}")
        if transparent == 0:
            problems.append(f"{ab['file']}: background is not transparent")
        if opaque < 60:
            problems.append(f"{ab['file']}: only {opaque} opaque pixels (suspiciously empty)")
        # must still read at small size: content should stay inside a 1px margin
        xs = [x for y in range(N) for x in range(N) if px[x, y][3]]
        ys = [y for x in range(N) for y in range(N) if px[x, y][3]]
        if min(xs) == 0 or max(xs) == N - 1 or min(ys) == 0 or max(ys) == N - 1:
            problems.append(f"{ab['file']}: content touches the 16x16 edge (margin 0)")
    if problems:
        raise AssertionError('icon validation failed:\n  ' + '\n  '.join(problems))


def load_font(name, size):
    for d in ('/usr/share/fonts/TTF', '/usr/share/fonts/truetype/dejavu', '/usr/share/fonts/noto'):
        p = os.path.join(d, name)
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def wrap(d, text, font, max_w):
    words = text.split()
    lines, cur = [], ''
    for w in words:
        trial = (cur + ' ' + w).strip()
        if d.textlength(trial, font=font) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def build_preview(images):
    W, H = 1240, 648
    M = 30
    BG = (24, 26, 32)
    CARD = (30, 33, 40)
    CARD_B = (56, 62, 76)
    CELLBG = (36, 39, 47)
    TEXT = (234, 238, 244)
    MUTED = (148, 156, 170)
    TEAL_L = (124, 232, 212)
    GOLD = (247, 210, 88)

    title_f = load_font('DejaVuSans-Bold.ttf', 36)
    sub_f = load_font('DejaVuSans.ttf', 15)
    name_f = load_font('DejaVuSans-Bold.ttf', 20)
    hero_f = load_font('DejaVuSans-Bold.ttf', 13)
    role_f = load_font('DejaVuSans.ttf', 12)
    desc_f = load_font('DejaVuSans.ttf', 13)
    small_f = load_font('DejaVuSans.ttf', 10)
    small_b = load_font('DejaVuSans-Bold.ttf', 10)
    mono_f = load_font('DejaVuSansMono.ttf', 10)
    mono11 = load_font('DejaVuSansMono.ttf', 11)

    im = Image.new('RGBA', (W, H), BG)
    d = ImageDraw.Draw(im)

    # ---- header ----
    d.text((M, 26), 'PAW & BONE', font=title_f, fill=TEXT)
    tw = d.textlength('PAW & BONE', font=title_f)
    d.text((M + tw + 14, 38), 'NEW ABILITY ICONS  -  v0.15.0', font=load_font('DejaVuSans-Bold.ttf', 20), fill=TEAL_L)
    d.text((M, 72), 'Four original 16x16 ability icons for the new guild heroes  -  transparent background, hard pixels, strong dark outline + bright fills + soft glow glints',
           font=sub_f, fill=MUTED)
    d.line([(M, 98), (W - M, 98)], fill=CARD_B, width=1)

    # ---- 2x2 ability cards ----
    cw = (W - 2 * M - 14) // 2      # 583
    ch = 176
    gap = 14
    top = 112
    for i, ab in enumerate(ABILITIES):
        cx = M + (i % 2) * (cw + gap)
        cy = top + (i // 2) * (ch + gap)
        d.rounded_rectangle([cx, cy, cx + cw, cy + ch], radius=10, fill=CARD, outline=CARD_B)
        # large 10x icon on a subtle panel
        px0, py0 = cx + 12, cy + 8
        d.rounded_rectangle([px0, py0, px0 + 160, py0 + 160], radius=8, fill=CELLBG, outline=(52, 58, 70))
        big = images[ab['id']].resize((N * 10, N * 10), Image.NEAREST)
        im.alpha_composite(big, (px0 + 8, py0 + 8))
        # text column (wide: ~375px)
        tx = cx + 188
        twidth = cw - 188 - 16
        acc = PAL[ab['color_key']][:3]
        d.text((tx, cy + 12), ab['name'], font=name_f, fill=TEXT)
        d.text((tx, cy + 40), ab['hero'].upper(), font=hero_f, fill=acc)
        hw = d.textlength(ab['hero'].upper(), font=hero_f)
        d.text((tx + hw + 7, cy + 41), f"- {ab['role']}", font=role_f, fill=MUTED)
        yy = cy + 66
        for line in wrap(d, ab['desc'], desc_f, twidth):
            d.text((tx, yy), line, font=desc_f, fill=(198, 204, 214))
            yy += 18
        d.text((tx, cy + 108), 'ICON:  ' + ab['art'], font=small_f, fill=MUTED)
        d.text((tx, cy + 125), f"{ab['hex']}  hero accent", font=mono11, fill=acc)
        d.text((tx, cy + 143), f"{ab['file']}   -   16x16 RGBA, transparent", font=mono_f, fill=(120, 128, 142))
        d.text((cx + cw - 14, cy + 12), 'new in v0.15.0', font=small_b, fill=GOLD, anchor='ra')

    # ---- HUD readability strip: dark + light backgrounds, 1x/2x/3x/4x ----
    sy = 500
    sh = 112
    d.rounded_rectangle([M, sy, W - M, sy + sh], radius=10, fill=(20, 22, 28), outline=CARD_B)
    d.text((M + 16, sy + 8), 'HUD READABILITY', font=small_b, fill=TEAL_L)
    d.text((M + 132, sy + 8), 'each icon at 1x / 2x / 3x / 4x on a dark HUD, then 4x on a light panel  -  must stay readable at 16-24px',
           font=small_f, fill=MUTED)
    base_y = sy + 88
    for i, ab in enumerate(ABILITIES):
        ic = images[ab['id']]
        gx = M + 16 + i * 290
        x = gx
        for scale in (1, 2, 3, 4):
            size = N * scale
            up = ic.resize((size, size), Image.NEAREST)
            x0 = x
            y0 = base_y - size
            d.rounded_rectangle([x0 - 3, y0 - 3, x0 + size + 2, base_y + 2], radius=3, fill=(44, 48, 58))
            im.alpha_composite(up, (x0, y0))
            d.text((x0 + size // 2, base_y + 5), f'{scale}x', font=small_f, fill=(140, 148, 162), anchor='ma')
            x += size + 8
        # 4x on a light panel
        lx = gx + 194
        d.rounded_rectangle([lx - 4, base_y - 68, lx + 68, base_y + 2], radius=4, fill=(234, 230, 218))
        im.alpha_composite(ic.resize((N * 4, N * 4), Image.NEAREST), (lx, base_y - 64))
        d.text((lx + 32, base_y + 5), 'light', font=small_f, fill=(140, 148, 162), anchor='ma')

    # ---- footer ----
    d.text((M, 624), 'Original pixel art for Paw & Bone.  Generated by web/assets/items/abilities-gen-v15.py (Pillow only).  Each icon is a 16x16 RGBA PNG: alpha 0 or 255 only, transparent background, hard pixel edges.',
           font=small_f, fill=(140, 148, 162))
    d.text((W - M, 624), 'abilities-v15-preview.png', font=mono_f, fill=(110, 118, 132), anchor='ra')
    return im.convert('RGB')


def main():
    os.makedirs(HERE, exist_ok=True)
    images = {}
    for ab in ABILITIES:
        g = ICONS[ab['id']]()
        images[ab['id']] = to_img(g)
    validate(images)
    for ab in ABILITIES:
        out = os.path.join(HERE, ab['file'])
        images[ab['id']].save(out)
        px = images[ab['id']].load()
        cols = {px[x, y] for y in range(N) for x in range(N) if px[x, y][3]}
        print(f"OK  {ab['file']}: {N}x{N} RGBA, transparent background, {len(cols)} opaque colours")
    preview = build_preview(images)
    out = os.path.join(HERE, 'abilities-v15-preview.png')
    preview.save(out)
    print(f'OK  abilities-v15-preview.png written ({preview.size[0]}x{preview.size[1]}, 10x contact sheet + readability strip)')
    print('OK  all ability icons written to', HERE)


if __name__ == '__main__':
    main()
