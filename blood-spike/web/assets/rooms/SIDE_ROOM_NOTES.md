# Side rooms (treasure / elite chambers) — v0.19.0 notes

Four optional side chambers reached from the **left** skirmish door (`SIDE`); from a
side room, the left door (`SHOP`) leads to The Fence's camp and the right door (`NEXT`)
leads to the guardian room. They are wired in
`side.json` (lead-owned; never edited here). The skirmish rooms were updated in the same
pass to two exits (see `SKIRMISH_NOTES.md`); this file covers the four `sideN-*` rooms.

## Deliverables

| File | Size | Bytes | Notes |
|---|---|---|---|
| `side1-forest.png` | 320×180, opaque RGB | 44,345 | Briar Cache — mossy hidden glade, clover/flowers, leaf litter, mossy stone dais + gold paw crest; briar vines & mossy boulders in the borders; mire hazard |
| `side2-desert.png` | 320×180, opaque RGB | 19,725 | Sunscorch Reliquary — sunburst inlaid dais + gold paw crest, radial sand rays, four terracotta sun-glyph tiles; sealed sun-shrine tablet + two steles on the dune bank; quicksand hazard |
| `side3-ruins.png` | 320×180, opaque RGB | 20,777 | Ruin Treasury — gilded flagstone grid + gold treasury medallion, gold rune inlays, cracks, sand drifts; green-brick treasure niches in the temple wall + gold studs; thorns hazard |
| `side4-vault.png` | 320×180, opaque RGB | 20,437 | Vault Treasury — gilded slab grid + brass/stone vault-crest dais, gold studs, sealed vault-door wall relief + two torches, both bottom gates open; floor-spike hazard |
| `side1-forest-preview.png` … `side4-vault-preview.png` | 1280×720 | 58,604 / 32,134 / 37,913 / 36,766 | Exact 4× nearest upscales of the final 320×180 PNGs (no smoothing) |
| `previews/side-contact.png` | 1280×720 | 141,383 | 2×2 contact sheet (2× nearest tiles, readable labels) |
| `_build/build_side.py` | — | — | Deterministic Pillow/numpy generator for the four rooms, previews, contact sheet and `_build/out/side-wired-debug.png` |
| `_build/validate_side.py` | — | — | Validator against `side.json` |
| `SIDE_ROOM_NOTES.md` | — | — | This file |

Final sha256 (stable across two consecutive builds of both builders, see **Determinism**):

```
eaf2ce5d42203be9f251adc76c03efd795720159b9c3811bc42fe0551cf448f7  side1-forest.png
6b918c789568709b88af3846af888b1c1bf8640968c5558923adfc322327be61  side1-forest-preview.png
5994f3f7db7412833ea7c09a5e46e870dd27225655e11833d2c17f7d1cb5f177  side2-desert.png
a14410e096ca50249776149698e1ab9f32cd83fe79d93ee58fcb8e46329f7c9a  side2-desert-preview.png
91348dab03c4423f9701207807ee531a881a18ec244512346f3333d94163bc34  side3-ruins.png
168b50bde7bd32a7c883785d564134705991ebc6d3919e50efd6a1d66cef5203  side3-ruins-preview.png
5d317630f2fdc6dffb98b212b484c14a8e34f2c8e28f93a6a72b240d62037189  side4-vault.png
e06c5f67ae142f01e508027ba49ce71525b1b124cafe0857342865281eb64056  side4-vault-preview.png
7a01e8d4b0eb3e8822efeae268677a7e82fdd9e58024b4a4ca1308d0f00e6bef  previews/side-contact.png
fa48aaa9a30253eed7687eb387cf29604805f6b13cea27a24aebf9147ea27d22  _build/out/side-wired-debug.png
```

Debug art lives only in `_build/out/` (`side-wired-debug.png` overlays the wired `side.json`
layout: solids red, hazard orange, both crates cyan, both doors green, treasure gold circle,
players green, enemies magenta). No temp files, no `__pycache__` (both scripts set
`sys.dont_write_bytecode = True`).

## Build / validate

From `blood-spike-next/`:

```bash
python3 web/assets/rooms/_build/build_side.py      # writes the 4 PNGs, 4 previews, contact sheet, debug overlay
python3 web/assets/rooms/_build/validate_side.py   # 731 checks, 0 errors, 0 warnings; exits non-zero otherwise
```

