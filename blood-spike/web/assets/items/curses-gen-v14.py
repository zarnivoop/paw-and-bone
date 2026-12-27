#!/usr/bin/env python3
"""Paw & Bone — v0.14 curse icons: leadboots.png (Lead Boots) and
loosetrigger.png (Loose Trigger). Original 24x24 pixel art; also composes a
four-curse preview sheet with the existing panflute.png / mirror.png icons."""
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
    'R': (209, 75, 52, 255), 'r': (150, 62, 48, 255), 'F': (255, 112, 52, 255),
    'B': (122, 80, 46, 255), 'N': (78, 50, 34, 255), 'b': (52, 96, 160, 255),
}

def blank(): return [['.'] * N for _ in range(N)]
def put(g, x, y, ch):
    if 0 <= x < N and 0 <= y < N: g[int(y)][int(x)] = ch
def disc(g, cx, cy, r, ch):
    for y in range(N):
        for x in range(N):
            if math.hypot(x - cx, y - cy) <= r: put(g, x, y, ch)
def line(g, x0, y0, x1, y1, ch, r=0):
    n = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 1
    for i in range(n + 1):
        t = i / n
        x = x0 + (x1 - x0) * t; y = y0 + (y1 - y0) * t
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1): put(g, x + dx, y + dy, ch)
def rect(g, x0, y0, x1, y1, ch):
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1): put(g, x, y, ch)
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

def leadboots():
    g = blank()
    # teal boot cuff at the top
    rect(g, 9, 4, 16, 5, 'T')
    for x in range(9, 17): put(g, x, 4, 't' if x < 14 else 'T')
    for x in range(9, 17): put(g, x, 6, 'D')
    put(g, 16, 4, 'D'); put(g, 16, 5, 'D')
    # iron shaft
    rect(g, 9, 6, 16, 14, 'G')
    rect(g, 9, 7, 10, 13, 'g')
    rect(g, 15, 7, 16, 13, 'M')
    put(g, 10, 12, 'm'); put(g, 10, 13, 'm')
    # plate seams and rivets
    for y in range(8, 14): put(g, 13, y, 'K')
    for (x, y) in [(11,8),(15,8),(11,12),(15,12)]: put(g, x, y, 'M')
    # gold buckle
    rect(g, 10, 9, 12, 10, 'Y'); put(g, 11, 9, 'K'); put(g, 11, 10, 'o'); put(g, 12, 10, 'o')
    # foot / steel toe
    rect(g, 4, 14, 16, 19, 'G')
    for y in range(14, 19):
        for x in range(4, 17):
            if y == 14: put(g, x, y, 'g')
            if y == 18 or y == 19: put(g, x, y, 'G')
    # rounded toe cap
    for (x, y) in [(3,15),(3,16),(4,14),(4,15),(4,16),(4,17),(5,14),(5,17),(6,18),(3,17)]:
        put(g, x, y, 'G')
    for (x, y) in [(4,15),(4,16),(5,15),(5,16),(6,15),(6,16),(7,15)]: put(g, x, y, 'M')
    for (x, y) in [(4,15),(5,15),(6,15)]: put(g, x, y, 'm')
    put(g, 3, 18, 'M'); put(g, 4, 18, 'M')
    # foot seams and toe studs
    for (x, y) in [(9,15),(9,16),(9,17),(13,15),(13,16),(13,17)]: put(g, x, y, 'K')
    for (x, y) in [(8,16),(11,16),(15,16),(11,18)]: put(g, x, y, 'M')
    # dark sole and steel heel
    for x in range(3, 18): put(g, x, 20, 'K')
    for x in range(4, 18): put(g, x, 21, 'G' if x < 14 else 'K')
    for (x, y) in [(14,19),(15,19),(16,19),(14,20),(15,20),(16,20)]: put(g, x, y, 'M')
    # lead weight chained to the ankle
    for (x, y) in [(17,12),(18,13),(18,14),(17,15)]: put(g, x, y, 'M' if (x + y) % 2 else 'm')
    disc(g, 19.2, 17.0, 3.1, 'K')
    disc(g, 19.2, 17.0, 2.7, 'G')
    disc(g, 18.6, 16.4, 1.5, 'g')
    put(g, 18, 16, 'm'); put(g, 18, 17, 'm'); put(g, 20, 19, 'M'); put(g, 21, 18, 'M'); put(g, 20, 18, 'g')
    put(g, 19, 18, 'Y'); put(g, 19, 19, 'o')
    # tiny weight highlight
    put(g, 18, 15, 'w')
    outline(g); save(g, 'leadboots.png')

