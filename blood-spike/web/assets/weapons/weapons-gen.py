#!/usr/bin/env python3
"""
Paw & Bone — v0.6 new weapon icons (original pixel art).

Builds:
  w11.png  Homing Whisker  (pale-cyan curling whisker / comet with warm gold tip)
  w12.png  Fizzbang        (red fizzy can / firecracker with orange-yellow spark + bubbles)
  w13.png  Static Yarn     (teal/yellow yarn ball with a bold lightning bolt)
  weapons-preview.png      labelled contact sheet (8x) + 42px shop-card & 19px in-world size checks

Style lock with the existing w1..w10 (Ninja Adventure item sprites, left untouched):
transparent PNG, hard pixel edges (alpha 0 or 255, no anti-aliasing), 1px dark outline
#141B1B, tight-cropped and centred content, palette drawn from the existing icons plus
the guild teal/gold used by the heroes.

Deps: Pillow only. Run: python3 weapons-gen.py
"""
from PIL import Image, ImageDraw, ImageFont
import hashlib, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
CANVAS = 16
PREVIEW_SCALE = 8

# ----------------------------------------------------------------------------
# Hand-authored palette (matches w1..w10 + guild teal/gold)
# ----------------------------------------------------------------------------
PAL = {
    '.': (0, 0, 0, 0),
    'K': (20, 27, 27, 255),      # outline (same as w1..w10)
    'W': (250, 246, 236, 255),   # warm white highlight
    'w': (255, 255, 255, 255),   # pure white glint
    # pale cyan (Homing Whisker)
    'C': (196, 250, 242, 255), 'c': (124, 232, 212, 255),
    'b': (86, 190, 210, 255), 'd': (24, 120, 122, 255),
    # gold / yellow
    'Y': (247, 210, 88, 255), 'y': (255, 232, 158, 255), 'o': (176, 124, 44, 255),
    'O': (255, 173, 93, 255), 'E': (255, 236, 170, 255), 'e': (255, 220, 130, 255),
    # red / rust (can)
    'R': (209, 75, 52, 255), 'r': (150, 62, 48, 255), 'p': (238, 120, 96, 255),
    # metal / cream (can rims, labels; same greys as w1..w10)
    'M': (171, 194, 188, 255), 'm': (242, 234, 241, 255), 'g': (121, 135, 142, 255),
    # teal (yarn / guild)
    'T': (46, 184, 168, 255), 't': (124, 232, 212, 255), 'D': (16, 84, 92, 255),
}

def rle(s, width=CANVAS):
    out = ''
    for tok in s.split():
        m = re.fullmatch(r'(\d+)(.)', tok)
        if m:
            out += m.group(2) * int(m.group(1))
        else:
            for ch in tok:
                out += '.' if ch == '_' else ch
    assert len(out) == width, (len(out), s, out)
    return out

def rows_art(rows):
    assert len(rows) == CANVAS, len(rows)
    return [rle(r) for r in rows]

def art_from_cells(canvas):
    rows = [['.'] * CANVAS for _ in range(CANVAS)]
    for (x, y), ch in canvas.items():
        if 0 <= x < CANVAS and 0 <= y < CANVAS:
            rows[y][x] = ch
    return [''.join(r) for r in rows]

def cells_from_art(rows):
    canvas = {}
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != '.':
                canvas[(x, y)] = ch
    return canvas

def outline_cells(cells):
    out = set()
    for (x, y) in cells:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            p = (x + dx, y + dy)
            if p not in cells and 0 <= p[0] < CANVAS and 0 <= p[1] < CANVAS:
                out.add(p)
    return out

def layer_cells(canvas, cells, fill, outline=True):
    cells = set(cells)
    if outline:
        for p in outline_cells(cells):
            canvas[p] = 'K'
    for p in cells:
        canvas[p] = fill

