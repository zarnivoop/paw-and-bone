// Scenario definitions, map routes and global map rules. Profile persistence,
// unlocks and achievements are covered in profile.test.mjs.
import test from 'node:test'
import assert from 'node:assert/strict'
import {
  routeFor, routePosition, isFinalMap, nextMap,
  ROOM_STAGES, SIDE_STAGE, stagesFor, stageIndex, sideRoomFor, isFinalStage, nextStage,
} from '../web/js/contracts.js'
import {
  SCENARIOS, CONTRACTS, DEFAULT_CONTRACT_ID, FLOOR_BOSSES, FLOOR_ROSTERS, FLOOR_SKIRMISH_ROSTERS, FLOOR_SIDE_ROSTERS,
  PLAYER_SLOTS, WEAPONS, ABILITIES,
} from '../web/js/data.js'

test('the guild map offers seven scenarios with maps, bosses, difficulty and rewards', () => {
  assert.equal(SCENARIOS.length, 7)
  assert.equal(CONTRACTS, SCENARIOS, 'CONTRACTS stays as a backwards-compatible alias')
  assert.ok(SCENARIOS.some((c) => c.id === DEFAULT_CONTRACT_ID), 'default scenario exists')
  assert.equal(new Set(SCENARIOS.map((c) => c.id)).size, 7, 'scenario ids are unique')
  assert.deepEqual(new Set(SCENARIOS.map((c) => c.difficulty)), new Set(['Easy', 'Standard', 'Hard']))
  const byId = Object.fromEntries(SCENARIOS.map((c) => [c.id, c]))
  assert.deepEqual(byId.sweep.maps, [1, 2])
  assert.deepEqual(byId.relics.maps, [1, 2, 3, 4])
  assert.deepEqual(byId.vault.maps, [3, 4])
  assert.deepEqual(byId.skirmish.maps, [2])
  assert.deepEqual(byId.gauntlet.maps, [3])
  assert.deepEqual(byId.descent.maps, [4, 3, 2, 1])
  assert.deepEqual(byId['guild-gauntlet'].maps, [2, 3, 4])
  for (const c of SCENARIOS) {
    assert.ok(c.reward > 0, `${c.id} pays a reward`)
    assert.ok(c.name && c.blurb && c.icon, `${c.id} has copy and an icon`)
    assert.ok(Array.isArray(c.pin) && c.pin.length === 2, `${c.id} has a map pin`)
    assert.ok(c.pin.every((v) => v >= 0 && v <= 100), `${c.id} pin is in percentage space`)
    assert.ok(c.maps.every((m) => FLOOR_ROSTERS[m]), `${c.id} uses a known map`)
    assert.ok(typeof (c.mods?.startCoins || 0) === 'number')
  }
  // The original three routes stay open; the other four unlock later.
  assert.deepEqual(SCENARIOS.filter((c) => !c.requires).map((c) => c.id), ['sweep', 'relics', 'vault'])
  assert.equal(byId.skirmish.requires.type, 'clear')
  assert.equal(byId.skirmish.requires.id, 'sweep')
  assert.equal(byId.gauntlet.requires.id, 'vault')
  assert.equal(byId.descent.requires.id, 'relics')
  assert.deepEqual(byId['guild-gauntlet'].requires, { type: 'achievement', id: 'curse-collector' })
  // Modifiers are real: field advances for the unlockable jobs. No scenario
  // adds non-boss enemies to a boss room.
  assert.equal(byId.skirmish.mods.startCoins, 10)
  assert.equal(byId.skirmish.mods.extraEnemies, undefined)
  assert.deepEqual(byId.gauntlet.mods, {})
  assert.equal(byId.descent.mods.startCoins, 25)
  assert.equal(byId['guild-gauntlet'].mods.startCoins, 15)
  assert.equal(byId['guild-gauntlet'].mods.extraEnemies, undefined)
  for (const c of SCENARIOS) assert.equal(c.mods?.extraEnemies, undefined, `${c.id} must not add non-boss enemies`)
})

