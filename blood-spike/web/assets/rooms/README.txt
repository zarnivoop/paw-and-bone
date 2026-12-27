PAW & BONE - ROOM BACKDROPS + COLLISION DATA
============================================
Generated 2026-12-26.  All art composited from the selected free packs under
art-research/complement/terrain/extracted/.  No characters, enemies, pickups or
destructible crates are baked into any background.

FILES
-----
floor1-forest.png            320x180  Floor 1 FOREST   "Mosslight Glade"
floor2-desert.png            320x180  Floor 2 DESERT   "Sunscorch Oasis"
floor3-ruins.png             320x180  Floor 3 RUINS    "Moonlit Temple Ruins"
floor4-vault.png             320x180  Floor 4 VAULT    "The Cursed Vault"
floor1-forest-preview.png    1280x720 exact 4x nearest upscale (same for 2,3,4)
previews/rooms-contact.png   1280x720 2x2 contact sheet of all four rooms
rooms.json                   floors[] + collision/layout data + sources

v0.3 additions (The Fence's camp + exit door): see FENCE_ROOM_NOTES.md for
fence-camp.png, fence-camp-preview.png and door.png (2 frames 32x24, 64x24 sheet).

v0.10.0 addition (pixel-art guild map): see GUILD_MAP_NOTES.md for guild-map.png
(816x424, drawn 408x212 then 2x nearest) and guild-map-preview.png (1632x848).
Regenerate with: python3 _build/build_guild_map.py

Build sources/scripts live in _build/ (build_*.py, build_all.py, validate.py);
debug overlays with collision rects are in _build/out/floor*-debug.png.
Regenerate with:  python3 _build/build_all.py && python3 _build/validate.py
Validate only:    python3 _build/validate.py

COORDINATES / CONVENTIONS
-------------------------
* Native 320x180 pixels, origin top-left, drawn at 4x (1280x720) nearest-neighbour.
* Rects are [x, y, w, h] with x,y = top-left corner.  integers only.
* Playfield: x 12..308, y 26..154.  HUD overlays cover roughly the top 24px and
  bottom 20px; spawns, covers and hazard zones are kept below y=26 and above y=154.
* solids: static obstacles that block movement, bullets and line of sight.
  Rects match the drawn obstacles.  Frame solids cover the out-of-bounds border art.
* covers: [x, y, w, h, hp] destructible crates / cursed chests.  16x16, hp 3.
  NOT drawn in the backgrounds - the engine/renderer adds them dynamically.
  assets/enemies/crate.png is 16x16 and fits; 0x72 crate.png is 16x24 if a
  taller vault crate is wanted (anchor its bottom to the cover rect).
* hazards: [x, y, w, h, type]; type 0 = damaging spikes/thorns,
  type 1 = slowing mire/quicksand.  Each rect is the exact bounding box of the
  hazard visual painted into the background (the engine draws no hazard art).
* enemySpawns: 6 open positions per floor, away from the player spawns.
* playerSpawns: [140,138], [180,138], [122,120], [198,120] on every floor.

PER-FLOOR SUMMARY
-----------------
1 FOREST (Pixel Crawler Free Exterior)
  grounds: PC grass fill, brown dirt clearing + trail, darkened PC grass frame.
  solids : 4 frame rects + 5 top-line trees + central tree + left cluster
           (boulder + tree) + right cluster (boulder + tree) + 2 mid boulders.
  covers : (116,94) (188,94) (152,112)   hazards: bramble type0 (220,108,52,24),
           mud mire type1 (56,108,44,22).
  spawns : 112,46 / 196,46 / 66,96 / 252,92 / 66,142 / 256,142.
  sources: PC Floors_Tiles (grass, brown, mud base), PC Trees Model_01 Size_02/
           Size_03, PC Rocks, PC Vegetation (bushes, ferns, tall plants,
           cattails, violets, tufts, flowers, mushrooms, pebbles).
           8-bit 320/324 thorn vines recoloured for the bramble hazard only.

2 DESERT (8-bit Adventure Pack)
  grounds: 8-bit sand 53 with sprout (45) / flower (46) / orange (137) patches,
           ripple fields (127), red-dot / flower sand (148-150,173,174,187,110).
  oasis  : 4x4-tile pond (12,51,51,13 / 31,30 / 32,10,10,33) + water plant 156,
           swirl 157; solid = exact blue water + green rim bbox (40,28,56,56).
  solids : 4 frame rects + pond + 6 palms + 3 shade trees (34,35,54,55) +
           2 boulders (298,300) + 2 cacti (129) + sun idol (165).
  covers : (114,94) (192,94) (152,108)   hazards: central thorn patch type0
           (138,82,48,20) and quicksand type1 (52,102,48,24) on the left.
           (The right-hand orange dune is plain decoration, no hazard.)
  spawns : 120,42 / 198,44 / 262,44 / 38,100 / 60,142 / 266,143.
  sources: 8-bit Overworld tiles listed above, plus 320/324 thorn vines
           recoloured for the thorn patch.

3 RUINS (8-bit Adventure Pack)
  grounds: purple temple floor 154 with sand drifts (53) around the edges,
           dark purple frame; purple/brown gradient of sand + floor.
  solids : 4 frame rects + orange temple block [309,310,311]x2 rows + 2 purple
           wall slabs [301,302,303] + cat statue 290 + 3 pillars (291/292) +
           shrine 314 + 2 green brick ruins (321,322,323) + 2 boulders.
  covers : (116,90) (180,92) (152,106)   hazards: thorn type0 (50,110,48,20)
           and (214,110,48,20).
  spawns : 104,44 / 214,44 / 296,52 / 58,58 / 58,142 / 276,142.
  sources: 8-bit Overworld 154, 53, 169,170,110,168, 301-303, 309-311, 291,
           292, 290, 314, 321-324, 298-300, 273,274 + thorn vines 320/324.

4 VAULT (0x72 DungeonTileset II v1.7)
  walls  : brick wall band top y0..48 (trim + 2 brick rows, banners, brick
           holes), side walls x0..16 and x304..320, bottom wall y150..180,
           all using wall_mid/wall_left/wall_right + wall_top_* trim.
  floor  : random mix of cracked floor_1..floor_8, 4 stone columns, 6 skulls,
           floor-spikes 2x2 (floor_spikes_anim_f2) traps.
  solids : 4 wall rects (top 0..48, bottom 150..180, sides 16 wide) +
           4 columns (86,68 / 222,68 / 74,112 / 234,112) 12x38 each.
  covers : (114,88) (190,88) (152,108)   hazards: spikes type0
           (36,92,32,32) and (252,92,32,32).
  spawns : 48,62 / 160,62 / 272,62 / 160,84 / 44,138 / 276,138.
  sources: 0x72 frames floor_1..8, wall_mid/left/right, wall_top_left/mid/right,
           wall_banner_red/blue/green/yellow, wall_hole_1, column,
           floor_spikes_anim_f2, skull.

COMPROMISES / NOTES
-------------------
* Frames: floors 1-3 keep the nominal playfield exactly (frame solids sit in
  x<12, x>308, y<26, y>154).  Thick art (tree canopies, pond rim, palms) can
  overhang the playfield a few pixels; collision rects are the solid trunks /
  rocks / water rim, not the overhanging foliage.
* Vault uses real dungeon walls instead of the nominal frame, so its walkable
  interior is x16..304, y48..150 (top wall 0..48, bottom wall 150..180).  The
  bottom wall starts 4px above the nominal y154 edge; player spawns at y138
  keep a 12px gap.  The top 24px (HUD) hides the wall trim row; banners and
  brick rows sit at y26..48 and remain visible.
* Hazards: floor 1 = bramble type0 + mud type1; floor 2 = thorns type0 +
  quicksand type1; floor 3 = two thorn patches type0; floor 4 = two spike
  traps type0.  2 hazard rects per floor (2-3 covers, 6 enemy spawns).
* Forest/desert/ruins frame solids include the border art; bullets/LOS stop at
  the frame.  All floors have frame solids even though the engine may also
  clamp players to the playfield.
* Validation (python3 _build/validate.py): 1430 checks, 0 errors, 2 warnings.
  The warnings are two decorative slivers of ~24px^2 between the frame and
  border props (forest near (18,81), desert near (20,127)); every spawn, cover
  and hazard is connected for a 7px-radius player.  Walkable area per floor:
  forest 14760px^2, desert 18368px^2, ruins 17408px^2, vault 16956px^2.
* Forest mud is a procedural mire built on a darkened PC dirt tile (bubbles,
  ripples, wet rim) because the free PC exterior pack has no mud tile.
  Desert quicksand is a procedural spiral on a darkened 8-bit orange-sand patch
  (the pack has no dedicated vortex tile); its rects bound the drawn spiral.
* Thorn hazards on forest/desert/ruins reuse 8-bit 320/324 vines, recoloured to
  the floor palette (forest: dark moss; desert: dark brown with sand corners;
  ruins: dark purple with purple corners) so they blend with each biome.
* Covers are 16x16 on every floor for a uniform engine contract even though the
  0x72 crate art is 16x24.  The backgrounds leave those spots as open floor.
* Solid rects for trees/boulders cover the trunk/lower-canopy footprint (the
  upper canopy is decoration and does not block).  Widest overlap with drawn
  foliage is intentional so obstacles read clearly at 4x.
* License: Pixel Crawler = free commercial (custom terms, no resale);
  8-bit Adventure Pack = CC0; 0x72 DungeonTileset II = CC0.  No Ninja
  Adventure terrain was used.

v0.18.0 addition (two rooms per map): see SKIRMISH_NOTES.md for
skirmish1-forest.png .. skirmish4-vault.png (+ previews/contact sheet),
skirmish.json and _build/build_skirmish.py / validate_skirmish.py. The combatN
arenas are now the guardian rooms (room 2/2); the skirmish rooms are room 1/2
with a single bottom-right exit (x208..236).

v0.19.0 addition (run-structure pass 2): the four skirmish rooms now have two
bottom exits (left SIDE at x84..112 into the optional side room, right NEXT at
x208..236 into the guardian room; vault left gate reopened). See
SKIRMISH_NOTES.md, skirmish.json and _build/validate_skirmish.py. Four new
optional side/treasure rooms (side1-forest.png .. side4-vault.png) are wired
in side.json, with previews/contact sheet, _build/build_side.py,
_build/validate_side.py and SIDE_ROOM_NOTES.md. The combatN guardian arenas are
unchanged.
