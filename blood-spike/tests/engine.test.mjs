import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { dirname, join } from 'node:path'
import { Engine, PHASE } from '../web/js/engine.js'
import { botInputs } from '../web/js/bots.js'
import { BLESSINGS, FLOOR_ROSTERS, FLOOR_SKIRMISH_ROSTERS, FLOOR_SIDE_ROSTERS, FLOOR_PICKUP_KINDS, WEAPONS, decodeThirdBlessingPack } from '../web/js/data.js'

const here = dirname(fileURLToPath(import.meta.url))
const wasmPath = join(here, '..', 'web', 'wasm', 'spike.wasm')
const rooms = JSON.parse(readFileSync(join(here, '..', 'web', 'assets', 'rooms', 'rooms.json'), 'utf8')).floors
const shopRoom = JSON.parse(readFileSync(join(here, '..', 'web', 'assets', 'rooms', 'fence.json'), 'utf8'))
const skirmishRooms = JSON.parse(readFileSync(join(here, '..', 'web', 'assets', 'rooms', 'skirmish.json'), 'utf8')).floors
const sideRooms = JSON.parse(readFileSync(join(here, '..', 'web', 'assets', 'rooms', 'side.json'), 'utf8')).floors

async function fresh() {
  const bytes = readFileSync(wasmPath)
  const { instance } = await WebAssembly.instantiate(bytes)
  return new Engine(instance.exports)
}

function emptyRoom(overrides = {}) {
  return { solids: [], covers: [], hazards: [], enemySpawns: [], ...overrides }
}

function input(slots = {}) {
  const arr = new Array(28).fill(0)
  for (const [slot, v] of Object.entries(slots)) {
    const b = Number(slot) * 7
    for (let i = 0; i < 7; i++) arr[b + i] = v[i] ?? 0
  }
  return arr
}

function step(engine, slots = {}, dt = 1 / 60) {
  return engine.tick(input(slots), dt)
}

function equipWeapon(engine, wid, x = 140, y = 138) {
  engine.addPickup(100 + wid, x, y)
  return step(engine, { 0: [0, 0, 0, -1, 0, 0, 1] })
}

// Clear the vault's two rooms (Owlbear, then Griffin) with four bots, then open
// the camp shop with the earned coins. The two vault bosses pay 52 coins, enough
// for any two shop weapons.
async function vaultShop(seed = 0xC0FFEE) {
  const e = await fresh()
  e.init(seed, 0b1111)
  let t = 0
  let room = skirmishRooms.find((r) => r.id === 4)
  let snap = e.configureFloor(4, room, FLOOR_SKIRMISH_ROSTERS[4], [])
  for (let i = 0; i < 60 * 60 && snap.enemiesLeft > 0 && snap.phase === PHASE.FIGHT; i++) {
    snap = e.tick(botInputs(snap, t, room), 1 / 60)
    t += 1 / 60
  }
  assert.equal(snap.enemiesLeft, 0, 'the vault antechamber (Owlbear) should clear')
  assert.equal(snap.cleared, 0, 'the skirmish room does not count map 4')
  room = rooms.find((r) => r.id === 4)
  snap = e.configureFloor(4, room, FLOOR_ROSTERS[4], [])
  for (let i = 0; i < 60 * 60 && snap.enemiesLeft > 0 && snap.phase === PHASE.FIGHT; i++) {
    snap = e.tick(botInputs(snap, t, room), 1 / 60)
    t += 1 / 60
  }
  assert.equal(snap.enemiesLeft, 0, 'the vault guardian (Griffin) should clear')
  assert.equal(snap.cleared, 1, 'the guardian room counts map 4')
  snap = e.configureFloor(4, shopRoom, [], [])
  return { e, snap, coinsBefore: snap.coins }
}

// ---------------------------------------------------------------------------
// Setup, movement, bullets
// ---------------------------------------------------------------------------

test('initial state: four slots, fixed heroes, no curses, floor one', async () => {
  const e = await fresh()
  e.init(123, 0b1111)
  const snap = e.configureFloor(1, emptyRoom(), [1], [])
  assert.equal(snap.phase, PHASE.FIGHT)
  assert.equal(snap.floor, 1)
  assert.equal(snap.enemiesLeft, 1)
  assert.equal(snap.players.length, 4)
  assert.deepEqual(snap.players.map((p) => p.weaponId), [1, 2, 3, 4])
  assert.deepEqual(snap.players.map((p) => p.abilityId), [1, 2, 3, 4])
  assert.ok(snap.players.every((p) => p.active && p.hp === 3))
  assert.equal(snap.players[0].curse, 0)
  assert.equal(snap.pickups.length, 0)
  assert.equal(snap.covers.length, 0)
})

test('spike_set_hero gives a slot any guild hero and keeps that kit across maps', async () => {
  const e = await fresh()
  e.init(321, 0b1111)
  // P1 chooses Biscuit (hero index 2: Bone Thrower + Bark); P3 is now free to
  // take Whiskers (hero index 0). JS enforces the unique-hero swap; Blood just
  // applies each slot's chosen kit.
  assert.equal(e.setHero(0, 2), true)
  assert.equal(e.setHero(2, 0), true)
  let snap = e.configureFloor(1, emptyRoom(), [1], [])
  assert.deepEqual(snap.players.map((p) => p.weaponId), [3, 2, 1, 4])
  assert.deepEqual(snap.players.map((p) => p.abilityId), [3, 2, 1, 4])
  // A map change (including starting deep on the ruins map) preserves the kit.
  snap = e.configureFloor(3, emptyRoom(), [], [])
  assert.equal(snap.floor, 3)
  assert.deepEqual(snap.players.map((p) => p.weaponId), [3, 2, 1, 4])
  assert.deepEqual(snap.players.map((p) => p.abilityId), [3, 2, 1, 4])
  // Invalid heroes/slots and inactive slots are refused.
  assert.equal(e.setHero(0, 8), false)
  assert.equal(e.setHero(4, 0), false)
  const e2 = await fresh()
  e2.init(1, 0b0001)
  assert.equal(e2.setHero(3, 2), false, 'inactive slots cannot be assigned a hero')
  assert.equal(e2.setHero(0, 2), true)

  // v0.15: the full eight-hero roster maps onto the four starters and
  // abilities 1-8.
  const e3 = await fresh()
  e3.init(5, 0b1111)
  for (const [slot, hero] of [[0, 4], [1, 5], [2, 6], [3, 7]]) assert.equal(e3.setHero(slot, hero), true)
  const s3 = e3.configureFloor(1, emptyRoom(), [1], [])
  assert.deepEqual(s3.players.map((p) => p.weaponId), [1, 2, 3, 4])
  assert.deepEqual(s3.players.map((p) => p.abilityId), [5, 6, 7, 8])
})

test('spike_add_coins carries guild-purse coins into the tin without counting as earned', async () => {
  const e = await fresh()
  e.init(11, 0b0001)
  assert.equal(e.addCoins(40), 40)
  let snap = e.configureFloor(1, emptyRoom(), [], [])
  assert.equal(snap.coins, 40, 'the guild purse starts the contract in the shared tin')
  assert.equal(e.runStats().coinsEarned, 0, 'the purse bonus is not kill/crate earnings')
  assert.equal(e.addCoins(99999), 9999, 'a single bonus is capped')
  assert.equal(e.snapshot().coins, 10039)
  snap = e.configureFloor(2, emptyRoom(), [], [])
  assert.equal(snap.coins, 10039, 'coins carry across maps')
})

test('movement, aiming and firing hurt an enemy and award kill coins', async () => {
  const e = await fresh()
  e.init(7, 0b0001)
  // Enemy within aggro range and clear LOS, straight above the player.
  let snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[140, 104]] }), [1], [])
  assert.equal(snap.enemies.length, 1)
  assert.equal(snap.enemies[0].aggro, false)
  for (let i = 0; i < 180 && snap.enemiesLeft > 0; i++) {
    snap = step(e, { 0: [0, 0, 0, -1, 1, 0] })
  }
  assert.equal(snap.phase, PHASE.FIGHT, 'clearing a room never jumps into a shop or overlay')
  assert.equal(snap.enemiesLeft, 0)
  assert.equal(snap.kills, 1)
  assert.equal(snap.coins, 3)
  assert.ok(snap.players[0].hp > 0, 'the goblin should be dead before it can finish the player')
  assert.equal(snap.cleared, 1, 'clearing a combat map counts the floor')
  assert.equal(snap.roomCleared, true)
  const st = e.runStats()
  assert.equal(st.players[0].kills, 1)
  assert.ok(st.players[0].damageDealt > 0)
})

test('a solid blocks player movement and player bullets', async () => {
  const e = await fresh()
  e.init(9, 0b0001)
  let snap = e.configureFloor(1, emptyRoom({
    solids: [[130, 90, 20, 40]],
    enemySpawns: [[140, 60]],
  }), [1], [])
  // Player 0 spawns at 140,138; wall at y=90..130 directly above.
  for (let i = 0; i < 90; i++) snap = step(e, { 0: [0, -1, 0, -1, 1, 0] })
  assert.ok(snap.players[0].y >= 128.5, `player should stop at the wall (y=${snap.players[0].y})`)
  assert.equal(snap.enemies[0].aggro, false, 'enemy should not notice through the wall')
  assert.equal(snap.enemies[0].hp, snap.enemies[0].maxHp, 'bullets should not pass through the wall')
})

test('proximity and LOS pull aggro; aggro is sticky until the room clears', async () => {
  const e = await fresh()
  // Far enemy: outside the goblin's 76px leash, no wall.
  e.init(11, 0b0001)
  let snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[140, 54]] }), [1], [])
  for (let i = 0; i < 20; i++) snap = step(e, { 0: [0, 0, 0, -1, 0, 0] })
  assert.equal(snap.enemies[0].aggro, false, 'proximity is required to pull aggro')

  // Behind a wall, inside the leash: still no aggro.
  e.init(11, 0b0001)
  snap = e.configureFloor(1, emptyRoom({
    solids: [[120, 100, 40, 16]],
    enemySpawns: [[140, 80]],
  }), [1], [])
  for (let i = 0; i < 30; i++) snap = step(e, { 0: [0, 0, 0, -1, 0, 0] })
  assert.equal(snap.enemies[0].aggro, false, 'line of sight is required to pull aggro')

  // Clear line and close: it notices, then stays aggro even after we walk away.
  e.init(11, 0b0001)
  snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[140, 90]] }), [1], [])
  snap = step(e, { 0: [0, 0, 0, -1, 0, 0] })
  assert.equal(snap.enemies[0].aggro, true)
  for (let i = 0; i < 180; i++) snap = step(e, { 0: [1, 0, 0, -1, 0, 0] })
  assert.ok(snap.players[0].x > 200, 'player should have run away')
  assert.equal(snap.enemies[0].aggro, true, 'aggro is sticky until the room clears')
  assert.equal(snap.phase, PHASE.FIGHT)
})

test('ranged enemies need LOS, then fire aimed bullets; melee enemies close in', async () => {
  const e = await fresh()
  e.init(21, 0b0001)
  let snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[140, 86]] }), [2], [])
  let sawEnemyBullet = false
  for (let i = 0; i < 360; i++) {
    snap = step(e, { 0: [0, 0, 0, -1, 0, 0] })
    if (snap.bullets.some((b) => b.owner >= 100)) sawEnemyBullet = true
    if (snap.phase !== PHASE.FIGHT) break
  }
  assert.equal(sawEnemyBullet, true, 'the imp should fire aimed bullets once it has LOS')
  assert.ok(snap.players[0].hp < 3 || snap.phase === PHASE.END, 'enemy bullets should hurt the idle player')

  e.init(22, 0b0001)
  snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[140, 114]] }), [1], [])
  for (let i = 0; i < 90; i++) snap = step(e, { 0: [0, 0, 0, -1, 0, 0] })
  assert.ok(snap.enemies[0].hp === snap.enemies[0].maxHp, 'no shots were fired in this run')
  assert.ok(snap.players[0].hp < 3, 'the goblin should reach and hit the idle player')
})

test('spread shooters fire a fan (mild bullet hell)', async () => {
  const e = await fresh()
  e.init(33, 0b0001)
  let snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[160, 80]] }), [6], [])
  let maxEnemyBullets = 0
  for (let i = 0; i < 300; i++) {
    snap = step(e, { 0: [0, 0, 0, -1, 0, 0] })
    maxEnemyBullets = Math.max(maxEnemyBullets, snap.bullets.filter((b) => b.owner >= 100).length)
    if (snap.phase !== PHASE.FIGHT) break
  }
  assert.ok(maxEnemyBullets >= 3, `orc shaman should fire a fan, saw ${maxEnemyBullets}`)
})

// ---------------------------------------------------------------------------
// Terrain, hazards, abilities
// ---------------------------------------------------------------------------

