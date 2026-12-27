#!/usr/bin/env python3
"""Paw & Bone — v0.12 blessing icons: bell.png (Lucky Bell) and hawkeye.png
(Hawk Eye). Original 24x24 pixel art in the item-icon palette."""
from PIL import Image
import os, math

HERE = os.path.dirname(os.path.abspath(__file__))
N = 24
PAL = {
    'K': (20, 27, 27, 255), 'W': (250, 246, 236, 255), 'w': (255, 255, 255, 255),
    'Y': (247, 210, 88, 255), 'y': (255, 232, 158, 255), 'o': (176, 124, 44, 255),
    'O': (255, 173, 93, 255), 'E': (255, 236, 170, 255),
    'T': (46, 184, 168, 255), 't': (124, 232, 212, 255), 'D': (16, 84, 92, 255),
    'g': (121, 135, 142, 255), 'm': (242, 234, 241, 255), 'M': (171, 194, 188, 255),
    'R': (209, 75, 52, 255),
}

def blank(): return [['.'] * N for _ in range(N)]
def put(g, x, y, ch):
    if 0 <= x < N and 0 <= y < N: g[int(y)][int(x)] = ch
def disc(g, cx, cy, r, ch):
    for y in range(N):
        for x in range(N):
            if math.hypot(x - cx, y - cy) <= r: put(g, x, y, ch)

def outline(g):
    add = []
    for y in range(N):
        for x in range(N):
            if g[y][x] == '.':
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < N and 0 <= ny < N and g[ny][nx] != '.':
                        add.append((x, y)); break
    for x, y in add: put(g, x, y, 'K')

def save(g, name):
    im = Image.new('RGBA', (N, N), (0, 0, 0, 0))
    for y in range(N):
        for x in range(N):
            if g[y][x] != '.': im.putpixel((x, y), PAL[g[y][x]])
    im.save(os.path.join(HERE, name)); print('wrote', name, im.size)

def bell():
    g = blank()
    # teal ribbon bow at the top
    for (x, y) in [(9,4),(8,5),(8,6),(10,6),(14,4),(15,5),(15,6),(13,6),(11,5),(12,5),(11,6),(12,6)]:
        put(g, x, y, 'T' if (x + y) % 2 else 't')
    put(g, 9, 3, 't'); put(g, 15, 3, 't'); put(g, 11, 4, 'D'); put(g, 13, 4, 'D'); put(g, 12, 7, 'D')
    # top loop
    for (x, y) in [(11,7),(12,7),(13,7),(10,8),(14,8),(10,9),(14,9)]:
        put(g, x, y, 'Y')
    # bell dome: rows y=9..18, widening downward
    for y in range(9, 19):
        t = (y - 9) / 9.0
        half = 3.0 + 4.6 * (t ** 1.5)
        for x in range(N):
            if abs(x - 12) <= half:
                # shade: light upper-left, mid body, deeper right/bottom
                col = 'Y'
                if (x - 12) < -half * 0.35 and y < 14: col = 'y'
                if (x - 12) > half * 0.45 or y > 16: col = 'o'
                put(g, x, y, col)
    # highlight stripe
    for (x, y) in [(9,10),(9,11),(10,10),(9,12),(10,9)]: put(g, x, y, 'E')
    # rim
    for x in range(5, 20):
        put(g, x, 18, 'Y' if x % 2 else 'y')
        put(g, x, 19, 'o')
    # clapper
    disc(g, 12, 20.5, 2.0, 'Y'); put(g, 11, 20, 'y'); put(g, 13, 21, 'o'); put(g, 12, 22, 'o')
    # glint
    put(g, 10, 11, 'w'); put(g, 9, 11, 'w')
    outline(g); save(g, 'bell.png')

