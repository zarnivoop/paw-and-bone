// Persistent guild profile tests: save/load + migration, purse, unlocks,
// achievements, ranks and run recording. DOM-free, using tiny storage shims.
import test from 'node:test'
import assert from 'node:assert/strict'
import {
  PROFILE_KEY, LEGACY_PURSE_KEY, LEGACY_CLEARED_KEY, RECENT_LIMIT,
  emptyProfile, normalizeProfile, loadProfile, saveProfile, spendPurse,
  scenarioUnlocked, requirementStatus, unlockedScenarios,
  achievementProgress, unlockAchievements, recordRun, guildRank, profileSummary,
} from '../web/js/profile.js'
import { SCENARIOS, ACHIEVEMENTS, DEFAULT_CONTRACT_ID } from '../web/js/data.js'

function memoryStorage(seed = {}) {
  const map = new Map(Object.entries(seed))
  return {
    getItem: (k) => (map.has(k) ? map.get(k) : null),
    setItem: (k, v) => map.set(k, String(v)),
    removeItem: (k) => map.delete(k),
    dump: () => Object.fromEntries(map),
  }
}

const scenario = (id) => SCENARIOS.find((s) => s.id === id)
const ids = (list) => list.map((x) => x.id).sort()
const WIN_SWEEP = {
  scenario: scenario('sweep'), win: true, demo: false,
  cleared: 2, kills: 9, time: 51, coinsEarned: 18,
  cursesPicked: 0, curseSeen: 0, weaponsBought: 0,
  downs: 0, activePlayers: 1, survivors: 1,
}

test('a fresh profile has the full schema and safe defaults', () => {
  const p = emptyProfile()
  assert.deepEqual(p, {
    version: 1, purse: 0, cleared: {}, achievements: {}, best: {},
    stats: { runs: 0, wins: 0, wipes: 0, kills: 0, mapsCleared: 0, coinsEarned: 0, cursesPicked: 0, weaponsBought: 0, bosses: {} },
    recent: [],
  })
  assert.deepEqual(loadProfile(memoryStorage()), p)
})

test('profiles save, load and survive corrupt/blocked storage', () => {
  const store = memoryStorage()
  const p = emptyProfile()
  p.purse = 55
  p.cleared = { sweep: 2 }
  p.achievements = { 'first-win': 123 }
  p.stats.wins = 2
  assert.equal(saveProfile(p, store), true)
  const loaded = loadProfile(store)
  assert.equal(loaded.purse, 55)
  assert.deepEqual(loaded.cleared, { sweep: 2 })
  assert.equal(loaded.achievements['first-win'], 123)
  assert.equal(loaded.stats.wins, 2)
  assert.ok(store.dump()[PROFILE_KEY], 'saved under the new profile key')

  const broken = memoryStorage({ [PROFILE_KEY]: '{bad json' })
  assert.equal(loadProfile(broken).purse, 0)
  const negative = memoryStorage({ [PROFILE_KEY]: JSON.stringify({ purse: -20, cleared: { sweep: -1, vault: 'x' }, stats: { wins: -5, bosses: { 9: 1, 10: 0 } } }) })
  const clean = loadProfile(negative)
  assert.equal(clean.purse, 0)
  assert.deepEqual(clean.cleared, {})
  assert.equal(clean.stats.wins, 0)
  assert.deepEqual(clean.stats.bosses, { 9: 1 })

  const blocked = { getItem() { throw new Error('blocked') }, setItem() { throw new Error('blocked') } }
  assert.deepEqual(loadProfile(blocked), emptyProfile())
  assert.equal(saveProfile(p, blocked), false)
})

test('legacy purse/cleared saves migrate once and keep inferred progress', () => {
  const store = memoryStorage({
    [LEGACY_PURSE_KEY]: '65',
    [LEGACY_CLEARED_KEY]: JSON.stringify({ sweep: 2, vault: 1 }),
  })
  const p = loadProfile(store)
  assert.equal(p.purse, 65)
  assert.deepEqual(p.cleared, { sweep: 2, vault: 1 })
  assert.equal(p.stats.wins, 3)
  assert.equal(p.stats.mapsCleared, 6, '2 sweeps (2 maps) + 1 vault run (2 maps)')
  assert.deepEqual(Object.keys(p.stats.bosses).sort(), ['10', '11', '12', '13', '9'], 'sweep + vault clears imply all five bosses')
  for (const id of ['first-win', 'glade-sweeper', 'vault-breaker', 'boss-hunter']) {
    assert.ok(p.achievements[id], `migration awards ${id}`)
  }
  assert.equal(p.achievements['full-house'], undefined, 'run-only badges are not invented')
  assert.ok(store.dump()[PROFILE_KEY], 'migrated profile is written back')
  // A saved profile wins over stale legacy keys on later loads.
  const later = memoryStorage({
    [PROFILE_KEY]: JSON.stringify({ purse: 5, cleared: { relics: 1 }, stats: { wins: 1 } }),
    [LEGACY_PURSE_KEY]: '99',
    [LEGACY_CLEARED_KEY]: JSON.stringify({ sweep: 9 }),
  })
  const loaded = loadProfile(later)
  assert.equal(loaded.purse, 5)
  assert.deepEqual(loaded.cleared, { relics: 1 })
  // Neither key present -> clean profile.
  assert.equal(loadProfile(memoryStorage({ [LEGACY_PURSE_KEY]: '12' })).purse, 12)
})

