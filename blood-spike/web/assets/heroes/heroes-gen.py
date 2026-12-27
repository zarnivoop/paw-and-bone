#!/usr/bin/env python3
"""
Paw & Bone — guild hero sprite generator (original pixel art).

Source of truth for the eight playable hero sheets in this folder:
  whiskers.png, marmalade.png, biscuit.png, mochi.png        (original four)
  pickle.png, tofu.png, bramble.png, pepper.png              (v0.15.0)
  (all 200x80, 10 cols x 4 rows of 20x20)
  heroes.json         manifest (cell/rows/columns/animations/palettes)
  heroes-preview.png  labelled contact sheet for all eight (8x)
  heroes-v15-preview.png  focused contact sheet for the four v0.15.0 heroes (10x)

Every pixel is hand-authored below as pixel-art rows (RLE tokens) and composed
from layered parts (head / torso / feet / tail / paws / FX) so that animation
poses stay consistent across frames.  The four facesets in the Ninja Adventure
pack (CC0) were used only as colour/personality reference; none of their pixels
are copied into these sheets.

Run:  python3 heroes-gen.py
      python3 heroes-gen.py --faces   (re-extract the four v0.15.0 faces from the
                                      retained 4x faceset contact sheet)
Deps: Pillow only.
"""
from PIL import Image, ImageDraw, ImageFont
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
CELL, COLS, ROWS = 20, 10, 4
SHEET_W, SHEET_H = CELL * COLS, CELL * ROWS
DIRS = ['down', 'left', 'right', 'up']
PREVIEW_SCALE = 8
EMPTY = '.' * CELL

# ----------------------------------------------------------------------------
# Pixel helpers
# ----------------------------------------------------------------------------
def rle(s, width=CELL):
    """Expand a run-length row: '3. K GG 12.' -> 20-char row. 'GG' = two G."""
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

def A(d):
    """{y: rle_row} -> {int y: 20-char row}."""
    return {int(y): rle(s) for y, s in d.items()}

def pix(pairs):
    """Sparse art from (x, y, char) tuples -> {y: 20-char row}."""
    rows = {}
    for x, y, ch in pairs:
        r = rows.setdefault(y, ['.'] * CELL)
        r[x] = ch
    return {y: ''.join(r) for y, r in rows.items()}

def mirror_art(art):
    return {y: row[::-1] for y, row in art.items()}

def overlay(base, patch):
    """Copy of base art with patch rows replacing base rows."""
    out = dict(base)
    out.update(patch)
    return out

def blit(canvas, art, dx=0, dy=0):
    for y, row in art.items():
        yy = y + dy
        if not (0 <= yy < CELL):
            continue
        for x, ch in enumerate(row):
            if ch == '.':
                continue
            xx = x + dx
            if 0 <= xx < CELL:
                canvas[yy][xx] = ch

def compose(layers):
    canvas = [list(EMPTY) for _ in range(CELL)]
    for art, dx, dy in layers:
        blit(canvas, art, dx, dy)
    return canvas

def canvas_to_img(canvas, pal):
    im = Image.new('RGBA', (CELL, CELL), (0, 0, 0, 0))
    px = im.load()
    for y in range(CELL):
        for x in range(CELL):
            ch = canvas[y][x]
            if ch != '.':
                px[x, y] = pal[ch]
    return im

def mirror_canvas(canvas):
    return [row[::-1] for row in canvas]

def clamp_prop(art, dx, dy):
    """Clamp a prop layer offset so its pixels stay inside the 1px cell margin.

    Props follow the body's breath/lunge offsets, but a 1px lean must never
    push a prop off the 20x20 cell (validation requires a 1px clear margin).
    """
    minx = miny = 99
    maxx = maxy = -1
    for y, row in art.items():
        for x, ch in enumerate(row):
            if ch != '.':
                minx = min(minx, x); maxx = max(maxx, x)
                miny = min(miny, y); maxy = max(maxy, y)
    if maxx < 0:
        return 0, 0
    dx = max(1 - minx, min(18 - maxx, dx))
    dy = max(1 - miny, min(18 - maxy, dy))
    return dx, dy

# ----------------------------------------------------------------------------
# Palettes (hand-picked, based on the four Ninja Adventure facesets + guild teal)
# ----------------------------------------------------------------------------
SHARED = {
    '.': (0, 0, 0, 0),
    'K': (20, 27, 27, 255),       # dark outline
    'E': (20, 27, 27, 255),       # eyes
    'W': (250, 246, 236, 255),    # bright glint / white
    'T': (46, 184, 168, 255),     # guild teal
    't': (124, 232, 212, 255),    # guild teal light
    'd': (24, 120, 122, 255),     # guild teal shadow
    'Y': (247, 210, 88, 255),     # guild tag gold
    'y': (176, 124, 44, 255),     # guild tag shade
    'S': (255, 248, 224, 255),    # attack swipe cream
    's': (140, 236, 218, 255),    # attack swipe teal edge
    'P': (214, 92, 86, 255),      # mouth / tongue
    'C': (250, 240, 214, 255),    # whisker cream
}

PALS = {
    'whiskers': {**SHARED,
        'G': (241, 196, 113, 255), 'L': (250, 224, 154, 255), 'D': (215, 139, 74, 255),
        'R': (184, 100, 52, 255),      # ear inner / warm brown
        'N': (226, 120, 96, 255),      # pink nose
        'B': (52, 36, 32, 255), 'm': (98, 66, 48, 255),   # moustache dark + highlight
        'F': (250, 240, 210, 255), 'f': (215, 139, 74, 255),
    },
    'marmalade': {**SHARED,
        'G': (239, 145, 79, 255), 'L': (250, 190, 124, 255), 'D': (199, 100, 50, 255),
        'R': (209, 75, 52, 255),       # red-orange ear tips / forehead stripe
        'F': (242, 234, 241, 255), 'f': (168, 180, 194, 255),   # white muzzle / cool shadow
        'N': (226, 120, 132, 255),
    },
    'biscuit': {**SHARED,
        'G': (239, 145, 79, 255), 'L': (250, 190, 124, 255), 'D': (196, 96, 50, 255),
        'R': (209, 75, 52, 255),       # red-brown floppy ears / muzzle
        'r': (143, 62, 86, 255),       # plum ear/muzzle shadow
        'N': (54, 38, 42, 255),        # dark nose
    },
    'mochi': {**SHARED,
        'G': (242, 234, 241, 255), 'L': (255, 250, 252, 255), 'D': (196, 180, 200, 255),
        'R': (211, 162, 192, 255), 'r': (165, 96, 139, 255), 'p': (234, 196, 218, 255),
        'N': (104, 58, 80, 255), 'P': (236, 128, 150, 255),
    },
    'pickle': {**SHARED,
        'G': (78, 102, 88, 255),      # charcoal-green fur
        'L': (124, 158, 128, 255),    # sage highlight
        'D': (46, 64, 58, 255),       # deep green shadow
        'R': (112, 90, 168, 255),     # violet ear inner
        'r': (70, 56, 112, 255),      # violet shadow
        'N': (232, 150, 160, 255),    # pink nose
        'P': (214, 92, 86, 255),      # tongue
        'A': (167, 139, 250, 255),    # scout accent purple
        'a': (110, 84, 196, 255),     # accent shade
        'e': (255, 226, 128, 255),    # amber eye highlight
    },
    'tofu': {**SHARED,
        'G': (246, 240, 226, 255),    # warm cream fur
        'L': (255, 252, 242, 255),    # highlight
        'D': (202, 196, 184, 255),    # warm shadow
        'R': (222, 188, 176, 255),    # rose ear inner
        'r': (166, 144, 140, 255),    # grey-rose ear shade
        'N': (234, 148, 150, 255),    # rose nose
        'P': (228, 128, 142, 255),    # mouth
        'A': (95, 212, 196, 255),     # medic accent teal
        'a': (52, 150, 148, 255),     # accent shade
        'H': (122, 190, 122, 255),    # herb green
        'h': (74, 134, 88, 255),      # herb shade
        'n': (255, 255, 255, 255),    # medic cross
    },
    'bramble': {**SHARED,
        'G': (104, 120, 116, 255),    # dark green-grey fur
        'L': (150, 168, 162, 255),    # shaggy highlight
        'D': (62, 76, 76, 255),       # deep shadow
        'R': (48, 62, 62, 255),       # floppy ear shade
        'r': (80, 96, 96, 255),       # ear highlight
        'N': (30, 38, 38, 255),       # dark nose
        'P': (214, 92, 86, 255),      # tongue
        'A': (244, 114, 182, 255),    # watch accent pink
        'a': (176, 70, 132, 255),     # accent shade
        'e': (255, 236, 168, 255),    # lantern light
    },
    'pepper': {**SHARED,
        'G': (196, 132, 82, 255),     # warm spaniel brown
        'L': (230, 174, 112, 255),    # light brown highlight
        'D': (148, 94, 56, 255),      # brown shadow
        'R': (124, 76, 46, 255),      # dark brown floppy ears
        'r': (92, 56, 36, 255),       # ear shadow
        'N': (48, 34, 30, 255),       # dark nose
        'P': (226, 110, 112, 255),    # tongue
        'F': (250, 244, 230, 255),    # white fur (muzzle/paws/chest)
        'f': (206, 196, 180, 255),    # white fur shadow
        'A': (255, 159, 67, 255),     # courier accent orange
        'a': (196, 106, 36, 255),     # accent shade
        'e': (255, 244, 214, 255),    # envelope cream
    },
}

# ============================================================================
# DOWN (front view) art
# ============================================================================
# ---- Whiskers ----
W_HEAD_D = A({
    2: "5. K 8. K 5.",
    3: "4. K R K 6. K R K 4.",
    4: "3. K R D K 6. K D R K 3.",
    5: "4. K 10G K 4.",
    6: "3. K GG W E GGGG W E GG K 3.",
    7: "3. K GG EE G GG G EE GG K 3.",
    8: "4. K 4G NN 4G K 4.",
    9: "2. CC K GGGG DD GGGG K CC 2.",
    10: "4. K Bm G BBBB G mB K 4.",
    11: "2. CC K mBBBBBBBBm K CC 2.",
    12: "5. K GL GGGG DD K 5.",
})
W_HEAD_D_STRIKE = A({
    5: "4. K KK 6G KK K 4.",
    6: "3. K GG W E GGGG W E GG K 3.",
    7: "3. K GG EE G GG G EE GG K 3.",
})
W_HEAD_D_HURT = A({
    6: "3. K GG K 6G K GG K 3.",
    7: "3. K GGG K 4G K GGG K 3.",
    10: "4. K Bm G BBBB G mB K 4.",
    11: "2. CC K mBBBBBBBBm K CC 2.",
})

# ---- Marmalade ----
M_HEAD_D = A({
    2: "5. K 8. K 5.",
    3: "4. K R K 6. K R K 4.",
    4: "3. K R D K 6. K D R K 3.",
    5: "4. K 4G RR 4G K 4.",
    6: "3. K GL W E GGGG W E GG K 3.",
    7: "3. K GG EE G GG G EE GG K 3.",
    8: "3. K GG EE F NN F EE GG K 3.",
    9: "2. CC K GG 6F GG K CC 2.",
    10: "2. CC K GG F K 2F K F GG K CC 2.",
    11: "2. CC K GG 2F 2K 2F GG K CC 2.",
    12: "5. K G 6F G K 5.",
})
M_HEAD_D_STRIKE = A({
    5: "4. K KK GG RR GG KK K 4.",
    6: "3. K GG W E GGGG W E GG K 3.",
    7: "3. K GG EE G GG G EE GG K 3.",
})
M_HEAD_D_WINK = A({
    6: "3. K GL W E 8G K 3.",
    7: "3. K GG EE GGGG KK GG K 3.",
})
M_HEAD_D_HURT = A({
    6: "3. K GG K 6G K GG K 3.",
    7: "3. K GGG K 4G K GGG K 3.",
    10: "2. CC K GG F K PP K F GG K CC 2.",
    11: "2. CC K GG 6F GG K CC 2.",
})

# ---- Biscuit ----
B_HEAD_D = A({
    3: "...KK.KKKKKKKK.KK...",
    4: "..KRRKGGGGGGGGKRRK..",
    5: "..KRrGLGGGGGGGGrRK..",
    6: "..KRrGWEGGGGWEGrRK..",
    7: "..KRrGEEGGGGEEGrRK..",
    8: "..KRrGGGRNNRGGGrRK..",
    9: "2. K R r GG 6R GG r R K 2.",
    10: "4. K GG R KKKK R GG K 4.",
    11: "4. K GG RR PP RR GG K 4.",
    12: "5. K GG 4R GG K 5.",
})
B_HEAD_D_STRIKE = A({
    5: "..KRrGKKGGGGKKGrRK..",
    6: "..KRrGWEGGGGWEGrRK..",
    7: "..KRrGEEGGGGEEGrRK..",
})
B_HEAD_D_HURT = A({
    6: "..KRrGKG" + "GGGG" + "GKG" + "rRK..",
    7: "..KRrGGK" + "GGGG" + "KGG" + "rRK..",
    10: "4. K GG R KKKK R GG K 4.",
    11: "4. K GG RR PP RR GG K 4.",
})

# ---- Mochi ----
H_HEAD_D = A({
    2: "5. K 8. K 5.",
    3: "4. K r K 6. K r K 4.",
    4: "3. K R r R K 4. K R r R K 3.",
    5: "4. K 10G K 4.",
    6: "3. K GL W E GGGG W E GG K 3.",
    7: "3. K GG EE G GG G EE GG K 3.",
    8: "4. K 4G NN 4G K 4.",
    9: "4. K GGGG DD GGGG K 4.",
    10: "4. K GGG K PP K GGG K 4.",
    11: "4. K GGG K PP K GGG K 4.",
    12: "5. K GL GGGG DD K 5.",
})
H_HEAD_D_STRIKE = A({
    5: "4. K KK 6G KK K 4.",
    6: "3. K GL W E GGGG W E GG K 3.",
    7: "3. K GG EE G GG G EE GG K 3.",
})
H_HEAD_D_HURT = A({
    6: "3. K GG K 6G K GG K 3.",
    7: "3. K GGG K 4G K GGG K 3.",
    10: "4. K GGG K PP K GGG K 4.",
    11: "4. K GGG K PP K GGG K 4.",
})

