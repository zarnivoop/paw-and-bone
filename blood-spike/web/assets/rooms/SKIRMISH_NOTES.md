# Skirmish rooms (two-room maps, two exits) — v0.19.0 notes

Four 320×180 "approach" chambers for maps 1–4. Each map opens in one of these skirmish
rooms, which now has **two bottom exits**: the LEFT door `SIDE`/`SHOP` goes to the
optional side room (`side1-forest.png` … `side4-vault.png`, see `SIDE_ROOM_NOTES.md`),
the RIGHT door `NEXT` continues to the existing guardian arena (`combat1-forest.png` …
`combat4-vault.png`, untouched). The geometry is **lead-owned** in `skirmish.json`; this
pass did not edit `skirmish.json`, `side.json`, `rooms.json`, JS, tests or docs.

## Deliverables

| File | Size | Bytes | Notes |
|---|---|---|---|
| `skirmish1-forest.png` | 320×180, opaque RGB | 40,458 | Glade Skirmish — dirt trail + leaf litter; mire hazard; pond + stump in the top border; both bottom lanes open |
| `skirmish2-desert.png` | 320×180, opaque RGB | 17,733 | Oasis Skirmish — wind-rippled sand + pebbles; quicksand hazard; oasis + stone steles; both lanes open |
| `skirmish3-ruins.png` | 320×180, opaque RGB | 17,320 | Ruins Skirmish — temple-courtyard flagstones + gold runes + cracks + sand drifts; thorns hazard; both lanes open |
| `skirmish4-vault.png` | 320×180, opaque RGB | 19,462 | Vault Antechamber — carved slab grid + paw medallion + iron grates; spikes hazard; torch-lit wall; **both** bottom gates open (`x82..114` + `x206..238`) |
| `skirmish1-forest-preview.png` … `skirmish4-vault-preview.png` | 1280×720 | 52,560 / 30,099 / 32,705 / 34,559 | Exact 4× nearest upscales of the final 320×180 PNGs (no smoothing) |
| `previews/skirmish-contact.png` | 1280×720 | 125,122 | 2×2 contact sheet (2× nearest tiles, labels say "two exits: left SIDE / right NEXT") |
| `_build/build_skirmish.py` | — | — | Deterministic Pillow/numpy generator for the four rooms, previews, contact sheet and `_build/out/skirmish-wired-debug.png` |
| `_build/validate_skirmish.py` | — | — | Validator against `skirmish.json` (two exits, both open) |
| `SKIRMISH_NOTES.md` | — | — | This file |

Final sha256 (stable across two consecutive builds of both builders, see **Determinism**):

```
612b068395ab8717a3686ca61014192357677d2847408af10a7c0753c901e1e7  skirmish1-forest.png
21b1b689747d32d69e9e020aabd7ad0dafb7a17fcc220b8250dd97f7022598f6  skirmish1-forest-preview.png
3f2ba5a1be8589a01fe16c98b2113f0011a95f5422071f75e5cd5e7951d7c35a  skirmish2-desert.png
82634a01741667de76180ae0aaa8619f48222425eebec37c5c149e53fa1d8cbe  skirmish2-desert-preview.png
9eedd5a4e9a1ff942caf9bd50c78dc49325b43065faefe5ea8984120a7f5ad3a  skirmish3-ruins.png
ec50256390ac6664cc64da864f5b56fd714633d48bd7448e51e849845b377490  skirmish3-ruins-preview.png
e08dbb1bbe3d0b220bd93878460509a40281040aa3b57bb0cfa82d92c980d555  skirmish4-vault.png
9223805a634ca1e4286fb011e528b56ce435636367183db74fb395685be411f6  skirmish4-vault-preview.png
ea93334121c91cd39a8e9c8f76ad7753273a52c84c9fa1e32047f2f0385e9816  previews/skirmish-contact.png
d03d87957eaeb8dce8cc98f462dec3c4ddc46ee2a6274e481f8efb6a1c8a868b  _build/out/skirmish-wired-debug.png
```

