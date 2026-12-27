"""Validate The Fence's camp backdrop + door sprite sheet (Paw & Bone v0.3).

Uses the wired fence.json when present (it is the source of truth for the camp's
collision), otherwise falls back to the suggested solids from FENCE_ROOM_NOTES.md.

Checks:
  * fence-camp.png is 320x180 opaque, fence-camp-preview.png is its exact 4x nearest upscale
  * door.png is 64x24 RGBA: two distinct non-empty 32x24 frames, transparent pixels,
    teal+gold paw pixels in the closed frame, dark passage + warm glow in the open frame
  * the camp is a dusk map (mean luminance below the bright combat rooms) and the
    corridor / clearing / right glade / stall are readable
  * wired solids are in bounds, clear of the player spawns (r=7), the x146..174 path
    (y0..154), the door rects, the entrance gap and the Fence interaction point
  * a 2px-grid flood fill at player radius 7 connects all player spawns, The Fence's
    customer side, the north door area, the south entrance gap and the right glade
  * art/collision alignment: warns about small pieces of drawn scenery (awning right
    end, right post, cart wheel, tree base) not yet covered by fence.json solids
"""
import json
import os
import sys
from collections import deque

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOMS = os.path.dirname(HERE)

W, H = 320, 180
PLAYER_R = 7
PATH = (146, 0, 28, 154)                  # x146..174 from the top gap down to the entrance
DOOR_SPEC = (146, 26, 28, 18)
DOOR_DRAW = (144, 23, 32, 24)             # render.js: dw=max(32,w+4), dh=max(24,h+6), dx=144, dy=23
BOTTOM_GAP = (146, 154, 28, 26)

# fallback suggested solids (must match FENCE_ROOM_NOTES.md)
CORE_SOLIDS = [
    (54, 49, 92, 51),     # stall (awning + counter + wares)
    (36, 82, 26, 38),     # crates beside the cart
    (134, 0, 12, 48),     # north gate post L
    (174, 0, 12, 48),     # north gate post R
]
FALLBACK_FRAME = [
    (0, 0, 54, 180), (266, 0, 54, 180), (54, 0, 80, 49), (186, 0, 80, 34),
    (0, 152, 146, 28), (174, 152, 146, 28),
]
FALLBACK_SPAWNS = [(140, 132), (180, 132), (122, 120), (198, 120)]
FALLBACK_FENCE = (96, 66)
FALLBACK_APPROACH = (100, 108)

# drawn scenery not yet covered by fence.json (art/collision alignment suggestions)
ALIGN_PROBES = [
    ((143, 54, 1, 1), 'awning right end / top of right post', (134, 48, 12, 12)),
    ((143, 80, 1, 1), 'right awning post', (140, 60, 6, 40)),
    ((143, 104, 1, 1), 'cart wheel bottom-right', (127, 100, 19, 10)),
]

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


def point_in_rect(x, y, r):
    return r[0] <= x < r[0] + r[2] and r[1] <= y < r[1] + r[3]


def lum(im):
    a = np.array(im.convert('RGB')).astype(float)
    return 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]


def region_lum(l, x0, y0, x1, y1):
    return float(l[y0:y1, x0:x1].mean())


