#!/usr/bin/env python3
"""Paw & Bone — v0.12 weapon pass: w14 Whisker Storm, w15 Triple Fang,
w16 Bubble Bath, w17 Sparkler. Original 16x16 pixel icons in the w11-w13
style (hard alpha, dark outline, tight crop, cyan/gold/cream/teal palette)."""
from PIL import Image
import os, math

HERE = os.path.dirname(os.path.abspath(__file__))
S = 16
PAL = {
    'K': (20, 27, 27, 255), 'W': (250, 246, 236, 255), 'w': (255, 255, 255, 255),
    'C': (196, 250, 242, 255), 'c': (124, 232, 212, 255), 'b': (86, 190, 210, 255), 'd': (24, 120, 122, 255),
    'Y': (247, 210, 88, 255), 'y': (255, 232, 158, 255), 'o': (176, 124, 44, 255),
    'O': (255, 173, 93, 255), 'E': (255, 236, 170, 255), 'R': (209, 75, 52, 255),
    'r': (150, 62, 48, 255), 'M': (171, 194, 188, 255), 'm': (242, 234, 241, 255),
    'g': (121, 135, 142, 255), 'T': (46, 184, 168, 255), 't': (124, 232, 212, 255),
    'D': (16, 84, 92, 255),
}

def blank(n=S): return [['.'] * n for _ in range(n)]

def put(g, x, y, ch):
    x, y = int(round(x)), int(round(y))
    if 0 <= x < len(g) and 0 <= y < len(g): g[y][x] = ch

def brush(g, x, y, ch, r=0):
    for dx in range(-r, r + 1):
        for dy in range(-r, r + 1):
            put(g, int(round(x)) + dx, int(round(y)) + dy, ch)

def line(g, x0, y0, x1, y1, ch, r=0):
    n = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 1
    for i in range(n + 1):
        t = i / n
        brush(g, x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, ch, r)

def quad(g, x0, y0, x1, y1, x2, y2, ch0, ch1, r=0):
    n = 28
    for i in range(n + 1):
        t = i / n
        x = (1 - t) ** 2 * x0 + 2 * (1 - t) * t * x1 + t * t * x2
        y = (1 - t) ** 2 * y0 + 2 * (1 - t) * t * y1 + t * t * y2
        brush(g, x, y, ch0 if t < 0.55 else ch1, r)

def outline(g):
    # Add K around filled pixels; cells already colored keep their colour.
    add = []
    for y in range(S):
        for x in range(S):
            if g[y][x] == '.':
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < S and 0 <= ny < S and g[ny][nx] != '.':
                        add.append((x, y)); break
    for x, y in add: g[y][x] = 'K'

def crop(g):
    xs = [x for y in range(S) for x in range(S) if g[y][x] != '.']
    ys = [y for y in range(S) for x in range(S) if g[y][x] != '.']
    if not xs: return g
    return [row[min(xs):max(xs) + 1] for row in g[min(ys):max(ys) + 1]]

def save(g, name):
    g = crop(g)
    im = Image.new('RGBA', (len(g[0]), len(g)), (0, 0, 0, 0))
    for y, row in enumerate(g):
        for x, ch in enumerate(row):
            if ch != '.': im.putpixel((x, y), PAL[ch])
    im.save(os.path.join(HERE, name))
    print('wrote', name, im.size)

