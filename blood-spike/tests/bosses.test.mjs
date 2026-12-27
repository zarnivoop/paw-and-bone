// Multi-phase boss tests: phase gates, invulnerable shift beats, signature
// attacks, distinct bullet styles, Boss HUD metadata and the Basilisk's slow.
import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync, existsSync } from 'node:fs'
import { Engine, PHASE } from '../web/js/engine.js'
import { botInputs } from '../web/js/bots.js'
import { BOSS_INFO, FLOOR_BOSSES, bossPhaseBounds } from '../web/js/data.js'

const wasmBytes = readFileSync(new URL('../web/wasm/spike.wasm', import.meta.url))
const enemyMeta = JSON.parse(readFileSync(new URL('../web/assets/enemies/enemies.json', import.meta.url), 'utf8'))

async function fresh() {
  const { instance } = await WebAssembly.instantiate(wasmBytes)
  return new Engine(instance.exports)
}

const openRoom = (enemySpawn = [160, 70]) => ({
  solids: [], covers: [], hazards: [],
  enemySpawns: [enemySpawn],
  playerSpawns: [[140, 138], [180, 138], [122, 120], [198, 120]],
})

function input(slots = {}) {
  const arr = new Array(28).fill(0)
  for (const [slot, v] of Object.entries(slots)) {
    const b = Number(slot) * 7
    for (let i = 0; i < 7; i++) arr[b + i] = v[i] ?? 0
  }
  return arr
}

/**
 * Run a four-bot fight against one boss and record everything the UI relies on:
 * phases entered, HP gates, shift invulnerability, special telegraphs, bullet
 * styles and the Griffin's chained lightning strikes.
 */
function traceFight(engine, kind) {
  const room = openRoom()
  engine.init(0xC0FFEE, 0b1111)
  let snap = engine.configureFloor(1, room, [kind], [])
  const trace = {
    phases: [],
    entries: {},
    specials: new Set(),
    styles: new Set(),
    shiftDamage: 0,
    kills: 0,
    cleared: false,
    chainedLightning: 0,
    seconds: 0,
  }
  let prev = null
  for (let i = 0; i < 60 * 45 && snap.phase === PHASE.FIGHT; i++) {
    const e = snap.enemies.find((x) => x.kind === kind)
    if (e) {
      if (!trace.phases.includes(e.phase)) {
        trace.phases.push(e.phase)
        trace.entries[e.phase] = { hp: e.hp, maxHp: e.maxHp, shiftT: e.shiftT, x: e.x, y: e.y }
      }
      trace.specials.add(`${e.phase}:${e.specialKind}`)
      if (prev && prev.shiftT > 0.01 && e.shiftT > 0.01 && e.hp < prev.hp - 0.001) {
        trace.shiftDamage += prev.hp - e.hp
      }
      if (kind === 12 && e.phase === 3 && prev && prev.specialKind === 3 && prev.specialT <= 0.2 && e.specialKind === 3 && e.specialT >= 0.55) {
        trace.chainedLightning += 1
      }
      prev = e
    }
    for (const b of snap.bullets) if (b.owner >= 100) trace.styles.add(`${b.sourceKind}/${b.style}`)
    snap = engine.tick(botInputs(snap, i / 60, room), 1 / 60)
    trace.seconds = (i + 1) / 60
    if (snap.phase === PHASE.END) break
  }
  trace.cleared = snap.enemiesLeft === 0
  trace.kills = snap.kills
  return trace
}

test('all five bosses enter every phase at the right HP gate and never take damage during a shift', async () => {
  const expectedPhases = { 13: 2, 9: 2, 10: 2, 11: 2, 12: 3 }
  const expectedSpecials = {
    13: ['2:1', '2:2'],
    9: ['2:1'],
    10: ['2:1'],
    11: ['2:1', '2:2', '2:3'],
    12: ['2:1', '2:2', '2:3', '3:3'],
  }
  const expectedStyles = { 13: '13/25', 9: '9/20', 10: '10/21', 11: '11/22', 12: '12/23' }
  for (const kind of [13, 9, 10, 11, 12]) {
    const e = await fresh()
    const trace = traceFight(e, kind)
    assert.equal(trace.cleared, true, `boss ${kind} should die`)
    assert.equal(trace.kills, 1)
    assert.deepEqual(trace.phases, Array.from({ length: expectedPhases[kind] }, (_, i) => i + 1), `boss ${kind} phases`)
    assert.equal(trace.shiftDamage, 0, `boss ${kind} must be invulnerable during every shift`)
    for (let phase = 2; phase <= expectedPhases[kind]; phase++) {
      const entry = trace.entries[phase]
      const gate = bossPhaseBounds(kind)[phase - 1]
      assert.ok(entry, `boss ${kind} entered phase ${phase}`)
      assert.ok(Math.abs(entry.hp - entry.maxHp * gate) < 0.01, `boss ${kind} phase ${phase} HP gate (${entry.hp}/${entry.maxHp} vs ${gate})`)
      assert.ok(entry.shiftT > 0.5, `boss ${kind} phase ${phase} opens with an invulnerable shift`)
    }
    for (const key of expectedSpecials[kind]) {
      assert.ok(trace.specials.has(key), `boss ${kind} should telegraph ${key} (saw ${[...trace.specials].join(' ')})`)
    }
    assert.ok(trace.styles.has(expectedStyles[kind]), `boss ${kind} should fire its distinct bullet style ${expectedStyles[kind]} (saw ${[...trace.styles].join(' ')})`)
  }
})