test('destructible cover blocks bullets, breaks, gives coins and may drop a weapon', async () => {
  const e = await fresh()
  e.init(41, 0b0001)
  let snap = e.configureFloor(1, emptyRoom({
    covers: [[132, 108, 16, 16, 1]],
    enemySpawns: [[140, 50]],
  }), [1], [])
  for (let i = 0; i < 90; i++) snap = step(e, { 0: [0, 0, 0, -1, 1, 0] })
  assert.equal(snap.covers.length, 0, 'the crate should break')
  assert.ok(snap.coins >= 2, 'breaking cover gives coins')
  assert.equal(snap.phase, PHASE.FIGHT)
})

test('hazards: spikes hurt and mire slows', async () => {
  const e = await fresh()
  e.init(51, 0b0001)
  let snap = e.configureFloor(1, emptyRoom({
    hazards: [[134, 132, 24, 16, 0]],
    enemySpawns: [[40, 40]],
  }), [1], [])
  for (let i = 0; i < 240; i++) snap = step(e, { 0: [0, 0, 0, -1, 0, 0] })
  assert.ok(snap.players[0].hp < 3, 'spikes should hurt a player standing in them')

  const e2 = await fresh()
  e2.init(52, 0b0001)
  let a = e2.configureFloor(1, emptyRoom({ enemySpawns: [[40, 40]] }), [1], [])
  for (let i = 0; i < 60; i++) a = step(e2, { 0: [1, 0, 0, -1, 0, 0] })
  const freeDist = a.players[0].x - 140
  e2.init(53, 0b0001)
  let b = e2.configureFloor(1, emptyRoom({
    hazards: [[136, 130, 40, 16, 1]],
    enemySpawns: [[40, 40]],
  }), [1], [])
  for (let i = 0; i < 60; i++) b = step(e2, { 0: [1, 0, 0, -1, 0, 0] })
  const mireDist = b.players[0].x - 140
  assert.ok(mireDist < freeDist * 0.8, `mire should slow movement (${mireDist} vs ${freeDist})`)
})

test('Pounce dashes and grants brief invulnerability', async () => {
  const e = await fresh()
  e.init(61, 0b0001)
  let snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[40, 40]] }), [1], [])
  const x0 = snap.players[0].x
  snap = step(e, { 0: [0, 0, 1, 0, 0, 1] })
  assert.ok(snap.players[0].x > x0 + 20, 'Pounce should dash toward the aim direction')
  assert.ok(snap.players[0].invulnT > 0.2)
  assert.ok(snap.players[0].abilityCd > 4)
  assert.equal(e.runStats().players[0].abilitiesUsed, 1)
})

test('Hairball fires a five-shot fan; Zoomies boosts stats', async () => {
  const e = await fresh()
  e.init(62, 0b0010)
  let snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[40, 40]] }), [1], [])
  snap = step(e, { 1: [0, 0, 1, 0, 0, 1] })
  assert.ok(snap.bullets.filter((b) => b.owner === 1).length >= 5, 'Hairball should fire 5 bullets')

  const e2 = await fresh()
  e2.init(63, 0b1000)
  let s2 = e2.configureFloor(1, emptyRoom({ enemySpawns: [[40, 40]] }), [1], [])
  s2 = step(e2, { 3: [0, 0, 1, 0, 0, 1] })
  assert.ok(s2.players[3].zoomiesT > 2.5)
})

test('Bark applies 50% friendly fire and self damage with a shockwave', async () => {
  const e = await fresh()
  e.init(64, 0b0101) // P1 and P3 active; P3 is Biscuit (Bark)
  let snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[40, 40]] }), [1], [])
  snap = step(e, { 2: [0, 0, 1, 0, 0, 1] })
  assert.equal(snap.players[2].hp, 2, 'Bark hurts its owner by 1')
  assert.equal(snap.players[0].hp, 2, 'P1 is inside the shockwave and takes 50%')
  assert.ok(snap.players[2].abilityCd > 4)
})

test('Snipe fires one fast 3-damage bolt that pierces 2 enemies (Pickle)', async () => {
  const e = await fresh()
  e.init(65, 0b0001)
  assert.equal(e.setHero(0, 4), true)
  let snap = e.configureFloor(1, emptyRoom({
    playerSpawns: [[140, 138]],
    enemySpawns: [[190, 138], [220, 138], [250, 138]],
  }), [8, 8, 8], [])
  snap = step(e, { 0: [0, 0, 1, 0, 0, 1] })
  assert.equal(snap.players[0].abilityId, 5)
  assert.ok(Math.abs(snap.players[0].abilityCd - 5) < 0.001, 'Snipe cooldown is 5s')
  assert.equal(snap.bullets.filter((b) => b.owner === 0).length, 1, 'Snipe fires exactly one bolt')
  for (let i = 0; i < 40; i++) snap = step(e, { 0: [0, 0, 1, 0, 0, 0] })
  const slimes = snap.enemies.filter((en) => en.kind === 8)
  assert.equal(slimes.length, 3)
  assert.equal(slimes[0].hp, 2, 'the first slime takes 3 damage')
  assert.equal(slimes[1].hp, 2, 'the bolt pierces the second slime')
  assert.equal(slimes[2].hp, 5, 'the bolt stops after two enemies')
})

test('First Aid heals self 2 and nearby living guildmates 1, not distant ones (Tofu)', async () => {
  const e = await fresh()
  e.init(66, 0b1111)
  assert.equal(e.setHero(0, 5), true)
  // Spikes drop P1, P2 and P3 to 1 heart; P4 stays at full health.
  let snap = e.configureFloor(1, emptyRoom({
    playerSpawns: [[136, 138], [146, 138], [154, 138], [280, 60]],
    hazards: [[130, 132, 32, 16, 0]],
  }), [], [])
  for (let i = 0; i < 240 && (snap.players[0].hp > 1 || snap.players[1].hp > 1 || snap.players[2].hp > 1); i++) snap = step(e, {})
  assert.equal(snap.players[0].hp, 1)
  assert.equal(snap.players[1].hp, 1)
  assert.equal(snap.players[2].hp, 1)
  assert.equal(snap.players[3].hp, 3)
  // Leave the spikes: P1/P2 together, P3 far away, P4 still at full health.
  snap = e.configureFloor(1, emptyRoom({
    playerSpawns: [[140, 138], [190, 138], [280, 120], [285, 60]],
  }), [], [])
  snap = step(e, { 0: [0, 0, 1, 0, 0, 1] })
  assert.equal(snap.players[0].abilityId, 6)
  assert.equal(snap.players[0].hp, 3, 'Tofu heals herself 2 hearts')
  assert.equal(snap.players[1].hp, 2, 'a guildmate within 70px heals 1')
  assert.equal(snap.players[2].hp, 1, 'a guildmate beyond 70px is not healed')
  assert.equal(snap.players[3].hp, 3, 'full-health guildmates cap at max HP')
  assert.ok(Math.abs(snap.players[0].abilityCd - 8) < 0.001, 'First Aid cooldown is 8s')
})

test('Watchdog shields the watcher and nearby guildmates and stings nearby enemies (Bramble)', async () => {
  const e = await fresh()
  e.init(67, 0b0111)
  assert.equal(e.setHero(0, 6), true)
  let snap = e.configureFloor(1, emptyRoom({
    playerSpawns: [[140, 138], [180, 138], [260, 100]],
    enemySpawns: [[162, 138]],
  }), [1], [])
  snap = step(e, { 0: [0, 0, 1, 0, 0, 1] })
  assert.equal(snap.players[0].abilityId, 7)
  assert.equal(snap.players[0].shield, 1, 'Bramble gains a shield')
  assert.equal(snap.players[1].shield, 1, 'a guildmate within 64px gains a shield')
  assert.equal(snap.players[2].shield, 0, 'a distant guildmate gets no shield')
  assert.equal(snap.players[0].hp, 3, 'no self damage')
  assert.equal(snap.players[1].hp, 3, 'no friendly fire')
  assert.equal(snap.enemies.length, 1)
  assert.equal(snap.enemies[0].hp, snap.enemies[0].maxHp - 1, 'a nearby enemy takes 1 damage')
  assert.ok(Math.abs(snap.players[0].abilityCd - 8) < 0.001, 'Watchdog cooldown is 8s')
})

test('Tail Spin throws a ring of eight pellets that hit enemies all around (Pepper)', async () => {
  const e = await fresh()
  e.init(68, 0b0001)
  assert.equal(e.setHero(0, 7), true)
  let snap = e.configureFloor(1, emptyRoom({
    playerSpawns: [[140, 110]],
    enemySpawns: [[100, 110], [180, 110], [140, 80], [140, 140]],
  }), [8, 8, 8, 8], [])
  snap = step(e, { 0: [0, 0, 1, 0, 0, 1] })
  assert.equal(snap.players[0].abilityId, 8)
  assert.equal(snap.bullets.filter((b) => b.owner === 0).length, 8, 'Tail Spin fires eight pellets')
  assert.ok(Math.abs(snap.players[0].abilityCd - 6) < 0.001, 'Tail Spin cooldown is 6s')
  for (let i = 0; i < 24; i++) snap = step(e, {})
  assert.equal(snap.enemies.length, 4)
  assert.ok(snap.enemies.every((en) => en.hp === en.maxHp - 1), `all four slimes should take 1, got ${snap.enemies.map((en) => en.hp)}`)
})

// ---------------------------------------------------------------------------
// Deliberate pickups and weapon variety
// ---------------------------------------------------------------------------

test('pickups are deliberate: standing on a curse or weapon drop does not collect it', async () => {
  const e = await fresh()
  e.init(201, 0b0001)
  let snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[40, 40]] }), [1], [])
  e.addPickup(1, 140, 138)
  for (let i = 0; i < 12; i++) snap = step(e, { 0: [0, 0, 0, -1, 0, 0] })
  assert.equal(snap.pickups.length, 1, 'standing on a curse must not auto-collect it')
  assert.equal(snap.players[0].risk, 0)
  snap = step(e, { 0: [0, 0, 0, -1, 0, 0, 1] })
  assert.equal(snap.pickups.length, 0)
  assert.equal(snap.players[0].curse & 1, 1)
  assert.equal(snap.players[0].risk, 2)

  snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[40, 40]] }), [1], [])
  e.addPickup(100 + 11, 140, 138)
  snap = step(e, { 0: [0, 0, 0, -1, 0, 0] })
  assert.equal(snap.players[0].weaponId, 1, 'walking onto a weapon drop does not swap')
  snap = step(e, { 0: [0, 0, 0, -1, 0, 0, 1] })
  assert.equal(snap.players[0].weaponId, 11)

  // Pickup reach is 28px: a press at 24px succeeds, a press at 32px leaves it.
  snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[40, 40]] }), [1], [])
  e.addPickup(2, 164, 138)
  snap = step(e, { 0: [0, 0, 0, -1, 0, 0, 1] })
  assert.equal(snap.pickups.length, 0, 'a press within 28px collects a pickup')
  assert.equal(snap.players[0].curse & 2, 2)

  snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[40, 40]] }), [1], [])
  e.addPickup(2, 172, 138)
  snap = step(e, { 0: [0, 0, 0, -1, 0, 0, 1] })
  assert.equal(snap.pickups.length, 1, 'pickup reach is limited to 28px')
})

test('the floor curse pool spreads all eight curses across maps 2 and 3', () => {
  assert.deepEqual(FLOOR_PICKUP_KINDS, { 1: [1, 2], 2: [7, 8], 3: [3, 4, 5, 6], 4: [1, 2] })
  assert.equal(new Set(Object.values(FLOOR_PICKUP_KINDS).flat()).size, 8, 'every curse kind appears on some map')
  const floor3 = rooms.find((r) => r.id === 3)
  assert.equal(floor3.pickupSpawns.length, 4, 'map 3 needs four pickup spawns for the cursed cache')
})

test('Lead Boots slows movement while carried and is removed at an altar', async () => {
  const e = await fresh()
  e.init(0x1401, 0b0001)
  let snap = e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]], enemySpawns: [[40, 40]] }), [8], [])
  e.addPickup(3, 140, 138)
  snap = step(e, { 0: [0, 0, 0, -1, 0, 0, 1] })
  assert.equal(snap.players[0].curse, 4, 'Lead Boots is curse bit 4')
  assert.equal(snap.players[0].risk, 2)
  snap = e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]], enemySpawns: [[40, 40]] }), [8], [])
  let x0 = snap.players[0].x
  for (let i = 0; i < 30; i++) snap = step(e, { 0: [1, 0, 1, 0, 0, 0] })
  const dxBoots = snap.players[0].x - x0
  assert.ok(dxBoots < 37, `Lead Boots should slow the hero (30 ticks = 0.5s), moved ${dxBoots}`)
  snap = e.configureFloor(1, shopRoom, [], [])
  assert.equal(e.redeem(0, 1), true)
  snap = e.snapshot()
  assert.equal(snap.players[0].curse, 0, 'the altar removes Lead Boots')
  assert.equal(snap.players[0].risk, 0)
  snap = e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]], enemySpawns: [[40, 40]] }), [8], [])
  x0 = snap.players[0].x
  for (let i = 0; i < 30; i++) snap = step(e, { 0: [1, 0, 1, 0, 0, 0] })
  const dxBase = snap.players[0].x - x0
  assert.ok(dxBase > dxBoots + 2.5, `base movement (${dxBase}) should beat Lead Boots (${dxBoots})`)
})