def w14():
    g = blank()
    # Three curling cyan whiskers fanning from a common tail; each tip curls
    # inward and carries a gold glint.
    # left whisker
    quad(g, 7.4, 14.2, 2.2, 10.0, 2.0, 4.0, 'b', 'c', 0)
    line(g, 6.8, 13.4, 3.0, 7.2, 'C', 0)
    quad(g, 2.0, 4.0, 2.0, 1.6, 4.6, 1.6, 'Y', 'E', 0)
    # centre whisker
    quad(g, 8.0, 14.4, 8.0, 8.0, 8.0, 2.0, 'b', 'c', 0)
    line(g, 7.3, 13.2, 8.0, 5.2, 'C', 0)
    quad(g, 8.0, 2.0, 8.0, 0.0, 10.2, 0.6, 'Y', 'E', 0)
    # right whisker
    quad(g, 8.6, 14.2, 13.8, 10.0, 14.0, 4.0, 'b', 'c', 0)
    line(g, 9.2, 13.4, 13.0, 7.2, 'C', 0)
    quad(g, 14.0, 4.0, 14.0, 1.6, 11.4, 1.6, 'Y', 'E', 0)
    # tail knot
    put(g, 7, 14, 'd'); put(g, 8, 14, 'c'); put(g, 9, 14, 'd'); put(g, 8, 15, 'b'); put(g, 7, 15, 'b'); put(g, 9, 15, 'b')
    put(g, 4, 2, 'w'); put(g, 8, 1, 'w'); put(g, 12, 2, 'w')
    outline(g); save(g, 'w14.png')

def w15():
    g = blank()
    # Three separated ivory fangs fanned outward, each with a small gold root
    # and a grey shadow edge so they read as teeth rather than prongs.
    fangs = [(4.6, 3.0, 2.0), (8.0, 8.0, 1.0), (11.4, 13.0, 2.0)]
    for basex, tipx, tipy in fangs:
        basey = 13.4
        ctrlx, ctrly = (basex + tipx) / 2, 7.4
        for i in range(30):
            t = i / 29
            x = (1 - t) ** 2 * basex + 2 * (1 - t) * t * ctrlx + t * t * tipx
            y = (1 - t) ** 2 * basey + 2 * (1 - t) * t * ctrly + t * t * tipy
            r = 1 if 0.12 < t < 0.48 else 0
            brush(g, x, y, 'm' if t < 0.68 else 'W', r)
        # shadow on the right flank
        for i in range(10):
            t = 0.2 + i * 0.055
            x = (1 - t) ** 2 * basex + 2 * (1 - t) * t * ctrlx + t * t * tipx + 1.0
            y = (1 - t) ** 2 * basey + 2 * (1 - t) * t * ctrly + t * t * tipy
            if g[int(round(y))][int(round(x))] != '.': put(g, x, y, 'g')
        # tiny gold root
        put(g, int(round(basex)), int(round(basey)), 'Y'); put(g, int(round(basex)), int(round(basey)) + 1, 'o')
    outline(g); save(g, 'w15.png')

