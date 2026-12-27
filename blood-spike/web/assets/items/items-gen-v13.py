#!/usr/bin/env python3
"""Paw & Bone — v0.13 blessing icons: warmmilk.png (Warm Milk), magnet.png
(Magnet Paws), fury.png (Fury), glasscannon.png (Glass Cannon). Original 24x24
pixel art in the item-icon palette."""
from PIL import Image, ImageDraw, ImageFont
import os, math

HERE = os.path.dirname(os.path.abspath(__file__))
N = 24
PAL = {
    'K': (20, 27, 27, 255), 'W': (250, 246, 236, 255), 'w': (255, 255, 255, 255),
    'Y': (247, 210, 88, 255), 'y': (255, 232, 158, 255), 'o': (176, 124, 44, 255),
    'O': (255, 173, 93, 255), 'E': (255, 236, 170, 255),
    'T': (46, 184, 168, 255), 't': (124, 232, 212, 255), 'D': (16, 84, 92, 255),
    'C': (196, 250, 242, 255), 'c': (124, 232, 212, 255),
    'g': (121, 135, 142, 255), 'G': (76, 86, 98, 255), 'm': (242, 234, 241, 255), 'M': (171, 194, 188, 255),
    'R': (209, 75, 52, 255), 'r': (150, 62, 48, 255),
    'B': (94, 152, 230, 255), 'b': (52, 96, 160, 255),
    'P': (242, 112, 158, 255), 'p': (255, 182, 206, 255), 'v': (150, 56, 108, 255),
    'F': (255, 112, 52, 255), 'f': (255, 190, 74, 255),
}

def blank(): return [['.'] * N for _ in range(N)]
def put(g, x, y, ch):
    if 0 <= x < N and 0 <= y < N: g[int(y)][int(x)] = ch
def disc(g, cx, cy, r, ch):
    for y in range(N):
        for x in range(N):
            if math.hypot(x - cx, y - cy) <= r: put(g, x, y, ch)
def ellipse(g, cx, cy, rx, ry, ch):
    for y in range(N):
        for x in range(N):
            if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0: put(g, x, y, ch)
def line(g, x0, y0, x1, y1, ch, r=0):
    n = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 1
    for i in range(n + 1):
        t = i / n
        x = x0 + (x1 - x0) * t; y = y0 + (y1 - y0) * t
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1): put(g, x + dx, y + dy, ch)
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

def warmmilk():
    g = blank()
    # steam curls
    for (x, y) in [(8,6),(7,5),(7,4),(8,3),(9,2),(12,6),(11,5),(12,4),(13,3),(12,2),(16,6),(15,5),(16,4),(17,3),(16,2)]:
        put(g, x, y, 'w' if y % 2 else 'C')
    # saucer
    ellipse(g, 12, 19.2, 9.2, 2.8, 'K')
    ellipse(g, 12, 19.0, 8.7, 2.4, 'M')
    ellipse(g, 12, 18.9, 6.6, 1.7, 'm')
    for (x, y) in [(4,20),(5,21),(6,21),(7,22),(8,22),(9,22),(10,22),(11,22),(12,22),(13,22),(14,22),(15,22),(16,22),(17,21),(18,21),(19,20)]:
        put(g, x, y, 'Y' if x % 3 else 'y')
    # bowl body (trapezoid)
    for y in range(10, 19):
        t = (y - 10) / 8.0
        half = 6.6 - t * 2.2
        for x in range(N):
            if abs(x - 12) <= half:
                if y <= 11: col = 'D' if abs(x - 12) > half - 1 else 'T'
                else:
                    col = 'W'
                    if x > 14: col = 'M'
                    if x > 16: col = 'g'
                    if x < 8 and y > 14: col = 'M'
                    if y >= 17: col = 'M' if x >= 12 else 'g'
                put(g, x, y, col)
    # rim and milk
    ellipse(g, 12, 10.0, 6.6, 2.0, 'K')
    ellipse(g, 12, 9.8, 6.0, 1.5, 'W')
    ellipse(g, 12, 9.4, 5.2, 1.0, 'E')
    for (x, y) in [(9,9),(10,8),(13,9),(15,8)]: put(g, x, y, 'w')
    put(g, 7, 12, 'T'); put(g, 8, 12, 't'); put(g, 9, 12, 'T')
    # little gold paw on the bowl
    for (x, y) in [(11,15),(12,15),(11,16),(12,16),(10,14),(13,14),(9,15),(14,15)]:
        put(g, x, y, 'Y' if (x + y) % 2 else 'y')
    put(g, 12, 17, 'o'); put(g, 10, 17, 'o'); put(g, 13, 17, 'o')
    outline(g); save(g, 'warmmilk.png')

