#!/usr/bin/env python3
"""Validate the four skirmish ("approach") rooms for Paw & Bone v0.19.0.

Reads the authoritative skirmish.json (lead-owned; never edited here) and checks the
art in web/assets/rooms/ against it:

  * deliverables: the four skirmishN-*.png (320x180, opaque), exact 4x nearest previews
    (1280x720), previews/skirmish-contact.png (1280x720, the 4 current rooms in order),
    SKIRMISH_NOTES.md, _build/build_skirmish.py
  * skirmish.json parses and is wired to the expected files: 4 skirmish floors (ids 1-4,
    biomes forest/desert/ruins/vault, bg assets/rooms/skirmishN-*.png), expected solids,
    hazards (rects + types), covers, player/enemy spawns and exactly TWO south doors:
    LEFT x84 y136 w28 h14 (SIDE -> side) and RIGHT x208 y136 w28 h14 (NEXT -> next)
  * clear-floor openness vs the wired solids: only the frames plus (vault) the two corner
    columns [22,56,12,40] / [286,56,12,40] may exist; maps 1-3 have no interior props; the
    clear arena reads as open floor (no baked props/hazards besides the one wired patch)
  * closed top border [0,0,320,38]: data + the top-centre strip reads as border, not floor
    (canopy, dune, temple wall/slab + cat plaque, brick wall)
  * TWO open bottom exits (v0.19):
      - maps 1-3: continuous bottom border [0,154,320,26]; both lanes x84..112 and
        x208..236 are clear floor from y126 to the border line y154 (triggers y136..150),
        with no hazard/objects; the bottom border under both lanes is continuous border art;
      - vault: guardian-style bottom wall [0,150,82,30] + [114,150,92,30] + [238,150,82,30]
        with BOTH gate mouths open (x82..114 and x206..238): dark passages confined to the
        two gate mouths, brick wall between them and outside them;
  * exactly one baked hazard at the wired rect/type (mire, quicksand, thorns, floor spikes):
    its visual signature is present inside the rect, fully contained in it, and there are
    ZERO signature pixels anywhere else in the image (no second hazard visual)
  * the runtime crate spot [160,84,16,16], the four player spawns, the enemy spawns and
    BOTH exit lanes/approaches are clear floor (no hazard / baked object / door leaf)
  * a 2px-grid flood fill at player radius 7: spawns, crate spot, BOTH exits, both gate
    mouths, the floor under the closed top border and the arena corners are reachable;
    no sealed floor

Output: one summary line per room and `N checks, 0 errors, 0 warnings` on success;
exits non-zero if any check fails.
"""
import json
import os
import sys

sys.dont_write_bytecode = True      # keep _build/ free of __pycache__

from collections import Counter, deque  # noqa: E402

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOMS = os.path.dirname(HERE)
WEB = os.path.dirname(os.path.dirname(ROOMS))
SRC = os.path.join(HERE, 'out')
SKIRMISH_JSON = os.path.join(ROOMS, 'skirmish.json')
CONTACT = os.path.join(ROOMS, 'previews', 'skirmish-contact.png')
NOTES = os.path.join(ROOMS, 'SKIRMISH_NOTES.md')
BUILD = os.path.join(HERE, 'build_skirmish.py')

W, H = 320, 180
PLAYER_R = 7
NAMES = {1: 'forest', 2: 'desert', 3: 'ruins', 4: 'vault'}
OUT = {1: 'skirmish1-forest', 2: 'skirmish2-desert', 3: 'skirmish3-ruins', 4: 'skirmish4-vault'}
WALK = {1: (12, 38, 308, 154), 2: (12, 38, 308, 154), 3: (12, 38, 308, 154), 4: (12, 38, 308, 150)}
TOP = (0, 0, 320, 38)
SIDE_W = 12
RIGHT_LANE = (208, 136, 28, 18)          # right exit lane: trigger y136..150, floor to the border
RIGHT_TRIGGER = (208, 136, 28, 14)       # the wired right door trigger rect
RIGHT_APPROACH = (208, 126, 28, 24)      # right approach kept clear (x208..236, y126..150)
LEFT_LANE = (84, 136, 28, 18)            # left exit lane: trigger y136..150, floor to the border
LEFT_TRIGGER = (84, 136, 28, 14)         # the wired left door trigger rect
LEFT_APPROACH = (84, 126, 28, 24)        # left approach kept clear (x84..112, y126..150)
CRATE = (160, 84, 16, 16)                # runtime crate cover
GATE_LEFT = (82, 150, 32, 30)            # vault: left gate mouth (behind the left lane)
GATE_RIGHT = (206, 150, 32, 30)          # vault: right gate mouth (behind the right lane)
GATE_MOUTHS = (GATE_LEFT, GATE_RIGHT)
EXITS = (('left', LEFT_TRIGGER, LEFT_APPROACH, LEFT_LANE),
         ('right', RIGHT_TRIGGER, RIGHT_APPROACH, RIGHT_LANE))
VAULT_COLUMNS = ((22, 56, 12, 40), (286, 56, 12, 40))
VAULT_COLUMN_ART = ((20, 48, 16, 48), (284, 48, 16, 48))   # full column sprites (overhang is walkable)