# ---- Torsos (10 wide, x5..14; guild neckerchief band 12 wide at y13) ----
W_TORSO_D = A({
    13: "4. K t 8T d K 4.",
    14: "5. K GG t YY d GG K 5.",
    15: "5. K GL t Y y d G D K 5.",
    16: "5. K GL 4G DD K 5.",
})
M_TORSO_D = W_TORSO_D
B_TORSO_D = W_TORSO_D
H_TORSO_D = A({
    13: "4. K t 8T d K 4.",
    14: "5. K RR t YY d RR K 5.",
    15: "5. K Rp t Y y d R r K 5.",
    16: "5. K Rp 4R 2r K 5.",
})

# ---- Feet ----
W_FOOT_L_D = A({16: "5. K GG K 11.", 17: "4. K GGG K 11.", 18: "5. KKK 12."})
W_FOOT_R_D = A({16: "11. K GG K 5.", 17: "11. K GGG K 4.", 18: "12. KKK 5."})
M_FOOT_L_D = A({16: "5. K FF K 11.", 17: "4. K FFf K 11.", 18: "5. KKK 12."})
M_FOOT_R_D = A({16: "11. K FF K 5.", 17: "11. K fFF K 4.", 18: "12. KKK 5."})
B_FOOT_L_D = A({16: "5. K GG K 11.", 17: "4. K GGG K 11.", 18: "5. KKK 12."})
B_FOOT_R_D = A({16: "11. K GG K 5.", 17: "11. K GGG K 4.", 18: "12. KKK 5."})
H_FOOT_L_D = A({16: "5. K RR K 11.", 17: "4. K RRp K 11.", 18: "5. KKK 12."})
H_FOOT_R_D = A({16: "11. K RR K 5.", 17: "11. K pRR K 4.", 18: "12. KKK 5."})

# ---- Tails (behind body; x15..18) ----
W_TAIL_D = {
    'a': A({12: "15. K DG K 1.", 13: "16. GG K 1.", 14: "15. GGG K 1.", 15: "15. GGG K 1.", 16: "15. GGG K 1.", 17: "16. GG K 1.", 18: "16. KKK 1."}),
    'b': A({12: "15. K GG K 1.", 13: "16. GG K 1.", 14: "15. GGG K 1.", 15: "15. GGG K 1.", 16: "15. GGG K 1.", 17: "16. GG K 1.", 18: "16. KKK 1."}),
    'c': A({13: "15. K DG K 1.", 14: "15. GGG K 1.", 15: "15. GGG K 1.", 16: "15. GGG K 1.", 17: "16. GG K 1.", 18: "16. KKK 1."}),
}
M_TAIL_D = {
    'a': A({12: "15. K RR K 1.", 13: "16. GG K 1.", 14: "15. GGG K 1.", 15: "15. GGG K 1.", 16: "15. GGG K 1.", 17: "16. GG K 1.", 18: "16. KKK 1."}),
    'b': A({12: "15. K GG K 1.", 13: "16. GG K 1.", 14: "15. GGG K 1.", 15: "15. GGG K 1.", 16: "15. GGG K 1.", 17: "16. GG K 1.", 18: "16. KKK 1."}),
    'c': A({13: "15. K RR K 1.", 14: "15. GGG K 1.", 15: "15. GGG K 1.", 16: "15. GGG K 1.", 17: "16. GG K 1.", 18: "16. KKK 1."}),
}
B_TAIL_D = {
    'a': A({14: "15. K RR K 1.", 15: "16. RG K 1.", 16: "15. GGG K 1.", 17: "16. KK K 1.", 18: "16. KKK 1."}),
    'b': A({13: "15. K RR K 1.", 14: "16. RG K 1.", 15: "15. GGG K 1.", 16: "15. GGG K 1.", 17: "16. KK K 1.", 18: "16. KKK 1."}),
    'c': A({14: "16. RR K 1.", 15: "15. K RG K 1.", 16: "15. GGG K 1.", 17: "16. KK K 1.", 18: "16. KKK 1."}),
}
H_TAIL_D = {
    'a': A({12: "15. K GG K 1.", 13: "16. RR K 1.", 14: "15. RRR K 1.", 15: "15. RRR K 1.", 16: "15. RRR K 1.", 17: "16. RR K 1.", 18: "16. KKK 1."}),
    'b': A({12: "15. K RR K 1.", 13: "16. RR K 1.", 14: "15. RRR K 1.", 15: "15. RRR K 1.", 16: "15. RRR K 1.", 17: "16. RR K 1.", 18: "16. KKK 1."}),
    'c': A({13: "15. K GG K 1.", 14: "15. RRR K 1.", 15: "15. RRR K 1.", 16: "15. RRR K 1.", 17: "16. RR K 1.", 18: "16. KKK 1."}),
}

# ---- Raised paws for the down-view windup (drawn in front of the torso) ----
def down_raised_paws(base, hi):
    # left paw at x1..4, right paw mirrored
    l = A({
        12: "2. KK 16.",
        13: "2. K " + base + base + " 15.",
        14: "2. K " + base + hi + " 15.",
        15: "2. KKK 15.",
    })
    r = A({
        12: "16. KK 2.",
        13: "15. " + base + base + " K 2.",
        14: "15. " + hi + base + " K 2.",
        15: "15. KKK 2.",
    })
    return l, r

# ---- Attack slash FX (down: three diagonal claw streaks in front) ----
DOWN_SLASH = pix(
    [(4, 13, 's'), (8, 13, 's'), (12, 13, 's')] +
    [(5, 14, 'S'), (9, 14, 'S'), (13, 14, 'S')] +
    [(6, 15, 'S'), (10, 15, 'S'), (14, 15, 'S'), (3, 14, 's'), (7, 14, 's'), (11, 14, 's'), (15, 14, 's')] +
    [(7, 16, 's'), (11, 16, 's'), (15, 16, 's')]
)
# ---- Hurt impact ticks ----
HURT_TICKS = pix(
    [(1, 6, 'S'), (18, 6, 'S'), (1, 7, 'S'), (18, 7, 'S'), (2, 8, 's'), (17, 8, 's')]
)

# ---- Hero assembly (down) ----
DOWN_ART = {
    'whiskers': dict(
        head=W_HEAD_D,
        expr={'strike': W_HEAD_D_STRIKE, 'hurt': W_HEAD_D_HURT},
        torso=W_TORSO_D, foot_l=W_FOOT_L_D, foot_r=W_FOOT_R_D, tails=W_TAIL_D,
        paw_l=down_raised_paws('G', 'L')[0], paw_r=down_raised_paws('G', 'L')[1],
        slash=DOWN_SLASH, hurt_fx=HURT_TICKS,
    ),
    'marmalade': dict(
        head=M_HEAD_D,
        expr={'strike': M_HEAD_D_STRIKE, 'hurt': M_HEAD_D_HURT, 'wink': M_HEAD_D_WINK},
        torso=M_TORSO_D, foot_l=M_FOOT_L_D, foot_r=M_FOOT_R_D, tails=M_TAIL_D,
        paw_l=down_raised_paws('G', 'L')[0], paw_r=down_raised_paws('G', 'L')[1],
        slash=DOWN_SLASH, hurt_fx=HURT_TICKS,
    ),
    'biscuit': dict(
        head=B_HEAD_D,
        expr={'strike': B_HEAD_D_STRIKE, 'hurt': B_HEAD_D_HURT},
        torso=B_TORSO_D, foot_l=B_FOOT_L_D, foot_r=B_FOOT_R_D, tails=B_TAIL_D,
        paw_l=down_raised_paws('G', 'L')[0], paw_r=down_raised_paws('G', 'L')[1],
        slash=DOWN_SLASH, hurt_fx=HURT_TICKS,
    ),
    'mochi': dict(
        head=H_HEAD_D,
        expr={'strike': H_HEAD_D_STRIKE, 'hurt': H_HEAD_D_HURT},
        torso=H_TORSO_D, foot_l=H_FOOT_L_D, foot_r=H_FOOT_R_D, tails=H_TAIL_D,
        paw_l=down_raised_paws('R', 'p')[0], paw_r=down_raised_paws('R', 'p')[1],
        slash=DOWN_SLASH, hurt_fx=HURT_TICKS,
    ),
}

def hero_head(art, expr):
    h = art['head']
    if expr and expr in art['expr']:
        h = overlay(h, art['expr'][expr])
    return h

# ============================================================================
# SIDE (left-facing) art — the RIGHT row is the mirrored LEFT row
# ============================================================================
W_HEAD_L = A({
    2: "......K....K........",
    3: ".....KRK..KRK.......",
    4: "....KRDK.KDRK.......",
    5: "....K 9G K 5.",
    6: "3. K GL W E 6G K 5.",
    7: "3. K GG EE 6G K 5.",
    8: "2. K N 10G K 5.",
    9: "2. K m BBB 7G K 5.",
    10: "2. KK m BBBB 5G K 5.",
    11: "3. K DD 6G DD K 5.",
    12: "4. K 8G K 6.",
})
W_HEAD_L_STRIKE = A({
    5: "4. K KK 7G K 5.",
})
W_HEAD_L_HURT = A({
    6: "3. K GL 8G K 5.",
    7: "3. K GG KK 6G K 5.",
})

M_HEAD_L = A({
    2: "......K....K........",
    3: ".....KRK..KRK.......",
    4: "....KRDK.KDRK.......",
    5: "....K 4G RR 3G K 5.",
    6: "3. K GL W E 6G K 5.",
    7: "3. K GG EE 6G K 5.",
    8: "2. K N FFF G 6G K 5.",
    9: "2. K FFF K 7G K 5.",
    10: "2. KK 4F 6G K 5.",
    11: "3. K FF G 5G DD K 5.",
    12: "4. K 6F GG K 6.",
})
M_HEAD_L_STRIKE = A({
    5: "....K KK GG RR GGG K 5.",
})
M_HEAD_L_HURT = A({
    6: "3. K GL 8G K 5.",
    7: "3. K GG KK 6G K 5.",
})

B_HEAD_L = A({
    3: "..........KKKK......",
    4: ".....KKKKKRRRRK.....",
    5: "....KGGGGGRRRrK.....",
    6: "3. K GL W E 4G R r K 5.",
    7: "2. K N GG EE 4G R r K 5.",
    8: "2. K N RRRR 4G R r K 5.",
    9: "2. K G 4R 4G R r K 5.",
    10: "2. K 3R KK 2R 2G DD K 5.",
    11: "3. K 3R 2P R 2G DD K 5.",
    12: "4. K 3R 4G K 7.",
})
B_HEAD_L_STRIKE = A({
    5: "....K KK GGG RRR r K 5.",
})
B_HEAD_L_HURT = A({
    6: "3. K GL 6G R r K 5.",
    7: "2. K N GG KK 4G R r K 5.",
})

H_HEAD_L = A({
    2: "......K....K........",
    3: ".....KrK..KrK.......",
    4: "....KRrK.KrRK.......",
    5: "....K 6G RRR K 5.",
    6: "3. K GL W E 4G RR K 5.",
    7: "3. K GG EE 6G K 5.",
    8: "2. K N 10G K 5.",
    9: "2. K GGG K PP K 4G K 5.",
    10: "2. K GGG K PP K 4G K 5.",
    11: "3. K 8G DD K 5.",
    12: "4. K 7G DD K 5.",
})
H_HEAD_L_STRIKE = A({
    5: "....K KK 4G RRR K 5.",
})
H_HEAD_L_HURT = A({
    6: "3. K GL 6G RR K 5.",
    7: "3. K GG KK 6G K 5.",
})

# side expression "dead" (downed): closed eyes, open mouth/tongue where visible
W_HEAD_L_DEAD = A({
    6: "3. K GL 8G K 5.",
    7: "3. K GG KK 6G K 5.",
})
M_HEAD_L_DEAD = A({
    6: "3. K GL 8G K 5.",
    7: "3. K GG KK 6G K 5.",
    10: "2. KK F K PP K 5G K 5.",
})
B_HEAD_L_DEAD = A({
    6: "3. K GL 6G R r K 5.",
    7: "2. K N GG KK 4G R r K 5.",
})
H_HEAD_L_DEAD = A({
    6: "3. K GL 6G RR K 5.",
    7: "3. K GG KK 6G K 5.",
})

# side tails (behind the body, x15..18; tip colour marks each hero)
W_TAIL_L = {
    'a': A({7: "16. K D K 1.", 8: "15. K DG K 1.", 9: "15. K GG K 1.", 10: "15. K GG K 1.", 11: "15. K GG K 1.", 12: "15. K GG K 1.", 13: "15. K GG K 1.", 14: "15. K GG K 1.", 15: "16. KK 2."}),
    'b': A({6: "16. K D K 1.", 7: "15. K DG K 1.", 8: "15. K GG K 1.", 9: "15. K GG K 1.", 10: "15. K GG K 1.", 11: "15. K GG K 1.", 12: "15. K GG K 1.", 13: "15. K GG K 1.", 14: "16. KK 2."}),
    'c': A({9: "16. K D K 1.", 10: "15. K DG K 1.", 11: "15. K GG K 1.", 12: "15. K GG K 1.", 13: "15. K GG K 1.", 14: "15. K GG K 1.", 15: "15. K GG K 1.", 16: "15. K GG K 1.", 17: "16. KK 2."}),
}
M_TAIL_L = {
    'a': A({7: "16. K R K 1.", 8: "15. K RG K 1.", 9: "15. K GG K 1.", 10: "15. K GG K 1.", 11: "15. K GG K 1.", 12: "15. K GG K 1.", 13: "15. K GG K 1.", 14: "15. K GG K 1.", 15: "16. KK 2."}),
    'b': A({6: "16. K R K 1.", 7: "15. K RG K 1.", 8: "15. K GG K 1.", 9: "15. K GG K 1.", 10: "15. K GG K 1.", 11: "15. K GG K 1.", 12: "15. K GG K 1.", 13: "15. K GG K 1.", 14: "16. KK 2."}),
    'c': A({9: "16. K R K 1.", 10: "15. K RG K 1.", 11: "15. K GG K 1.", 12: "15. K GG K 1.", 13: "15. K GG K 1.", 14: "15. K GG K 1.", 15: "15. K GG K 1.", 16: "15. K GG K 1.", 17: "16. KK 2."}),
}
B_TAIL_L = {
    'a': A({10: "16. K R K 1.", 11: "15. K RG K 1.", 12: "15. K GG K 1.", 13: "15. K GG K 1.", 14: "15. K GG K 1.", 15: "16. KK 2."}),
    'b': A({9: "16. K R K 1.", 10: "15. K RG K 1.", 11: "15. K GG K 1.", 12: "15. K GG K 1.", 13: "15. K GG K 1.", 14: "15. K GG K 1.", 15: "16. KK 2."}),
    'c': A({11: "16. K R K 1.", 12: "15. K RG K 1.", 13: "15. K GG K 1.", 14: "15. K GG K 1.", 15: "15. K GG K 1.", 16: "15. K GG K 1.", 17: "16. KK 2."}),
}
H_TAIL_L = {
    'a': A({7: "16. K G K 1.", 8: "15. K GG K 1.", 9: "15. K GG K 1.", 10: "15. K RR K 1.", 11: "15. K RR K 1.", 12: "15. K RR K 1.", 13: "15. K RR K 1.", 14: "15. K RR K 1.", 15: "16. KK 2."}),
    'b': A({6: "16. K G K 1.", 7: "15. K GG K 1.", 8: "15. K GG K 1.", 9: "15. K RR K 1.", 10: "15. K RR K 1.", 11: "15. K RR K 1.", 12: "15. K RR K 1.", 13: "15. K RR K 1.", 14: "16. KK 2."}),
    'c': A({9: "16. K G K 1.", 10: "15. K GG K 1.", 11: "15. K GG K 1.", 12: "15. K RR K 1.", 13: "15. K RR K 1.", 14: "15. K RR K 1.", 15: "15. K RR K 1.", 16: "15. K RR K 1.", 17: "16. KK 2."}),
}