test('the Griffin chains a second lightning strike in Cataclysm', async () => {
  const e = await fresh()
  const trace = traceFight(e, 12)
  assert.equal(trace.phases.at(-1), 3)
  assert.ok(trace.chainedLightning >= 1, 'phase 3 should re-enter the lightning telegraph for a second strike')
})

test('Basilisk stone shards petrify: they slow movement and the HUD timer drains', async () => {
  const e = await fresh()
  e.init(7, 0b0001)
  const room = { ...openRoom([140, 80]), playerSpawns: [[140, 138]] }
  let snap = e.configureFloor(3, room, [10], [])
  let slowSeen = null
  for (let i = 0; i < 60 * 12 && snap.phase === PHASE.FIGHT; i++) {
    const p = snap.players[0]
    if (p.slowT > 0.5 && p.hp > 0) { slowSeen = p; break }
    snap = e.tick(input(), 1 / 60)
  }
  assert.ok(slowSeen, 'standing in the gaze cone should apply petrify')
  assert.ok(slowSeen.slowT > 1.0, 'petrify should linger for a readable timer')
  assert.ok(slowSeen.hp < 3, 'the stone shard hit also deals damage')
  // While petrified, walking right covers ~55% of the usual distance.
  const startX = snap.players[0].x
  for (let i = 0; i < 12; i++) snap = e.tick(input({ 0: [1, 0, 0, 0, 0, 0, 0] }), 1 / 60)
  const dx = snap.players[0].x - startX
  const fullSpeedDistance = 78 * (12 / 60)
  assert.ok(dx > 4, `the slowed hero should still move (moved ${dx.toFixed(2)})`)
  assert.ok(dx < fullSpeedDistance * 0.75, `petrify should cut movement to ~55% (moved ${dx.toFixed(2)} vs ${fullSpeedDistance.toFixed(2)})`)
  assert.ok(snap.players[0].slowT < slowSeen.slowT, 'the petrify timer should drain over time')
})

test('boss HUD data and phase art cover every boss and phase', () => {
  const bossIds = [...new Set(Object.values(FLOOR_BOSSES).flat())]
  assert.deepEqual(bossIds.sort((a, b) => a - b), [9, 10, 11, 12, 13], 'forest, oasis, ruins and vault bosses')
  for (const kind of bossIds) {
    const info = BOSS_INFO[kind]
    assert.ok(info, `BOSS_INFO has kind ${kind}`)
    assert.equal(info.phases.length, kind === 12 ? 3 : 2, `kind ${kind} phase count`)
    assert.equal(info.colors.length, info.phases.length, `kind ${kind} phase colours`)
    assert.equal(bossPhaseBounds(kind).length, info.phases.length + 1)
    const meta = enemyMeta[String(kind)]
    assert.ok(meta, `enemies.json has kind ${kind}`)
    assert.ok(existsSync(new URL(`../web/${meta.img}`, import.meta.url)), `base art for kind ${kind}`)
    assert.ok(Array.isArray(meta.forms) && meta.forms.length >= info.phases.length, `kind ${kind} has a form for every phase`)
    for (let p = 2; p <= info.phases.length; p++) {
      const form = meta.forms[p - 1]
      assert.ok(form, `kind ${kind} phase ${p} form`)
      if (form.img) assert.ok(existsSync(new URL(`../web/${form.img}`, import.meta.url)), `kind ${kind} phase ${p} art`)
    }
  }
  // The new packs added for this pass ship with their licences.
  for (const file of ['Pixelwright-FantasyCreatures.txt', 'TinyTileset-BossPack-LITE.txt']) {
    assert.ok(existsSync(new URL(`../web/assets/LICENSES/${file}`, import.meta.url)), `${file} license`)
  }
})
