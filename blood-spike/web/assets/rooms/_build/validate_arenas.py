"""Validate the four open combat arenas (Paw & Bone v0.5).

Checks:
  * combat1-forest.png .. combat4-vault.png are 320x180, opaque; previews are exact 4x nearest upscales;
    previews/arenas-contact.png is 1280x720; ARENA_NOTES.md exists; the old floorN PNGs are still there
  * the enlarged clear arena x12..308, y38..152 (vault y38..150) is open: only the vault's 2 corner-column
    props may intrude (<= 2 solid rects, <= 500px^2 per prop / <= 1000px^2 total blocked in the clear zone),
    and it is visually floor (forest/desert/ruins have no props at all)
  * the top border is CLOSED: solids include [0,0,320,38] and the top-centre visual reads as border
    (forest canopy/hedge, desert dune/boulders, temple-wall slab panel, vault brick wall) - no third exit,
    no trail/gap/gateway/north gate; side borders are 12px and the bottom border stays y154..180
    (vault wall y150..180 with the two gate mouths)
  * the two bottom exits (84..112 / 208..236, y136..154) and their lanes are free of solids, hazard visuals and
    non-floor decor; the four player spawns, six enemy spawns (along the top/side edges) and the two runtime
    crate spots are open floor
  * exactly one baked hazard per arena, with the reported rect, inside the far edge, with its visual signature
  * a 2px-grid flood fill at player radius 7 connects all player spawns, enemy spawns, crate spots, both exits,
    the floor just under the closed top border, inner corners and the hazard edge; almost no unreachable floor
  * integration: when rooms.json is wired to combatN-*.png (it is), the wired solids/hazards/covers/spawns/
    doors/pickupSpawns are checked against the art and this validation uses the wired solids.
"""
import json
import os
import sys
from collections import Counter, deque

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOMS = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from build_arenas import ARENAS, PLAYER_SPAWNS, ENEMY_SPAWNS, CRATE_SPOTS, EXIT_LEFT, EXIT_RIGHT, OUT, WALK  # noqa

W, H = 320, 180
PLAYER_R = 7
ENEMY_R = 8
CLEAR = {1: (12, 38, 296, 114), 2: (12, 38, 296, 114), 3: (12, 38, 296, 114), 4: (12, 38, 296, 112)}  # enlarged clear arena x12..308, y38..152 (vault: bottom wall at y150)
TOP_BORDER = (0, 0, 320, 38)        # closed top border solid on all four maps (no top opening/gate)
SIDE_W = 12                         # left/right border width
TOP_STRIP = (146, 0, 28, 38)        # the top-centre area (x146..174, y0..38) must read as border, not floor
TOP_PANEL = (146, 22, 28, 16)       # ruins: centre panel of the closed temple wall (slab rows y22..38)
FOREST_FLOOR = [(51, 121, 3), (51, 118, 4), (50, 116, 4), (58, 138, 44), (52, 128, 40), (44, 112, 34),
                (159, 108, 63), (155, 105, 60), (176, 116, 62), (132, 80, 42)]
SAND_COLS = [(255, 255, 139), (254, 254, 138), (252, 252, 137), (251, 251, 137), (253, 253, 138),
             (244, 244, 133), (233, 233, 127), (250, 250, 166), (240, 238, 120), (255, 255, 150)]
# v0.5: only the vault keeps corner props (its two stone columns). Forest/desert/ruins have no
# props at all - their corner decor now lives entirely inside the top 38px / side 12px borders,
# so the walkable floor is a clean 296x114 rectangle (vault 296x112 + 2 column solids).
PROP_SOLIDS = {
    1: [],
    2: [],
    3: [],
    4: [(22, 56, 12, 40), (286, 56, 12, 40)],
}
HAZARD_SIG = {
    1: ([(28, 24, 12), (42, 34, 18)], 60, (0.85, 0.8)),    # mud rim / bubble ring
    2: ([(112, 52, 30), (96, 44, 26)], 100, (0.85, 0.8)),  # quicksand spiral dark / rim
    3: ([(98, 189, 32)], 80, (0.8, 0.55)),                 # 8-bit thorn vines
    4: ([(60, 159, 156)], 24, (0.0, 0.0)),                 # 0x72 spike teal (tips only)
}