def hawkeye():
    g = blank()
    # Eye almond shape: sclera between two arcs.
    for x in range(2, 22):
        t = (x - 2) / 19.0
        half = 1.0 + 5.0 * math.sin(math.pi * t)
        cy = 12.0
        for y in range(N):
            d = abs(y - cy)
            if d <= half:
                col = 'W' if d < half - 1.2 else 'm'
                # teal shadow along the top lid
                if y < cy and d > half - 2.2: col = 'T'
                put(g, x, y, col)
    # corner lashes / wing tips
    for (x, y) in [(2,9),(1,8),(3,8),(21,9),(22,8),(20,8),(2,15),(1,16),(21,15),(22,16)]:
        put(g, x, y, 'T' if (x + y) % 2 else 'D')
    # iris
    for y in range(N):
        for x in range(N):
            d = math.hypot(x - 12, y - 12)
            if d <= 4.8:
                col = 'y' if (x - 12) + (y - 12) < -1.5 else 'Y'
                if d > 3.9: col = 'o'
                put(g, x, y, col)
    # pupil (3x3 block with rounded corners) and glint
    for (x, y) in [(11,11),(12,11),(13,11),(11,12),(12,12),(13,12),(11,13),(12,13),(13,13)]:
        put(g, x, y, 'K')
    put(g, 11, 11, 'w'); put(g, 10, 10, 'w'); put(g, 14, 14, 'o')
    # brow / temple feathers
    for (x, y) in [(5,5),(6,4),(7,3),(8,3),(15,4),(16,5),(17,6)]:
        put(g, x, y, 'D' if (x + y) % 2 else 'T')
    outline(g); save(g, 'hawkeye.png')


# Preview sheet (excluded from the shipped zip by the *-preview.png rule).
def build_preview():
    from PIL import ImageDraw, ImageFont
    def font(size, bold=False):
        names = ['DejaVuSans-Bold.ttf', 'DejaVuSans.ttf'] if bold else ['DejaVuSans.ttf']
        for d in ('/usr/share/fonts/truetype/dejavu', '/usr/share/fonts/TTF', '/usr/share/fonts/noto'):
            for n in names:
                p = os.path.join(d, n)
                if os.path.exists(p):
                    try: return ImageFont.truetype(p, size)
                    except Exception: pass
        return ImageFont.load_default()
    data = [('bell.png', 'Lucky Bell', 'Gain 2 shields; each absorbs the next hit.', 'rare altar'),
            ('hawkeye.png', 'Hawk Eye', '+15% projectile speed and +10% move speed.', 'rare altar')]
    W, H = 900, 300
    im = Image.new('RGBA', (W, H), (24, 26, 32, 255))
    d = ImageDraw.Draw(im)
    d.text((32, 24), 'PAW & BONE', font=font(30, True), fill=(244, 229, 196, 255))
    d.text((270, 36), 'BLESSING POOL 6 → 8', font=font(18, True), fill=(92, 214, 190, 255))
    d.text((32, 74), 'Two new 24x24 blessing icons. They join the rare altar pool (4–8) alongside Lucky Clover, Rapid Fire and Big Shot.', font=font(13), fill=(178, 188, 198, 255))
    for i, (f, name, desc, tag) in enumerate(data):
        x = 32 + i * 350; y = 112
        d.rounded_rectangle([x, y, x + 330, y + 150], 10, fill=(34, 37, 45, 255), outline=(70, 76, 90, 255))
        icon = Image.open(os.path.join(HERE, f)).convert('RGBA')
        im.alpha_composite(icon.resize((icon.width * 3, icon.height * 3), Image.NEAREST), (x + 16, y + 30))
        d.text((x + 104, y + 24), name, font=font(22, True), fill=(250, 244, 232, 255))
        d.text((x + 104, y + 54), tag, font=font(12, True), fill=(247, 210, 88, 255))
        # wrap desc
        words = desc.split(); line = ''; yy = y + 78
        for w in words:
            if len(line + ' ' + w) > 24:
                d.text((x + 104, yy), line, font=font(13), fill=(200, 208, 214, 255)); yy += 18; line = w
            else:
                line = (line + ' ' + w).strip()
        if line: d.text((x + 104, yy), line, font=font(13), fill=(200, 208, 214, 255))
    d.text((32, 278), 'Original pixel art for Paw & Bone. Generated by web/assets/items/items-gen-v12.py (Pillow only).', font=font(11), fill=(120, 128, 140, 255))
    im.convert('RGB').save(os.path.join(HERE, 'blessings-v12-preview.png'))
    print('wrote blessings-v12-preview.png', im.size)

if __name__ == '__main__':
    bell(); hawkeye(); build_preview()