The scripts resolve all paths relative to `_build/`, so any cwd works; the validator was
run from `blood-spike-next/`. Builds are deterministic (fixed seeds, no clock/random state).

## Geometry (authoritative: `side.json`; read by both builder and validator)

Shared by all four rooms:

* Canvas **320×180**, opaque.
* **Closed top border solid:** `[0, 0, 320, 38]` on every map.
* **12px side borders:** `[0, 38, 12, 116]` / `[308, 38, 12, 116]` on maps 1–3;
  `[0, 38, 12, 112]` / `[308, 38, 12, 112]` on map 4.
* **Clear arena:** x12..308, y38..154 on maps 1–3; x12..308, y38..150 on map 4.
  Maps 1–3 have **no interior solids**; map 4 keeps only the two corner columns
  `[22, 56, 12, 40]` / `[286, 56, 12, 40]` (2 × 480 = 960px² blocked ≤ 1000).
* **Two bottom exits, both open:**
  * LEFT door: `{x: 84, y: 136, w: 28, h: 14, side: "south", label: "SHOP", to: "shop"}`;
  * RIGHT door: `{x: 208, y: 136, w: 28, h: 14, side: "south", label: "NEXT", to: "next"}`.
  The clear lanes are x84..112 and x208..236 from y126 to the border line (y154 on maps
  1–3; y150 at the vault gates). The runtime door sprites sit over the border; no door
  leaves/openings are baked in maps 1–3.
* **Bottom walls:**
  * Maps 1–3: continuous bottom border solid `[0, 154, 320, 26]` (both exits are floor
    lanes + runtime door sprites over the continuous border).
  * Map 4: guardian-style bottom wall `[0,150,82,30]` + `[114,150,92,30]` + `[238,150,82,30]`
    leaving **both gate mouths open**: left `x82..114`, y150..180 and right `x206..238`,
    y150..180 behind the two lanes.
* **Two runtime crate covers:** `[96, 64, 16, 16, 3]` and `[208, 64, 16, 16, 3]` — both
  spots are clear floor (no crate baked).
* **Treasure pedestal spot:** `[160, 64]` — clear flat floor; the runtime treasure is drawn
  there. The art puts a flat inlaid dais/medallion centred on it; a 24×24 window
  `(148,52,24,24)` around the spot is clear of hazard, dark objects and bright objects.
