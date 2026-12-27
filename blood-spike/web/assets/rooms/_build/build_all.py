"""Build all four Paw & Bone rooms and write the final deliverables.

Outputs (relative to blood-spike/web/assets/rooms/):
  floor1-forest.png ... floor4-vault.png        320x180 native backdrops
  floor1-forest-preview.png ...                 1280x720 nearest upscales
  previews/rooms-contact.png                    2x2 contact sheet of all four
  rooms.json                                    layout + collision data
"""
import json
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOMS = os.path.dirname(HERE)            # blood-spike/web/assets/rooms
WEB = os.path.dirname(os.path.dirname(ROOMS))  # blood-spike/web
sys.path.insert(0, HERE)

import build_forest
import build_desert
import build_ruins
import build_vault
from build_lib import W, H, upscale, save_rgb

SOURCES = {
    1: {
        'pack': 'Pixel Crawler - Free Pack (Exterior 0.1), Anokolisa',
        'licence': 'Free commercial (custom terms, no resale); no attribution required',
        'assets': [
            'Environment/Tilesets/Floors_Tiles.png (grass fill, brown dirt clearing, mud base)',
            'Environment/Props/Static/Trees/Model_01 (Size_02, Size_03) (trees)',
            'Environment/Props/Static/Rocks.png (boulders)',
            'Environment/Props/Static/Vegetation.png (bushes, ferns, tall plants, cattails, violets, tufts, flowers, mushrooms, pebbles)',
        ],
        'mixed_in': '8-bit Adventure Pack Overworld tiles 320/324 (thorn vines, recoloured for the forest bramble hazard only)',
    },
    2: {
        'pack': '8-bit Adventure Pack, Chequered Ink',
        'licence': 'CC0 (public domain); no attribution required',
        'assets': [
            'Tiles/Overworld (tile numbers): 12,13,30,31,32,33,51,10 (oasis pond), 53 (sand), 45,46 (sprout/flower sand), 137 (orange sand), 127,148,149,150,173,174,187,110 (sand decor), 130,131,171,172,152 (palms), 34,35,54,55 (shade tree), 298,299,300 (rocks), 129,168,169,170 (cacti/flowers), 165 (sun idol), 156,157 (pond plants/swirl)',
            'Tiles/Overworld 320,324 (thorn vines, recoloured for the thorn hazard only)',
        ],
        'mixed_in': 'none',
    },
    3: {
        'pack': '8-bit Adventure Pack, Chequered Ink',
        'licence': 'CC0 (public domain); no attribution required',
        'assets': [
            'Tiles/Overworld (tile numbers): 154 (purple temple floor), 53,169,170,110,168 (sand drifts & plants), 301,302,303 (purple wall slabs), 309,310,311 (orange temple block), 291,292 (pillars), 290 (cat statue), 314 (shrine), 321,322,323,324 (green brick ruins), 298,299,300 (boulders), 273,274 (glyph tiles)',
            'Tiles/Overworld 320,324 (thorn vines, recoloured for the thorn hazards only)',
        ],
        'mixed_in': 'none',
    },
    4: {
        'pack': '0x72 DungeonTileset II v1.7',
        'licence': 'CC0 (assets); no attribution required',
        'assets': [
            'frames/floor_1..8 (cracked stone floor), wall_mid/wall_left/wall_right, wall_top_left/mid/right (brick walls + trim), wall_banner_red/blue/green/yellow, wall_hole_1, column (stone columns), floor_spikes_anim_f2 (extended floor spikes), skull',
        ],
        'mixed_in': 'none',
    },
}

FLOOR_NOTES = {
    1: 'Playfield stays inside x12..308 / y26..154. Frame is a thick Pixel Crawler forest edge (tree canopies overhang the bounds); solid rects match tree trunks/lower canopies, boulders and the frame. 2 hazards: bramble (type 0) and mud mire (type 1).',
    2: 'Playfield stays inside x12..308 / y26..154. Oasis pond solid = exact bounding box of the water + green rim. Two hazards: central thorn patch (type 0) and a quicksand pool (type 1) on the left, both drawn inside their rects. Orange sand patches are decorative and larger than the hazard rects; the right-hand orange dune is plain decoration.',
    3: 'Playfield stays inside x12..308 / y26..154. Frame = dark purple stone + sand drifts + overgrown masonry. Thorn patches (type 0) are drawn inside their rects. Cat statue at (116,28) and green-brick ruins are solids; small sand plants are decoration only.',
    4: 'Vault uses real dungeon walls: top wall band y0..48, side walls x0..16 / x304..320, bottom wall y150..180. So the walkable interior is x16..304 / y48..150 (the walls replace the nominal 12/26/154/308 bounds) and the bottom wall starts 4px above the nominal y154 edge. The top 24px (HUD) hides the wall trim; banners, columns and floor remain visible. Floor-spike traps (type 0) are 2x2 tiles of floor_spikes_anim_f2. Crate/chest cover is not drawn.',
}