Debug art lives only in `_build/out/` (`skirmish-wired-debug.png` overlays the wired
`skirmish.json` layout: solids red, hazard orange, crate cyan, both doors green, players
green, enemies magenta). No temp files, no `__pycache__` (both scripts set
`sys.dont_write_bytecode = True`).

## Build / validate

From `blood-spike-next/`:

```bash
python3 web/assets/rooms/_build/build_skirmish.py      # writes the 4 PNGs, 4 previews, contact sheet, debug overlay
python3 web/assets/rooms/_build/validate_skirmish.py   # 651 checks, 0 errors, 0 warnings; exits non-zero otherwise
```

The scripts resolve all paths relative to `_build/`, so any cwd works; the validator was
run from `blood-spike-next/`. Builds are deterministic (fixed seeds, no clock/random state).

## v0.19 two-exit pass — what changed vs v0.18

The skirmish art is the v0.18 look with the old left-lane closures removed and the vault's
left gate reopened:

* **Forest:** removed the keyed gray boulder that closed the old left lane at (86,154);
  the bottom border is the approved continuous hedge band again. The left lane
  x84..112, y126..154 is clear grass (no trail/hazard/clutter); the right lane and trail
  are unchanged.
* **Desert:** removed the closing stele at (90,154); the bottom border is the approved
  continuous dune band again. The left lane is clear sand (the old band's rock remains as
  ordinary border art below the lane, as in the guardian arena).
* **Ruins:** removed the closing boulder at (96,158); the bottom border is the approved
  ruins band (with the old thorn-vine tile still replaced by a boulder at (264,156) so no
  second hazard visual exists). To keep both exit lanes pristine, the rune that sat inside
  the old left lane moved from (100,132) to (124,98) and the crack that sat in the right
  lane moved from (232,128) to (250,132).
* **Vault:** removed the brick patch that closed the old left gate, so **both** guardian
  gate mouths are open (`x82..114` and `x206..238`; 8 guardians-style solids). The carved
  slab seams moved from x=84/160/236 to **x=76/160/244** (5 columns: 64/84/84/64 wide) so
  neither the left lane x84..112 nor the right lane x208..236 contains a seam; the crate
  rect still only carries the x160..161 seam and the paw seal's top rows.
* **Detail placement:** flat scatter (leaves, ripples, pebbles, chips) now excludes BOTH
  door approaches/lanes in `detail_allowed()`; the old-left-lane exclusion is gone.
* **Contact sheet / debug labels** now say "two exits / two gates: left SIDE, right NEXT".
* Everything else (trail, pond/stump/mushrooms, oasis/markers/ripples, flagstones/runes/
  cracks/drifts/colonnade, vault medallion/grates/torches/trap/columns) is unchanged.
* **Validator** rewritten for two exits: both doors wired at x84 (SIDE→side) and x208
  (NEXT→next), both lanes/approaches checked clear, both lanes open to the border on maps
  1–3, both vault gates open with dark passages confined to them; the old "left lane shut"
  checks were removed. See **Validator**.

## Geometry (authoritative: `skirmish.json`; read by both builder and validator)

Shared by all four rooms:

* Canvas **320×180**, opaque.
* **Closed top border solid:** `[0, 0, 320, 38]` on every map (continuity/read checked).
* **12px side borders:** `[0, 38, 12, 116]` / `[308, 38, 12, 116]` on maps 1–3;
  `[0, 38, 12, 112]` / `[308, 38, 12, 112]` on map 4 (vault).
* **Clear arena:** x12..308, y38..154 on maps 1–3; x12..308, y38..150 on map 4.
  Maps 1–3 have **no interior solids**; map 4 keeps only the two corner columns.