test('Loose Trigger lengthens shot cooldown while carried', async () => {
  async function shots(seed, withCurse) {
    const e = await fresh()
    e.init(seed, 0b0001)
    let snap = e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]], enemySpawns: [[40, 40]] }), [8], [])
    if (withCurse) {
      e.addPickup(4, 140, 138)
      snap = step(e, { 0: [0, 0, 0, -1, 0, 0, 1] })
      assert.equal(snap.players[0].curse, 8, 'Loose Trigger is curse bit 8')
      assert.equal(snap.players[0].risk, 2)
      snap = e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]], enemySpawns: [[40, 40]] }), [8], [])
    }
    // Fire right for 48 ticks (0.8s). Bullets are still alive (life 1.08s).
    for (let i = 0; i < 48; i++) snap = step(e, { 0: [0, 0, 1, 0, 1, 0] })
    return { e, snap, bullets: snap.bullets.filter((b) => b.owner === 0).length }
  }
  const clean = await shots(0x1402, false)
  const cursed = await shots(0x1403, true)
  assert.ok(clean.bullets >= 4, `clean Popper should fire 4 shots in 0.8s, saw ${clean.bullets}`)
  assert.ok(cursed.bullets < clean.bullets, `Loose Trigger should reduce shots in 0.8s (clean ${clean.bullets}, cursed ${cursed.bullets})`)
  const e = cursed.e
  e.configureFloor(1, shopRoom, [], [])
  assert.equal(e.redeem(0, 1), true)
  const snap = e.snapshot()
  assert.equal(snap.players[0].curse, 0, 'the altar removes Loose Trigger')
  assert.equal(snap.players[0].risk, 0)
})

test('altars redeem all eight curses in kind order', async () => {
  const e = await fresh()
  e.init(0x1404, 0b0001)
  let snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[40, 40]] }), [1], [])
  for (const kind of [1, 2, 3, 4, 5, 6, 7, 8]) e.addPickup(kind, 140, 138)
  for (let i = 0; i < 8; i++) snap = step(e, { 0: [0, 0, 0, -1, 0, 0, 1] })
  assert.equal(snap.players[0].curse, 255, 'all eight curses are carried')
  assert.equal(snap.players[0].risk, 16)
  snap = e.configureFloor(1, shopRoom, [], [])
  const expected = [254, 252, 248, 240, 224, 192, 128, 0]
  const risks = [14, 12, 10, 8, 6, 4, 2, 0]
  for (let i = 0; i < 8; i++) {
    assert.equal(e.redeem(0, 1), true, `redemption ${i + 1}`)
    snap = e.snapshot()
    assert.equal(snap.players[0].curse, expected[i], `curse mask after redemption ${i + 1}`)
    assert.equal(snap.players[0].risk, risks[i], `risk after redemption ${i + 1}`)
  }
  assert.equal(e.redeem(0, 1), false, 'no curses left')
})

test('Dull Claws lowers weapon damage by 1 (minimum 1) but not ability damage', async () => {
  const e = await fresh()
  e.init(0x1601, 0b0001)
  assert.equal(e.setHero(0, 2), true) // Biscuit: Bone Thrower (2 dmg) + Bark
  let snap = e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]], enemySpawns: [[190, 138]] }), [8], [])
  e.addPickup(5, 140, 138)
  snap = step(e, { 0: [0, 0, 0, -1, 0, 0, 1] })
  assert.equal(snap.players[0].curse, 16, 'Dull Claws is curse bit 16')
  assert.equal(snap.players[0].risk, 2)
  snap = e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]], enemySpawns: [[190, 138]] }), [8], [])
  for (let i = 0; i < 24; i++) snap = step(e, { 0: [0, 0, 1, 0, i === 0 ? 1 : 0, 0] })
  assert.equal(snap.enemies[0].hp, 4, 'Bone Thrower 2 dmg becomes 1 with Dull Claws')
  // Snipe is ability damage: still 3 even while Dull Claws is carried.
  assert.equal(e.setHero(0, 4), true) // Pickle: Guild Popper + Snipe
  snap = e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]], enemySpawns: [[190, 138]] }), [8], [])
  snap = step(e, { 0: [0, 0, 1, 0, 0, 1] })
  for (let i = 0; i < 30; i++) snap = step(e, { 0: [0, 0, 1, 0, 0, 0] })
  assert.equal(snap.enemies[0].hp, 2, 'Snipe still deals 3 with Dull Claws')
  // A 1-damage weapon cannot go below 1.
  assert.equal(e.setHero(0, 0), true) // Whiskers: Guild Popper (1 dmg)
  snap = e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]], enemySpawns: [[190, 138]] }), [8], [])
  for (let i = 0; i < 24; i++) snap = step(e, { 0: [0, 0, 1, 0, i === 0 ? 1 : 0, 0] })
  assert.equal(snap.enemies[0].hp, 4, 'Guild Popper still deals its minimum 1 damage')
})

test('Short Fuse lengthens ability cooldowns by 35% and redemption restores them', async () => {
  const e = await fresh()
  e.init(0x1602, 0b0001)
  let snap = e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]], enemySpawns: [[40, 40]] }), [8], [])
  e.addPickup(6, 140, 138)
  snap = step(e, { 0: [0, 0, 0, -1, 0, 0, 1] })
  assert.equal(snap.players[0].curse, 32, 'Short Fuse is curse bit 32')
  assert.equal(snap.players[0].risk, 2)
  snap = e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]] }), [], [])
  snap = step(e, { 0: [0, 0, 1, 0, 0, 1] }) // Pounce base 5s
  assert.ok(Math.abs(snap.players[0].abilityCd - 6.75) < 0.001, `Pounce should recharge in 6.75s, got ${snap.players[0].abilityCd}`)
  for (let i = 0; i < 480; i++) snap = step(e, {})
  snap = e.configureFloor(1, shopRoom, [], [])
  assert.equal(e.redeem(0, 1), true)
  snap = e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]] }), [], [])
  snap = step(e, { 0: [0, 0, 1, 0, 0, 1] })
  assert.ok(Math.abs(snap.players[0].abilityCd - 5) < 0.001, `after redemption Pounce returns to 5s, got ${snap.players[0].abilityCd}`)

  // Tofu's First Aid (base 8s) becomes 10.8s under Short Fuse.
  const e2 = await fresh()
  e2.init(0x1603, 0b0001)
  e2.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]], enemySpawns: [[40, 40]] }), [8], [])
  e2.addPickup(6, 140, 138)
  step(e2, { 0: [0, 0, 0, -1, 0, 0, 1] })
  assert.equal(e2.setHero(0, 5), true)
  let s2 = e2.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]] }), [], [])
  s2 = step(e2, { 0: [0, 0, 1, 0, 0, 1] })
  assert.ok(Math.abs(s2.players[0].abilityCd - 10.8) < 0.001, `First Aid should recharge in 10.8s, got ${s2.players[0].abilityCd}`)
})

test('Moth-eaten Purse cuts kill/crate coins by 25% for the whole guild', async () => {
  const e = await fresh()
  e.init(0x1604, 0b0011) // P1 + P2
  let snap = e.configureFloor(1, emptyRoom({
    playerSpawns: [[140, 138], [120, 138]],
    covers: [[132, 106, 16, 16, 1]],
  }), [], [])
  // P2 picks up Moth-eaten Purse at their feet; P1 breaks the crate.
  e.addPickup(7, 120, 138)
  snap = step(e, { 1: [0, 0, 0, -1, 0, 0, 1] })
  assert.equal(snap.players[1].curse, 64, 'Moth-eaten Purse is curse bit 64')
  assert.equal(snap.players[0].risk, 0)
  for (let i = 0; i < 30; i++) snap = step(e, { 0: [0, 0, 0, -1, i === 0 ? 1 : 0, 0] })
  assert.equal(snap.covers.length, 0, 'the crate broke')
  assert.equal(snap.coins, 1, 'a 2-coin crate pays 1 while a guildmate carries the purse')
  assert.equal(e.runStats().coinsEarned, 1)
  assert.equal(e.addCoins(40), 40, 'the guild purse/field advance is not cut')
  assert.equal(e.snapshot().coins, 41)
})

test('Butterfingers shortens pickup reach by 12px while carried', async () => {
  const e = await fresh()
  e.init(0x1605, 0b0001)
  let snap = e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]] }), [], [])
  e.addPickup(8, 140, 138)
  snap = step(e, { 0: [0, 0, 0, -1, 0, 0, 1] })
  assert.equal(snap.players[0].curse, 128, 'Butterfingers is curse bit 128')
  // Base reach is now 16px: a pickup 14px away is taken...
  snap = e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]] }), [], [])
  e.addPickup(2, 154, 138)
  snap = step(e, { 0: [0, 0, 0, -1, 0, 0, 1] })
  assert.equal(snap.pickups.length, 0, 'a pickup at 14px is within the 16px reach')
  assert.equal(snap.players[0].curse & 2, 2)
  // ...but one 18px away is not.
  snap = e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]] }), [], [])
  e.addPickup(1, 158, 138)
  snap = step(e, { 0: [0, 0, 0, -1, 0, 0, 1] })
  assert.equal(snap.pickups.length, 1, 'a pickup at 18px is beyond the 16px reach')
})

test('piercing weapons hit several enemies with one shot', async () => {
  const e = await fresh()
  e.init(202, 0b0001)
  let snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[140, 120], [140, 100]] }), [8, 8], [])
  equipWeapon(e, 3)
  for (let i = 0; i < 30; i++) {
    snap = step(e, { 0: [0, 0, 0, -1, i === 0 ? 1 : 0, 0] })
    if (snap.enemies.every((en) => en.hp < en.maxHp)) break
  }
  assert.ok(snap.enemies.every((en) => en.hp < en.maxHp), 'Bone Thrower should pierce both enemies')
  assert.ok(snap.enemies.every((en) => en.hp === en.maxHp - 2), 'each hit deals 2 damage')
})

test('Big Stick is a melee sweep that hits only enemies in front', async () => {
  const e = await fresh()
  e.init(203, 0b0001)
  let snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[140, 118], [168, 138]] }), [8, 8], [])
  equipWeapon(e, 7)
  snap = step(e, { 0: [0, 0, 0, -1, 1, 0] })
  assert.equal(snap.bullets.filter((b) => b.owner === 0).length, 0, 'melee spawns no projectile')
  assert.ok(snap.enemies[0].hp < snap.enemies[0].maxHp, 'front enemy is hit')
  assert.equal(snap.enemies[1].hp, snap.enemies[1].maxHp, 'enemy to the side is outside the sweep')
})

test('Bubble Wand bubbles bounce off the room edge', async () => {
  const e = await fresh()
  e.init(204, 0b0001)
  e.configureFloor(1, emptyRoom({ playerSpawns: [[40, 80]] }), [], [])
  equipWeapon(e, 8, 40, 80)
  let snap = step(e, { 0: [0, 0, -1, 0, 1, 0] })
  let bounced = false
  for (let i = 0; i < 40; i++) {
    snap = step(e, { 0: [0, 0, -1, 0, 0, 0] })
    if (snap.bullets.some((b) => b.owner === 0 && b.vx > 0)) { bounced = true; break }
  }
  assert.ok(bounced, 'a bubble should reverse off the left room edge')
})

test('Bone-a-rang returns to the thrower', async () => {
  const e = await fresh()
  e.init(205, 0b0001)
  e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]] }), [], [])
  equipWeapon(e, 10)
  let snap = step(e, { 0: [0, 0, 0, -1, 1, 0] })
  let sawReturn = false
  for (let i = 0; i < 90; i++) {
    snap = step(e, { 0: [0, 0, 0, -1, 0, 0] })
    if (snap.bullets.some((b) => b.owner === 0 && b.vy > 0)) sawReturn = true
  }
  assert.ok(sawReturn, 'the bone should turn around and come back')
  assert.equal(snap.bullets.filter((b) => b.owner === 0).length, 0, 'the bone should finish at the thrower')
})

test('Homing Whisker seeks an off-axis enemy', async () => {
  const e = await fresh()
  e.init(206, 0b0001)
  let snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[200, 100]] }), [8], [])
  equipWeapon(e, 11)
  let curved = false
  for (let i = 0; i < 120; i++) {
    snap = step(e, { 0: [0, 0, 0, -1, i === 0 ? 1 : 0, 0] })
    if (snap.bullets.some((b) => b.owner === 0 && b.vx > 0)) curved = true
    if (snap.enemies[0].hp < snap.enemies[0].maxHp) break
  }
  assert.ok(curved, 'the whisker should curve toward the enemy')
  assert.ok(snap.enemies[0].hp < snap.enemies[0].maxHp, 'the whisker should hit the off-axis enemy')
})

