// Weapon VITALS tests: numbers live in separate labelled tiles, not inside the
// weapon description, and blessing packs modify the right values.
import test from 'node:test'
import assert from 'node:assert/strict'
import { weaponVitals, vitalsModified } from '../web/js/vitals.js'
import { WEAPONS, decodeBlessingPack, decodeExtraBlessingPack } from '../web/js/data.js'

const byLabel = (tiles) => Object.fromEntries(tiles.map((t) => [t.label, t]))
const bigShot = 1 << 16
const rapidFire = 1 << 12
const longShot = 1 << 8
const hawkEye = 1 << 28

test('every weapon exposes four labelled vitals with units and notes', () => {
  for (const [id, w] of Object.entries(WEAPONS)) {
    const tiles = weaponVitals(w, 0)
    assert.equal(tiles.length, 4, `${w.name} should have four vitals`)
    assert.deepEqual(tiles.map((t) => t.label), w.melee ? ['DMG', 'COOLDOWN', 'SWEEP', 'REACH'] : ['DMG', 'COOLDOWN', 'SPEED', 'RANGE'], `${w.name} labels`)
    for (const t of tiles) {
      assert.ok(t.value, `${w.name} ${t.label} has a value (weapon ${id})`)
      assert.ok(t.note, `${w.name} ${t.label} has a note`)
      assert.equal(t.mod, false, `${w.name} static preview is not marked modified`)
    }
    assert.equal(vitalsModified(tiles), false)
  }
})

test('ranged weapons show DMG, seconds, px/s and px precisely', () => {
  const popper = byLabel(weaponVitals(WEAPONS[1], 0))
  assert.equal(popper.DMG.value, '1')
  assert.equal(popper.DMG.note, 'per hit')
  assert.equal(popper.COOLDOWN.value, '0.24')
  assert.equal(popper.COOLDOWN.unit, 's')
  assert.equal(popper.SPEED.value, '190')
  assert.equal(popper.SPEED.unit, 'px/s')
  assert.equal(popper.RANGE.value, '205')
  assert.equal(popper.RANGE.unit, 'px')
  assert.equal(popper.RANGE.note, 'max travel')

  const scatter = byLabel(weaponVitals(WEAPONS[2], 0))
  assert.equal(scatter.DMG.value, '1 × 4')
  assert.equal(scatter.DMG.note, 'per pellet')
  assert.equal(scatter.COOLDOWN.value, '0.40')
  assert.equal(scatter.SPEED.value, '170')
  assert.equal(scatter.RANGE.value, '88')

  // Explicit range (Bone-a-rang) and multi-shot weapons keep their own values.
  const rang = byLabel(weaponVitals(WEAPONS[10], 0))
  assert.equal(rang.DMG.value, '2 × 2')
  assert.equal(rang.RANGE.value, '84')
  assert.equal(byLabel(weaponVitals(WEAPONS[9], 0)).RANGE.value, '211')
  assert.equal(byLabel(weaponVitals(WEAPONS[11], 0)).RANGE.value, '203')
  assert.equal(byLabel(weaponVitals(WEAPONS[12], 0)).RANGE.value, '181')
  assert.equal(byLabel(weaponVitals(WEAPONS[8], 0)).RANGE.value, '188')
})

test('melee weapons swap SPEED/RANGE for a sweep arc and reach', () => {
  const stick = byLabel(weaponVitals(WEAPONS[7], 0))
  assert.equal(stick.DMG.value, '3')
  assert.equal(stick.DMG.note, 'per hit')
  assert.equal(stick.COOLDOWN.value, '0.72')
  assert.equal(stick.COOLDOWN.note, 'between swings')
  assert.equal(stick.SWEEP.value, '128')
  assert.equal(stick.SWEEP.unit, '°')
  assert.equal(stick.SWEEP.note, 'front arc')
  assert.equal(stick.REACH.value, '34')
  assert.equal(stick.REACH.unit, 'px')
  assert.equal(stick.REACH.note, 'from hero')
  assert.equal(stick.SPEED, undefined)
  assert.equal(stick.RANGE, undefined)
})

