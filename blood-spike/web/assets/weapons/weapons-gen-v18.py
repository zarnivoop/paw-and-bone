#!/usr/bin/env python3
"""Paw & Bone — v0.13 weapon pass 3: w18 Bass Cannon, w19 Needle Storm,
w20 Frying Pan, w21 Dinner Bell. Original 16x16 pixel icons in the w11-w17
style (hard alpha, dark outline, tight crop, cyan/gold/cream/purple palette)."""
from PIL import Image, ImageDraw, ImageFont
import os, math

HERE = os.path.dirname(os.path.abspath(__file__))
S = 16
PAL = {
    'K': (20, 27, 27, 255), 'W': (250, 246, 236, 255), 'w': (255, 255, 255, 255),
    'C': (196, 250, 242, 255), 'c': (124, 232, 212, 255), 'b': (86, 190, 210, 255), 'd': (24, 120, 122, 255),
    'Y': (247, 210, 88, 255), 'y': (255, 232, 158, 255), 'o': (176, 124, 44, 255),
    'O': (255, 173, 93, 255), 'E': (255, 236, 170, 255), 'R': (209, 75, 52, 255),
    'r': (150, 62, 48, 255), 'M': (171, 194, 188, 255), 'm': (242, 234, 241, 255),
    'g': (121, 135, 142, 255), 'G': (76, 86, 98, 255), 'T': (46, 184, 168, 255),
    't': (124, 232, 212, 255), 'D': (16, 84, 92, 255),
    'P': (167, 112, 224, 255), 'p': (214, 174, 255, 255), 'v': (86, 55, 132, 255),
    'B': (122, 80, 46, 255), 'N': (78, 50, 34, 255),
}

def blank(n=S): return [['.'] * n for _ in range(n)]

def put(g, x, y, ch):
    x, y = int(round(x)), int(round(y))
    if 0 <= x < len(g) and 0 <= y < len(g): g[y][x] = ch

def brush(g, x, y, ch, r=0):
    for dx in range(-r, r + 1):
        for dy in range(-r, r + 1):
            put(g, x + dx, y + dy, ch)

def line(g, x0, y0, x1, y1, ch, r=0):
    n = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 1
    for i in range(n + 1):
        t = i / n
        brush(g, x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, ch, r)

def disc(g, cx, cy, r, ch):
    for y in range(S):
        for x in range(S):
            if math.hypot(x - cx, y - cy) <= r: put(g, x, y, ch)

def ring(g, cx, cy, r, ch):
    for y in range(S):
        for x in range(S):
            d = math.hypot(x - cx, y - cy)
            if r - 0.55 <= d <= r: put(g, x, y, ch)

def rect(g, x0, y0, x1, y1, ch):
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1): put(g, x, y, ch)

def outline(g):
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

def w18():
    """Bass Cannon — a purple subwoofer box with a big gold-rimmed cone and bass waves."""
    g = blank()
    # amp box, left side; rounded by chamfering corners
    rect(g, 2, 5, 11, 14, 'v')
    rect(g, 2, 6, 2, 13, 'P')
    rect(g, 3, 4, 10, 4, 'P')
    rect(g, 3, 15, 10, 15, 'P')
    rect(g, 11, 6, 11, 13, 'D')
    # gold corner studs
    for (x, y) in [(3, 5), (10, 5), (3, 14), (10, 14)]: put(g, x, y, 'Y')
    # big speaker cone
    disc(g, 6.5, 9.5, 4.3, 'K')
    ring(g, 6.5, 9.5, 4.0, 'Y')
    disc(g, 6.5, 9.5, 3.3, 'P')
    ring(g, 6.5, 9.5, 2.6, 'p')
    disc(g, 6.5, 9.5, 1.9, 'D')
    disc(g, 6.5, 9.5, 1.1, 'Y')
    put(g, 5, 8, 'w'); put(g, 5, 9, 'w'); put(g, 6, 7, 'w')
    # top controls
    put(g, 5, 6, 'Y'); put(g, 6, 6, 'o'); put(g, 8, 6, 'T'); put(g, 9, 6, 't')
    # bass waves to the right
    for (x, y) in [(13, 6), (13, 7), (14, 5), (14, 8), (15, 4), (15, 9)]:
        put(g, x, y, 'C')
    for (x, y) in [(14, 6), (14, 7), (15, 5), (15, 8)]:
        put(g, x, y, 'c')
    put(g, 13, 10, 'C'); put(g, 14, 11, 'c'); put(g, 15, 12, 'C')
    outline(g); save(g, 'w18.png')