EXPECT = {
    1: dict(name='Glade Skirmish', biome='forest',
            solids=[(0, 0, 320, 38), (0, 38, 12, 116), (308, 38, 12, 116), (0, 154, 320, 26)],
            hazard=(36, 108, 44, 22, 1), enemy=[(64, 56), (128, 54), (192, 54), (256, 56)]),
    2: dict(name='Oasis Skirmish', biome='desert',
            solids=[(0, 0, 320, 38), (0, 38, 12, 116), (308, 38, 12, 116), (0, 154, 320, 26)],
            hazard=(244, 104, 48, 24, 1), enemy=[(64, 56), (128, 54), (192, 54), (256, 56)]),
    3: dict(name='Ruins Skirmish', biome='ruins',
            solids=[(0, 0, 320, 38), (0, 38, 12, 116), (308, 38, 12, 116), (0, 154, 320, 26)],
            hazard=(36, 108, 48, 20, 0), enemy=[(64, 56), (128, 54), (192, 54), (256, 56)]),
    4: dict(name='Vault Antechamber', biome='vault',
            solids=[(0, 0, 320, 38), (0, 38, 12, 112), (308, 38, 12, 112),
                    (0, 150, 82, 30), (114, 150, 92, 30), (238, 150, 82, 30),
                    (22, 56, 12, 40), (286, 56, 12, 40)],
            hazard=(246, 102, 32, 32, 0), enemy=[(160, 60), (64, 92), (256, 92)]),
}
PLAYER = [(140, 138), (180, 138), (122, 120), (198, 120)]
COVERS = [(160, 84, 16, 16, 3)]
DOORS = [
    {'x': 84, 'y': 136, 'w': 28, 'h': 14, 'side': 'south', 'label': 'SIDE', 'to': 'side'},
    {'x': 208, 'y': 136, 'w': 28, 'h': 14, 'side': 'south', 'label': 'NEXT', 'to': 'next'},
]

# hazard visual signatures (same colours as the approved combat arenas)
HAZ_SIG = {
    1: ([(28, 24, 12), (42, 34, 18)], 60, (0.85, 0.80)),     # mud rim / bubble ring
    2: ([(112, 52, 30), (96, 44, 26)], 100, (0.85, 0.80)),   # quicksand spiral dark / rim
    3: ([(98, 189, 32)], 80, (0.80, 0.55)),                  # 8-bit thorn vines
    4: ([(60, 159, 156)], 24, (0.0, 0.0)),                   # 0x72 spike teal (tips only)
}

# ---- flat floor palettes (what counts as open, walkable floor incl. flat floor detail)
FOREST_FLOOR = [(51, 121, 3), (51, 118, 4), (50, 116, 4), (58, 138, 44), (52, 128, 40), (44, 112, 34),
                (159, 108, 63), (155, 105, 60), (176, 116, 62), (132, 80, 42)]
SAND_COLS = [(255, 255, 139), (254, 254, 138), (252, 252, 137), (251, 251, 137), (253, 253, 138),
             (244, 244, 133), (233, 233, 127), (250, 250, 166), (240, 238, 120), (255, 255, 150)]
DESERT_DETAIL = [(255, 251, 176), (232, 211, 126), (224, 202, 118),    # wind-ripple highlight/trough
                 (198, 162, 112), (214, 180, 124), (176, 140, 96),     # pebbles
                 (190, 152, 104), (204, 170, 114), (240, 222, 136), (224, 200, 124)]
RUINS_DETAIL = [(212, 182, 112), (248, 228, 164), (76, 54, 88),        # gold rune inlay + its shadow
                (72, 52, 88), (178, 152, 190),                       # hairline cracks
                (176, 150, 190), (214, 190, 224), (112, 88, 128),    # stone chips
                (172, 131, 106), (224, 200, 130)]                    # sand-drift grains

VAULT_BRICK = [(72, 59, 58), (34, 34, 34), (119, 92, 85), (170, 141, 122), (211, 191, 169)]

errors = []
warnings = []
checks = [0]


def ok(cond, msg):
    checks[0] += 1
    if not cond:
        errors.append(msg)
    return bool(cond)


def overlap(a, b):
    return not (a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1])


def in_rect(x, y, r):
    return r[0] <= x < r[0] + r[2] and r[1] <= y < r[1] + r[3]


def circle_hits_rect(cx, cy, r, rect):
    nx = min(max(cx, rect[0]), rect[0] + rect[2])
    ny = min(max(cy, rect[1]), rect[1] + rect[3])
    return (cx - nx) ** 2 + (cy - ny) ** 2 < r * r


def clip_area(a, b):
    return max(0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])) * max(0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))


def rect_covered(solids, rect):
    for s in solids:
        if s[0] <= rect[0] and s[1] <= rect[1] and s[0] + s[2] >= rect[0] + rect[2] and s[1] + s[3] >= rect[1] + rect[3]:
            return True
    return False


def frac_cols(sub, cols):
    m = np.zeros(sub.shape[:2], bool)
    for c in cols:
        m |= np.all(sub == np.array(c, dtype=np.uint8), axis=-1)
    return float(m.mean())


def rgb_split(a):
    return a[..., 0].astype(int), a[..., 1].astype(int), a[..., 2].astype(int)