test('Fizzbang bursts on impact and damages nearby enemies', async () => {
  const e = await fresh()
  e.init(207, 0b0001)
  let snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[140, 114], [160, 114]] }), [8, 8], [])
  equipWeapon(e, 12)
  for (let i = 0; i < 40; i++) {
    snap = step(e, { 0: [0, 0, 0, -1, i === 0 ? 1 : 0, 0] })
    if (snap.enemies.every((en) => en.hp < en.maxHp)) break
  }
  assert.ok(snap.enemies.every((en) => en.hp < en.maxHp), 'the burst should hurt both enemies')
})

test('Static Yarn arcs to nearby enemies', async () => {
  const e = await fresh()
  e.init(208, 0b0001)
  let snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[140, 114], [152, 114], [164, 114]] }), [8, 8, 8], [])
  equipWeapon(e, 13)
  for (let i = 0; i < 40; i++) {
    snap = step(e, { 0: [0, 0, 0, -1, i === 0 ? 1 : 0, 0] })
    if (snap.enemies.every((en) => en.hp < en.maxHp)) break
  }
  assert.ok(snap.enemies.every((en) => en.hp < en.maxHp), 'the hit should arc to the other two enemies')
})

test('Whisker Storm fans three homing whiskers', async () => {
  const e = await fresh()
  e.init(209, 0b0001)
  let snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[200, 100]] }), [8], [])
  equipWeapon(e, 14)
  snap = step(e, { 0: [0, 0, 0, -1, 1, 0] })
  assert.equal(snap.bullets.filter((b) => b.owner === 0).length, 3, 'Whisker Storm should fire three whiskers')
  let hit = false
  for (let i = 0; i < 180 && !hit; i++) {
    snap = step(e, { 0: [0, 0, 0, -1, 0, 0] })
    if (snap.enemies[0].hp < snap.enemies[0].maxHp) hit = true
  }
  assert.ok(hit, 'at least one whisker should seek and hit the enemy')
})

test('Triple Fang throws three returning bones', async () => {
  const e = await fresh()
  e.init(210, 0b0001)
  e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]] }), [], [])
  equipWeapon(e, 15)
  let snap = step(e, { 0: [0, 0, 0, -1, 1, 0] })
  assert.equal(snap.bullets.filter((b) => b.owner === 0).length, 3, 'Triple Fang should throw three bones')
  let sawReturn = false
  for (let i = 0; i < 140; i++) {
    snap = step(e, { 0: [0, 0, 0, -1, 0, 0] })
    if (snap.bullets.some((b) => b.owner === 0 && b.vy > 0)) sawReturn = true
  }
  assert.ok(sawReturn, 'the bones should turn around and come back')
  assert.equal(snap.bullets.filter((b) => b.owner === 0).length, 0, 'all three bones should finish at the thrower')
})

test('Bubble Bath bounces three bubbles off the room edge', async () => {
  const e = await fresh()
  e.init(211, 0b0001)
  e.configureFloor(1, emptyRoom({ playerSpawns: [[40, 80]] }), [], [])
  equipWeapon(e, 16, 40, 80)
  let snap = step(e, { 0: [0, 0, -1, 0, 1, 0] })
  assert.equal(snap.bullets.filter((b) => b.owner === 0).length, 3, 'Bubble Bath should fire three bubbles')
  let bounced = false
  for (let i = 0; i < 50; i++) {
    snap = step(e, { 0: [0, 0, -1, 0, 0, 0] })
    if (snap.bullets.some((b) => b.owner === 0 && b.vx > 0)) { bounced = true; break }
  }
  assert.ok(bounced, 'a bubble should reverse off the left room edge')
})

test('Sparkler bursts in a fan and hurts nearby enemies', async () => {
  const e = await fresh()
  e.init(212, 0b0001)
  let snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[140, 114], [150, 114]] }), [8, 8], [])
  equipWeapon(e, 17)
  snap = step(e, { 0: [0, 0, 0, -1, 1, 0] })
  assert.equal(snap.bullets.filter((b) => b.owner === 0).length, 3, 'Sparkler should fire three sparks')
  for (let i = 0; i < 60; i++) {
    snap = step(e, { 0: [0, 0, 0, -1, 0, 0] })
    if (snap.enemies.every((en) => en.hp < en.maxHp)) break
  }
  assert.ok(snap.enemies.every((en) => en.hp < en.maxHp), 'the burst should hurt both nearby enemies')
})
test('Bass Cannon is a heavy explosive shot', async () => {
  const e = await fresh()
  e.init(213, 0b0001)
  let snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[140, 114], [160, 114]] }), [8, 8], [])
  equipWeapon(e, 18)
  snap = step(e, { 0: [0, 0, 0, -1, 1, 0] })
  assert.equal(snap.bullets.filter((b) => b.owner === 0).length, 1, 'Bass Cannon fires one heavy shot')
  for (let i = 0; i < 40; i++) {
    snap = step(e, { 0: [0, 0, 0, -1, 0, 0] })
    if (snap.enemies.every((en) => en.hp < en.maxHp)) break
  }
  assert.ok(snap.enemies.every((en) => en.hp < en.maxHp), 'the bass drop should hurt both nearby enemies')
  assert.ok(snap.enemies.every((en) => en.hp <= en.maxHp - 3), 'Bass Cannon deals 3 damage')
})

test('Needle Storm fans three piercing needles', async () => {
  const e = await fresh()
  e.init(214, 0b0001)
  let snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[140, 114], [140, 104], [140, 94]] }), [8, 8, 8], [])
  equipWeapon(e, 19)
  snap = step(e, { 0: [0, 0, 0, -1, 1, 0] })
  assert.equal(snap.bullets.filter((b) => b.owner === 0).length, 3, 'Needle Storm should fire three needles')
  for (let i = 0; i < 60; i++) {
    snap = step(e, { 0: [0, 0, 0, -1, 0, 0] })
    if (snap.enemies.every((en) => en.hp < en.maxHp)) break
  }
  assert.ok(snap.enemies.every((en) => en.hp < en.maxHp), 'each needle should pierce up to three enemies')
})

test('Frying Pan has a longer reach and narrower arc than Big Stick', async () => {
  const e = await fresh()
  e.init(215, 0b0001)
  let snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[140, 95], [140, 83], [170, 138]] }), [8, 8, 8], [])
  equipWeapon(e, 20)
  snap = step(e, { 0: [0, 0, 0, -1, 1, 0] })
  assert.equal(snap.bullets.filter((b) => b.owner === 0).length, 0, 'melee spawns no projectile')
  assert.ok(snap.enemies[0].hp < snap.enemies[0].maxHp, 'enemy at 43px is inside the pan reach')
  assert.equal(snap.enemies[1].hp, snap.enemies[1].maxHp, 'enemy at 55px is beyond the pan reach')
  assert.equal(snap.enemies[2].hp, snap.enemies[2].maxHp, 'enemy to the side is outside the 104-degree arc')
})

test('Dinner Bell throws two returning bells', async () => {
  const e = await fresh()
  e.init(216, 0b0001)
  e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]] }), [], [])
  equipWeapon(e, 21)
  let snap = step(e, { 0: [0, 0, 0, -1, 1, 0] })
  assert.equal(snap.bullets.filter((b) => b.owner === 0).length, 2, 'Dinner Bell should throw two bells')
  let sawReturn = false
  for (let i = 0; i < 180; i++) {
    snap = step(e, { 0: [0, 0, 0, -1, 0, 0] })
    if (snap.bullets.some((b) => b.owner === 0 && b.vy > 0)) sawReturn = true
  }
  assert.ok(sawReturn, 'the bells should turn around and come back')
  assert.equal(snap.bullets.filter((b) => b.owner === 0).length, 0, 'both bells should finish at the thrower')
})


// ---------------------------------------------------------------------------
// Appraiser: draft, shop, floors, stats
// ---------------------------------------------------------------------------

test('blessing altars redeem one curse per use, are reusable, and work for each hero', async () => {
  const e = await fresh()
  e.init(71, 0b0011) // P1 and P2 active
  let snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[40, 40]] }), [1], [])
  // P1 picks up both curses; P2 picks up Haunted Pan Flute only.
  e.addPickup(1, 140, 138)
  e.addPickup(2, 140, 138)
  e.addPickup(1, 180, 138)
  snap = step(e, { 0: [0, 0, 0, -1, 0, 0, 1], 1: [0, 0, 0, -1, 0, 0, 1] })
  snap = step(e, { 0: [0, 0, 0, -1, 0, 0, 1], 1: [0, 0, 0, -1, 0, 0, 1] })
  assert.equal(snap.players[0].curse, 3, 'P1 carries both curses')
  assert.equal(snap.players[0].risk, 4)
  assert.equal(snap.players[1].curse, 1, 'P2 carries Haunted Pan Flute')
  assert.equal(snap.players[1].risk, 2)
  // Step into The Fence's optional camp map; configureFloor prepares the stock/altars.
  snap = e.configureFloor(1, shopRoom, [], [])
  assert.equal(snap.phase, PHASE.FIGHT)
  assert.equal(snap.shopReady, true)
  assert.equal(snap.cleared, 0, 'entering the camp does not count a cleared floor')
  const draft = e.draft()
  assert.equal(draft[0].eligible, true)
  assert.equal(draft[0].risk, 4)
  assert.deepEqual(draft[1].options, draft[0].options, 'all heroes see the same three altars')
  // First use removes only Haunted Pan Flute and 2 risk, and grants a blessing.
  assert.equal(e.redeem(0, 1), true)
  snap = e.snapshot()
  assert.equal(snap.phase, PHASE.FIGHT, 'redeeming does not open an overlay')
  assert.equal(snap.players[0].curse, 2, 'Cursed Mirror remains after the first redemption')
  assert.equal(snap.players[0].risk, 2)
  assert.ok(snap.players[0].blessingPack > 0 || snap.players[0].blessingPack2 > 0 || snap.players[0].blessingPack3 > 0, 'a blessing is recorded in one of the three packs')
  assert.equal(e.draft()[0].eligible, true, 'still cursed, still eligible')
  // The same hero can redeem again at the same reusable altar.
  assert.equal(e.redeem(0, 1), true)
  snap = e.snapshot()
  assert.equal(snap.players[0].curse, 0)
  assert.equal(snap.players[0].risk, 0)
  assert.equal(e.redeem(0, 1), false, 'no curses left for P1')
  // Another hero can use the same altar; altars are shared, not consumed.
  assert.equal(e.redeem(1, 1), true)
  snap = e.snapshot()
  assert.equal(snap.players[1].curse, 0)
  assert.equal(snap.players[1].risk, 0)
  assert.equal(e.redeem(1, 1), false)
  assert.equal(e.draft()[0].eligible, false)
  const st = e.runStats()
  assert.equal(st.players[0].cursePicks, 2)
  assert.equal(st.players[1].cursePicks, 1)
})

test('weapon displays are shared one-copy stock: sold items disappear, any hero can buy the rest', async () => {
  const { e, snap: opened } = await vaultShop(0xC0FFEE)
  assert.ok(opened.coins >= 46, `the vault should cover both displays, have ${opened.coins}`)
  assert.equal(opened.soldMask, 0, 'fresh stock is unsold')
  assert.equal(opened.shop.length, 2)
  assert.ok(opened.shop.every((id) => id >= 5 && id <= 21))
  assert.notEqual(opened.shop[0], opened.shop[1])
  const wid1 = opened.shop[1]
  assert.equal(e.buy(0, 0), true)
  let snap = e.snapshot()
  assert.equal(snap.shop[0], 0, 'the bought display disappears')
  assert.equal(snap.shop[1], wid1, 'the other display remains')
  assert.equal(snap.soldMask, 1)
  assert.equal(e.buy(1, 0), false, 'a sold display cannot be bought by another hero')
  assert.equal(e.buy(0, 0), false, 'a sold display cannot be bought again')
  assert.equal(e.buy(1, 1), true, 'another hero can buy the remaining display')
  snap = e.snapshot()
  assert.equal(snap.shop[0], 0)
  assert.equal(snap.shop[1], 0)
  assert.equal(snap.soldMask, 3, 'both displays are sold')
  assert.equal(snap.players[1].weaponId, wid1)
  assert.equal(e.buy(0, 1), false, 'nothing remains to buy')
  const st = e.runStats()
  assert.equal(st.players[0].weaponsBought, 1)
  assert.equal(st.players[1].weaponsBought, 1)
})

