// Weapon VITALS: the four numeric stats shown apart from a weapon's
// description. Kept DOM-free so Node can test every weapon and blessing.
import { decodeBlessingPack, decodeExtraBlessingPack } from './data.js?v=0.19.0'

/**
 * Build the four vital tiles for a weapon.
 *
 * `pack` is a hero's blessing pack (0 for a static shop/drop preview). Big Shot
 * adds damage, Rapid Fire scales cooldown, Long Shot scales projectile speed
 * and flight time, and Hawk Eye gives a smaller speed/flight boost (so ordinary
 * projectile range grows by the square of the multipliers; explicit ranges
 * such as Bone-a-rang scale linearly). Glass Cannon adds +2 damage, and
 * `pack2` carries blessings 9-12. Melee weapons swap SPEED/RANGE for
 * SWEEP/REACH.
 *
 * Each tile is { label, value, unit, note, mod }. `mod` marks a value changed
 * by a blessing, and `note` then names the base value.
 */
export function weaponVitals(w, pack = 0, pack2 = 0) {
  if (!w) return []
  const counts = pack ? decodeBlessingPack(pack) : {}
  const extra = pack2 ? decodeExtraBlessingPack(pack2) : {}
  const big = counts[5] || 0
  const rapid = counts[4] || 0
  const long = counts[3] || 0
  const hawk = counts[8] || 0
  const glass = extra[12] || 0
  const shotScale = Math.pow(1.25, long) * Math.pow(1.15, hawk)
  const shots = w.count > 1 ? w.count : 1
  const dmgBase = w.dmg
  const dmg = w.dmg + big + glass * 2
  const cdBase = w.cd
  const cd = w.cd * Math.pow(0.78, rapid)
  const dmgDisplay = `${dmg}${shots > 1 ? ` × ${shots}` : ''}`
  const dmgBaseDisplay = `${dmgBase}${shots > 1 ? ` × ${shots}` : ''}`
  const dmgTile = {
    label: 'DMG',
    value: dmgDisplay,
    unit: '',
    note: big > 0 || glass > 0 ? `base ${dmgBaseDisplay}` : (shots > 1 ? 'per pellet' : 'per hit'),
    mod: big > 0 || glass > 0,
  }
  const cdTile = {
    label: 'COOLDOWN',
    value: cd.toFixed(2),
    unit: 's',
    note: rapid > 0 ? `base ${cdBase.toFixed(2)}s` : 'between shots',
    mod: rapid > 0,
  }
  if (w.melee) {
    return [
      dmgTile,
      { ...cdTile, note: rapid > 0 ? `base ${cdBase.toFixed(2)}s` : 'between swings' },
      { label: 'SWEEP', value: `${w.arc || 120}`, unit: '°', note: 'front arc', mod: false },
      { label: 'REACH', value: `${w.reach || 34}`, unit: 'px', note: 'from hero', mod: false },
    ]
  }
  const speedBase = w.speed
  const speed = w.speed * shotScale
  const life = w.life * shotScale
  const rangeBase = w.range != null ? w.range : Math.round(w.speed * w.life)
  const range = w.range != null ? Math.round(w.range * shotScale) : Math.round(speed * life)
  const shotBoosted = long > 0 || hawk > 0
  return [
    dmgTile,
    cdTile,
    {
      label: 'SPEED', value: `${Math.round(speed)}`, unit: 'px/s',
      note: shotBoosted ? `base ${Math.round(speedBase)}` : 'projectile', mod: shotBoosted,
    },
    {
      label: 'RANGE', value: `${range}`, unit: 'px',
      note: shotBoosted ? `base ${rangeBase}` : 'max travel', mod: shotBoosted,
    },
  ]
}

/** True when a blessing changed at least one vital (used for the gold hint). */
export function vitalsModified(tiles) {
  return tiles.some((t) => t.mod)
}
