// Persistent guild profile for Paw & Bone: purse, clears, badges, best runs,
// lifetime stats and the rules that unlock new scenario pins. Kept DOM-free so
// Node tests cover migration, persistence, unlocks and achievements directly.
import { SCENARIOS, ACHIEVEMENTS, FLOOR_BOSSES, GUILD_RANKS } from './data.js?v=0.19.0'

export const PROFILE_KEY = 'pawbone.profile.v1'
export const LEGACY_PURSE_KEY = 'pawbone.guild-purse.v1'
export const LEGACY_CLEARED_KEY = 'pawbone.contracts-cleared.v1'
export const PROFILE_VERSION = 1
export const RECENT_LIMIT = 8

const BOSS_IDS = Array.from(new Set(Object.values(FLOOR_BOSSES).flat()))

function int(value, min = 0, max = Number.MAX_SAFE_INTEGER) {
  const n = Math.floor(Number(value) || 0)
  return Math.max(min, Math.min(max, n))
}

function emptyStats() {
  return { runs: 0, wins: 0, wipes: 0, kills: 0, mapsCleared: 0, coinsEarned: 0, cursesPicked: 0, weaponsBought: 0, bosses: {} }
}

export function emptyProfile() {
  return {
    version: PROFILE_VERSION,
    purse: 0,
    cleared: {},
    achievements: {},
    best: {},
    stats: emptyStats(),
    recent: [],
  }
}

function normalizeCleared(raw) {
  const out = {}
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return out
  for (const [id, n] of Object.entries(raw)) {
    const count = int(n, 0, 9999)
    if (id && count > 0) out[id] = count
  }
  return out
}

function normalizeAchievements(raw) {
  const out = {}
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return out
  for (const [id, v] of Object.entries(raw)) {
    if (!id || !v) continue
    const stamp = Number(v)
    out[id] = Number.isFinite(stamp) && stamp > 0 ? Math.floor(stamp) : 1
  }
  return out
}

function normalizeBest(raw) {
  const out = {}
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return out
  for (const [id, b] of Object.entries(raw)) {
    if (!id || !b || typeof b !== 'object') continue
    const time = Number(b.time)
    const kills = int(b.kills, 0, 999999)
    if (Number.isFinite(time) && time >= 0) out[id] = { time: Math.round(time * 100) / 100, kills }
  }
  return out
}

function normalizeRecent(raw) {
  if (!Array.isArray(raw)) return []
  const out = []
  for (const r of raw) {
    if (!r || typeof r !== 'object') continue
    const scenario = typeof r.scenario === 'string' ? r.scenario : ''
    const def = SCENARIOS.find((s) => s.id === scenario)
    out.push({
      scenario,
      name: typeof r.name === 'string' && r.name ? r.name : def?.name || scenario || 'Contract',
      win: !!r.win,
      time: Math.max(0, Math.round(Number(r.time) || 0)),
      kills: int(r.kills, 0, 999999),
      coins: int(r.coins, 0, 999999),
      cleared: int(r.cleared, 0, 99),
      reward: int(r.reward, 0, 99999),
      at: int(r.at, 0, Number.MAX_SAFE_INTEGER),
    })
  }
  return out.slice(0, RECENT_LIMIT)
}

/** Sanitize a raw saved object into the current schema (never throws). */
export function normalizeProfile(raw) {
  const p = emptyProfile()
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return p
  p.purse = int(raw.purse, 0, 99999)
  p.cleared = normalizeCleared(raw.cleared)
  p.achievements = normalizeAchievements(raw.achievements)
  p.best = normalizeBest(raw.best)
  const rawStats = raw.stats && typeof raw.stats === 'object' ? raw.stats : {}
  p.stats.runs = int(rawStats.runs, 0)
  p.stats.wins = int(rawStats.wins, 0)
  p.stats.wipes = int(rawStats.wipes, 0)
  p.stats.kills = int(rawStats.kills, 0)
  p.stats.mapsCleared = int(rawStats.mapsCleared, 0)
  p.stats.coinsEarned = int(rawStats.coinsEarned, 0)
  p.stats.cursesPicked = int(rawStats.cursesPicked, 0)
  p.stats.weaponsBought = int(rawStats.weaponsBought, 0)
  if (rawStats.bosses && typeof rawStats.bosses === 'object' && !Array.isArray(rawStats.bosses)) {
    for (const [id, v] of Object.entries(rawStats.bosses)) if (v) p.stats.bosses[id] = 1
  }
  p.recent = normalizeRecent(raw.recent)
  return p
}