test('default localStorage access is guarded when it throws', () => {
  const previous = Object.getOwnPropertyDescriptor(globalThis, 'localStorage')
  Object.defineProperty(globalThis, 'localStorage', { configurable: true, get() { throw new Error('privacy mode') } })
  try {
    assert.deepEqual(loadProfile(), emptyProfile())
    assert.equal(saveProfile(emptyProfile()), false)
  } finally {
    if (previous) Object.defineProperty(globalThis, 'localStorage', previous)
    else delete globalThis.localStorage
  }
})

test('scenario unlock rules and requirement progress match the map pins', () => {
  const p = emptyProfile()
  assert.deepEqual(ids(unlockedScenarios(p)), ['relics', 'sweep', 'vault'], 'three starter routes')
  assert.equal(scenarioUnlocked(scenario('skirmish'), p), false)
  assert.deepEqual(requirementStatus(scenario('skirmish'), p), { met: false, text: 'Clear Mosslight Sweep', current: 0, target: 1 })
  assert.deepEqual(requirementStatus(scenario('vault'), p), { met: true, text: 'Open from the start', current: 1, target: 1 })
  p.cleared.sweep = 1
  assert.equal(scenarioUnlocked(scenario('skirmish'), p), true)
  assert.equal(requirementStatus(scenario('skirmish'), p).met, true)
  p.cleared.vault = 1
  assert.equal(scenarioUnlocked(scenario('gauntlet'), p), true)
  p.cleared.relics = 1
  assert.equal(scenarioUnlocked(scenario('descent'), p), true)
  assert.equal(scenarioUnlocked(scenario('guild-gauntlet'), p), false)
  assert.deepEqual(requirementStatus(scenario('guild-gauntlet'), p), { met: false, text: 'Earn the Curse Collector badge', current: 0, target: 1 })
  p.achievements['curse-collector'] = 1
  assert.equal(scenarioUnlocked(scenario('guild-gauntlet'), p), true)
  {
    const q = emptyProfile()
    assert.equal(scenarioUnlocked({ requires: { type: 'wins', count: 2 } }, q), false)
    assert.deepEqual(requirementStatus({ requires: { type: 'wins', count: 2 } }, q), { met: false, text: 'Win 2 contracts', current: 0, target: 2 })
    q.stats.wins = 2
    assert.equal(scenarioUnlocked({ requires: { type: 'wins', count: 2 } }, q), true)
  }
})

test('winning records the payout, stats, best, recent history, badges and new pins', () => {
  const p = emptyProfile()
  const res = recordRun(p, WIN_SWEEP)
  assert.equal(res.skipped, false)
  assert.equal(res.paid, 40)
  assert.equal(p.purse, 40)
  assert.equal(p.cleared.sweep, 1)
  assert.deepEqual(p.stats, { runs: 1, wins: 1, wipes: 0, kills: 9, mapsCleared: 2, coinsEarned: 18, cursesPicked: 0, weaponsBought: 0, bosses: { 9: 1, 13: 1 } })
  assert.deepEqual(p.best.sweep, { time: 51, kills: 9 })
  assert.equal(p.recent.length, 1)
  assert.equal(p.recent[0].scenario, 'sweep')
  assert.equal(p.recent[0].win, true)
  assert.equal(p.recent[0].reward, 40)
  assert.ok(p.recent[0].at > 0)
  assert.deepEqual(ids(res.newAchievements), ['clean-paws', 'first-win', 'glade-sweeper'])
  assert.ok(p.achievements['first-win'] && p.achievements['glade-sweeper'] && p.achievements['clean-paws'])
  assert.equal(p.achievements['full-house'], undefined, 'solo wins do not earn Full House')
  assert.deepEqual(ids(res.newScenarios), ['skirmish'], 'clearing the sweep unlocks Sunscorch Skirmish')
  assert.equal(scenarioUnlocked(scenario('skirmish'), p), true)
  // Spending the purse at the next launch empties it but keeps clears/stats.
  assert.equal(spendPurse(p), 40)
  assert.equal(p.purse, 0)
  assert.equal(spendPurse(p), 0)
  assert.equal(p.cleared.sweep, 1)
})

