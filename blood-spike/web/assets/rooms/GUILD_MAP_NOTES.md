# Missions map art — `guild-map.png`

The guild map art is an original pixel-art overland drawn by `_build/build_guild_map.py`
and used by the Missions page (`#contract-board` / `.guild-map-canvas`; the page was called the guild map before v0.11.5).

- **Output:** `guild-map.png` — **816×424** final (drawn native at 408×212, then
  nearest-neighbour 2× so every pixel is a crisp 2×2 block). A 2× preview
  (`guild-map-preview.png`, 1632×848) is kept for inspection and is excluded from
  the static zip by the existing `-preview.png` rule.
- **Build:** `python3 web/assets/rooms/_build/build_guild_map.py` (Pillow only;
  no external downloads; deterministic seeds). The script self-checks that every
  scenario pin lands on the landmass and prints native pin coordinates.
- **Contents:** a continent with sea at the top and bottom corners, cliffs and a
  sand/rock coast; **forest** (dense broadleaf/pine/autumn canopy, glade lodge,
  pond, stone circle at the Cursed Relics pin); **oasis** (pool, palms, dunes,
  tents, sun obelisk); **ruins** (cracked earth, flagstones, broken columns,
  guild camp at the crossroads, colosseum at Ruins Gauntlet, broken bridge to the
  vault); **vault** (purple corruption, crystals, dead trees, gold-trimmed
  citadel/gate at The Long Descent). Dotted gold trails connect all seven pins;
  a compass rose sits in the bottom-right sea and a little ship in the bottom-left;
  region names `FOREST / OASIS / RUINS / VAULT` are baked in with the same pixel
  font (`NormalFont.ttf`) plus gold underlines, and the map is framed with a dark
  outer border, thin gold inner line and corner studs. A tiny `N` marks compass
  north. The island silhouette, roads, landmarks, crystals, ship and palm details
  are all original procedural pixel art.
- **Pin alignment:** scenario `pin` percentages in `web/js/data.js` map to the
  pixel-art landmarks (native coordinates): `sweep` 69,76 (glade lodge), `relics`
  114,146 (stone circle), `vault` 273,81 (broken bridge), `skirmish` 184,51 (oasis),
  `gauntlet` 257,157 (colosseum), `descent` 351,119 (vault citadel), `guild-gauntlet`
  192,117 (guild crossroads camp). The interactive pins are HTML buttons over the
  image (`#map-nodes`), so labels, `OPEN/CLEARED ×N/LOCKED` states, selection ring
  and keyboard/pad focus remain live DOM and are not baked into the art.
- **Usage:** `<img class="guild-map-art" src="assets/rooms/guild-map.png">` inside
  `.guild-map-canvas`; CSS `object-fit: cover; image-rendering: pixelated`. The
  image is preloaded via `STATIC_IMAGES` in `data.js` and included in the static
  zip as a runtime file.
- **Verification (v0.10.0):** browser smoke section 1 asserts the map element is an
  `IMG` with `guild-map.png`, natural size 816×424 and `complete`; it checks the
  seven pins stay inside the map canvas, the dossier, lock states and fresh/saved
  map profile card. Screenshot [contract-board.png](../../../docs/screenshots/contract-board.png)
  shows the map with pins; the raw art is in `guild-map-preview.png`.
- **Editing tip:** change colours/landmarks in `build_guild_map.py`, re-run it and
  keep the pin positions in sync with `data.js`; the image is drawn at 408×212 and
  upscaled 2×, so draw in 1-px native units (which become 2×2 display pixels).