def magnet():
    g = blank()
    # horseshoe magnet: thick U, opening upward
    for y in range(N):
        for x in range(N):
            dx = x - 12.0; dy = y - 12.0
            d = math.hypot(dx, dy)
            if d <= 8.4 and d >= 4.2:
                if y >= 12 or x <= 8 or x >= 16:
                    col = 'R'
                    if dx < 0 and (y < 13 or x < 8): col = 'r'
                    put(g, x, y, col)
    # silver pole tips
    for y in range(3, 7):
        for x in list(range(4, 9)) + list(range(16, 21)):
            put(g, x, y, 'm' if y < 5 else 'M')
    for (x, y) in [(5,3),(6,3),(17,3),(18,3),(4,4),(19,4)]: put(g, x, y, 'w')
    # gold bands under the tips
    for x in list(range(4, 9)) + list(range(16, 21)):
        put(g, x, 7, 'Y'); put(g, x, 8, 'o')
    # little steel object (coin) being pulled in the gap
    disc(g, 12, 7.0, 2.0, 'K')
    disc(g, 12, 6.8, 1.6, 'Y')
    put(g, 11, 6, 'E'); put(g, 12, 6, 'E'); put(g, 12, 7, 'o'); put(g, 13, 7, 'o')
    # attraction ticks
    for (x, y) in [(11,11),(13,11),(10,12),(14,12)]: put(g, x, y, 'C')
    for (x, y) in [(3,11),(20,11),(2,13),(21,13)]: put(g, x, y, 'c')
    # sparkles
    for (x, y) in [(1,4),(2,3),(22,4),(21,3)]: put(g, x, y, 't')
    outline(g); save(g, 'magnet.png')

def fury():
    g = blank()
    # three flame tongues: main center + lower left/right
    # outer silhouette by rows
    rows = {
        3: (11, 13), 4: (10, 14), 5: (10, 14), 6: (9, 15), 7: (9, 15),
        8: (8, 16), 9: (7, 17), 10: (7, 17), 11: (6, 18), 12: (6, 18),
        13: (5, 19), 14: (5, 19), 15: (4, 20), 16: (4, 20), 17: (4, 20),
        18: (5, 19), 19: (6, 18), 20: (7, 17), 21: (9, 15),
    }
    for y, (a, b) in rows.items():
        for x in range(a, b + 1):
            put(g, x, y, 'F')
    # side tongues
    for (x, y) in [(4,10),(5,9),(4,11),(5,11),(6,10),(19,9),(20,10),(19,11),(18,10),(18,11)]:
        put(g, x, y, 'F')
    # inner hot body
    inner = {
        7: (11, 13), 8: (10, 14), 9: (9, 15), 10: (9, 15), 11: (8, 16), 12: (8, 16),
        13: (8, 16), 14: (8, 16), 15: (8, 16), 16: (8, 16), 17: (9, 15), 18: (9, 15),
        19: (10, 14), 20: (11, 13),
    }
    for y, (a, b) in inner.items():
        for x in range(a, b + 1):
            put(g, x, y, 'f')
    # hot core
    for y in range(13, 20):
        half = 2.0 - (y - 13) * 0.15
        for x in range(N):
            if abs(x - 12) <= half: put(g, x, y, 'E')
    for (x, y) in [(11,16),(12,17),(11,18),(13,16)]: put(g, x, y, 'w')
    # left and right hot streaks
    for (x, y) in [(7,12),(7,13),(8,13),(8,14),(16,12),(17,12),(16,13),(17,13)]: put(g, x, y, 'Y')
    # eyes: fierce little white wedges
    for (x, y) in [(10,11),(11,11),(10,12),(13,11),(14,11),(13,12)]: put(g, x, y, 'W')
    put(g, 11, 12, 'K'); put(g, 13, 12, 'K')
    # embers
    for (x, y) in [(8,3),(9,2),(16,3),(15,2),(3,6),(20,7)]: put(g, x, y, 'Y')
    put(g, 9, 2, 'w'); put(g, 16, 3, 'E')
    outline(g); save(g, 'fury.png')