/** Old saves only had a purse and per-contract clear counts. */
function readLegacy(store) {
  let purseRaw = null
  let clearedRaw = null
  try {
    purseRaw = store?.getItem(LEGACY_PURSE_KEY)
    clearedRaw = store?.getItem(LEGACY_CLEARED_KEY)
  } catch {
    return null
  }
  if (purseRaw == null && clearedRaw == null) return null
  const purse = int(purseRaw, 0, 99999)
  let cleared = {}
  try {
    cleared = normalizeCleared(JSON.parse(clearedRaw || '{}'))
  } catch {
    cleared = {}
  }
  return { purse, cleared }
}

function migrateLegacy(legacy) {
  const p = emptyProfile()
  p.purse = int(legacy.purse, 0, 99999)
  p.cleared = normalizeCleared(legacy.cleared)
  // The old records only knew wins and clears; infer the stats/achievements
  // that are deterministically implied so returning players keep their progress.
  let wins = 0
  let mapsCleared = 0
  for (const [id, count] of Object.entries(p.cleared)) {
    const sc = SCENARIOS.find((s) => s.id === id)
    wins += count
    if (sc) {
      mapsCleared += count * sc.maps.length
      for (const floor of sc.maps) for (const b of FLOOR_BOSSES[floor] || []) p.stats.bosses[String(b)] = 1
    }
  }
  p.stats.wins = wins
  p.stats.runs = wins
  p.stats.mapsCleared = mapsCleared
  unlockAchievements(p, null)
  return p
}

/**
 * Read the saved profile. If only the v0.8.x purse/cleared keys exist, migrate
 * them, infer their clears/wins/bosses/badges and write the new profile once.
 * Corrupt or blocked storage falls back to a clean profile.
 */
export function loadProfile(storage = null) {
  try {
    const store = storage || globalThis.localStorage
    let raw = null
    let parsed = false
    try {
      const text = store?.getItem(PROFILE_KEY)
      if (text != null) {
        raw = JSON.parse(text)
        if (raw && typeof raw === 'object' && !Array.isArray(raw)) parsed = true
      }
    } catch {
      parsed = false
    }
    if (parsed) return normalizeProfile(raw)
    const legacy = readLegacy(store)
    if (legacy) {
      const migrated = migrateLegacy(legacy)
      try { saveProfile(migrated, store) } catch {}
      return migrated
    }
    return emptyProfile()
  } catch {
    return emptyProfile()
  }
}

/** Persist the profile. Returns false when storage is blocked. */
export function saveProfile(profile, storage = null) {
  try {
    const store = storage || globalThis.localStorage
    const clean = normalizeProfile(profile)
    store?.setItem(PROFILE_KEY, JSON.stringify(clean))
    return true
  } catch {
    return false
  }
}

/** Starting a contract empties the purse into the shared coin tin. */
export function spendPurse(profile) {
  const bonus = Math.max(0, Math.floor(Number(profile?.purse) || 0))
  if (profile) profile.purse = 0
  return bonus
}

/** Is this scenario's unlock requirement met? */
export function scenarioUnlocked(scenario, profile) {
  const req = scenario?.requires
  if (!req) return true
  if (req.type === 'clear') return (Number(profile?.cleared?.[req.id]) || 0) > 0
  if (req.type === 'wins') return (Number(profile?.stats?.wins) || 0) >= Math.max(1, Number(req.count) || 1)
  if (req.type === 'achievement') return !!(profile?.achievements?.[req.id])
  return true
}

