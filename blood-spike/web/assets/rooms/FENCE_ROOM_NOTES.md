# The Fence's camp + guild door — integration notes (Paw & Bone v0.3)

Deliverables in this folder (nothing here touches `rooms.json`, JS or CSS):

| File | Size | Purpose |
|---|---|---|
| `fence-camp.png` | 320x180 native, opaque full bleed | The Fence's own safe shop/camp map (warm dusk forest-edge guild camp) |
| `fence-camp-preview.png` | 1280x720 | Exact 4x nearest upscale of `fence-camp.png` |
| `door.png` | 64x24 RGBA, transparent | Two 32x24 frames side by side: frame 0 = closed (x0..31), frame 1 = open (x32..63) |
| `FENCE_ROOM_NOTES.md` | — | This file |

`fence.json` (written by the lead in parallel) is the wired source of truth for
the camp's collision; the art was aligned to it (gate posts 134..146 / 174..186,
The Fence at 96,66, approach 100,108). See §3 for four small fixes/suggestions
for `fence.json`.

Build scripts live in `_build/`: `build_camp.py` (camp), `build_door.py` (door),
`validate_camp.py` (checks below; validates against the wired `fence.json`).
Debug/reference composites are in `_build/out/`:
`fence-camp-debug.png` (suggested solids), `fence-camp-door-closed-preview.png`,
`fence-camp-door-open-preview.png`, `door-preview-*.png`, `camp-zoom-*.png`,
`door-forest-closed-test.png` / `door-forest-open-test.png` (door over a combat hedge).

Rebuild: `python3 _build/build_door.py && python3 _build/build_camp.py && python3 _build/validate_camp.py`

---

## 1. What is in the camp

A safe evening clearing at the forest edge, deliberately distinct from the bright
daytime forest combat room:

* **Relic-broker cart/stall** left-of-centre (counter x60..138, y76..100; awning
  x56..144, y50..76; stall body incl. awning/posts x54..146, y49..100):
  teal + cream striped awning with scalloped valance and gold braid, a hanging
  guild sign (gold paw + cream bone on a teal board, no text), a teal/gold paw
  emblem on the cart front, iron-banded posts, corner lanterns, two stacked
  in-game crates (`assets/enemies/crate.png`) and wares on the counter (teal
  bottle, scroll, coins, a little gold cat idol, a velvet tray with a glowing
  teal gem, an hourglass, a red bottle). The Fence's spot at **(96,66)** (16x16
  sprite -> x88..104, y58..74) is left clear: the left wares end at x87 and the
  right wares start at x107. The cart front / paw emblem sits below him at
  y84..100 and the counter solid [58,76,82,24] is the renderer's foreground
  redraw rect.
* **Warm lighting**, baked in: dusk grade over the whole camp plus additive warm
  pools at the stall, the four cart/gate lanterns, the two entrance lanterns, the
  campfire and the string bulbs; fireflies in the dark edges. No runtime lighting
  is required (an extra warm overlay is optional).
* **Campfire + log seat** in the right glade (fire centre ~238,127; log at
  x206..225, y130..138) with stones, crossed logs, embers, flame and sparks.
* **String lights** from the right gate post across the right glade to the big
  tree; **lantern posts** flank the bottom entrance and the north gate.
* **North gate** at the top centre: chunky wooden posts **x134..146** and
  **x174..186** (y0..48) with iron bands, lanterns and teal/gold ribbons, a lintel
  with a guild crest (mostly under the 24px HUD), stone plinths, a threshold and
  a framed dark passage **x146..174, y0..47**. `door.png` (32x24) is drawn at
  **(144,23)** and overlays the passage plus the inner 2px of each post (the
  `render.js` `drawDoor()` placement for the 28x18 door rect).
* **South entrance**: open path gap **x146..174** through the bottom hedge at
  y154..180 (lantern posts at x136..143 / x176..183, y148..168).
* **Open dirt clearing/path**: clearing ~x58..242, y76..152, fire bay to x266,
  central path x146..174 from the bottom gap up to the gate threshold, cart ruts,
  pebbles and grass-tuft edges.
* **Forest edge**: left/right strips, top canopy and bottom hedge harvested from
  the project's own `floor1-forest.png` (Pixel Crawler Free Exterior) and
  dusk-graded with the rest, so the camp shares the forest's art language.

No characters, no Fence, no door leaf, no hazards, no pickups, no UI and no text
are baked into `fence-camp.png`.

---

## 2. Coordinates