def floor_like(fid, sub):
    """Pixels that read as open, walkable floor for this biome (base material + the flat
    floor motif painted for that room: trail/leaves, ripples/pebbles, flagstones/runes/
    sand drifts, slab grid/seal/grates)."""
    r, g, b = rgb_split(sub)
    if fid == 1:      # grass or dirt trail (incl. leaves, shaded rims, grass specks)
        green = (g > r + 15) & (g > b + 15) & (g > 55)
        dirt = (r > 90) & (r > g + 16) & (g > b + 6)
        return green | dirt
    if fid == 2:      # yellow sand (incl. edge/contact shading) + ripples + pebbles
        m = (r > 200) & (g > 195) & (b > 80) & (b < 205) & (np.abs(r - g) <= 12)
        for c in DESERT_DETAIL:
            m |= (r == c[0]) & (g == c[1]) & (b == c[2])
        return m
    if fid == 3:      # purple courtyard flagstones (tints, seams, highlights), gold runes,
        # cracks, sand drifts and stone chips; warm tan = sand grains
        purple = (b > g + 8) & (b > 60) & (r > 45)
        warm = (r > 180) & (g > 160) & (b < 190)
        tan = (r > 120) & (r > g + 15) & (g > b + 10) & (b < 150)
        m = purple | warm | tan
        for c in RUINS_DETAIL:
            m |= (r == c[0]) & (g == c[1]) & (b == c[2])
        return m
    # vault: warm stone floor, slab grooves/bevels, paw seal, iron grate, contact shadows
    return (r >= 10) & (r < 230) & (np.abs(r - g) < 58) & (np.abs(g - b) < 46) & (r >= g - 6) & (b <= r + 16)


def dark_mask(sub, limit=85):
    return sub.astype(int).sum(axis=2) < limit


def hazard_mask(a, fid):
    m = np.zeros((H, W), bool)
    for c in HAZ_SIG[fid][0]:
        m |= np.all(a == np.array(c, dtype=np.uint8), axis=-1)
    return m


def load_ruins_sprites():
    """Palettes of the old room's cat plaque and two orange columns (top-border art)."""
    path = os.path.join(SRC, 'floor3-ruins.png')
    if not os.path.exists(path):
        return [], []
    old = np.array(Image.open(path).convert('RGB'))

    def pal(box, n=14):
        x0, y0, x1, y1 = box
        return [tuple(int(v) for v in c) for c, _ in Counter(map(tuple, old[y0:y1, x0:x1].reshape(-1, 3))).most_common(n)]

    return pal((116, 28, 130, 44)), pal((136, 26, 152, 58)) + pal((168, 26, 184, 58))


CAT_PAL, COL_PAL = load_ruins_sprites()