test('every map boss is in a guardian or skirmish roster, guardian rooms stay boss-only, side rooms are non-boss, and only the vault is split', () => {
  for (const floor of [1, 2, 3, 4]) {
    const guardian = FLOOR_ROSTERS[floor]
    const skirmish = FLOOR_SKIRMISH_ROSTERS[floor]
    const side = FLOOR_SIDE_ROSTERS[floor]
    for (const boss of FLOOR_BOSSES[floor]) {
      assert.ok(guardian.includes(boss) || skirmish.includes(boss), `boss ${boss} appears in a map ${floor} room`)
    }
    for (const kind of guardian) {
      assert.ok(FLOOR_BOSSES[floor].includes(kind), `guardian map ${floor} has no non-boss adds (kind ${kind})`)
    }
    if (floor < 4) {
      assert.equal(skirmish.length, 4, `map ${floor} skirmish room has four enemies`)
      assert.ok(skirmish.every((k) => k >= 1 && k <= 8), `map ${floor} skirmish room uses non-boss kinds`)
      assert.ok(!guardian.some((k) => skirmish.includes(k)), `map ${floor} rooms do not share enemy kinds`)
    } else {
      assert.equal(skirmish.length, 1, 'the vault skirmish room is the single Owlbear fight')
    }
    assert.equal(side.length, 3, `map ${floor} side room has three guards`)
    assert.ok(side.every((k) => k >= 1 && k <= 8), `map ${floor} side room uses only non-boss guards`)
    assert.ok(side.every((k) => !guardian.includes(k)), `map ${floor} side guards are not its guardian`)
  }
  assert.deepEqual(FLOOR_ROSTERS[1], [13], 'the glade guardian is King Slime alone')
  assert.deepEqual(FLOOR_ROSTERS[2], [9], 'the oasis guardian is Kitsune alone')
  assert.deepEqual(FLOOR_ROSTERS[3], [10], 'the ruins guardian is Basilisk alone')
  assert.deepEqual(FLOOR_ROSTERS[4], [12], 'the vault guardian room is Griffin alone')
  assert.deepEqual(FLOOR_SKIRMISH_ROSTERS[1], [1, 1, 2, 8], 'the glade skirmish is goblin, goblin, imp, slime')
  assert.deepEqual(FLOOR_SKIRMISH_ROSTERS[2], [2, 3, 8, 6], 'the oasis skirmish is imp, skeleton, slime, orc shaman')
  assert.deepEqual(FLOOR_SKIRMISH_ROSTERS[3], [3, 4, 5, 7], 'the ruins skirmish is skeleton, chort, orc warrior, necromancer')
  assert.deepEqual(FLOOR_SKIRMISH_ROSTERS[4], [11], 'the vault skirmish room is Owlbear before Griffin')
  assert.deepEqual(FLOOR_SIDE_ROSTERS[1], [4, 5, 6], 'the glade side room is chort, orc warrior, orc shaman')
  assert.deepEqual(FLOOR_SIDE_ROSTERS[2], [5, 6, 7], 'the oasis side room is orc warrior, orc shaman, necromancer')
  assert.deepEqual(FLOOR_SIDE_ROSTERS[3], [6, 7, 4], 'the ruins side room is orc shaman, necromancer, chort')
  assert.deepEqual(FLOOR_SIDE_ROSTERS[4], [7, 5, 6], 'the vault side room is necromancer, orc warrior, orc shaman')
  assert.deepEqual(FLOOR_BOSSES[1], [13], 'the forest boss is King Slime')
  assert.deepEqual(FLOOR_BOSSES[2], [9], 'the oasis boss is Kitsune')
  assert.deepEqual(FLOOR_BOSSES[3], [10], 'the ruins boss is Basilisk')
  assert.deepEqual(FLOOR_BOSSES[4], [11, 12], 'the vault has Owlbear and Griffin')
})

