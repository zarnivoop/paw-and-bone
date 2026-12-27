// Wipe-report tests: every recorded death cause maps to a readable killer
// label, and enemy/hero visuals point at the real animated sprite sheets.
import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import {
  CAUSE, enemyIdleSprite, heroIdleSprite, heroDownedSprite, killerDescriptor, hazardCrop,
} from '../web/js/killers.js'
import { PLAYER_SLOTS } from '../web/js/data.js'
import { CURSE_CAUSE } from '../web/js/engine.js'

const enemyMeta = JSON.parse(fs.readFileSync(new URL('../web/assets/enemies/enemies.json', import.meta.url), 'utf8'))
const roomsData = JSON.parse(fs.readFileSync(new URL('../web/assets/rooms/rooms.json', import.meta.url), 'utf8'))
const names = { 0: 'Whiskers', 1: 'Marmalade', 2: 'Mochi', 3: 'Biscuit' }
const heroName = (i) => names[i] || 'A guildmate'
const room = (id) => roomsData.floors.find((f) => f.id === id)

test('death cause codes mirror the engine CURSE_CAUSE constants', () => {
  assert.deepEqual({ ...CAUSE }, { ...CURSE_CAUSE })
})

test('every enemy sheet exposes an idle animation from its real sprite', () => {
  for (const [id, meta] of Object.entries(enemyMeta)) {
    const s = enemyIdleSprite(meta)
    assert.ok(s, `${meta.name} (${id}) has an idle sprite`)
    assert.equal(s.img, meta.img)
    assert.equal(s.start, 0)
    if (meta.type === '0x72') {
      assert.equal(s.frameW, meta.cellW, `${meta.name} frame width`)
      assert.equal(s.frameH, meta.cellH, `${meta.name} frame height`)
      assert.equal(s.frames, meta.frames, `${meta.name} frame count`)
      assert.equal(s.fps, 6, `${meta.name} idle fps`)
      assert.equal(s.row, meta.idleRow, `${meta.name} idle row`)
    } else {
      const idle = meta.animations.idle
      assert.equal(s.frameW, meta.frameW, `${meta.name} frame width`)
      assert.equal(s.frameH, meta.frameH, `${meta.name} frame height`)
      assert.equal(s.frames, idle.frames, `${meta.name} frame count`)
      assert.equal(s.fps, idle.fps, `${meta.name} idle fps`)
      assert.equal(s.row, idle.rows.down, `${meta.name} idle row`)
    }
  }
  assert.deepEqual(enemyIdleSprite(enemyMeta['1']), { img: 'assets/enemies/0x72/goblin.png', frameW: 16, frameH: 16, frames: 4, fps: 6, row: 0, start: 0 })
  assert.deepEqual(enemyIdleSprite(enemyMeta['9']), { img: 'assets/enemies/pw/kitsune.png', frameW: 120, frameH: 80, frames: 12, fps: 10, row: 0, start: 0 })
  assert.deepEqual(enemyIdleSprite(enemyMeta['12']), { img: 'assets/enemies/pw/griffin.png', frameW: 128, frameH: 112, frames: 12, fps: 10, row: 0, start: 0 })
  assert.deepEqual(enemyIdleSprite(enemyMeta['13']), { img: 'assets/enemies/pw/king_slime.png', frameW: 64, frameH: 64, frames: 6, fps: 7, row: 0, start: 0 })
  assert.equal(enemyIdleSprite(null), null)
  assert.equal(enemyIdleSprite({ img: 'x.png', type: 'pw' }), null)
})

test('hero sheets expose the authored idle loop and the KO fallback frame', () => {
  const def = PLAYER_SLOTS[0]
  assert.deepEqual(heroIdleSprite(def), { img: def.sheet, frameW: 20, frameH: 20, frames: 2, fps: 2.5, row: 0, start: 0 })
  assert.deepEqual(heroDownedSprite(def), { img: def.sheet, frameW: 20, frameH: 20, frames: 1, fps: 1, row: 0, start: 9 })
  assert.equal(heroIdleSprite({}), null)
  assert.equal(heroDownedSprite(null), null)
})

test('enemy contact and bullet deaths name the actual enemy kind and sheet', () => {
  const mauled = killerDescriptor(CAUSE.ENEMY_CONTACT, 1, 0, { enemyMeta })
  assert.equal(mauled.type, 'enemy')
  assert.equal(mauled.source, 'contact')
  assert.equal(mauled.verb, 'Mauled by')
  assert.equal(mauled.killerName, 'Goblin')
  assert.equal(mauled.sentence, 'Mauled by Goblin.')
  assert.equal(mauled.sprite.img, 'assets/enemies/0x72/goblin.png')
  assert.equal(mauled.badge, null)

  const shot = killerDescriptor(CAUSE.ENEMY_BULLET, 9, 0, { enemyMeta })
  assert.equal(shot.source, 'bullet')
  assert.equal(shot.verb, 'Shot down by')
  assert.equal(shot.killerName, 'Kitsune')
  assert.equal(shot.sentence, 'Shot down by Kitsune.')
  assert.equal(shot.sprite.img, 'assets/enemies/pw/kitsune.png')
  assert.equal(shot.sprite.frames, 12)

  const unknownEnemy = killerDescriptor(CAUSE.ENEMY_CONTACT, 99, 0, { enemyMeta })
  assert.equal(unknownEnemy.killerName, 'a monster')
  assert.equal(unknownEnemy.sentence, 'Mauled by a monster.')
  assert.equal(unknownEnemy.sprite, null)
})