def bubble(g, cx, cy, r, hi, lo):
    for y in range(S):
        for x in range(S):
            d = math.hypot(x - cx, y - cy)
            if d <= r:
                col = 'c'
                if (x - cx) + (y - cy) < -r * 0.45: col = 'C'
                if (x - cx) + (y - cy) > r * 0.55: col = 'b'
                put(g, x, y, col)
    # outline ring for this bubble only, then overwrite interior
    for y in range(S):
        for x in range(S):
            if g[y][x] == '.':
                if any(0 <= x + dx < S and 0 <= y + dy < S and g[y + dy][x + dx] in ('c', 'C', 'b') for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    put(g, x, y, 'K')
    put(g, int(round(cx - r * 0.45)), int(round(cy - r * 0.45)), 'w')
    put(g, int(round(cx - r * 0.25)), int(round(cy - r * 0.55)), 'w')
    put(g, int(round(cx + r * 0.35)), int(round(cy + r * 0.35)), 'W')

def w16():
    g = blank()
    bubble(g, 4.8, 5.2, 3.2, 'C', 'b')
    bubble(g, 11.0, 5.6, 2.8, 'C', 'b')
    bubble(g, 7.8, 11.2, 3.0, 'C', 'b')
    # small fourth bubble glint
    put(g, 13, 11, 'c'); put(g, 13, 10, 'C')
    outline(g); save(g, 'w16.png')

def star(g, cx, cy, size, core='w', mid='E', edge='O'):
    cx, cy = int(round(cx)), int(round(cy))
    cells = []
    for i in range(size + 1):
        cells += [(cx + i, cy), (cx - i, cy), (cx, cy + i), (cx, cy - i)]
        if i >= 1: cells += [(cx + i, cy + 1), (cx - i, cy - 1)]
    for (x, y) in cells:
        d = abs(x - cx) + abs(y - cy)
        put(g, x, y, core if d <= 1 else mid if d <= size - 1 else edge)

def w17():
    g = blank()
    # sparkler stick
    line(g, 7.0, 14.0, 10.5, 10.5, 'g', 0)
    line(g, 7.4, 14.4, 10.9, 10.9, 'M', 0)
    put(g, 7, 15, 'o'); put(g, 8, 15, 'o'); put(g, 6, 14, 'K')
    # three sparks
    star(g, 4.2, 4.2, 3)
    star(g, 11.2, 3.4, 3)
    star(g, 8.2, 8.0, 2)
    # red/gold twine wrap
    put(g, 8, 12, 'R'); put(g, 9, 11, 'R'); put(g, 10, 11, 'r'); put(g, 8, 11, 'o')
    outline(g); save(g, 'w17.png')


# ----------------------------------------------------------------------------
# Preview sheet (not shipped in the zip; package_web.py excludes *-preview.png)
# ----------------------------------------------------------------------------
def _font(size, bold=False):
    from PIL import ImageFont
    names = ['DejaVuSans-Bold.ttf', 'DejaVuSans.ttf'] if bold else ['DejaVuSans.ttf']
    for d in ('/usr/share/fonts/truetype/dejavu', '/usr/share/fonts/TTF', '/usr/share/fonts/noto'):
        for n in names:
            p = os.path.join(d, n)
            if os.path.exists(p):
                try: return ImageFont.truetype(p, size)
                except Exception: pass
    return ImageFont.load_default()

def build_preview():
    from PIL import ImageDraw
    data = [
        ('w14.png', 'Whisker Storm', '3 homing whiskers', '22 coins'),
        ('w15.png', 'Triple Fang', '3 returning bones', '24 coins'),
        ('w16.png', 'Bubble Bath', '3 bouncing bubbles', '18 coins'),
        ('w17.png', 'Sparkler', '3 explosive sparks', '24 coins'),
    ]
    W, H = 1240, 360
    im = Image.new('RGBA', (W, H), (24, 26, 32, 255))
    d = ImageDraw.Draw(im)
    d.text((40, 28), 'PAW & BONE', font=_font(34, True), fill=(244, 229, 196, 255))
    d.text((300, 39), 'WEAPON VARIETY PASS 2  ·  w14–w17', font=_font(18, True), fill=(92, 214, 190, 255))
    d.text((40, 82), 'Four original 16x16 pixel icons in the w11–w13 style: hard alpha, dark outline, tight crop, cyan/cream/teal/orange palette.', font=_font(14), fill=(178, 188, 198, 255))
    cw, ch = 280, 210
    for i, (f, name, line, price) in enumerate(data):
        x = 40 + i * (cw + 20); y = 116
        d.rounded_rectangle([x, y, x + cw, y + ch], 10, fill=(34, 37, 45, 255), outline=(70, 76, 90, 255))
        icon = Image.open(os.path.join(HERE, f)).convert('RGBA')
        big = icon.resize((icon.width * 6, icon.height * 6), Image.NEAREST)
        im.alpha_composite(big, (x + (cw - big.width) // 2, y + 16))
        d.text((x + 16, y + 128), name, font=_font(22, True), fill=(250, 244, 232, 255))
        d.text((x + 16, y + 158), line, font=_font(15), fill=(160, 220, 210, 255))
        d.text((x + 16, y + 180), price, font=_font(15, True), fill=(247, 210, 88, 255))
        d.text((x + cw - 95, y + 180), f, font=_font(13), fill=(130, 140, 150, 255))
    d.text((40, 340), 'Original pixel art for Paw & Bone. Generated by web/assets/weapons/weapons-gen-v14.py (Pillow only).', font=_font(12), fill=(120, 128, 140, 255))
    im.convert('RGB').save(os.path.join(HERE, 'weapons-v12-preview.png'))
    print('wrote weapons-v12-preview.png', im.size)

if __name__ == '__main__':
    w14(); w15(); w16(); w17(); build_preview()