test('no per-hero purchase cap: one hero can buy both displays while coins last', async () => {
  const { e, snap: opened, coinsBefore } = await vaultShop(0xC0FFEE)
  const [wid0, wid1] = opened.shop
  const [price0, price1] = opened.shopPrices
  assert.ok(coinsBefore >= price0 + price1, `need ${price0 + price1} coins for both, have ${coinsBefore}`)
  assert.equal(e.buy(0, 0), true)
  assert.equal(e.buy(0, 1), true, 'the same hero may buy the second display too')
  let snap = e.snapshot()
  assert.equal(snap.players[0].weaponId, wid1)
  assert.equal(snap.coins, coinsBefore - price0 - price1)
  assert.equal(snap.shop[0], 0)
  assert.equal(snap.shop[1], 0)
  assert.equal(snap.soldMask, 3)
  assert.equal(e.runStats().players[0].weaponsBought, 2)
  // Moving to the next floor preserves the hero's weapon and run purchases.
  const next = e.configureFloor(2, emptyRoom({ enemySpawns: [[60, 60]] }), [1], [])
  assert.equal(next.floor, 2)
  assert.equal(next.players[0].weaponId, wid1)
  assert.equal(next.phase, PHASE.FIGHT)
})

test('team wipe ends the run and records individual death causes; hazard kills are reported', async () => {
  const e = await fresh()
  e.init(81, 0b0001)
  let snap = e.configureFloor(1, emptyRoom({
    hazards: [[134, 132, 24, 16, 0]],
    enemySpawns: [[40, 40]],
  }), [1], [])
  for (let i = 0; i < 60 * 12 && snap.phase === PHASE.FIGHT; i++) snap = step(e, { 0: [0, 0, 0, -1, 0, 0] })
  assert.equal(snap.phase, PHASE.END)
  assert.equal(snap.win, false)
  const st = e.runStats()
  assert.equal(st.win, false)
  assert.equal(st.players[0].downs, 1)
  assert.equal(st.players[0].deathCause, 3)
  assert.equal(st.cleared, 0)
  // The end-of-run guard keeps the result stable.
  e.finishRun(false)
  assert.equal(e.runStats().players[0].deathCause, 3)
})

test('friendly fire records the attacker on the death report', async () => {
  const e = await fresh()
  e.init(82, 0b0101) // P1 and P3 (Bark)
  // A hazard drops P1 to 1 hp, then Bark finishes them.
  let snap = e.configureFloor(1, emptyRoom({
    hazards: [[130, 126, 24, 24, 0]],
    enemySpawns: [[40, 40]],
  }), [1], [])
  // P1 starts inside the hazard at 140,138; let spikes down them only to 1 hp.
  // Simpler: let P1 stand in spikes until two hits, then move off and get Barked.
  for (let i = 0; i < 240; i++) {
    snap = step(e, { 0: [0, 0, 0, -1, 0, 0] })
    if (snap.players[0].hp <= 1) break
  }
  // Move P1 out of the hazard, close to P3. P3 used spawn at 120,122; we walk P1 left/up a bit.
  for (let i = 0; i < 40; i++) snap = step(e, { 0: [-0.5, -0.86, 0, -1, 0, 0] })
  // P3 (slot 2) barks near P1.
  snap = step(e, { 2: [0, 0, 1, 0, 0, 1] })
  const st = e.runStats()
  assert.equal(snap.players[0].hp, 0)
  assert.equal(st.players[0].deathCause, 4, 'the death report should name friendly fire')
  assert.equal(st.players[0].deathActor, 3, 'P3 (slot 2) owns the Bark')
})

test('run stats expose per-player time, kills, curses, purchases and abilities', async () => {
  const e = await fresh()
  e.init(91, 0b1111)
  let snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[40, 40]] }), [1], [])
  for (let i = 0; i < 60; i++) snap = step(e, { 0: [0, 0, 0, -1, 0, 0] })
  const st = e.runStats()
  assert.equal(st.players.length, 4)
  assert.ok(st.players[0].timePlayed > 0.8)
  assert.equal(st.players.filter((p) => p.active).length, 4)
  assert.equal(st.floor, 1)
  assert.equal(st.cleared, 0)
})

test('a seeded four-bot demo can clear the whole forest room', async () => {
  const e = await fresh()
  const room = emptyRoom({
    solids: [[90, 70, 20, 20]],
    covers: [[200, 100, 16, 16, 4]],
    enemySpawns: [[80, 50], [200, 60], [140, 40], [240, 50], [110, 70], [160, 70]],
  })
  e.init(0xC0FFEE, 0b1111)
  let snap = e.configureFloor(1, room, [1, 1, 8, 2, 2, 4], [])
  let steps = 0
  while (snap.enemiesLeft > 0 && steps < 60 * 45) {
    snap = e.tick(botInputs(snap, steps / 60, room), 1 / 60)
    steps += 1
  }
  assert.equal(snap.enemiesLeft, 0, `bots should clear the room (${snap.enemiesLeft} left)`)
  assert.equal(snap.phase, PHASE.FIGHT, 'clearing keeps the map open so the guild can walk out')
})

test('the four new heroes clear the sequential vault finale with bots and all four abilities', async () => {
  const e = await fresh()
  e.init(1, 0b1111)
  for (let slot = 0; slot < 4; slot++) assert.equal(e.setHero(slot, 4 + slot), true)
  let snap
  let t = 0
  const roomsToClear = [
    [skirmishRooms.find((r) => r.id === 4), FLOOR_SKIRMISH_ROSTERS[4], 'Owlbear room'],
    [rooms.find((r) => r.id === 4), FLOOR_ROSTERS[4], 'Griffin room'],
  ]
  for (const [room, roster, label] of roomsToClear) {
    snap = e.configureFloor(4, room, roster, [])
    for (let i = 0; i < 60 * 60 && snap.enemiesLeft > 0 && snap.phase === PHASE.FIGHT; i++) {
      snap = e.tick(botInputs(snap, t, room), 1 / 60)
      t += 1 / 60
    }
    assert.equal(snap.enemiesLeft, 0, `the new guild should clear the ${label}`)
    assert.equal(snap.phase, PHASE.FIGHT)
  }
  assert.equal(e.runStats().cleared, 1, 'the two vault rooms count as one map')
  assert.deepEqual(snap.players.map((p) => p.abilityId), [5, 6, 7, 8])
  const st = e.runStats()
  const used = st.players.map((p) => p.abilitiesUsed)
  // Snipe (5), Watchdog (7) and Tail Spin (8) always fire when a target is in range;
  // First Aid (6) only fires when Tofu or an ally is hurt, which this clean run may not need.
  assert.ok(used[0] >= 1 && used[2] >= 1 && used[3] >= 1, `Snipe, Watchdog and Tail Spin should cast, got ${used}`)
  assert.ok(st.players.every((p) => p.downs === 0), 'the bots should keep all four standing on seed 1')
})

test('the four-bot guild clears both rooms on every map, visits or skips The Fence, and finishes all four floors', async () => {
  const e = await fresh()
  const pickupsFor = (room, floor) => {
    const kinds = FLOOR_PICKUP_KINDS[floor] || [1, 2]
    const positions = room.pickupSpawns || [[160, 90], [160, 90]]
    return kinds.map((kind, i) => ({ kind, x: positions[i][0], y: positions[i][1] }))
  }
  const configureCombat = (floor, phase) => {
    const room = phase === 'skirmish' ? skirmishRooms.find((r) => r.id === floor) : rooms.find((r) => r.id === floor)
    const roster = phase === 'skirmish' ? FLOOR_SKIRMISH_ROSTERS[floor] : FLOOR_ROSTERS[floor]
    const pickups = phase === 'skirmish' ? [] : pickupsFor(room, floor)
    return { room, snap: e.configureFloor(floor, room, roster, pickups) }
  }
  const doorGoal = (snap, idx) => {
    const d = snap.doors[idx]
    return { x: d.x + d.w / 2, y: d.y + d.h / 2 }
  }
  const buildPlan = (snap) => {
    const plan = [[], [], [], []]
    const altars = shopRoom.altars || []
    const weapons = shopRoom.weapons || []
    const approachY = shopRoom.weaponApproachY || 107
    for (let i = 0; i < 4; i++) {
      const p = snap.players[i]
      if (!p.active || p.hp <= 0) continue
      const curses = [1, 2, 4, 8, 16, 32, 64, 128].filter((bit) => (p.curse & bit) !== 0).length
      if (curses > 0 && altars.length) {
        const idx = i % altars.length
        let riskAfter = p.risk
        for (let c = 0; c < curses; c++) {
          riskAfter = Math.max(0, riskAfter - 2)
          plan[i].push({ type: 'altar', index: idx, x: altars[idx][0], y: altars[idx][1], done: false, riskAfter })
        }
      }
    }
    // Shared one-copy stock: assign each display to at most one hero while the
    // shared coin tin can pay for it.
    let budget = snap.coins
    const assigned = new Set()
    for (let sIdx = 0; sIdx < 2; sIdx++) {
      const wid = snap.shop[sIdx]
      const price = snap.shopPrices[sIdx]
      if (!wid || price > budget) continue
      let buyer = -1
      for (let i = 0; i < 4; i++) {
        const p = snap.players[i]
        if (!p.active || p.hp <= 0 || assigned.has(i) || p.weaponId === wid) continue
        buyer = i
        break
      }
      if (buyer < 0) continue
      assigned.add(buyer)
      budget -= price
      plan[buyer].push({ type: 'buy', slot: sIdx, x: weapons[sIdx][0], y: approachY, done: false })
    }
    return plan
  }

  e.init(0xC0FFEE, 0b1111)
  let floor = 1
  let phase = 'skirmish'
  let { room, snap } = configureCombat(floor, phase)
  let stage = 'combat'
  let plan = null
  let t = 0
  let guard = 0
  let shopVisits = 0
  let skipped = 0
  let redemptions = 0
  let purchases = 0
  const route = []
  while (guard++ < 60 * 600) {
    if (snap.phase === PHASE.END) break
    if (stage === 'combat') {
      if (snap.enemiesLeft > 0) {
        snap = e.tick(botInputs(snap, t, room), 1 / 60)
        t += 1 / 60
        continue
      }
      if (phase === 'skirmish') {
        const entry = `${floor}:skirmish`
        if (route[route.length - 1] !== entry) route.push(entry)
        assert.equal(snap.cleared, floor - 1, `the map ${floor} skirmish room must not count the map`)
        assert.equal(snap.doors.filter((d) => d.active).length, 2, 'skirmish rooms offer side and guardian exits')
        snap = e.tick(botInputs(snap, t, room, doorGoal(snap, 1)), 1 / 60)
        t += 1 / 60
        if (snap.exitDoor) {
          assert.equal(snap.exitDoor, 2, 'the direct route takes the skirmish room right-hand (guardian) exit')
          phase = 'guardian'
          ;({ room, snap } = configureCombat(floor, phase))
        }
        continue
      }
      const visitShop = floor % 2 === 1
      const targetIdx = visitShop ? 0 : 1
      const routeEntry = `${floor}:${visitShop ? 'shop' : 'skip'}`
      if (route[route.length - 1] !== routeEntry) route.push(routeEntry)
      assert.equal(snap.cleared, floor, 'clearing the guardian room counts the map')
      snap = e.tick(botInputs(snap, t, room, doorGoal(snap, targetIdx)), 1 / 60)
      t += 1 / 60
      if (snap.exitDoor) {
        assert.equal(snap.exitDoor, targetIdx + 1, 'the chosen doorway determines exitDoor')
        if (visitShop) {
          snap = e.configureFloor(floor, shopRoom, [], [])
          assert.equal(snap.shopReady, true)
          assert.equal(snap.cleared, floor, 'the shop does not add a cleared map')
          plan = buildPlan(snap)
          room = shopRoom
          stage = 'shop'
          shopVisits += 1
        } else {
          skipped += 1
          if (floor >= rooms.length) {
            snap = e.finishRun(true)
            break
          }
          floor += 1
          phase = 'skirmish'
          ;({ room, snap } = configureCombat(floor, phase))
        }
      }
      continue
    }
    // The Fence's camp: bots walk to their altars/weapon displays, use them, then leave north.
    const goals = [null, null, null, null]
    for (let i = 0; i < 4; i++) {
      const p = snap.players[i]
      if (!p.active || p.hp <= 0) continue
      let step = plan[i].find((st) => !st.done)
      if (step) {
        if (Math.hypot(p.x - step.x, p.y - step.y) <= 9) {
          let ok = false
          if (step.type === 'altar') { ok = e.redeem(i, step.index + 1); if (ok) redemptions += 1 }
          else { ok = e.buy(i, step.slot); if (ok) purchases += 1 }
          step.done = true
          snap = e.snapshot()
          step = plan[i].find((st) => !st.done)
        }
        if (step) { goals[i] = { x: step.x, y: step.y }; continue }
      }
      const allDone = plan.every((steps, k) => {
        const q = snap.players[k]
        return !q.active || q.hp <= 0 || steps.every((st) => st.done)
      })
      if (!allDone) continue
      const d = snap.doors[0]
      goals[i] = { x: d.x + d.w / 2, y: d.y + d.h / 2 }
    }
    snap = e.tick(botInputs(snap, t, room, goals), 1 / 60)
    t += 1 / 60
    if (snap.exitDoor) {
      assert.equal(snap.exitDoor, 1, 'the camp north gate is the only exit')
      assert.equal(snap.cleared, floor, 'leaving the shop never adds a cleared map')
      if (floor >= rooms.length) {
        snap = e.finishRun(true)
        break
      }
      floor += 1
      phase = 'skirmish'
      ;({ room, snap } = configureCombat(floor, phase))
      stage = 'combat'
    }
  }
  const stats = e.runStats()
  assert.equal(stage, 'combat', 'the run ends in the final guardian room')
  assert.equal(snap.phase, PHASE.END, 'the run should reach the end report')
  assert.equal(stats.cleared, 4, 'four maps cleared, even though eight combat rooms were fought')
  assert.equal(stats.kills, 17, '12 skirmish enemies plus the five guardians should be defeated')
  assert.equal(stats.win, true)
  assert.equal(shopVisits, 2, 'maps 1 and 3 detour through The Fence')
  assert.equal(skipped, 2, 'maps 2 and 4 take the onward door directly')
  assert.deepEqual(route, ['1:skirmish', '1:shop', '2:skirmish', '2:skip', '3:skirmish', '3:shop', '4:skirmish', '4:skip'])
  assert.ok(redemptions >= 1, 'the camp altars should redeem at least one cursed hero')
  assert.ok(purchases >= 1, 'the cart should sell at least one weapon')
})

