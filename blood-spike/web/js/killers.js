// Pure helpers for the wipe report: who or what killed each hero, and the
// real sprite metadata needed to animate the killer. Kept DOM-free so Node
// tests can cover every death cause and every enemy sheet.

// Mirrors CURSE_CAUSE in engine.js / the cause codes passed to hurt_player.
export const CAUSE = Object.freeze({
  ENEMY_CONTACT: 1,
  ENEMY_BULLET: 2,
  HAZARD: 3,
  FRIENDLY_FIRE: 4,
  OWN_BARK: 5,
  MIRROR: 6,
})

const HERO_FRAME = 20

function enemyNameFromMeta(meta, kind) {
  return meta?.name || 'a monster'
}

function possessive(name) {
  return /s$/i.test(name) ? `${name}'` : `${name}'s`
}

/**
 * Idle animation for an enemy sheet. 0x72 sheets are 4-column strips with
 * separate idle/run rows; Pixel Crawler sheets use named animations. Both are
 * drawn with only the idle loop, which is what the game itself shows when the
 * killer is waiting for a target.
 */
export function enemyIdleSprite(meta) {
  if (!meta || !meta.img) return null
  if (meta.type === '0x72') {
    return {
      img: meta.img,
      frameW: meta.cellW || 16,
      frameH: meta.cellH || 16,
      frames: Math.max(1, meta.frames || 4),
      fps: 6,
      row: meta.idleRow ?? 0,
      start: 0,
    }
  }
  const idle = meta.animations?.idle
  if (!idle || !meta.frameW || !meta.frameH) return null
  return {
    img: meta.img,
    frameW: meta.frameW,
    frameH: meta.frameH,
    frames: Math.max(1, idle.frames || 1),
    fps: idle.fps || 10,
    row: idle.rows?.down ?? 0,
    start: 0,
  }
}

/** The authored hero idle loop: 20x20 cells, down row, frames 0-1 at 2.5 fps. */
export function heroIdleSprite(def) {
  if (!def || !def.sheet) return null
  return { img: def.sheet, frameW: HERO_FRAME, frameH: HERO_FRAME, frames: 2, fps: 2.5, row: 0, start: 0 }
}

/** Hero KO pose (column 9) for the rare "cause unknown" fallback. */
export function heroDownedSprite(def) {
  if (!def || !def.sheet) return null
  return { img: def.sheet, frameW: HERO_FRAME, frameH: HERO_FRAME, frames: 1, fps: 1, row: 0, start: 9 }
}

/**
 * Describe a recorded death for a wipe card.
 *
 * `actor` is the engine's death_actor: the enemy kind for contact/bullet
 * deaths, or the owner's slot + 1 for Bark and Cursed Mirror. `slot` is the
 * fallen hero's own slot.
 */
export function killerDescriptor(cause, actor, slot, { enemyMeta = {}, heroName = () => '' } = {}) {
  if (cause === CAUSE.ENEMY_CONTACT || cause === CAUSE.ENEMY_BULLET) {
    const meta = enemyMeta[actor] || enemyMeta[String(actor)] || null
    const name = enemyNameFromMeta(meta, actor)
    const verb = cause === CAUSE.ENEMY_CONTACT ? 'Mauled by' : 'Shot down by'
    return {
      type: 'enemy',
      source: cause === CAUSE.ENEMY_CONTACT ? 'contact' : 'bullet',
      enemyKind: actor,
      verb,
      killerName: name,
      sentence: `${verb} ${name}.`,
      sprite: enemyIdleSprite(meta),
      badge: null,
    }
  }
  if (cause === CAUSE.HAZARD) {
    return {
      type: 'hazard',
      source: 'hazard',
      enemyKind: 0,
      verb: 'Caught on',
      killerName: 'a floor hazard',
      sentence: 'Caught on a floor hazard.',
      sprite: null,
      badge: null,
    }
  }
  if (cause === CAUSE.FRIENDLY_FIRE) {
    const actorSlot = actor - 1
    const name = actorSlot >= 0 && actorSlot < 4 ? heroName(actorSlot) : ''
    const owner = name ? `${possessive(name)} Bark` : "a guildmate's Bark"
    return {
      type: 'hero',
      source: 'bark',
      enemyKind: 0,
      actorSlot,
      verb: 'Caught in',
      killerName: owner,
      sentence: `Caught in ${owner}.`,
      sprite: null,
      badge: 'assets/items/scroll.png',
    }
  }
  if (cause === CAUSE.OWN_BARK) {
    return {
      type: 'hero',
      source: 'own-bark',
      enemyKind: 0,
      actorSlot: slot,
      verb: 'Caught in',
      killerName: 'their own Bark',
      sentence: 'Caught in their own Bark.',
      sprite: null,
      badge: 'assets/items/scroll.png',
    }
  }
  if (cause === CAUSE.MIRROR) {
    const actorSlot = actor - 1
    const name = actorSlot >= 0 && actorSlot < 4 ? heroName(actorSlot) : ''
    const owner = name ? `${possessive(name)} Cursed Mirror` : 'a Cursed Mirror'
    return {
      type: 'hero',
      source: 'mirror',
      enemyKind: 0,
      actorSlot,
      verb: 'Zapped by',
      killerName: owner,
      sentence: `Zapped by ${owner}.`,
      sprite: null,
      badge: 'assets/items/mirror.png',
    }
  }
  return {
    type: 'unknown',
    source: 'unknown',
    enemyKind: 0,
    verb: 'Fell',
    killerName: 'in the line of duty',
    sentence: 'Fell in the line of duty.',
    sprite: null,
    badge: null,
  }
}

/**
 * The hazard art is painted into the arena background rather than drawn as a
 * sprite. Crop the damaging hazard from the room the hero fell on so the wipe
 * card can show the actual floor hazard at a readable scale.
 */
export function hazardCrop(room, stageW = 320, stageH = 180, pad = 10) {
  if (!room || !room.bg || !Array.isArray(room.hazards) || !room.hazards.length) return null
  // Cause 3 only comes from damaging hazards (kind 0); fall back to the first.
  const hz = room.hazards.find((h) => h[4] === 0) || room.hazards[0]
  const [hx, hy, hw, hh] = hz
  if (!(hw > 0 && hh > 0)) return null
  const x = Math.max(0, hx - pad)
  const y = Math.max(0, hy - pad)
  const x2 = Math.min(stageW, hx + hw + pad)
  const y2 = Math.min(stageH, hy + hh + pad)
  return { img: room.bg, x, y, w: x2 - x, h: y2 - y, stageW, stageH }
}