* **Two bottom exits / doors (both open):**
  * LEFT: `{"x": 84, "y": 136, "w": 28, "h": 14, "side": "south", "label": "SIDE", "to": "side"}`;
  * RIGHT: `{"x": 208, "y": 136, "w": 28, "h": 14, "side": "south", "label": "NEXT", "to": "next"}`.
  The clear lanes are x84..112 and x208..236 from y126 to the border line (y154 on maps
  1–3; y150 at the vault gate mouths). The runtime door sprites (32×24 at (82,132) /
  (206,132)) sit on the border; no door leaves/openings are baked into maps 1–3.
* **Runtime crate cover:** `[160, 84, 16, 16, 3]` — clear, walkable-looking floor on every
  map; no crate is baked.
* **Player spawns:** `[140, 138], [180, 138], [122, 120], [198, 120]`.
* **Enemy spawns:** maps 1–3 `[64, 56], [128, 54], [192, 54], [256, 56]`; map 4
  `[160, 60], [64, 92], [256, 92]`.
* **Hazard patches** (one per map, exact visual bounds = wired rect):

| Map | Room | Hazard | Rect (x, y, w, h) | Type |
|---|---|---|---|---|
| 1 | Glade Skirmish | wet mud mire (slow) | `[36, 108, 44, 22]` | 1 |
| 2 | Oasis Skirmish | quicksand pool (slow) | `[244, 104, 48, 24]` | 1 |
| 3 | Ruins Skirmish | thorn patch (damage) | `[36, 108, 48, 20]` | 0 |
| 4 | Vault Antechamber | 2×2 floor-spike trap (damage) | `[246, 102, 32, 32]` | 0 |

Wired solids per map (checked exactly against the brief):

* **Maps 1–3 (4 solids):** `[0,0,320,38]`, `[0,38,12,116]`, `[308,38,12,116]`,
  `[0,154,320,26]`. The bottom border is **continuous**; both bottom lanes are open
  floor corridors, with the two exits as runtime doors over the continuous border.
* **Map 4 (8 solids, guardian style):** `[0,0,320,38]`, `[0,38,12,112]`,
  `[308,38,12,112]`, `[0,150,82,30]`, `[114,150,92,30]`, `[238,150,82,30]`,
  `[22,56,12,40]`, `[286,56,12,40]`. Bottom wall solids leave **both gate mouths open**:
  left `x82..114`, y150..180 and right `x206..238`, y150..180, behind the two lanes. The
  two corner columns are the only non-frame props: 2 × 480px² = 960px² blocked in the
  clear arena (≤ 1000).
* **Both approaches:** x84..112, y126..150 and x208..236, y126..150 are clear floor on
  every map; both door triggers y136..150 are clear floor; no hazard pixels are inside
  either approach/trigger.

## How the rooms differ from the guardian arenas

Same four biomes, same approved border strips and pixel style, but each skirmish chamber
is visibly its own room. The guardian arenas keep their plain open floor; the skirmish
rooms repaint the open floor (x12..308) with an approach motif and adapt the borders:

* **Guardian forest** = plain grass + bottom dirt clearing, two bottom exits.
  **Glade Skirmish** = a winding worn dirt trail from the upper-left clearing to the
  bottom-right exit, autumn leaf litter on grass/trail, a forest pond with reeds and lily
  pads in the closed top border, and a cut stump + mushrooms top-right. (The left lane is
  clear grass; the trail only approaches the right exit.)
* **Guardian desert** = flat yellow sand, no in-arena ripples, two bottom exits.
  **Oasis Skirmish** = wind-rippled sand (pale crests over soft tan troughs) plus pebbles
  and edge shading, a 4×2-tile oasis pool (reed + swirl) inset in the closed top border,
  and carved sandstone paw steles on the dune bank.