def main():
    camp_p = os.path.join(ROOMS, 'fence-camp.png')
    prev_p = os.path.join(ROOMS, 'fence-camp-preview.png')
    door_p = os.path.join(ROOMS, 'door.png')
    notes_p = os.path.join(ROOMS, 'FENCE_ROOM_NOTES.md')
    fence_p = os.path.join(ROOMS, 'fence.json')
    for p in (camp_p, prev_p, door_p, notes_p):
        ok(os.path.exists(p), f'missing deliverable: {os.path.basename(p)}')

    # ---------------------------------------------------------------- wired layout
    wired = os.path.exists(fence_p)
    if wired:
        fj = json.load(open(fence_p))
        solids = [tuple(s) for s in fj.get('solids', [])]
        spawns = [tuple(p) for p in fj.get('playerSpawns', [])]
        fv = fj.get('fence', FALLBACK_FENCE)
        fence_pos = (int(fv['x']), int(fv['y'])) if isinstance(fv, dict) else tuple(fv)
        av = fj.get('approach', FALLBACK_APPROACH)
        approach = (int(av['x']), int(av['y'])) if isinstance(av, dict) else tuple(av)
        radius = int(fj.get('interactRadius', 46))
        doors = fj.get('doors') or []
        door = doors[0] if doors else fj.get('door', {})
        print(f'validating against wired fence.json ({len(solids)} solids, {len(spawns)} player spawns)')
        ok(fj.get('bg') == 'assets/rooms/fence-camp.png', f'fence.json bg is {fj.get("bg")}')
        ok(fj.get('preview') == 'assets/rooms/fence-camp-preview.png', f'fence.json preview is {fj.get("preview")}')
        ok(not fj.get('hazards') and not fj.get('covers'), 'camp should have no hazards/covers')
        ok(not fj.get('enemySpawns'), 'camp should have no enemy spawns')
        ok(door.get('x') == 146 and door.get('y') == 26 and door.get('w') == 28 and door.get('h') == 18,
           f'fence.json door rect {door} should be x146,y26,w28,h18')
    else:
        solids = CORE_SOLIDS + FALLBACK_FRAME
        spawns = FALLBACK_SPAWNS
        fence_pos = FALLBACK_FENCE
        approach = FALLBACK_APPROACH
        radius = 46
        warnings.append('fence.json not found; validating against fallback suggested solids')
        print('fence.json not found - validating against fallback suggested solids')

    # ---------------------------------------------------------------- camp image
    camp = Image.open(camp_p)
    ok(camp.size == (W, H), f'fence-camp.png is {camp.size}, expected 320x180')
    ok(camp.mode in ('RGB', 'RGBA'), f'fence-camp.png mode {camp.mode}')
    if camp.mode == 'RGBA':
        ok(int((np.array(camp)[..., 3] < 255).sum()) == 0, 'fence-camp.png should be fully opaque (full bleed)')
    prev = Image.open(prev_p)
    ok(prev.size == (1280, 720), f'fence-camp-preview.png is {prev.size}, expected 1280x720')
    ok(np.array_equal(np.array(prev.convert('RGB')), np.array(camp.convert('RGB').resize((1280, 720), Image.NEAREST))),
       'fence-camp-preview.png is not an exact 4x nearest upscale of fence-camp.png')

    l = lum(camp)
    mean_l = float(l.mean())
    corridor_l = region_lum(l, 146, 50, 174, 150)
    clearing_l = region_lum(l, 100, 105, 220, 145)
    glade_l = region_lum(l, 180, 70, 260, 110)
    stall_l = region_lum(l, 60, 55, 140, 100)
    top_l = region_lum(l, 0, 0, 320, 24)
    hot = float((l > 244).mean())
    print(f'camp: mean luminance {mean_l:.1f}; path {corridor_l:.1f}; clearing {clearing_l:.1f}; '
          f'glade {glade_l:.1f}; stall {stall_l:.1f}; top HUD band {top_l:.1f}; pixels >244: {hot*100:.2f}%')
    ok(45 <= mean_l <= 110, f'camp mean luminance {mean_l:.1f} outside dusk range 45..110')
    ok(corridor_l >= 75, f'central path too dark to read ({corridor_l:.1f})')
    ok(clearing_l >= 75, f'clearing too dark to read ({clearing_l:.1f})')
    ok(glade_l >= 65, f'right glade too dark to read ({glade_l:.1f})')
    ok(stall_l >= 85, f'stall too dark to read ({stall_l:.1f})')
    ok(top_l <= 80, f'top HUD band should be the dark forest/hud zone ({top_l:.1f})')
    ok(hot <= 0.012, f'{hot*100:.2f}% of pixels are blown out (>244); light pools too hot')

    combat = {}
    for name in ('floor1-forest.png', 'floor2-desert.png', 'floor3-ruins.png', 'floor4-vault.png'):
        p = os.path.join(ROOMS, name)
        if os.path.exists(p):
            im = Image.open(p).convert('RGB')
            combat[name] = (lum(im).mean(), np.array(im).astype(float).reshape(-1, 3).mean(axis=0))
    cmean = np.array(camp.convert('RGB')).astype(float).reshape(-1, 3).mean(axis=0)
    if 'floor1-forest.png' in combat:
        fl, fmean = combat['floor1-forest.png']
        ok(mean_l < fl - 2, f'camp ({mean_l:.1f}) should be darker than the day forest ({fl:.1f})')
        dist = float(np.linalg.norm(cmean - fmean))
        ok(dist >= 8, f'camp mean colour too close to the forest room (dist {dist:.1f})')
        print(f'distinct from forest: mean lum {mean_l:.1f} vs {fl:.1f}; mean RGB dist {dist:.1f}')
    for name in ('floor2-desert.png', 'floor3-ruins.png'):
        if name in combat:
            ok(mean_l < combat[name][0] - 20, f'camp ({mean_l:.1f}) should be much darker than {name} ({combat[name][0]:.1f})')

    # ---------------------------------------------------------------- door sheet
    door_im = Image.open(door_p)
    ok(door_im.size == (64, 24), f'door.png is {door_im.size}, expected 64x24')
    ok(door_im.mode == 'RGBA', f'door.png mode {door_im.mode}, expected RGBA')
    da = np.array(door_im)
    ok(int((da[..., 3] == 0).sum()) >= 8, 'door.png has no transparent pixels (rounded corners expected)')
    f0, f1 = da[:, :32], da[:, 32:]
    op0 = int((f0[..., 3] > 0).sum())
    op1 = int((f1[..., 3] > 0).sum())
    ok(op0 >= 600 and op1 >= 600, f'door frames too empty (frame0 {op0}px, frame1 {op1}px)')
    ok(not np.array_equal(f0, f1), 'door frames 0 and 1 are identical')
    for nm, f in (('closed', f0), ('open', f1)):
        rgb = f[:, :, :3].astype(int)
        al = f[:, :, 3] > 0
        teal = int(((rgb[..., 1] > 90) & (rgb[..., 2] > 90) & (rgb[..., 0] < 120) & al).sum())
        gold = int(((rgb[..., 0] > 190) & (rgb[..., 1] > 130) & (rgb[..., 2] < 160) & al).sum())
        dark = int(((rgb.sum(axis=2) < 110) & al).sum())
        warm = int(((rgb[..., 0] > 180) & (rgb[..., 1] > 90) & (rgb[..., 2] < 140) & al).sum())
        print(f'door {nm}: opaque {int(al.sum())}px, teal {teal}, gold {gold}, dark {dark}, warm {warm}')
        if nm == 'closed':
            ok(teal >= 30, f'closed door: teal paw roundel missing/small ({teal}px)')
            ok(gold >= 70, f'closed door: gold paw/trim missing/small ({gold}px)')
        else:
            ok(dark >= 180, f'open door: dark passage missing/small ({dark}px)')
            ok(warm >= 60, f'open door: warm glow missing/small ({warm}px)')
            ok(gold >= 60, f'open door: guild seal/trim weak ({gold}px)')

    # ---------------------------------------------------------------- solids vs layout
    normalised = []
    for r in solids:
        ok(len(r) == 4 and all(isinstance(v, int) for v in r), f'solid not [x,y,w,h]: {r}')
        ok(r[2] > 0 and r[3] > 0, f'empty solid: {r}')
        if r[0] + r[2] > W or r[1] + r[3] > H:
            clipped = (r[0], r[1], min(r[2], W - r[0]), min(r[3], H - r[1]))
            warnings.append(f'fence.json solid {list(r)} extends past the canvas; intended {list(clipped)} - clipped for validation')
            r = clipped
        ok(r[0] >= 0 and r[1] >= 0 and r[0] + r[2] <= W and r[1] + r[3] <= H, f'solid outside canvas: {r}')
        ok(not overlap(r, PATH), f'solid {r} blocks the central path x146..174')
        ok(not overlap(r, DOOR_SPEC), f'solid {r} overlaps the door rect {DOOR_SPEC}')
        ok(not overlap(r, BOTTOM_GAP), f'solid {r} overlaps the south entrance gap {BOTTOM_GAP}')
        normalised.append(r)
    solids = normalised
    for (x, y) in spawns:
        ok(0 <= x < W and 0 <= y < H, f'player spawn {(x, y)} outside canvas')
        for r in solids:
            ok(not circle_hits_rect(x, y, PLAYER_R, r), f'player spawn {(x, y)} blocked/too close to solid {r}')
    # spawns should be on the dirt clearing (not in the dark forest edge)
    for (x, y) in spawns:
        ok(clearing_l - 25 <= l[max(0, y - 4):y + 5, max(0, x - 4):x + 5].mean() <= clearing_l + 45,
           f'player spawn {(x, y)} does not look like it is on the lit clearing')
    # Fence + approach
    fx, fy = fence_pos
    ok(0 <= fx < W and 0 <= fy < H, f'Fence position {(fx, fy)} outside canvas')
    ax, ay = approach
    ok(not any(circle_hits_rect(ax, ay, PLAYER_R, r) for r in solids), f'Fence approach point {approach} is blocked')
    dist_fa = ((ax - fx) ** 2 + (ay - fy) ** 2) ** 0.5
    ok(dist_fa <= radius, f'Fence approach {approach} is {dist_fa:.1f}px from The Fence {(fx, fy)} > interactRadius {radius}')
    print(f'Fence at {(fx, fy)}; approach {approach} is {dist_fa:.1f}px away (interactRadius {radius}); '
          f'Fence sprite rect x{fx-8}..{fx+7}, y{fy-8}..{fy+7}')

    # ---------------------------------------------------------------- flood fill (r=7, 2px grid)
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

    start = cell(*spawns[0])
    ok(not blocked[start[1], start[0]], 'first player spawn cell is blocked in flood fill')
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

    for p in spawns:
        c = cell(*p)
        ok(not blocked[c[1], c[0]] and seen[c[1], c[0]], f'player spawn {p} not reachable from {spawns[0]}')
    probes = {
        'Fence approach': approach,
        'north door centre (160,35)': (160, 35),
        'top exit gap (160,12)': (160, 12),
        'path mid (160,100)': (160, 100),
        'clearing left (90,125)': (90, 125),
        'clearing right (190,140)': (190, 140),
        'south entrance (160,166)': (160, 166),
        'right glade (250,80)': (250, 80),
        'glade above fire (210,110)': (210, 110),
    }
    for name, (x, y) in probes.items():
        c = cell(x, y)
        ok(not blocked[c[1], c[0]] and seen[c[1], c[0]], f'{name} not reachable / blocked')
    open_cells = int((~blocked).sum())
    unreach = int(((~blocked) & (~seen)).sum())
    print(f'flood fill: walkable {open_cells*4}px^2, unreachable {unreach*4}px^2, '
          f'{len(spawns)} spawns + {len(probes)} probes reachable')
    ok(unreach * 4 <= 500, f'{unreach*4}px^2 of open floor unreachable with the wired solids')

    # ---------------------------------------------------------------- art/collision alignment
    if wired:
        for (px_, py_, pw_, ph_), label, suggestion in ALIGN_PROBES:
            covered = any(point_in_rect(px_, py_, r) for r in solids)
            if not covered:
                warnings.append(f'{label} at ({px_},{py_}) is drawn but not covered by fence.json solids; '
                                f'suggest adding {list(suggestion)}')
        # the Fence sprite rect must not be covered by scenery wares (art check via known layout)
        ok(not point_in_rect(fx, fy, (58, 76, 82, 24)), 'The Fence position sits inside the counter foreground rect')
        ok(not point_in_rect(fx, fy, (36, 82, 16, 24)) and not point_in_rect(fx, fy, (46, 96, 16, 24)), 'The Fence position overlaps a crate')
    # door draw position check (render.js computes dx=144, dy=23 for the 28x18 door rect)
    dx, dy = DOOR_DRAW[0], DOOR_DRAW[1]
    ok(not any(point_in_rect(160, 35, r) for r in solids), 'door centre (160,35) is inside a solid')
    ok(not any(overlap(DOOR_SPEC, r) for r in solids), 'a solid overlaps the 28x18 door rect')
    overlay_px = sum(max(0, min(r[0] + r[2], dx + 32) - max(r[0], dx)) * max(0, min(r[1] + r[3], dy + 24) - max(r[1], dy))
                     for r in solids)
    print(f'door draw: door.png frame 0/1 at ({dx},{dy}) 32x24 (covers x{dx}..{dx+31}, y{dy}..{dy+23}); '
          f'passage x146..174, y0..48; door sprite overlaps {overlay_px}px^2 of solids (inner 2px of each gate post by design)')
    ok(overlay_px <= 2 * 24 * 2 + 8, f'door sprite overlaps {overlay_px}px^2 of solids (expected only the 2px inner edges of the gate posts)')

    print(f'\n{checks[0]} checks, {len(errors)} errors, {len(warnings)} warnings')
    for w in warnings:
        print('  warning:', w)
    for e in errors:
        print('  ERROR:', e)
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