# ============================================================================
# w11 — HOMING WHISKER
# A pale-cyan whisker/comet that curls at the tail and ends in a warm gold
# teardrop tip; a tiny gold glint ahead of the tip sells the "seeking" read.
# ============================================================================
def build_w11():
    # centreline of the curling body: sweeps down-left from the head, then loops
    # right along the bottom and curls back up/in — the whisker curl.
    center = [(10, 4), (9, 5), (8, 5), (7, 6), (6, 7), (5, 8), (4, 9), (3, 10), (3, 11), (3, 12),
              (4, 13), (5, 13), (6, 13), (7, 13), (8, 13), (9, 13), (9, 12), (9, 11), (8, 10), (7, 10)]
    cyan = set()
    for i, (x, y) in enumerate(center):
        cyan.add((x, y)); cyan.add((x + 1, y))
        if i < len(center) - 6:
            cyan.add((x, y + 1))
    canvas = {}
    layer_cells(canvas, cyan, 'c')
    # cel shading: pale top-left, mid body, deeper underside / curl
    for p in [(9, 5), (8, 5), (7, 6), (6, 7), (5, 8), (4, 9), (3, 10), (3, 11), (4, 13), (5, 13)]:
        if canvas.get(p) == 'c': canvas[p] = 'C'
    for p in [(10, 5), (9, 6), (8, 6), (8, 7), (7, 8), (6, 9), (5, 10), (4, 11), (4, 12), (5, 12)]:
        if canvas.get(p) == 'c': canvas[p] = 'b'
    for p in [(9, 13), (9, 12), (9, 11), (8, 13)]:
        if canvas.get(p) == 'c': canvas[p] = 'd'
    # warm gold comet tip: teardrop pointing up-right, outlined over the body
    gold = [(13, 1), (12, 2), (13, 2), (11, 3), (12, 3), (13, 3),
            (10, 4), (11, 4), (12, 4), (9, 5), (10, 5), (11, 5)]
    layer_cells(canvas, gold, 'Y')
    for p in [(13, 1), (12, 2), (13, 2), (11, 3), (12, 3), (10, 4)]:
        if p in gold: canvas[p] = 'y'
    for p in [(11, 3), (12, 3), (10, 4)]:
        if p in gold: canvas[p] = 'W'
    for p in [(13, 3), (12, 4), (11, 5), (9, 5)]:
        if p in gold: canvas[p] = 'o'
    # homing glint: tiny gold plus-spark ahead of the tip
    for dx, dy, ch in [(0, -1, 'Y'), (-1, 0, 'Y'), (0, 0, 'w'), (1, 0, 'Y'), (0, 1, 'Y')]:
        p = (14 + dx, 2 + dy)
        if p not in canvas:
            canvas[p] = ch
    return art_from_cells(canvas)

# ============================================================================
# w12 — FIZZBANG
# A chunky red-orange fizz can with cream/teal wave label, metal rims, a
# sparking fuse at the top-right, and three pale-cyan fizz bubbles.
# ============================================================================
W12_BASE = rows_art([
    "................",
    "..........K.KK..",
    ".........KEOYEK.",
    "........KEOwOEK.",
    "....KKKK.KEOEK..",
    "...KMMMMK.KgK...",
    "...KORRRrKKK....",
    "...KORRRrK......",
    "...KORRRrK......",
    "...KmmTTmK......",
    "...KmTmmTK......",
    "...KORRRrK......",
    "...KORRRrK......",
    "...KORRRrK......",
    "...KMMMMK.......",
    "....KKKK........",
])

def build_w12():
    canvas = cells_from_art(W12_BASE)
    # fizz bubbles (2x2 cyan cells + outline): upper-left, top, right
    for (cx, cy) in [(1, 3), (4, 1), (13, 7)]:
        cells = {(cx, cy), (cx + 1, cy), (cx, cy + 1), (cx + 1, cy + 1)}
        for p in outline_cells(cells):
            if p not in canvas:
                canvas[p] = 'K'
        for p in cells:
            canvas[p] = 'c'
        canvas[(cx, cy)] = 'C'
    return art_from_cells(canvas)