SIDE_TICKS = pix([
    (2, 3, 's'), (1, 4, 'S'), (1, 5, 'S'), (2, 6, 's'),
    (16, 3, 's'), (17, 4, 'S'), (17, 5, 'S'), (16, 6, 's'),
])
SIDE_SLASH = pix([
    (4, 11, 's'), (3, 12, 'S'), (2, 13, 'S'), (1, 14, 's'),
    (5, 13, 's'), (4, 14, 'S'), (3, 15, 'S'), (2, 16, 's'),
    (6, 15, 's'), (5, 16, 'S'), (4, 17, 'S'), (3, 18, 's'),
    (1, 11, 'S'), (1, 16, 'S'),
])

# ============================================================================
# UP (back view) art
# ============================================================================
W_HEAD_U = A({
    2: "5. K 8. K 5.",
    3: "4. K R K 6. K R K 4.",
    4: "3. K R D K 6. K D R K 3.",
    5: "4. K 10G K 4.",
    6: "3. K GL 10G K 3.",
    7: "3. K GL 8G DD K 3.",
    8: "3. K GL 8G DD K 3.",
    9: "4. K GL 6G DD K 4.",
    10: "4. K G 8G D K 4.",
    11: "4. K G 7G DD K 4.",
    12: "5. K GL 4G DD K 5.",
})
M_HEAD_U = A({
    2: "5. K 8. K 5.",
    3: "4. K R K 6. K R K 4.",
    4: "3. K R D K 6. K D R K 3.",
    5: "4. K 4G RR 4G K 4.",
    6: "3. K GL 10G K 3.",
    7: "3. K GL 8G DD K 3.",
    8: "3. K GL 8G DD K 3.",
    9: "4. K GL 6G DD K 4.",
    10: "4. K G 8G D K 4.",
    11: "4. K G 7G DD K 4.",
    12: "5. K GL 4G DD K 5.",
})
B_HEAD_U = A({
    3: "...KK.KKKKKKKK.KK...",
    4: "..KRRKGGGGGGGGKRRK..",
    5: "..KRrGLGGGGGGGGrRK..",
    6: "2. K R r 10G r R K 2.",
    7: "2. K R r GL 6G DD r R K 2.",
    8: "2. K R r GL 6G DD r R K 2.",
    9: "2. K R r GL 6G DD r R K 2.",
    10: "4. K GL 6G DD K 4.",
    11: "4. K G 7G DD K 4.",
    12: "5. K GL 4G DD K 5.",
})
H_HEAD_U = A({
    2: "5. K 8. K 5.",
    3: "4. K r K 6. K r K 4.",
    4: "3. K R r R K 4. K R r R K 3.",
    5: "4. K 10G K 4.",
    6: "3. K GL 10G K 3.",
    7: "3. K GL 8G DD K 3.",
    8: "3. K GL 5G RRR DD K 3.",
    9: "4. K GL 4G RRR D K 4.",
    10: "4. K G 5G RRR D K 4.",
    11: "4. K G 7G DD K 4.",
    12: "5. K GL 4G DD K 5.",
})

W_TORSO_U = A({
    13: "4. K t 8T d K 4.",
    14: "5. K GG t TT d GG K 5.",
    15: "5. K GL G t d GG D K 5.",
    16: "5. K GL G t d G DD K 5.",
})
M_TORSO_U = W_TORSO_U
B_TORSO_U = W_TORSO_U
H_TORSO_U = A({
    13: "4. K t 8T d K 4.",
    14: "5. K RR t TT d RR K 5.",
    15: "5. K Rp R t d RR r K 5.",
    16: "5. K Rp R t d R 2r K 5.",
})

UP_SLASH = pix([
    (4, 1, 's'), (5, 2, 'S'), (6, 3, 'S'), (7, 4, 's'),
    (8, 1, 's'), (9, 2, 'S'), (10, 3, 'S'), (11, 4, 's'),
    (12, 1, 's'), (13, 2, 'S'), (14, 3, 'S'), (15, 4, 's'),
    (3, 0, 's') if False else (3, 2, 's'),
    (16, 2, 's'),
    (6, 5, 's'), (10, 5, 's'), (14, 5, 's'),
])
UP_CHARGE = pix([
    (1, 12, 's'), (1, 13, 'S'), (2, 15, 's'),
    (17, 12, 's'), (18, 13, 'S'), (17, 15, 's'),
])

WISP = pix([
    (9, 1, 'S'), (10, 1, 'S'),
    (8, 2, 's'), (9, 2, 'S'), (10, 2, 'S'), (11, 2, 's'),
    (9, 3, 's'), (10, 3, 's'),
])

# ============================================================================
# Downed ("dead") expression patches (down view)
# ============================================================================
W_HEAD_D_DEAD = A({
    6: "3. K GG 8G GG K 3.",
    7: "3. K GG KK 4G KK GG K 3.",
})
M_HEAD_D_DEAD = A({
    6: "3. K GG 8G GG K 3.",
    7: "3. K GG KK 4G KK GG K 3.",
    10: "2. CC K GG F K PP K F GG K CC 2.",
    11: "2. CC K GG 6F GG K CC 2.",
})
B_HEAD_D_DEAD = A({
    6: "2. K R r 10G r R K 2.",
    7: "..KRrGKKGGGGKKGrRK..",
})
H_HEAD_D_DEAD = A({
    6: "3. K GG 8G GG K 3.",
    7: "3. K GG KK 4G KK GG K 3.",
})

# patch dead expressions into the down/side assemblies
DOWN_ART['whiskers']['expr']['dead'] = W_HEAD_D_DEAD
DOWN_ART['marmalade']['expr']['dead'] = M_HEAD_D_DEAD
DOWN_ART['biscuit']['expr']['dead'] = B_HEAD_D_DEAD
DOWN_ART['mochi']['expr']['dead'] = H_HEAD_D_DEAD

SIDE_ART = {
    'whiskers': dict(
        head=W_HEAD_L,
        expr={'strike': W_HEAD_L_STRIKE, 'hurt': W_HEAD_L_HURT, 'dead': W_HEAD_L_DEAD},
        torso=W_TORSO_D, foot_l=W_FOOT_L_D, foot_r=W_FOOT_R_D, tails=W_TAIL_L,
        slash=SIDE_SLASH, hurt_fx=SIDE_TICKS,
    ),
    'marmalade': dict(
        head=M_HEAD_L,
        expr={'strike': M_HEAD_L_STRIKE, 'hurt': M_HEAD_L_HURT, 'dead': M_HEAD_L_DEAD},
        torso=M_TORSO_D, foot_l=M_FOOT_L_D, foot_r=M_FOOT_R_D, tails=M_TAIL_L,
        slash=SIDE_SLASH, hurt_fx=SIDE_TICKS,
    ),
    'biscuit': dict(
        head=B_HEAD_L,
        expr={'strike': B_HEAD_L_STRIKE, 'hurt': B_HEAD_L_HURT, 'dead': B_HEAD_L_DEAD},
        torso=B_TORSO_D, foot_l=B_FOOT_L_D, foot_r=B_FOOT_R_D, tails=B_TAIL_L,
        slash=SIDE_SLASH, hurt_fx=SIDE_TICKS,
    ),
    'mochi': dict(
        head=H_HEAD_L,
        expr={'strike': H_HEAD_L_STRIKE, 'hurt': H_HEAD_L_HURT, 'dead': H_HEAD_L_DEAD},
        torso=H_TORSO_D, foot_l=H_FOOT_L_D, foot_r=H_FOOT_R_D, tails=H_TAIL_L,
        slash=SIDE_SLASH, hurt_fx=SIDE_TICKS,
    ),
}

UP_ART = {
    'whiskers': dict(head=W_HEAD_U, torso=W_TORSO_U, foot_l=W_FOOT_L_D, foot_r=W_FOOT_R_D, tails=W_TAIL_L, slash=UP_SLASH, hurt_fx=HURT_TICKS),
    'marmalade': dict(head=M_HEAD_U, torso=M_TORSO_U, foot_l=M_FOOT_L_D, foot_r=M_FOOT_R_D, tails=M_TAIL_L, slash=UP_SLASH, hurt_fx=HURT_TICKS),
    'biscuit': dict(head=B_HEAD_U, torso=B_TORSO_U, foot_l=B_FOOT_L_D, foot_r=B_FOOT_R_D, tails=B_TAIL_L, slash=UP_SLASH, hurt_fx=HURT_TICKS),
    'mochi': dict(head=H_HEAD_U, torso=H_TORSO_U, foot_l=H_FOOT_L_D, foot_r=H_FOOT_R_D, tails=H_TAIL_L, slash=UP_SLASH, hurt_fx=HURT_TICKS),
}

# ============================================================================
# PICKLE — lean charcoal-green cat, guild scout (#a78bfa violet accent)
# ============================================================================
PK_HEAD_D = A({
    2: "5. K 8. K 5.",
    3: "4. K R K 6. K R K 4.",
    4: "3. K R D K 6. K D R K 3.",
    5: "4. K 10G K 4.",
    6: "3. K GG W e GGGG W e GG K 3.",
    7: "3. K GG eE G GG G eE GG K 3.",
    8: "4. K 4G NN 4G K 4.",
    9: "2. CC K GGGG DD GGGG K CC 2.",
    10: "4. K GG K 2W 2P K GG K 4.",
    11: "2. CC K GGG 4P GGG K CC 2.",
    12: "5. K GL GGGG DD K 5.",
})
PK_HEAD_D_STRIKE = A({5: "4. K KK 6G KK K 4."})
PK_HEAD_D_HURT = A({
    6: "3. K GG K 6G K GG K 3.",
    7: "3. K GGG K 4G K GGG K 3.",
})
PK_HEAD_D_DEAD = A({
    6: "3. K GG 8G GG K 3.",
    7: "3. K GG KK 4G KK GG K 3.",
})
PK_HEAD_D_WINK = A({
    6: "3. K GG W e 8G K 3.",
    7: "3. K GG eE GGGG KK GG K 3.",
})

PK_HEAD_L = A({
    2: "......K....K........",
    3: ".....KRK..KRK.......",
    4: "....KRDK.KDRK.......",
    5: "....K 9G K 5.",
    6: "3. K GL W e 6G K 5.",
    7: "3. K GG eE 6G K 5.",
    8: "2. K N 10G K 5.",
    9: "2. K 3G K W P 5G K 5.",
    10: "2. KK 3G K 2P 4G K 5.",
    11: "3. K DD 6G DD K 5.",
    12: "4. K 8G K 6.",
})
PK_HEAD_L_STRIKE = A({5: "4. K KK 7G K 5."})
PK_HEAD_L_HURT = A({
    6: "3. K GL 8G K 5.",
    7: "3. K GG KK 6G K 5.",
})
PK_HEAD_L_DEAD = A({
    6: "3. K GL 8G K 5.",
    7: "3. K GG KK 6G K 5.",
})

PK_HEAD_U = A({
    2: "5. K 8. K 5.",
    3: "4. K R K 6. K R K 4.",
    4: "3. K R D K 6. K D R K 3.",
    5: "4. K 10G K 4.",
    6: "3. K GL 10G K 3.",
    7: "3. K GL 8G DD K 3.",
    8: "3. K GL 8G DD K 3.",
    9: "4. K GL 6G DD K 4.",
    10: "4. K G 8G D K 4.",
    11: "4. K G 7G DD K 4.",
    12: "5. K GL 4G DD K 5.",
})

PK_TORSO_D = A({
    13: "4. K t 8T d K 4.",
    14: "5. K GG t YY d GG K 5.",
    15: "5. K GL t Y y d G D K 5.",
    16: "5. K GL 4G DD K 5.",
})
PK_TORSO_U = A({
    13: "4. K t 7T a d K 4.",
    14: "5. K GG t TT aa G K 5.",
    15: "5. K GL G t aa G D K 5.",
    16: "5. K GL aa t G DD K 5.",
})
PK_FOOT_L_D = A({16: "5. K GG K 11.", 17: "4. K GLG K 11.", 18: "5. KKK 12."})
PK_FOOT_R_D = A({16: "11. K GG K 5.", 17: "11. K GLG K 4.", 18: "12. KKK 5."})
PK_TAIL_D = {
    'a': A({12: "15. K A G K 1.", 13: "16. GG K 1.", 14: "15. GGG K 1.", 15: "15. GGG K 1.", 16: "15. GGG K 1.", 17: "16. GG K 1.", 18: "16. KKK 1."}),
    'b': A({12: "15. K A A K 1.", 13: "16. GG K 1.", 14: "15. GGG K 1.", 15: "15. GGG K 1.", 16: "15. GGG K 1.", 17: "16. GG K 1.", 18: "16. KKK 1."}),
    'c': A({13: "15. K A G K 1.", 14: "16. GG K 1.", 15: "15. GGG K 1.", 16: "15. GGG K 1.", 17: "15. GGG K 1.", 18: "16. KK K 1."}),
}
PK_TAIL_L = {
    'a': A({7: "16. K A K 1.", 8: "15. K AG K 1.", 9: "15. K GG K 1.", 10: "15. K GG K 1.", 11: "15. K GG K 1.", 12: "15. K GG K 1.", 13: "15. K GG K 1.", 14: "15. K GG K 1.", 15: "16. KK 2."}),
    'b': A({6: "16. K A K 1.", 7: "15. K AG K 1.", 8: "15. K GG K 1.", 9: "15. K GG K 1.", 10: "15. K GG K 1.", 11: "15. K GG K 1.", 12: "15. K GG K 1.", 13: "15. K GG K 1.", 14: "16. KK 2."}),
    'c': A({9: "16. K A K 1.", 10: "15. K AG K 1.", 11: "15. K GG K 1.", 12: "15. K GG K 1.", 13: "15. K GG K 1.", 14: "15. K GG K 1.", 15: "15. K GG K 1.", 16: "15. K GG K 1.", 17: "16. KK 2."}),
}