test('skirmish and side rooms clear without counting a map; guardian rooms count once and camps count nothing', async () => {
  const e = await fresh()
  e.init(77, 0b0001)
  const skirmish = skirmishRooms.find((r) => r.id === 1)
  let snap = e.configureFloor(1, skirmish, [], [])
  snap = step(e, {})
  assert.equal(snap.roomCleared, true, 'the skirmish room opens its exits')
  assert.equal(snap.doors.filter((d) => d.active).length, 2, 'the skirmish room offers a side and a guardian door')
  assert.equal(snap.doors[0].open, true)
  assert.equal(snap.doors[1].open, true)
  assert.equal(snap.cleared, 0, 'a skirmish room does not count toward maps cleared')
  assert.equal(e.runStats().cleared, 0)
  // The optional side room is also a non-counting combat room.
  snap = e.configureFloor(1, sideRooms.find((r) => r.id === 1), [], [])
  snap = step(e, {})
  assert.equal(snap.roomCleared, true, 'the side room opens its exits')
  assert.equal(snap.doors.filter((d) => d.active).length, 2)
  assert.equal(snap.cleared, 0, 'a side room does not count toward maps cleared')
  assert.equal(e.runStats().cleared, 0)
  // The guardian room for the same map counts once.
  snap = e.configureFloor(1, rooms.find((r) => r.id === 1), [], [])
  snap = step(e, {})
  assert.equal(snap.roomCleared, true)
  assert.equal(snap.doors.length, 2)
  assert.equal(snap.cleared, 1, 'the guardian room counts the map')
  assert.equal(e.runStats().cleared, 1)
  // Entering the camp (map kind 1) never adds a cleared map.
  snap = e.configureFloor(1, shopRoom, [], [])
  assert.equal(snap.cleared, 1)
  assert.equal(e.runStats().cleared, 1)
  // A second map counts a second time.
  snap = e.configureFloor(2, rooms.find((r) => r.id === 2), [], [])
  snap = step(e, {})
  assert.equal(snap.cleared, 2)
})

test('skirmish rooms declare a side exit and a guardian exit, no curse pickups, and their stage sets map kind 2', async () => {
  for (const room of skirmishRooms) {
    assert.equal(room.stage, 'skirmish', `room ${room.id} is a skirmish room`)
    assert.equal(room.doors.length, 2, `room ${room.id} has two exits`)
    assert.equal(room.doors[0].to, 'side')
    assert.ok(room.doors[0].x < 120, `room ${room.id} side exit is on the left-hand lane`)
    assert.equal(room.doors[1].to, 'next')
    assert.ok(room.doors[1].x >= 200, `room ${room.id} guardian exit is on the right-hand lane`)
    assert.ok(!room.pickupSpawns || room.pickupSpawns.length === 0, `room ${room.id} has no curse pickups`)
    assert.ok(room.solids.some(([x, y, w, h]) => x === 0 && y === 0 && w === 320 && h === 38), `room ${room.id} has a closed top border`)
  }
  const e = await fresh()
  e.init(5, 0b0001)
  const skirmish = skirmishRooms.find((r) => r.id === 1)
  const snap = e.configureFloor(1, skirmish, FLOOR_SKIRMISH_ROSTERS[1], [])
  assert.equal(snap.enemiesLeft, 4, 'the glade skirmish room spawns four non-boss enemies')
  assert.equal(snap.doors.filter((d) => d.active).length, 2, 'both skirmish exits are active')
  assert.equal(snap.pickups.length, 0, 'curse pickups stay in the guardian room')
  assert.equal(snap.cleared, 0)
})

test('side rooms are optional three-guard treasure rooms with two exits and a guaranteed weapon', async () => {
  for (const room of sideRooms) {
    assert.equal(room.stage, 'side', `room ${room.id} is a side room`)
    assert.equal(room.doors.length, 2, `side room ${room.id} has two exits`)
    assert.equal(room.doors[0].to, 'shop', 'the side room left door leads to The Fence')
    assert.ok(room.doors[0].x < 120)
    assert.equal(room.doors[1].to, 'next', 'the side room right door leads to the guardian')
    assert.ok(room.doors[1].x >= 200)
    assert.equal(room.covers.length, 2, 'the side room guards two crates')
    assert.equal(room.hazards.length, 1, 'the side room keeps one hazard patch')
    assert.deepEqual(room.treasureSpawn, [160, 64], 'the treasure pedestal sits at the centre top')
    assert.ok(!room.pickupSpawns, 'the side room uses a treasure spawn, not curse pickup spawns')
  }
  const e = await fresh()
  e.init(0x51DE, 0b1111)
  const room = sideRooms.find((r) => r.id === 1)
  const wid = 13
  const snap = e.configureFloor(1, room, FLOOR_SIDE_ROSTERS[1], [{ kind: 100 + wid, x: 160, y: 64 }])
  assert.deepEqual(snap.enemies.map((en) => en.kind), [4, 5, 6], 'the glade side room fields its three heavier guards')
  assert.equal(snap.enemiesLeft, 3)
  assert.equal(snap.doors.filter((d) => d.active).length, 2)
  assert.deepEqual(snap.pickups.map((p) => p.kind), [100 + wid], 'the side room holds its weapon pickup')
  assert.equal(snap.cleared, 0, 'entering the side room does not count a map')
  // The pickup is deliberate: stand on it, then press action to swap weapons.
  e.configureFloor(1, room, [], [{ kind: 100 + wid, x: 140, y: 138 }])
  const picked = step(e, { 0: [0, 0, 0, -1, 0, 0, 1] })
  assert.equal(picked.players[0].weaponId, wid, 'the side-room treasure swaps the hero weapon')
  assert.equal(picked.pickups.length, 0, 'the treasure pickup is consumed')
  assert.equal(picked.cleared, 0)
  // With the guards removed the side room opens both exits and still counts nothing.
  const cleared = e.configureFloor(1, room, [], [])
  const after = step(e, {})
  assert.equal(cleared.cleared, 0)
  assert.equal(after.roomCleared, true)
  assert.equal(after.doors.filter((d) => d.active && d.open).length, 2)
  assert.equal(e.runStats().cleared, 0)
})

test('the vault finale is two boss rooms: Owlbear first, then Griffin', async () => {
  const e = await fresh()
  e.init(0x5A17, 0b1111)
  const owlbear = e.configureFloor(4, skirmishRooms.find((r) => r.id === 4), FLOOR_SKIRMISH_ROSTERS[4], [])
  assert.deepEqual(owlbear.enemies.map((en) => en.kind), [11], 'map 4 skirmish room is Owlbear alone')
  assert.equal(owlbear.doors.filter((d) => d.active).length, 2, 'the vault skirmish room offers side and guardian exits')
  const griffin = e.configureFloor(4, rooms.find((r) => r.id === 4), FLOOR_ROSTERS[4], [])
  assert.deepEqual(griffin.enemies.map((en) => en.kind), [12], 'map 4 guardian room is Griffin alone')
  assert.equal(griffin.doors.filter((d) => d.active).length, 2, 'the guardian room offers camp and onward/finish')
})

test('two exits: closed doors block movement, clearing opens both, and the doorway entered sets exitDoor', async () => {
  const e = await fresh()
  const doors = [
    { x: 84, y: 136, w: 28, h: 18, to: 'shop' },
    { x: 208, y: 136, w: 28, h: 18, to: 'next' },
  ]
  e.init(0xBEEF, 0b0001)
  // Enemy still alive: both doors are closed barriers.
  let snap = e.configureFloor(1, emptyRoom({ doors, enemySpawns: [[40, 40]] }), [1], [])
  assert.equal(snap.doors.length, 2)
  assert.equal(snap.doors[0].open, false)
  assert.equal(snap.doors[1].open, false)
  assert.equal(snap.roomCleared, false)
  for (let i = 0; i < 50; i++) snap = step(e, { 0: [-1, 0, -1, 0, 0, 0] })
  assert.ok(snap.players[0].x > 115.5, `the closed left exit should block the hero (x=${snap.players[0].x})`)
  assert.equal(snap.exitDoor, 0)
  assert.equal(snap.cleared, 0)

  // Empty map: clearing opens both doors and counts the floor, without any transition.
  snap = e.configureFloor(1, emptyRoom({ doors }), [], [])
  snap = step(e, {})
  assert.equal(snap.roomCleared, true)
  assert.equal(snap.cleared, 1)
  assert.equal(snap.doors[0].open, true)
  assert.equal(snap.doors[1].open, true)
  assert.equal(snap.exitDoor, 0, 'doors opening does not move the guild')
  assert.equal(snap.phase, PHASE.FIGHT)

  // Stepping into the left doorway selects exit 1 (shop).
  let n = 0
  while (!snap.exitDoor && n++ < 120) snap = step(e, { 0: [-1, 0, -1, 0, 0, 0] })
  assert.equal(snap.exitDoor, 1, 'left doorway is exit 1')

  // Stepping into the right doorway selects exit 2 (onward).
  snap = e.configureFloor(1, emptyRoom({ doors }), [], [])
  snap = step(e, {})
  n = 0
  while (!snap.exitDoor && n++ < 180) snap = step(e, { 0: [1, 0, 1, 0, 0, 0] })
  assert.equal(snap.exitDoor, 2, 'right doorway is exit 2')
})

test('The Fence camp is optional, revives the downed and opens its own exit', async () => {
  const e = await fresh()
  e.init(0xCAFE, 0b0011) // P1 and P2; P2 stays safe while P1 goes down in the spikes
  let snap = e.configureFloor(1, emptyRoom({ hazards: [[134, 132, 24, 16, 0]], enemySpawns: [[40, 40]] }), [1], [])
  for (let i = 0; i < 60 * 12 && snap.players[0].hp > 0; i++) snap = step(e, { 0: [0, 0, 0, -1, 0, 0] })
  assert.equal(snap.players[0].hp, 0)
  assert.equal(snap.phase, PHASE.FIGHT)
  assert.equal(snap.cleared, 0)
  // Enter the camp anyway (the combat room was not cleared in this test).
  snap = e.configureFloor(1, shopRoom, [], [])
  assert.equal(snap.phase, PHASE.FIGHT)
  assert.equal(snap.shopReady, true)
  assert.equal(snap.players[0].hp, 1, 'The Fence revives downed guildmates on entering the camp')
  assert.equal(snap.cleared, 0, 'the shop never counts as a floor')
  assert.equal(snap.doors.filter((d) => d.active).length, 1)
  assert.equal(snap.doors[0].open, false, 'the shop gate opens on the first tick, not before')
  snap = step(e, {})
  assert.equal(snap.doors[0].open, true)
  assert.equal(snap.exitDoor, 0)
  const draft = e.draft()
  assert.equal(draft[0].options.length, 3)
  assert.equal(e.redeem(0, 1), false, 'no curses, nothing to redeem')
  // Skip every altar and cart; walk out through the north gate.
  const goal = { x: snap.doors[0].x + snap.doors[0].w / 2, y: snap.doors[0].y + snap.doors[0].h / 2 }
  let n = 0
  while (!snap.exitDoor && n++ < 240) snap = step(e, { 0: [0, -1, 0, -1, 0, 0], 1: [0, -1, 0, -1, 0, 0] })
  assert.equal(snap.exitDoor, 0, 'walking straight up from the spawn is blocked by the cart; bots/players route around it')
  n = 0
  while (!snap.exitDoor && n++ < 360) {
    snap = e.tick(botInputs(snap, n / 60, shopRoom, [goal, goal, null, null]), 1 / 60)
  }
  assert.equal(snap.exitDoor, 1, 'the camp north gate is exit 1')
  assert.equal(snap.phase, PHASE.FIGHT)
})