def loosetrigger():
    g = blank()
    # brass trigger guard: U shape, opening upward
    for (x, y) in [(4,8),(4,9),(4,10),(5,7),(6,6),(18,6),(19,7),(20,8),(20,9),(20,10)]:
        put(g, x, y, 'Y')
    # long sides and bottom arc, 2-3px thick with shading
    for t in range(0, 181, 4):
        a = math.radians(t)
        for r in (6.2, 7.2):
            x = 12 + math.cos(a) * r; y = 16 + math.sin(a) * r
            put(g, x, y, 'Y' if r < 7 else 'o')
    for y in range(10, 17):
        put(g, 4, y, 'Y'); put(g, 5, y, 'o')
        put(g, 19, y, 'o'); put(g, 20, y, 'Y')
    for (x, y) in [(5,11),(5,12),(5,13),(5,14),(6,10),(6,11),(6,12),(6,13),(6,14),(7,15)]:
        put(g, x, y, 'y')
    # trigger: silver curved blade inside the guard
    for (x, y) in [(11,9),(12,9),(12,10),(12,11),(13,12),(13,13),(13,14),(14,15),(14,16),(13,17),(12,17)]:
        put(g, x, y, 'M')
    for (x, y) in [(12,10),(12,11),(13,12),(13,13),(14,14),(14,15),(13,16)]: put(g, x, y, 'm')
    # pivot pin
    disc(g, 11.2, 8.2, 1.5, 'K'); disc(g, 11.2, 8.2, 1.0, 'Y'); put(g, 11, 8, 'E')
    # firing hammer / pin at the top with a popped red-orange spring
    for (x, y) in [(8,4),(9,3),(10,3),(11,4),(12,4),(13,3),(14,2),(15,2),(16,3),(17,4),(16,5),(15,5),(14,6),(13,6)]:
        put(g, x, y, 'R' if (x + y) % 2 else 'F')
    for (x, y) in [(9,2),(10,2),(13,2),(14,1),(15,1)]: put(g, x, y, 'O')
    put(g, 10, 3, 'w'); put(g, 14, 2, 'E')
    # dark hammer block and pin
    rect(g, 10, 5, 14, 6, 'G'); put(g, 10, 5, 'g'); put(g, 14, 5, 'M'); put(g, 12, 7, 'M'); put(g, 12, 8, 'M')
    # spark / warning tick at top right
    for (x, y) in [(20,5),(21,4),(22,4),(21,3),(22,2)]: put(g, x, y, 'Y' if (x + y) % 2 else 'E')
    # small red warning glint left of guard
    for (x, y) in [(1,6),(2,5),(2,7),(3,6)]: put(g, x, y, 'R')
    outline(g); save(g, 'loosetrigger.png')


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
        ('panflute.png', 'Haunted Pan Flute', ['Monsters notice you', 'from farther away']),
        ('mirror.png', 'Cursed Mirror', ['Every 2.4s zaps nearby', 'guildmates for 1']),
        ('leadboots.png', 'Lead Boots', ['-15% move speed']),
        ('loosetrigger.png', 'Loose Trigger', ['+20% shot cooldown']),
    ]
    W, H = 1240, 330
    im = Image.new('RGBA', (W, H), (24, 26, 32, 255))
    d = ImageDraw.Draw(im)
    d.text((40, 24), 'PAW & BONE', font=_font(32, True), fill=(244, 229, 196, 255))
    d.text((292, 34), 'CURSE POOL 2 → 4', font=_font(18, True), fill=(92, 214, 190, 255))
    d.text((40, 74), 'Two new original 24x24 curse icons. Odd maps keep the original pair; even maps now offer Lead Boots and Loose Trigger.', font=_font(13), fill=(178, 188, 198, 255))
    cw, ch = 280, 200
    for i, (f, name, lines) in enumerate(data):
        x = 40 + i * (cw + 20); y = 108
        d.rounded_rectangle([x, y, x + cw, y + ch], 10, fill=(34, 37, 45, 255), outline=(70, 76, 90, 255))
        icon = Image.open(os.path.join(HERE, f)).convert('RGBA')
        big = icon.resize((icon.width * 4, icon.height * 4), Image.NEAREST)
        im.alpha_composite(big, (x + 14, y + 30))
        d.text((x + 122, y + 34), name, font=_font(16, True), fill=(250, 244, 232, 255))
        for j, line in enumerate(lines):
            d.text((x + 122, y + 64 + j * 17), line, font=_font(11), fill=(160, 220, 210, 255))
        tag = 'new in v0.14' if i >= 2 else 'original'
        d.text((x + 122, y + 126), tag, font=_font(11, True), fill=(247, 210, 88, 255) if i >= 2 else (150, 160, 172, 255))
        d.text((x + 14, y + 166), f, font=_font(11), fill=(130, 140, 150, 255))
    d.text((40, 314), 'Original pixel art for Paw & Bone. Generated by web/assets/items/curses-gen-v14.py (Pillow only).', font=_font(11), fill=(120, 128, 140, 255))
    im.convert('RGB').save(os.path.join(HERE, 'curses-v14-preview.png'))
    print('wrote curses-v14-preview.png', im.size)

if __name__ == '__main__':
    leadboots(); loosetrigger(); build_preview()