| Thing | Native coords | Notes |
|---|---|---|
| The Fence NPC | **(96, 66)** | `fence.json` fence.x/y; 16x16 sprite covers x88..104, y58..74; empty in the backdrop, behind the counter |
| Fence approach / interaction | **(100, 108)**, radius **46** | `fence.json` approach + interactRadius; 42.2px from The Fence; customer side of the counter is y107..118, x~66..134 |
| Cart counter / foreground | x58..140, y76..100 | `fence.json` foreground + solid `[58,76,82,24]` |
| Stall body (drawn) | x54..146, y49..100 | awning + posts + counter + wares; counter x60..138, y76..100 |
| Awning / sign | awning x56..144, y50..76; sign x81..118, y35..51 | overhead canopy; sign hangs above the ridge |
| Crates (scenery, not covers) | (36,82) and (46,96), 16x24 each | in-game crate art; static stall dressing |
| North door rect | x146..174, y26..44 | `fence.json` door (28x18), side north |
| Door overlay draw position | **(144, 23)**, 32x24 | what `render.js` computes: dw=32, dh=24, dx=144, dy=23; frame 0 closed / 1 open |
| North gate posts | x134..146 and x174..186, y0..48 | drawn posts; `fence.json` solids `[134,26,12,22]` / `[174,26,12,22]` |
| North exit approach | x146..174, y44..154 | dirt path, clear of solids |
| Top gap in border | x146..174, y0..26 | dark passage above the door; clear (no solid) so an exit trigger there also works |
| South entrance gap | **x146..174, y154..180** | open dirt path through the hedge; no door leaf |
| Player spawns | fence.json: (134,126), (186,126), (118,114), (196,114) | all on the lit clearing, clear of solids at r=7 (the brief's ~140,132/180,132/122,120/198,120 are also on open dirt) |

The 32x24 door is 2px wider than the 28x18 door rect, so at (144,23) it overlaps
the inner 2px of each gate post solid (84px² total, by design) and covers the
passage; the walkable gap x146..174 stays exactly as in `fence.json` and the
brief. Tested composites: `_build/out/fence-camp-door-closed-preview.png` and
`...-open-preview.png`.

---

## 3. Collision (`fence.json` is wired; art alignment notes)

The camp has **no hazards, no covers, no enemy spawns**. The current `fence.json`
contains (15 solids): left/right forest edges `[0,0,56,180]` / `[266,0,54,180]`,
top-left forest+sign `[56,0,78,60]`, top-right canopy `[186,0,134,34]`, big tree
base `[222,36,22,26]`, bottom hedges `[0,152,146,28]` / `[174,152,320,28]`,
counter `[58,76,82,24]`, stall-back `[58,60,82,16]`, crate A `[36,82,16,24]`,
crate B `[46,96,16,24]`, gate posts `[134,26,12,22]` / `[174,26,12,22]`,
campfire `[226,114,26,24]`, log `[206,130,20,9]`.

**Four small fixes/suggestions for `fence.json`** (reported by `validate_camp.py`):

1. **Typo:** `[174, 152, 320, 28]` extends past the canvas (x=174+320=494) and
   should be **`[174, 152, 146, 28]`** (right bottom hedge x174..320). The
   validator clips it for flood-fill purposes and warns.
2. **Awning right end / top of right post** at x134..146, y48..60 is drawn but
   not covered: suggest adding **`[134, 48, 12, 12]`** (the top-left solid ends at
   x134/y60 and the gate-post solid ends at y48).
3. **Right awning post + overhang** at x140..146, y60..100 is drawn but not
   covered (counter/stall-back solids end at x140): suggest adding
   **`[140, 60, 6, 40]`**.
4. **Cart wheel bottom-right** (x127..146, y100..109) pokes below the counter
   solid: suggest adding **`[127, 100, 19, 10]`** (or skip; it is only 9px tall
   and in the approaching-player zone).

Not in `fence.json` but mostly harmless / optional: bottom lantern-post solids
`[136,148,8,16]` / `[176,148,8,16]` (they sit under the bottom HUD / inside the
hedge rects); the left awning edge x56..58, y60..100 (the left forest solid ends
at x56; 2px of post edge is uncovered).

**Verified with the wired `fence.json`:** all 4 player spawns are clear of every
solid at radius 7 and on the lit clearing; the full path x146..174 (y0..154), the
door rect, the door sprite rect and the south gap are not blocked; The Fence
approach (100,108) is clear and 42.2px from The Fence (inside interactRadius 46);
a 2px-grid flood fill at player radius 7 from a spawn reaches all 4 spawns, the
Fence approach, the north door centre (160,35), the top gap (160,12), path mid
(160,100), clearing left/right, the south entrance (160,166) and the right glade
(250,80 / 210,110) — 12800px² walkable, 0px² unreachable.

Suggested interaction: trigger when a player is within 46px of The Fence (96,66)
(the demo already walks to the approach point 100,108), then open the Fence UI as
before. The Fence sprite (x88..104, y58..74) is clear of the goods; the cart
front (y76..100) is redrawn over actors by the foreground rect; The Fence is not
covered by it.

Entrance/exit triggers (both clear of solids): south gap x146..174, y154..180;
north door zone x146..174, y26..44 (or the top gap x146..174, y0..26).

`_build/out/fence-camp-debug.png` overlays the authored suggested solids, the door
rects, spawns, The Fence and the interaction point; `validate_camp.py` uses the
real `fence.json` when present and falls back to the authored suggestions.

---

## 4. `door.png` usage

* Sheet 64x24 RGBA, transparent background (slightly rounded top corners).
  **Frame 0 = closed**: chunky wooden double door with vertical planks, iron bands
  and rivets, iron corner brackets, gold ring pulls, stone jambs, wooden lintel
  with a teal/gold diamond, stone threshold and a big **teal roundel with a gold
  paw print** (16px across) at the centre.
* **Frame 1 = open**: same frame/posts, doors swung back as thin wooden leaves at
  the sides, dark passage with a warm amber floor glow, floating warm motes and a
  small teal/gold paw seal above the opening; warm light spills onto the threshold.
* No text. Readable at 4x (128x96 px on screen).
* **Fence camp north exit**: `render.js` draws it at **(144, 23)** (32x24). Frame 1
  when the exit is open (the camp is safe — use open when the player may leave, or
  closed while the Fence/shop UI is active).
* **Combat exits**: self-contained 32x24 block; draw centred at x=160. Suggested
  `(144, 136)`–`(144, 140)` keeps the whole 24px above the bottom HUD (y160);
  frame 0 until the room is cleared and the exit opens, then frame 1. It reads
  cleanly over the forest hedge (`_build/out/door-forest-closed-test.png`) and the
  vault floor.
* The camp already has a dark doorway behind the door so frame 1's passage joins
  the gate's dark opening.

---

## 5. Source assets

* **Pixel Crawler Free Exterior 0.1** (via the project's own `floor1-forest.png`):
  forest edge crops — left strip (0..60), right strip (264..320), top-left
  (60..134, 0..58), top-right (184..264, 0..64), canopy (134..184, 0..26),
  bottom hedge (60..146 and 174..264, 148..180); clean grass tile (179,63, 32x32);
  clean dirt tile (135,108, 24x24); flower/tuft patches (126,60), (196,68),
  (108,88), (116,74), (204,102). All dusk-graded and lit afterwards.
* **In-game crate art**: `web/assets/enemies/crate.png` (16x24) for the two crates
  beside the cart (static scenery; they are not game covers).
* **Original pixel art** (made for this task, no external source): cart/counter,
  teal+cream awning and valance, hanging guild sign (paw + bone), wares, lanterns,
  paw emblems, gate posts/lintel/crest/threshold, bottom lantern posts, string
  lights, campfire and log, pebbles/ruts/flowers on the ground, dusk grade and
  light pools, fireflies. `door.png` is 100% original pixel art.
* No Ninja Adventure, 8-bit Adventure Pack or 0x72 art is used in the camp or door
  (the camp's forest edge is Pixel Crawler, matching the combat forest room).

Licences: Pixel Crawler Free = free commercial (custom terms, no resale; no
attribution required); the in-game crate art is 0x72 DungeonTileset II (CC0).
Original work is ours.

---

## 6. Compromises & notes

* **Door width vs door rect**: `door.png` frames are 32x24 as specified, while
  the door rect is 28x18 (x146..174, y26..44). The gate posts sit at
  x134..146 / x174..186 so the 32x24 door at (144,23) overlays the passage and the
  inner 2px of each post; the walkable gap stays x146..174 and the approach path
  stays x146..174. This matches `fence.json` and `render.js`'s computed draw
  position (144,23).
* **Gate posts** extend to y0..48, but the top 24px is under the HUD; the visible
  gate starts at the lanterns (y24) and the door overlay (y23..47). The lintel
  crest is mostly HUD-hidden in play (visible in the preview).
* **Big tree right of the gate** (harvested from the forest) stands at
  x~222..244, y~38..62 inside the nominal x146..300, y40..150 corridor zone; the
  actual path x146..174 is clear and the right glade is walkable around it. It is
  covered by `fence.json` `[222,36,22,26]`.
* **Forest edge is harvested from the daytime forest room** and dusk-graded, so
  the trees are the same assets as floor 1, just darker/warmer under the lantern
  light. Seams at the crop edges were placed under the awning/hedge/trees; the
  bottom hedge is cut at the entrance gap and softened with leaf pixels and the
  lantern posts.
* **The Fence is not baked in**: (96,66) is empty counter/awning shadow; the wares
  stop at x87 and resume at x107, leaving x88..104 clear.
* **No hazards/covers**: the camp is safe; crates are static scenery. The campfire
  is a safe prop, not a hazard.
* **Baked lighting** means the camp is tuned for direct blit; if the renderer adds
  a global evening tint or vignette it may get too dark — blit as-is or lighten.
* **Top 24px / bottom 20px** are HUD zones: the top forest band/crest are
  decorative, and the bottom path/lantern-post bases continue under the bottom
  HUD; the visible bottom gap is y148..160.

---

## 7. Validation

`python3 _build/validate_camp.py` (run from `assets/rooms/`) validates the art and
the wired `fence.json` when present (else the authored suggestions). Current
result: **215 checks, 0 errors, 4 warnings** (the `[174,152,320,28]` typo + the 3
art-alignment additions in §3). It checks: deliverable files + sizes; preview is
the exact nearest 4x of the camp; door sheet is 64x24 RGBA with two distinct
non-empty frames, transparency, teal+gold paw pixels in the closed frame and
dark+warm passage pixels in the open frame; camp is a dusk palette (mean luminance
75.8 vs 80.4 day forest / 152.9 desert / 128.3 ruins; mean RGB distance from the
forest 27.9; blown-out pixels 0.04%); corridor/clearing/glade/stall luminance
(path 110.6, clearing 115.8, glade 108.0, stall 131.5, top HUD band 43.5); wired
solids in bounds (clipping overhang with a warning), clear of player spawns
(r=7), path, door rects, entrance gap and Fence approach; Fence/approach/radius
consistency; and the 2px-grid flood fill at player radius 7 described in §3.

---

## Lead integration note (v0.3)

`fence.json` now includes the four suggestions from §3: the corrected right bottom hedge
`[174,152,146,28]`, plus `[134,48,12,12]`, `[140,60,6,40]` and `[127,100,19,10]`.
It also adds a stall-back solid `[58,60,82,16]` so players stay on the customer side,
the forest-edge/gate/campfire/log solids, and spawns `(134,126) (186,126) (118,114) (196,114)`
(clear of the bottom lanterns). The Fence sprite is drawn at native 16x16 centred on
`(96,66)`; the counter `[58,76,82,24]` is redrawn over actors as a foreground crop, and
the north door art is drawn at `(144,23)`. Final screenshots: `docs/screenshots/fence-camp.png`,
`fence-camp-open.png`, `room-clear.png`.

---

## Lead integration note (v0.4 — optional spatial shop)

The camp is now an **optional map**, not a mandatory stop and no longer uses a full-screen trade UI.
`fence.json` (`kind: "shop"`) is wired as:
- three shared blessing altars at `(160,92)`, `(184,98)`, `(208,88)` (interact radius 16, icons redrawn at runtime);
- two weapon displays on the cart counter at `(78,88)`, `(120,88)` (players approach from y~107, radius 24, price tags redrawn at runtime);
- The Fence at `(96,66)` as the visual shopkeeper (the engine revives downed heroes when the camp map loads);
- one north exit door `[146,26,28,18]` / art at `(144,23)`; it is open from the first tick.
- The combat arenas have two exits (left shop, right onward/finish; drawn as icon signs since v0.6.4) so the guild can skip the camp; the camp is never required.
- No overlay/modal exists; E/B on your hero's nearest altar or weapon display performs the action; prompts list each hero's available action.

Testing: engine tests cover the optional camp, two exits, altars, weapon purchases and revives; `tests/browser-smoke.cjs` covers the demo route (camp visits on floors 1 and 3, skips on 2 and 4) plus a human E purchase.

---

## Lead integration note (v0.5 — readable camp, stock guide, item details)

- **Draw order:** the counter foreground crop and the weapon displays now sort at the cart's depth (front of the counter, y100) instead of being painted over every actor. The Fence (behind the counter, y66) is still covered by the counter front; heroes standing in front of the counter (feet below y100) are now drawn in front of both the counter and the displays, so they are never hidden by the weapon displays. Altar icons moved to the ground pass (drawn before actors) so standing on an altar puts the hero in front of the icon.
- **Display placement:** weapon icons are drawn 16px higher and price tags 13px higher on the cart (icon centre ~y72, price ~y83) so the approach spot at y~107 stays clear of them. Interaction coordinates in `fence.json` are unchanged: displays `(78,88)`,`(120,88)`, altars `(160,92)`,`(184,98)`,`(208,88)` (altars now also get icons drawn early).
- **Stock guide:** `H` (keyboard) or **Back/Select** (pad) or the on-screen **Shop guide** button opens a paused overlay listing both weapon displays (description, DMG/count, cooldown, speed, range, price, replacement rule) and all three blessing altars (description, shared/redeem rules, cursed-hero summary). `H`/`Esc`/pad Back/click closes it.
- **Near-item detail:** standing near a display or altar shows a detail card above the action prompt with the item's effect, weapon stats and comparison to the hero's current weapon, or the blessing's effect and redemption rules. Prompts remain per-hero (`Whiskers: E/B — Buy ...`); the full catalog lives in the guide.
- No changes to `fence.json` geometry, altar/weapon coordinates, radii, or the north exit.

---

## Lead integration note (v0.6 — deliberate pickups, 13-weapon pool)

- **No camp art or geometry changes.** `fence.json` is untouched. The cart still rolls **two distinct weapons** per visit, but the pool is now **5–13** (prices 16–24) instead of 5–10. The stock guide lists each rolled weapon's new trait/behavior (pierce, melee, bounce, boomerang, homing, explosive, chain) and stat line.
- **Pickup vs camp controls:** in arenas, keyboard **Space** (P1) or pad **Y** deliberately takes a curse/weapon drop within 15px at v0.6 (v0.6.3 widens this to 28px); **E** (keyboard) / **B** (pad) is the camp altar/display action at v0.6 (v0.6.2 also accepts Space/Y; see notes below). The ability moved from Space to **Q** / right-click; pad ability stays X/RB. Camp prompts were `E / B` at v0.6.
- **Camp interactions unchanged:** altars `(160,92)`,`(184,98)`,`(208,88)` radius 16 and weapon displays `(78,88)`,`(120,88)` radius 24 / approach y≈107 still work exactly as before, including the stock guide (`H` / pad Back / button) and the near-item detail card.
- Bots still walk to altars/displays and press E-equivalent actions; the new pickup key only affects combat pickups, not the camp.

---

## Lead integration note (v0.6.1 — one combined prompt card)

- The separate "near-item detail" strip above the action prompt is gone. `updateMapPrompt()` now builds **one card** in `#map-prompt` that contains the nearest offering's description/stats/trait and every hero's `E / B` action (or the door/idle hint when nothing is in range). The `#nearby-tip` element, CSS and JS were removed.
- In combat pickups use the same single card: nearest pickup's name/kind/risk/description (+ weapon trait/stats) plus each in-range hero's `SPACE / Y` action; if nobody is in reach, the card shows a "step closer" hint. A room-clear/exit line joins the card when relevant.
- No `fence.json`, room, art or gameplay changes; display/altar/weapon coordinates and radii are unchanged.

---

## Lead integration note (v0.6.2 — Space/Y is the camp action key too)

- `InputManager.interactSlots()` now accepts **Space** (plus E/F) on keyboard and **Y** (plus B) on a pad, so pressing Space/Y at an altar or weapon display redeems/buys. Camp action lines in the combined card show `SPACE / Y`; E/B remain working alternatives.
- No `fence.json`, art, engine/WASM or gameplay change; only the input shell, prompt labels, HUD legend and lobby help changed.

---

## Lead integration note (v0.6.3 — pickup reach/latch, no floor-item labels)

- **Arena pickups only.** Blood `PICKUP_RADIUS` widened 15→28; the JS card/action radius is also 28 (the separate 29px info / 15px action split and "step closer" state are gone). `InputManager` latches Space/Y taps in `pickupQueue[slot]` until the next tick and accepts held Space/Y; bots press at 24px. `render.drawPickup` no longer draws the `CURSED` / `WEAPON` labels — icon, glow, shadow and bob remain.
- Consistent with the camp: **price tags on the cart and the SHOP/NEXT/FINISH door labels stay** at this version; they are not floor-item labels. (Door labels were replaced by icon signs in v0.6.4; see below.) Camp altar/display coordinates, radii and `fence.json` are unchanged.
- Verification: 33/33 Node tests; browser smoke stops ~22px from the left curse (inside 28px, outside old 15px), sees the combined card and collects it with one Space press; 20-seed full-route bot rerun on the v0.6.3 WASM: 20/20 wins, 440/440 kills, all four alive in 12/20, weapons 5–13 bought and fielded.

---

## Lead integration note (v0.6.4 — icon door signs, no in-world labels)

- **No camp geometry or art changes.** `fence.json` is untouched; the cart, altars, displays, price tags and the camp's north-gate coordinates are unchanged. The camp gate now carries the mint-arrow sign on the gate (pointing up) instead of `EXIT` text; the camp's approach prompt still says `Step through the north door → …`.
- **Arena doors:** `render.drawDoor` no longer draws `SHOP` / `NEXT` / `FINISH` text. Signs sit on the door arches: left shop door = striped red/cream awning + hanging gold paw-coin; right onward door = mint arrow in a teal badge (pointing down); vault right door = gold check-seal with crimson ribbons. Closed doors show dimmed signs; open doors bob and glow (amber shop, mint onward, gold finish). `doorSignKind()` derives the sign from `to` + floor, so legacy `label` strings stay internal metadata for validators/tests only.
- **Prompt:** with nobody near an open door the room-clear prompt reads `Room clear — choose a door by its sign`; approaching a door names the destination (`Step through → The Fence's Camp` / `→ <next floor>` / `→ Close the contract`). This keeps the prompt between the two door signs instead of wrapping over them. Lobby help explains the symbols.
- **Verification:** 35/35 Node tests (2 new render sign tests); browser smoke asserts every room-clear prompt points to/names a door and never uses legacy `SHOP or NEXT` / `SHOP or FINISH` wording; all 21 screenshots refreshed. No Blood/WASM or gameplay changes.

---

## Lead integration note (v0.7.0 — reusable altars, one-copy shared stock, Pause button)

- **No camp geometry or art changes.** `fence.json` is untouched: altars `(160,92)`, `(184,98)`, `(208,88)` radius 16 and weapon displays `(78,88)`, `(120,88)` radius 24 / approach y≈107 are unchanged.
- **Altars:** reusable with no per-hero camp cap. Each use redeems ONE curse (Haunted Pan Flute first, then Cursed Mirror), lowers that hero's risk by 2, applies that altar's blessing and never consumes the altar. A hero with two curses can redeem twice (same or different altar); other heroes can use it too. Card copy: "Redeem one curse per use (risk −2) and gain this blessing; the altar stays open and can be reused." Action lines name the next curse (e.g. `Whiskers: SPACE / Y — Redeem Cursed Mirror at the Quick Feet altar`).
- **Weapon displays:** shared one-copy stock. Buying sets that display's shop slot to 0; the item disappears from the cart (`drawShopDisplays` skips it), the stock guide omits it, and prompts no longer offer it. Any hero with coins can buy any remaining display; there is no per-hero cap, so one hero can buy both while the shared tin can pay (each purchase replaces their weapon). Sold items stay gone for the rest of the visit; stock re-rolls next camp. A "SOLD!" float marks the purchase spot and a "NEW WEAPON!" float marks the buyer.
- **Stock guide copy:** headers now read `2 on the cart · one copy each · bought displays disappear` and `3 shared options · reusable while a hero has curses`; altar cards say `Redeems 1 curse and lowers risk by 2 per use; grants this blessing.` / `Shared altar · reusable · no per-visit cap`; weapon cards say `one copy · any hero with coins can buy it · replaces the buyer's weapon`. The guide intro now says Space/Y (or E/B) and describes one-curse redemptions and one-copy stock.
- **HUD:** a visible `Pause / Inventory [Esc]` button sits top-right during play, with `Shop guide [H]` beside it in camp; Esc/P/Start still work. HUD legend is `ABILITY Q/RMB · ACTION SPACE/Y · INVENTORY ESC · GUIDE H`.
- **Verification:** 39/39 Node tests (new altar/stock tests); browser smoke checks the Pause / Inventory button, and after a human purchase verifies the sold display vanished from the guide (e.g. Big Stick bought → only Tin Whistle remained; Tin Whistle bought → only Big Stick remained). Demo closed 4/4 in 00:16 with 141 coins, 6 curses, 9 ledger rows, all four alive; 20-seed bot rerun won 20/20 with 119 redemptions and 60 purchases. `web/wasm/spike.wasm` 65,170 bytes; state 10,900 bytes.

---

## Lead integration note (v0.8.0 — hero select, contract board, guild purse, Fence copy)

- **No camp geometry or art changes.** `fence.json` is untouched: altars, displays, approach point, Fence position and north gate are unchanged. The v0.7.0 altar/stock rules still apply.
- **The Fence is explained in plain language.** The tagline is now "One very shady shopkeeper." The lobby's **Who is The Fence?** card says he is a tanuki (a raccoon-dog from Japanese folklore, often shown as a tricky trader), that "fence" is old slang for someone who buys and sells goods — sometimes shady ones — and that he runs the camp shop, revives downed heroes, takes a cut of closed contracts and never fights. The prior "nobody gets the tanuki reference" confusion is handled in copy and docs; no art was redrawn.
- **Camp north gate on the final map:** when the camp is entered from the active contract's last map, `loadShopMap()` marks the room `finalMap: true`; `doorSignKind` then renders the **gold check-seal** on the north gate instead of the mint arrow, and the prompt says `Close the contract`. On earlier maps the mint arrow remains. This is the only camp door change.
- **Finish seals elsewhere:** the arena right door gets the finish seal when its map is the contract's last (map 2 for Mosslight Sweep, map 4 for The Cursed Relics Job / Vault Breaker). `room.finalMap` is set by `loadCombatMap` from `isFinalMap(contract, floor)`; the old `floorCount` rule remains a fallback for tests/rooms without it.
- **Contract board boss art:** the board reuses the existing enemy sheets for boss sprites (Kitsune, Basilisk, Owlbear, Griffin); no new art files were created. Cards use the existing hero faces and item/weapon icons only if needed; the board itself is CSS + existing sprites.
- **Verification (v0.8.0):** 52/52 Node tests (32 engine + 7 input + 3 render + 3 feedback + 7 contract/purse); browser smoke verifies the readable hero select (P1 → Biscuit), hero switching/swapping, board content/fit, standard `MAP 1/4` start, a two-map sweep closing on map 2, final-map `Close the contract` prompt and **+40 guild purse**, cleared board, and Vault Breaker starting with `COINS 40` from the purse, plus the existing camp/guide/purchase and Cursed Mirror checks. Demo closed 4/4 in 00:17 (141 coins, 6 curses, 2 camps, 9 ledger rows, all four alive); 20-seed bot rerun on v0.8.0 won 20/20 (440/440 kills, 14/20 full-house, 119 redemptions, 60 purchases). `web/wasm/spike.wasm` 65,393 bytes; state 10,900 bytes; 25 screenshots refreshed.

---

## Lead integration note (v0.8.1 — weapon VITALS and readable tooltips)

- **No camp geometry or art changes.** `fence.json` is untouched. The camp's weapon displays and prompt now surface a separate **VITALS** block instead of putting stats in the description: description → **TRAIT** pill → four labelled tiles (DMG / COOLDOWN / SPEED / RANGE; Big Stick uses SWEEP / REACH) → price/compare/one-copy note. The latest smoke roll (`Pepper Grinder`) read `DMG 1 / per hit`, `COOLDOWN 0.11s / between shots`, `SPEED 225px/s / projectile`, `RANGE 187px / max travel`, description `A blur of tiny hot pellets.`, no TRAIT (that weapon has none), `Replaces Guild Popper. One copy — this display disappears once bought.`; an earlier roll (`Fizzbang`) read `DMG 2 / 0.62s / 145px/s / 181px` with `TRAIT Bursts on impact, hurting everything nearby (radius 26)` kept apart.
- **Stock guide:** weapon cards now show `TRAIT` + a 4-across VITALS row and were compacted (smaller tiles, merged altar rule line, shorter intro, tighter panel padding) so the 2-weapon/3-altar guide fits 1280×720 with the **Back to the camp** button visible (panel top 30.8 / bottom 689.2; scroll 654 = client 654). Altar cards merge their shared/reusable note into the rule line. `H`/Esc/Back still closes.
- **Pause:** the equipped-weapon box shows a 2×2 compact VITALS grid. Effective values include the hero's blessing pack; modified tiles are gold, show the base value in the note (`DMG 2 / base 1`, `COOLDOWN 0.19s / base 0.24s`), and the title adds `gold = blessing applied`. Long Shot does not change melee SWEEP/REACH.
- **Readability:** weapon tooltip body copy uses the same clean sans stack as the v0.8.0 lobby/board, while names, tags, labels and numbers keep the pixel voice. No new image assets; `web/js/vitals.js` owns the math and `tests/vitals.test.mjs` covers all 13 weapons + blessings.
- **Verification (v0.8.1):** 56/56 Node tests (32 engine + 7 input + 3 render + 3 feedback + 7 contract/purse + 4 vitals); browser smoke asserts pause VITALS (`DMG,COOLDOWN,SPEED,RANGE` = `2, 0.48s, 190px/s, 232px` for Bone Thrower), stock-guide VITALS for Tin Whistle and Big Stick, and the combined weapon tooltip generically across the random stock (latest Pepper Grinder; earlier Fizzbang), with descriptions free of stats and one-copy/compare notes preserved. Demo still closes 4/4 in 00:17 (141 coins, 6 curses, 2 camps, 9 ledger rows, all four alive); engine unchanged at 65,393 bytes WASM / 10,900 bytes state. New `weapon-vitals.png`; 26 screenshots total.

---

## Lead integration note (v0.8.2 — ability-first HUD, no camp changes)

- **No camp geometry, art or shop-rule changes.** `fence.json` is untouched; v0.7.0/v0.8.0 camp rules still apply.
- **HUD:** during play and in the camp, each player card now shows its active ability as a dedicated panel — icon, `ABILITY`, keycap (`Q` keyboard / `X` pad), bold name, `READY` or `CD n.ns` in tenths, and a recharge bar. Cooling cards are amber with a dimmed icon; ready cards are cyan with a full bar. The name and CD use separate rows so all four names fit at 1280×720. Curse chips appear only when a hero carries a curse; the muted "no curses" filler is gone.
- **Layout:** the Pause / Shop-guide buttons are placed dynamically below the tallest card (`syncHudButtons`: solo buttons top 129 vs card bottom 124.7; four-player buttons top 146 vs card bottom 141.7) and toasts move to `top: 162px`. Pause's ability box has the same `READY`/`COOLDOWN n.ns` state + base cooldown + bar.
- **Verification (v0.8.2):** 56/56 Node tests; browser smoke asserts the solo ability row (`ABILITY Q Bark READY`, 100% meter, scroll icon, aria), Q cooling progression (`CD 4.7s` / 6% → `CD 4.0s` / 20%, dimmed icon), pause readiness/cooldown state + bar, four-player full names + button placement, and pad P2's `X` keycap; new `hud-ability.png` and `hud-4p.png` (28 screenshots). Demo still closes 4/4 in 00:17; engine unchanged at 65,393 bytes WASM / 10,900 bytes state.

---

## Lead integration note (v0.8.3 — calmer Fence and hero idle, no camp changes)

- **No camp geometry, art, collision or shop-rule changes.** `fence.json`, `fence-camp.png`, `door.png` and the counter/altar/display placements are untouched; the only camp change is how The Fence's existing sprite is animated in `web/js/render.js`.
- **The Fence sprite:** `appraiser.png` is a 64×64 sheet of four 16×16 frames — `0` and `2` face front, `1` and `3` face side. The old renderer cycled all four at **3 fps** (`Math.floor(now * 3) % 4`), so he snapped between front and side four times a second. He now draws only the front frames on a **~1.1 fps** breath (`Math.floor(animNow * 1.1) % 2`), with a 1px rise on frame 2 and a slower warm glow (`0.14 + sin(animNow * 1.5) * 0.03`, down from `2.5`/`0.04`). Frames 1/3 remain in the sheet but are unused. His name label, shadow and spot at `(96, 66)` (x88..104, y58..74) are unchanged.
- **Camp pause behaviour:** the animation uses the renderer's simulation-paced `animNow` clock, so The Fence (and hero idle throughout the game) freezes while the pause or stock-guide overlay is open and resumes when play resumes.
- **Verification (v0.8.3):** camp frames captured over ~3s showed only the front poses with the ~1s, 1px breath; the browser smoke still visits the camp twice and buys/redeems normally, and its new idle section hashes hero pixels standing still on an empty roster (`224802415 → 3250368383 → 224802415`). 56/56 Node tests; fresh v0.8.3 demo closed 4/4 maps in 00:17 (22 enemies, 2 camps, 139 coins); engine unchanged at 65,393 bytes WASM / 10,900 bytes state; 28 refreshed screenshots. Bundle: `dist/paw-and-bone-v0.8.3.zip` (3,456,845 bytes, 88 files).

---

## Lead integration note (v0.8.4 — compact wipe report + firing/ability fix, no camp changes)

- **No camp geometry, art, collision or shop-rule changes.** `fence.json`, `fence-camp.png`, `door.png` and every camp placement are untouched; The Fence's v0.8.3 calm idle remains as shipped.
- **Wipe report:** a team wipe now shows the compact **WIPE REPORT** (four totals + one animated killer card per fallen hero) instead of the full win report. If a Cursed Mirror downs a guildmate in camp and the run ends in a wipe, that card shows the mirror owner's hero sheet with a Cursed Mirror badge (`ZAPPED BY <hero>'s Cursed Mirror`); hazard deaths crop the real arena hazard art; enemy deaths animate the enemy's actual sheet. The win report's dead-hero line uses the same cause text. Camp prompts, the Shop guide and camp actions are unchanged.
- **Right-click ability while firing:** `InputManager` now also handles `mousedown`/`mouseup`; right-click ability registers while left-click fire is held, and releasing right-click stops the ability without stopping fire. Pad RT+X/RB and Q while firing were already working. No camp interaction uses the mouse buttons.
- **Verification (v0.8.4):** 64/64 Node tests (including 6 wipe-report tests and 2 new input tests); browser smoke still visits the camp twice, opens the stock guide and buys/redeems with Space, and adds the new right-click-while-firing + Goblin/Kitsune/four-player-hazard wipe checks. Fresh v0.8.4 demo closed 4/4 maps in 00:16 (22 enemies, 2 camps, 137 coins, 6 curses; Whiskers fell in the vault); engine unchanged at 65,393 bytes WASM / 10,900 bytes state; 30 screenshots; `dist/paw-and-bone-v0.8.4.zip` (3,461,414 bytes, 89 files).

---

## Lead integration note (v0.8.5 — controller-first menus, Controller test, audio hint; no camp changes)

- **No camp geometry, art, collision or shop-rule changes.** `fence.json`, `fence-camp.png`, `door.png` and every camp placement are untouched; the Fence's calm idle and the camp prompts/stock guide remain as shipped.
- **Controller-only camp actions:** in camp a pad still uses **Y** (or **B**) to redeem at an altar or buy from a weapon display, and **Back/Select** opens/closes the stock guide; those paths are unchanged and covered by the InputManager tests (`interactSlots`, `guidePressed`) and the browser camp checks (Space/E/B forms). The new controller-first focus navigation covers the **pause** and **win/wipe** buttons, not the in-world camp prompts (which remain one-action `SPACE / Y` cards).
- **Controller test / audio hint:** the lobby's Controller test overlay and the blocked-audio hint are lobby/HUD-level; the camp's stock guide still closes on Back/Select or H and audio uses the same unlock/retry path if a pad-only run reaches the camp silently.
- **Verification (v0.8.5):** 69/69 Node tests (14 input, 6 wipe-report); browser smoke still visits the camp twice and buys/redeems, plus a full two-pad controller-only run (lobby → board → play → pause → wipe → three runs), the Controller test overlay and the audio-unlock hint. Fresh v0.8.5 demo closed 4/4 maps in 00:16 (22 enemies, 2 camps, 137 coins, 6 curses; Whiskers fell in the vault); engine unchanged at 65,393 bytes WASM / 10,900 bytes state; 31 screenshots; `dist/paw-and-bone-v0.8.5.zip` (3,465,931 bytes, 89 files).

---

## Lead integration note (v0.9.0 — guild map, profile, ledger and modifiers; no camp changes)

- **No camp geometry, art, collision or shop-rule changes.** `fence.json`, `fence-camp.png`, `door.png` and every camp placement are untouched; the Fence's calm idle, reusable altars, one-copy weapon displays and stock guide remain as shipped.
- **Map / profile / ledger are lobby and overlay screens:** the guild map pins and dossier (seven scenarios, lock requirements, modifiers), the guild ledger (13 badges, stats, routes, recent runs) and end-report unlock chips are separate overlays built from existing icons/styles. They do not touch the camp or its prompts.
- **Camp-relevant profile effects:** non-demo runs are recorded once into `pawbone.profile.v1` (purse, clears, badges, bests, lifetime stats, recent runs); the purse still becomes starting coins on the next route, and scenarios with a field advance add starting coins too. Wipes are recorded (and can earn Learning Experience) but pay nothing; demo runs never touch the profile. Old `pawbone.guild-purse.v1` / `pawbone.contracts-cleared.v1` saves migrate once. The lobby's **How the guild map works** card replaces the old contract-board copy; the **Who is The Fence?** card is unchanged.
- **Camp actions/controls unchanged:** Space/Y (keyboard) or Y/B (pad) still buys/redeems in camp; Back/Select and H still open the stock guide. Pad **Y** now also opens the guild ledger from the lobby/map; **B** closes it. `L` does the same on keyboard. The camp stock guide / altar costs and one-copy stock are unchanged.
- **Verification (v0.9.0):** 78/78 Node tests (32 engine + 15 input + 3 render + 3 feedback + 4 scenario-route + 11 profile + 4 vitals + 6 wipe-report); browser smoke still visits the camp twice and buys/redeems with Space, and adds seven map pins + locks, saved profile → reload → ledger, legacy migration, a real both-curses Curse Collector run that opens Guild Gauntlet, demo profile isolation, and pad **Y** ledger open/close on the map. Fresh v0.9.0 demo closed 4/4 maps in 00:16 with 22 enemies, 2 camps, 137 coins, 6 curses; engine unchanged at 65,393 bytes WASM / 10,900 bytes state; 32 screenshots; `dist/paw-and-bone-v0.9.0.zip` (3,479,184 bytes, 90 runtime files + `PLAY_ON_SHIELD.txt`). Camp files untouched.

---

## Lead integration note (v0.10.0 — Start page, About, concise hero select, pixel-art guild map; no camp changes)

- **No camp geometry, art, collision or shop-rule changes.** `fence.json`, `fence-camp.png`, `door.png` and every camp placement are untouched; the Fence's calm idle, reusable altars, one-copy weapon displays and stock guide remain as shipped.
- **New entry screens are lobby-level:** the boot screen is now a **Start page** (New Game · Unlocks · About) with a saved-guild strip and demo/Controller-test footer links; New Game continues the saved profile and opens a stripped-back hero select (cards + Join/Start + Main menu); About holds how-a-run-works, **Who is The Fence?**, the controls table and credits. The old lobby help cards/footnote/purse card are gone, so the Fence explanation now lives on About. The v0.9 ledger is renamed **Unlocks** (start page, map button, overlay title); the map profile card is **GUILD PROGRESS**. Gameplay still pays rewards into the guild purse and carries it/field advances into the next run.
- **Guild map pixel art:** `guild-map.png` (816×424, generated by `_build/build_guild_map.py`, notes in `GUILD_MAP_NOTES.md`) replaces the inline SVG map. It is one static overland image; pins are still HTML/CSS over the landmarks. No camp or arena art changed; `guild-map-preview.png` is excluded from the zip.
- **Camp actions/controls unchanged:** Space/Y or Y/B buys/redeems in camp; Back/Select and H opens the stock guide. Start-page/hero-select navigation: D-pad + A, Y opens Unlocks, B closes overlays; inside play/camp the pad controls are unchanged.
- **Verification (v0.10.0):** 79/79 Node tests (32 engine + 16 input + 3 render + 3 feedback + 4 scenario-route + 11 profile + 4 vitals + 6 wipe-report); browser smoke (13 sections) still visits the camp twice and buys/redeems with Space, and now asserts the start page (New Game/Unlocks/About, fit, focus), About (Fence tanuki explanation, controls, credits, fit), concise hero select (no controls/credits wall), pixel-art map `IMG` (816×424), Unlocks title/close labels, saved-profile reload + legacy migration, the real both-curses Curse Collector run and controller-only start-page A/Y/B flow. Fresh v0.10.0 demo closed 4/4 maps in 00:16 with 22 enemies, 2 camps, 139 coins, 6 curses; engine unchanged at 65,393 bytes WASM / 10,900 bytes state; 34 screenshots; `dist/paw-and-bone-v0.10.0.zip` (3,518,007 bytes, 91 runtime files + `PLAY_ON_SHIELD.txt`). Camp files untouched.

---

## Lead integration note (v0.10.1 — hero-select hint removal; no camp changes)

- Removed the leftover hero-select hint line (`Pick a hero, then choose a pin on the guild map.`) from `web/index.html` and its unused CSS rule; hero select now ends at Join / Open the guild map / Main menu. No gameplay, profile, map, camp, input or layout logic changed; camp files untouched.
- **Verification (v0.10.1):** 79/79 Node tests; browser smoke (13 sections) passes with an added assertion that the hint/pin wording is absent from hero select; 34 screenshots (`lobby.png` refreshed); `dist/paw-and-bone-v0.10.1.zip` (3,517,973 bytes, 91 runtime files + `PLAY_ON_SHIELD.txt`).


---

## Lead integration note (v0.11.0 — multi-phase bosses + new art; no camp changes)

- **No camp geometry, economy, art or prompt changes.** `fence.json`, the camp backdrop, altars, weapon displays, Fence sprite and stock guide are untouched. Camp altars still redeem one curse per use and stock is still one-copy; boss fights are arena-only.
- **Why the note:** scripted bots now skip fresh curse pickups in the vault (no camp follows; Cursed Mirror can wipe a clustered party against two bosses); earlier maps still pick up curses so the camp altars have work to do. The demo visits the camp on maps 1 and 3 as before.
- **Boss integration:** five multi-phase bosses (King Slime, Kitsune, Basilisk, Owlbear, Griffin) with boss HUD, phase banners, floor telegraphs and phase-form art; no shop UI involved. About gains a Boss fights section; title/start-screen clean.
- **Verification (v0.11.0):** 83/83 Node tests (32 engine + 16 input + 3 render + 3 feedback + 4 scenario-route + 11 profile + 4 vitals + 6 wipe-report + 4 multi-phase boss); browser smoke 14 sections passes, including a real both-curses sweep and camp visits on maps 1 and 3 in the default demo; 41 screenshots; `web/wasm/spike.wasm` 87,484 bytes; state 11,348 bytes; `dist/paw-and-bone-v0.11.0.zip` 4,031,076 bytes, 99 runtime files + `PLAY_ON_SHIELD.txt`.

---

## Lead integration note (v0.11.1 — boss rooms boss-only; no camp changes)

- **No camp changes.** `fence.json`, camp art, altars, displays, Fence sprite, prices and stock rules are untouched. Boss rooms now contain only their guardian(s): King Slime; Kitsune; Basilisk; Griffin + Owlbear. No scenario adds extra enemies.
- **Economy:** boss coins are rebalanced to **26/28/28/26/26 = 134** (the prior room kill-coin total), so camp purchasing power stays comparable; the vault pair pays 52 coins (enough for any two shop weapons). Bots still buy two weapons per camp visit; the 20-seed run had 119 redemptions and 60 purchases.
- **Verification (v0.11.1):** 83/83 Node tests; 14-section browser smoke passes with updated no-reinforcement copy and 5-kill demo; default demo 4/4 maps in **00:30** with **5 enemies**, **144 coins**, **6 curses**, **9 ledger rows**, all four heroes standing; 41 refreshed screenshots; WASM 87,484 bytes / state 11,348 bytes; `dist/paw-and-bone-v0.11.1.zip` **4,031,012 bytes**, 99 runtime files + `PLAY_ON_SHIELD.txt` (size confirmed after packaging).

---

## Lead integration note (v0.11.2 — wide Gungeon-style boss HUD; no camp changes)

- **No camp changes.** `fence.json`, camp art, altars, displays, Fence sprite, prices, stock rules and prompts are untouched. The demo still visits the camp on maps 1 and 3 and skips it on 2 and 4.
- **Boss HUD:** the bottom-centre panel grows to **920px** with a large centred **36px** boss name directly above a long **17px** segmented health bar; phase pips, phase title and live warning remain above it. The vault pair uses compact stacked rows (25px names, 13px bars). The floating health bar over each boss sprite is removed (ordinary enemies keep small bars). The map prompt lifts to 260px while fighting; prompt/toast overlap checks still pass.
- **Verification (v0.11.2):** 83/83 Node tests; 14-section browser smoke passes with new assertions for one name per row, name font size (≥34px solo / ≥23px duo), centring, name-above-bar placement and bar width/height; **250** toast and **212** map-prompt overlap checks, no overlaps; default demo unchanged: 4/4 maps in **00:30** with **5 enemies**, **144 coins**, **6 curses**, **9 ledger rows**, all four heroes standing; 41 refreshed screenshots; WASM 87,484 bytes / state 11,348 bytes (no engine change); `dist/paw-and-bone-v0.11.2.zip` **4,030,860 bytes**, 99 runtime files + `PLAY_ON_SHIELD.txt`.

---

## Lead integration note (v0.11.3 — compact boss HUD + story-first win report; no camp changes)

- **No camp changes.** `fence.json`, camp art, altars, displays, Fence sprite, prices, stock rules and prompts are untouched. The demo still visits the camp on maps 1 and 3 and skips it on 2 and 4; the win report's picks/buys ledger still shows the camp redemptions and purchases.
- **Boss HUD:** trimmed to **760px** wide (solo row **81px**, vault pair **125px**); names **30/20px**, bars **14/11px**, map prompt **228px**; the name-above-bar structure and pips/phase/warning are unchanged.
- **Win report:** each hero now gets an animated hero/killer card (never-down idle; revived/fallen actual killer sprite + badge or hazard crop) instead of the six-cell per-player KPI grid; the bottom trivia pills are gone. Run totals, awards, unlock notices and the picks ledger stay; the default demo report fits 1280×720 with no scroll.
- **Verification (v0.11.3):** 83/83 Node tests; 14-section browser smoke plus the seeded win-card states (`?demo=1&seed=305419896`: revived Cursed Mirror, fallen Griffin, two never-down cards) passes; **250** toast and **213** map-prompt overlap checks, no overlaps; default demo 4/4 maps in **00:30** with **5 enemies**, **144 coins**, **6 curses**, **9 ledger rows**, all four heroes standing; win report fits with no scroll (demo panel `47.8..672.2`, 620 = 620; seeded `39.6..680.4`, 637 = 637); 42 refreshed screenshots; WASM 87,484 bytes / state 11,348 bytes (no engine change); `dist/paw-and-bone-v0.11.3.zip` **4,030,629 bytes**, 99 runtime files + `PLAY_ON_SHIELD.txt`.

---

## Lead integration note (v0.11.4 — start-page hero legend removed; no camp changes)

- **No camp changes.** `fence.json`, camp art, altars, displays, Fence sprite, prices, stock rules and prompts are untouched; the demo/camp flow is unchanged.
- **Start page:** the four-face hero legend (`#start-party`, faces + names above the wordmark) was removed along with its `main.js` render block and `.start-party` / `.start-hero` CSS. The start panel shrank from 509px to **437px** tall (`y141–579`) and stays centred; the kicker, title, tagline, menu, saved-guild strip, footer, hints and controller navigation are unchanged.
- **Verification (v0.11.4):** 83/83 Node tests; 14-section browser smoke passes with the new assertion that the start page has no `#start-party`/`.start-hero` and no hero names; **249** toast and **214** map-prompt overlap checks, no overlaps; default demo 4/4 maps in **00:30** with **5 enemies**, **144 coins**, **6 curses**, **9 ledger rows**, all four heroes standing; 42 refreshed screenshots; WASM 87,484 bytes / state 11,348 bytes (no engine change); `dist/paw-and-bone-v0.11.4.zip` **4,030,456 bytes**, 99 runtime files + `PLAY_ON_SHIELD.txt`.

---

## Lead integration note (v0.11.5 — Missions rename + Missions bottom text removed; no camp changes)

- **No camp changes.** `fence.json`, camp art, altars, displays, Fence sprite, prices, stock rules and prompts are untouched; the demo/camp flow is unchanged.
- **Missions rename:** player-facing “guild map” copy is now **Missions** — hero-select **Open Missions ▸**, step hint **Start opens Missions.**, page kicker **MISSIONS**, About / controls table (**Y (start page or Missions)**), Unlocks empty-state, Cartographer badge description and `PLAY_ON_SHIELD.txt`. Internal asset/class names stay (`guild-map.png`, `.guild-map-*`, `#contract-board`).
- **Bottom text removed:** both the mouse/pad control hint beside the buttons and the unlock/save footnote under the map are gone; the Mission page ends with the **← Back to lobby** / **Unlocks** action row (left-aligned). Panel is 618px tall (`y51–669`) and needs no scroll.
- **Verification (v0.11.5):** 83/83 Node tests; 14-section browser smoke plus seeded win-card states passes; **251** toast / **213** map-prompt overlap checks, no overlaps; default demo 4/4 maps in **00:30** with **5 enemies**, **144 coins**, **6 curses**, **9 ledger rows**, all four heroes standing; 42 refreshed screenshots; WASM 87,484 bytes / state 11,348 bytes (no engine change); `dist/paw-and-bone-v0.11.5.zip` **4,030,257 bytes**, 99 runtime files + `PLAY_ON_SHIELD.txt`.

---

## Lead integration note (v0.11.6 — start-page kicker removed, hero legend restored; no camp changes)

- **No camp changes.** `fence.json`, camp art, altars, displays, Fence sprite, prices, stock rules and prompts are untouched; the demo/camp flow is unchanged.
- **Start page:** removed the `PAW & BONE · A CURSED RELICS JOB` kicker (and `.start-head .kicker` rule) and restored the four-face hero legend (`#start-party`: Whiskers, Marmalade, Biscuit, Mochi). Panel is **491px** tall (`y114–606`). This corrects the v0.11.4 misread: the user meant the kicker line, not the hero row.
- **Verification (v0.11.6):** Node tests **83/83**; no full smoke re-run at the user's request (latest full smoke is v0.11.5); targeted Chromium check confirmed four hero faces, no kicker, start `114.3..605.7`, About `15.6..704.4` at `v0.11.6`, no console errors; `start.png`/`about.png` refreshed; WASM 87,484 bytes / state 11,348 bytes (no engine change); `dist/paw-and-bone-v0.11.6.zip` **4,030,389 bytes**, 99 runtime files + `PLAY_ON_SHIELD.txt`, extracted-zip start/About check passed.

---

## Lead integration note (v0.13.0 — supply pass 3 + soundtrack; no camp geometry changes)

- **No camp art/geometry changes.** `fence.json`, camp art, altars, displays, Fence sprite and prompts are untouched. The cart still rolls two distinct one-copy weapons per visit; the pool is now **5–21** (prices 16–26). Shared altars roll three distinct options from **1–12**; the original rare set stays **4–8** and risk 4+ still guarantees at least one rare option.
- **New blessings on the altars (9–12):** Warm Milk (heal 2), Magnet Paws (+20px pickup reach per stack, cap +60), Fury (below half health: +25% fire rate and +15% move speed) and Glass Cannon (+2 damage/fatter shots, −1 max heart). Warm Milk/Glass Cannon apply immediately on redemption; Fury is evaluated dynamically; Magnet Paws affects both engine pickup reach and the combat prompt card. `blessingPack2` lives in the high bits of the snapshot curse field, so the camp/shop snapshot layout is unchanged.
- **Stock guide:** the new cards made the old 660px guide overflow by 13px at 1280×720; `.draft-panel.shop-guide-panel` now overrides to **706px** at ≤760px viewport height, so the two weapon cards, three altar cards, current-loadout panel and **Back to the camp** button all fit (measured `23.3..696.7`, scroll 669 = client 669 in the seed-6 camp probe). Seed 6 showed Lucky Clover / Hawk Eye / Glass Cannon and two rolled weapons; the new icons/names render cleanly.
- **Verification (v0.13.0):** 103/103 Node tests; 20-seed full-route bot run 20/20 (100/100 kills; 6/20 full house; 32.9s avg; 120 redemptions, 60 purchases); default demo 4/4 in 00:43 with 5 enemies, 148 coins, 5 curses, 2 camp visits and 8 picks; seed 6 camp guide probe fit; no console/page errors. The full browser smoke was not re-run for v0.13.0 at the user's request (latest full smoke: v0.11.5); smoke source updated for seed 4/content. `dist/paw-and-bone-v0.13.0.zip` **7,534,025 bytes**, 120 runtime files + `PLAY_ON_SHIELD.txt`.

---

## Lead integration note (v0.15.0 — full-guild hero pass; no camp geometry changes)

- **No camp art/geometry changes.** `fence.json`, camp art, displays, Fence sprite, prices (5–21 weapons), altar rolls (1–12) and prompts are untouched. The camp's revive is still the only way to bring a downed guildmate back: Tofu's **First Aid** explicitly skips downed heroes, so the camp keeps its role.
- **New interactions to be aware of:** **Watchdog** (Bramble) adds 1 shield to the watcher and guildmates within 64px and stings enemies within 40px with no friendly fire; shields stack with Lucky Bell's +2 and are shown as `WARD ×n` on the HUD. **Snipe** (Pickle) and **Tail Spin** (Pepper) use the same player-bullet pipeline as weapon shots, so they respect room solids/covers and can break crates; they do not consume shop stock or coin. **First Aid** heals self 2 and living guildmates within 70px by 1, capped at max HP.
- **Hero select:** the new **GUILD ROSTER** strip (under the seat cards) shows all 8 heroes with `P1`–`P4` tags; it is lobby-only UI and has no camp effect. The start-page legend now shows 8 faces.
- **Verification (v0.15.0):** **112/112 Node tests** (53 engine; new tests cover the full 8-hero roster, Snipe/First Aid/Watchdog/Tail Spin and a bot-cleared vault with the new guild); 20-seed full-route bot run 20/20 (100/100 kills; 9/20 full house; 33.7s avg; 120 redemptions, 60 purchases); default demo 4/4 in 00:36 with 5 enemies/146 coins/5 curses/8 picks; seed 4 three-state run unchanged; targeted Chromium hero probe passed with no console/page errors; **44 screenshots** (new `new-heroes.png`; start/about/lobby refreshed). Full browser smoke not re-run for v0.15.0 at the user's request (latest full: v0.11.5); smoke source updated for the 8-hero roster. `dist/paw-and-bone-v0.15.0.zip` **7,561,616 bytes**, 134 runtime files + `PLAY_ON_SHIELD.txt`.

---

## Lead integration note (v0.16.0 — curse pass 2; no camp geometry changes)

- **No camp art/geometry changes.** `fence.json`, camp art, displays, Fence sprite, prices (5–21 weapons), altar rolls (1–12), the three altars and prompts are untouched. The camp's revive is still the only revive.
- **New altar interactions:** the redeem order is now eight curses — Haunted Pan Flute (1) → Cursed Mirror (2) → Lead Boots (4) → Loose Trigger (8) → Dull Claws (16) → Short Fuse (32) → Moth-eaten Purse (64) → Butterfingers (128) — one curse per altar use, −2 risk each; altars are reusable with no per-hero cap. **Dull Claws** only reduces weapon damage (abilities and camp actions unaffected). **Short Fuse** lengthens ability cooldowns by 35%; the pause screen's Active Ability box now reads e.g. `base 5.0s · Short Fuse ×1.35 (6.8s)`. **Moth-eaten Purse** cuts kill and crate coin rewards by 25% (min 1) party-wide while any active hero carries it; it does **not** cut the guild purse, field advances, contract rewards or camp prices. **Butterfingers** shortens arena pickup reach by 12px (16px base; Magnet Paws still adds +20/stack); camp altar/display approach and purchase radius are unchanged.
- **Where the new curses sit:** map 2 offers Moth-eaten Purse + Butterfingers (a cart-side economy/utility pair before the map-3 camp); map 3 is a four-relic cursed cache — Lead Boots at (104,112), Loose Trigger at (216,112), Dull Claws at (64,90), Short Fuse at (256,90) — right before the usual camp; maps 1 and 4 keep Haunted Pan Flute + Cursed Mirror. All 8 curse kinds are available before a camp in normal play.
- **Verification (v0.16.0):** **116/116 Node tests** (57 engine; new tests cover Dull Claws, Short Fuse, Moth-eaten Purse, Butterfingers, eight-curse redemption, the map-2/3 pool and four map-3 spawns); 20-seed full-route bot run 20/20 (100/100 kills; 9/20 full house; 31.0s avg; 119 redemptions, 59 purchases); default demo 4/4 in 00:32 with 5 enemies/128 coins/6 curses/9 picks; seed 40 three-state run (Whiskers fell to Griffin, Biscuit revived after own Bark, Marmalade/Mochi never down); targeted Chromium curse probe (8 icons 200, map-3 cache, map-2 pair, Butterfingers 20px-vs-10px reach, Short Fuse pause/Q cooldown, no console errors); **46 screenshots** (new `cursed-cache.png`, `curses-utility.png`; curses/end/end-killers refreshed). Full browser smoke not re-run for v0.16.0 at the user's request (latest full: v0.11.5); smoke source updated for seed 40/8 curses. `dist/paw-and-bone-v0.16.0.zip` **7,565,855 bytes**, 138 runtime files + `PLAY_ON_SHIELD.txt`.

---

## Lead integration note (v0.17.0 — blessing pass 2; no camp geometry changes)

- **No camp art/geometry changes.** `fence.json`, camp art, displays, Fence sprite, prices (5–21 weapons), the three altars and prompts are untouched; `FLOOR_PICKUP_KINDS` and the curse maps are unchanged.
- **New altar table:** the three altars now roll **three distinct options from 1–16** (rare set still 4–8; risk 4+ still guarantees at least one rare option). New blessings: **Quick Wit** (13; ability cooldowns −15% per stack, cap 3 = −45%), **Sure Footed** (14; ignores floor-mire and Basilisk shard slows), **Second Helping** (15; Warm Milk, First Aid and the camp revive heal +1 heart per stack, cap +2) and **Nine Lives** (16; catch a lethal hit at 1 heart, once per stack per map, cap 3, refilled at the start of each map). All four are ordinary pool options with no map-specific placement.
- **Second Helping and the camp revive:** the camp still revives every downed hero on entry; with 1 stack the revive restores 2 hearts and with 2 stacks 3 hearts (capped at max hearts). First Aid uses the caster's stacks (self 2 + bonus, living allies within 70px 1 + bonus).
- **Nine Lives and the camp:** entering a map — including the camp — refills Nine Lives to the current stack count (max 3); a stack redeemed at a camp altar is usable immediately and sets `lives` to the new count. Spend all charges and the next lethal hit downs the hero as usual, so the Fence's revive still matters.
- **Verification (v0.17.0):** **121/121 Node tests** (62 engine; new tests cover Quick Wit, Sure Footed, Second Helping, Nine Lives, the 1–16 pool/rare guarantee, `decodeThirdBlessingPack`, and the engine.js `blessingPack3`/`lives` exports); 20-seed full-route bot run 20/20 (100/100 kills; 12/20 full house; 33.1s avg; 120 redemptions, 60 purchases); default demo 4/4 in 00:32 with 5 enemies/128 coins/6 curses/9 picks (Mochi fell to Owlbear; Whiskers/Marmalade/Biscuit never down); seed 58 three-state run (Whiskers fell to Griffin, Biscuit was downed by their own Bark and revived, Marmalade and Mochi never went down); targeted Chromium blessing probe (16 icons 200, new altar prompt/guide, Sure Footed + Quick Wit ×3 pause/cooldown, Second Helping ×2 + Nine Lives ×2 save/down sequence, no console errors); **51 screenshots** (new `blessings-altar.png`, `blessings-guide.png`, `blessings.png`, `nine-lives.png`, `second-helping.png`; `end.png`/`end-killers.png` refreshed). Full browser smoke not re-run for v0.17.0 at the user's request (latest full: v0.11.5); smoke source updated for seed 58/16 blessings. `dist/paw-and-bone-v0.17.0.zip` **7,569,551 bytes**, 142 runtime files + `PLAY_ON_SHIELD.txt`.

---

## Lead integration note (v0.18.0 — run-structure pass 1; no camp geometry changes)

- **No camp art/geometry changes.** `fence.json`, camp art, displays, Fence sprite, prices (5–21 weapons), the three altars, altar rolls (1–16) and prompts are untouched; `FLOOR_PICKUP_KINDS` and the curse maps are unchanged.
- **Where the camp sits:** the camp door is only on a **guardian room** (room 2/2 of each map), never on the new skirmish room (room 1/2, which has a single right-hand exit into the guardian room). The guild still chooses camp or onward after the guardian; the camp's north gate continues to the next map's skirmish room, or closes the contract when entered from the last map's guardian room. The vault is sequential — Owlbear's room (1/2) then Griffin's room (2/2) — so the final camp is after Griffin only; there is no camp between Owlbear and Griffin.
- **Curse pickups:** still in guardian rooms only (maps 1/4 Flute + Mirror; map 2 Moth-eaten Purse + Butterfingers; map 3 four-relic cache in the guardian room), so the altar economy is unchanged; skirmish rooms carry no curse pickups. Map 4's pair is picked up in Griffin's room, before the final camp.
- **Verification (v0.18.0):** **125/125 Node tests** (65 engine; new tests cover the two-room full-route run, skirmish map counting, skirmish data, sequential vault and stage helpers); 20-seed full-route bot run 20/20 (340/340 kills; 16/20 full house; 40.5s avg; 120 redemptions, 70 purchases; 8 rooms per run); default demo 4/4 in 00:42 with 17 enemies/178 coins/6 curses/10 picks (Whiskers revived after Basilisk; Marmalade/Biscuit/Mochi never down); seed 33 three-state run (Whiskers revived after Basilisk, Mochi fell to Griffin, Marmalade and Biscuit never went down); targeted Chromium structure probe (four skirmish backgrounds, single right exit, skirmish → guardian → camp → next-map flow, final-door prompt, sequential Owlbear → Griffin, no console/page errors); **54 screenshots** (new `skirmish-forest.png`, `skirmish-clear.png`, `vault-owlbear.png`, `vault-griffin.png`; `room-clear.png`, `contract-final-door.png`, `end.png`, `end-killers.png` refreshed; `boss-vault.png` retired). Full browser smoke not re-run for v0.18.0 at the user's request (latest full: v0.11.5); smoke source updated for two-room routes/sequential vault/seed 33. `dist/paw-and-bone-v0.18.0.zip` **7,667,244 bytes**, **147 runtime files** + `PLAY_ON_SHIELD.txt`.

---

## Lead integration note (v0.19.0 — optional side rooms + camp detour; no camp art/geometry changes)

- **No camp art/geometry changes.** `fence.json`, camp art, displays, Fence sprite, prices (5–21 weapons), the three altars, altar rolls (1–16) and prompts are untouched; `FLOOR_PICKUP_KINDS` and the curse maps are unchanged.
- **Two ways into camp:** the camp door now sits on the optional **side room** (left door, `to: 'shop'`) as well as the **guardian room** (left door). A camp entered from a side room exits north into the **same map's guardian room**; a camp entered after the guardian exits north to the next map's skirmish room, or closes the contract when entered from the last map's guardian room. The final-map side-room camp stays a mint-arrow exit (not the finish seal); only the final post-guardian camp carries the gold check-seal.
- **Persistent stock on one map:** the engine's new `shop_floor` field keeps the two displays, sold slots and the three altars across camp returns on the same map (a side-room map can visit twice). Every camp entry still revives downed heroes (1 + Second Helping hearts, capped at max); a new map rolls fresh stock/altars. There is no in-game way to reroll stock on the same map.
- **Side rooms:** three heavier non-boss guards, two crates, one hazard and one guaranteed weapon pickup (`[160,64]`); no curse pickups, no camp or shop UI. Taking a side room never counts a map.
- **Verification (v0.19.0):** **128/128 Node tests** (67 engine; new tests cover side-room rosters/data, map kind 3, the weapon pickup, and camp stock/sold/altar persistence with revive on re-entry and a fresh-map reroll); 20-seed direct bot run 20/20 (340/340 kills; 16/20 full house; 40.4s avg; 120 redemptions, 68 purchases; 8 rooms) and 20-seed side-branch run 20/20 (580/580 kills; 12/20 full house; 56.8s avg; 155 redemptions, 80 purchases; 12 rooms and 4 camp visits); default demo 4/4 in 00:39 with 17 enemies/178 coins/6 curses/10 picks (all four never down); seed 58 three-state run (Whiskers revived after Kitsune, Biscuit fell to own Bark, Marmalade/Mochi never down); targeted Chromium structure probe (side room + camp from side + post-guardian camp same stock/altars + final-map side/post-guardian camps, no console/page errors); **57 screenshots**. Full browser smoke not re-run for v0.19.0 at the user's request (latest full: v0.11.5); smoke source updated for the side-room/camp section and seed 58. `dist/paw-and-bone-v0.19.0.zip` **7,776,636 bytes**, **152 runtime files** + `PLAY_ON_SHIELD.txt`.