test('the full guild roster exposes eight heroes with a base weapon and a unique ability', () => {
  assert.equal(PLAYER_SLOTS.length, 8)
  assert.equal(new Set(PLAYER_SLOTS.map((h) => h.id)).size, 8)
  assert.equal(new Set(PLAYER_SLOTS.map((h) => h.abilityId)).size, 8)
  for (const hero of PLAYER_SLOTS) {
    assert.ok(WEAPONS[hero.weaponId], `${hero.name} has a weapon`)
    assert.ok(ABILITIES[hero.abilityId], `${hero.name} has an ability`)
    assert.ok(hero.face && hero.sheet && hero.role && hero.color)
    assert.ok(hero.weaponShort && hero.abilityShort, `${hero.name} has readable short kit copy`)
  }
  assert.deepEqual(PLAYER_SLOTS.map((h) => h.id), ['whiskers', 'marmalade', 'biscuit', 'mochi', 'pickle', 'tofu', 'bramble', 'pepper'])
  assert.deepEqual(PLAYER_SLOTS.map((h) => h.weaponId), [1, 2, 3, 4, 1, 2, 3, 4])
  assert.deepEqual(PLAYER_SLOTS.map((h) => h.abilityId), [1, 2, 3, 4, 5, 6, 7, 8])
  // The new ability cooldowns in data.js must match ability_max_cd in Blood.
  assert.deepEqual([5, 6, 7, 8].map((id) => ABILITIES[id].cd), [5, 8, 8, 6])
  for (const id of [5, 6, 7, 8]) {
    assert.ok(ABILITIES[id].name && ABILITIES[id].icon && ABILITIES[id].desc, `ability ${id} has presentation data`)
  }
})

test('route helpers find positions, the final map and the next map', () => {
  const standard = SCENARIOS.find((c) => c.id === 'relics')
  assert.deepEqual(routeFor(standard), [1, 2, 3, 4])
  assert.equal(routePosition(standard, 1), 0)
  assert.equal(routePosition(standard, 4), 3)
  assert.equal(isFinalMap(standard, 4), true)
  assert.equal(isFinalMap(standard, 2), false)
  assert.equal(nextMap(standard, 1), 2)
  assert.equal(nextMap(standard, 4), null)
  const sweep = SCENARIOS.find((c) => c.id === 'sweep')
  assert.equal(isFinalMap(sweep, 2), true, 'the oasis closes the two-map sweep')
  assert.equal(nextMap(sweep, 2), null)
  const vault = SCENARIOS.find((c) => c.id === 'vault')
  assert.equal(routePosition(vault, 3), 0)
  assert.equal(nextMap(vault, 3), 4)
  assert.equal(isFinalMap(vault, 4), true)
  // Single-map scenarios finish on their only map.
  const skirmish = SCENARIOS.find((c) => c.id === 'skirmish')
  assert.equal(isFinalMap(skirmish, 2), true)
  assert.equal(nextMap(skirmish, 2), null)
  // The Long Descent runs the maps in reverse and ends in the glade.
  const descent = SCENARIOS.find((c) => c.id === 'descent')
  assert.deepEqual(routeFor(descent), [4, 3, 2, 1])
  assert.equal(routePosition(descent, 4), 0)
  assert.equal(nextMap(descent, 4), 3)
  assert.equal(nextMap(descent, 2), 1)
  assert.equal(isFinalMap(descent, 1), true)
  assert.equal(isFinalMap(descent, 4), false)
  // Unknown maps and malformed contracts are handled without throwing.
  assert.equal(routePosition(standard, 9), -1)
  assert.equal(isFinalMap(standard, 9), false)
  assert.equal(nextMap(standard, 9), null)
  assert.deepEqual(routeFor(null), [])
  assert.equal(isFinalMap(null, 1), false)
})