errors = []
warnings = []
checks = [0]


def ok(cond, msg):
    checks[0] += 1
    if not cond:
        errors.append(msg)
    return cond


def overlap(a, b):
    return not (a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1])


def circle_hits_rect(cx, cy, r, rect):
    nx = min(max(cx, rect[0]), rect[0] + rect[2])
    ny = min(max(cy, rect[1]), rect[1] + rect[3])
    return (cx - nx) ** 2 + (cy - ny) ** 2 < r * r


def in_rect(x, y, r):
    return r[0] <= x < r[0] + r[2] and r[1] <= y < r[1] + r[3]


def floor_like(fid, rgb):
    """True if an RGB sample reads as walkable floor for that biome (not prop/hazard/hedge)."""
    r, g, b = int(rgb[0]), int(rgb[1]), int(rgb[2])
    if fid == 1:   # grass or dirt (incl. shaded trail)
        green = g > r + 15 and g > b + 15 and g > 55
        dirt = r > 95 and r > g + 18 and g > b + 8
        return green or dirt
    if fid == 2:   # yellow sand (incl. subtle edge shading/contact shadow) / orange sand / ripple brown
        sand = r > 200 and g > 195 and 80 < b < 205 and abs(r - g) <= 12
        orange = r > 175 and 85 < g < 175 and b < 95
        ripple = abs(r - 172) < 22 and abs(g - 131) < 22 and abs(b - 106) < 22
        return sand or orange or ripple
    if fid == 3:   # purple temple floor (incl. dark/lighter dots) / sand
        purple = (b > g + 10 and r > 85 and b > 95) or (b > g + 22 and r < 100)
        sand = r > 215 and g > 210 and 85 < b < 205
        return purple or sand
    if fid == 4:   # dark stone floor (base, mortar, highlights) / gate stone / dark passage
        stone = (abs(r - 72) < 32 and abs(g - 59) < 32 and abs(b - 58) < 32) or \
                (abs(r - 119) < 30 and abs(g - 92) < 30 and abs(b - 85) < 30) or \
                (abs(r - 176) < 28 and abs(g - 146) < 28 and abs(b - 126) < 28) or \
                (abs(r - 47) < 22 and abs(g - 38) < 22 and abs(b - 38) < 22)
        dark = r < 64 and g < 60 and b < 60
        return stone or dark
    return True


def frac_floor(fid, arr, rect, exclude=()):
    x, y, w, h = rect
    n = 0
    total = 0
    for yy in range(y, y + h):
        for xx in range(x, x + w):
            if any(in_rect(xx, yy, e) for e in exclude):
                continue
            total += 1
            if floor_like(fid, arr[yy, xx]):
                n += 1
    return n / max(1, total)


def frac_colors(sub, cols, exclude=()):
    """Fraction of pixels in an RGB array matching any colour in cols."""
    x, y, w, h = exclude if exclude else (0, 0, sub.shape[1], sub.shape[0])
    m = np.zeros(sub.shape[:2], dtype=bool)
    for col in cols:
        m |= np.all(sub == np.array(col, dtype=np.uint8), axis=-1)
    if exclude:
        m[y:y + h, x:x + w] = False
    return float(m.mean())


def load_wired():
    """Return {fid: floor dict} for rooms.json floors whose bg points at combatN-*.png."""
    path = os.path.join(ROOMS, 'rooms.json')
    if not os.path.exists(path):
        return {}
    try:
        data = json.load(open(path))
    except Exception:
        return {}
    out = {}
    for fl in data.get('floors', []):
        bg = str(fl.get('bg', ''))
        for fid in (1, 2, 3, 4):
            if bg.endswith(OUT[fid] + '.png'):
                out[fid] = fl
    return out


