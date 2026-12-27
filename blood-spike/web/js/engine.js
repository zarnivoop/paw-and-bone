// WASM wrapper for the Paw & Bone / Cursed Relics v0.6 Blood engine.
// All offsets mirror engine/spike.blood; keep this file and the engine in sync.

export const PHASE = { FIGHT: 0, END: 2 }

export const PLAYER_FIELDS = 25
export const PLAYER = {
  X: 0, Y: 1, HP: 2, MAX_HP: 3, AIM_X: 4, AIM_Y: 5, FACE: 6, MOVING: 7,
  ANIM: 8, RISK: 9, CURSE: 10, BLESSING_PACK: 11, ABILITY_CD: 12, ABILITY_PULSE: 13,
  HIT: 14, SHIELD: 15, ACTIVE: 16, WEAPON_ID: 17, ABILITY_ID: 18, ATTACK_T: 19,
  ZOOMIES_T: 20, INVULN_T: 21, MIRROR_T: 22, HAZARD_CD: 23, SLOW_T: 24,
}

export const ENEMY_FIELDS = 20
export const ENEMY = {
  X: 0, Y: 1, HP: 2, MAX_HP: 3, KIND: 4, HIT: 5, ANIM: 6, ACTIVE: 7,
  AGGRO: 8, FACE: 9, ATTACK_T: 10, MOVING: 11,
  PHASE: 12, SHIFT_T: 13, SPECIAL_T: 14, SPECIAL_KIND: 15, SPECIAL_DIR: 16,
  SPECIAL_X: 17, SPECIAL_Y: 18, RADIUS: 19,
}

export const CURSE = { FLUTE: 1, MIRROR: 2, HEAVY: 4, TRIGGER: 8, DULL: 16, FUSE: 32, PURSE: 64, BUTTERFINGERS: 128 }
export const CURSE_CAUSE = { ENEMY_CONTACT: 1, ENEMY_BULLET: 2, HAZARD: 3, FRIENDLY_FIRE: 4, OWN_BARK: 5, MIRROR: 6 }

const HEADER_FIELDS = 16
const PLAYERS_AT = 16
const ENEMIES_AT = 116
const BULLETS_AT = 356
const PICKUPS_AT = 1380
const COVERS_AT = 1412
const MAP_AT = 1468
const DOORS_AT = 1472
const SNAP_FLOATS = 1484
const BULLET_FIELDS = 8
const PICKUP_FIELDS = 4
const COVER_FIELDS = 7
const DRAFT_FLOATS = 24
const STATS_FLOATS = 64

export async function loadEngine(url) {
  const res = await fetch(url)
  if (!res.ok) throw new Error(`Could not download the Blood engine (${res.status}).`)
  const { instance } = await WebAssembly.instantiate(await res.arrayBuffer())
  return new Engine(instance.exports)
}

export class Engine {
  constructor(exports) {
    this.e = exports
    this.stateBytes = this.e.spike_state_bytes() >>> 0
    if (!this.stateBytes) throw new Error('Blood engine reported an empty state.')
    this.G = this.alloc(this.stateBytes)
    this.IN = this.alloc(28 * 4)
    this.OUT = this.alloc(SNAP_FLOATS * 4)
    this.DR = this.alloc(DRAFT_FLOATS * 4)
    this.ST = this.alloc(STATS_FLOATS * 4)
    this.views()
  }

  alloc(bytes) {
    const ptr = this.e.blood_alloc(bytes, 16) >>> 0
    if (!ptr) throw new Error('Blood engine is out of memory.')
    new Uint8Array(this.e.memory.buffer, ptr, bytes).fill(0)
    return ptr
  }

  views() {
    const buf = this.e.memory.buffer
    if (this.buf === buf) return
    this.buf = buf
    this.inputView = new Float32Array(buf, this.IN, 28)
    this.snapView = new Float32Array(buf, this.OUT, SNAP_FLOATS)
    this.draftView = new Float32Array(buf, this.DR, DRAFT_FLOATS)
    this.statsView = new Float32Array(buf, this.ST, STATS_FLOATS)
  }

