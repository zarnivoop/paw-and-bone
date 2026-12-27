# Open combat arenas + two bottom exits — v0.5 notes

Deliverables in this folder (same filenames as v0.4; old `floorN-*.png` files untouched):

| File | Size | Notes |
|---|---|---|
| `combat1-forest.png` | 320x180, opaque | Pixel Crawler forest arena — open grass, bottom dirt clearing, closed forest top border |
| `combat2-desert.png` | 320x180, opaque | 8-bit desert arena — open sand, quicksand pool at the right edge, closed dune top border |
| `combat3-ruins.png` | 320x180, opaque | 8-bit purple temple arena — open floor, thorn patch at the left edge, closed temple-wall top border |
| `combat4-vault.png` | 320x180, opaque | 0x72 vault arena — walls kept, open interior, closed top wall, 2 bottom gates |
| `combat1-forest-preview.png` … `combat4-vault-preview.png` | 1280x720 | Exact 4x nearest upscales |
| `previews/arenas-contact.png` | 1280x720 | 2x2 contact sheet of all four |
| `ARENA_NOTES.md` | — | This file |

Build scripts: `_build/build_arenas.py` (art + debug overlays), `_build/validate_arenas.py`
(checks below). Build: `python3 _build/build_arenas.py && python3 _build/validate_arenas.py`.
`rooms.json` is updated to the exact geometry below; the validator reads it and checks it.