test('Big Shot, Rapid Fire and Long Shot modify the right tiles and name the base', () => {
  // Big Shot: +1 damage, no other tile changes.
  let tiles = byLabel(weaponVitals(WEAPONS[1], bigShot))
  assert.equal(tiles.DMG.value, '2')
  assert.equal(tiles.DMG.note, 'base 1')
  assert.equal(tiles.DMG.mod, true)
  assert.equal(tiles.COOLDOWN.mod, false)
  assert.equal(tiles.SPEED.mod, false)
  assert.equal(tiles.RANGE.mod, false)
  assert.equal(vitalsModified(Object.values(tiles)), true)
  // Multi-shot damage keeps the pellet count and base in the note.
  tiles = byLabel(weaponVitals(WEAPONS[2], bigShot))
  assert.equal(tiles.DMG.value, '2 × 4')
  assert.equal(tiles.DMG.note, 'base 1 × 4')

  // Rapid Fire: -22% cooldown, with the base in the note.
  tiles = byLabel(weaponVitals(WEAPONS[1], rapidFire))
  assert.equal(tiles.COOLDOWN.value, '0.19') // 0.24 * 0.78 = 0.1872
  assert.equal(tiles.COOLDOWN.note, 'base 0.24s')
  assert.equal(tiles.COOLDOWN.mod, true)
  assert.equal(tiles.DMG.mod, false)

  // Long Shot: +25% speed and flight time. Ordinary projectile range therefore
  // scales by 1.25² (205 -> 321); an explicit outward range (Bone-a-rang)
  // scales linearly (84 -> 105) because it turns back at a fixed time.
  tiles = byLabel(weaponVitals(WEAPONS[1], longShot))
  assert.equal(tiles.SPEED.value, '238') // 190 * 1.25 = 237.5
  assert.equal(tiles.SPEED.note, 'base 190')
  assert.equal(tiles.SPEED.mod, true)
  assert.equal(tiles.RANGE.value, '321') // round(237.5 * 1.35)
  assert.equal(tiles.RANGE.note, 'base 205')
  assert.equal(tiles.RANGE.mod, true)
  assert.equal(tiles.DMG.mod, false)
  // Explicit weapon range scales too.
  tiles = byLabel(weaponVitals(WEAPONS[10], longShot))
  assert.equal(tiles.SPEED.value, '219')
  assert.equal(tiles.RANGE.value, '105')
  assert.equal(tiles.RANGE.note, 'base 84')

  // Long Shot does not change melee sweep/reach; Big Shot and Rapid Fire still do.
  tiles = byLabel(weaponVitals(WEAPONS[7], longShot))
  assert.equal(vitalsModified(Object.values(tiles)), false)
  tiles = byLabel(weaponVitals(WEAPONS[7], bigShot | rapidFire))
  assert.equal(tiles.DMG.value, '4')
  assert.equal(tiles.DMG.note, 'base 3')
  assert.equal(tiles.COOLDOWN.value, '0.56') // 0.72 * 0.78 = 0.5616
  assert.equal(tiles.COOLDOWN.note, 'base 0.72s')
  assert.equal(tiles.SWEEP.mod, false)
  assert.equal(tiles.REACH.mod, false)
})