# scout satchel with gold compass: down (viewer-left hip), side (back hip), up (hip)
PK_SAT_D = pix([
    (2, 14, 'K'), (3, 14, 'A'), (4, 14, 'K'),
    (1, 15, 'K'), (2, 15, 'a'), (3, 15, 'A'), (4, 15, 'A'), (5, 15, 'K'),
    (1, 16, 'K'), (2, 16, 'A'), (3, 16, 'W'), (4, 16, 'Y'), (5, 16, 'K'),
    (1, 17, 'K'), (2, 17, 'A'), (3, 17, 'y'), (4, 17, 'Y'), (5, 17, 'K'),
    (2, 18, 'K'), (3, 18, 'A'), (4, 18, 'K'),
])
PK_SAT_L = pix([
    (14, 14, 'K'), (15, 14, 'A'), (16, 14, 'K'),
    (13, 15, 'K'), (14, 15, 'a'), (15, 15, 'A'), (16, 15, 'A'), (17, 15, 'K'),
    (13, 16, 'K'), (14, 16, 'A'), (15, 16, 'W'), (16, 16, 'Y'), (17, 16, 'K'),
    (13, 17, 'K'), (14, 17, 'A'), (15, 17, 'y'), (16, 17, 'Y'), (17, 17, 'K'),
    (14, 18, 'K'), (15, 18, 'A'), (16, 18, 'K'),
])
PK_SAT_U = PK_SAT_D

PK_DOWN = dict(
    head=PK_HEAD_D,
    expr={'strike': PK_HEAD_D_STRIKE, 'hurt': PK_HEAD_D_HURT, 'dead': PK_HEAD_D_DEAD, 'wink': PK_HEAD_D_WINK},
    torso=PK_TORSO_D, foot_l=PK_FOOT_L_D, foot_r=PK_FOOT_R_D, tails=PK_TAIL_D,
    paw_l=down_raised_paws('G', 'L')[0], paw_r=down_raised_paws('G', 'L')[1],
    slash=DOWN_SLASH, hurt_fx=HURT_TICKS,
    prop_d=PK_SAT_D,
)
PK_SIDE = dict(
    head=PK_HEAD_L,
    expr={'strike': PK_HEAD_L_STRIKE, 'hurt': PK_HEAD_L_HURT, 'dead': PK_HEAD_L_DEAD},
    torso=PK_TORSO_D, foot_l=PK_FOOT_L_D, foot_r=PK_FOOT_R_D, tails=PK_TAIL_L,
    slash=SIDE_SLASH, hurt_fx=SIDE_TICKS,
    prop_l=PK_SAT_L,
)
PK_UP = dict(head=PK_HEAD_U, torso=PK_TORSO_U, foot_l=PK_FOOT_L_D, foot_r=PK_FOOT_R_D, tails=PK_TAIL_L,
             slash=UP_SLASH, hurt_fx=HURT_TICKS, prop_u=PK_SAT_U)

# ============================================================================
# TOFU — soft cream cat, guild medic (#5fd4c4 teal accent, herb + cross satchel)
# ============================================================================
TF_HEAD_D = A({
    3: "5. K 8. K 5.",
    4: "3. K R r K 6. K r R K 3.",
    5: "4. K 10G K 4.",
    6: "3. K GL W E GGGG W E GG K 3.",
    7: "3. K GG EE G GG G EE GG K 3.",
    8: "4. K 4G NN 4G K 4.",
    9: "2. CC K GGGG DD GGGG K CC 2.",
    10: "2. CC K GG K 4G K GG K CC 2.",
    11: "2. CC K GGG K 2P K GGG K CC 2.",
    12: "5. K GL GGGG DD K 5.",
})
TF_HEAD_D_STRIKE = A({5: "4. K KK 6G KK K 4."})
TF_HEAD_D_HURT = A({
    6: "3. K GG K 6G K GG K 3.",
    7: "3. K GGG K 4G K GGG K 3.",
    10: "2. CC K GG 2K 2G 2K GG K CC 2.",
    11: "4. K GGG K 2P K GGG K 4.",
})
TF_HEAD_D_DEAD = A({
    6: "3. K GG 8G GG K 3.",
    7: "3. K GG KK 4G KK GG K 3.",
})

TF_HEAD_L = A({
    2: "......K....K........",
    3: ".....KRK..KRK.......",
    4: "....KRrK.KrRK.......",
    5: "....K 9G K 5.",
    6: "3. K GL W E 6G K 5.",
    7: "3. K GG EE 6G K 5.",
    8: "2. K N 10G K 5.",
    9: "2. K 3G K 2P K 4G K 5.",
    10: "2. KK 4G DD 4G K 5.",
    11: "3. K DD 6G DD K 5.",
    12: "4. K 8G K 6.",
})
TF_HEAD_L_STRIKE = A({5: "4. K KK 7G K 5."})
TF_HEAD_L_HURT = A({
    6: "3. K GL 8G K 5.",
    7: "3. K GG KK 6G K 5.",
})
TF_HEAD_L_DEAD = A({
    6: "3. K GL 8G K 5.",
    7: "3. K GG KK 6G K 5.",
})

TF_HEAD_U = A({
    3: "5. K 8. K 5.",
    4: "3. K R r K 6. K r R K 3.",
    5: "4. K 10G K 4.",
    6: "3. K GL 10G K 3.",
    7: "3. K GL 8G DD K 3.",
    8: "3. K GL 8G DD K 3.",
    9: "4. K GL 6G DD K 4.",
    10: "4. K G 8G D K 4.",
    11: "4. K G 7G DD K 4.",
    12: "5. K GL 4G DD K 5.",
})

TF_TORSO_D = A({
    13: "4. K t 8T d K 4.",
    14: "5. K GG t YY d GG K 5.",
    15: "5. K GL t Y y d G D K 5.",
    16: "5. K GL 4G DD K 5.",
})
TF_TORSO_U = A({
    13: "4. K t 8T d K 4.",
    14: "5. K GG t TT d GG K 5.",
    15: "5. K GL G t d GG D K 5.",
    16: "5. K GL G t d G DD K 5.",
})
TF_FOOT_L_D = A({16: "5. K GG K 11.", 17: "4. K GLG K 11.", 18: "5. KKK 12."})
TF_FOOT_R_D = A({16: "11. K GG K 5.", 17: "11. K GLG K 4.", 18: "12. KKK 5."})
TF_TAIL_D = {
    'a': A({12: "15. K A G K 1.", 13: "16. GG K 1.", 14: "15. GGG K 1.", 15: "15. GGG K 1.", 16: "15. GGG K 1.", 17: "16. GG K 1.", 18: "16. KKK 1."}),
    'b': A({12: "15. K A A K 1.", 13: "16. GG K 1.", 14: "15. GGG K 1.", 15: "15. GGG K 1.", 16: "15. GGG K 1.", 17: "16. GG K 1.", 18: "16. KKK 1."}),
    'c': A({13: "15. K A G K 1.", 14: "16. GG K 1.", 15: "15. GGG K 1.", 16: "15. GGG K 1.", 17: "15. GGG K 1.", 18: "16. KK K 1."}),
}
TF_TAIL_L = {
    'a': A({7: "16. K A K 1.", 8: "15. K AG K 1.", 9: "15. K GG K 1.", 10: "15. K GG K 1.", 11: "15. K GG K 1.", 12: "15. K GG K 1.", 13: "15. K GG K 1.", 14: "15. K GG K 1.", 15: "16. KK 2."}),
    'b': A({6: "16. K A K 1.", 7: "15. K AG K 1.", 8: "15. K GG K 1.", 9: "15. K GG K 1.", 10: "15. K GG K 1.", 11: "15. K GG K 1.", 12: "15. K GG K 1.", 13: "15. K GG K 1.", 14: "16. KK 2."}),
    'c': A({9: "16. K A K 1.", 10: "15. K AG K 1.", 11: "15. K GG K 1.", 12: "15. K GG K 1.", 13: "15. K GG K 1.", 14: "15. K GG K 1.", 15: "15. K GG K 1.", 16: "15. K GG K 1.", 17: "16. KK 2."}),
}

# medic satchel with a cream cross and a herb sprig
TF_SAT_D = pix([
    (2, 12, 'H'), (1, 13, 'H'), (2, 13, 'h'), (3, 13, 'H'),
    (2, 14, 'K'), (3, 14, 'A'), (4, 14, 'K'),
    (1, 15, 'K'), (2, 15, 'A'), (3, 15, 'n'), (4, 15, 'A'), (5, 15, 'K'),
    (1, 16, 'K'), (2, 16, 'n'), (3, 16, 'n'), (4, 16, 'n'), (5, 16, 'K'),
    (1, 17, 'K'), (2, 17, 'A'), (3, 17, 'n'), (4, 17, 'A'), (5, 17, 'K'),
    (2, 18, 'K'), (3, 18, 'a'), (4, 18, 'K'),
])
TF_SAT_L = pix([
    (16, 12, 'H'), (17, 12, 'h'), (17, 13, 'H'),
    (14, 14, 'K'), (15, 14, 'A'), (16, 14, 'K'),
    (13, 15, 'K'), (14, 15, 'A'), (15, 15, 'n'), (16, 15, 'A'), (17, 15, 'K'),
    (13, 16, 'K'), (14, 16, 'n'), (15, 16, 'n'), (16, 16, 'n'), (17, 16, 'K'),
    (13, 17, 'K'), (14, 17, 'A'), (15, 17, 'n'), (16, 17, 'A'), (17, 17, 'K'),
    (14, 18, 'K'), (15, 18, 'a'), (16, 18, 'K'),
])
TF_SAT_U = pix([
    (2, 12, 'H'), (1, 13, 'H'), (2, 13, 'h'), (3, 13, 'H'),
    (6, 14, 'a'), (7, 14, 'a'), (8, 14, 'a'),
    (2, 14, 'K'), (3, 14, 'A'), (4, 14, 'K'),
    (1, 15, 'K'), (2, 15, 'A'), (3, 15, 'n'), (4, 15, 'A'), (5, 15, 'K'),
    (1, 16, 'K'), (2, 16, 'n'), (3, 16, 'n'), (4, 16, 'n'), (5, 16, 'K'),
    (1, 17, 'K'), (2, 17, 'A'), (3, 17, 'n'), (4, 17, 'A'), (5, 17, 'K'),
    (2, 18, 'K'), (3, 18, 'a'), (4, 18, 'K'),
])

TF_DOWN = dict(
    head=TF_HEAD_D,
    expr={'strike': TF_HEAD_D_STRIKE, 'hurt': TF_HEAD_D_HURT, 'dead': TF_HEAD_D_DEAD},
    torso=TF_TORSO_D, foot_l=TF_FOOT_L_D, foot_r=TF_FOOT_R_D, tails=TF_TAIL_D,
    paw_l=down_raised_paws('G', 'L')[0], paw_r=down_raised_paws('G', 'L')[1],
    slash=DOWN_SLASH, hurt_fx=HURT_TICKS,
    prop_d=TF_SAT_D,
)
TF_SIDE = dict(
    head=TF_HEAD_L,
    expr={'strike': TF_HEAD_L_STRIKE, 'hurt': TF_HEAD_L_HURT, 'dead': TF_HEAD_L_DEAD},
    torso=TF_TORSO_D, foot_l=TF_FOOT_L_D, foot_r=TF_FOOT_R_D, tails=TF_TAIL_L,
    slash=SIDE_SLASH, hurt_fx=SIDE_TICKS,
    prop_l=TF_SAT_L,
)
TF_UP = dict(head=TF_HEAD_U, torso=TF_TORSO_U, foot_l=TF_FOOT_L_D, foot_r=TF_FOOT_R_D, tails=TF_TAIL_L,
             slash=UP_SLASH, hurt_fx=HURT_TICKS, prop_u=TF_SAT_U)


# ============================================================================
# BRAMBLE — shaggy dark green-grey dog, night watch (#f472b6 pink lantern)
# ============================================================================
BR_HEAD_D = A({
    2: "7. KK 2. KK 7.",
    3: "...KK.KKKKKKKK.KK...",
    4: "..KRRKGGGGGGGGKRRK..",
    5: "..KRrKGLGGGGGGKRrK..",
    6: "..KRrKGWEGGWEGKRrK..",
    7: "..KRrKGEEGGEEGKRrK..",
    8: "..KRrKGGDNNDGGKRrK..",
    9: "..KRrKGGDDDDGGKRrK..",
    10: "..KRrKGGKKKKGGKRrK..",
    11: "..KRrKGGKPPKGGKRrK..",
    12: "..KRrKGGGDDGGGKRrK..",
})
BR_HEAD_D_STRIKE = A({5: "..KRrKKKGGGGKKKRrK.."})
BR_HEAD_D_HURT = A({
    6: "..KRrKGGGGGGGGKRrK..",
    7: "..KRrKGKKGGKKGKRrK..",
})
BR_HEAD_D_DEAD = A({
    6: "..KRrKGGGGGGGGKRrK..",
    7: "..KRrKGKKGGKKGKRrK..",
})

BR_HEAD_L = A({
    3: "..........KKKK......",
    4: ".....KKKKKRRRRK.....",
    5: "....KGGGGGRRRrK.....",
    6: "3. K GL W E 4G R r K 5.",
    7: "2. K N GG EE 4G R r K 5.",
    8: "2. K N DDDD 4G R r K 5.",
    9: "2. K G 4D 4G R r K 5.",
    10: "2. K 3D KK 2D 2G DD K 5.",
    11: "3. K 3D 2P D 2G DD K 5.",
    12: "4. K 3D 4G K 7.",
})
BR_HEAD_L_STRIKE = A({5: "....K KK GGG RRR r K 5."})
BR_HEAD_L_HURT = A({
    6: "3. K GL 6G R r K 5.",
    7: "2. K N GG KK 4G R r K 5.",
})
BR_HEAD_L_DEAD = A({
    6: "3. K GL 6G R r K 5.",
    7: "2. K N GG KK 4G R r K 5.",
})