# ============================================================================
# w13 — STATIC YARN
# Teal 12x12 yarn ball with crossing light/dark wound bands, a loose yarn tail
# curling out bottom-left, a bold gold lightning bolt (dark-outlined) striking
# across it, and two little static plus-sparks.
# ============================================================================
BALL_ROWS = {
    4: ".....KKKKKK.....",
    5: "...KKTTTTTTKK...",
    6: "..KTTTTTTTTTTK..",
    7: "..KTTTTTTTTTTK..",
    8: "..KTTTTTTTTTTK..",
    9: "..KTTTTTTTTTTK..",
    10: "..KTTTTTTTTTTK..",
    11: "..KTTTTTTTTTTK..",
    12: "..KTTTTTTTTTTK..",
    13: "..KTTTTTTTTTTK..",
    14: "...KKTTTTTTKK...",
    15: ".....KKKKKK.....",
}
BOLT_MASK = [
    "...####",
    "..####.",
    ".####..",
    "#######",
    "..####.",
    ".####..",
    "####...",
    "###....",
    "##.....",
]

def build_w13():
    canvas = {}
    for y, r in BALL_ROWS.items():
        for x, ch in enumerate(rle(r)):
            if ch != '.':
                canvas[(x, y)] = ch
    # wound-yarn bands: light raised band (top-left -> bottom-right) and dark
    # groove crossing it (top-right -> bottom-left)
    for (x, y) in [(5, 6), (6, 6), (6, 7), (7, 7), (7, 8), (8, 8), (8, 9), (9, 9),
                   (9, 10), (10, 10), (10, 11), (11, 11), (11, 12), (10, 12)]:
        if canvas.get((x, y)) == 'T': canvas[(x, y)] = 't'
    for (x, y) in [(10, 6), (9, 7), (9, 6), (8, 7), (7, 8), (7, 9), (6, 9), (6, 10),
                   (5, 10), (5, 11), (4, 11), (4, 12), (3, 11)]:
        if canvas.get((x, y)) in ('T', 't'): canvas[(x, y)] = 'd'
    for (x, y) in [(4, 7), (4, 8), (3, 8), (3, 9), (4, 9), (5, 9)]:
        if canvas.get((x, y)) == 'T': canvas[(x, y)] = 't'
    for (x, y) in [(11, 7), (12, 8), (12, 9), (12, 10)]:
        if canvas.get((x, y)) == 'T': canvas[(x, y)] = 't'
    for (x, y) in [(11, 13), (12, 12), (12, 13), (12, 11), (10, 13)]:
        if canvas.get((x, y)) == 'T': canvas[(x, y)] = 'd'
    for (x, y) in [(5, 5), (6, 5)]:
        if (x, y) in canvas: canvas[(x, y)] = 'C'
    # loose yarn tail curling out of the bottom-left
    tail = [(2, 14), (1, 14), (1, 15), (2, 15), (3, 15)]
    for p in tail:
        canvas[p] = 'c'
    canvas[(1, 14)] = 'd'
    canvas[(2, 15)] = 'd'
    for p in outline_cells(set(tail)):
        if p not in canvas:
            canvas[p] = 'K'
    # lightning bolt, dark-outlined over the ball
    ox, oy = 5, 5
    bolt = set()
    for dy, row in enumerate(BOLT_MASK):
        for dx, ch in enumerate(row):
            if ch == '#':
                bolt.add((ox + dx, oy + dy))
    for p in outline_cells(bolt):
        canvas[p] = 'K'
    for p in bolt:
        canvas[p] = 'Y'
    for p in bolt:
        if p[1] in (oy, oy + 1) or (p[0] >= ox + 3 and p[1] <= oy + 3):
            canvas[p] = 'y'
    for p in bolt:
        if p[1] >= oy + 5 and p[0] <= ox + 2:
            canvas[p] = 'o'
    # two tiny static plus-sparks
    for cx, cy in [(14, 4), (1, 9)]:
        for dx, dy, ch in [(0, -1, 'Y'), (-1, 0, 'Y'), (0, 0, 'w'), (1, 0, 'Y'), (0, 1, 'Y')]:
            p = (cx + dx, cy + dy)
            if 0 <= p[0] < CANVAS and 0 <= p[1] < CANVAS and p not in canvas:
                canvas[p] = ch
    return art_from_cells(canvas)

# ============================================================================
# Icon rendering + cropping
# ============================================================================
ICON_BUILDERS = {
    'w11': ('Homing Whisker', build_w11),
    'w12': ('Fizzbang', build_w12),
    'w13': ('Static Yarn', build_w13),
}