* **Guardian ruins** = plain dotted purple floor, two columns + cat plaque, two bottom exits.
  **Ruins Skirmish** = a temple courtyard: 5×3 beveled flagstone grid with subtle slab
  tints, gold inlaid runes (paw, sun, eye, spiral, diamond, chevrons), hairline cracks,
  sand drifts + stone chips in the corners; the top wall gains two more orange columns
  (a four-column colonnade), and the old room's thorn-vine tile in the bottom border is
  replaced by a boulder so **no second hazard visual** exists.
* **Guardian vault** = cracked small-tile floor, 4 columns, 2 open bottom gates.
  **Vault Antechamber** = carved 5×3 slab grid (seams x=76/160/244, y=75/113), a central
  inlaid paw medallion (center 160,120, r=22), two iron floor grates flanking the central
  aisle at the wall base (112,40) / (176,40), two wall torches with warm glow at x=100 and
  x=220 (keeping the four original banners), the two corner columns, and both bottom gates
  open (`x82..114` and `x206..238`).

The hazard art is the approved per-biome hazard art at the exact wired rect (mud
procedurally redrawn from the old dirt tile; quicksand / thorns / spikes harvested 1:1 from
`floor2/3/4`). No other hazard visual appears anywhere in the image (see Validation).

## Art sources and harvest coordinates

Raw packs were pruned; everything comes from the repo's own assets:

* `_build/out/floor1-forest.png` — grass 32×32 (181,63); dirt 32×32 (149,113); leaf/acorn
  litter palette; source for the mud dirt texture.
* `_build/out/floor2-desert.png` — pond tiles (36,24)/(52,24)/(84,24) top row,
  (36,72)/(52,72)/(84,72) bottom row; reed tile (52,40,68,56); swirl tile (68,56,84,72);
  quicksand (52,102,100,126); old dune palette/props (left in place on the top border).
* `_build/out/floor3-ruins.png` — purple floor 32×32 (142,98)/(144,73); extra orange
  column sprites (136,26,152,58) and (168,26,184,58); thorns (50,110,98,130); boulder
  tile (176,150,192,166) for the bottom-border thorn-tile replacement; cat/column
  palettes are only used by the validator.
* `_build/out/floor4-vault.png` — cracked floor 32×32 (144,60)/(112,92)/(160,96); corner
  column sprites (84,58,100,106) → (20,48) and (220,58,236,106) → (284,48); spikes
  (252,92,284,124).
* `combat1-forest.png` … `combat4-vault.png` — approved closed border strips reused:
  top border (0..38), side borders (12px), bottom border (y154..180; vault y150..180 with
  both gates). Map 4 starts from `combat4-vault.png` (both bottom gates already open) and
  only repaints the floor; maps 1–3 keep their continuous bottom border.
* `build_lib.py` — `W, H, upscale, save_rgb, tile_fill, rect_mask`; the other helpers
  (`paste`, `specks`, `key_sand`, `key_grass`, `contact_shadow`, `carve_grid`, `tint_slabs`,
  `polyline_mask`, etc.) are self-contained in `build_skirmish.py`.

Procedural/original touches in this pass: forest trail mask, leaf litter, pond, stump,
mushrooms; desert wind ripples, pebbles, dune re-creation under props, stone steles; ruins
flagstone grid, gold runes, cracks, sand drifts, stone chips; vault slab carving, paw
medallion, iron grates, wall torches + glow; contact shadows. No characters, enemies,
pickups, crates, door leaves, UI or text are baked; no sprites were taken from outside the
listed repo files.

## Validator (`_build/validate_skirmish.py`)

`python3 web/assets/rooms/_build/validate_skirmish.py` → **651 checks, 0 errors, 0 warnings**
(exit 0). It checks, against `skirmish.json`:

* **skirmish.json wiring:** parses; 4 floors with ids 1–4, `stage == "skirmish"`, expected
  names/biomes, `bg == "assets/rooms/skirmishN-*.png"` (file exists + preview exists);
  solids/hazards/covers/player spawns/enemy spawns exact; **exactly two doors** hit
  `{x:84,y:136,w:28,h:14,side:south,label:SIDE,to:side}` and
  `{x:208,y:136,w:28,h:14,side:south,label:NEXT,to:next}`; no extra doors.