test('floor hazards report as hazards and crop the real map art', () => {
  const hazard = killerDescriptor(CAUSE.HAZARD, 0, 0, { enemyMeta })
  assert.equal(hazard.type, 'hazard')
  assert.equal(hazard.verb, 'Caught on')
  assert.equal(hazard.killerName, 'a floor hazard')
  assert.equal(hazard.sentence, 'Caught on a floor hazard.')
  assert.equal(hazard.sprite, null)

  const ruins = hazardCrop(room(3))
  assert.deepEqual(ruins, { img: 'assets/rooms/combat3-ruins.png', x: 26, y: 98, w: 68, h: 40, stageW: 320, stageH: 180 })
  const vault = hazardCrop(room(4))
  assert.equal(vault.img, 'assets/rooms/combat4-vault.png')
  assert.equal(vault.w, 52)
  assert.equal(vault.h, 52)
  assert.equal(hazardCrop({ bg: 'x.png', hazards: [] }), null)
  assert.equal(hazardCrop({ hazards: [[1, 1, 4, 4, 0]] }), null)
})

test('friendly fire names the Bark/Mirror owner; self-Bark and unknown falls are clear', () => {
  const ally = killerDescriptor(CAUSE.FRIENDLY_FIRE, 3, 0, { enemyMeta, heroName })
  assert.equal(ally.type, 'hero')
  assert.equal(ally.source, 'bark')
  assert.equal(ally.actorSlot, 2)
  assert.equal(ally.verb, 'Caught in')
  assert.equal(ally.killerName, "Mochi's Bark")
  assert.equal(ally.sentence, "Caught in Mochi's Bark.")
  assert.equal(ally.badge, 'assets/items/scroll.png')

  const own = killerDescriptor(CAUSE.OWN_BARK, 4, 1, { enemyMeta, heroName })
  assert.equal(own.source, 'own-bark')
  assert.equal(own.actorSlot, 1, 'self-Bark always points at the fallen hero, not the raw actor')
  assert.equal(own.killerName, 'their own Bark')
  assert.equal(own.sentence, 'Caught in their own Bark.')
  assert.equal(own.badge, 'assets/items/scroll.png')

  const mirror = killerDescriptor(CAUSE.MIRROR, 2, 0, { enemyMeta, heroName })
  assert.equal(mirror.source, 'mirror')
  assert.equal(mirror.actorSlot, 1)
  assert.equal(mirror.verb, 'Zapped by')
  assert.equal(mirror.killerName, "Marmalade's Cursed Mirror")
  assert.equal(mirror.sentence, "Zapped by Marmalade's Cursed Mirror.")
  assert.equal(mirror.badge, 'assets/items/mirror.png')

  const sOwner = killerDescriptor(CAUSE.MIRROR, 1, 1, { enemyMeta, heroName })
  assert.equal(sOwner.killerName, "Whiskers' Cursed Mirror", 'names ending in s take a bare apostrophe')
  assert.equal(sOwner.sentence, "Zapped by Whiskers' Cursed Mirror.")
  const sBark = killerDescriptor(CAUSE.FRIENDLY_FIRE, 1, 2, { enemyMeta, heroName })
  assert.equal(sBark.killerName, "Whiskers' Bark")
  assert.equal(sBark.sentence, "Caught in Whiskers' Bark.")

  const orphan = killerDescriptor(CAUSE.FRIENDLY_FIRE, 0, 0, { enemyMeta })
  assert.equal(orphan.killerName, "a guildmate's Bark")
  assert.equal(orphan.sentence, "Caught in a guildmate's Bark.")
  const orphanMirror = killerDescriptor(CAUSE.MIRROR, 9, 0, { enemyMeta })
  assert.equal(orphanMirror.killerName, 'a Cursed Mirror')
  assert.equal(orphanMirror.sentence, 'Zapped by a Cursed Mirror.')

  const unknown = killerDescriptor(0, 0, 0, { enemyMeta, heroName })
  assert.equal(unknown.type, 'unknown')
  assert.equal(unknown.verb, 'Fell')
  assert.equal(unknown.killerName, 'in the line of duty')
  assert.equal(unknown.sentence, 'Fell in the line of duty.')
  assert.equal(unknown.sprite, null)
  assert.equal(unknown.badge, null)
})