BR_HEAD_U = A({
    2: "7. KK 2. KK 7.",
    3: "...KK.KKKKKKKK.KK...",
    4: "..KRRKGGGGGGGGKRRK..",
    5: "..KRrKGLGGGGGGKRrK..",
    6: "..KRrKGLGGGGDDKRrK..",
    7: "..KRrKGLGGGGDDKRrK..",
    8: "..KRrKGLGGGGDDKRrK..",
    9: "..KRrKGLGGGGDDKRrK..",
    10: "..KRrKGLGGGGDDKRrK..",
    11: "..KRrKGLGGGGDDKRrK..",
    12: "..KRrKGGDDDDGGKRrK..",
})

BR_TORSO_D = A({
    13: "3. K t 10T d K 3.",
    14: "4. K GGG t YY d GGG K 4.",
    15: "4. K GLG t Y y d AW G K 4.",
    16: "4. K GL 4G D a A G K 4.",
})
BR_TORSO_U = A({
    13: "3. K t 10T d K 3.",
    14: "4. K GGG t TT d GGG K 4.",
    15: "4. K GLG G t d GGGG K 4.",
    16: "4. K GLG G t d GG DD K 4.",
})
BR_FOOT_L_D = A({16: "5. K GG K 11.", 17: "4. K GLG K 11.", 18: "5. KKK 12."})
BR_FOOT_R_D = A({16: "11. K GG K 5.", 17: "11. K GLG K 4.", 18: "12. KKK 5."})
BR_TAIL_D = {
    'a': A({13: "15. K AA K 1.", 14: "15. K AA K 1.", 15: "15. K GG K 1.", 16: "15. K GG K 1.", 17: "16. GG K 1.", 18: "16. KKK 1."}),
    'b': A({13: "15. K AA K 1.", 14: "15. K AG K 1.", 15: "15. K GG K 1.", 16: "15. K GG K 1.", 17: "16. GG K 1.", 18: "16. KKK 1."}),
    'c': A({14: "15. K AA K 1.", 15: "15. K AG K 1.", 16: "15. K GG K 1.", 17: "15. K GG K 1.", 18: "16. KKK 1."}),
}
BR_TAIL_L = {
    'a': A({7: "16. K A K 1.", 8: "15. K AA K 1.", 9: "15. K GG K 1.", 10: "15. K GG K 1.", 11: "15. K GG K 1.", 12: "15. K GG K 1.", 13: "15. K GG K 1.", 14: "15. K GG K 1.", 15: "16. KK 2."}),
    'b': A({6: "16. K A K 1.", 7: "15. K AA K 1.", 8: "15. K GG K 1.", 9: "15. K GG K 1.", 10: "15. K GG K 1.", 11: "15. K GG K 1.", 12: "15. K GG K 1.", 13: "15. K GG K 1.", 14: "16. KK 2."}),
    'c': A({9: "16. K A K 1.", 10: "15. K AA K 1.", 11: "15. K GG K 1.", 12: "15. K GG K 1.", 13: "15. K GG K 1.", 14: "15. K GG K 1.", 15: "15. K GG K 1.", 16: "15. K GG K 1.", 17: "16. KK 2."}),
}

# little brass lantern: warm cream core with a pink watch-fire
BR_LANT = pix([
    (2, 13, 'K'), (3, 13, 'Y'), (4, 13, 'K'),
    (1, 14, 'K'), (2, 14, 'Y'), (3, 14, 'y'), (4, 14, 'Y'), (5, 14, 'K'),
    (1, 15, 'K'), (2, 15, 'e'), (3, 15, 'W'), (4, 15, 'e'), (5, 15, 'K'),
    (1, 16, 'K'), (2, 16, 'e'), (3, 16, 'A'), (4, 16, 'e'), (5, 16, 'K'),
    (1, 17, 'K'), (2, 17, 'Y'), (3, 17, 'A'), (4, 17, 'Y'), (5, 17, 'K'),
    (2, 18, 'K'), (3, 18, 'y'), (4, 18, 'K'),
])

BR_DOWN = dict(
    head=BR_HEAD_D,
    expr={'strike': BR_HEAD_D_STRIKE, 'hurt': BR_HEAD_D_HURT, 'dead': BR_HEAD_D_DEAD},
    torso=BR_TORSO_D, foot_l=BR_FOOT_L_D, foot_r=BR_FOOT_R_D, tails=BR_TAIL_D,
    paw_l=down_raised_paws('G', 'L')[0], paw_r=down_raised_paws('G', 'L')[1],
    slash=DOWN_SLASH, hurt_fx=HURT_TICKS,
    prop_d=BR_LANT,
)
BR_SIDE = dict(
    head=BR_HEAD_L,
    expr={'strike': BR_HEAD_L_STRIKE, 'hurt': BR_HEAD_L_HURT, 'dead': BR_HEAD_L_DEAD},
    torso=BR_TORSO_D, foot_l=BR_FOOT_L_D, foot_r=BR_FOOT_R_D, tails=BR_TAIL_L,
    slash=SIDE_SLASH, hurt_fx=SIDE_TICKS,
    prop_l=BR_LANT,
    dead_torso_dx=2,   # wider 12-wide torso needs a 2px (not 3px) KO shift to stay inside the cell
)
BR_UP = dict(head=BR_HEAD_U, torso=BR_TORSO_U, foot_l=BR_FOOT_L_D, foot_r=BR_FOOT_R_D, tails=BR_TAIL_L,
             slash=UP_SLASH, hurt_fx=HURT_TICKS, prop_u=BR_LANT)


# ============================================================================
# PEPPER — brown-and-white spaniel, guild courier (#ff9f43 orange mail satchel)
# ============================================================================
PP_HEAD_D = A({
    3: "...KK.KKKKKKKK.KK...",
    4: "..KRRKGGGFFGGGKRRK..",
    5: "..KRRGLGGFFGGDDrRK..",
    6: "..KRRGWEGFFGWEGrRK..",
    7: "..KRRGEEGFFGEEGrRK..",
    8: "..KRRGGFFNNFFGGrRK..",
    9: ".KRRRGGFFFFFFGGrRRK.",
    10: ".KRRRGGFKPPKFGGrRRK.",
    11: ".KRRRGGFKPPKFGGrRRK.",
    12: "..KRRGGFFFFFFGGrRK..",
})
PP_HEAD_D_STRIKE = A({5: "..KRRGKKGFFGKKDrRK.."})
PP_HEAD_D_HURT = A({
    6: "..KRRGKKGFFGKKGrRK..",
    7: "..KRRGGGGFFGGGGrRK..",
})
PP_HEAD_D_DEAD = A({
    6: "..KRRGKGGFFGGKGrRK..",
    7: "..KRRGKKGFFGKKGrRK..",
})

PP_HEAD_L = A({
    3: "..........KKKK......",
    4: ".....KKKKKRRRRK.....",
    5: "....KGGGGGRRRrK.....",
    6: "3. K GL W E 4G R r K 5.",
    7: "2. K N GG EE 4G R r K 5.",
    8: "2. K N FFFF 4G R r K 5.",
    9: "2. K 3F K 2P K 2G R r K 5.",
    10: "2. K 3F K 2P K 2G R r K 5.",
    11: "3. K 2F K 2P 3G R r K 5.",
    12: "4. K 3F 4G K 7.",
})
PP_HEAD_L_STRIKE = A({5: "....K KK GGG RRR r K 5."})
PP_HEAD_L_HURT = A({
    6: "3. K GL 6G R r K 5.",
    7: "2. K N GG KK 4G R r K 5.",
})
PP_HEAD_L_DEAD = A({
    6: "3. K GL 6G R r K 5.",
    7: "2. K N GG KK 4G R r K 5.",
})

PP_HEAD_U = A({
    3: "...KK.KKKKKKKK.KK...",
    4: "..KRRKGGGGGGGGKRRK..",
    5: "..KRRGLGGGGGGDDrRK..",
    6: "..KRRGLGGGGGGDDrRK..",
    7: "..KRRGLGGGGGGDDrRK..",
    8: "..KRRGLGGGGGGDDrRK..",
    9: ".KRRRGLGGGGGGDDrRRK.",
    10: ".KRRRGLGGGGGGDDrRRK.",
    11: ".KRRRGLGGGGGGDDrRRK.",
    12: "..KRRGGFFFFFFGGrRK..",
})

PP_TORSO_D = A({
    13: "4. K t 8T d K 4.",
    14: "5. K GG t YY d GF K 5.",
    15: "5. K GL t Y y d FF K 5.",
    16: "5. K GL 4G FF K 5.",
})
PP_TORSO_U = A({
    13: "4. K t 8T d K 4.",
    14: "5. K GG t TT d GG K 5.",
    15: "5. K GL G t d GG D K 5.",
    16: "5. K GL G t d G DD K 5.",
})
PP_FOOT_L_D = A({16: "5. K FF K 11.", 17: "4. K FFf K 11.", 18: "5. KKK 12."})
PP_FOOT_R_D = A({16: "11. K FF K 5.", 17: "11. K fFF K 4.", 18: "12. KKK 5."})
PP_TAIL_D = {
    'a': A({13: "15. K FF K 1.", 14: "15. K FF K 1.", 15: "15. K GG K 1.", 16: "15. K GG K 1.", 17: "16. GG K 1.", 18: "16. KKK 1."}),
    'b': A({13: "15. K FF K 1.", 14: "15. K FG K 1.", 15: "15. K GG K 1.", 16: "15. K GG K 1.", 17: "16. GG K 1.", 18: "16. KKK 1."}),
    'c': A({14: "15. K FF K 1.", 15: "15. K FG K 1.", 16: "15. K GG K 1.", 17: "15. K GG K 1.", 18: "16. KKK 1."}),
}
PP_TAIL_L = {
    'a': A({7: "16. K F K 1.", 8: "15. K FG K 1.", 9: "15. K GG K 1.", 10: "15. K GG K 1.", 11: "15. K GG K 1.", 12: "15. K GG K 1.", 13: "15. K GG K 1.", 14: "15. K GG K 1.", 15: "16. KK 2."}),
    'b': A({6: "16. K F K 1.", 7: "15. K FG K 1.", 8: "15. K GG K 1.", 9: "15. K GG K 1.", 10: "15. K GG K 1.", 11: "15. K GG K 1.", 12: "15. K GG K 1.", 13: "15. K GG K 1.", 14: "16. KK 2."}),
    'c': A({9: "16. K F K 1.", 10: "15. K FG K 1.", 11: "15. K GG K 1.", 12: "15. K GG K 1.", 13: "15. K GG K 1.", 14: "15. K GG K 1.", 15: "15. K GG K 1.", 16: "15. K GG K 1.", 17: "16. KK 2."}),
}

# orange courier satchel with a cream letter poking out and a gold clasp
PP_SAT_D = pix([
    (1, 13, 'K'), (2, 13, 'e'), (3, 13, 'f'), (4, 13, 'e'), (5, 13, 'K'),
    (1, 14, 'K'), (2, 14, 'A'), (3, 14, 'A'), (4, 14, 'A'), (5, 14, 'K'),
    (1, 15, 'K'), (2, 15, 'a'), (3, 15, 'Y'), (4, 15, 'A'), (5, 15, 'K'),
    (1, 16, 'K'), (2, 16, 'a'), (3, 16, 'Y'), (4, 16, 'a'), (5, 16, 'K'),
    (1, 17, 'K'), (2, 17, 'a'), (3, 17, 'a'), (4, 17, 'A'), (5, 17, 'K'),
    (2, 18, 'K'), (3, 18, 'a'), (4, 18, 'K'),
])
PP_SAT_L = pix([
    (13, 13, 'K'), (14, 13, 'e'), (15, 13, 'f'), (16, 13, 'e'), (17, 13, 'K'),
    (13, 14, 'K'), (14, 14, 'A'), (15, 14, 'A'), (16, 14, 'A'), (17, 14, 'K'),
    (13, 15, 'K'), (14, 15, 'a'), (15, 15, 'Y'), (16, 15, 'A'), (17, 15, 'K'),
    (13, 16, 'K'), (14, 16, 'a'), (15, 16, 'Y'), (16, 16, 'a'), (17, 16, 'K'),
    (13, 17, 'K'), (14, 17, 'a'), (15, 17, 'a'), (16, 17, 'A'), (17, 17, 'K'),
    (14, 18, 'K'), (15, 18, 'a'), (16, 18, 'K'),
])
PP_SAT_U = PP_SAT_D

PP_DOWN = dict(
    head=PP_HEAD_D,
    expr={'strike': PP_HEAD_D_STRIKE, 'hurt': PP_HEAD_D_HURT, 'dead': PP_HEAD_D_DEAD},
    torso=PP_TORSO_D, foot_l=PP_FOOT_L_D, foot_r=PP_FOOT_R_D, tails=PP_TAIL_D,
    paw_l=down_raised_paws('F', 'W')[0], paw_r=down_raised_paws('F', 'W')[1],
    slash=DOWN_SLASH, hurt_fx=HURT_TICKS,
    prop_d=PP_SAT_D,
)
PP_SIDE = dict(
    head=PP_HEAD_L,
    expr={'strike': PP_HEAD_L_STRIKE, 'hurt': PP_HEAD_L_HURT, 'dead': PP_HEAD_L_DEAD},
    torso=PP_TORSO_D, foot_l=PP_FOOT_L_D, foot_r=PP_FOOT_R_D, tails=PP_TAIL_L,
    slash=SIDE_SLASH, hurt_fx=SIDE_TICKS,
    prop_l=PP_SAT_L,
)
PP_UP = dict(head=PP_HEAD_U, torso=PP_TORSO_U, foot_l=PP_FOOT_L_D, foot_r=PP_FOOT_R_D, tails=PP_TAIL_L,
             slash=UP_SLASH, hurt_fx=HURT_TICKS, prop_u=PP_SAT_U)



# Register the v0.15.0 heroes alongside the original four
DOWN_ART.update({'pickle': PK_DOWN, 'tofu': TF_DOWN, 'bramble': BR_DOWN, 'pepper': PP_DOWN})
SIDE_ART.update({'pickle': PK_SIDE, 'tofu': TF_SIDE, 'bramble': BR_SIDE, 'pepper': PP_SIDE})
UP_ART.update({'pickle': PK_UP, 'tofu': TF_UP, 'bramble': BR_UP, 'pepper': PP_UP})