test('camp stock, sold displays and altars persist across rooms on one map; re-entry revives and a new map rerolls', async () => {
  const e = await fresh()
  e.init(0xC0DE, 0b0011)
  // First camp on map 1 (as if entered from the side room).
  let snap = e.configureFloor(1, shopRoom, [], [])
  const opts1 = e.draft()[0].options
  const shop1 = [...snap.shop]
  assert.equal(snap.shopReady, true)
  assert.ok(shop1.every((w) => w >= 5 && w <= 21), 'the camp rolls two shop weapons')
  e.addCoins(9999)
  snap = e.snapshot()
  assert.equal(e.buy(0, 0), true, 'P1 buys the first display')
  snap = e.snapshot()
  assert.equal(snap.shop[0], 0, 'the bought display disappears')
  assert.equal(snap.shop[1], shop1[1], 'the other display stays on the cart')
  // Combat rooms between camp visits (side room → guardian) do not lose stock.
  e.configureFloor(1, sideRooms.find((r) => r.id === 1), [], [])
  e.configureFloor(1, rooms.find((r) => r.id === 1), [], [])
  snap = e.configureFloor(1, shopRoom, [], [])
  assert.equal(snap.shopReady, true)
  assert.deepEqual(e.draft()[0].options, opts1, 'the same three altars persist on the same map')
  assert.equal(snap.shop[0], 0, 'the bought display stays sold')
  assert.equal(snap.shop[1], shop1[1], 'the unsold display stays on the cart')
  // Down P1 in a hazard room, then re-enter the same map's camp: revive again,
  // still the same stock.
  snap = e.configureFloor(1, emptyRoom({
    hazards: [[134, 132, 24, 16, 0]],
    enemySpawns: [[40, 40]],
    playerSpawns: [[140, 138], [180, 138], [122, 120], [198, 120]],
  }), [1], [])
  for (let i = 0; i < 60 * 12 && snap.players[0].hp > 0; i++) snap = step(e, { 0: [0, 0, 0, -1, 0, 0] })
  assert.equal(snap.players[0].hp, 0, 'P1 goes down in the hazard room')
  snap = e.configureFloor(1, shopRoom, [], [])
  assert.equal(snap.players[0].hp, 1, 're-entering the camp revives the downed hero')
  assert.deepEqual(e.draft()[0].options, opts1, 'stock and altars still persist after the revive')
  // A different map's camp rolls fresh stock, and sold slots are available again.
  snap = e.configureFloor(2, shopRoom, [], [])
  assert.equal(snap.shopReady, true)
  assert.ok(snap.shop[0] >= 5 && snap.shop[0] <= 21, 'a new map shows a fresh first display')
  assert.ok(snap.shop[1] >= 5 && snap.shop[1] <= 21, 'a new map shows a fresh second display')
  assert.equal(e.runStats().cleared, 0, 'camp visits never count a map')
})

test('Lucky Bell grants two shields and Hawk Eye boosts projectile speed', async () => {
  // Seed 3 offers Lucky Bell (7) at the first altar; seed 5 offers Hawk Eye (8).
  const e1 = await fresh()
  e1.init(3, 0b0001)
  e1.configureFloor(1, emptyRoom(), [1], [])
  e1.addPickup(1, 140, 138)
  step(e1, { 0: [0, 0, 0, -1, 0, 0, 1] })
  e1.configureFloor(1, shopRoom, [], [])
  const opts1 = e1.draft()[0].options
  assert.ok(opts1.includes(7), `expected Lucky Bell in seed 3 altars, got ${opts1}`)
  assert.equal(e1.redeem(0, opts1.indexOf(7) + 1), true)
  let snap = e1.snapshot()
  assert.equal(snap.players[0].shield, 2, 'Lucky Bell grants two shields')
  assert.equal((snap.players[0].blessingPack >>> 24) & 0xf, 1, 'Lucky Bell is recorded in blessing slot 7')

  const e2 = await fresh()
  e2.init(5, 0b0001)
  e2.configureFloor(1, emptyRoom(), [1], [])
  e2.addPickup(1, 140, 138)
  step(e2, { 0: [0, 0, 0, -1, 0, 0, 1] })
  e2.configureFloor(1, shopRoom, [], [])
  const opts2 = e2.draft()[0].options
  assert.ok(opts2.includes(8), `expected Hawk Eye in seed 5 altars, got ${opts2}`)
  assert.equal(e2.redeem(0, opts2.indexOf(8) + 1), true)
  snap = e2.snapshot()
  assert.equal((snap.players[0].blessingPack >>> 28) & 0xf, 1, 'Hawk Eye is recorded in blessing slot 8')
  // Fire the starting Popper: its bullet should be 15% faster (190 -> 218.5).
  e2.configureFloor(2, emptyRoom({ enemySpawns: [[40, 40]] }), [1], [])
  snap = step(e2, { 0: [0, 0, 0, -1, 1, 0] })
  const bullet = snap.bullets.find((b) => b.owner === 0)
  assert.ok(bullet, 'Popper should fire a bullet')
  const speed = Math.hypot(bullet.vx, bullet.vy)
  assert.ok(speed > 216 && speed < 221, `Hawk Eye should raise Popper speed to ~218.5, got ${speed}`)
})

test('Warm Milk heals 2 hearts and Magnet Paws widens pickup reach', async () => {
  // Seed 12 offers Warm Milk (9) at the third altar.
  const e = await fresh()
  e.init(12, 0b0001)
  let snap = e.configureFloor(1, emptyRoom({ hazards: [[134, 132, 24, 16, 0]], enemySpawns: [[40, 40]] }), [1], [])
  e.addPickup(1, 140, 138)
  for (let i = 0; i < 60 * 5 && snap.players[0].hp > 1; i++) snap = step(e, { 0: [0, 0, 0, -1, 0, 0, 1] })
  assert.equal(snap.players[0].curse & 1, 1, 'the curse was picked up')
  assert.ok(snap.players[0].hp <= 1, `Warm Milk needs a damaged hero, hp=${snap.players[0].hp}`)
  snap = e.configureFloor(1, shopRoom, [], [])
  const hpBefore = snap.players[0].hp
  const opts = e.draft()[0].options
  assert.ok(opts.includes(9), `expected Warm Milk in seed 12 altars, got ${opts}`)
  assert.equal(e.redeem(0, opts.indexOf(9) + 1), true)
  snap = e.snapshot()
  assert.equal(snap.players[0].hp, Math.min(hpBefore + 2, snap.players[0].maxHp), 'Warm Milk heals 2 hearts')
  assert.equal(snap.players[0].blessingPack2 & 0xf, 1, 'Warm Milk is recorded in blessing pack 2 slot 9')

  // Seed 4 offers Magnet Paws (10) at the second altar.
  const e2 = await fresh()
  e2.init(4, 0b0001)
  e2.configureFloor(1, emptyRoom(), [1], [])
  e2.addPickup(1, 140, 138)
  step(e2, { 0: [0, 0, 0, -1, 0, 0, 1] })
  e2.configureFloor(1, shopRoom, [], [])
  const opts2 = e2.draft()[0].options
  assert.ok(opts2.includes(10), `expected Magnet Paws in seed 4 altars, got ${opts2}`)
  assert.equal(e2.redeem(0, opts2.indexOf(10) + 1), true)
  let s2 = e2.snapshot()
  assert.equal((s2.players[0].blessingPack2 >>> 4) & 0xf, 1, 'Magnet Paws is recorded in blessing pack 2 slot 10')
  e2.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]], enemySpawns: [[40, 40]] }), [1], [])
  e2.addPickup(2, 172, 138) // 32px from the spawn; base reach is 28px
  s2 = step(e2, { 0: [0, 0, 0, -1, 0, 0, 1] })
  assert.equal(s2.pickups.length, 0, 'Magnet Paws should reach a pickup at 32px')
  assert.equal(s2.players[0].curse & 2, 2, 'the pickup was the Cursed Mirror')
})

test('Fury boosts speed below half health and Glass Cannon trades a heart for damage', async () => {
  // Seed 3 offers Fury (11) at the third altar.
  const e = await fresh()
  e.init(3, 0b0001)
  let snap = e.configureFloor(1, emptyRoom(), [1], [])
  e.addPickup(1, 140, 138)
  step(e, { 0: [0, 0, 0, -1, 0, 0, 1] })
  e.configureFloor(1, shopRoom, [], [])
  const opts = e.draft()[0].options
  assert.ok(opts.includes(11), `expected Fury in seed 3 altars, got ${opts}`)
  assert.equal(e.redeem(0, opts.indexOf(11) + 1), true)
  snap = e.snapshot()
  assert.equal((snap.players[0].blessingPack2 >>> 8) & 0xf, 1, 'Fury is recorded in blessing pack 2 slot 11')
  // Drop below half health in the spikes, then move in an empty room.
  snap = e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]], hazards: [[134, 132, 24, 16, 0]], enemySpawns: [[40, 40]] }), [1], [])
  for (let i = 0; i < 60 * 4 && snap.players[0].hp > 1.5; i++) snap = step(e, {})
  assert.ok(snap.players[0].hp <= 1.5, `Fury should be active below 1.5 hp, got ${snap.players[0].hp}`)
  snap = e.configureFloor(1, emptyRoom({ enemySpawns: [[40, 40]] }), [1], [])
  const x0 = snap.players[0].x
  for (let i = 0; i < 30; i++) snap = step(e, { 0: [-1, 0, 0, -1, 0, 0] })
  const dx = x0 - snap.players[0].x
  assert.ok(dx > 41, `Fury should cover >41px in 0.5s (base 39px), got ${dx}`)

  // Seed 2 offers Glass Cannon (12) at the second altar.
  const e2 = await fresh()
  e2.init(2, 0b0001)
  e2.configureFloor(1, emptyRoom(), [1], [])
  e2.addPickup(1, 140, 138)
  step(e2, { 0: [0, 0, 0, -1, 0, 0, 1] })
  e2.configureFloor(1, shopRoom, [], [])
  const opts2 = e2.draft()[0].options
  assert.ok(opts2.includes(12), `expected Glass Cannon in seed 2 altars, got ${opts2}`)
  assert.equal(e2.redeem(0, opts2.indexOf(12) + 1), true)
  let s2 = e2.snapshot()
  assert.equal((s2.players[0].blessingPack2 >>> 12) & 0xf, 1, 'Glass Cannon is recorded in blessing pack 2 slot 12')
  assert.equal(s2.players[0].maxHp, 2, 'Glass Cannon costs one max heart')
  assert.ok(s2.players[0].hp <= 2, 'current HP is clamped to the new cap')
  s2 = e2.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]], enemySpawns: [[140, 114]] }), [8], [])
  s2 = step(e2, { 0: [0, 0, 0, -1, 1, 0] })
  for (let i = 0; i < 30; i++) {
    s2 = step(e2, { 0: [0, 0, 0, -1, 0, 0] })
    if (s2.enemies[0].hp < s2.enemies[0].maxHp) break
  }
  assert.equal(s2.enemies[0].maxHp - s2.enemies[0].hp, 3, 'Popper (1) + Glass Cannon (2) deals 3 damage')
})

test('the v0.13 weapons enter the shop pool', async () => {
  const seen = new Set()
  for (let seed = 1; seed <= 14; seed++) {
    const e = await fresh()
    e.init(seed, 0b0001)
    e.configureFloor(1, emptyRoom(), [1], [])
    e.configureFloor(1, shopRoom, [], [])
    for (const id of e.snapshot().shop) seen.add(id)
  }
  assert.ok([...seen].some((id) => id >= 18), `expected at least one new weapon in the shop pool, saw ${[...seen].sort((a, b) => a - b)}`)
  assert.ok([...seen].every((id) => id >= 5 && id <= 21), 'shop weapons stay inside the 5..21 pool')
})

test('risk 4 guarantees a rare (4-8) altar option', async () => {
  const e = await fresh()
  e.init(0x1234, 0b0001)
  e.configureFloor(1, emptyRoom({ enemySpawns: [[40, 40]] }), [1], [])
  e.addPickup(1, 140, 138)
  e.addPickup(2, 140, 138)
  let snap = step(e, { 0: [0, 0, 0, -1, 0, 0, 1] })
  snap = step(e, { 0: [0, 0, 0, -1, 0, 0, 1] })
  assert.equal(snap.players[0].risk, 4)
  assert.equal(snap.players[0].curse, 3)
  snap = e.configureFloor(1, shopRoom, [], [])
  const opts = e.draft()[0].options
  assert.ok(opts.some((id) => id >= 4 && id <= 8), `expected a rare option at risk 4, got ${opts}`)
  assert.equal(e.redeem(0, 1), true)
  snap = e.snapshot()
  assert.equal(snap.players[0].curse, 2, 'one redemption removes only Haunted Pan Flute')
  assert.equal(snap.players[0].risk, 2)
  assert.equal(e.redeem(0, 2), true)
  snap = e.snapshot()
  assert.equal(snap.players[0].risk, 0)
  assert.equal(snap.players[0].curse, 0)
})