test('a co-op win with both relics/unhurt heroes earns run badges and unlocks the achievement-gated route', () => {
  const p = emptyProfile()
  const res = recordRun(p, {
    scenario: scenario('relics'), win: true, demo: false,
    cleared: 4, kills: 22, time: 140, coinsEarned: 120,
    cursesPicked: 3, curseSeen: 3, weaponsBought: 3,
    downs: 0, activePlayers: 2, survivors: 2,
  })
  assert.equal(res.paid, 100)
  assert.equal(p.purse, 100)
  assert.deepEqual(p.cleared, { relics: 1 })
  assert.deepEqual(Object.keys(p.stats.bosses).sort(), ['10', '11', '12', '13', '9'])
  for (const id of ['first-win', 'full-job', 'full-house', 'boss-hunter', 'curse-collector', 'clean-paws', 'cart-fiend']) {
    assert.ok(p.achievements[id], `earns ${id}`)
  }
  assert.ok(res.newAchievements.some((a) => a.id === 'curse-collector'))
  assert.deepEqual(ids(res.newScenarios), ['descent', 'guild-gauntlet'], 'clearing relics unlocks Descent; Curse Collector unlocks Guild Gauntlet')
  assert.equal(scenarioUnlocked(scenario('guild-gauntlet'), p), true)
  // Full House requires 2+ active heroes; a two-player wipe earns nothing but first-wipe.
  const q = emptyProfile()
  const wipe = recordRun(q, {
    scenario: scenario('vault'), win: false, demo: false,
    cleared: 1, kills: 7, time: 44, coinsEarned: 12,
    cursesPicked: 1, curseSeen: 1, weaponsBought: 1,
    downs: 2, activePlayers: 2, survivors: 0,
  })
  assert.equal(wipe.paid, 0)
  assert.equal(q.purse, 0)
  assert.deepEqual(q.cleared, {}, 'a wipe does not clear the scenario')
  assert.equal(q.stats.runs, 1)
  assert.equal(q.stats.wins, 0)
  assert.equal(q.stats.wipes, 1)
  assert.deepEqual(q.stats.bosses, { 10: 1 }, 'cleared maps still count their bosses on a wipe')
  assert.deepEqual(ids(wipe.newAchievements), ['first-wipe'])
  assert.deepEqual(wipe.newScenarios, [])
  assert.equal(q.recent[0].win, false)
})

test('demo runs never touch the profile, and repeated wins update bests/ranks/recent', () => {
  const p = emptyProfile()
  const demo = recordRun(p, { ...WIN_SWEEP, demo: true })
  assert.equal(demo.skipped, true)
  assert.deepEqual(p, emptyProfile())
  assert.equal(recordRun(p, { ...WIN_SWEEP, scenario: null }).skipped, true)

  // Five wins: slower first, faster second, then three more; rank climbs.
  recordRun(p, WIN_SWEEP)
  recordRun(p, { ...WIN_SWEEP, time: 30, kills: 12 })
  assert.deepEqual(p.best.sweep, { time: 30, kills: 12 }, 'best win takes the faster time')
  assert.equal(p.recent.length, 2)
  assert.equal(p.recent[0].time, 30, 'recent is newest-first')
  recordRun(p, { ...WIN_SWEEP, time: 45 })
  assert.deepEqual(p.best.sweep, { time: 30, kills: 12 }, 'a slower win does not replace the best')
  assert.equal(guildRank(p).title, 'Reliable Paws')
  assert.equal(guildRank(p).wins, 3)
  assert.equal(guildRank(p).next.title, 'Guild Regulars')
  recordRun(p, WIN_SWEEP)
  recordRun(p, WIN_SWEEP)
  assert.equal(p.stats.wins, 5)
  assert.ok(p.achievements.veteran, 'five wins earns Guild Veteran')
  assert.equal(guildRank(p).title, 'Guild Regulars')
  for (let i = 0; i < 10; i++) recordRun(p, WIN_SWEEP)
  assert.equal(p.recent.length, RECENT_LIMIT, 'recent history is capped')
  assert.ok(p.purse <= 99999)
  // A quick check that the payout cap is enforced.
  p.purse = 99990
  recordRun(p, WIN_SWEEP)
  assert.equal(p.purse, 99999)
})