# ============================================================================
# Frame builders
# ============================================================================
def build_down(hero, frame):
    art = DOWN_ART[hero]
    if frame == 9:
        head = hero_head(art, 'dead')
        layers = [
            (art['torso'], 0, -7),
            (art['foot_l'], -1, -11),
            (art['foot_r'], 1, -11),
        ]
        layers += [
            (head, 0, 6),
            (art['tails']['a'], 0, -5),
        ]
        prop = art.get('prop_dead_d', art.get('prop_d'))
        if prop:
            layers.append((prop, 0, 0))
        layers.append((WISP, 0, 0))
        return compose(layers)
    bob = 0; tail = 'a'; expr = None
    fl = (0, 0); fr = (0, 0)
    paws = False; fx = None
    if frame == 0:
        tail = 'a'
    elif frame == 1:
        bob = -1; tail = 'b'; expr = 'wink' if 'wink' in art['expr'] else None
    elif frame == 2:
        bob = -1; tail = 'c'; fl = (-1, -1)
    elif frame == 3:
        bob = 0; tail = 'b'
    elif frame == 4:
        bob = -1; tail = 'a'; fr = (1, -1)
    elif frame == 5:
        bob = 0; tail = 'b'
    elif frame == 6:
        bob = -1; tail = 'b'; expr = 'strike'; paws = True
    elif frame == 7:
        bob = 1; tail = 'c'; expr = 'strike'; fx = art['slash']
    elif frame == 8:
        bob = -1; tail = 'c'; expr = 'hurt'; fx = art['hurt_fx']
    else:
        raise ValueError(frame)
    layers = [
        (art['tails'][tail], 0, bob if frame != 7 else 0),
        (art['foot_l'], fl[0], fl[1]),
        (art['foot_r'], fr[0], fr[1]),
        (art['torso'], 0, bob),
    ]
    if art.get('prop_d'):
        px, py = clamp_prop(art['prop_d'], 0, bob)
        layers.append((art['prop_d'], px, py))
    if paws and 'paw_l' in art:
        layers += [(art['paw_l'], 0, 0), (art['paw_r'], 0, 0)]
    layers.append((hero_head(art, expr), 0, bob))
    if fx:
        layers.append((fx, 0, 0))
    return compose(layers)

def build_left(hero, frame):
    art = SIDE_ART[hero]
    if frame == 9:
        head = hero_head(art, 'dead')
        layers = [
            (art['torso'], art.get('dead_torso_dx', 3), 2),
            (art['foot_r'], 2, 0),
        ]
        layers += [
            (head, -1, 6),
            (art['tails']['c'], 0, 1),
        ]
        prop = art.get('prop_dead_l', art.get('prop_l'))
        if prop:
            layers.append((prop, 0, 0))
        layers.append((WISP, 0, 3))
        return compose(layers)
    bob = 0; dx = 0; tail = 'a'; expr = None
    fl = (0, 0); fr = (0, 0); fx = None
    if frame == 0:
        tail = 'a'
    elif frame == 1:
        bob = -1; tail = 'b'
    elif frame == 2:
        bob = -1; tail = 'c'; fl = (-1, 0); fr = (1, 0)
    elif frame == 3:
        tail = 'b'
    elif frame == 4:
        bob = -1; tail = 'a'; fl = (1, 0); fr = (-1, 0)
    elif frame == 5:
        tail = 'b'
    elif frame == 6:
        bob = -1; dx = 1; tail = 'b'; expr = 'strike'
    elif frame == 7:
        dx = -1; tail = 'c'; expr = 'strike'; fl = (-1, 0); fr = (1, 0); fx = art['slash']
    elif frame == 8:
        bob = -1; dx = 1; tail = 'b'; expr = 'hurt'; fx = art['hurt_fx']
    else:
        raise ValueError(frame)
    layers = [
        (art['tails'][tail], 0, bob),
        (art['foot_l'], fl[0], fl[1]),
        (art['foot_r'], fr[0], fr[1]),
        (art['torso'], dx, bob),
        (hero_head(art, expr), dx, bob),
    ]
    if art.get('prop_l'):
        px, py = clamp_prop(art['prop_l'], dx, bob)
        layers.append((art['prop_l'], px, py))
    if fx:
        layers.append((fx, 0, 0))
    return compose(layers)

def build_up(hero, frame):
    art = UP_ART[hero]
    if frame == 9:
        layers = [
            (art['torso'], 0, -7),
            (art['foot_l'], -1, -11),
            (art['foot_r'], 1, -11),
        ]
        layers += [
            (art['head'], 0, 6),
            (art['tails']['c'], 0, 0),
        ]
        prop = art.get('prop_dead_u', art.get('prop_u'))
        if prop:
            layers.append((prop, 0, 0))
        layers.append((WISP, 0, 0))
        return compose(layers)
    bob = 0; tail = 'a'; fl = (0, 0); fr = (0, 0); paws = False; fx = None
    if frame == 0:
        tail = 'a'
    elif frame == 1:
        bob = -1; tail = 'b'
    elif frame == 2:
        bob = -1; tail = 'c'; fl = (-1, -1)
    elif frame == 3:
        tail = 'b'
    elif frame == 4:
        bob = -1; tail = 'a'; fr = (1, -1)
    elif frame == 5:
        tail = 'b'
    elif frame == 6:
        tail = 'c'; paws = True; fx = UP_CHARGE
    elif frame == 7:
        bob = -1; tail = 'b'; fx = art['slash']
    elif frame == 8:
        bob = -1; tail = 'b'; fx = art['hurt_fx']
    else:
        raise ValueError(frame)
    layers = [
        (art['foot_l'], fl[0], fl[1]),
        (art['foot_r'], fr[0], fr[1]),
        (art['torso'], 0, bob),
        (art['head'], 0, bob),
        (art['tails'][tail], 0, bob),
    ]
    if art.get('prop_u'):
        px, py = clamp_prop(art['prop_u'], 0, bob)
        layers.append((art['prop_u'], px, py))
    if paws and 'paw_l' in DOWN_ART[hero]:
        layers += [(DOWN_ART[hero]['paw_l'], 0, 0), (DOWN_ART[hero]['paw_r'], 0, 0)]
    if fx:
        layers.append((fx, 0, 0))
    return compose(layers)

def build_frame(hero, direction, frame):
    if direction == 'down':
        return build_down(hero, frame)
    if direction == 'left':
        return build_left(hero, frame)
    if direction == 'right':
        return mirror_canvas(build_left(hero, frame))
    if direction == 'up':
        return build_up(hero, frame)
    raise ValueError(direction)

HERO_IDS = ['whiskers', 'marmalade', 'biscuit', 'mochi',
            'pickle', 'tofu', 'bramble', 'pepper']

# ----------------------------------------------------------------------------
# v0.15.0 faces — 38x38 crops of the retained 4x faceset contact sheet
# (art-research/previews/ninja-cats-dogs-faces.png, 688x1122).  Each crop box is
# 152x152 at (x, y), downsampled exactly 4:1 with NEAREST to 38x38.  The four
# original faces stay untouched (they came from the pruned pack directly).
# ----------------------------------------------------------------------------
V15_FACE_SHEET = os.path.normpath(os.path.join(
    HERE, '..', '..', '..', '..', 'art-research', 'previews', 'ninja-cats-dogs-faces.png'))
V15_FACE_CROPS = {
    'pickle': (182, 6),     # CatBlack  - charcoal-green cat, cheeky grin
    'tofu': (182, 193),     # CatWhite  - white cat, big grin, grey ear
    'bramble': (354, 380),  # DogBlack  - dark green-grey dog
    'pepper': (182, 567),   # DogOrange - brown/white spaniel, tongue out
}
FACE_BOX, FACE_SIZE = 152, 38

def extract_v15_faces(src=None):
    """Crop the four v0.15.0 faces (152x152 boxes, NEAREST to 38x38) and save them."""
    src = src or V15_FACE_SHEET
    if not os.path.exists(src):
        raise FileNotFoundError(
            f'faceset contact sheet not found: {src}\n'
            'Pass --faces-source PATH or restore art-research/previews/ninja-cats-dogs-faces.png')
    sheet = Image.open(src).convert('RGBA')
    written = []
    for hero, (x, y) in V15_FACE_CROPS.items():
        face = sheet.crop((x, y, x + FACE_BOX, y + FACE_BOX)).resize((FACE_SIZE, FACE_SIZE), Image.NEAREST)
        assert face.size == (FACE_SIZE, FACE_SIZE)
        out = os.path.join(HERE, f'{hero}-face.png')
        face.save(out)
        written.append((hero, out))
    return written

# ============================================================================
# Hero metadata + manifest data
# ============================================================================
HERO_META = {
    'whiskers': {
        'name': 'Whiskers', 'species': 'cat', 'role': 'Confident guild founder',
        'tagline': 'Old-school swagger, a load-bearing moustache and a guild to run.',
        'faceSource': 'Ninja Adventure Cat faceset (golden cat, dark moustache)',
        'identity': 'Golden cat, big dark-brown handlebar moustache with highlight, brown-tipped ears, cream whiskers, gold tail with dark tip.',
    },
    'marmalade': {
        'name': 'Marmalade', 'species': 'cat', 'role': 'Fiery, mischievous',
        'tagline': 'Picks fights, wins them with style, and winks about it afterwards.',
        'faceSource': 'Ninja Adventure CatOrange faceset (orange/white cat, red ears)',
        'identity': 'Orange cat with red-orange ears and forehead stripe, white muzzle and white paws, cheeky U-smile, red-tipped tail; winks on idle B.',
    },
    'biscuit': {
        'name': 'Biscuit', 'species': 'dog', 'role': 'Sturdy, loyal',
        'tagline': 'The reliable wall the rest of the guild leans on.',
        'faceSource': 'Ninja Adventure Dog faceset (orange dog, darker ears/muzzle)',
        'identity': 'Orange dog with floppy red-brown ears, dark red-brown muzzle patch, dark nose and little tongue; stubby red-tipped tail.',
    },
    'mochi': {
        'name': 'Mochi', 'species': 'dog', 'role': 'Quick, sweet, a little chaotic',
        'tagline': 'Tongue out, paws faster than thought, zero impulse control.',
        'faceSource': 'Ninja Adventure Dog2 faceset (pink/white dog, pointed ears)',
        'identity': 'White head with tall pink pointed ears, pink forehead/back patch, dark plum nose, 2x2 pink tongue blep, pink body and white-tipped pink tail.',
    },
    'pickle': {
        'name': 'Pickle', 'species': 'cat', 'role': 'Guild scout',
        'tagline': 'Nimble, nosy and always first through the door.',
        'faceSource': 'Ninja Adventure CatBlack faceset (charcoal-green cat, cheeky grin)',
        'identity': 'Lean charcoal-green cat with perky violet-lined ears, bright amber eyes and a lopsided toothy grin; violet scout satchel with a gold compass, violet-tipped tail, violet strap across the back; winks on idle B.',
    },
    'tofu': {
        'name': 'Tofu', 'species': 'cat', 'role': 'Guild medic',
        'tagline': 'Patches up the guild with a calm smile and a pocket full of herbs.',
        'faceSource': 'Ninja Adventure CatWhite faceset (white cat, big grin, grey ear)',
        'identity': 'Soft cream-white cat with small rounded rose ears, calm smile and little pink tongue; teal medic satchel with a cream cross and green herb sprig, teal-tipped tail, gentle rounded silhouette.',
    },
    'bramble': {
        'name': 'Bramble', 'species': 'dog', 'role': 'Night watch',
        'tagline': 'Keeps the lantern lit and the watch until the last cat is home.',
        'faceSource': 'Ninja Adventure DogBlack faceset (dark green-grey dog)',
        'identity': 'Sturdy dark green-grey dog with long floppy ears, shaggy brow and a small tongue; broad 12-wide torso with a pink watch badge, brass lantern with a pink watch-fire, pink-tipped bushy tail.',
    },
    'pepper': {
        'name': 'Pepper', 'species': 'dog', 'role': 'Guild courier',
        'tagline': 'Every letter delivered before you finish reading this one.',
        'faceSource': 'Ninja Adventure DogOrange faceset (brown/white spaniel, tongue out)',
        'identity': 'Brown-and-white spaniel with long flared brown ears, white blaze and muzzle, tongue out, white chest and paws; orange mail satchel with a cream envelope, white-tipped wagging tail.',
    },
}

ANIMATIONS = {
    'idle': {'frames': [0, 1], 'fps': 2.5, 'loop': True,
             'note': 'Frame 0 neutral; frame 1 body rises 1px (breath) and tail flicks. Marmalade and Pickle wink on frame 1.'},
    'walk': {'frames': [2, 3, 4, 5], 'fps': 10.0, 'loop': True,
             'note': '4-frame bouncy step cycle: frame 2 left foot leads, 3 passing, 4 right foot leads, 5 passing. Down/up lift feet alternately; side rows stride the front/back leg.'},
    'attack': {'frames': [6, 7], 'fps': 12.0, 'loop': False, 'hitFrame': 7,
               'note': 'Frame 6 windup (rear up / lean back, brows down, raised paws on down+up); frame 7 lunge with a cream+teal 3-claw slash FX in the facing direction. Hit window belongs on frame 7.'},
    'hurt': {'frames': [8], 'fps': 1.0, 'loop': False,
             'note': 'Single-frame flinch: closed/wincing eyes, recoil pose (side/up knock back 1px; down/up body rises 1px), cream impact ticks.'},
    'downed': {'frames': [9], 'fps': 1.0, 'loop': False,
               'note': 'KO pose: hero collapsed on the ground with closed eyes / face-away, kerchief + tag still visible, tail limp, small cream/teal soul wisp above.'},
}

FRAME_COLUMNS = [
    {'col': 0, 'animation': 'idle', 'label': 'idle A'},
    {'col': 1, 'animation': 'idle', 'label': 'idle B (flick)'},
    {'col': 2, 'animation': 'walk', 'label': 'walk A'},
    {'col': 3, 'animation': 'walk', 'label': 'walk B'},
    {'col': 4, 'animation': 'walk', 'label': 'walk C'},
    {'col': 5, 'animation': 'walk', 'label': 'walk D'},
    {'col': 6, 'animation': 'attack', 'label': 'attack windup'},
    {'col': 7, 'animation': 'attack', 'label': 'attack strike'},
    {'col': 8, 'animation': 'hurt', 'label': 'hurt'},
    {'col': 9, 'animation': 'downed', 'label': 'downed'},
]

def hexcol(rgba):
    return '#%02X%02X%02X' % (rgba[0], rgba[1], rgba[2])

def hero_palette_json(hero):
    pal = PALS[hero]
    return {k: hexcol(v) for k, v in pal.items() if k != '.'}