test('Quick Wit shortens ability recharge, caps at 3 stacks and multiplies with Short Fuse', async () => {
  // Seed 3 offers Quick Wit (13) at the second altar; the risk-8 draft keeps it (7 is rare).
  const e = await fresh()
  e.init(3, 0b0001)
  let snap = e.configureFloor(1, emptyRoom(), [], [])
  for (const kind of [1, 2, 3, 4]) e.addPickup(kind, 140, 138)
  for (let i = 0; i < 4; i++) snap = step(e, { 0: [0, 0, 0, -1, 0, 0, 1] })
  assert.equal(snap.players[0].curse, 15, 'all four curses were picked up')
  assert.equal(snap.players[0].risk, 8)
  snap = e.configureFloor(1, shopRoom, [], [])
  const opts = e.draft()[0].options
  assert.ok(opts.includes(13), `expected Quick Wit in seed 3 altars, got ${opts}`)
  for (let i = 0; i < 4; i++) assert.equal(e.redeem(0, opts.indexOf(13) + 1), true, `Quick Wit redemption ${i + 1}`)
  snap = e.snapshot()
  assert.equal(snap.players[0].curse, 0)
  assert.equal(snap.players[0].risk, 0)
  assert.equal(snap.players[0].blessingPack3 & 0xf, 4, 'Quick Wit stacks live in pack3 slot 13')
  assert.equal(snap.players[0].blessingPack2 & 0xffff, 0, 'the low half of pack2 still holds only 9-12')
  snap = e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]] }), [], [])
  snap = step(e, { 0: [0, 0, 1, 0, 0, 1] }) // Pounce: base 5.0s
  const capped = 5 * (1 - 0.15 * 3)
  assert.ok(Math.abs(snap.players[0].abilityCd - capped) < 0.001, `4th Quick Wit stack is ignored; expected ${capped}, got ${snap.players[0].abilityCd}`)

  // Seed 3, 2 curses: Quick Wit + Short Fuse (curse 6) -> 5.0 * 1.35 * 0.85 = 5.7375s.
  const ew = await fresh()
  ew.init(3, 0b0001)
  let sw = ew.configureFloor(1, emptyRoom(), [], [])
  for (const kind of [1, 6]) ew.addPickup(kind, 140, 138)
  for (let i = 0; i < 2; i++) sw = step(ew, { 0: [0, 0, 0, -1, 0, 0, 1] })
  assert.equal(sw.players[0].curse, 33, 'Haunted Pan Flute + Short Fuse were picked up')
  sw = ew.configureFloor(1, shopRoom, [], [])
  const wopts = ew.draft()[0].options
  assert.ok(wopts.includes(13), `expected Quick Wit in seed 3 altars, got ${wopts}`)
  assert.equal(ew.redeem(0, wopts.indexOf(13) + 1), true)
  sw = ew.snapshot()
  assert.equal(sw.players[0].curse, 32, 'redeeming Quick Wit removes only Haunted Pan Flute')
  assert.equal(sw.players[0].risk, 2)
  assert.equal(sw.players[0].blessingPack3 & 0xf, 1)
  sw = ew.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]] }), [], [])
  sw = step(ew, { 0: [0, 0, 1, 0, 0, 1] })
  const both = 5 * 1.35 * 0.85
  assert.ok(Math.abs(sw.players[0].abilityCd - both) < 0.001, `Short Fuse x Quick Wit should be ${both}, got ${sw.players[0].abilityCd}`)
})

test('Sure Footed ignores mire slows (and stone-shard slows in the engine)', async () => {
  // Seed 3 offers Sure Footed (14) at the second altar.
  const e = await fresh()
  e.init(3, 0b0001)
  let snap = e.configureFloor(1, emptyRoom(), [], [])
  e.addPickup(1, 140, 138)
  snap = step(e, { 0: [0, 0, 0, -1, 0, 0, 1] })
  snap = e.configureFloor(1, shopRoom, [], [])
  const opts = e.draft()[0].options
  assert.ok(opts.includes(14), `expected Sure Footed in seed 3 altars, got ${opts}`)
  assert.equal(e.redeem(0, opts.indexOf(14) + 1), true)
  snap = e.snapshot()
  assert.equal((snap.players[0].blessingPack3 >>> 4) & 0xf, 1, 'Sure Footed is pack3 slot 14')
  // Walk right for 1.0s through mire: 78px at full speed instead of ~48px slowed.
  snap = e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]], hazards: [[136, 130, 40, 16, 1]] }), [1], [])
  for (let i = 0; i < 60; i++) snap = step(e, { 0: [1, 0, 0, -1, 0, 0] })
  const dx = snap.players[0].x - 140
  assert.ok(dx > 70, `Sure Footed should cross mire at full speed, dx=${dx}`)
  // Regression guard: the same mire still slows a hero without the blessing.
  const e2 = await fresh()
  e2.init(3, 0b0001)
  let s2 = e2.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]], hazards: [[136, 130, 40, 16, 1]] }), [1], [])
  for (let i = 0; i < 60; i++) s2 = step(e2, { 0: [1, 0, 0, -1, 0, 0] })
  const baseDx = s2.players[0].x - 140
  assert.ok(baseDx < dx - 15, `mire should still slow an un-blessed hero; base=${baseDx}, Sure Footed=${dx}`)
})

test('Second Helping adds +1 healing per stack to First Aid and the camp revive', async () => {
  // Seed 6 offers Second Helping (15) at the first altar.
  const e = await fresh()
  e.init(6, 0b0011) // P1 (Tofu after setHero) and P2
  let snap = e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]] }), [], [])
  e.addPickup(1, 140, 138)
  snap = step(e, { 0: [0, 0, 0, -1, 0, 0, 1] })
  snap = e.configureFloor(1, shopRoom, [], [])
  const opts = e.draft()[0].options
  assert.ok(opts.includes(15), `expected Second Helping in seed 6 altars, got ${opts}`)
  assert.equal(e.redeem(0, opts.indexOf(15) + 1), true)
  snap = e.snapshot()
  assert.equal((snap.players[0].blessingPack3 >>> 8) & 0xf, 1, 'Second Helping is pack3 slot 15')
  assert.equal(e.setHero(0, 5), true, 'P1 becomes Tofu (First Aid)')
  // Both heroes drop to 1 heart on the spikes, then Tofu casts First Aid.
  snap = e.configureFloor(1, emptyRoom({ playerSpawns: [[136, 138], [146, 138]], hazards: [[130, 132, 30, 16, 0]] }), [], [])
  for (let i = 0; i < 240 && (snap.players[0].hp > 1 || snap.players[1].hp > 1); i++) snap = step(e, {})
  assert.equal(snap.players[0].hp, 1)
  assert.equal(snap.players[1].hp, 1)
  snap = e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138], [190, 138]] }), [], [])
  snap = step(e, { 0: [0, 0, 1, 0, 0, 1] })
  assert.equal(snap.players[1].hp, 3, 'First Aid heals the ally 1 + 1 = 2 hearts (1 -> 3)')
  assert.equal(snap.players[0].hp, 3, 'Tofu heals to full')
  // Camp revive: down P1 on the spikes, then step into the camp.
  snap = e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]], hazards: [[134, 132, 24, 16, 0]] }), [], [])
  for (let i = 0; i < 360 && snap.players[0].hp > 0; i++) snap = step(e, {})
  assert.equal(snap.players[0].hp, 0)
  snap = e.configureFloor(1, shopRoom, [], [])
  assert.equal(snap.players[0].hp, 2, 'camp revive heals 1 + 1 = 2 hearts with Second Helping')
  // Baseline: the same camp revive without Second Helping heals 1 heart.
  const b = await fresh()
  b.init(6, 0b0011)
  let bs = b.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]], hazards: [[134, 132, 24, 16, 0]] }), [], [])
  for (let i = 0; i < 360 && bs.players[0].hp > 0; i++) bs = step(b, {})
  assert.equal(bs.players[0].hp, 0)
  bs = b.configureFloor(1, shopRoom, [], [])
  assert.equal(bs.players[0].hp, 1, 'without Second Helping the camp revive restores 1 heart')
})

test('Nine Lives catches lethal hits, caps at 3 and refills on the next map', async () => {
  // Seed 8 offers Nine Lives (16) at the second altar.
  const e = await fresh()
  e.init(8, 0b0001)
  let snap = e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]] }), [], [])
  for (const kind of [1, 2]) e.addPickup(kind, 140, 138)
  for (let i = 0; i < 2; i++) snap = step(e, { 0: [0, 0, 0, -1, 0, 0, 1] })
  snap = e.configureFloor(1, shopRoom, [], [])
  const opts = e.draft()[0].options
  assert.ok(opts.includes(16), `expected Nine Lives in seed 8 altars, got ${opts}`)
  assert.equal(e.redeem(0, opts.indexOf(16) + 1), true, 'first Nine Lives stack')
  snap = e.snapshot()
  assert.equal((snap.players[0].blessingPack3 >>> 12) & 0xf, 1, 'Nine Lives is pack3 slot 16')
  assert.equal(snap.players[0].lives, 1, 'one stack gives one charge')
  assert.equal(e.redeem(0, opts.indexOf(16) + 1), true, 'second Nine Lives stack')
  snap = e.snapshot()
  assert.equal((snap.players[0].blessingPack3 >>> 12) & 0xf, 2)
  assert.equal(snap.players[0].lives, 2, 'a second stack is usable on the current map')
  assert.equal(snap.players[0].curse, 0)
  // Two lethal spike hits are caught at 1 heart; the third downs the hero.
  snap = e.configureFloor(1, emptyRoom({ playerSpawns: [[140, 138]], hazards: [[134, 132, 24, 16, 0]] }), [], [])
  for (let i = 0; i < 360 && snap.players[0].lives > 0; i++) snap = step(e, {})
  assert.equal(snap.players[0].hp, 1)
  assert.equal(snap.players[0].lives, 0)
  assert.equal(e.runStats().players[0].downs, 0, 'caught lethal hits are not downs')
  assert.equal(snap.phase, PHASE.FIGHT)
  for (let i = 0; i < 360 && snap.players[0].hp > 0; i++) snap = step(e, {})
  assert.equal(snap.players[0].hp, 0)
  assert.equal(e.runStats().players[0].downs, 1, 'the third lethal hit downs the hero')
  // The next map refills both charges.
  snap = e.configureFloor(2, emptyRoom({ playerSpawns: [[140, 138]] }), [], [])
  assert.equal(snap.players[0].lives, 2, 'Nine Lives refills at the start of each map')
})

test('altar pool spans blessings 1..16, packs 13..16 in pack3, and keeps the rare guarantee', async () => {
  const e = await fresh()
  const seen = new Set()
  for (let seed = 1; seed <= 60; seed++) {
    e.init(seed, 0b0001)
    e.configureFloor(1, emptyRoom(), [1], [])
    e.addPickup(1, 140, 138)
    step(e, { 0: [0, 0, 0, -1, 0, 0, 1] })
    e.configureFloor(1, shopRoom, [], [])
    const opts = e.draft()[0].options
    assert.equal(new Set(opts).size, 3, `seed ${seed} offers three distinct options`)
    assert.ok(opts.every((id) => id >= 1 && id <= 16), `seed ${seed} options stay in 1..16: ${opts}`)
    for (const id of opts) seen.add(id)
  }
  assert.deepEqual([...seen].sort((a, b) => a - b), Array.from({ length: 16 }, (_, i) => i + 1), 'the pool covers every blessing 1..16')
  assert.equal(Object.keys(BLESSINGS).length, 16, 'data.js lists all 16 blessings')
  assert.deepEqual(decodeThirdBlessingPack(0x1234), { 13: 4, 14: 3, 15: 2, 16: 1 })
  // Risk 6 still guarantees at least one rare (4-8) option and stays in 1..16.
  for (let seed = 1; seed <= 40; seed++) {
    e.init(seed, 0b0001)
    e.configureFloor(1, emptyRoom(), [1], [])
    for (const kind of [1, 2, 3]) e.addPickup(kind, 140, 138)
    for (let i = 0; i < 3; i++) step(e, { 0: [0, 0, 0, -1, 0, 0, 1] })
    e.configureFloor(1, shopRoom, [], [])
    const opts = e.draft()[0].options
    assert.ok(opts.some((id) => id >= 4 && id <= 8), `seed ${seed}: risk 6 should guarantee a rare option, got ${opts}`)
  }
})