* **geometry:** solids in bounds; closed top border; 12px sides; continuous bottom border
  (maps 1–3) / both gate mouths open + 3 bottom-wall pieces + 2 columns (vault); only the
  frames (+ vault columns) intrude on the clear arena; props block 960px² (vault) or 0px²
  (maps 1–3); hazard inside the playfield, at a far edge, clear of both exit lanes, crate
  and spawns; spawns / crate / both exits clear of solids and hazard.
* **deliverables:** 320×180 opaque PNGs; previews 1280×720 and exactly equal to
  `im.resize((1280,720), NEAREST)`; contact sheet 1280×720 whose four quadrants (below the
  18px label bars) equal the 2× nearest rooms in order, with readable label text; notes and
  builder present; notes list all four files + script names.
* **visual openness:** clear-arena floor-like ≥ 98.5% excluding the hazard rect (and the
  two column sprites on the vault) and every 16×16 floor cell ≥ 65% floor-like — no baked
  interior props/clutter. Measured: 99.99% / 99.94% / 99.87% / 100.00%; min cells
  98% / 91% / 72% / 100%.
* **closed top border:** top-centre strip (x146..174, y0..38) reads as border, not floor:
  forest grass/dirt palette 0.0% (band 0.03%); desert sand 4.5% (band 4.0%); ruins
  above-wall purple floor 0.0%, wall panel 100% slab/cat/column art, panel sand 3.6%, band
  70% wall; vault very-dark 0.0%, brick face 23.5% (band 22.3%).
* **both bottom exits open (v0.19):** for each exit (left x84..112, right x208..236), the
  door trigger (y136..150), approach (y126..150) and lane are ≥95% floor-like, have 0
  hazard pixels and ≤4 very-dark pixels (the art has 0 in all lanes), and are not blocked by
  solids. Maps 1–3: both lane tails (y150..154) are ≥90% floor-like and the continuous
  bottom border under both exits is border art (dark ≤35%). Vault: dark passage pixels are
  confined to the two gate mouths (x79..116 ∪ x203..240), both gate interiors (x84..112 and
  x208..236, y156..179) are ≥90% dark, and the brick wall between the gates (x120..200),
  left of the left gate (x4..76) and right of the right gate (x244..300) is ≥90% brick.
* **hazard:** signature present inside the exact wired rect (134 / 204 / 98 / 36 px; bbox
  contained in the rect, coverage ≥ 85%/80%, 85%/80%, 80%/55%, spikes count ≥ 24) and
  **0 signature pixels outside the rect in the whole image** (no second hazard visual);
  hazard type 1 for maps 1–2 and 0 for maps 3–4.
* **spawns / crate:** 13×13 windows around all player and enemy spawns ≥80% floor-like, no
  hazard pixels; crate rect 100% floor-like, no hazard, no bright object pixels, no
  very-dark pixels outside the expected vault seam cols x160..161 / seal top rows y98..99.
* **flood fill** at player radius 7 (2px grid, wired solids): all player spawns, enemy
  spawns, crate spot, BOTH exit lanes, the floor under the closed top border, arena centre
  and inner corners are reachable; both vault gate mouths (98,160) and (222,160) are
  reachable and open; the cells on the border line under both lanes are solid on maps 1–3;
  unreachable open floor = **0px²** on all four maps (walkable 28,764 / 28,764 / 28,764 /
  26,628px²).
* **side borders:** 2px strips x12..13 / x306..307 are ≥85% floor-like (measured
  100/99.6, 97.8/98.7, 98.7/94.3, 100/100%), confirming 12px borders.

`_build/out/skirmish-wired-debug.png` is a 2×2 overlay of the wired `skirmish.json` layout
on the final art (debug only).

## Determinism