test('route stages split every map into skirmish then guardian rooms', () => {
  assert.deepEqual(ROOM_STAGES, ['skirmish', 'guardian'])
  const standard = SCENARIOS.find((c) => c.id === 'relics')
  const stages = stagesFor(standard)
  assert.equal(stages.length, 8)
  assert.deepEqual(stages.map((s) => `${s.floor}:${s.stage}`), ['1:skirmish', '1:guardian', '2:skirmish', '2:guardian', '3:skirmish', '3:guardian', '4:skirmish', '4:guardian'])
  assert.deepEqual(stages[0], { floor: 1, stage: 'skirmish', roomIndex: 1, roomCount: 2 })
  assert.deepEqual(stages[1], { floor: 1, stage: 'guardian', roomIndex: 2, roomCount: 2 })
  assert.equal(stageIndex(standard, 1, 'skirmish'), 0)
  assert.equal(stageIndex(standard, 2, 'guardian'), 3)
  assert.equal(stageIndex(standard, 9, 'guardian'), -1)
  assert.equal(isFinalStage(standard, 4, 'guardian'), true)
  assert.equal(isFinalStage(standard, 4, 'skirmish'), false, 'the vault skirmish room does not close the contract')
  assert.equal(isFinalStage(standard, 4, 'side'), false, 'the side room is a branch and never closes the contract')
  assert.equal(isFinalStage(standard, 1, SIDE_STAGE), false)
  assert.equal(isFinalStage(standard, 3, 'guardian'), false)
  assert.deepEqual(nextStage(standard, 1, 'skirmish'), { floor: 1, stage: 'guardian' })
  assert.deepEqual(nextStage(standard, 1, 'guardian'), { floor: 2, stage: 'skirmish' })
  assert.deepEqual(nextStage(standard, 4, 'skirmish'), { floor: 4, stage: 'guardian' })
  assert.equal(nextStage(standard, 4, 'guardian'), null)
  assert.equal(nextStage(standard, 9, 'skirmish'), null)
  assert.equal(nextStage(standard, 1, 'camp'), null)
  assert.equal(nextStage(standard, 1, 'side'), null, 'the side branch is not part of the main path')
  assert.deepEqual(sideRoomFor(standard, 1), { floor: 1, stage: 'side' })
  assert.deepEqual(sideRoomFor(standard, 4), { floor: 4, stage: 'side' })
  assert.equal(sideRoomFor(standard, 9), null)
  assert.equal(sideRoomFor(null, 1), null)
  // Single-map scenarios still get both rooms.
  const skirmish = SCENARIOS.find((c) => c.id === 'skirmish')
  assert.deepEqual(stagesFor(skirmish).map((s) => `${s.floor}:${s.stage}`), ['2:skirmish', '2:guardian'])
  assert.equal(isFinalStage(skirmish, 2, 'skirmish'), false)
  assert.equal(isFinalStage(skirmish, 2, 'guardian'), true)
  assert.equal(nextStage(skirmish, 2, 'guardian'), null)
  // The reversed route also runs each map's skirmish before its guardian.
  const descent = SCENARIOS.find((c) => c.id === 'descent')
  assert.deepEqual(stagesFor(descent).map((s) => `${s.floor}:${s.stage}`), ['4:skirmish', '4:guardian', '3:skirmish', '3:guardian', '2:skirmish', '2:guardian', '1:skirmish', '1:guardian'])
  assert.equal(isFinalStage(descent, 1, 'guardian'), true)
  assert.equal(isFinalStage(descent, 4, 'guardian'), false)
  assert.deepEqual(sideRoomFor(descent, 4), { floor: 4, stage: 'side' })
  assert.equal(SIDE_STAGE, 'side')
  // Malformed contracts are handled without throwing.
  assert.deepEqual(stagesFor(null), [])
  assert.equal(stageIndex(null, 1, 'skirmish'), -1)
  assert.equal(isFinalStage(null, 1, 'guardian'), false)
  assert.equal(nextStage(null, 1, 'skirmish'), null)
})