/** Human-readable unlock requirement plus progress (for the map/ledger). */
export function requirementStatus(scenario, profile) {
  const req = scenario?.requires
  if (!req) return { met: true, text: 'Open from the start', current: 1, target: 1 }
  if (req.type === 'clear') {
    const def = SCENARIOS.find((s) => s.id === req.id)
    const current = (Number(profile?.cleared?.[req.id]) || 0) > 0 ? 1 : 0
    return { met: current >= 1, text: `Clear ${def?.name || req.id}`, current, target: 1 }
  }
  if (req.type === 'wins') {
    const target = Math.max(1, Number(req.count) || 1)
    const current = Math.min(target, Number(profile?.stats?.wins) || 0)
    return { met: current >= target, text: target === 1 ? 'Win any contract' : `Win ${target} contracts`, current, target }
  }
  if (req.type === 'achievement') {
    const def = ACHIEVEMENTS.find((a) => a.id === req.id)
    const current = profile?.achievements?.[req.id] ? 1 : 0
    return { met: current >= 1, text: `Earn the ${def?.name || req.id} badge`, current, target: 1 }
  }
  return { met: false, text: 'Locked', current: 0, target: 1 }
}

export function unlockedScenarios(profile) {
  return SCENARIOS.filter((s) => scenarioUnlocked(s, profile))
}

/** Progress for one badge, used by the ledger and unlock evaluation. */
export function achievementProgress(achievement, profile, lastRun = null) {
  const goal = achievement?.goal || {}
  const unlocked = !!(profile?.achievements?.[achievement?.id])
  const stats = profile?.stats || emptyStats()
  let current = 0
  let target = 1
  if (goal.type === 'wins') {
    target = Math.max(1, Number(goal.count) || 1)
    current = Number(stats.wins) || 0
  } else if (goal.type === 'clear') {
    target = 1
    current = (Number(profile?.cleared?.[goal.scenario]) || 0) > 0 ? 1 : 0
  } else if (goal.type === 'bosses') {
    target = Math.max(1, Number(goal.count) || 1)
    current = Object.keys(stats.bosses || {}).length
  } else if (goal.type === 'wipes') {
    target = Math.max(1, Number(goal.count) || 1)
    current = Number(stats.wipes) || 0
  } else if (goal.type === 'lifetime') {
    target = Math.max(1, Number(goal.count) || 1)
    current = Number(stats[goal.stat]) || 0
  } else if (goal.type === 'run') {
    target = 1
    current = unlocked || (lastRun && lastRun[goal.flag]) ? 1 : 0
  } else if (goal.type === 'allScenarios') {
    target = SCENARIOS.length
    current = SCENARIOS.filter((s) => (Number(profile?.cleared?.[s.id]) || 0) > 0).length
  }
  current = Math.max(0, Math.min(target, Math.floor(current)))
  if (unlocked) current = target
  return { current, target, unlocked, done: unlocked || current >= target }
}

/** Evaluate all badges against the profile (+ optional per-run flags). */
export function unlockAchievements(profile, lastRun = null) {
  const unlocked = []
  for (const a of ACHIEVEMENTS) {
    if (profile.achievements?.[a.id]) continue
    const pr = achievementProgress(a, profile, lastRun)
    if (pr.done) {
      profile.achievements = profile.achievements || {}
      profile.achievements[a.id] = Date.now()
      unlocked.push(a)
    }
  }
  return unlocked
}

/**
 * Fold a finished run into the profile: stats, bosses, bests, recent history,
 * win payout + clear count, badges and newly unlocked scenarios. Demo runs are
 * ignored; returns `{ skipped, paid, reward, newAchievements, newScenarios }`.
 * The caller persists the profile with saveProfile().
 */