def main():
    wired = load_wired()
    for fid in (1, 2, 3, 4):
        tag = f'arena {fid} ({ARENAS[fid]["biome"]})'
        bg = os.path.join(ROOMS, OUT[fid] + '.png')
        pv = os.path.join(ROOMS, OUT[fid] + '-preview.png')
        ok(os.path.exists(bg), f'{tag}: missing {OUT[fid]}.png')
        ok(os.path.exists(pv), f'{tag}: missing {OUT[fid]}-preview.png')
        im = Image.open(bg)
        ok(im.size == (W, H), f'{tag}: size {im.size}, expected 320x180')
        ok(im.mode in ('RGB', 'RGBA'), f'{tag}: mode {im.mode}')
        if im.mode == 'RGBA':
            ok(int((np.array(im)[..., 3] < 255).sum()) == 0, f'{tag}: should be fully opaque')
        im = im.convert('RGB')
        prev = Image.open(pv)
        ok(prev.size == (1280, 720), f'{tag}: preview size {prev.size}')
        ok(np.array_equal(np.array(prev.convert('RGB')), np.array(im.resize((1280, 720), Image.NEAREST))),
           f'{tag}: preview is not an exact 4x nearest upscale')
        arr = np.array(im)
        a = ARENAS[fid]
        hz = a['hazard']
        hx, hy, hw, hh, htype = hz
        sug = [tuple(r) for r in a['solids']]
        props = [tuple(p) for p in PROP_SOLIDS.get(fid, [])]

        # ---- suggested solids (ARENA_NOTES.md): sane, closed top border, at most 2 props
        for r in sug:
            ok(r[0] >= 0 and r[1] >= 0 and r[0] + r[2] <= W and r[1] + r[3] <= H, f'{tag}: suggested solid outside canvas {r}')
            ok(r[2] > 0 and r[3] > 0, f'{tag}: suggested empty solid {r}')
        ok(tuple(TOP_BORDER) in sug, f'{tag}: suggested solids lack the closed top border {TOP_BORDER}')
        ok(len(props) <= 2, f'{tag}: more than 2 prop solids')

        # ---- effective solids: the wired rooms.json floor when present (authoritative), else suggested
        wf = wired.get(fid)
        if wf is not None:
            solids = [tuple(int(v) for v in r) for r in wf.get('solids', [])]
            if solids != sug:
                warnings.append(f'{tag}: wired rooms.json solids differ from the suggested solids in ARENA_NOTES.md; '
                                f'validating the wired solids')
            for p in props:
                if p not in solids:
                    warnings.append(f'{tag}: drawn prop base {list(p)} is not a solid in wired rooms.json (players can walk over it)')
        else:
            solids = sug
            warnings.append(f'{tag}: rooms.json not wired to {OUT[fid]}.png yet; validating suggested solids')

        # ---- solids: in bounds, only allowed props intrude into the clear arena
        for r in solids:
            ok(r[0] >= 0 and r[1] >= 0 and r[0] + r[2] <= W and r[1] + r[3] <= H, f'{tag}: solid outside canvas {r}')
            ok(r[2] > 0 and r[3] > 0, f'{tag}: empty solid {r}')
        clear = CLEAR[fid]
        def clip_area(r, c):
            return max(0, min(r[0] + r[2], c[0] + c[2]) - max(r[0], c[0])) * max(0, min(r[1] + r[3], c[1] + c[3]) - max(r[1], c[1]))
        blockers = [r for r in solids if clip_area(r, clear) > 0]
        in_clear = sum(clip_area(r, clear) for r in blockers)
        ok(all(r in props for r in blockers), f'{tag}: non-prop solid intrudes into the clear arena: {blockers}')
        ok(all(clip_area(p, clear) <= 500 for p in props), f'{tag}: a prop blocks > 500px^2 of the clear arena: {props}')
        ok(in_clear <= 1000, f'{tag}: props block {in_clear}px^2 of the clear arena (max 1000: 2 props x 500)')
        print(f'  clear arena {clear}: props block {in_clear}px^2 (clipped)')
        # exits, spawns, crate spots clear of solids; closed top border in solids
        for ex in (EXIT_LEFT, EXIT_RIGHT):
            for r in solids:
                ok(not overlap(r, ex), f'{tag}: solid {r} blocks exit {ex}')
        for p in PLAYER_SPAWNS:
            for r in solids:
                ok(not circle_hits_rect(p[0], p[1], PLAYER_R, r), f'{tag}: player spawn {p} blocked by solid {r}')
        # enemy spawns: all below the closed top border (wired list in rooms.json); no spawn may sit inside a solid
        enemy_pts = [tuple(p) for p in ENEMY_SPAWNS]
        for p in enemy_pts:
            for r in solids:
                hint = ''
                if tuple(r) == TOP_BORDER:
                    hint = ' (closed top border - move the spawn below y38, at least 12px inside the borders)'
                ok(not in_rect(p[0], p[1], r), f'{tag}: enemy spawn point {p} is inside solid {r}{hint}')
        for c in CRATE_SPOTS:
            for r in solids:
                ok(not overlap(c, r), f'{tag}: crate spot {c} blocked by solid {r}')
        for r in solids:
            ok(not overlap(r, (hx, hy, hw, hh)), f'{tag}: solid {r} overlaps the hazard rect')
        # closed top border: [0,0,320,48] must be a solid on every map; it must not touch exits/crate spots
        ok(tuple(TOP_BORDER) in [tuple(r) for r in solids], f'{tag}: closed top border {TOP_BORDER} missing from solids')
        for ex in (EXIT_LEFT, EXIT_RIGHT):
            ok(not overlap(TOP_BORDER, ex), f'{tag}: top border overlaps exit {ex}')
        for c in CRATE_SPOTS:
            ok(not overlap(TOP_BORDER, c), f'{tag}: top border overlaps crate spot {c}')
        # hazard edge: inside the playfield, mostly at the far edge (not centre)
        ok(hx >= 12 and hy >= 38 and hx + hw <= 308 and hy + hh <= WALK[fid][3], f'{tag}: hazard outside playfield')
        ok(htype == (1 if fid in (1, 2) else 0), f'{tag}: hazard type should be {1 if fid in (1, 2) else 0} (got {htype})')
        ok(hx < 100 or hx + hw > 220, f'{tag}: hazard should sit at the far edge, not the centre')
        ok(not any(overlap((hx, hy, hw, hh), s) for s in (EXIT_LEFT, EXIT_RIGHT)), f'{tag}: hazard overlaps an exit')
        # hazard visual signature inside the rect (exact visual match)
        colors, min_count, (cov_w, cov_h) = HAZARD_SIG[fid]
        x0, y0, x1, y1 = max(0, hx - 4), max(0, hy - 4), min(W, hx + hw + 4), min(H, hy + hh + 4)
        sub = arr[y0:y1, x0:x1]
        m = np.zeros(sub.shape[:2], dtype=bool)
        for col in colors:
            m |= np.all(sub == np.array(col, dtype=np.uint8), axis=-1)
        cnt = int(m.sum())
        ok(cnt >= min_count, f'{tag}: hazard visual signature {colors} only {cnt}px in window (need {min_count})')
        if cnt:
            ys, xs = np.where(m)
            bx0, bx1 = xs.min() + x0, xs.max() + x0
            by0, by1 = ys.min() + y0, ys.max() + y0
            ok(bx0 >= hx - 1 and by0 >= hy - 1 and bx1 <= hx + hw and by1 <= hy + hh,
               f'{tag}: hazard visual extends outside its rect {(hx, hy, hw, hh)}: bbox ({bx0},{by0})-({bx1},{by1})')
            if cov_w > 0:
                ok((bx1 - bx0 + 1) / hw >= cov_w and (by1 - by0 + 1) / hh >= cov_h,
                   f'{tag}: hazard visual too small for its rect {(hx, hy, hw, hh)}')

        # ---- wired rooms.json integration (authoritative layout from the lead, when present)
        if wf is not None:
            ok(str(wf.get('bg', '')).endswith(OUT[fid] + '.png'), f'{tag}: wired bg is not {OUT[fid]}.png')
            ok(str(wf.get('preview', '')).endswith(OUT[fid] + '-preview.png'), f'{tag}: wired preview is not {OUT[fid]}-preview.png')
            ok([list(hz[:4]) + [htype]] == [list(x) for x in wf.get('hazards', [])],
               f'{tag}: wired hazards {wf.get("hazards")} != art hazard {list(hz)}')
            covers = [tuple(int(v) for v in c[:4]) for c in wf.get('covers', [])]
            ok(sorted(covers) == sorted([tuple(c) for c in CRATE_SPOTS]),
               f'{tag}: wired covers {covers} != crate spots {CRATE_SPOTS}')
            ok([tuple(int(v) for v in p) for p in wf.get('enemySpawns', [])] == [tuple(p) for p in ENEMY_SPAWNS],
               f'{tag}: wired enemySpawns {wf.get("enemySpawns")} != validated list {ENEMY_SPAWNS}')
            ok([tuple(int(v) for v in p) for p in wf.get('playerSpawns', [])] == [tuple(p) for p in PLAYER_SPAWNS],
               f'{tag}: wired playerSpawns {wf.get("playerSpawns")} != validated list {PLAYER_SPAWNS}')
            doors = wf.get('doors', [])
            ok(len(doors) == 2, f'{tag}: wired doors should be exactly 2 (got {len(doors)})')
            for d, ex in zip(doors, (EXIT_LEFT, EXIT_RIGHT)):
                ok(int(d['x']) == ex[0] and int(d['y']) == ex[1], f'{tag}: wired door {d} not at exit {ex}')
                ok(int(d['w']) == ex[2] and int(d['h']) <= ex[3], f'{tag}: wired door {d} does not fit exit lane {ex}')
                ok(str(d.get('side')) == 'south', f'{tag}: wired door {d} should be a south exit')
            for p in wf.get('pickupSpawns', []):
                px_, py_ = int(p[0]), int(p[1])
                ok(not any(in_rect(px_, py_, r) for r in solids), f'{tag}: wired pickup spawn {(px_, py_)} inside a solid')
                ok(not in_rect(px_, py_, (hx, hy, hw, hh)), f'{tag}: wired pickup spawn {(px_, py_)} inside the hazard')
                ok(floor_like(fid, arr[py_, px_]), f'{tag}: wired pickup spawn {(px_, py_)} not on floor')
            print(f'  wired rooms.json: {len(solids)} solids, {len(doors)} doors (SHOP/NEXT), {len(wf.get("pickupSpawns", []))} pickups')

        # ---- visual openness: clear arena is floor (except hazard + allowed props)
        excl = [(hx, hy, hw, hh)] + [tuple(p) for p in props]
        open_frac = frac_floor(fid, arr, clear, excl)
        ok(open_frac >= 0.985, f'{tag}: clear arena only {open_frac*100:.1f}% floor (visual clutter)')
        # spawns / crate spots / exits are on floor
        for label, pts, rad in (('player spawns', PLAYER_SPAWNS, 6), ('enemy spawns', enemy_pts, 6)):
            for (px_, py_) in pts:
                rect = (px_ - rad, py_ - rad, rad * 2 + 1, rad * 2 + 1)
                f = frac_floor(fid, arr, rect)
                ok(f >= 0.78, f'{tag}: {label} {(px_, py_)} is only {f*100:.0f}% floor (cluttered)')
        for c in CRATE_SPOTS:
            f = frac_floor(fid, arr, c)
            ok(f >= 0.9, f'{tag}: crate spot {c} is only {f*100:.0f}% floor')
        for ex in (EXIT_LEFT, EXIT_RIGHT):
            f = frac_floor(fid, arr, ex)
            ok(f >= 0.9, f'{tag}: exit rect {ex} is only {f*100:.0f}% floor')
            # no hazard signature colour inside an exit rect
            ex_sub = arr[ex[1]:ex[1] + ex[3], ex[0]:ex[0] + ex[2]]
            for col in colors:
                n = int(np.all(ex_sub == np.array(col, dtype=np.uint8), axis=-1).sum())
                ok(n == 0, f'{tag}: hazard pixels inside exit rect {ex}')
        # exit lanes from the bottom edge up to the arena centre (x spans, y136..154) are clean floor
        for (ex0, ex1) in ((84, 112), (208, 236)):
            lane = (ex0, 136, ex1 - ex0, 18)
            f = frac_floor(fid, arr, lane)
            ok(f >= 0.9, f'{tag}: exit lane {lane} only {f*100:.0f}% floor')
        # ---- closed top border (y0..38): the top-centre area x146..174 must read as border, not floor
        strip = arr[0:38, 146:174]
        band = arr[0:38, 28:292]
        if fid == 1:
            f = frac_colors(strip, FOREST_FLOOR)
            ok(f <= 0.05, f'{tag}: top centre reads as grass/dirt ({f*100:.0f}%), expected closed canopy/hedge')
            bf = frac_colors(band, FOREST_FLOOR)
            ok(bf <= 0.06, f'{tag}: top band is {bf*100:.0f}% grass/dirt, expected forest border')
        elif fid == 2:
            f = frac_colors(strip, SAND_COLS)
            ok(f <= 0.10, f'{tag}: top centre reads as sand ({f*100:.0f}%), expected closed dune/boulders')
            bf = frac_colors(band, SAND_COLS)
            ok(bf <= 0.30, f'{tag}: top band is {bf*100:.0f}% sand, expected dune wall + trees')
        elif fid == 3:
            slab = arr[22:38, 28:76].reshape(-1, 3)
            slab_pal = [tuple(int(v) for v in c) for c, _ in Counter(map(tuple, slab)).most_common(12)]
            panel = arr[22:38, 146:174]
            f = frac_colors(panel, slab_pal)
            ok(f >= 0.75, f'{tag}: top centre panel only {f*100:.0f}% temple-wall slab, expected closed wall')
            f2 = frac_colors(panel, [(255, 255, 139)])
            ok(f2 <= 0.15, f'{tag}: top centre panel is {f2*100:.0f}% sand, expected closed wall')
            # the row above the slab (frame y0..10 + sand strip y10..22) must not be walkable floor colour
            above = arr[0:22, 146:174]
            f3 = frac_colors(above, [(156, 123, 164)])
            ok(f3 <= 0.05, f'{tag}: top centre above the wall is {f3*100:.0f}% purple floor, expected frame/sand')
            bf = frac_colors(band, [(255, 255, 139)])
            ok(bf <= 0.45, f'{tag}: top band is {bf*100:.0f}% sand, expected temple wall + sand strip')
        else:
            sub = strip.reshape(-1, 3).astype(int)
            vd = float((sub.sum(axis=1) < 84).mean())
            ok(vd <= 0.02, f'{tag}: top centre has a dark passage ({vd*100:.1f}% very dark), expected closed brick wall')
            f = frac_colors(strip, [(119, 92, 85), (170, 141, 122), (211, 191, 169)])
            ok(f >= 0.18, f'{tag}: top centre only {f*100:.0f}% brick face, expected closed brick wall')
            bf = frac_colors(band, [(119, 92, 85), (170, 141, 122), (211, 191, 169)])
            ok(bf >= 0.18, f'{tag}: top band only {bf*100:.0f}% brick face, expected vault wall')
        # side borders: 12px, so the clear arena must be floor right up to x12 / x307 (no old 28px sand/props)
        for (lx, rx) in ((12, 307),):
            col_l = arr[38:WALK[fid][3] - 2, lx - 0:lx + 2]
            col_r = arr[38:WALK[fid][3] - 2, rx - 1:rx + 1]
            fl = frac_floor(fid, arr, (lx, 38, 2, WALK[fid][3] - 40))
            fr = frac_floor(fid, arr, (rx - 1, 38, 2, WALK[fid][3] - 40))
            ok(fl >= 0.85, f'{tag}: left edge x{lx}..{lx + 1} only {fl*100:.0f}% floor, expected 12px border then floor')
            ok(fr >= 0.85, f'{tag}: right edge x{rx - 1}..{rx} only {fr*100:.0f}% floor, expected 12px border then floor')

        # ---- flood fill at player radius 7
        gx, gy = W // 2, H // 2
        blocked = np.zeros((gy, gx), dtype=bool)
        for j in range(gy):
            for i in range(gx):
                cx, cy = i * 2 + 1, j * 2 + 1
                for r in solids:
                    if (r[0] - PLAYER_R) <= cx < (r[0] + r[2] + PLAYER_R) and (r[1] - PLAYER_R) <= cy < (r[1] + r[3] + PLAYER_R):
                        blocked[j, i] = True
                        break

        def cell(x, y):
            return (min(gx - 1, max(0, x // 2)), min(gy - 1, max(0, y // 2)))

        start = cell(*PLAYER_SPAWNS[0])
        ok(not blocked[start[1], start[0]], f'{tag}: first player spawn blocked in flood fill')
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

        for p in PLAYER_SPAWNS:
            reachable(p[0], p[1], 'player spawn')
        def reachable_near(x, y, name, maxd=9):
            for j in range(gy):
                for i in range(gx):
                    if seen[j, i]:
                        cx_, cy_ = i * 2 + 1, j * 2 + 1
                        if (cx_ - x) ** 2 + (cy_ - y) ** 2 <= maxd * maxd:
                            return
            ok(False, f'{tag}: {name} ({x},{y}) has no reachable floor within {maxd}px')

        for p in enemy_pts:
            # (80,52)/(240,52) sit 4px below the top border; require a reachable floor cell within 9px
            reachable_near(p[0], p[1], 'enemy spawn')
        for c in CRATE_SPOTS:
            reachable(c[0] + 8, c[1] + 8, 'crate spot')
        reachable(EXIT_LEFT[0] + 14, EXIT_LEFT[1] + 9, 'left exit')
        reachable(EXIT_RIGHT[0] + 14, EXIT_RIGHT[1] + 9, 'right exit')
        reachable(160, 46, 'floor just under the closed top border')
        # a tile next to the hazard is reachable (hazard is enterable, not sealed)
        reachable(hx + hw + 6 if hx < 160 else hx - 6, hy + hh // 2, 'floor beside the hazard')
        reachable(160, 100, 'arena centre')
        reachable(44, 60, 'top-left inner arena')
        reachable(276, 60, 'top-right inner arena')
        reachable(44, 140, 'bottom-left inner arena')
        reachable(276, 140, 'bottom-right inner arena')
        open_cells = int((~blocked).sum())
        unreach = int(((~blocked) & (~seen)).sum())
        ok(unreach * 4 <= 500, f'{tag}: {unreach*4}px^2 of open floor unreachable (sealed off)')

        print(f'{tag}: {len(solids)} solids ({len(props)} props, closed top {TOP_BORDER}), hazard {hz} type {htype}, '
              f'clear arena {open_frac*100:.1f}% floor, props block {in_clear}px^2; '
              f'walkable {open_cells*4}px^2, unreachable {unreach*4}px^2, top centre closed')

    # ---- other deliverables
    contact = os.path.join(ROOMS, 'previews', 'arenas-contact.png')
    if ok(os.path.exists(contact), 'previews/arenas-contact.png missing'):
        ok(Image.open(contact).size == (1280, 720), 'arenas-contact.png should be 1280x720')
    ok(os.path.exists(os.path.join(ROOMS, 'ARENA_NOTES.md')), 'ARENA_NOTES.md missing')
    for name in ('floor1-forest.png', 'floor2-desert.png', 'floor3-ruins.png', 'floor4-vault.png'):
        ok(os.path.exists(os.path.join(ROOMS, name)), f'old room {name} missing (must not be overwritten/deleted)')

    print(f'\n{checks[0]} checks, {len(errors)} errors, {len(warnings)} warnings')
    for w in warnings:
        print('  warning:', w)
    for e in errors:
        print('  ERROR:', e)
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