test('v0.12 weapons expose their vitals and Hawk Eye scales projectile speed', () => {
  const storm = byLabel(weaponVitals(WEAPONS[14], 0))
  assert.equal(storm.DMG.value, '1 × 3')
  assert.equal(storm.SPEED.value, '125')
  assert.equal(storm.RANGE.value, '181')
  const fang = byLabel(weaponVitals(WEAPONS[15], 0))
  assert.equal(fang.DMG.value, '2 × 3')
  assert.equal(fang.RANGE.value, '84')
  const bath = byLabel(weaponVitals(WEAPONS[16], 0))
  assert.equal(bath.SPEED.value, '120')
  assert.equal(bath.RANGE.value, '186')
  const sparkler = byLabel(weaponVitals(WEAPONS[17], 0))
  assert.equal(sparkler.SPEED.value, '140')
  assert.equal(sparkler.RANGE.value, '161')

  const eye = byLabel(weaponVitals(WEAPONS[1], hawkEye))
  assert.equal(eye.SPEED.value, '218')
  assert.equal(eye.SPEED.note, 'base 190')
  assert.equal(eye.SPEED.mod, true)
  assert.equal(eye.RANGE.value, '271')
  assert.equal(eye.RANGE.note, 'base 205')
  assert.equal(eye.RANGE.mod, true)
  assert.equal(eye.DMG.mod, false)
})

test('decodeBlessingPack reads the two new blessing slots (7 and 8)', () => {
  assert.deepEqual(decodeBlessingPack((1 << 24) | (1 << 28)), { 7: 1, 8: 1 })
  assert.deepEqual(decodeBlessingPack((2 << 24) | (3 << 28)), { 7: 2, 8: 3 })
})

test('v0.13 weapons expose their vitals', () => {
  const bass = byLabel(weaponVitals(WEAPONS[18], 0))
  assert.equal(bass.DMG.value, '3')
  assert.equal(bass.COOLDOWN.value, '0.86')
  assert.equal(bass.SPEED.value, '150')
  assert.equal(bass.RANGE.value, '158')

  const needles = byLabel(weaponVitals(WEAPONS[19], 0))
  assert.equal(needles.DMG.value, '1 × 3')
  assert.equal(needles.COOLDOWN.value, '0.56')
  assert.equal(needles.SPEED.value, '230')
  assert.equal(needles.RANGE.value, '212')

  const pan = byLabel(weaponVitals(WEAPONS[20], 0))
  assert.equal(pan.DMG.value, '4')
  assert.equal(pan.COOLDOWN.value, '0.92')
  assert.equal(pan.SWEEP.value, '104')
  assert.equal(pan.REACH.value, '42')
  assert.equal(pan.SPEED, undefined)

  const bell = byLabel(weaponVitals(WEAPONS[21], 0))
  assert.equal(bell.DMG.value, '2 × 2')
  assert.equal(bell.COOLDOWN.value, '0.88')
  assert.equal(bell.SPEED.value, '160')
  assert.equal(bell.RANGE.value, '77')
})

test('Glass Cannon adds +2 damage per stack to VITALS and decodeExtraBlessingPack reads slots 9-12', () => {
  const one = 1 << 12 // blessing 12 lives in nibble 3 of blessing_pack2
  let tiles = byLabel(weaponVitals(WEAPONS[1], 0, one))
  assert.equal(tiles.DMG.value, '3')
  assert.equal(tiles.DMG.note, 'base 1')
  assert.equal(tiles.DMG.mod, true)
  assert.equal(tiles.COOLDOWN.mod, false)
  tiles = byLabel(weaponVitals(WEAPONS[2], 0, 2 << 12))
  assert.equal(tiles.DMG.value, '5 × 4')
  assert.equal(tiles.DMG.note, 'base 1 × 4')
  // Glass Cannon stacks with Big Shot.
  tiles = byLabel(weaponVitals(WEAPONS[1], bigShot, one))
  assert.equal(tiles.DMG.value, '4')
  assert.equal(tiles.DMG.note, 'base 1')
  // Non-damage blessings 9-11 leave the weapon tiles unchanged.
  assert.equal(vitalsModified(weaponVitals(WEAPONS[1], 0, (1 << 0) | (1 << 4) | (1 << 8))), false)

  assert.deepEqual(decodeExtraBlessingPack((1 << 0) | (1 << 4) | (1 << 8) | (1 << 12)), { 9: 1, 10: 1, 11: 1, 12: 1 })
  assert.deepEqual(decodeExtraBlessingPack((2 << 0) | (3 << 4) | (4 << 8) | (5 << 12)), { 9: 2, 10: 3, 11: 4, 12: 5 })
})