  init(seed, activeMask) {
    new Uint8Array(this.e.memory.buffer, this.G, this.stateBytes).fill(0)
    this.e.spike_init(this.G, seed >>> 0, activeMask >>> 0)
    return this.snapshot()
  }

  beginFloor(floor) {
    this.e.spike_begin_floor(this.G, floor >>> 0)
    return this.snapshot()
  }

  addSolid(x, y, w, h) { return this.e.spike_add_solid(this.G, x, y, w, h) !== 0 }
  addCover(x, y, w, h, hp) { return this.e.spike_add_cover(this.G, x, y, w, h, hp) !== 0 }
  addHazard(x, y, w, h, kind) { return this.e.spike_add_hazard(this.G, x, y, w, h, kind >>> 0) !== 0 }
  addEnemy(kind, x, y) { return this.e.spike_add_enemy(this.G, kind >>> 0, x, y) !== 0 }
  addPickup(kind, x, y) { return this.e.spike_add_pickup(this.G, kind >>> 0, x, y) !== 0 }
  addDoor(slot, x, y, w, h) { return this.e.spike_add_door(this.G, slot >>> 0, x, y, w, h) !== 0 }
  setMapKind(kind) { return this.e.spike_set_map_kind(this.G, kind >>> 0) !== 0 }
  prepareShop() { return this.e.spike_prepare_shop(this.G) !== 0 }
  redeem(slot, choice) { return this.e.spike_redeem(this.G, slot >>> 0, choice >>> 0) !== 0 }
  setSpawn(slot, x, y) { return this.e.spike_set_spawn(this.G, slot >>> 0, x, y) !== 0 }
  /** Pick a guild hero (0-3) for a joined slot: base weapon + active ability. */
  setHero(slot, hero) { return this.e.spike_set_hero(this.G, slot >>> 0, hero >>> 0) !== 0 }
  /** Add guild-purse coins to the shared tin; returns the amount added. */
  addCoins(amount) { return this.e.spike_add_coins(this.G, amount >>> 0) >>> 0 }

  configureFloor(floor, room, roster, pickups) {
    this.beginFloor(floor)
    const shop = room.kind === 'shop' || room.kind === 'fence'
    for (const [x, y, w, h] of room.solids || []) this.addSolid(x, y, w, h)
    for (const [x, y, w, h, hp] of room.covers || []) this.addCover(x, y, w, h, hp)
    for (const [x, y, w, h, kind] of room.hazards || []) this.addHazard(x, y, w, h, kind)
    const spawns = room.enemySpawns || []
    for (let i = 0; i < roster.length; i++) {
      const sp = spawns[i % Math.max(1, spawns.length)] || [160, 60]
      this.addEnemy(roster[i], sp[0], sp[1])
    }
    for (const p of pickups) this.addPickup(p.kind, p.x, p.y)
    const playerSpawns = room.playerSpawns || []
    for (let i = 0; i < 4; i++) {
      const sp = playerSpawns[i]
      if (!sp) continue
      const sx = Array.isArray(sp) ? sp[0] : sp.x
      const sy = Array.isArray(sp) ? sp[1] : sp.y
      this.setSpawn(i, sx, sy)
    }
    const doors = room.doors || (room.door ? [room.door] : [])
    for (let d = 0; d < doors.length && d < 2; d++) {
      const dr = doors[d]
      this.addDoor(d, dr.x, dr.y, dr.w, dr.h)
    }
    // map kind: 0 = guardian/combat room, 1 = camp, 2 = skirmish room,
    // 3 = optional side/treasure room (2 and 3 clear without counting a map).
    this.setMapKind(shop ? 1 : room.stage === 'skirmish' ? 2 : room.stage === 'side' ? 3 : 0)
    if (shop) this.prepareShop()
    return this.snapshot()
  }