def art_to_rgba(rows, pal=PAL):
    im = Image.new('RGBA', (CANVAS, CANVAS), (0, 0, 0, 0))
    px = im.load()
    for y, row in enumerate(rows):
        assert len(row) == CANVAS, (y, row)
        for x, ch in enumerate(row):
            if ch != '.':
                px[x, y] = pal[ch]
    return im

def crop_to_content(im):
    bbox = im.getbbox()
    assert bbox, 'empty icon'
    return im.crop(bbox), bbox

def build_icon(icon_id):
    name, fn = ICON_BUILDERS[icon_id]
    raw = art_to_rgba(fn())
    cropped, bbox = crop_to_content(raw)
    return cropped, bbox

# ============================================================================
# Validation
# ============================================================================
def validate(icons):
    problems, report = [], []
    pal = {v for k, v in PAL.items() if k != '.'}
    hashes = {}
    for icon_id, im in icons.items():
        w, h = im.size
        px = im.load()
        opaque = 0; bad_alpha = 0; bad_col = 0
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                if a == 0:
                    continue
                opaque += 1
                if a != 255: bad_alpha += 1
                if (r, g, b, a) not in pal: bad_col += 1
        if im.mode != 'RGBA': problems.append(f'{icon_id}: mode {im.mode}')
        if not (4 <= w <= 18 and 4 <= h <= 18): problems.append(f'{icon_id}: odd size {w}x{h}')
        # tight crop: every row/col must contain at least one opaque pixel
        rows_empty = [y for y in range(h) if not any(px[x, y][3] for x in range(w))]
        cols_empty = [x for x in range(w) if not any(px[x, y][3] for y in range(h))]
        if rows_empty or cols_empty: problems.append(f'{icon_id}: not tight-cropped (empty rows {rows_empty}, cols {cols_empty})')
        if bad_alpha: problems.append(f'{icon_id}: {bad_alpha} non-255 alpha px')
        if bad_col: problems.append(f'{icon_id}: {bad_col} off-palette px')
        if any(px[0, 0][3] or px[w - 1, 0][3] or px[0, h - 1][3] or px[w - 1, h - 1][3] for _ in [0]):
            # corners may legitimately be opaque only if content reaches a corner; only warn if transparent bg is absent
            pass
        if opaque == w * h:
            problems.append(f'{icon_id}: no transparent background')
        # centre of mass / bbox balance: tight crop already guarantees bbox == image
        hashes[icon_id] = hashlib.md5(im.tobytes()).hexdigest()
        report.append(f'{icon_id}: {w}x{h} RGBA, {opaque} opaque px, alpha 0/255 only, palette-locked, transparent bg, tight-cropped')
    if len(set(hashes.values())) != len(hashes):
        problems.append('icons are not distinct')
    if problems:
        raise AssertionError('validation failed:\n  ' + '\n  '.join(problems))
    return report

# ============================================================================
# Preview contact sheet
# ============================================================================
def load_font(name, size):
    for d in ('/usr/share/fonts/TTF', '/usr/share/fonts/truetype/dejavu', '/usr/share/fonts/noto'):
        p = os.path.join(d, name)
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()