def build_manifest(sheets_ok=True):
    return {
        'meta': {
            'game': 'Paw & Bone',
            'asset': 'Guild heroes (8 playable characters)',
            'version': 2,
            'release': 'v0.15.0',
            'heroCount': len(HERO_IDS),
            'heroIds': list(HERO_IDS),
            'v15Heroes': ['pickle', 'tofu', 'bramble', 'pepper'],
            'generatedBy': 'heroes-gen.py (hand-authored pixel art; Pillow build)',
            'cell': CELL,
            'columns': COLS,
            'rows': ROWS,
            'sheetWidth': SHEET_W,
            'sheetHeight': SHEET_H,
            'directions': list(DIRS),
            'rowOrder': {d: i for i, d in enumerate(DIRS)},
            'pivot': {'x': 10, 'y': 18},
            'cellBounds': {'transparentMarginPx': 1, 'contentBox': {'x': 1, 'y': 1, 'w': 18, 'h': 18}},
            'background': 'transparent (alpha 0 or 255 only, hard pixel edges, no anti-aliasing)',
            'scaleGuidance': 'Designed to be drawn 1:1 in a 320x180 native-pixel world at 4x (see heroes-preview.png), 16px tiles; readable at 2x-4x.',
            'preview': {'file': 'heroes-preview.png', 'scale': PREVIEW_SCALE, 'background': '#181A20'},
            'v15Preview': {'file': 'heroes-v15-preview.png', 'scale': 10, 'background': '#181A20',
                           'heroes': ['pickle', 'tofu', 'bramble', 'pepper'],
                           'frames': ['idle frame 0', 'attack strike frame 7'],
                           'note': 'Focused rows-per-hero contact sheet for the four v0.15.0 heroes: all four directions x (idle A, attack strike), labelled with name/role, accent colour and palette.'},
            'guildAccent': {
                'name': 'Guild teal neckerchief with gold guild tag',
                'teal': hexcol(PALS['whiskers']['T']), 'tealLight': hexcol(PALS['whiskers']['t']),
                'tealShadow': hexcol(PALS['whiskers']['d']),
                'tagGold': hexcol(PALS['whiskers']['Y']), 'tagShade': hexcol(PALS['whiskers']['y']),
                'notes': 'Every hero wears the same teal kerchief band + bib + gold tag on the front/chest; the back view shows the knot instead of the tag, and the side rows keep the band/bib/tag visible. Attack slashes carry cream + guild-teal edges.',
            },
            'outline': hexcol(PALS['whiskers']['K']),
            'directionNotes': 'down and up are authored directly; left is authored as the profile facing left and right is its exact horizontal mirror (accent, slash and pose mirror with it).',
            'heroAccents': {h: hexcol(PALS[h]['A']) for h in ('pickle', 'tofu', 'bramble', 'pepper')},
            'heroAccentNote': 'Each v0.15.0 hero also carries its HUD accent colour on its prop/trim: Pickle violet scout satchel + compass, Tofu teal medic satchel + cross, Bramble pink watch badge + lantern fire, Pepper orange mail satchel. All eight heroes still share the guild teal kerchief + gold tag.',
            'sourceCredit': 'Faceset colour/personality reference: Ninja Adventure asset pack by Pixel-boy & AAA (CC0): Cat, CatOrange, Dog and Dog2 for the original four heroes, plus CatBlack, CatWhite, DogBlack and DogOrange for v0.15.0 (Pickle, Tofu, Bramble, Pepper). All pixels in these sheets are original; no faceset pixels were copied.',
        },
        'animations': ANIMATIONS,
        'frameColumns': FRAME_COLUMNS,
        'heroes': [
            {
                'id': h,
                'name': HERO_META[h]['name'],
                'species': HERO_META[h]['species'],
                'role': HERO_META[h]['role'],
                'tagline': HERO_META[h]['tagline'],
                'identity': HERO_META[h]['identity'],
                'faceReference': HERO_META[h]['faceSource'],
                'file': f'{h}.png',
                'sheet': f'{h}.png',
                'sheetWidth': SHEET_W,
                'sheetHeight': SHEET_H,
                'cell': CELL,
                'columns': COLS,
                'rowCount': ROWS,
                'directionOrder': list(DIRS),
                'directionRows': {d: i for i, d in enumerate(DIRS)},
                'rows': {d: i for i, d in enumerate(DIRS)},
                'animations': {k: {'frames': v['frames'], 'fps': v['fps'], 'loop': v['loop'],
                                   **({'hitFrame': v['hitFrame']} if 'hitFrame' in v else {})}
                               for k, v in ANIMATIONS.items()},
                'palette': hero_palette_json(h),
                'accent': 'guild teal neckerchief + gold tag',
            }
            for h in HERO_IDS
        ],
        'validation': {
            'sheetSize': [SHEET_W, SHEET_H],
            'cellsPerSheet': COLS * ROWS,
            'heroesValidated': len(HERO_IDS),
            'cellsPopulated': '40/40 per hero (every cell has opaque pixels)',
            'minOpaqueMarginPx': 1,
            'opaqueBoundsPerCell': 'x 1..18, y 1..18 inside each 20x20 cell',
            'alpha': '0 or 255 only (hard pixel edges, transparent background)',
            'paletteLocked': True,
            'distinctHeroes': True,
            'distinctFramesPerRow': '7-9 of 10 per row (idle B matches idle A except tail/breath/wink; hurt frames intentionally share a pose family)',
            'feet': 'standing poses end on the y=18 row (sole outline), pivot (10,18)',
        },
        'suggestedDraw': {
            'canvas2d': 'ctx.drawImage(img, frame * 20, row * 20, 20, 20, Math.round(x) - 10, Math.round(y) - 18, 20, 20) at 4x logical scale (or draw to a 320x180 offscreen buffer then upscale 4x nearest-neighbour).',
            'frameSelection': 'idle: frames[0..1] at 2.5 fps loop; walk: [2,3,4,5] at 10 fps loop; attack: [6,7] at 12 fps, apply hit on frame 7; hurt: [8]; downed: [9]. Row = directionRows[direction].',
        },
    }

# ============================================================================
# Sheet generation + validation
# ============================================================================
def build_hero_sheet(hero):
    im = Image.new('RGBA', (SHEET_W, SHEET_H), (0, 0, 0, 0))
    for r, d in enumerate(DIRS):
        for f in range(COLS):
            canvas = build_frame(hero, d, f)
            im.paste(canvas_to_img(canvas, PALS[hero]), (f * CELL, r * CELL))
    return im

def validate_sheets(sheets):
    """Hard checks for the delivery contract. Returns a list of report lines; raises on failure."""
    problems = []
    report = []
    all_hashes = {}
    import hashlib
    for h in HERO_IDS:
        im = sheets[h]
        if im.size != (SHEET_W, SHEET_H):
            problems.append(f'{h}: size {im.size} != {(SHEET_W, SHEET_H)}')
        if im.mode != 'RGBA':
            problems.append(f'{h}: mode {im.mode} != RGBA')
        px = im.load()
        pal = set(PALS[h].values())
        pal.discard((0, 0, 0, 0))
        cells_pop = 0
        min_margin = 99
        row_hashes = []
        for r in range(ROWS):
            frame_hashes = set()
            for c in range(COLS):
                opaque = 0
                minx, miny, maxx, maxy = 99, 99, -1, -1
                bad_alpha = 0
                bad_color = 0
                for y in range(CELL):
                    for x in range(CELL):
                        r_, g_, b_, a_ = px[c * CELL + x, r * CELL + y]
                        if a_ == 0:
                            continue
                        opaque += 1
                        if a_ != 255:
                            bad_alpha += 1
                        if (r_, g_, b_, a_) not in pal:
                            bad_color += 1
                        minx = min(minx, x); maxx = max(maxx, x)
                        miny = min(miny, y); maxy = max(maxy, y)
                if opaque == 0:
                    problems.append(f'{h} r{r} c{c}: empty cell')
                elif opaque < 40:
                    problems.append(f'{h} r{r} c{c}: only {opaque} opaque px (suspiciously empty)')
                if bad_alpha:
                    problems.append(f'{h} r{r} c{c}: {bad_alpha} non-255 semi-transparent px')
                if bad_color:
                    problems.append(f'{h} r{r} c{c}: {bad_color} px outside hand-authored palette')
                margin = min(minx, miny, CELL - 1 - maxx, CELL - 1 - maxy)
                min_margin = min(min_margin, margin)
                if margin < 1:
                    problems.append(f'{h} r{r} c{c}: content touches cell edge (margin {margin})')
                if opaque:
                    cells_pop += 1
                frame_hashes.add(hashlib.md5(bytes([0 if px[c*CELL+x, r*CELL+y][3] == 0 else 1 for y in range(CELL) for x in range(CELL)])).hexdigest())
            if len(frame_hashes) < 5:
                problems.append(f'{h} row {r}: only {len(frame_hashes)} distinct frames')
            row_hashes.append(len(frame_hashes))
        digest = hashlib.md5(im.tobytes()).hexdigest()
        all_hashes[h] = digest
        report.append(f'{h}: {im.size[0]}x{im.size[1]} {im.mode}, {cells_pop}/40 cells populated, min margin {min_margin}px, distinct frames/row {row_hashes}')
    if len(set(all_hashes.values())) != len(HERO_IDS):
        problems.append('hero sheets are not all visually distinct (hash collision)')
    # cross-check: same frame across heroes must not be identical
    for r in range(ROWS):
        for c in range(COLS):
            sigs = set()
            for h in HERO_IDS:
                im = sheets[h]
                sigs.add(hashlib.md5(im.crop((c * CELL, r * CELL, c * CELL + CELL, r * CELL + CELL)).tobytes()).hexdigest())
            if len(sigs) != len(HERO_IDS):
                problems.append(f'frame r{r} c{c}: identical across heroes')
    if problems:
        raise AssertionError('validation failed:\n  ' + '\n  '.join(problems))
    return report

# ============================================================================
# Preview contact sheet
# ============================================================================
def load_font(name, size):
    from PIL import ImageFont as _IF
    for d in ('/usr/share/fonts/TTF', '/usr/share/fonts/truetype/dejavu', '/usr/share/fonts/noto'):
        p = os.path.join(d, name)
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()