  tick(input, dt) {
    this.views()
    for (let i = 0; i < 28; i++) this.inputView[i] = input[i] ?? 0
    this.e.spike_tick(this.G, this.IN, 28, dt)
    return this.snapshot()
  }

  snapshot() {
    this.views()
    const n = this.e.spike_snapshot(this.G, this.OUT, SNAP_FLOATS) >>> 0
    if (n !== SNAP_FLOATS) throw new Error(`Unexpected snapshot size: ${n}`)
    const f = this.snapView
    const players = []
    for (let i = 0; i < 4; i++) {
      const b = PLAYERS_AT + i * PLAYER_FIELDS
      const curseRaw = f[b + PLAYER.CURSE] | 0
      // Blessings 13-16 and Nine Lives charges are exported separately so the
      // 1,484-float snapshot layout and its exact 24-bit packing stay intact.
      const blessingPack3 = this.e.spike_blessing_hi(this.G, i) >>> 0
      const lives = this.e.spike_lives(this.G, i) >>> 0
      players.push({
        active: f[b + PLAYER.ACTIVE] > 0,
        x: f[b + PLAYER.X], y: f[b + PLAYER.Y],
        hp: f[b + PLAYER.HP], maxHp: f[b + PLAYER.MAX_HP],
        aimX: f[b + PLAYER.AIM_X], aimY: f[b + PLAYER.AIM_Y],
        face: f[b + PLAYER.FACE] | 0, moving: f[b + PLAYER.MOVING] > 0,
        anim: f[b + PLAYER.ANIM], risk: f[b + PLAYER.RISK] | 0,
        curse: curseRaw & 0xff, blessingPack: f[b + PLAYER.BLESSING_PACK] | 0,
        blessingPack2: (curseRaw >>> 8) & 0xffff, blessingPack3, lives,
        abilityCd: f[b + PLAYER.ABILITY_CD], pulse: f[b + PLAYER.ABILITY_PULSE],
        hit: f[b + PLAYER.HIT], shield: f[b + PLAYER.SHIELD] | 0,
        weaponId: f[b + PLAYER.WEAPON_ID] | 0, abilityId: f[b + PLAYER.ABILITY_ID] | 0,
        attackT: f[b + PLAYER.ATTACK_T], zoomiesT: f[b + PLAYER.ZOOMIES_T],
        invulnT: f[b + PLAYER.INVULN_T], mirrorT: f[b + PLAYER.MIRROR_T],
        slowT: f[b + PLAYER.SLOW_T],
      })
    }
    const enemies = []
    for (let i = 0; i < 12; i++) {
      const b = ENEMIES_AT + i * ENEMY_FIELDS
      if (f[b + ENEMY.ACTIVE] === 0) continue
      enemies.push({
        x: f[b + ENEMY.X], y: f[b + ENEMY.Y], hp: f[b + ENEMY.HP],
        maxHp: f[b + ENEMY.MAX_HP], kind: f[b + ENEMY.KIND] | 0,
        hit: f[b + ENEMY.HIT], anim: f[b + ENEMY.ANIM], aggro: f[b + ENEMY.AGGRO] > 0,
        face: f[b + ENEMY.FACE] | 0, attackT: f[b + ENEMY.ATTACK_T], moving: f[b + ENEMY.MOVING] > 0,
        phase: f[b + ENEMY.PHASE] | 0, shiftT: f[b + ENEMY.SHIFT_T],
        specialT: f[b + ENEMY.SPECIAL_T], specialKind: f[b + ENEMY.SPECIAL_KIND] | 0,
        specialDir: f[b + ENEMY.SPECIAL_DIR], specialX: f[b + ENEMY.SPECIAL_X],
        specialY: f[b + ENEMY.SPECIAL_Y], radius: f[b + ENEMY.RADIUS],
      })
    }
    const bullets = []
    const bulletCount = Math.min(f[7] | 0, 128)
    for (let i = 0; i < bulletCount; i++) {
      const b = BULLETS_AT + i * BULLET_FIELDS
      bullets.push({
        x: f[b], y: f[b + 1], vx: f[b + 2], vy: f[b + 3],
        owner: f[b + 4] | 0, radius: f[b + 5],
        sourceKind: f[b + 6] | 0, style: f[b + 7] | 0,
      })
    }
    const pickups = []
    for (let i = 0; i < 8; i++) {
      const b = PICKUPS_AT + i * PICKUP_FIELDS
      if (f[b + 3] === 0) continue
      pickups.push({ x: f[b], y: f[b + 1], kind: f[b + 2] | 0 })
    }
    const covers = []
    for (let i = 0; i < 8; i++) {
      const b = COVERS_AT + i * COVER_FIELDS
      if (f[b + 6] === 0) continue
      covers.push({
        x: f[b], y: f[b + 1], w: f[b + 2], h: f[b + 3],
        hp: f[b + 4], maxHp: f[b + 5],
      })
    }
    const doors = []
    for (let d = 0; d < 2; d++) {
      const b = DOORS_AT + d * 6
      doors.push({
        x: f[b], y: f[b + 1], w: f[b + 2], h: f[b + 3],
        open: f[b + 4] > 0, active: f[b + 5] > 0,
      })
    }
    return {
      phase: f[0] | 0, time: f[1], enemiesLeft: f[2] | 0, kills: f[3] | 0,
      activeMask: f[4] | 0, win: f[5] > 0,
      floor: f[8] | 0, coins: f[9] | 0, shop: [f[10] | 0, f[11] | 0],
      shopPrices: [f[12] | 0, f[13] | 0], soldMask: f[14] | 0, cleared: f[15] | 0,
      mapKind: f[MAP_AT] | 0, roomCleared: f[MAP_AT + 1] > 0,
      exitDoor: f[MAP_AT + 2] | 0, shopReady: f[MAP_AT + 3] > 0,
      doors,
      players, enemies, bullets, pickups, covers,
    }
  }