**Revision history.** v0.4: open arenas with closed top borders and the wired layout.
**v0.5 (this pass): the playable floor is enlarged** from x28..292 / y48..152 (264x104) to
**x12..308 / y38..152 (296x114, +22.9%; vault 296x112, +23.1%)** — user feedback was that the
maps felt cramped and shots were hard to dodge. Borders are thinner: **38px top, 12px sides**,
bottom border stays y154..180 (vault wall y150..180). Forest/desert corner-prop solids are
**removed** (only the vault's two corner columns remain as props), and enemy spawns moved to
the top/side edges. `build_arenas.py`, `validate_arenas.py`, `rooms.json` and this file were
updated; JS/CSS/HTML and `fence.json` were not touched.

**v0.5 art revision (after lead review of the first 11:11 previews):** the top borders of
forest, desert and ruins were rebuilt so each reads as one continuous, intentional wall
(vault's brick top was already approved and is unchanged):
* **forest** — the old room's own tree line (T1..T5 canopies) now spans the full width with every
  dark/grass gap between the canopies patched with clean foliage chunks; the visible strip is one
  unbroken canopy with a natural leafy bottom edge (no seams, no dark-green strips).
* **ruins** — rebuilt as a clean closed temple wall: continuous dark dotted frame (y0..10) + clean
  sand strip (y10..22) + a continuous row of purple wall slabs (y22..38) + two **complete** orange
  temple columns (32px tall, capitals at y6, bases on the border line y38) + the complete cat
  plaque. No cut-off columns, no irregular sand gaps.
* **desert** — rebuilt as one coherent dark-dune bank (organic wavy lower edge) with a varied
  boulder/cactus base and corner palms; the repeated shade-tree / snake-plant sprite is gone
  (prop sprites are keyed off their old sand background so they sit cleanly on the dune).
Same solids / wiring / hazard rects below; only the top-border art changed.

---

## 1. What changed vs v0.4

* **Bigger open floor.** Walkable arena **x12..308, y38..152** = 296x114 on forest/desert/ruins
  (vault 296x112, y38..150, plus the two bottom gate mouths). That is +6,288 px² (+22.9%) of
  floor vs v0.4's 264x104 (vault +23.1%). The clear arena is **100% floor** on forest/desert/ruins
  and **99.9%** on vault; the only things inside it are the one hazard patch and (vault only) the
  two corner columns. Validator: no solid except those props intrudes into the clear zone.
* **Thin, intentional borders.**
  * **Top border: 38px** (`[0,0,320,38]`), continuous and closed on every map — no top opening,
    no trail/gap/gateway/north gate. The HUD covers world y0..~26, so the visible strip is the
    **lower ~12px (y26..38)**, and the art makes that lower edge carry the read:
    * forest — the old tree line (T1 big green, T2 yellow, T3 gold, T4 green, T5 big green)
      spans the full width; the dark/grass gaps between canopies are patched with clean foliage
      chunks from the old bottom hedge, so the belt is one continuous canopy with a natural leafy
      lower edge on y38 (no seams, no dark strips);
    * desert — one continuous dark-dune bank with an organic wavy lower edge (y33..38), a varied
      boulder/cactus base (2 boulder shapes + tall and small cacti, uneven spacing, two heights),
      dune-grass specks and the two corner palms; no repeated plant sprite;
    * ruins — continuous dark dotted frame (y0..10) + clean sand strip (y10..22) + a continuous
      row of purple wall slabs (y22..38) + two complete orange temple columns (y6..38) + the cat
      plaque (y22..38); no gateway, no cut pieces;
    * vault — continuous brick wall (banners kept), no north gate/gap.
  * **Side borders: 12px** (`[0,38,12,116]` / `[308,38,12,116]`; vault 112 tall). Forest: lush
    foliage column (the old room's right-edge foliage column; mirrored on the left). Desert: dark
    dune edge + specks + tall cacti cropped to 12px. Ruins: 4px dark temple frame + 8px sand strip.
    Vault: brick wall column with a drawn inner bevel/outline. All decor stays inside the 12px.
  * **Bottom border: y154..180** (`[0,154,320,26]`) as before; **vault bottom wall y150..180**
    with the two 32px gate mouths `[82,150,32,30]` / `[206,150,32,30]` behind the exits.
  * A 1-2px **contact shadow** just inside the floor edge (top, sides, above the bottom border)
    seats the borders in front of the floor; it still reads as floor (validator floor check).
* **Only the vault keeps props.** Forest/desert/ruins have **exactly 4 solids** (frames only);
  their corner trees/palms/columns now live entirely inside the top 38px border (cropped flush
  at y38), so the old corner-prop solids are gone. Vault keeps its two corner columns
  `[22,56,12,40]` / `[286,56,12,40]` as the only non-frame prop solids.
* **Two bottom exits, unchanged and clean.** Left **x84..112**, right **x208..236**, trigger rects
  **y136..150** (wired `doors`: `{x:84,y:136,w:28,h:14,side:'south',label:'SHOP',to:'shop'}` and
  `{x:208,y:136,w:28,h:14,side:'south',label:'NEXT',to:'next'}`). Lanes are clean floor from
  y136 to the border line y154; `render.js` draws the 32x24 door sheet at (82,132)/(206,132) so it
  sits on floor with its bottom edge on the border / vault gate mouth. No hazard or prop is inside
  or next to the lanes. There are exactly two exits. The wired `label` values are internal
  metadata only since v0.6.4; `render.js` draws icon signs on the arches instead of label text —
  striped awning + paw-coin for the left shop door, mint arrow for the right onward door, and a
  gold check-seal for the vault's finish door (`doorSignKind()` derives the finish from floor 4).
* **Spawns (wired).** Player `[140,138],[180,138],[122,120],[198,120]` (unchanged). Enemy
  **`[[64,56],[128,54],[192,54],[256,56],[64,92],[256,92]]`** — spread along the top and side
  edges, no centre spawn, all on open floor at least ~16px below the top border and ≥50px inside
  the side borders. Crate covers `[96,64,16,16]` / `[208,64,16,16]` and pickups `[104,112]` /
  `[216,112]` are unchanged and on open floor.
* **Hazards unchanged** (exact rects below): forest mud (slow), desert quicksand (slow), ruins
  thorns (damage), vault floor spikes (damage). Each stays baked at its far edge.
* **Biome identity kept:** forest = Pixel Crawler grass/hedge/forest edge; desert = 8-bit sand,
  shade trees, palms, cacti, boulders; ruins = 8-bit purple temple floor, frame/sand/slab/column
  top wall, thorns; vault = 0x72 brick walls, cracked stone floor, banners, corner columns, two
  bottom gate mouths.

---

## 2. Wired geometry (rooms.json = these exact values; validator asserts the match)

Shared:
* **Top border solid:** `[0, 0, 320, 38]` on all four maps (closed; no top opening/gate).
* **Side border solids:** `[0, 38, 12, 116]`, `[308, 38, 12, 116]` on floors 1–3;
  `[0, 38, 12, 112]`, `[308, 38, 12, 112]` on floor 4 (vault).
* **Bottom border:** `[0, 154, 320, 26]` on floors 1–3; vault wall
  `[0, 150, 82, 30]`, `[114, 150, 92, 30]`, `[238, 150, 82, 30]` (gate mouths x82..114 / x206..238).
* **Exit triggers (doors, not solids):** `[84,136,28,14]` left/shop and `[208,136,28,14]` right/onward
  (trigger y136..150; drawn as icon signs since v0.6.4, labels are metadata only). Art keeps the lanes clear to y154.
* **Crate cover spots (runtime 16x16):** `[96, 64, 16, 16, 3]` and `[208, 64, 16, 16, 3]`.
* **Pickup spawns (runtime):** `[104, 112]` and `[216, 112]`.
* **Player spawns:** `[140,138],[180,138],[122,120],[198,120]`.
* **Enemy spawns:** `[64,56],[128,54],[192,54],[256,56],[64,92],[256,92]`.
* **Hazard rects (exact visual bounds, baked):**
  * `combat1-forest` — mud mire, `[36, 108, 44, 22]`, **type 1 (slow)**.
  * `combat2-desert` — quicksand pool, `[244, 104, 48, 24]`, **type 1 (slow)**.
  * `combat3-ruins` — thorn patch, `[36, 108, 48, 20]`, **type 0 (damage)**.
  * `combat4-vault` — 2x2 floor-spike trap, `[246, 102, 32, 32]`, **type 0 (damage)**.
  (Exact bounds of the reused hazard art, as in v0.4. All are 8–14px clear of the exit rects and
  clear of the crate spots, player spawns and nearest enemy spawns.)
* **Clear arena:** x12..308, y38..152 (vault y38..150) = 296x114 (vault 296x112). Only the hazard
  and the vault columns sit inside it.

### combat1-forest — solids (4)
| Rect | What |
|---|---|
| `[0, 0, 320, 38]` | Closed top forest border (canopy y0..38 + hedge belt + T2/T4 corner-tree canopies; no opening) |
| `[0, 38, 12, 116]` | 12px left forest edge (foliage column) |
| `[308, 38, 12, 116]` | 12px right forest edge (foliage column) |
| `[0, 154, 320, 26]` | Bottom hedge border (behind the exits) |

No prop solids. Clear arena 100.0% floor. Hazard: mud `[36,108,44,22]` type 1. Visuals: grass
floor + bottom dirt clearing linking the exits; closed canopy/hedge top border; foliage side
columns; bottom hedge.

### combat2-desert — solids (4)
| Rect | What |
|---|---|
| `[0, 0, 320, 38]` | Closed top dune wall (dark dune + 6 shade trees + centre dune/boulders + 2 corner palms; no opening) |
| `[0, 38, 12, 116]` | 12px dark dune edge + specks + tall cacti |
| `[308, 38, 12, 116]` | 12px dark dune edge + specks + tall cacti |
| `[0, 154, 320, 26]` | Bottom dune/boulder border (behind the exits) |

No prop solids. Clear arena 100.0% floor. Hazard: quicksand `[244,104,48,24]` type 1 (far right
edge, 8px clear of the right exit). Visuals: open yellow sand with subtle edge shading (≤6%),
trees/boulders/palms along the top border, cactus side borders, bottom border behind the exits.
No in-arena ripples or decor.

### combat3-ruins — solids (4)
| Rect | What |
|---|---|
| `[0, 0, 320, 38]` | Closed top temple wall (frame y0..10, sand strip y10..22, purple slabs + 2 orange columns + cat statue/glyph, all ending on y38; no gateway) |
| `[0, 38, 12, 116]` | 12px left edge: 4px dark temple frame + 8px sand strip |
| `[308, 38, 12, 116]` | 12px right edge: 8px sand strip + 4px dark temple frame |
| `[0, 154, 320, 26]` | Bottom ruins border (green bricks, boulders, sand; behind the exits) |

No prop solids (the orange columns are inside the top border and end on y38). Clear arena 100.0%
floor. Hazard: thorns `[36,108,48,20]` type 0 (far left edge, 8px clear of the left exit lane).
Visuals: open purple temple floor, thin frame/sand side borders, temple-wall top border, green
brick bottom border.

### combat4-vault — solids (8)
| Rect | What |
|---|---|
| `[0, 0, 320, 38]` | Closed top brick wall (continuous; banners at x44/x60/x244/x260; no north gate) |
| `[0, 38, 12, 112]` | 12px left wall (with inner bevel/outline) |
| `[308, 38, 12, 112]` | 12px right wall (with inner bevel/outline) |
| `[0, 150, 82, 30]` | Bottom wall, left of the left gate |
| `[114, 150, 92, 30]` | Bottom wall between the two gates |
| `[238, 150, 82, 30]` | Bottom wall, right of the right gate |
| `[22, 56, 12, 40]` | **Prop 1:** top-left corner column (art x20..36, y48..96) |
| `[286, 56, 12, 40]` | **Prop 2:** top-right corner column (art x284..300, y48..96) |

**Bottom gate mouths:** `[82,150,32,30]` and `[206,150,32,30]` (dark passage + stone step + jambs)
centred under the exit rects; the bottom wall is not solid across them, so the exit lanes stay
open down to y154. Walkable floor x12..308, y38..150 (+ the two gate mouths); the 2 column props
block 960px² of the clear arena (480px² each, ≤ 500px² per prop). Hazard: floor spikes
`[246,102,32,32]` type 0 (far right edge, 10px clear of the right exit). Visuals: continuous brick
walls top/sides/bottom, cracked stone floor, banners, 2 corner columns, 2 bottom gate openings.

---

## 3. Border art & sources (all harvested from the project's own rooms)

Raw packs were pruned; everything is harvested from `_build/out/floor1..4-*.png`:
* **Forest**: grass 32x32 (181,63); dirt 32x32 (149,113) + procedural ragged clearing at the
  bottom; top border = old canopy band (0..146 and 174..320, y0..38) + 26x18 hedge chunks from the
  old bottom hedge (old y155..173, pure foliage rows) tiled across x132..214 at y0/12/20 and across
  the top border = the old room's tree line (old 0..320, y0..38: T1..T5 canopies + frame) with the
  measured dark/grass gaps patched by clean 26x18 foliage chunks from the old bottom hedge
  (old y155..173, stone/dirt/sand-free windows) at x0/12, 44/52, 98/104, 164/176, 242/248, 282/294
  (y20..38), so the full width reads as one continuous canopy; side borders = the old right-edge
  foliage column (308..320, y38..154), mirrored on the left; bottom border = old bottom band
  (0..320, y150..176) at y154. Mud hazard is redrawn procedurally (darkened harvested dirt +
  rim/ripples/bubbles) at its rect.
* **Desert**: flat 8-bit sand + specks + subtle edge shading; top border = a procedural dark-dune
  bank (full width, wavy lower edge y33..38, DUNE_D + specks + darker rim + dune-grass specks)
  with sand-dune apron, a base row of 16 keyed sprites (boulder crops old (126,52)/(198,72), tall
  cactus old (30,130), small cacti old (248,110); their old sand background is keyed transparent)
  at uneven spacing and two heights (y20..36 / y22..38), plus the two corner palms (old
  (14,120)/(294,58), keyed) at (0,6)/(304,6); side borders = dark dune fill + specks + tall-cactus
  12x16 crops from old (32,130,44,146); quicksand pool crop 48x24 from old (52,102); bottom
  border = old band (0..320, y150..176) at y154.
* **Ruins**: purple floor 32x32 crops from old (142,98)/(144,73); top border = old dotted frame
  (old 0..320, y0..10) + a clean sand strip (y10..22, SAND8 + specks + shadow under the frame) +
  a continuous row of purple wall slabs: the 48x16 old wall slab (old 28..76, y26..42) tiled at
  48px pitch across x0..320 (last slab clipped) on a dark-purple mortar base, y22..38 + two
  **complete** orange temple columns (old 136..152 / 168..184, y26..58 — full 32px sprites) at
  (136,6)/(168,6) with bases on y38 + the complete cat plaque (old 116..130, y28..44) at
  (116,22); side borders = 4px dark frame from old (0..4 / 316..320, y38..154) + procedural 8px
  sand strips with specks; thorn hazard crop 48x20 from old (50,110); bottom border = old bottom
  band (0..320, y150..180) at y154.
* **Vault**: cracked floor 32x32 crops from old (144,60)/(112,92)/(160,96); top wall = old wall
  rows 10..48 (0..140, a plain 40px brick chunk 100..140 placed at x140 closing x140..180, and
  180..320) — continuous, banners kept, no north gate; side walls = old wall columns (0..12 /
  308..320, y38..150) with a 1px bevel highlight + 1px inner outline drawn at x10..11 / x308..309;
  bottom wall = old band (0..320, y150..180) + original two gate mouths (jambs, step lip, dark
  passage, warm mouth); corner columns from old (84..100 / 220..236, y58..106) at (20,48)/(284,48);
  floor-spike trap 32x32 from old (252,92).
* **Original touches**: the mud mire, contact shadows, ruins side sand strips, vault wall inner
  bevels and the two bottom gate mouths. No characters, enemies, pickups, crates or door leaves
  are baked; no UI/text.

---

## 4. Compromises / notes

* **Top border is 38px, mostly under the HUD.** The HUD covers world y0..~26, so the top border
  reads as the ~12px strip y26..38. The art is built so that strip carries the read (canopy/hedge
  bottoms, tree bases + boulders + dune, wall slabs + orange columns + sand strip, bricks +
  banner bottoms). The upper part (y0..26) is filled with the same art so the border is continuous
  when the HUD is hidden.
* **Corner decor moved into the borders.** Forest trees, desert palms/boulders/cacti and the ruins
  columns/plaque all live entirely inside the top 38px; forest/desert/ruins therefore need **no prop
  solids** (their v0.4 prop solids are removed). Desert side cacti and ruins/forest side foliage are
  clipped to the 12px side strips, so nothing protrudes into the walkable floor. (Desert boulder,
  cactus and palm sprites are keyed off their old sand background so they composite cleanly on the
  dune bank.)
* **Vault columns** are the only props: art x20..36 / x284..300, y48..96; wired solids
  `[22,56,12,40]` / `[286,56,12,40]` (the capital overhang and 2px edges are walkable, exactly as
  wired in v0.4). The 4px gap between column and 12px side wall is open floor.
* **Hazard rects** are still the exact bounds of the reused hazard art (unchanged from v0.4 and
  from the brief's "around" values): forest `[36,108,44,22]`, desert `[244,104,48,24]`, ruins
  `[36,108,48,20]`, vault `[246,102,32,32]`. They stay ≥8px clear of exits and clear of
  spawns/covers/pickups.
* **Vault bottom wall** stays at y150..180 split around the two gate mouths; the 32x24 door art
  covers the gate tops; the dark passages show below y156. The vault's walkable interior is
  x12..308, y38..150 (+ gate mouths).
* **Ruins side borders** are a 4px dark frame + 8px sand strip (the old room's side sand patch was
  28px wide with pillars/shrine; at 12px there is no room for those props, so they are not in the
  arena — no props beyond the frames).
* **Old rooms untouched:** `floor1-forest.png` … `floor4-vault.png` are present and unchanged.
  `rooms.json` is updated to the exact v0.5 geometry above; JS/CSS/HTML and `fence.json` were not
  touched by this pass.
* **HUD:** top 24px hides the upper top border; bottom 20px hides the lower bottom border and the
  vault gate mouths below y160.
* **Debug overlays** (written by `build_arenas.py`): `_build/out/arenas-wired-debug.png` overlays the
  wired `rooms.json` layout (solids red, hazard orange, covers cyan, doors green, players green,
  enemies magenta, pickups yellow) on all four maps; `_build/out/arena-top-combat*.png` are 6x
  close-ups of the top border.

---

## 5. Validation

`python3 _build/validate_arenas.py` → **721 checks, 0 errors, 0 warnings** (against the wired
`rooms.json`). It checks:

* deliverable files/sizes, exact 4x previews, opaque 320x180, contact sheet, `ARENA_NOTES.md`, and
  that the old `floorN` PNGs still exist;
* **enlarged bounds**: clear arena x12..308, y38..152 (vault y38..150); only the vault's 2 props
  inside it (≤ 500px² each, ≤ 1000px² total; forest/desert/ruins have none); no non-prop solid
  intrudes; 2px strips at the arena edges x12..13 and x306..307 are ≥85% floor (confirming the
  side borders are really 12px, not the old 28px);
* **closed top border**: `[0,0,320,38]` in solids, clear of exits/crate spots; top-centre
  **x146..174, y0..38** reads as border, not floor — forest grass/dirt palette 0.0% (band 0.0%),
  desert sand palette 4.5% (band 3.2%), ruins centre panel 83.0% temple-wall slab with 3.6% sand,
  floor colour above the slab 0.0% (band sand 25.5%), vault 0.0% very-dark passage with 23.5%
  brick face (band 22.9%);
* per arena: solids in bounds, exits/spawns/crate spots free of solids, hazard inside the playfield
  at the far edge and clear of exits, hazard palette/bbox exactly matching its rect, clear arena
  ≥ 98.5% floor (**100.0% / 100.0% / 100.0% / 99.9%**), player/enemy spawns, crate spots and exit
  rects/lanes on floor, no hazard pixels in exit rects;
* **wired `rooms.json` integration**: bg/preview paths, solids identical to the tables above
  (floors 1–3: 4 solids; vault: 8 incl. the 2 columns), hazards, covers, enemy and player spawns,
  exactly two south doors at x84/x208 y136 fitting the exit lanes (left shop / right onward; SHOP/NEXT are metadata labels), pickup spawns on
  floor outside solids and outside the hazard;
* a 2px-grid flood fill at player radius 7 using the wired solids: all player spawns, enemy
  spawns, crate spots, both exits, the floor just under the closed top border at (160,46), arena
  centre, all four inner corners (44/276, 60/140) and hazard-adjacent floor are reachable;
  **unreachable open floor 0px²** (≤ 500). Walkable: forest/desert/ruins 28,764 px², vault
  26,628 px².

Run it after any tweak to the art or to the wired combat floors.

---

**v0.18.0 note:** these four `combatN-*.png` backgrounds are now the **guardian rooms** (room 2/2 of each map). The new **skirmish rooms** (room 1/2) live in `skirmish1-forest.png` … `skirmish4-vault.png`, wired by `skirmish.json`; see `SKIRMISH_NOTES.md`, `_build/build_skirmish.py` and `_build/validate_skirmish.py`. The guardian-room art, solids, hazards and two-exit layout are unchanged.

**v0.19.0 note:** the guardian-room art, solids, hazards and two-exit layout are unchanged. The four skirmish rooms reopened their left lane for the optional side branch (`skirmish.json` now has two doors: left SIDE / right NEXT), and four new optional side/treasure rooms live in `side.json`; see `SKIRMISH_NOTES.md` and `SIDE_ROOM_NOTES.md`.