def w19():
    """Needle Storm — three long silver needles fanned from a gold-threaded base."""
    g = blank()
    # three needles: (base, tip)
    needles = [((7.0, 14.2), (2.4, 2.0)), ((7.6, 14.2), (7.8, 1.2)), ((8.2, 14.2), (13.0, 2.2))]
    for (bx, by), (tx, ty) in needles:
        line(g, bx, by, tx, ty, 'M', 0)
        # highlight edge and shadow edge
        line(g, bx + 0.6, by, tx + 0.6, ty + 0.6, 'm', 0)
        line(g, bx - 0.6, by, tx - 0.6, ty + 0.4, 'g', 0)
        # sharp white tip
        ox, oy = tx, ty
        put(g, ox, oy, 'W'); put(g, ox + 1, oy + 1, 'w')
        # gold eye at the base
        put(g, bx, by - 1, 'Y'); put(g, bx, by, 'o')
    # teal thread wrapped around the base, with two loose curls
    for (x, y) in [(6, 14), (7, 15), (8, 15), (9, 14)]: put(g, x, y, 'T')
    for (x, y) in [(5, 13), (6, 13), (10, 13), (11, 13)]: put(g, x, y, 't')
    put(g, 4, 14, 't'); put(g, 12, 14, 't'); put(g, 5, 15, 'D'); put(g, 11, 15, 'D')
    # a small spark at the middle needle
    put(g, 9, 4, 'Y'); put(g, 10, 3, 'E'); put(g, 9, 2, 'w')
    outline(g); save(g, 'w19.png')

def w20():
    """Frying Pan — a dark iron skillet with a sunny egg and a wooden handle."""
    g = blank()
    # wooden handle to the lower right
    for (x, y) in [(10, 11), (11, 12), (12, 12), (13, 13), (14, 13), (15, 14)]:
        put(g, x, y, 'B'); put(g, x, y + 1, 'N')
    put(g, 10, 11, 'Y')  # gold rivet
    # iron pan body: dark skillet, lighter rim only on the upper-left arc
    disc(g, 6.2, 8.2, 5.1, 'G')
    ring(g, 6.2, 8.2, 5.0, 'g')
    for (x, y) in [(2, 6), (3, 5), (4, 4), (5, 4), (6, 3), (7, 4)]: put(g, x, y, 'M')
    disc(g, 6.2, 8.2, 3.9, 'K')
    disc(g, 6.2, 8.2, 3.5, 'G')
    # egg white fills the pan, with a soft shadow rim
    for y in range(5, 12):
        for x in range(3, 10):
            if math.hypot(x - 6.2, y - 8.1) <= 3.2:
                put(g, x, y, 'W')
    for (x, y) in [(4, 6), (5, 6), (6, 6), (7, 7), (3, 8), (4, 10), (5, 10), (6, 10), (7, 10), (8, 9)]:
        put(g, x, y, 'w')
    for (x, y) in [(8, 6), (9, 7), (8, 8), (8, 10), (7, 11), (5, 11), (4, 11)]:
        put(g, x, y, 'M')
    # yolk
    disc(g, 5.9, 8.2, 1.9, 'Y')
    put(g, 4, 7, 'y'); put(g, 5, 6, 'E'); put(g, 6, 7, 'E'); put(g, 7, 8, 'O'); put(g, 6, 9, 'o'); put(g, 5, 10, 'o')
    # sizzle/steam
    for (x, y) in [(2, 3), (3, 2), (4, 3), (11, 6), (12, 5)]: put(g, x, y, 'C')
    outline(g); save(g, 'w20.png')