def normalise_floor(raw, idx):
    floor = {
        'id': raw['id'],
        'name': raw['name'],
        'biome': raw['biome'],
        'bg': raw['bg'],
        'preview': raw.get('preview', raw['bg'].replace('.png', '-preview.png')),
        'solids': [list(map(int, s)) for s in raw['solids']],
        'covers': [list(map(int, c)) for c in raw['covers']],
        'hazards': [list(map(int, h)) for h in raw['hazards']],
        'enemySpawns': [list(map(int, p)) for p in raw['enemySpawns']],
        'playerSpawns': [list(map(int, p)) for p in raw['playerSpawns']],
    }
    return floor


def build_contact(previews):
    """2x2 contact sheet of the four rooms at 2x native (640x360 each) = 1280x720."""
    sheet = Image.new('RGB', (1280, 720), (18, 18, 22))
    d = ImageDraw.Draw(sheet)
    labels = ['1 FOREST - Mosslight Glade', '2 DESERT - Sunscorch Oasis',
              '3 RUINS - Moonlit Temple Ruins', '4 VAULT - The Cursed Vault']
    for i, img in enumerate(previews):
        half = img.resize((640, 360), Image.NEAREST).convert('RGB')
        x, y = (i % 2) * 640, (i // 2) * 360
        sheet.paste(half, (x, y))
        d.rectangle([x, y, x + 639, y + 14], fill=(12, 12, 16))
        d.text((x + 6, y + 2), labels[i], fill=(255, 226, 120))
    return sheet


def main():
    os.makedirs(os.path.join(ROOMS, 'previews'), exist_ok=True)
    os.makedirs(os.path.join(HERE, 'out'), exist_ok=True)
    out = {}
    floors = []
    previews_4x = []

    # ---- Forest
    img = build_forest.build()
    solids = build_forest.compute_solids()
    raw = build_forest.data(solids)
    out[1] = (img, raw)

    # ---- Desert
    img = build_desert.build()
    pond = build_desert._POND_BBOX
    solids = build_desert.actual_solids(pond)
    raw = build_desert.data(solids, pond)
    raw.pop('pondSolid', None)
    out[2] = (img, raw)

    # ---- Ruins
    img = build_ruins.build()
    raw = build_ruins.data()
    out[3] = (img, raw)

    # ---- Vault
    img = build_vault.build()
    raw = build_vault.data()
    out[4] = (img, raw)

    for fid in (1, 2, 3, 4):
        img, raw = out[fid]
        raw['preview'] = raw['bg'].replace('.png', '-preview.png')
        raw['source'] = SOURCES[fid]['pack']
        raw['notes'] = FLOOR_NOTES[fid]
        floor = normalise_floor(raw, fid)
        floors.append(floor)
        name = os.path.basename(floor['bg'])
        save_rgb(img, os.path.join(ROOMS, name))
        prev = upscale(img, 4)
        save_rgb(prev, os.path.join(ROOMS, os.path.basename(floor['preview'])))
        previews_4x.append(prev)

    contact = build_contact(previews_4x)
    save_rgb(contact, os.path.join(ROOMS, 'previews', 'rooms-contact.png'))

    rooms = {
        'game': 'Paw & Bone',
        'version': 1,
        'generated': '2026-12-26',
        'canvas': {'width': W, 'height': H, 'scale': 4},
        'playfield': {'x0': 12, 'y0': 26, 'x1': 308, 'y1': 154},
        'coordinateSystem': 'Native 320x180 pixels, origin top-left. All rects are [x, y, w, h] with x,y = top-left. Solids/covers/hazards block or affect the axis-aligned rect area.',
        'coverConvention': {
            'rect': '[x, y, w, h, hp]',
            'size': [16, 16],
            'defaultHp': 3,
            'drawnInBackground': False,
            'note': 'Destructible crate / cursed chest. Engine/renderer draws it dynamically. Rects are open and reachable; they block movement and projectiles while alive.',
        },
        'hazardTypes': {
            '0': 'damaging spikes / thorns',
            '1': 'slowing mire / quicksand',
        },
        'hazardConvention': 'Each hazard rect is the exact bounding box of the hazard visual painted into the background; hazard visuals are static and are not drawn by the engine.',
        'floors': floors,
        'sources': {str(k): v for k, v in SOURCES.items()},
        'notes': {
            'hud': 'HUD overlays cover roughly the top 24px and bottom 20px; all spawns, covers and hazard zones sit below y=26 and above y=154.',
            'frames': 'Forest/desert/ruins keep the playfield x12..308, y26..154 and add frame solids for the out-of-bounds border art. Vault uses dungeon walls that replace the nominal bounds (walkable x16..304, y48..150); see floor 4 notes.',
            'coverSprites': 'Covers are 16x16 on every floor. The existing assets/enemies/crate.png is 16x16; 0x72 crate.png is 16x24 if a taller vault crate is preferred (anchor bottom to the cover rect).',
            'build': 'Generated by _build/build_all.py; validated by _build/validate.py; debug overlays in _build/out/floor*-debug.png.',
        },
    }
    with open(os.path.join(ROOMS, 'rooms.json'), 'w') as f:
        json.dump(rooms, f, indent=2)
        f.write('\n')
    print('wrote', len(floors), 'floors to', os.path.join(ROOMS, 'rooms.json'))


if __name__ == '__main__':
    main()