def glasscannon():
    g = blank()
    # heart lobes
    disc(g, 8.0, 8.2, 4.0, 'P')
    disc(g, 16.0, 8.2, 4.0, 'P')
    # lower heart rows
    rows = {11: (4, 20), 12: (4, 20), 13: (5, 19), 14: (6, 18), 15: (7, 17), 16: (8, 16), 17: (9, 15), 18: (10, 14), 19: (11, 13), 20: (12, 12), 21: (12, 12)}
    for y, (a, b) in rows.items():
        for x in range(a, b + 1): put(g, x, y, 'P')
    # darker underside
    for (x, y) in [(10,15),(11,15),(12,15),(13,15),(14,15),(10,16),(11,16),(12,16),(13,16),(14,16),(11,17),(12,17),(13,17),(12,18),(12,19),(13,19),(14,18),(13,18),(12,20),(11,18)]:
        put(g, x, y, 'v')
    for (x, y) in [(13,17),(14,17),(14,18),(13,19),(14,16),(15,16)]: put(g, x, y, 'r')
    # glass highlights
    for (x, y) in [(5,7),(6,6),(7,6),(8,6),(6,7),(5,8),(17,6),(18,7),(19,8),(9,12),(8,13),(7,14),(8,14),(9,13)]:
        put(g, x, y, 'p')
    for (x, y) in [(5,6),(6,5),(7,5),(18,5),(19,6),(20,7),(9,14),(8,15)]: put(g, x, y, 'w')
    for (x, y) in [(12,13),(13,13),(11,14),(12,14),(13,14),(12,15),(11,16),(10,17),(11,17),(10,18)]: put(g, x, y, 'C')
    # jagged crack
    crack = [(12,4),(12,5),(13,6),(12,7),(11,8),(12,9),(13,10),(12,11),(11,12),(12,13),(13,14),(12,15),(11,16),(12,17),(12,18),(13,19),(12,20),(12,21)]
    for (x, y) in crack: put(g, x, y, 'K')
    for (x, y) in [(11,6),(14,10),(11,13),(14,15),(11,17)]: put(g, x, y, 'w')
    # gold spark / power burst at upper right
    for (x, y) in [(20,3),(21,4),(22,4),(20,5),(21,5),(22,6),(19,5),(23,5)]: put(g, x, y, 'Y' if (x + y) % 2 else 'E')
    for (x, y) in [(2,4),(3,3),(1,5),(2,5)]: put(g, x, y, 'y')
    # small gold base glint
    for (x, y) in [(9,20),(15,20),(10,21),(14,21)]: put(g, x, y, 'Y')
    outline(g); save(g, 'glasscannon.png')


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
        ('warmmilk.png', 'Warm Milk', ['Heal 2 hearts right away']),
        ('magnet.png', 'Magnet Paws', ['+20px pickup reach', '(cap +60px)']),
        ('fury.png', 'Fury', ['Under half HP:', '+25% fire rate', '+15% move speed']),
        ('glasscannon.png', 'Glass Cannon', ['+2 damage, fatter shots', '-1 max heart']),
    ]
    W, H = 1240, 330
    im = Image.new('RGBA', (W, H), (24, 26, 32, 255))
    d = ImageDraw.Draw(im)
    d.text((40, 24), 'PAW & BONE', font=_font(32, True), fill=(244, 229, 196, 255))
    d.text((292, 34), 'BLESSING POOL 8 → 12  ·  common supply', font=_font(18, True), fill=(92, 214, 190, 255))
    d.text((40, 74), 'Four original 24x24 icons. They join the shared altar pool (1–12); the risk-4 guarantee still picks from the original rare 4–8 set.', font=_font(13), fill=(178, 188, 198, 255))
    cw, ch = 280, 200
    for i, (f, name, lines) in enumerate(data):
        x = 40 + i * (cw + 20); y = 108
        d.rounded_rectangle([x, y, x + cw, y + ch], 10, fill=(34, 37, 45, 255), outline=(70, 76, 90, 255))
        icon = Image.open(os.path.join(HERE, f)).convert('RGBA')
        big = icon.resize((icon.width * 4, icon.height * 4), Image.NEAREST)
        im.alpha_composite(big, (x + 14, y + 30))
        d.text((x + 122, y + 34), name, font=_font(18, True), fill=(250, 244, 232, 255))
        for j, line in enumerate(lines):
            d.text((x + 122, y + 66 + j * 18), line, font=_font(11), fill=(160, 220, 210, 255))
        d.text((x + 122, y + 134), 'common blessing', font=_font(11, True), fill=(247, 210, 88, 255))
        d.text((x + 14, y + 166), f, font=_font(11), fill=(130, 140, 150, 255))
    d.text((40, 314), 'Original pixel art for Paw & Bone. Generated by web/assets/items/items-gen-v13.py (Pillow only).', font=_font(11), fill=(120, 128, 140, 255))
    im.convert('RGB').save(os.path.join(HERE, 'blessings-v13-preview.png'))
    print('wrote blessings-v13-preview.png', im.size)

if __name__ == '__main__':
    warmmilk(); magnet(); fury(); glasscannon(); build_preview()
