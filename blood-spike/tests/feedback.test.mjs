// Ability-pulse feedback tests: Blood reuses ability_pulse for real casts,
// curse pickups, Cursed Mirror ticks and altar redemptions. Only a real cast
// resets the ability cooldown and should show the active-ability FX/name.
import test from 'node:test'
import assert from 'node:assert/strict'
import { classifyPulse } from '../web/js/feedback.js'

const player = (over = {}) => ({ pulse: 0, abilityCd: 0, curse: 0, ...over })

test('a real ability cast is recognized by its cooldown reset', () => {
  assert.equal(classifyPulse(player({ pulse: 0.25, abilityCd: 4.9 }), player({ pulse: 0, abilityCd: 0 })), 'ability')
  assert.equal(
    classifyPulse(player({ pulse: 0.25, abilityCd: 5.97, curse: 2 }), player({ pulse: 0, abilityCd: 0, curse: 2 })),
    'ability',
    'a real cast wins even when the hero also carries Cursed Mirror',
  )
})

test('Cursed Mirror ticks and curse pickups are not ability casts', () => {
  // Cursed Mirror pulse while the ability is cooling: no cooldown reset.
  assert.equal(classifyPulse(player({ pulse: 0.25, abilityCd: 3.58, curse: 2 }), player({ pulse: 0, abilityCd: 3.6, curse: 2 })), 'mirror')
  // Cursed Mirror pulse while the ability is ready: still not an ability cast.
  assert.equal(classifyPulse(player({ pulse: 0.25, curse: 2 }), player({ pulse: 0, curse: 2 })), 'mirror')
  // Picking up either curse reuses the pulse flag; the pickup toast handles it.
  assert.equal(classifyPulse(player({ pulse: 0.25, curse: 2 }), player({ pulse: 0, curse: 0 })), 'curse')
  assert.equal(classifyPulse(player({ pulse: 0.25, curse: 1 }), player({ pulse: 0, curse: 0 })), 'curse')
})

test('non-ability redemptions and non-rising pulses produce no ability feedback', () => {
  // Redeeming clears the curse and pulses; the altar feedback handles it.
  assert.equal(classifyPulse(player({ pulse: 0.25, curse: 0 }), player({ pulse: 0, curse: 2 })), 'other')
  assert.equal(classifyPulse(player({ pulse: 0.05, curse: 2 }), player({ pulse: 0.1, curse: 2 })), 'none')
  assert.equal(classifyPulse(player({ pulse: 0.2 }), player({ pulse: 0 })), 'none')
})