def main():
    # ---------------------------------------------------------------- skirmish.json
    ok(os.path.exists(SKIRMISH_JSON), f'skirmish.json missing at {SKIRMISH_JSON}')
    if not os.path.exists(SKIRMISH_JSON):
        print(f'\n{checks[0]} checks, {len(errors)} errors, {len(warnings)} warnings')
        for e in errors:
            print('  ERROR:', e)
        return 1
    try:
        with open(SKIRMISH_JSON, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:                                  # noqa: BLE001
        print(f'ERROR: skirmish.json does not parse: {e}')
        print('0 checks, 1 errors, 0 warnings')
        return 1
    ok(isinstance(data, dict), 'skirmish.json: top level is not an object')
    ok(isinstance(data.get('version'), str) and data.get('version') != '', 'skirmish.json: version string missing')
    floors = data.get('floors', [])
    ok(isinstance(floors, list) and len(floors) == 4, f'skirmish.json: expected 4 floors, found {len(floors) if isinstance(floors, list) else "?"}')
    by_id = {}
    for fl in floors if isinstance(floors, list) else []:
        fid = int(fl.get('id', -1))
        ok(fid not in by_id, f'skirmish.json: duplicate floor id {fid}')
        by_id[fid] = fl
    ok(sorted(by_id) == [1, 2, 3, 4], f'skirmish.json: floor ids {sorted(by_id)} != [1, 2, 3, 4]')

    bound = {}
    for fid in (1, 2, 3, 4):
        ex = EXPECT[fid]
        tag = f'skirmish {fid} ({NAMES[fid]})'
        fl = by_id.get(fid)
        if not ok(fl is not None, f'{tag}: floor missing from skirmish.json'):
            continue
        bound[fid] = fl
        ok(str(fl.get('name', '')) == ex['name'], f'{tag}: name {fl.get("name")!r} != {ex["name"]!r}')
        ok(str(fl.get('stage', '')) == 'skirmish', f'{tag}: stage {fl.get("stage")!r} != "skirmish"')
        ok(str(fl.get('biome', '')) == ex['biome'], f'{tag}: biome {fl.get("biome")!r} != {ex["biome"]!r}')
        exp_bg = f'assets/rooms/{OUT[fid]}.png'
        ok(str(fl.get('bg', '')) == exp_bg, f'{tag}: bg {fl.get("bg")!r} != {exp_bg!r} (skirmishN-*.png wiring)')
        bg_path = os.path.join(WEB, str(fl.get('bg', '')))
        ok(os.path.exists(bg_path), f'{tag}: bg file does not exist: {bg_path}')
        ok(os.path.exists(os.path.join(ROOMS, OUT[fid] + '-preview.png')), f'{tag}: preview {OUT[fid]}-preview.png missing')
        # solids / hazards / covers / spawns / doors exactly as wired in the brief
        solids = [tuple(int(v) for v in r) for r in fl.get('solids', [])]
        ok(sorted(solids) == sorted(ex['solids']),
           f'{tag}: solids {solids} != expected {ex["solids"]}')
        hazards = [tuple(int(v) for v in h) for h in fl.get('hazards', [])]
        ok(hazards == [ex['hazard']], f'{tag}: hazards {hazards} != expected [{ex["hazard"]}]')
        covers = [tuple(int(v) for v in c) for c in fl.get('covers', [])]
        ok(sorted(covers) == sorted(COVERS), f'{tag}: covers {covers} != expected {COVERS}')
        ok([tuple(int(v) for v in p) for p in fl.get('playerSpawns', [])] == PLAYER,
           f'{tag}: playerSpawns {fl.get("playerSpawns")} != {PLAYER}')
        ok([tuple(int(v) for v in p) for p in fl.get('enemySpawns', [])] == ex['enemy'],
           f'{tag}: enemySpawns {fl.get("enemySpawns")} != {ex["enemy"]}')
        doors = fl.get('doors', [])
        ok(len(doors) == 2, f'{tag}: expected exactly 2 doors (left SIDE + right NEXT), found {len(doors)}')
        by_door_x = {}
        for d in doors:
            by_door_x[int(d.get('x', -1))] = d
        ok(sorted(by_door_x) == [84, 208], f'{tag}: doors at x {sorted(by_door_x)} != [84, 208] (left SIDE + right NEXT)')
        for exp_d in DOORS:
            d = by_door_x.get(exp_d['x'])
            ok(d is not None and all(d.get(k) == v for k, v in exp_d.items()),
               f'{tag}: door at x{exp_d["x"]} is {d} != {exp_d}')
        # geometry sanity of the wired data
        for r in solids:
            ok(r[0] >= 0 and r[1] >= 0 and r[0] + r[2] <= W and r[1] + r[3] <= H, f'{tag}: solid outside canvas {r}')
            ok(r[2] > 0 and r[3] > 0, f'{tag}: empty solid {r}')
        ok(TOP in solids, f'{tag}: closed top border {TOP} missing from solids')
        for (lx, rw) in ((0, SIDE_W), (W - SIDE_W, SIDE_W)):
            exp_side = (lx, 38, rw, WALK[fid][3] - 38)
            ok(exp_side in solids, f'{tag}: 12px side border {exp_side} missing from solids')
        if fid == 4:
            ok((0, 150, 82, 30) in solids and (114, 150, 92, 30) in solids and (238, 150, 82, 30) in solids,
               f'{tag}: vault bottom wall must be [0,150,82,30] + [114,150,92,30] + [238,150,82,30] (two open gates)')
            for gm in GATE_MOUTHS:
                ok(not any(overlap(s, gm) for s in solids), f'{tag}: a solid blocks gate mouth {gm}')
            for wall in ((0, 150, 82, 30), (114, 150, 92, 30), (238, 150, 82, 30)):
                ok(rect_covered(solids, wall), f'{tag}: vault bottom wall piece {wall} missing')
            for c in VAULT_COLUMNS:
                ok(c in solids, f'{tag}: vault corner column solid {c} missing')
        else:
            ok((0, 154, 320, 26) in solids, f'{tag}: continuous bottom border [0,154,320,26] missing')
            ok(rect_covered(solids, (0, 154, 320, 26)), f'{tag}: bottom border must cover the full width continuously')
        haz_rect = (ex['hazard'][0], ex['hazard'][1], ex['hazard'][2], ex['hazard'][3])
        ok(not any(overlap(s, haz_rect) for s in solids),
           f'{tag}: a solid overlaps the hazard rect')
        # blocked area in the clear arena: frames only (+ vault columns)
        clear = (12, 38, 296, WALK[fid][3] - 38)
        blockers = [r for r in solids if clip_area(r, clear) > 0]
        allowed_props = list(VAULT_COLUMNS) if fid == 4 else []
        ok(all(r in allowed_props for r in blockers),
           f'{tag}: non-frame solid intrudes into the clear arena: {[r for r in blockers if r not in allowed_props]}')
        in_clear = sum(clip_area(r, clear) for r in blockers)
        ok(all(clip_area(p, clear) <= 480 for p in allowed_props), f'{tag}: a vault column blocks >480px^2 of the clear arena')
        ok(in_clear <= 960, f'{tag}: props block {in_clear}px^2 of the clear arena (max 960)')
        # spawns / crate / doors clear of solids and hazard
        hx, hy, hw, hh, htype = ex['hazard']
        for p in PLAYER:
            ok(not any(circle_hits_rect(p[0], p[1], PLAYER_R, r) for r in solids), f'{tag}: player spawn {p} blocked by a solid')
            ok(not in_rect(p[0], p[1], (hx, hy, hw, hh)), f'{tag}: player spawn {p} inside the hazard rect')
        for p in ex['enemy']:
            ok(not any(in_rect(p[0], p[1], r) for r in solids), f'{tag}: enemy spawn {p} inside a solid')
            ok(not circle_hits_rect(p[0], p[1], 6, (hx, hy, hw, hh)), f'{tag}: enemy spawn {p} too close to the hazard')
        for c in COVERS:
            ok(not any(overlap(c, r) for r in solids), f'{tag}: crate spot {c[:4]} blocked by a solid')
            ok(not overlap(c[:4], (hx, hy, hw, hh)), f'{tag}: crate spot {c[:4]} overlaps the hazard')
        for side, trig, appr, lane in EXITS:
            for ex_rect in (trig, appr, lane):
                ok(not any(overlap(ex_rect, r) for r in solids), f'{tag}: {side} exit lane/approach {ex_rect} blocked by a solid')
                ok(not overlap(ex_rect, (hx, hy, hw, hh)), f'{tag}: hazard overlaps the {side} exit lane/approach {ex_rect}')
        ok(hx >= 12 and hy >= 38 and hx + hw <= 308 and hy + hh <= WALK[fid][3], f'{tag}: wired hazard outside the playfield')
        ok(hx < 100 or hx + hw > 220, f'{tag}: wired hazard should sit at a far edge, not the centre')
        ok(htype == (1 if fid in (1, 2) else 0),
           f'{tag}: hazard type should be {1 if fid in (1, 2) else 0} (slow=1 / damage=0), got {htype}')
        print(f'{tag}: wired JSON ok - {len(solids)} solids, {len(blockers)} prop(s) in clear arena '
              f'({in_clear}px^2), hazard {ex["hazard"]}, 2 doors (x84 SIDE + x208 NEXT)')

    # ---------------------------------------------------------------- deliverables
    images = {}
    for fid in (1, 2, 3, 4):
        tag = f'skirmish {fid} ({NAMES[fid]})'
        bg = os.path.join(ROOMS, OUT[fid] + '.png')
        pv = os.path.join(ROOMS, OUT[fid] + '-preview.png')
        if not ok(os.path.exists(bg), f'{tag}: missing {OUT[fid]}.png'):
            continue
        im = Image.open(bg)
        ok(im.size == (W, H), f'{tag}: size {im.size}, expected 320x180')
        ok(im.mode in ('RGB', 'RGBA'), f'{tag}: mode {im.mode}')
        if im.mode == 'RGBA':
            ok(int((np.array(im)[..., 3] < 255).sum()) == 0, f'{tag}: should be fully opaque')
        im = im.convert('RGB')
        images[fid] = im
        if ok(os.path.exists(pv), f'{tag}: missing {OUT[fid]}-preview.png'):
            prev = Image.open(pv)
            ok(prev.size == (1280, 720), f'{tag}: preview size {prev.size}, expected 1280x720')
            ok(np.array_equal(np.array(prev.convert('RGB')), np.array(im.resize((1280, 720), Image.NEAREST))),
               f'{tag}: preview is not an exact 4x nearest upscale of {OUT[fid]}.png')

    ok(os.path.exists(CONTACT), 'previews/skirmish-contact.png missing')
    if os.path.exists(CONTACT):
        cs = Image.open(CONTACT)
        ok(cs.size == (1280, 720), f'skirmish-contact.png size {cs.size}, expected 1280x720')
        ca = np.array(cs.convert('RGB'))
        for i, fid in enumerate((1, 2, 3, 4)):
            if fid not in images:
                continue
            tile = np.array(images[fid].resize((640, 360), Image.NEAREST))
            x0, y0 = (i % 2) * 640, (i // 2) * 360
            q = ca[y0:y0 + 360, x0:x0 + 640]
            ok(np.array_equal(q[18:, :], tile[18:, :]),
               f'contact sheet quadrant {i + 1} is not the 2x nearest {OUT[fid]} (below its label bar)')
            label_px = (q[:18, :, 0] > 210) & (q[:18, :, 1] > 180) & (q[:18, :, 2] > 80)
            ok(int(label_px.sum()) >= 40,
               f'contact sheet quadrant {i + 1} label bar has no readable bright text')
    ok(os.path.exists(BUILD), '_build/build_skirmish.py missing')
    ok(os.path.exists(NOTES), 'SKIRMISH_NOTES.md missing')
    if os.path.exists(NOTES):
        with open(NOTES, 'r', encoding='utf-8', errors='replace') as f:
            notes = f.read()
        ok(len(notes) >= 1500, f'SKIRMISH_NOTES.md too short ({len(notes)} chars)')
        for fid in (1, 2, 3, 4):
            ok(OUT[fid] + '.png' in notes, f'SKIRMISH_NOTES.md does not list {OUT[fid]}.png')
        for needle in ('skirmish.json', 'build_skirmish.py', 'validate_skirmish.py'):
            ok(needle in notes, f'SKIRMISH_NOTES.md does not mention {needle}')

    # ---------------------------------------------------------------- per-room art checks
    for fid in (1, 2, 3, 4):
        im = images.get(fid)
        ex = EXPECT[fid]
        tag = f'skirmish {fid} ({NAMES[fid]})'
        if im is None:
            continue
        a = np.array(im)
        x0, y0, x1, yb = WALK[fid]
        hx, hy, hw, hh, htype = ex['hazard']
        solids = ex['solids']
        fl = floor_like(fid, a)
        sig = hazard_mask(a, fid)
        dark = dark_mask(a)

        # -- clear arena visually open (no interior props; only the one hazard + vault columns)
        clear = np.zeros((H, W), bool)
        clear[y0:yb, x0:x1] = True
        excl = np.zeros((H, W), bool)
        excl[hy:hy + hh, hx:hx + hw] = True
        if fid == 4:
            for (cx, cy, cw, ch) in VAULT_COLUMN_ART:
                excl[cy:cy + ch, cx:cx + cw] = True
        zone = clear & ~excl
        open_frac = float(fl[zone].mean())
        ok(open_frac >= 0.985, f'{tag}: clear arena only {open_frac * 100:.2f}% floor-like (visual clutter/prop?)')
        cell_min = 1.0
        for ty in range(y0, yb, 16):
            for tx in range(x0, x1, 16):
                cell = np.zeros((H, W), bool)
                cell[ty:min(ty + 16, yb), tx:min(tx + 16, x1)] = True
                z = cell & ~excl
                if z.sum() == 0:
                    continue
                cell_min = min(cell_min, float(fl[z].mean()))
        ok(cell_min >= 0.65, f'{tag}: a 16x16 floor cell is only {cell_min * 100:.0f}% floor-like (interior prop/clutter)')
        # no interior solid/decoration beyond the vault columns
        blockers = [r for r in solids if clip_area(r, (12, 38, 296, yb - 38)) > 0]
        allowed_props = list(VAULT_COLUMNS) if fid == 4 else []
        ok(all(r in allowed_props for r in blockers), f'{tag}: interior solid beyond the allowed props: {blockers}')

        # -- hazard: signature inside wired rect, none elsewhere, contained, matches type
        cols, min_count, (cov_w, cov_h) = HAZ_SIG[fid]
        inside = int(sig[hy:hy + hh, hx:hx + hw].sum())
        outside = int(sig.sum()) - inside
        ok(inside >= min_count, f'{tag}: hazard visual signature {cols} only {inside}px inside rect (need {min_count})')
        ok(outside == 0, f'{tag}: second hazard visual outside the wired rect: {outside}px of signature {cols}')
        if inside:
            ys, xs = np.where(sig)
            bx0, bx1, by0, by1 = int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max())
            ok(bx0 >= hx - 1 and by0 >= hy - 1 and bx1 <= hx + hw and by1 <= hy + hh,
               f'{tag}: hazard visual extends outside its rect {(hx, hy, hw, hh)}: bbox ({bx0},{by0})-({bx1},{by1})')
            if cov_w > 0:
                ok((bx1 - bx0 + 1) / hw >= cov_w and (by1 - by0 + 1) / hh >= cov_h,
                   f'{tag}: hazard visual too small for its rect {(hx, hy, hw, hh)}: '
                   f'{(bx1 - bx0 + 1)}x{(by1 - by0 + 1)}')
        ok(int(sig[hy:hy + hh, hx:hx + hw].sum()) == inside, f'{tag}: hazard signature count mismatch')
        for side, trig, appr, lane in EXITS:
            hs = int(sig[appr[1]:appr[1] + appr[3], appr[0]:appr[0] + appr[2]].sum())
            ok(hs == 0, f'{tag}: hazard pixels in the {side} exit approach/lane')

        # -- player spawns / enemy spawns / crate spot: open floor, clear of solids + hazard
        for p in PLAYER:
            sub = a[p[1] - 6:p[1] + 7, p[0] - 6:p[0] + 7]
            f = float(floor_like(fid, sub).mean())
            ok(f >= 0.80, f'{tag}: player spawn {p} is only {f * 100:.0f}% floor-like (cluttered)')
            ok(int(sig[p[1] - 6:p[1] + 7, p[0] - 6:p[0] + 7].sum()) == 0, f'{tag}: hazard pixels at player spawn {p}')
        for p in ex['enemy']:
            sub = a[p[1] - 6:p[1] + 7, p[0] - 6:p[0] + 7]
            f = float(floor_like(fid, sub).mean())
            ok(f >= 0.80, f'{tag}: enemy spawn {p} is only {f * 100:.0f}% floor-like (cluttered)')
            ok(int(sig[p[1] - 6:p[1] + 7, p[0] - 6:p[0] + 7].sum()) == 0, f'{tag}: hazard pixels at enemy spawn {p}')
        cs = a[CRATE[1]:CRATE[1] + CRATE[3], CRATE[0]:CRATE[0] + CRATE[2]]
        crate_floor = float(floor_like(fid, cs).mean())
        ok(crate_floor >= 0.98, f'{tag}: crate spot {CRATE} is only {crate_floor * 100:.1f}% floor-like (clutter / baked crate?)')
        ok(int(sig[CRATE[1]:CRATE[1] + CRATE[3], CRATE[0]:CRATE[0] + CRATE[2]].sum()) == 0,
           f'{tag}: hazard pixels in the crate spot {CRATE}')
        cs_i = cs.astype(int)
        crate_dark = (cs_i.sum(axis=2) < 85)
        crate_bright = (cs_i.min(axis=2) > 225)
        ok(int(crate_bright.sum()) == 0, f'{tag}: bright object pixels in the crate spot (baked crate/pickup?)')
        if fid == 4:
            # only the slab seam (x160..161) and the top rim of the paw seal (rows 98..99) may be dark there
            bad = 0
            ys_, xs_ = np.where(crate_dark)
            for yy_, xx_ in zip(ys_, xs_):
                gx_, gy_ = CRATE[0] + int(xx_), CRATE[1] + int(yy_)
                if gx_ not in (160, 161) and gy_ not in (98, 99):
                    bad += 1
            ok(bad == 0, f'{tag}: unexpected dark object pixels in the crate spot ({bad})')
        else:
            ok(int(crate_dark.sum()) == 0, f'{tag}: dark object pixels in the crate spot ({int(crate_dark.sum())}) - baked crate?')

        # -- BOTH bottom exits open: clear lanes/approaches, no hazard, no baked door leaf/gap
        for side, trig, appr, lane in EXITS:
            # vault: the lane above the wall is trigger-height (y136..150); y150+ is the open gate mouth
            rects = [('door trigger', trig), ('approach', appr)] + ([('lane', lane)] if fid != 4 else [])
            for name, rect in rects:
                rx, ry, rw, rh = rect
                sub = a[ry:ry + rh, rx:rx + rw]
                f = float(floor_like(fid, sub).mean())
                ok(f >= 0.95, f'{tag}: {side} {name} {rect} is only {f * 100:.1f}% floor-like')
                ok(int(sig[ry:ry + rh, rx:rx + rw].sum()) == 0, f'{tag}: hazard pixels in the {side} {name}')
                dcount = int(dark[ry:ry + rh, rx:rx + rw].sum())
                ok(dcount <= 4, f'{tag}: dark object / door leaf / gap pixels in the {side} {name} ({dcount})')
                ok(not any(overlap(rect, r) for r in solids), f'{tag}: solid blocks the {side} {name} {rect}')
        if fid != 4:
            # maps 1-3: the bottom border stays continuous under BOTH lanes (doors are runtime sprites)
            for side, trig, appr, lane in EXITS:
                tail = a[yb - 4:yb, trig[0]:trig[0] + trig[2]]
                ok(float(floor_like(fid, tail).mean()) >= 0.90,
                   f'{tag}: {side} lane is not open floor down to the border line y154')
                bstrip = a[156:180, trig[0]:trig[0] + trig[2]]
                rr, rg, rb = rgb_split(bstrip)
                gate_dark = float(((rr + rg + rb) < 85).mean())
                ok(gate_dark <= 0.35,
                   f'{tag}: a dark gate/gap was cut into the bottom border under the {side} exit ({gate_dark * 100:.1f}%)')
                ok(float(floor_like(fid, bstrip).mean()) <= 0.70,
                   f'{tag}: bottom border under the {side} exit reads as open floor '
                   f'({float(floor_like(fid, bstrip).mean()) * 100:.0f}%)')
        else:
            # vault: BOTH gate mouths open (x82..114 and x206..238), brick wall between/outside
            bot_dark = dark[154:180, :]
            ys_, xs_ = np.where(bot_dark)
            ok(len(xs_) > 0, f'{tag}: neither vault gate mouth has a dark passage')
            if len(xs_):
                in_gate = ((xs_ >= 79) & (xs_ <= 116)) | ((xs_ >= 203) & (xs_ <= 240))
                ok(bool(in_gate.all()),
                   f'{tag}: dark passage pixels outside the two gate mouths (x{int(xs_.min())}..{int(xs_.max())})')
            for gname, (c0, c1) in (('left', (84, 112)), ('right', (208, 236))):
                frac = float(bot_dark[:, c0:c1].mean())
                ok(frac >= 0.90, f'{tag}: {gname} gate mouth interior is not an open dark passage ({frac * 100:.0f}%)')
            for nm, (x0_, x1_) in (('between the gates', (120, 200)),
                                   ('left of the left gate', (4, 76)),
                                   ('right of the right gate', (244, 300))):
                wsub = a[156:178, x0_:x1_]
                wr, wg, wb = rgb_split(wsub)
                wbrick = np.zeros(wsub.shape[:2], bool)
                for c in VAULT_BRICK:
                    wbrick |= (np.abs(wr - c[0]) < 18) & (np.abs(wg - c[1]) < 18) & (np.abs(wb - c[2]) < 18)
                ok(float(wbrick.mean()) >= 0.90,
                   f'{tag}: bottom wall {nm} is not closed brick ({float(wbrick.mean()) * 100:.0f}%)')
            for gm in GATE_MOUTHS:
                ok(not any(overlap(s, gm) for s in solids), f'{tag}: gate mouth {gm} is blocked by a solid')

        # -- closed top border: top-centre strip reads as border, not floor
        strip = a[0:38, 146:174]
        band = a[0:38, 28:292]
        if fid == 1:
            f1 = frac_cols(strip, FOREST_FLOOR)
            fb = frac_cols(band, FOREST_FLOOR)
            ok(f1 <= 0.05, f'{tag}: top centre reads as grass/dirt ({f1 * 100:.1f}%), expected closed canopy/hedge')
            ok(fb <= 0.06, f'{tag}: top band is {fb * 100:.1f}% grass/dirt, expected closed forest border')
        elif fid == 2:
            f1 = frac_cols(strip, SAND_COLS)
            fb = frac_cols(band, SAND_COLS)
            ok(f1 <= 0.10, f'{tag}: top centre reads as sand ({f1 * 100:.1f}%), expected closed dune bank')
            ok(fb <= 0.35, f'{tag}: top band is {fb * 100:.1f}% sand, expected dune bank + rocks/cacti')
        elif fid == 3:
            above = a[0:22, 146:174]
            panel = a[22:38, 146:174]
            slab_pal = [tuple(int(v) for v in c) for c, _ in Counter(map(tuple, a[22:38, 100:132].reshape(-1, 3))).most_common(16)]
            cover = frac_cols(panel, list(set(slab_pal + CAT_PAL + COL_PAL)))
            above_floor = frac_cols(above, [(156, 123, 164)])
            panel_sand = frac_cols(panel, [(255, 255, 139), (250, 250, 166), (240, 238, 120)])
            band_slab = frac_cols(band, slab_pal)
            band_sand = frac_cols(band, SAND_COLS)
            ok(above_floor <= 0.05, f'{tag}: top centre above the wall is {above_floor * 100:.1f}% purple floor, expected frame/sand')
            ok(cover >= 0.95, f'{tag}: top centre wall panel is only {cover * 100:.0f}% slab/cat plaque, expected closed wall')
            ok(panel_sand <= 0.10, f'{tag}: top centre wall panel is {panel_sand * 100:.1f}% sand, expected closed wall')
            ok(band_slab >= 0.50, f'{tag}: top band is only {band_slab * 100:.0f}% temple wall, expected closed wall')
            ok(band_sand <= 0.45, f'{tag}: top band is {band_sand * 100:.0f}% sand, expected temple wall + sand strip')
        else:
            sr, sg, sb = rgb_split(strip)
            vd = float(((sr + sg + sb) < 95).mean())
            br = np.zeros(strip.shape[:2], bool)
            for c in [(119, 92, 85), (170, 141, 122), (211, 191, 169)]:
                br |= (np.abs(sr - c[0]) < 20) & (np.abs(sg - c[1]) < 20) & (np.abs(sb - c[2]) < 20)
            brb = np.zeros(band.shape[:2], bool)
            bar, bag, bab = rgb_split(band)
            for c in [(119, 92, 85), (170, 141, 122), (211, 191, 169)]:
                brb |= (np.abs(bar - c[0]) < 20) & (np.abs(bag - c[1]) < 20) & (np.abs(bab - c[2]) < 20)
            ok(vd <= 0.02, f'{tag}: top centre has a dark passage ({vd * 100:.1f}%), expected closed brick wall')
            ok(float(br.mean()) >= 0.18, f'{tag}: top centre only {float(br.mean()) * 100:.0f}% brick face, expected closed wall')
            ok(float(brb.mean()) >= 0.18, f'{tag}: top band only {float(brb.mean()) * 100:.0f}% brick face, expected vault wall')

        # -- 12px side borders: floor right up to x12..13 / x306..307, 2px strips floor-like
        fl_l = float(fl[38:yb - 2, 12:14].mean())
        fl_r = float(fl[38:yb - 2, 306:308].mean())
        ok(fl_l >= 0.85, f'{tag}: left edge x12..13 only {fl_l * 100:.0f}% floor-like, expected 12px border then floor')
        ok(fl_r >= 0.85, f'{tag}: right edge x306..307 only {fl_r * 100:.0f}% floor-like, expected 12px border then floor')

        # -- flood fill at player radius 7 (2px grid)
        gx, gy = W // 2, H // 2
        blocked = np.zeros((gy, gx), bool)
        for j in range(gy):
            for i in range(gx):
                cx, cy = i * 2 + 1, j * 2 + 1
                for r in solids:
                    if (r[0] - PLAYER_R) <= cx < (r[0] + r[2] + PLAYER_R) and (r[1] - PLAYER_R) <= cy < (r[1] + r[3] + PLAYER_R):
                        blocked[j, i] = True
                        break

        def cell(x, y):
            return min(gx - 1, max(0, x // 2)), min(gy - 1, max(0, y // 2))

        start = cell(*PLAYER[0])
        ok(not blocked[start[1], start[0]], f'{tag}: first player spawn is blocked in the flood fill')
        seen = np.zeros_like(blocked)
        dq = deque([start])
        seen[start[1], start[0]] = True
        while dq:
            cx_, cy_ = dq.popleft()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = cx_ + dx, cy_ + dy
                if 0 <= nx < gx and 0 <= ny < gy and not blocked[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    dq.append((nx, ny))

        def reachable(x, y, name):
            c = cell(x, y)
            ok(not blocked[c[1], c[0]] and seen[c[1], c[0]], f'{tag}: {name} ({x},{y}) not reachable')

        def reachable_near(x, y, name, maxd=9):
            for j in range(gy):
                for i in range(gx):
                    if seen[j, i]:
                        cx_, cy_ = i * 2 + 1, j * 2 + 1
                        if (cx_ - x) ** 2 + (cy_ - y) ** 2 <= maxd * maxd:
                            return
            ok(False, f'{tag}: {name} ({x},{y}) has no reachable floor within {maxd}px')

        for p in PLAYER:
            reachable(p[0], p[1], 'player spawn')
        for p in ex['enemy']:
            reachable_near(p[0], p[1], 'enemy spawn')
        reachable(CRATE[0] + 8, CRATE[1] + 8, 'crate spot')
        for side, trig, appr, lane in EXITS:
            reachable(trig[0] + 14, trig[1] + 9, f'{side} exit lane')
        reachable(160, 46, 'floor just under the closed top border')
        reachable(160, 100, 'arena centre')
        reachable(44, 60, 'top-left inner arena')
        reachable(276, 60, 'top-right inner arena')
        reachable(44, 140, 'bottom-left inner arena')
        reachable(276, 140, 'bottom-right inner arena')
        if fid == 4:
            for gname, gm in (('left', GATE_LEFT), ('right', GATE_RIGHT)):
                gx_, gy_ = gm[0] + 16, gm[1] + 10
                reachable(gx_, gy_, f'vault {gname} gate mouth')
                c = cell(gx_, gy_)
                ok(not blocked[c[1], c[0]], f'{tag}: vault {gname} gate mouth is blocked in the flood fill')
        else:
            # maps 1-3: the bottom border is solid under BOTH lanes (the doors are runtime sprites)
            for side, trig, appr, lane in EXITS:
                c = cell(trig[0] + 14, 157)
                ok(blocked[c[1], c[0]], f'{tag}: bottom border under the {side} exit lane is not solid')
        open_cells = int((~blocked).sum())
        unreach = int(((~blocked) & (~seen)).sum())
        ok(unreach * 4 <= 500, f'{tag}: {unreach * 4}px^2 of open floor unreachable (sealed off)')

        lane_l = float(fl[LEFT_APPROACH[1]:LEFT_APPROACH[1] + LEFT_APPROACH[3],
                          LEFT_APPROACH[0]:LEFT_APPROACH[0] + LEFT_APPROACH[2]].mean())
        lane_r = float(fl[RIGHT_APPROACH[1]:RIGHT_APPROACH[1] + RIGHT_APPROACH[3],
                          RIGHT_APPROACH[0]:RIGHT_APPROACH[0] + RIGHT_APPROACH[2]].mean())
        print(f'{tag}: open floor {open_frac * 100:.2f}% (min cell {cell_min * 100:.0f}%), '
              f'hazard sig {inside}px in rect / {outside}px elsewhere, '
              f'lane floor L/R {lane_l * 100:.1f}%/{lane_r * 100:.1f}%, '
              f'walkable {open_cells * 4}px^2, unreachable {unreach * 4}px^2, top centre closed, both exits open')

    print(f'\n{checks[0]} checks, {len(errors)} errors, {len(warnings)} warnings')
    for w in warnings:
        print('  warning:', w)
    for e in errors:
        print('  ERROR:', e)
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