* **Player spawns:** `[140, 138], [180, 138], [122, 120], [198, 120]`.
* **Enemy spawns:** `[64, 56], [256, 56], [160, 92]` (top corners + centre below the dais).
* **Enemy/elite count:** 3 enemies (`enemySpawns` above).
* **Hazard patches** (one per map, exact wired rect/type; same as the map's skirmish room):

| Map | Room | Hazard | Rect (x, y, w, h) | Type |
|---|---|---|---|---|
| 1 | Briar Cache | wet mud mire (slow) | `[36, 108, 44, 22]` | 1 |
| 2 | Sunscorch Reliquary | quicksand pool (slow) | `[244, 104, 48, 24]` | 1 |
| 3 | Ruin Treasury | thorn patch (damage) | `[36, 108, 48, 20]` | 0 |
| 4 | Vault Treasury | 2×2 floor-spike trap (damage) | `[246, 102, 32, 32]` | 0 |

The wired solids are exactly 4 per map on maps 1–3 and 8 on map 4 (as listed above).
Hazard rects sit at the far edge (left for maps 1/3, right for maps 2/4), clear of both
exit lanes, both crates, the treasure window and every spawn.

## Design: how the side rooms read as treasure/elite chambers

Same biomes, same approved border strips and pixel style as the guardian arenas and the
skirmish rooms, but each side room is its own chamber with a flat inlaid treasure dais at
`(160,64)` (radius 22) — no baked chest/pickup, so the runtime treasure sits on the crest:

* **Briar Cache (forest)** — a hidden mossy glade: darker moss patches + clover clusters +
  autumn leaf litter + small white/yellow/lilac flowers, with an ancient cracked stone
  ring (radial joints, moss, gold studs) and a gold paw crest set into it. The borders are
  grown over: the old room's keyed gray and brown boulders sit in the top border with
  hanging briar vines (dark stems, leaves, small thorns) across the top/side borders and
  bottom corners; mushrooms and flowers at the border line. Distinct from Glade Skirmish
  (which has a dirt trail, pond and stump).
* **Sunscorch Reliquary (desert)** — an ancient sun shrine in the dunes: a terracotta/gold
  sunburst dais with a gold paw crest, 16-sector sun rays pressed into the sand around it,
  four terracotta sun-glyph tiles (sun, diamond, eye, chevrons) flanking the dais, subtle
  wind ripples and pebbles. The closed top border holds a carved sandstone shrine tablet
  with a gold sun disc flanked by two paw steles, sitting on a re-created dune background;
  two gold studs on the bottom border. Distinct from Oasis Skirmish (oasis pool + ripples
  + steles, no dais).
* **Ruin Treasury (ruins)** — a gilded temple treasury: 6×3 flagstones over a slightly
  deeper purple, with **gold inlaid joints** (instead of lavender), a gold-ringed purple
  treasury medallion with 12 studs and a gold paw crest at (160,64), six gold rune inlays
  (sun, diamond, chevrons, eye, paw, spiral), hairline cracks, corner sand drifts, stone
  chips, four gold studs around the medallion and four on the side borders. The top wall
  gains two green-brick treasure niches with gold panels at (56,22)/(216,22), keeping the
  columns + cat plaque; the old room's thorn-vine tile in the bottom border is replaced
  by a boulder so **no second hazard visual** exists. Distinct from Ruins Skirmish (5×3
  lavender-seamed courtyard + small runes + 4-column colonnade).
* **Vault Treasury (vault)** — a gilded strongroom: 6×3 carved slabs with **brass/gold
  inlaid seams**, a brass-ringed dark-stone dais with rivets, tick marks and a gold paw
  crest at (160,64), four gold studs, two wall torches at x=124/x=196 (keeping the four
  banners), and a sealed **brass/iron vault-door relief** on the top wall at (160,21) r=12
  (closed decorative relief; the top border stays solid). Columns kept; both bottom gates
  open (x82..114 and x206..238); spikes at far right. Distinct from Vault Antechamber
  (which has a stone paw medallion at (160,120), iron floor grates and torches at 100/220).

No crates, chests, characters, enemies, pickups, door leaves, UI or text are baked in.
All "objects" mentioned above are either border art or flat floor inlays; the runtime
crate/treasure/doors/characters are drawn over the backgrounds.

## Art sources and harvest coordinates

Raw packs were pruned; everything comes from the repo's own assets, with the shared
helpers imported from `_build/build_skirmish.py` (same folder) and `build_lib.py`:

* `_build/out/floor1-forest.png` — grass 32×32 (181,63); dirt tile (149,113) for the mud
  texture; keyed gray boulder (82,56,112,86) at (18,7) and keyed brown boulder
  (212,60,242,88) at (272,9) in the top border; leaf/flower/moss colours.
* `_build/out/floor2-desert.png` — quicksand (52,102,100,126) at (244,104); old dune bank /
  props kept left and right of the shrine; the old sun-idol palette was checked for
  quicksand-signature colours (none used); dune under the shrine re-created with the same
  ridge formula as the arena strip.
* `_build/out/floor3-ruins.png` — purple floor 32×32 (142,98)/(144,73); green-brick niche
  block (112,152,160,168) at (56,22)/(216,22); boulder tile (176,150,192,166) at (264,156)
  replacing the old thorn-vine tile; thorns (50,110,98,130) at (36,108); cat/column/niche
  palettes are only used by the validator.
* `_build/out/floor4-vault.png` — cracked floor 32×32 (144,60)/(112,92)/(160,96); column
  sprites (84,58,100,106)→(20,48) and (220,58,236,106)→(284,48); spikes (252,92,284,124)
  at (246,102).
* `combat1-forest.png` … `combat4-vault.png` — approved border strips reused (top border
  0..38, 12px side borders, bottom border y154..180 / vault y150..180 with both gates).
* `_build/build_skirmish.py` — shared helpers: `paste`, `specks`, `fill_flat`,
  `floor_mask`, `tile_32_grid`, `key_sand`, `key_grass`, `contact_shadow`, `dilate`,
  `tint_slabs`, `carve_grid`, `pick_points`, `draw_mud`, `draw_mushroom`, `marker_sprite`,
  `dune_drop`, `draw_sand_drift`, `draw_ruins_pebbles`, `draw_torch`, `draw_wind_ripples`,
  `draw_pebbles`, `draw_leaf`, rune glyphs and colour constants.
* `build_lib.py` — `W, H, upscale, save_rgb, tile_fill, rect_mask, ragged_mask, darken`.

Original/procedural touches in this pass: the four dais/medallion designs (mossy stone +
gold paw, sunburst, gilded treasury, gilded vault crest), forest moss patches/clover/
flowers, sun rays and sun-glyph tiles, sun-shrine tablet, green-brick niches, gilded seam
highlights, gold studs, briar vines, vault wall relief, torches, contact shadows. No
sprites from outside the listed repo files were used.

## Validator (`_build/validate_side.py`)

`python3 web/assets/rooms/_build/validate_side.py` → **731 checks, 0 errors, 0 warnings**
(exit 0). It checks, against `side.json`:

* **side.json wiring:** parses; 4 floors, ids 1–4, `stage == "side"`, expected
  names/biomes, `bg == "assets/rooms/sideN-*.png"` (file exists, preview exists); solids,
  hazards, covers, player spawns, enemy spawns, `treasureSpawn == [160,64]` and both doors
  (x84 SHOP→shop, x208 NEXT→next) exact; geometry sanity (frames, both exits clear of
  solids/hazard, crates/treasure/spawns clear, vault columns only, both gate mouths open,
  props block 960px² on vault / 0 elsewhere).
* **deliverables:** 320×180 opaque PNGs; previews 1280×720 exactly equal to
  `im.resize((1280,720), NEAREST)`; contact sheet 1280×720 whose four quadrants (below the
  18px label bars) equal the 2× nearest rooms in order, with readable label text; notes and
  builder present; notes list all four files + script names.
* **visual openness:** clear-arena floor-like ≥ 98.5% excluding the hazard rect (and the
  two column sprites on the vault) and every 16×16 floor cell ≥ 65% floor-like. Measured:
  99.97% / 99.89% / 99.62% / 100.00%; min cells 98% / 91% / 75% / 100%.
* **closed top border:** forest grass/dirt palette 0.0% in the top-centre strip (band
  1.0%); desert sand 0.0% (band 3.5%); ruins above-wall purple floor 0.0%, wall panel 100%
  slab/cat/column art, panel sand 3.6%, band 69.3% wall/niche art, 25.8% sand; vault
  very-dark (<85) 0.0%, brick face 14.6% in the strip (the sealed relief covers part of it)
  and 21.4% in the band.
* **both exits open:** both triggers (y136..150) and approaches (y126..150) ≥95%
  floor-like, 0 hazard pixels, ≤4 very-dark pixels (the side hand-drawn art has none in
  the lanes); maps 1–3 lanes open to y154 and the bottom border under both exits is
  continuous border art (no dark gate cut: ≤35% dark); vault: dark passage pixels confined
  to x79..116 ∪ x203..240, both gate interiors ≥90% dark, brick wall between and outside
  the gates ≥90% brick, no solid blocks either gate mouth.
* **hazard:** signature present inside the exact wired rect (134 / 204 / 98 / 36 px; bbox
  contained in the rect, coverage ≥ 85%/80%, 85%/80%, 80%/55%, spikes count ≥ 24) and
  **0 signature pixels outside the rect in the whole image** (no second hazard visual);
  types 1/1/0/0 for maps 1–4.
* **crates / treasure / spawns:** both 16×16 crate spots are ≥98% floor-like with 0
  hazard, 0 bright (min channel > 225) and 0 very-dark (sum < 85) pixels (no baked
  crate/chest/pickup); the 24×24 treasure window (148,52,24,24) around (160,64) is ≥95%
  floor-like with 0 hazard, 0 very-dark and 0 bright pixels (a flat inlaid dais, no baked
  chest/treasure); player/enemy 13×13 spawn windows ≥80% floor-like with no hazard.
* **flood fill** at player radius 7 (2px grid, wired solids): all player spawns, enemy
  spawns, both crate spots, the treasure pedestal spot, both exit lanes, the floor under
  the closed top border, arena centre and inner corners are reachable; the vault's left and
  right gate mouths are reachable; the cells on the border line under both exit lanes are
  solid on maps 1–3; unreachable open floor = **0px²** (walkable 28,764 / 28,764 / 28,764 /
  26,628px²).
* **side borders:** 2px strips x12..13 / x306..307 are ≥85% floor-like (measured
  100/100, 97.8/98.7, 99.1/91.2, 100/100).

`_build/out/side-wired-debug.png` is a 2×2 overlay of the wired `side.json` layout on the
final art (debug only).

## Determinism

Two consecutive builds of **both** `build_skirmish.py` and `build_side.py` were hashed;
all 20 outputs (8 backgrounds, 8 previews, 2 contact sheets, 2 debug overlays) were
byte-identical across the runs (`diff` empty). Saved as opaque RGB with `optimize=True`;
previews/contact use nearest resampling only. See **Deliverables** for the `side` hashes;
the final on-disk hashes are also in the build/verify transcript.

## Caveats / notes for the lead

* **Write scope:** the four `sideN-*` backgrounds/previews, `previews/side-contact.png`,
  `_build/build_side.py`, `_build/validate_side.py`, `SIDE_ROOM_NOTES.md` (plus
  `_build/out/side-wired-debug.png` as debug art), and the updated skirmish deliverables.
  `side.json`, `skirmish.json`, `rooms.json`, JS/tests/docs and live `blood-spike/` were
  not touched.
* **The treasure dais is flat floor, not an obstacle.** It is an inlaid 44px-wide circle
  centred on (160,64); it counts as floor-like in the validator and carries no solid. The
  runtime treasure/elite sprite should be drawn over it at/near (160,64). The dais bottom
  reaches y85, leaving the enemy spawn (160,92) window (y86..98) clear; it is 26px clear of
  both crate rects and well clear of both exit lanes and the hazard.
* **Dais / treasure window colours are deliberately warm and mid-tone:** the treasure
  window (148,52,24,24) has zero very-dark (<85) and zero bright (min>225) pixels, so a
  baked chest/pickup would be caught by the validator; highlights peak at (255,240,180)
  (min channel 180).
* **Crate spots are plain floor** (no seams, runes or studs inside them): vault/ruins seam
  grids use x=64/116/160/204/256 and y=86/118 so neither crate rect (96..112 & 208..224,
  y64..80) is crossed; the dais is 26px away. Both crate spots contain zero very-dark
  pixels.
* **Vault side room:** seams and the medallion sit on the same grid as the skirmish vault
  but the side room's dais is at (160,64) instead of (160,120), the seams are gilded, and
  the top wall has the sealed brass vault relief (plus torches at 124/196 rather than
  100/220). The seam x160 / y86 cross the enemy spawn (160,92) window and the dais covers
  the seam under it; these are flat grooves (floor-like), not objects. Both bottom gates
  (`x82..114`, `x206..238`) are open, matching the 8 guardians-style solids.
* **Side1 moss patches** are darker grass-coloured floor areas (flat, floor-like), not
  hazards or obstacles; the only hazard visual is the mire at `[36,108,44,22]`. The briar
  vines are dark green/brown border art on the closed borders (no mud-signature colours;
  0 mud-signature pixels outside the mire).
* **Side2 shrine** replaces the combat2 props on the top border at x88..248 with a
  re-created dune background, a sun tablet at (146,12,28,26) and paw steles at (112,20) and
  (192,20); the old corner palm and outer props remain. The sun dais, glyph tiles and
  shrine colours deliberately avoid the quicksand signature colours (112,52,30)/(96,44,26).
* **Side3 bottom border:** as in the skirmish ruins room, the old thorn-vine tile at
  old x264..280 is replaced with a boulder tile at (264,156) so the thorn signature exists
  only inside `[36,108,48,20]`. The two green-brick niches in the top wall sit at
  x56..104 and x216..264, clear of the cat plaque and both orange columns.
* **Side4 wall relief:** the brass/iron round relief at (160,21), r=12 is a **closed,
  decorative** vault door on the top wall; the top border stays solid `[0,0,320,38]`, no
  passage/dark pixels exist there (very-dark <85 = 0.0%), and it is partially hidden by
  the HUD in play like the rest of the top border.
* **HUD:** the top border is 38px; only the lower ~12px is visible in play. The daises
  (y42..86) are fully inside the playfield; the top-border steles/shrine/niches/relief are
  complete in the previews and partly covered by the HUD in play.
* **Runtime overlays:** crates (2), treasure (1), the two doors (SHOP/NEXT), characters and
  the HUD are expected to be drawn over these backgrounds; the art leaves those rects
  clear. No crates, chests, pickups, characters, enemies, door leaves, UI or text are
  baked.
* **No raw packs / no network:** only the repo's `_build/out/floorN-*.png`, the current
  `combatN-*.png` border strips, `build_lib.py` and `_build/build_skirmish.py` helpers are
  read; raw source packs are not needed.