test('achievement progress reports counts for every goal type', () => {
  const p = emptyProfile()
  const ach = (id) => ACHIEVEMENTS.find((a) => a.id === id)
  assert.deepEqual(achievementProgress(ach('first-win'), p), { current: 0, target: 1, unlocked: false, done: false })
  assert.deepEqual(achievementProgress(ach('glade-sweeper'), p), { current: 0, target: 1, unlocked: false, done: false })
  assert.deepEqual(achievementProgress(ach('boss-hunter'), p), { current: 0, target: 5, unlocked: false, done: false })
  assert.deepEqual(achievementProgress(ach('cart-fiend'), p), { current: 0, target: 3, unlocked: false, done: false })
  assert.deepEqual(achievementProgress(ach('cartographer'), p), { current: 0, target: SCENARIOS.length, unlocked: false, done: false })
  assert.deepEqual(achievementProgress(ach('full-house'), p), { current: 0, target: 1, unlocked: false, done: false })
  assert.equal(achievementProgress(ach('full-house'), p, { fullHouse: true }).done, true, 'run flag can satisfy a run goal')
  p.stats.bosses = { 9: 1, 10: 1, 11: 1, 12: 1, 13: 1 }
  p.stats.wins = 2
  p.stats.weaponsBought = 3
  p.cleared = { sweep: 1, relics: 1 }
  assert.deepEqual(achievementProgress(ach('boss-hunter'), p), { current: 5, target: 5, unlocked: false, done: true })
  assert.equal(achievementProgress(ach('cart-fiend'), p).done, true)
  assert.deepEqual(achievementProgress(ach('cartographer'), p), { current: 2, target: 7, unlocked: false, done: false })
  assert.equal(achievementProgress(ach('veteran'), p).current, 2)
  p.achievements['first-win'] = 1
  assert.deepEqual(achievementProgress(ach('first-win'), p), { current: 1, target: 1, unlocked: true, done: true })
})

test('profile summary and rank expose the numbers the lobby/map/ledger need', () => {
  const p = emptyProfile()
  p.purse = 37
  p.cleared = { sweep: 2, vault: 1 }
  p.stats.wins = 3
  p.stats.runs = 4
  p.stats.wipes = 1
  p.stats.bosses = { 9: 1, 10: 1 }
  p.stats.weaponsBought = 2
  p.achievements = { 'first-win': 1, 'glade-sweeper': 1, 'vault-breaker': 1 }
  const s = profileSummary(p)
  assert.equal(s.purse, 37)
  assert.equal(s.wins, 3)
  assert.equal(s.runs, 4)
  assert.equal(s.wipes, 1)
  assert.equal(s.clearedScenarios, 2)
  assert.equal(s.scenariosUnlocked, 5, 'starters + skirmish + gauntlet')
  assert.equal(s.scenarioTotal, 7)
  assert.equal(s.achievements, 3)
  assert.equal(s.achievementTotal, ACHIEVEMENTS.length)
  assert.equal(s.bosses, 2)
  assert.equal(s.bossTotal, 5)
  assert.equal(s.rank.title, 'Reliable Paws')
  assert.equal(guildRank({ stats: { wins: 0 } }).title, 'Fresh Guild')
  assert.equal(guildRank({ stats: { wins: 10 } }).title, 'Guild Legends')
  assert.equal(guildRank({ stats: { wins: 10 } }).next, null)
  assert.equal(normalizeProfile(p).achievements['first-win'], 1)
  assert.equal(DEFAULT_CONTRACT_ID, 'relics')
})

test('scenario modifiers stay within the supported schema', () => {
  const allowed = new Set(['startCoins', 'extraEnemies'])
  for (const s of SCENARIOS) {
    for (const key of Object.keys(s.mods || {})) assert.ok(allowed.has(key), `${s.id} modifier ${key} is supported`)
    assert.ok((s.mods?.startCoins || 0) >= 0)
    assert.ok(Array.isArray(s.modNotes), `${s.id} has modifier notes`)
    assert.equal(s.modNotes.length > 0, Object.keys(s.mods || {}).length > 0, `${s.id} mod notes match its mods`)
    // Current design: boss rooms have no non-boss adds, so no scenario may
    // reinforce a map. (The shell hook remains for future non-boss rooms.)
    assert.deepEqual(s.mods?.extraEnemies || {}, {}, `${s.id} must not add non-boss enemies`)
  }
})
