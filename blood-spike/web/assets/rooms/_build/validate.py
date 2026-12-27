"""Validate Paw & Bone rooms.json + backdrops.

Checks:
  * rooms.json parses, has 4 floors with the required fields/types
  * bg PNGs exist at the web root, are 320x180, and previews are exact 4x nearest upscales (1280x720)
  * every solid/cover/hazard rect is integer and inside the canvas; covers/hazards sit inside the playfield
  * player spawns are exact and clear (r=7 circle) of solids/covers/hazards
  * enemy spawns (6 per floor) are clear (r=8 circle), inside the walkable area, away from player spawns
  * covers (2-3 per floor) are 16x16, open and reachable; hazards (1-2 per floor) are drawn where the rects are
  * walkability flood-fill (2px grid, player radius 7): all player spawns, enemy spawns, covers and hazards reachable,
    and unreachable open area is negligible (no sealed-off traps)
"""
import json
import os
import sys
from collections import deque

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOMS = os.path.dirname(HERE)
WEB = os.path.dirname(os.path.dirname(ROOMS))

W, H = 320, 180
PLAY = (12, 26, 308, 154)
WALKABLE = {1: PLAY, 2: PLAY, 3: PLAY, 4: (16, 48, 304, 150)}
PLAYER_R = 7
ENEMY_R = 8
REQUIRED = ['id', 'name', 'biome', 'bg', 'solids', 'covers', 'hazards', 'enemySpawns', 'playerSpawns']
EXPECTED_PLAYER_SPAWNS = [[140, 138], [180, 138], [122, 120], [198, 120]]