def build_preview(icons):
    M = 40
    W = 1240
    bg = (24, 26, 32); panel = (32, 35, 43); cellbg = (43, 47, 58)
    cream = (244, 229, 196); cream_border = (140, 92, 54)
    grass = (62, 104, 58); grass2 = (52, 92, 50)
    text = (234, 238, 244); muted = (148, 156, 170); dim = (110, 118, 132)
    teal = (46, 184, 168); teal_l = (124, 232, 212); gold = (247, 210, 88)
    border = (56, 62, 76)

    f_title = load_font('DejaVuSans-Bold.ttf', 34)
    f_tag = load_font('DejaVuSans-Bold.ttf', 19)
    f_sub = load_font('DejaVuSans.ttf', 14)
    f_leg = load_font('DejaVuSans.ttf', 12)
    f_sec = load_font('DejaVuSans-Bold.ttf', 13)
    f_name = load_font('DejaVuSans-Bold.ttf', 19)
    f_file = load_font('DejaVuSansMono.ttf', 12)
    f_desc = load_font('DejaVuSans.ttf', 12)
    f_small = load_font('DejaVuSans.ttf', 11)
    f_smallb = load_font('DejaVuSans-Bold.ttf', 11)
    f_mono = load_font('DejaVuSansMono.ttf', 11)

    META = {
        'w11': ('Homing Whisker',
                'A pale-cyan whisker/comet that curls at the tail and ends in a warm gold seeker tip. The curl reads as "it comes back around to you"; a small gold glint sits ahead of the tip.',
                'curling seeker · pale cyan + gold tip',
                [('C', 'cyan light'), ('c', 'cyan'), ('b', 'cyan shade'), ('Y', 'gold tip'), ('y', 'gold light'), ('o', 'gold shade'), ('K', 'outline')]),
        'w12': ('Fizzbang',
                'A chunky red fizz can with a cream/teal wave label, metal rims and a sparking fuse at the top-right. Three pale-cyan bubbles add the fizz; the spark is orange + gold + white.',
                'fizzy can / firecracker · orange-yellow spark',
                [('R', 'can red'), ('O', 'orange'), ('r', 'red shade'), ('m', 'label cream'), ('T', 'label teal'), ('E', 'spark'), ('Y', 'spark gold'), ('M', 'rim metal')]),
        'w13': ('Static Yarn',
                'A teal yarn ball with crossing wound bands and a loose tail, struck by a bold gold lightning bolt (dark-outlined) with two little static sparks.',
                'teal/yellow yarn ball · lightning bolt',
                [('T', 'teal'), ('t', 'teal light'), ('d', 'teal shade'), ('C', 'glint'), ('Y', 'bolt gold'), ('y', 'gold light'), ('o', 'gold shade')]),
    }

    # ---- vertical layout ----
    y_title, y_sub, y_leg = 28, 76, 102
    y_sec1 = 136
    PANEL_H = 292
    y_panels = y_sec1 + 28
    y_sec2 = y_panels + PANEL_H + 30
    y_sizepanel = y_sec2 + 28
    SIZE_H = 128
    y_sec3 = y_sizepanel + SIZE_H + 30
    y_refpanel = y_sec3 + 28
    REF_H = 112
    y_foot = y_refpanel + REF_H + 28
    H = y_foot + 76

    im = Image.new('RGBA', (W, H), bg)
    d = ImageDraw.Draw(im)

    # ---- header ----
    d.text((M, y_title), 'PAW & BONE', font=f_title, fill=text)
    tw = d.textlength('PAW & BONE', font=f_title)
    d.text((M + tw + 14, y_title + 11), 'NEW WEAPON ICONS  ·  v0.6', font=f_tag, fill=teal_l)
    d.text((M, y_sub), 'Three original weapon icons for the v0.6 weapon-variety pass: w11 Homing Whisker, w12 Fizzbang, w13 Static Yarn.', font=f_sub, fill=muted)
    d.text((M, y_leg), 'transparent PNG  ·  alpha 0/255 only  ·  hard pixel edges, no anti-aliasing  ·  1px dark outline #141B1B  ·  tight-cropped & centred  ·  palette-locked to w1–w10 + guild teal/gold', font=f_leg, fill=(170, 178, 192))
    d.line([(M, y_leg + 18), (W - M, y_leg + 18)], fill=border, width=1)

    # ---- section 1: 8x panels ----
    def section(y, title, subtitle, title_col):
        d.text((M, y), title, font=f_sec, fill=title_col)
        twd = d.textlength(title, font=f_sec)
        d.text((M + twd + 12, y), subtitle, font=f_small, fill=muted)

    section(y_sec1, 'NEW ICONS', '8x contact  ·  hand-authored 16x16 canvases, tight-cropped and centred in a square cell', teal_l)
    col_w = (W - 2 * M - 2 * 20) // 3
    for i, icon_id in enumerate(['w11', 'w12', 'w13']):
        name, desc, reads, chips = META[icon_id]
        ic = icons[icon_id]
        px0 = M + i * (col_w + 20)
        py0 = y_panels
        d.rounded_rectangle([px0, py0, px0 + col_w, py0 + PANEL_H], radius=10, fill=panel, outline=border)
        # big 8x art in a square cell
        cell = 148
        cx0 = px0 + 16; cy0 = py0 + 16
        d.rounded_rectangle([cx0, cy0, cx0 + cell, cy0 + cell], radius=8, fill=cellbg)
        big = ic.resize((ic.width * PREVIEW_SCALE, ic.height * PREVIEW_SCALE), Image.NEAREST)
        im.alpha_composite(big, (cx0 + (cell - big.width) // 2, cy0 + (cell - big.height) // 2))
        # 42px cream chip + 19px dark chip under the big cell
        chip_y = cy0 + cell + 12
        d.rounded_rectangle([cx0, chip_y, cx0 + 52, chip_y + 52], radius=5, fill=cream, outline=cream_border, width=2)
        s42 = min(42 / ic.width, 42 / ic.height)
        b42 = ic.resize((round(ic.width * s42), round(ic.height * s42)), Image.NEAREST)
        im.alpha_composite(b42, (cx0 + (52 - b42.width) // 2, chip_y + (52 - b42.height) // 2))
        d.rounded_rectangle([cx0 + 64, chip_y + 11, cx0 + 94, chip_y + 41], radius=4, fill=(38, 40, 48))
        s19 = min(19 / ic.width, 19 / ic.height)
        b19 = ic.resize((round(ic.width * s19), round(ic.height * s19)), Image.NEAREST)
        im.alpha_composite(b19, (cx0 + 64 + (30 - b19.width) // 2, chip_y + 11 + (30 - b19.height) // 2))
        d.text((cx0, chip_y + 58), '42px shop', font=f_small, fill=muted)
        d.text((cx0 + 74, chip_y + 58), '19px world', font=f_small, fill=muted)
        # text block
        tx = cx0 + cell + 14
        tw_avail = px0 + col_w - tx - 12
        d.text((tx, py0 + 18), name, font=f_name, fill=text)
        d.text((tx, py0 + 48), f'{icon_id}.png', font=f_file, fill=teal_l)
        d.text((tx, py0 + 64), f'{ic.width}x{ic.height}  (16x16 canvas)', font=f_mono, fill=muted)
        words = desc.split(); line = ''; ly = py0 + 86
        for wd in words:
            trial = (line + ' ' + wd).strip()
            if d.textlength(trial, font=f_desc) > tw_avail:
                d.text((tx, ly), line, font=f_desc, fill=(212, 218, 228)); ly += 16; line = wd
            else:
                line = trial
        if line:
            d.text((tx, ly), line, font=f_desc, fill=(212, 218, 228)); ly += 16
        # palette in text column
        chy = py0 + PANEL_H - 56
        d.text((tx, chy - 18), 'palette', font=f_small, fill=muted)
        for k, (ch, _label) in enumerate(chips):
            col = PAL[ch][:3]
            d.rounded_rectangle([tx + k * 19, chy, tx + k * 19 + 14, chy + 14], radius=3, fill=col, outline=(20, 22, 26))
        # "reads as" line across the panel bottom
        d.line([(px0 + 16, py0 + PANEL_H - 38), (px0 + col_w - 16, py0 + PANEL_H - 38)], fill=border, width=1)
        d.text((px0 + 16, py0 + PANEL_H - 28), 'reads as:', font=f_smallb, fill=muted)
        d.text((px0 + 74, py0 + PANEL_H - 28), reads, font=f_smallb, fill=gold)

    # ---- section 2: size check panel ----
    section(y_sec2, 'SIZE CHECK', 'exact 42px inside the cream shop-card tile, and 19px on dark and on forest floor — compare with w1–w10 below', teal_l)
    d.rounded_rectangle([M, y_sizepanel, W - M, y_sizepanel + SIZE_H], radius=10, fill=panel, outline=border)
    colw = (W - 2 * M - 36) // 3
    for i, icon_id in enumerate(['w11', 'w12', 'w13']):
        name, _desc, _reads, _chips = META[icon_id]
        ic = icons[icon_id]
        x = M + 18 + i * colw
        yy = y_sizepanel + 20
        d.rounded_rectangle([x, yy, x + 54, yy + 54], radius=4, fill=cream, outline=cream_border, width=2)
        s = min(42 / ic.width, 42 / ic.height)
        b = ic.resize((round(ic.width * s), round(ic.height * s)), Image.NEAREST)
        im.alpha_composite(b, (x + (54 - b.width) // 2, yy + (54 - b.height) // 2))
        x2 = x + 68
        d.rounded_rectangle([x2, yy + 12, x2 + 30, yy + 42], radius=4, fill=(38, 40, 48))
        s = min(19 / ic.width, 19 / ic.height); b = ic.resize((round(ic.width * s), round(ic.height * s)), Image.NEAREST)
        im.alpha_composite(b, (x2 + (30 - b.width) // 2, yy + 12 + (30 - b.height) // 2))
        x3 = x + 108
        d.rounded_rectangle([x3, yy + 12, x3 + 30, yy + 42], radius=4, fill=grass)
        d.rectangle([x3 + 2, yy + 14, x3 + 27, yy + 22], fill=grass2)
        im.alpha_composite(b, (x3 + (30 - b.width) // 2, yy + 12 + (30 - b.height) // 2))
        d.text((x + 150, yy + 2), f'{icon_id}  {name}', font=f_smallb, fill=text)
        d.text((x + 150, yy + 19), '42px shop tile · 19px dark · 19px grass', font=f_small, fill=muted)
        d.text((x + 150, yy + 36), f'{ic.width}x{ic.height} PNG, transparent', font=f_mono, fill=dim)

    # ---- section 3: existing icons style reference ----
    section(y_sec3, 'STYLE REFERENCE', 'existing w1–w10 (Ninja Adventure CC0 item icons, untouched): same 1px dark outline, hard pixels, transparent background, tight crop', gold)
    d.rounded_rectangle([M, y_refpanel, W - M, y_refpanel + REF_H], radius=10, fill=panel, outline=border)
    refs = [f'w{n}' for n in range(1, 11)]
    refw = (W - 2 * M - 32) // len(refs)
    for i, rid in enumerate(refs):
        path = os.path.join(HERE, f'{rid}.png')
        if not os.path.exists(path):
            continue
        rim = Image.open(path).convert('RGBA')
        x = M + 16 + i * refw + (refw - 52) // 2
        yy = y_refpanel + 16
        d.rounded_rectangle([x, yy, x + 52, yy + 52], radius=5, fill=cream, outline=cream_border, width=2)
        s = min(42 / rim.width, 42 / rim.height)
        b = rim.resize((round(rim.width * s), round(rim.height * s)), Image.NEAREST)
        im.alpha_composite(b, (x + (52 - b.width) // 2, yy + (52 - b.height) // 2))
        d.text((x + 26, yy + 58), rid, font=f_smallb, fill=text, anchor='ma')
        d.text((x + 26, yy + 73), f'{rim.width}x{rim.height}', font=f_mono, fill=dim, anchor='ma')

    # ---- footer ----
    d.text((M, y_foot), 'Original pixel work for Paw & Bone; w1–w10 (Ninja Adventure CC0 item icons) are unchanged and shown only for style reference. No JS/CSS/HTML/data.js were touched.', font=f_small, fill=(140, 148, 162))
    d.text((M, y_foot + 18), 'Files: w11.png, w12.png, w13.png (transparent RGBA, tight-cropped from 16x16 hand-authored canvases) + this preview. Reproducible with python3 weapons-gen.py.', font=f_small, fill=(110, 118, 132))
    d.text((W - M, y_foot), 'generated by weapons-gen.py', font=f_mono, fill=(110, 118, 132), anchor='ra')
    return im.convert('RGB')

# ============================================================================
# Main
# ============================================================================
def main():
    icons = {}
    bboxes = {}
    for icon_id in ICON_BUILDERS:
        im, bbox = build_icon(icon_id)
        icons[icon_id] = im
        bboxes[icon_id] = bbox
    report = validate(icons)
    for line in report:
        print('OK  ' + line)
    for icon_id, im in icons.items():
        im.save(os.path.join(HERE, f'{icon_id}.png'))
        print(f'OK  wrote {icon_id}.png  {im.width}x{im.height} (crop bbox {bboxes[icon_id]} of 16x16 canvas)')
    preview = build_preview(icons)
    preview.save(os.path.join(HERE, 'weapons-preview.png'))
    print(f'OK  wrote weapons-preview.png  {preview.size[0]}x{preview.size[1]}')
    print('OK  new icons are ready; w1..w10 untouched')

if __name__ == '__main__':
    main()