Two consecutive builds of **both** `build_skirmish.py` and `build_side.py` were hashed;
all 20 outputs (8 backgrounds, 8 previews, 2 contact sheets, 2 debug overlays) were
byte-identical across the runs (`diff` empty). Saved as opaque RGB with `optimize=True`;
previews/contact use nearest resampling only. The sha256 list in **Deliverables** is from
the second run and is also the first run's list.

## Caveats / notes for the lead

* **Only the four skirmish backgrounds, previews, contact sheet, builder, validator and
  this file were updated** (plus `_build/out/skirmish-wired-debug.png` as debug art); the
  new side rooms are in `SIDE_ROOM_NOTES.md`. `skirmish.json`, `side.json`, `rooms.json`,
  JS/tests/docs and the live `blood-spike/` tree were not touched.
* **Maps 1–3 still have a continuous bottom border** (`[0,154,320,26]`) like the guardian
  arenas; both exits are the wired door triggers at x84..112 and x208..236 (y136..150)
  with runtime door sprites drawn over the border. The left lane is plain clear floor
  (forest grass / desert sand / ruins flagstones) with no path, hazard or clutter; the
  old v0.18 closure props were removed.
* **Vault both gates open:** the bottom wall has three solid pieces leaving `x82..114` and
  `x206..238` open; both are dark passages with brick wall between/outside. The carved
  slab seams sit at x=76/160/244 so neither exit lane contains a seam; the seam x160 still
  passes under the crate rect's left edge and under the paw medallion (covered by it).
* **HUD:** as in the guardian arenas, the top border is 38px but only its lower ~12px
  (y26..38) is visible under the HUD; the art is complete without the HUD too (previews show
  the full 320×180). The torches' flames reach y21..30 so their lower half, handle and
  bracket stay visible below the HUD; the pond/stele tops are likewise partly under the HUD
  in play but complete in the preview.
* **Vault column art:** the columns are the old room's 16×48 sprites at (20,48) /
  (284,48); their crop carries old floor pixels around the shaft, so slab seams stop at
  the column boxes. The wired solids remain `[22,56,12,40]` / `[286,56,12,40]` (capital
  overhang and 2px edges are walkable, exactly as wired).
* **Paw medallion vs crate:** the medallion's outer ring reaches y98..99, so its top rim
  sits under the bottom few rows of the runtime crate rect (160,84,16,16); it is flat
  inlay and the crate is drawn over it. The crate spot is otherwise plain floor (and the
  seam at x160..161 passes under its left edge). Validator allows only those structural
  dark pixels there.
* **Ruins bottom border:** the old room's bottom band included a bright-green thorn-vine
  tile at old x264..280 → combat3's own bottom border still shows those 42 bright-green
  pixels. In `skirmish3-ruins.png` that tile is replaced with a boulder tile at (264,156),
  so the thorn signature exists **only** inside the wired hazard rect `[36,108,48,20]`.
  The rune at (124,98) and crack at (250,132) were moved out of the exit lanes.
* **Desert top border:** the two paw steles sit on re-created dune background patches (same
  ridge formula as the arena strip) so old rocks/cacti do not peek through; the oasis is a
  64×32 4×2-tile pond assembled from the old room's pond tiles, keyed off sand, with the
  reed and swirl tiles inside the water, at (24,3) inside the closed top border.
* **No baked gameplay objects:** no crates, characters, enemies, pickups, door leaves, UI or
  text are drawn by the generator. The validator checks the observable consequences
  (spawn/crate/lane floor cleanliness, no dark objects, no extra hazard visuals).
* **No raw packs / no network:** only the repo's `_build/out/floorN-*.png`, the current
  `combatN-*.png` border strips and `build_lib.py` are read; raw source packs are not needed.
* **Z-order/overlays:** the runtime crate, both door sprites, characters and HUD are
  expected to be drawn over these backgrounds as before; the art leaves their rects clear.