# hazard visual signatures: (colors, min pixel count, (min bbox width fraction, min bbox height fraction))
SIG = {
    1: {0: ([(98, 189, 32)], 80, (0.8, 0.55)), 1: ([(28, 24, 12)], 60, (0.85, 0.8))},
    2: {0: ([(98, 189, 32)], 80, (0.8, 0.55)), 1: ([(112, 52, 30), (96, 44, 26)], 100, (0.85, 0.8))},
    3: {0: ([(98, 189, 32)], 80, (0.8, 0.55))},
    4: {0: ([(60, 159, 156)], 24, (0.0, 0.0))},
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


def inflate(r, p):
    return [r[0] - p, r[1] - p, r[2] + 2 * p, r[3] + 2 * p]


def circle_hits_rect(cx, cy, r, rect):
    """True if a circle (cx,cy,r) intersects the rect."""
    nx = min(max(cx, rect[0]), rect[0] + rect[2])
    ny = min(max(cy, rect[1]), rect[1] + rect[3])
    return (cx - nx) ** 2 + (cy - ny) ** 2 < r * r


def in_rect(x, y, r):
    return r[0] <= x <= r[0] + r[2] and r[1] <= y <= r[1] + r[3]


def load_image(rel):
    p = os.path.join(WEB, rel)
    return Image.open(p).convert('RGB') if os.path.exists(p) else None


def main():
    jp = os.path.join(ROOMS, 'rooms.json')
    ok(os.path.exists(jp), 'rooms.json missing')
    with open(jp) as f:
        data = json.load(f)
    floors = data.get('floors')
    ok(isinstance(floors, list) and len(floors) == 4, 'floors must be a list of 4')
    ok(data.get('coverConvention', {}).get('drawnInBackground') is False, 'coverConvention.drawnInBackground should be false')
    ok([f['id'] for f in floors] == [1, 2, 3, 4], 'floor ids must be 1..4')

    bgs = {}
    for fl in floors:
        fid = fl['id']
        tag = f'floor {fid}'
        for k in REQUIRED:
            ok(k in fl, f'{tag}: missing key {k}')
        ok(isinstance(fl['name'], str) and fl['name'], f'{tag}: name')
        ok(isinstance(fl['biome'], str) and fl['biome'], f'{tag}: biome')
        ok(fl['bg'] == f'assets/rooms/floor{fid}-' + fl['bg'].split('-', 1)[1], f'{tag}: bg path should be assets/rooms/floor{fid}-<biome>.png (got {fl["bg"]})')
        ok(fl['bg'].startswith('assets/rooms/'), f'{tag}: bg relative to web root')

        # ---- images
        img = load_image(fl['bg'])
        if ok(img is not None, f'{tag}: bg file missing: {fl["bg"]}'):
            ok(img.size == (W, H), f'{tag}: bg is {img.size}, expected 320x180')
            bgs[fid] = img
        prev = load_image(fl['preview'])
        if ok(prev is not None, f'{tag}: preview missing: {fl["preview"]}'):
            ok(prev.size == (1280, 720), f'{tag}: preview is {prev.size}, expected 1280x720')
            if img is not None:
                ok(np.array_equal(np.array(prev), np.array(img.resize((1280, 720), Image.NEAREST))),
                   f'{tag}: preview is not an exact 4x nearest upscale of the bg')

        solids = [list(map(int, s)) for s in fl['solids']]
        covers = [list(map(int, c)) for c in fl['covers']]
        hazards = [list(map(int, h)) for h in fl['hazards']]
        es = [list(map(int, p)) for p in fl['enemySpawns']]
        ps = [list(map(int, p)) for p in fl['playerSpawns']]
        walk = WALKABLE[fid]

        ok(len(ps) == 4 and ps == EXPECTED_PLAYER_SPAWNS, f'{tag}: playerSpawns should be {EXPECTED_PLAYER_SPAWNS}')
        ok(len(es) == 6, f'{tag}: expected 6 enemySpawns, got {len(es)}')
        ok(2 <= len(covers) <= 3, f'{tag}: expected 2-3 covers, got {len(covers)}')
        ok(1 <= len(hazards) <= 2, f'{tag}: expected 1-2 hazards, got {len(hazards)}')

        # ---- rect bounds / format
        for s in solids:
            ok(len(s) == 4 and all(isinstance(v, int) for v in s), f'{tag}: solid not [x,y,w,h]: {s}')
            ok(s[0] >= 0 and s[1] >= 0 and s[0] + s[2] <= W and s[1] + s[3] <= H, f'{tag}: solid outside canvas: {s}')
            ok(s[2] > 0 and s[3] > 0, f'{tag}: empty solid: {s}')
        for c in covers:
            ok(len(c) == 5 and all(isinstance(v, int) for v in c), f'{tag}: cover not [x,y,w,h,hp]: {c}')
            ok(c[0] >= PLAY[0] and c[1] >= PLAY[1] and c[0] + c[2] <= PLAY[2] and c[1] + c[3] <= PLAY[3],
               f'{tag}: cover outside playfield: {c}')
            ok(c[2] == 16 and c[3] == 16, f'{tag}: cover should be 16x16: {c}')
            ok(c[4] >= 1, f'{tag}: cover hp: {c}')
            ok(not any(overlap(c, s) for s in solids), f'{tag}: cover overlaps a solid: {c}')
            ok(not any(overlap(c, h) for h in hazards), f'{tag}: cover overlaps a hazard: {c}')
            ok(c[0] >= walk[0] and c[1] >= walk[1] and c[0] + c[2] <= walk[2] and c[1] + c[3] <= walk[3],
               f'{tag}: cover outside walkable area: {c}')
        for h in hazards:
            ok(len(h) == 5 and all(isinstance(v, int) for v in h), f'{tag}: hazard not [x,y,w,h,type]: {h}')
            ok(h[4] in (0, 1), f'{tag}: hazard type must be 0 or 1: {h}')
            ok(h[0] >= PLAY[0] and h[1] >= PLAY[1] and h[0] + h[2] <= PLAY[2] and h[1] + h[3] <= PLAY[3],
               f'{tag}: hazard outside playfield: {h}')
            ok(h[0] >= walk[0] and h[1] >= walk[1] and h[0] + h[2] <= walk[2] and h[1] + h[3] <= walk[3],
               f'{tag}: hazard outside walkable area: {h}')
            ok(not any(overlap(h, s) for s in solids), f'{tag}: hazard overlaps a solid: {h}')
            ok(h[2] >= 16 and h[3] >= 16, f'{tag}: hazard smaller than one 16px tile: {h}')

        # ---- player spawns clear (r=7 circle)
        for p in ps:
            ok(p[0] - PLAYER_R >= walk[0] and p[0] + PLAYER_R <= walk[2] and p[1] - PLAYER_R >= walk[1] and p[1] + PLAYER_R <= walk[3],
               f'{tag}: player spawn {p} too close to the room edge')
            for s in solids:
                ok(not circle_hits_rect(p[0], p[1], PLAYER_R, s), f'{tag}: player spawn {p} inside/too close to solid {s}')
            for c in covers:
                ok(not circle_hits_rect(p[0], p[1], PLAYER_R, c), f'{tag}: player spawn {p} inside/too close to cover {c}')
            for h in hazards:
                ok(not circle_hits_rect(p[0], p[1], PLAYER_R, h), f'{tag}: player spawn {p} inside/too close to hazard {h}')

        # ---- enemy spawns clear (r=8 circle), away from player spawns, inside walkable area
        for p in es:
            ok(p[0] - ENEMY_R >= walk[0] and p[0] + ENEMY_R <= walk[2] and p[1] - ENEMY_R >= walk[1] and p[1] + ENEMY_R <= walk[3],
               f'{tag}: enemy spawn {p} too close to the room edge / wall')
            for s in solids:
                ok(not circle_hits_rect(p[0], p[1], ENEMY_R, s), f'{tag}: enemy spawn {p} inside/too close to solid {s}')
            for c in covers:
                ok(not circle_hits_rect(p[0], p[1], ENEMY_R, c), f'{tag}: enemy spawn {p} inside/too close to cover {c}')
            for h in hazards:
                ok(not circle_hits_rect(p[0], p[1], ENEMY_R, h), f'{tag}: enemy spawn {p} inside/too close to hazard {h}')
            for pp in ps:
                d = ((p[0] - pp[0]) ** 2 + (p[1] - pp[1]) ** 2) ** 0.5
                ok(d >= 40, f'{tag}: enemy spawn {p} too close to player spawn {pp} ({d:.0f}px)')

        # ---- hazard visuals match rects
        if img is not None and fid in SIG:
            arr = np.array(img)
            for h in hazards:
                x, y, w, hh, typ = h
                rule = SIG[fid].get(typ)
                if rule is None:
                    warnings.append(f'{tag}: no visual signature rule for hazard type {typ}')
                    continue
                colors, min_count, (cw, chh) = rule
                x0, y0, x1, y1 = x - 6, y - 6, x + w + 6, y + hh + 6
                sub = arr[max(0, y0):min(H, y1), max(0, x0):min(W, x1)]
                m = np.zeros(sub.shape[:2], dtype=bool)
                for col in colors:
                    m |= np.all(sub == np.array(col, dtype=np.uint8), axis=-1)
                total = int(m.sum())
                ok(total >= min_count, f'{tag}: hazard {h} visual signature {colors} only {total}px in window (need {min_count})')
                if total:
                    ys, xs = np.where(m)
                    bx0, bx1 = xs.min() + max(0, x0), xs.max() + max(0, x0)
                    by0, by1 = ys.min() + max(0, y0), ys.max() + max(0, y0)
                    ok(bx0 >= x - 1 and by0 >= y - 1 and bx1 <= x + w and by1 <= y + hh,
                       f'{tag}: hazard visual extends outside its rect {h}: signature bbox ({bx0},{by0})-({bx1},{by1})')
                    ok((bx1 - bx0 + 1) / w >= cw, f'{tag}: hazard visual too narrow for rect {h} ({(bx1-bx0+1)}/{w})')
                    ok((by1 - by0 + 1) / hh >= chh, f'{tag}: hazard visual too short for rect {h} ({(by1-by0+1)}/{hh})')

        # ---- walkability flood fill on a 2px grid (player radius 7)
        gx, gy = W // 2, H // 2
        blocked = np.zeros((gy, gx), dtype=bool)
        for j in range(gy):
            for i in range(gx):
                cxp, cyp = i * 2 + 1, j * 2 + 1
                if not (walk[0] <= cxp < walk[2] and walk[1] <= cyp < walk[3]):
                    blocked[j, i] = True
                    continue
                for r in solids + covers:
                    ir = inflate(r, PLAYER_R)
                    if ir[0] <= cxp < ir[0] + ir[2] and ir[1] <= cyp < ir[1] + ir[3]:
                        blocked[j, i] = True
                        break

        def cell_of(x, y):
            return (min(gx - 1, max(0, x // 2)), min(gy - 1, max(0, y // 2)))

        start = cell_of(*ps[0])
        ok(not blocked[start[1], start[0]], f'{tag}: player spawn cell blocked in flood fill')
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
        open_cells = int((~blocked).sum())
        unreach_cells = int(((~blocked) & (~seen)).sum())
        un_area = unreach_cells * 4
        ok(un_area <= max(600, int(0.03 * open_cells * 4)), f'{tag}: {un_area}px^2 of open floor is unreachable (sealed off)')
        if unreach_cells:
            ys, xs = np.where((~blocked) & (~seen))
            warnings.append(f'{tag}: unreachable open pocket(s) ~{un_area}px^2 around ({int(xs.mean()*2)},{int(ys.mean()*2)})')

        for p in ps:
            c = cell_of(*p)
            ok(seen[c[1], c[0]], f'{tag}: player spawn {p} not reachable from {ps[0]}')
        for p in es:
            c = cell_of(*p)
            ok(seen[c[1], c[0]], f'{tag}: enemy spawn {p} not reachable from player spawn {ps[0]}')
        for c in covers:
            found = False
            for dx in range(-1, 2):
                for dy in range(-1, 2):
                    for px_ in (c[0] - 3, c[0] + c[2] + 3):
                        for py_ in (c[1] - 3, c[1] + c[3] + 3):
                            pass
            # check that some reachable cell is directly adjacent to the cover (within 12px of its centre)
            ccx, ccy = c[0] + c[2] / 2, c[1] + c[3] / 2
            for j in range(gy):
                for i in range(gx):
                    if seen[j, i] and abs((i * 2 + 1) - ccx) <= c[2] / 2 + 10 and abs((j * 2 + 1) - ccy) <= c[3] / 2 + 10:
                        found = True
                        break
                if found:
                    break
            ok(found, f'{tag}: cover {c} has no reachable adjacent floor')
        for h in hazards:
            found = False
            hcx, hcy = h[0] + h[2] / 2, h[1] + h[3] / 2
            for j in range(gy):
                for i in range(gx):
                    if seen[j, i] and abs((i * 2 + 1) - hcx) <= h[2] / 2 + 12 and abs((j * 2 + 1) - hcy) <= h[3] / 2 + 12:
                        found = True
                        break
                if found:
                    break
            ok(found, f'{tag}: hazard {h} has no reachable adjacent floor')

        print(f'floor {fid} {fl["name"]}: {len(solids)} solids, {len(covers)} covers, {len(hazards)} hazards, '
              f'{len(es)} enemy spawns; walkable {open_cells*4}px^2, unreachable {un_area}px^2')

    # contact sheet
    contact = os.path.join(ROOMS, 'previews', 'rooms-contact.png')
    if ok(os.path.exists(contact), 'previews/rooms-contact.png missing'):
        im = Image.open(contact)
        ok(im.size == (1280, 720), f'contact sheet is {im.size}, expected 1280x720')

    # README file
    ok(os.path.exists(os.path.join(ROOMS, 'README.txt')), 'README.txt missing')

    print(f'\n{checks[0]} checks, {len(errors)} errors, {len(warnings)} warnings')
    for w in warnings:
        print('  warning:', w)
    for e in errors:
        print('  ERROR:', e)
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