export function recordRun(profile, run = {}) {
  const skipped = { skipped: true, paid: 0, reward: 0, newAchievements: [], newScenarios: [], profile }
  const scenario = run.scenario
  if (!profile || run.demo || !scenario?.id) return skipped

  const stats = profile.stats || (profile.stats = emptyStats())
  profile.cleared = profile.cleared || {}
  profile.achievements = profile.achievements || {}
  profile.best = profile.best || {}
  profile.recent = Array.isArray(profile.recent) ? profile.recent : []
  const beforeUnlocked = new Set(unlockedScenarios(profile).map((s) => s.id))

  const win = !!run.win
  const cleared = int(run.cleared, 0, 99)
  const kills = int(run.kills, 0, 999999)
  const coinsEarned = int(run.coinsEarned, 0, 999999)
  const time = Math.max(0, Math.round(Number(run.time) || 0))
  const cursesPicked = int(run.cursesPicked, 0, 9999)
  const weaponsBought = int(run.weaponsBought, 0, 9999)
  const downs = int(run.downs, 0, 9999)
  const activePlayers = int(run.activePlayers, 0, 4)
  const survivors = int(run.survivors, 0, 4)

  stats.runs += 1
  if (win) stats.wins += 1
  else stats.wipes += 1
  stats.kills += kills
  stats.mapsCleared += cleared
  stats.coinsEarned += coinsEarned
  stats.cursesPicked += cursesPicked
  stats.weaponsBought += weaponsBought
  stats.bosses = stats.bosses || {}
  const maps = Array.isArray(scenario.maps) ? scenario.maps : []
  for (let i = 0; i < Math.min(cleared, maps.length); i++) {
    for (const boss of FLOOR_BOSSES[maps[i]] || []) stats.bosses[String(boss)] = 1
  }

  let paid = 0
  if (win) {
    paid = Math.max(0, Math.floor(Number(scenario.reward) || 0))
    profile.purse = Math.min(99999, Math.max(0, Math.floor(Number(profile.purse) || 0)) + paid)
    profile.cleared[scenario.id] = (Number(profile.cleared[scenario.id]) || 0) + 1
    const best = profile.best[scenario.id]
    if (!best || (time > 0 && (best.time <= 0 || time < best.time))) profile.best[scenario.id] = { time, kills }
  }
  profile.recent.unshift({
    scenario: scenario.id,
    name: scenario.name || scenario.id,
    win,
    time,
    kills,
    coins: coinsEarned,
    cleared,
    reward: paid,
    at: Date.now(),
  })
  if (profile.recent.length > RECENT_LIMIT) profile.recent.length = RECENT_LIMIT

  const flags = {
    fullHouse: win && activePlayers >= 2 && survivors === activePlayers,
    noDowns: win && downs === 0,
    bothCurses: ((Number(run.curseSeen) || 0) & 3) === 3,
  }
  const newAchievements = unlockAchievements(profile, flags)
  const afterUnlocked = unlockedScenarios(profile)
  const newScenarios = afterUnlocked.filter((s) => !beforeUnlocked.has(s.id))
  return { skipped: false, paid, reward: paid, newAchievements, newScenarios, profile }
}

/** Current guild rank by contract wins, plus the next rank threshold. */
export function guildRank(profile) {
  const wins = Math.max(0, Math.floor(Number(profile?.stats?.wins) || 0))
  let index = 0
  for (let i = 0; i < GUILD_RANKS.length; i++) if (wins >= GUILD_RANKS[i].wins) index = i
  const next = GUILD_RANKS[index + 1] || null
  return {
    index,
    title: GUILD_RANKS[index].title,
    wins,
    next: next ? { title: next.title, wins: next.wins } : null,
  }
}

/** Counts used by the lobby card, map header and ledger. */
export function profileSummary(profile) {
  const p = normalizeProfile(profile)
  const rank = guildRank(p)
  const unlocked = unlockedScenarios(p)
  const achievementCount = ACHIEVEMENTS.filter((a) => p.achievements[a.id]).length
  const bosses = BOSS_IDS.filter((id) => p.stats.bosses[String(id)]).length
  return {
    purse: p.purse,
    wins: p.stats.wins,
    runs: p.stats.runs,
    wipes: p.stats.wipes,
    clearedScenarios: SCENARIOS.filter((s) => (p.cleared[s.id] || 0) > 0).length,
    scenariosUnlocked: unlocked.length,
    scenarioTotal: SCENARIOS.length,
    achievements: achievementCount,
    achievementTotal: ACHIEVEMENTS.length,
    bosses,
    bossTotal: BOSS_IDS.length,
    rank,
  }
}
