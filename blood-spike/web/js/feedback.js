// Classify the engine's shared ability_pulse flag.
//
// Blood reuses ability_pulse for real casts, curse pickups, Cursed Mirror's
// 2.4s blast and altar redemptions. Only a real cast resets the ability
// cooldown, so compare cooldowns before treating a pulse as an ability.
export function classifyPulse(p, old) {
  if (!p || !old) return 'none'
  if (!(p.pulse > 0.2 && old.pulse <= 0.2)) return 'none'
  const abilityCdJump = Number(p.abilityCd || 0) - Number(old.abilityCd || 0)
  if (abilityCdJump > 0.5) return 'ability'
  if ((p.curse || 0) & ~(old.curse || 0)) return 'curse'
  if (p.curse & 2) return 'mirror'
  return 'other'
}