  draft() {
    this.views()
    const n = this.e.spike_draft(this.G, this.DR, DRAFT_FLOATS) >>> 0
    if (n !== DRAFT_FLOATS) throw new Error(`Unexpected draft size: ${n}`)
    const d = this.draftView
    return [0, 1, 2, 3].map((i) => {
      const b = i * 6
      return {
        eligible: d[b] > 0, risk: d[b + 1] | 0,
        options: [d[b + 2] | 0, d[b + 3] | 0, d[b + 4] | 0],
        pick: d[b + 5] | 0,
      }
    })
  }

  buy(slot, shopSlot) { return this.e.spike_buy(this.G, slot >>> 0, shopSlot >>> 0) !== 0 }
  finish(win) { this.e.spike_finish(this.G, win ? 1 : 0) }
  finishRun(win) { this.finish(win); return this.snapshot() }

  runStats() {
    this.views()
    const n = this.e.spike_run_stats(this.G, this.ST, STATS_FLOATS) >>> 0
    if (n !== STATS_FLOATS) throw new Error(`Unexpected stats size: ${n}`)
    const s = this.statsView
    const players = []
    for (let i = 0; i < 4; i++) {
      const b = HEADER_FIELDS + i * 12
      players.push({
        active: s[b] > 0, kills: s[b + 1] | 0, cursePicks: s[b + 2] | 0,
        weaponsBought: s[b + 3] | 0, downs: s[b + 4] | 0,
        deathCause: s[b + 5] | 0, deathActor: s[b + 6] | 0,
        timePlayed: s[b + 7], damageDealt: s[b + 8],
        downFloor: s[b + 9] | 0, abilitiesUsed: s[b + 10] | 0,
      })
    }
    return {
      floor: s[0] | 0, cleared: s[1] | 0, time: s[2], kills: s[3] | 0,
      coins: s[4] | 0, win: s[5] > 0, activeMask: s[6] | 0, coinsEarned: s[7] | 0,
      players,
    }
  }
}