def build_preview(sheets):
    from PIL import ImageDraw, ImageFont
    S = PREVIEW_SCALE  # 8
    C = CELL * S      # 160
    GAP = 6
    W = 1840
    M = 36
    BG = (24, 26, 32)
    PANEL = (32, 35, 43)
    CELLBG = (43, 47, 58)
    TEXT = (234, 238, 244)
    MUTED = (148, 156, 170)
    TEAL = (46, 184, 168)
    TEAL_L = (124, 232, 212)
    GOLD = (247, 210, 88)
    BORDER = (56, 62, 76)

    title_f = load_font('DejaVuSans-Bold.ttf', 36)
    sub_f = load_font('DejaVuSans.ttf', 15)
    legend_f = load_font('DejaVuSans.ttf', 13)
    h2_f = load_font('DejaVuSans-Bold.ttf', 26)
    role_f = load_font('DejaVuSans.ttf', 15)
    tag_f = load_font('DejaVuSans.ttf', 13)
    grp_f = load_font('DejaVuSans-Bold.ttf', 12)
    num_f = load_font('DejaVuSans.ttf', 11)
    row_f = load_font('DejaVuSans-Bold.ttf', 14)
    rowsub_f = load_font('DejaVuSans.ttf', 10)
    small_b = load_font('DejaVuSans-Bold.ttf', 12)
    small_f = load_font('DejaVuSans.ttf', 11)
    mono_f = load_font('DejaVuSansMono.ttf', 11)
    name_f = load_font('DejaVuSans-Bold.ttf', 15)

    grid_x = M + 96
    grid_w = COLS * C + (COLS - 1) * GAP
    # vertical layout
    y = 30
    title = 'PAW & BONE'
    y_title = y
    y += 46
    y_sub = y
    y += 26
    y_leg = y
    y += 30
    y_panel = y
    game_h = 306
    y_after_panel = y_panel + game_h + 26
    # hero block height
    HEADER_H = 104
    rows_h = ROWS * (C + GAP) - GAP
    BLOCK_H = HEADER_H + rows_h + 34
    total_h = y_after_panel + len(HERO_IDS) * BLOCK_H + 98

    im = Image.new('RGBA', (W, total_h), BG)
    d = ImageDraw.Draw(im)

    # ---- header ----
    d.text((M, y_title), title, font=title_f, fill=TEXT)
    tw = d.textlength(title, font=title_f)
    d.text((M + tw + 14, y_title + 12), 'GUILD HEROES', font=load_font('DejaVuSans-Bold.ttf', 20), fill=TEAL_L)
    gw = d.textlength('GUILD HEROES', font=load_font('DejaVuSans-Bold.ttf', 20))
    d.text((M + tw + 14 + gw + 14, y_title + 16), 'v0.15.0', font=load_font('DejaVuSans-Bold.ttf', 15), fill=GOLD)
    sub = 'Original 20x20 top-down pixel sprites for eight playable heroes  -  4 directions x 10 frames  -  hand-authored palette'
    d.text((M, y_sub), sub, font=sub_f, fill=MUTED)
    leg = 'cell 20x20  |  sheet 200x80  |  pivot (10, 18)  |  rows: down, left, right, up  |  cols: 0-1 idle, 2-5 walk, 6-7 attack, 8 hurt, 9 downed  |  min margin 1px'
    d.text((M, y_leg), leg, font=legend_f, fill=(170, 178, 192))
    # accent line
    d.line([(M, y_leg - 8), (W - M, y_leg - 8)], fill=BORDER, width=1)

    # ---- game-scale strip (two rows of four heroes) ----
    d.rounded_rectangle([M, y_panel, W - M, y_panel + game_h], radius=10, fill=PANEL, outline=BORDER)
    d.text((M + 18, y_panel + 12), 'GAME SCALE  4x', font=small_b, fill=TEAL_L)
    d.text((M + 150, y_panel + 12), '320x180 native pixel world, 16px tiles  -  how the rig reads in play', font=small_f, fill=MUTED)
    strip_frames = [('down', 0), ('left', 2), ('right', 7), ('up', 0)]
    strip_labels = ['down idle', 'left walk', 'right attack', 'up idle']
    pitch = (W - 2 * M - 36) // 4
    for i, h in enumerate(HERO_IDS):
        row_i, col_i = divmod(i, 4)
        bx = M + 18 + col_i * pitch
        by = y_panel + 38 + row_i * 138
        d.text((bx, by), HERO_META[h]['name'], font=name_f, fill=TEXT)
        sw = d.textlength(HERO_META[h]['name'], font=name_f)
        d.text((bx + sw + 8, by + 3), HERO_META[h]['species'].upper(), font=small_f, fill=MUTED)
        for k, (dr, fr) in enumerate(strip_frames):
            cell = sheets[h].crop((fr * CELL, DIRS.index(dr) * CELL, fr * CELL + CELL, DIRS.index(dr) * CELL + CELL))
            cell4 = cell.resize((80, 80), Image.NEAREST)
            x0 = bx + k * 88
            y0 = by + 24
            d.rounded_rectangle([x0 - 2, y0 - 2, x0 + 82, y0 + 82], radius=4, fill=CELLBG)
            im.alpha_composite(cell4, (x0, y0))
            d.text((x0 + 2, y0 + 86), strip_labels[k], font=small_f, fill=MUTED)

    # ---- hero contact blocks ----
    y = y_after_panel
    groups = [('IDLE', 0, 1), ('WALK', 2, 5), ('ATTACK', 6, 7), ('HURT', 8, 8), ('DOWNED', 9, 9)]
    for h in HERO_IDS:
        meta = HERO_META[h]
        # header
        d.text((M, y), meta['name'], font=h2_f, fill=TEXT)
        nw = d.textlength(meta['name'], font=h2_f)
        d.text((M + nw + 14, y + 10), f"{meta['species']}  -  {meta['role']}", font=role_f, fill=TEAL_L)
        d.text((M, y + 36), meta['tagline'], font=tag_f, fill=MUTED)
        # palette chips on the right
        chip_keys = ['G', 'L', 'D', 'R', 'N', 'T', 'Y', 'S']
        for extra in ('A', 'F', 'H', 'e'):
            if extra in PALS[h]:
                chip_keys.append(extra)
        pal = PALS[h]
        cx = W - M - len(chip_keys) * 22
        d.text((cx - 54, y + 10), 'palette', font=small_f, fill=MUTED)
        for k, key in enumerate(chip_keys):
            col = pal.get(key, (0, 0, 0, 0))[:3]
            d.rounded_rectangle([cx + k * 22, y + 7, cx + k * 22 + 15, y + 22], radius=3, fill=col, outline=(20, 22, 26))
        # group labels + lines
        gy = y + 62
        for label, c0, c1 in groups:
            x0 = grid_x + c0 * (C + GAP)
            x1 = grid_x + c1 * (C + GAP) + C
            d.text(((x0 + x1) // 2, gy), label, font=grp_f, fill=TEXT if label != 'DOWNED' else TEAL_L, anchor='ma')
            d.line([(x0, gy + 18), (x1, gy + 18)], fill=TEAL if label in ('ATTACK', 'DOWNED') else BORDER, width=2)
            for c in range(c0, c1 + 1):
                d.text((grid_x + c * (C + GAP) + C // 2, gy + 24), str(c), font=num_f, fill=MUTED, anchor='ma')
        # rows
        for r, dr in enumerate(DIRS):
            ry = y + HEADER_H + r * (C + GAP)
            d.text((grid_x - 16, ry + 62), dr.upper(), font=row_f, fill=TEXT, anchor='ra')
            d.text((grid_x - 16, ry + 82), f'row {r}', font=rowsub_f, fill=MUTED, anchor='ra')
            if dr == 'right':
                d.text((grid_x - 16, ry + 98), 'mirror of left', font=rowsub_f, fill=(110, 118, 132), anchor='ra')
            for c in range(COLS):
                rx = grid_x + c * (C + GAP)
                d.rounded_rectangle([rx - 2, ry - 2, rx + C + 2, ry + C + 2], radius=5, fill=CELLBG)
                cell = sheets[h].crop((c * CELL, r * CELL, c * CELL + CELL, r * CELL + CELL)).resize((C, C), Image.NEAREST)
                im.alpha_composite(cell, (rx, ry))
                # subtle frame highlight for idle/walk/attack groups
                if c in (0, 1):
                    d.rounded_rectangle([rx - 2, ry - 2, rx + C + 2, ry + C + 2], radius=5, outline=(52, 80, 84), width=1)
                elif c in (2, 3, 4, 5):
                    d.rounded_rectangle([rx - 2, ry - 2, rx + C + 2, ry + C + 2], radius=5, outline=(50, 58, 72), width=1)
                elif c in (6, 7):
                    d.rounded_rectangle([rx - 2, ry - 2, rx + C + 2, ry + C + 2], radius=5, outline=(72, 96, 92), width=1)
        # identity note + divider
        d.text((M, y + HEADER_H + rows_h + 10), meta['identity'], font=tag_f, fill=(130, 138, 152))
        d.line([(M, y + BLOCK_H - 6), (W - M, y + BLOCK_H - 6)], fill=BORDER, width=1)
        y += BLOCK_H

    # ---- footer ----
    y += 8
    foot1 = 'Right rows are exact horizontal mirrors of the authored left rows (slash FX, accent and pose mirror with them).  Pivot (10, 18); content stays inside a 1px transparent margin.'
    foot2 = 'Sprites and build script are original work for Paw & Bone.  Faceset colour/personality reference: Ninja Adventure asset pack (Pixel-boy & AAA, CC0) - no source pixels copied.'
    foot3 = 'v0.15.0 adds Pickle (guild scout), Tofu (guild medic), Bramble (night watch) and Pepper (guild courier) - see heroes-v15-preview.png for a focused four-hero sheet.'
    d.text((M, y), foot1, font=small_f, fill=(140, 148, 162))
    d.text((M, y + 20), foot2, font=small_f, fill=(110, 118, 132))
    d.text((M, y + 40), foot3, font=small_f, fill=(110, 118, 132))
    d.text((W - M, y), 'generated by heroes-gen.py', font=mono_f, fill=(110, 118, 132), anchor='ra')
    return im.convert('RGB')

def build_v15_preview(sheets):
    """Focused contact sheet for the four v0.15.0 heroes.

    Rows = heroes; each row shows all four directions x (idle A frame 0,
    attack strike frame 7), plus name/role, accent colour, palette, tagline
    and identity.  Scale 10x so the new rigs can be judged at a glance."""
    from PIL import ImageDraw
    S = 10
    C = CELL * S          # 200
    GAP = 8
    M = 36
    W = 1840
    GRID_X = M + 104
    BG = (24, 26, 32)
    PANEL = (27, 30, 37)
    CELLBG = (43, 47, 58)
    TEXT = (234, 238, 244)
    MUTED = (148, 156, 170)
    TEAL = (46, 184, 168)
    TEAL_L = (124, 232, 212)
    GOLD = (247, 210, 88)
    BORDER = (56, 62, 76)
    NEW_HEROES = ['pickle', 'tofu', 'bramble', 'pepper']
    FRAMES = [('idle A  (frame 0)', 0), ('attack strike  (frame 7)', 7)]

    title_f = load_font('DejaVuSans-Bold.ttf', 36)
    sub_f = load_font('DejaVuSans.ttf', 15)
    legend_f = load_font('DejaVuSans.ttf', 13)
    h2_f = load_font('DejaVuSans-Bold.ttf', 28)
    role_f = load_font('DejaVuSans.ttf', 16)
    tag_f = load_font('DejaVuSans.ttf', 13)
    grp_f = load_font('DejaVuSans-Bold.ttf', 13)
    cell_f = load_font('DejaVuSans.ttf', 11)
    small_b = load_font('DejaVuSans-Bold.ttf', 12)
    small_f = load_font('DejaVuSans.ttf', 11)
    mono_f = load_font('DejaVuSansMono.ttf', 11)
    palk = ['G', 'L', 'D', 'R', 'r', 'N', 'F', 'f', 'A', 'a', 'H', 'n', 'e', 'P']

    total_h = 138 + len(NEW_HEROES) * 352 + 92
    im = Image.new('RGBA', (W, total_h), BG)
    d = ImageDraw.Draw(im)

    # ---- header ----
    d.text((M, 30), 'PAW & BONE', font=title_f, fill=TEXT)
    tw = d.textlength('PAW & BONE', font=title_f)
    d.text((M + tw + 14, 42), 'v0.15.0  NEW GUILD HEROES', font=load_font('DejaVuSans-Bold.ttf', 20), fill=GOLD)
    d.text((M, 78), 'Four new playable heroes  -  hand-authored 20x20 top-down pixel sprites  -  4 directions x 10 frames  -  200x80 sheets',
           font=sub_f, fill=MUTED)
    d.text((M, 104), 'each row: one hero  |  8 cells: DOWN, LEFT, RIGHT (mirror of left), UP  x  idle A (frame 0) + attack strike (frame 7)  |  shared guild teal kerchief + gold tag  |  10x',
           font=legend_f, fill=(170, 178, 192))
    d.line([(M, 126), (W - M, 126)], fill=BORDER, width=1)

    y = 138
    for h in NEW_HEROES:
        meta = HERO_META[h]
        pal = PALS[h]
        d.rounded_rectangle([M - 12, y - 8, W - M + 12, y + 336], radius=10, fill=PANEL, outline=BORDER)
        # name / species / role
        d.text((M + 4, y), meta['name'], font=h2_f, fill=TEXT)
        nw = d.textlength(meta['name'], font=h2_f)
        d.text((M + 4 + nw + 14, y + 9), f"{meta['species']}  -  {meta['role']}", font=role_f, fill=TEAL_L)
        d.text((M + 4, y + 38), meta['tagline'], font=tag_f, fill=MUTED)
        # accent colour swatch + hex (top right)
        acc = PALS[h]['A']
        d.rounded_rectangle([W - M - 16, y + 5, W - M, y + 21], radius=4, fill=acc[:3], outline=(20, 22, 26))
        d.text((W - M - 24, y + 8), hexcol(acc) + ' accent', font=mono_f, fill=TEAL_L, anchor='ra')
        # palette chips (right of the name line)
        keys = [k for k in palk if k in pal]
        cx = W - M - 150 - len(keys) * 22
        d.text((cx - 52, y + 12), 'palette', font=small_f, fill=MUTED)
        for k, key in enumerate(keys):
            d.rounded_rectangle([cx + k * 22, y + 8, cx + k * 22 + 15, y + 23], radius=3, fill=pal[key][:3], outline=(20, 22, 26))
        # direction group labels
        gy = y + 56
        for di, dr in enumerate(DIRS):
            x0 = GRID_X + 2 * di * (C + GAP)
            x1 = x0 + 2 * C + GAP
            label = dr.upper() + ('  (mirror)' if dr == 'right' else '')
            d.text(((x0 + x1) // 2, gy), label, font=grp_f, fill=TEAL_L if dr == 'right' else TEXT, anchor='ma')
            d.line([(x0, gy + 18), (x1, gy + 18)], fill=TEAL if di % 2 == 0 else BORDER, width=2)
        # cells
        yc = y + 84
        for di, dr in enumerate(DIRS):
            row = DIRS.index(dr)
            for fj, (flabel, fr) in enumerate(FRAMES):
                ci = 2 * di + fj
                rx = GRID_X + ci * (C + GAP)
                d.rounded_rectangle([rx - 3, yc - 3, rx + C + 3, yc + C + 3], radius=6, fill=CELLBG)
                if fr == 7:
                    d.rounded_rectangle([rx - 3, yc - 3, rx + C + 3, yc + C + 3], radius=6, outline=(72, 96, 92), width=2)
                elif fr == 0:
                    d.rounded_rectangle([rx - 3, yc - 3, rx + C + 3, yc + C + 3], radius=6, outline=(52, 80, 84), width=2)
                cell = sheets[h].crop((fr * CELL, row * CELL, fr * CELL + CELL, row * CELL + CELL)).resize((C, C), Image.NEAREST)
                im.alpha_composite(cell, (rx, yc))
                d.text((rx + C // 2, yc + C + 7), flabel, font=cell_f, fill=MUTED, anchor='ma')
        d.text((M + 4, y + 312), meta['identity'], font=tag_f, fill=(160, 168, 182))
        y += 352

    y += 2
    d.text((M, y), 'Full 10-frame sheets: pickle.png / tofu.png / bramble.png / pepper.png.  All eight heroes together: heroes-preview.png.  Pivot (10, 18); content stays inside a 1px transparent margin.',
           font=small_f, fill=(140, 148, 162))
    d.text((M, y + 20), 'Sprites and build script are original work for Paw & Bone.  Faceset colour/personality reference: Ninja Adventure asset pack by Pixel-boy & AAA (CC0) - no source pixels copied.',
           font=small_f, fill=(110, 118, 132))
    d.text((W - M, y), 'generated by heroes-gen.py', font=mono_f, fill=(110, 118, 132), anchor='ra')
    return im.convert('RGB')

# ============================================================================
# Main
# ============================================================================
def main():
    os.makedirs(HERE, exist_ok=True)
    sheets = {}
    for h in HERO_IDS:
        sheets[h] = build_hero_sheet(h)
    report = validate_sheets(sheets)
    for line in report:
        print('OK  ' + line)
    for h in HERO_IDS:
        sheets[h].save(os.path.join(HERE, f'{h}.png'))
    manifest = build_manifest()
    with open(os.path.join(HERE, 'heroes.json'), 'w') as f:
        json.dump(manifest, f, indent=2)
        f.write('\n')
    preview = build_preview(sheets)
    preview.save(os.path.join(HERE, 'heroes-preview.png'))
    v15 = build_v15_preview(sheets)
    v15.save(os.path.join(HERE, 'heroes-v15-preview.png'))
    print('OK  heroes.json written')
    print(f'OK  heroes-preview.png written ({preview.size[0]}x{preview.size[1]}, {PREVIEW_SCALE}x contact sheet)')
    print(f'OK  heroes-v15-preview.png written ({v15.size[0]}x{v15.size[1]}, 10x focused sheet for pickle/tofu/bramble/pepper)')
    print('OK  all deliverables written to', HERE)

if __name__ == '__main__':
    if '--faces' in sys.argv:
        src = None
        if '--faces-source' in sys.argv:
            src = sys.argv[sys.argv.index('--faces-source') + 1]
        for hero, path in extract_v15_faces(src):
            im = Image.open(path)
            print(f'OK  {hero}-face.png written ({im.size[0]}x{im.size[1]} {im.mode}, NEAREST from 152x152 crop)')
    elif '--test-all' in sys.argv:
        os.makedirs(os.path.join(HERE, '.tmp'), exist_ok=True)
        for h in HERO_IDS:
            im = build_hero_sheet(h)
            im.save(os.path.join(HERE, '.tmp', f'all-{h}.png'))
        print('test sheets written')
    else:
        main()