def w21():
    """Dinner Bell — two gold bells with teal ribbons and ringing arcs."""
    g = blank()
    # small rear bell (upper right)
    for (x, y) in [(10, 4), (11, 4), (12, 4), (11, 3)]: put(g, x, y, 'Y')
    for y in range(5, 9):
        half = 1.2 + (y - 5) * 0.5
        for x in range(8, 16):
            if abs(x - 12) <= half: put(g, x, y, 'y' if x <= 12 else 'Y')
    for x in range(9, 15): put(g, x, 9, 'o')
    put(g, 12, 10, 'o'); put(g, 12, 11, 'Y')
    # big front bell
    for (x, y) in [(5, 4), (6, 4), (7, 4), (6, 3)]: put(g, x, y, 'Y')
    for y in range(5, 12):
        t = (y - 5) / 6.0
        half = 1.6 + 3.6 * (t ** 1.3)
        for x in range(1, 12):
            if abs(x - 6.2) <= half:
                col = 'Y'
                if x < 6.2 - half * 0.5 and y < 9: col = 'y'
                if x > 6.2 + half * 0.45 or y > 10: col = 'o'
                put(g, x, y, col)
    for x in range(2, 11): put(g, x, 12, 'Y' if x % 2 else 'y')
    for x in range(2, 11): put(g, x, 13, 'o')
    put(g, 6, 14, 'Y'); put(g, 5, 14, 'o'); put(g, 7, 14, 'o'); put(g, 6, 15, 'o')
    # teal ribbon bow on the big bell's loop
    for (x, y) in [(4, 4), (5, 5), (7, 5), (8, 4), (5, 6), (7, 6)]: put(g, x, y, 'T')
    put(g, 6, 5, 't'); put(g, 5, 5, 't'); put(g, 9, 3, 't')
    # ringing arcs to the right
    for (x, y) in [(14, 11), (15, 12), (14, 13), (13, 14), (15, 14)]: put(g, x, y, 'C')
    for (x, y) in [(14, 12), (15, 13)]: put(g, x, y, 'c')
    outline(g); save(g, 'w21.png')


# ----------------------------------------------------------------------------
# Preview sheet (not shipped in the zip; package_web.py excludes *-preview.png)
# ----------------------------------------------------------------------------
def _font(size, bold=False):
    names = ['DejaVuSans-Bold.ttf', 'DejaVuSans.ttf'] if bold else ['DejaVuSans.ttf']
    for d in ('/usr/share/fonts/truetype/dejavu', '/usr/share/fonts/TTF', '/usr/share/fonts/noto'):
        for n in names:
            p = os.path.join(d, n)
            if os.path.exists(p):
                try: return ImageFont.truetype(p, size)
                except Exception: pass
    return ImageFont.load_default()

def build_preview():
    data = [
        ('w18.png', 'Bass Cannon', '1 fat explosive sub shot', '26 coins'),
        ('w19.png', 'Needle Storm', '3 piercing needles', '24 coins'),
        ('w20.png', 'Frying Pan', 'long-reach melee clang', '26 coins'),
        ('w21.png', 'Dinner Bell', '2 returning bells', '24 coins'),
    ]
    W, H = 1240, 360
    im = Image.new('RGBA', (W, H), (24, 26, 32, 255))
    d = ImageDraw.Draw(im)
    d.text((40, 28), 'PAW & BONE', font=_font(34, True), fill=(244, 229, 196, 255))
    d.text((300, 39), 'SUPPLY PASS 3  ·  w18–w21', font=_font(18, True), fill=(92, 214, 190, 255))
    d.text((40, 82), 'Four original 16x16 pixel icons: a purple subwoofer, silver needles, a skillet with a sunny egg, and a pair of dinner bells.', font=_font(14), fill=(178, 188, 198, 255))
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
    d.text((40, 340), 'Original pixel art for Paw & Bone. Generated by web/assets/weapons/weapons-gen-v18.py (Pillow only).', font=_font(12), fill=(120, 128, 140, 255))
    im.convert('RGB').save(os.path.join(HERE, 'weapons-v13-preview.png'))
    print('wrote weapons-v13-preview.png', im.size)

if __name__ == '__main__':
    w18(); w19(); w20(); w21(); build_preview()
