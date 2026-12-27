import { loadEngine, PHASE } from './engine.js?v=0.19.0'
import { InputManager } from './input.js?v=0.19.0'
import { Renderer } from './render.js?v=0.19.0'
import { botInputs, resetBotNav } from './bots.js?v=0.19.0'
import { classifyPulse } from './feedback.js?v=0.19.0'
import {
  GAME_TITLE, PLAYER_SLOTS, WEAPONS, ABILITIES, CURSES, BLESSINGS,
  AUDIO, FLOOR_ROSTERS, FLOOR_SKIRMISH_ROSTERS, FLOOR_SIDE_ROSTERS, FLOOR_NAMES, FLOOR_BOSSES, FLOOR_PICKUP_KINDS,
  BOSS_INFO, bossPhaseBounds,
  SCENARIOS, ACHIEVEMENTS, DEFAULT_SCENARIO_ID,
  FALLBACK_PICKUP_SPAWNS, STATIC_IMAGES, decodeBlessingPack, decodeExtraBlessingPack, decodeThirdBlessingPack, formatTime,
} from './data.js?v=0.19.0'
import { routeFor, routePosition, isFinalMap, isFinalStage, nextMap, nextStage, SIDE_STAGE } from './contracts.js?v=0.19.0'
import {
  emptyProfile, loadProfile, saveProfile, spendPurse, recordRun,
  scenarioUnlocked, requirementStatus, achievementProgress, guildRank, profileSummary,
} from './profile.js?v=0.19.0'
import { weaponVitals, vitalsModified } from './vitals.js?v=0.19.0'
import {
  killerDescriptor, heroIdleSprite, heroDownedSprite, hazardCrop,
} from './killers.js?v=0.19.0'

const $ = (id) => document.getElementById(id)
const STEP = 1 / 60
const PICKUP_RADIUS = 28
// Magnet Paws (blessing 10) adds 20px pickup reach per stack, matching Blood.
// Butterfingers (curse kind 8, bit 128) shortens the reach by 12px (min 12px).
function pickupReach(p) {
  const extra = p?.blessingPack2 || 0
  let reach = PICKUP_RADIUS + Math.min((extra >>> 4) & 0xf, 3) * 20
  if ((p?.curse || 0) & (1 << 7)) reach = Math.max(12, reach - 12)
  return reach
}

// Effective maximum ability cooldown: Short Fuse (curse kind 6, bit 32) slows
// recharge by 35%; Quick Wit (blessing 13, pack3 nibble 0) speeds it up by 15%
// per stack, capped at 3 stacks (-45%). Mirrors Blood's activate_ability.
function abilityMaxCd(p) {
  const base = ABILITIES[p?.abilityId]?.cd || 1
  let cd = base * ((p?.curse || 0) & (1 << 5) ? 1.35 : 1)
  const qw = Math.min(((p?.blessingPack3 || 0) >>> 0) & 0xf, 3)
  if (qw > 0) cd *= 1 - 0.15 * qw
  return cd
}

const canvas = $('game')
const stage = $('stage')
const startEl = $('start')
const startParty = $('start-party')
const startProfile = $('start-profile')
const menuNew = $('menu-new')
const menuNewNote = $('menu-new-note')
const menuUnlocks = $('menu-unlocks')
const menuUnlocksNote = $('menu-unlocks-note')
const menuAbout = $('menu-about')
const startMenuEls = [...document.querySelectorAll('.start-item')]
const aboutEl = $('about')
const aboutClose = $('about-close')
const lobby = $('lobby')
const lobbyBack = $('lobby-back')
const lobbySlots = $('lobby-slots')
const lobbyRoster = $('lobby-roster')
const joinKbmBtn = $('join-kbm')
const lobbyHint = $('lobby-hint')
const startBtn = $('start-btn')
const demoBtn = $('demo-btn')
const padTestBtn = $('pad-test-btn')
const fullscreenBtn = $('fullscreen-btn')
const padTest = $('pad-test')
const padTestSummary = $('pad-test-summary')
const padTestBody = $('pad-test-body')
const padTestClose = $('pad-test-close')
const contractBoard = $('contract-board')
const contractMeta = $('contract-meta')
const contractBack = $('contract-back')
const mapNodes = $('map-nodes')
const scenarioDetail = $('scenario-detail')
const mapLedgerBtn = $('map-ledger-btn')
const hud = $('hud')
const hudTop = $('hud-top')
const hudButtons = $('hud-buttons')
const hudStatus = $('hud-status')
const mapPrompt = $('map-prompt')
const bossHud = $('boss-hud')
const bossBanner = $('boss-banner')
const shopGuide = $('shop-guide')
const shopGuideBtn = $('shop-guide-btn')
const pauseBtn = $('pause-btn')
const shopGuideBody = $('shop-guide-body')
const shopGuideMeta = $('shop-guide-meta')
const shopGuideClose = $('shop-guide-close')
const tooltip = $('tooltip')
const pauseEl = $('pause')
const pauseTitle = $('pause-title')
const pauseMeta = $('pause-meta')
const pausePlayers = $('pause-players')
const pauseResume = $('pause-resume')
const pauseAbandon = $('pause-abandon')
const endEl = $('end')
const endPanel = $('end-panel')
const endKicker = $('end-kicker')
const endTitle = $('end-title')
const endSub = $('end-sub')
const endStats = $('end-stats')
const endKillers = $('end-killers')
const endPicks = $('end-picks')
const endUnlocks = $('end-unlocks')
const endPadHint = $('end-pad-hint')
const againBtn = $('again-btn')
const boardBtn = $('board-btn')
const lobbyBtn = $('lobby-btn')
const toast = $('toast')
const audioHint = $('audio-hint')
const ledger = $('ledger')
const ledgerMeta = $('ledger-meta')
const ledgerBody = $('ledger-body')
const ledgerClose = $('ledger-close')
const loading = $('loading')

let engine
let renderer
let input
let rooms = []
let skirmishRooms = []
let sideRooms = []
let shopRoom = null
let enemyMeta = {}
let currentRoom = null
let mapKind = 'combat'
let snap = null
let mode = 'lobby'
let startScreen = true
let startFocus = 0
let startActivateAt = -Infinity
let lobbyActivateAt = -Infinity
let aboutOpen = false
let navLockUntil = 0
let paused = false
let guideOpen = false
let run = null
let acc = 0
let lastT = 0
let prev = null
let lastShot = 0
let lastEnemyShot = 0
let toastTimer = 0
let bossBannerTimer = 0
let bossHudSig = ''
let autoDemo = false
let demoSeed = 0xC0FFEE
let autoDemoInteract = true
let pauseLockUntil = 0
let profile = emptyProfile()
let lobbyHeroes = [0, 1, 2, 3]
let mapIndex = 1
let lastScenarioId = DEFAULT_SCENARIO_ID
let ledgerOpen = false
let endFocus = 0
let pauseFocus = 0
let padTestOpen = false
let padTestLastUpdate = 0
let padTestLastSummary = ''
let padTestLastBody = ''

const music = {}
let currentMusic = null
let audioBlocked = false

// ---------------------------------------------------------------------------
// Small utilities
// ---------------------------------------------------------------------------

function show(el) { el.classList.remove('hidden') }
function hide(el) { el.classList.add('hidden') }
function esc(v) {
  return String(v).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]))
}
function tipEncode(html) { return encodeURIComponent(html) }
function tipAttr(title, desc) {
  return ` data-tip="${tipEncode(`<b>${esc(title)}</b>${esc(desc)}`)}"`
}
function encodeTipHTML(html) { return ` data-tip="${tipEncode(html)}"` }

// ---------------------------------------------------------------------------
// TV / fullscreen layout + resilient menu activation
// ---------------------------------------------------------------------------
function isTvLike() {
  try {
    if (matchMedia('(hover: none)').matches) return true
    if (matchMedia('(pointer: coarse)').matches) return true
  } catch {}
  return /Android|TV|Shield|AFT|Google TV|SmartTV/i.test(navigator.userAgent || '')
}
function fullscreenElement() {
  return document.fullscreenElement || document.webkitFullscreenElement || document.msFullscreenElement || null
}
function enterFullscreen() {
  if (fullscreenElement()) return Promise.resolve(true)
  const el = document.documentElement
  const fn = el.requestFullscreen || el.webkitRequestFullscreen || el.msRequestFullscreen
  if (!fn) return Promise.resolve(false)
  try {
    const res = fn.call(el)
    if (res && typeof res.then === 'function') return res.then(() => true).catch(() => false)
    return Promise.resolve(true)
  } catch { return Promise.resolve(false) }
}
function exitFullscreen() {
  if (!fullscreenElement()) return Promise.resolve(true)
  const fn = document.exitFullscreen || document.webkitExitFullscreen || document.msExitFullscreen
  if (!fn) return Promise.resolve(false)
  try {
    const res = fn.call(document)
    if (res && typeof res.then === 'function') return res.then(() => true).catch(() => false)
    return Promise.resolve(true)
  } catch { return Promise.resolve(false) }
}
let autoFullscreenTried = false
function maybeAutoFullscreen() {
  if (autoFullscreenTried || fullscreenElement() || !isTvLike()) return
  autoFullscreenTried = true
  enterFullscreen().then((ok) => { if (!ok) autoFullscreenTried = false })
}
function restoreStartFocus() {
  if (mode === 'lobby' && startScreen && !aboutOpen && !ledgerOpen && !padTestOpen) syncStartFocus()
}
function toggleFullscreen() {
  if (fullscreenElement()) { exitFullscreen(); return }
  enterFullscreen().then((ok) => {
    if (!ok) {
      showToast('Fullscreen is not available in this browser — use its own fullscreen control.', 2600)
      restoreStartFocus()
    }
  })
}
function syncFullscreenButton() {
  if (!fullscreenBtn) return
  fullscreenBtn.textContent = fullscreenElement() ? 'Exit fullscreen' : 'Fullscreen'
}
function fitStage() {
  // TV browsers can report a layout viewport larger than what they actually
  // show (desktop mode, page zoom, browser chrome). visualViewport is the
  // visible area, so centre and scale the 1280x720 stage against that.
  const vv = window.visualViewport
  const vw = Math.max(1, (vv && vv.width > 0 ? vv.width : 0) || window.innerWidth || document.documentElement?.clientWidth || 1280)
  const vh = Math.max(1, (vv && vv.height > 0 ? vv.height : 0) || window.innerHeight || document.documentElement?.clientHeight || 720)
  const ox = vv ? (vv.offsetLeft || 0) : 0
  const oy = vv ? (vv.offsetTop || 0) : 0
  const s = Math.min(vw / 1280, vh / 720)
  stage.style.left = `${ox + vw / 2}px`
  stage.style.top = `${oy + vh / 2}px`
  stage.style.transform = `translate(-50%, -50%) scale(${s})`
}
/**
 * Bind a press to click, pointerup, mouseup and touchend, with a short dedupe
 * window. TV browsers and remote pointers sometimes deliver a pointer/touch
 * press without a following click event; native clicks still work normally.
 */
function bindPress(el, fn) {
  if (!el) return
  let last = -Infinity
  const run = (e) => {
    if (e.type === 'pointerup' && e.pointerType === 'mouse' && e.button !== 0) return
    if (e.type === 'mouseup' && e.button !== 0) return
    const now = performance.now()
    if (now - last < 400) return
    last = now
    fn(e)
  }
  el.addEventListener('click', run)
  el.addEventListener('pointerup', run)
  el.addEventListener('mouseup', run)
  el.addEventListener('touchend', run, { passive: true })
}
let lastNativeClickAt = 0
/**
 * Fallback for delegated controls (map pins, hero arrows, "Take contract"):
 * if a pointer/mouse release did not produce a click, synthesize one on the
 * nearest button/control. A real click within 180ms cancels the fallback.
 */
function installPointerClickFallback() {
  addEventListener('click', () => { lastNativeClickAt = performance.now() }, true)
  const schedule = (e) => {
    if (e.type === 'pointerup' && e.pointerType === 'mouse' && e.button !== 0) return
    if (e.type === 'mouseup' && e.button !== 0) return
    const target = e.target?.closest?.('button, a, .scenario-node, .hero-arrow')
    if (!target || target.disabled) return
    const prior = lastNativeClickAt
    setTimeout(() => {
      if (lastNativeClickAt === prior) {
        try { target.click() } catch {}
      }
    }, 180)
  }
  addEventListener('pointerup', schedule, true)
  addEventListener('mouseup', schedule, true)
}

function showToast(text, ms = 2200) {
  if (!text) return
  clearTimeout(toastTimer)
  toast.textContent = text
  show(toast)
  toastTimer = setTimeout(() => hide(toast), ms)
}
function hideToast() { clearTimeout(toastTimer); hide(toast) }

function showAudioHint(on) {
  if (!audioHint) return
  audioHint.classList.toggle('hidden', !on)
}

// Browsers can block audible media until a click/key (user activation). A
// controller button does not count as activation, so a pad-only start can be
// silent: flag it, tell the player how to unlock sound, and retry the music
// as soon as a remote OK / keyboard key / pointer press happens.
function playAudio(a) {
  let p
  try { p = a.play() } catch { return }
  if (p && typeof p.catch === 'function') {
    p.catch((err) => {
      if (err && err.name === 'NotAllowedError') {
        audioBlocked = true
        showAudioHint(true)
      }
    })
  }
}

function unlockAudio() {
  if (!audioBlocked) return
  audioBlocked = false
  showAudioHint(false)
  if (currentMusic) playAudio(currentMusic)
}

const MUSIC_VOLUME = 0.36
/**
 * Vault skirmish (Owlbear) and guardian (Griffin) rooms open on the boss theme;
 * other maps switch to it at the first phase shift. The vault's optional side
 * room has no boss, so it keeps the fight loop.
 */
function combatMusicKey(floor = snap?.floor, s = snap, stage = run?.phase) {
  if (floor === 4 && stage !== SIDE_STAGE) return 'boss'
  return s?.enemies?.some((e) => BOSS_INFO[e.kind] && e.phase >= 2) ? 'boss' : 'fight'
}
function playMusic(key) {
  if (!AUDIO[key] || typeof Audio === 'undefined') return
  if (!music[key]) {
    const a = new Audio(AUDIO[key])
    a.loop = true
    a.volume = MUSIC_VOLUME
    music[key] = a
  }
  const a = music[key]
  if (currentMusic === a) return
  stopMusic()
  currentMusic = a
  try { a.currentTime = 0 } catch {}
  playAudio(a)
}
function stopMusic() {
  for (const a of Object.values(music)) { try { a.pause() } catch {} }
  currentMusic = null
}
// The v0.13 masters are much louder and bassier than the old loops, so trim the
// effects that would otherwise sit under the new music (or overpower it).
const SFX_TRIM = {
  shoot: 1.45, fireball: 1.4, explosion: 1.25, shock: 1.3,
  pickup: 0.65, blessing: 0.7, coin: 0.9,
  uiConfirm: 0.85, uiBack: 0.9,
}
function sfx(key, volume = 0.45) {
  if (!AUDIO[key] || typeof Audio === 'undefined') return
  try {
    const a = new Audio(AUDIO[key])
    a.volume = Math.max(0, Math.min(0.85, volume * (SFX_TRIM[key] ?? 1)))
    playAudio(a)
  } catch {}
}

// ---------------------------------------------------------------------------
// Room and enemy data
// ---------------------------------------------------------------------------

function normalizeRoom(r, idx = 0) {
    const id = Number(r.id ?? r.floor ?? idx + 1)
    let bg = r.bg || r.background || r.image || ''
    if (bg && !bg.startsWith('assets/')) bg = `assets/rooms/${bg.split('/').pop()}`
    return {
      ...r, id,
      kind: r.kind || 'combat',
      name: r.name || FLOOR_NAMES[id] || `Floor ${id}`,
      biome: r.biome || '',
      bg,
      solids: r.solids || [],
      covers: r.covers || [],
      hazards: r.hazards || [],
      enemySpawns: r.enemySpawns || [],
      pickupSpawns: r.pickupSpawns || null,
    }
}

function normalizeRooms(raw) {
  const list = Array.isArray(raw) ? raw : (raw.floors || raw.rooms || Object.values(raw || {}))
  return list.map((r, idx) => normalizeRoom(r, idx)).sort((a, b) => a.id - b.id)
}

function roomFor(floor) {
  return rooms.find((r) => r.id === floor) || rooms[floor - 1] || rooms[0] || {
    id: floor, name: FLOOR_NAMES[floor] || `Floor ${floor}`, bg: '',
    solids: [], covers: [], hazards: [], enemySpawns: [],
  }
}
function floorName(floor) { return roomFor(floor).name }
function skirmishFor(floor) { return skirmishRooms.find((r) => r.id === floor) || roomFor(floor) }
function sideFor(floor) { return sideRooms.find((r) => r.id === floor) || null }
/** Boss chamber named after the map's guardian (the guardian room's destination). */
function guardianChamber(floor) {
  const roster = FLOOR_ROSTERS[floor]
  const guardianKind = roster?.[0] ?? FLOOR_BOSSES[floor]?.[FLOOR_BOSSES[floor].length - 1]
  const boss = BOSS_INFO[guardianKind]
  return boss ? `${boss.name}'s chamber` : 'The guardian'
}
/** Optional treasure/elite room off the skirmish room; its name is used in prompts. */
function sideChamber(floor) { return sideFor(floor)?.name || 'the side chamber' }
/** Two main rooms per map (ROOM 1/2 skirmish, ROOM 2/2 guardian), plus an optional SIDE ROOM. */
function roomLabel() {
  const stage = run?.phase || currentRoom?.stage
  if (stage === 'skirmish') return 'ROOM 1/2'
  if (stage === SIDE_STAGE) return 'SIDE ROOM'
  return 'ROOM 2/2'
}
function enemyName(kind) { return enemyMeta[kind]?.name || enemyMeta[String(kind)]?.name || 'a monster' }

// ---------------------------------------------------------------------------
// Guild heroes, contracts and the saved purse
// ---------------------------------------------------------------------------

/** Chosen hero index (0-7) for a player slot: run selection while playing, lobby selection before. */
function heroIndexFor(slot) {
  if (run && Array.isArray(run.heroes) && run.heroes[slot] != null) return run.heroes[slot]
  return lobbyHeroes[slot] ?? slot
}

/** Hero definition currently controlled by a player slot. */
function heroFor(slot) {
  return PLAYER_SLOTS[heroIndexFor(slot)] || PLAYER_SLOTS[slot] || PLAYER_SLOTS[0]
}

function runHeroDefs() {
  return [0, 1, 2, 3].map((slot) => heroFor(slot))
}

function contractById(id) {
  return SCENARIOS.find((c) => c.id === id) || null
}

function activeContract() {
  return run?.contract || contractById(DEFAULT_SCENARIO_ID) || SCENARIOS[0]
}

function routeCount() {
  return routeFor(activeContract()).length || rooms.length || 4
}

/** Zero-based position of a map on the active contract's route. */
function routePos(floor) {
  const i = routePosition(activeContract(), floor)
  return i >= 0 ? i : Math.max(0, floor - 1)
}

function mapTag(floor) {
  return `MAP ${routePos(floor) + 1}/${routeCount()}`
}

function heroLabel(slot) {
  return heroFor(slot).name
}

/** Heroes already claimed by other joined lobby players. */
function usedHeroes(exceptSlot = -1) {
  const used = new Map()
  for (let i = 0; i < 4; i++) {
    if (i !== exceptSlot && input.joined[i]) used.set(lobbyHeroes[i], i)
  }
  return used
}

function assignHeroForJoin(slot) {
  if (slot < 0 || slot > 3) return
  const used = usedHeroes(slot)
  if (!used.has(lobbyHeroes[slot])) return
  const free = PLAYER_SLOTS.findIndex((_, h) => !used.has(h))
  if (free >= 0) lobbyHeroes[slot] = free
}

/**
 * What each seat would bring right now: joined seats keep their picks, open
 * seats preview the first free hero in join order. The four cards therefore
 * never show duplicate joined heroes, even with the full eight-hero roster.
 */
function projectedHeroes() {
  const out = [0, 1, 2, 3]
  const used = new Set()
  for (let i = 0; i < 4; i++) {
    if (input.joined[i]) {
      out[i] = lobbyHeroes[i]
      used.add(out[i])
    }
  }
  for (let i = 0; i < 4; i++) {
    if (input.joined[i]) continue
    const free = PLAYER_SLOTS.findIndex((_, h) => !used.has(h))
    if (free >= 0) {
      out[i] = free
      used.add(free)
    } else {
      out[i] = lobbyHeroes[i]
    }
  }
  return out
}

function switchHero(slot, dir) {
  if (slot < 0 || slot > 3 || !input.joined[slot]) return
  const cur = lobbyHeroes[slot]
  const next = (cur + dir + PLAYER_SLOTS.length) % PLAYER_SLOTS.length
  if (next === cur) return
  // Taking a hero another joined player holds swaps the two picks, so no two
  // players ever bring the same guild member without a separate join step.
  const other = [0, 1, 2, 3].find((i) => i !== slot && input.joined[i] && lobbyHeroes[i] === next)
  lobbyHeroes[slot] = next
  if (other != null) lobbyHeroes[other] = cur
  renderLobby()
  syncLobbyFocus()
  sfx('uiMove', 0.22)
}

// ---------------------------------------------------------------------------
// Start page and About: the entry menu, saved-guild summary and hero-select link
// ---------------------------------------------------------------------------

function syncStartFocus() {
  const visible = mode === 'lobby' && startScreen && !aboutOpen && !ledgerOpen && !padTestOpen
  startMenuEls.forEach((el, i) => el.classList.toggle('pad-focus', visible && i === startFocus))
  if (visible) {
    // Keep DOM focus on the highlighted item too, so TV remotes/accessibility
    // tools that activate the focused element with Enter/OK still work.
    const el = startMenuEls[startFocus]
    if (el && document.activeElement !== el) {
      try { el.focus({ preventScroll: true }) } catch { el.focus() }
    }
  }
}

function focusStartItem(index) {
  const n = startMenuEls.length || 1
  const next = ((index % n) + n) % n
  const changed = next !== startFocus
  startFocus = next
  syncStartFocus()
  if (changed) sfx('uiMove', 0.2)
}

// Hero select: the primary action is both DOM-focused and highlighted, so a
// TV remote's OK or a pad's A/Start continues without hunting for the button.
function syncLobbyFocus() {
  const visible = mode === 'lobby' && !startScreen && !aboutOpen && !ledgerOpen && !padTestOpen &&
    lobby && !lobby.classList.contains('hidden')
  if (startBtn) startBtn.classList.toggle('pad-focus', visible)
  if (visible && startBtn && document.activeElement !== startBtn) {
    try { startBtn.focus({ preventScroll: true }) } catch { startBtn.focus() }
  }
}

function lobbyPrimaryAction() {
  if (mode !== 'lobby' || startScreen || aboutOpen || ledgerOpen || padTestOpen) return
  const now = performance.now()
  if (now - lobbyActivateAt < 250) return
  lobbyActivateAt = now
  if (input.joinedCount() === 0) joinKeyboard()
  else openGuildMap()
}

function renderStartMenu() {
  if (!startEl) return
  const s = profileSummary(profile)
  const rank = guildRank(profile)
  const saved = (profile?.stats?.runs || 0) > 0
  if (startParty) {
    startParty.innerHTML = PLAYER_SLOTS.map((h) => `<div class="start-hero"><img src="${esc(h.face)}" alt=""><span>${esc(h.name)}</span></div>`).join('')
  }
  if (menuNewNote) menuNewNote.textContent = saved ? 'Continue your saved guild' : 'Start a new guild'
  if (menuUnlocksNote) menuUnlocksNote.textContent = `${s.achievements}/${s.achievementTotal} badges · ${s.scenariosUnlocked}/${s.scenarioTotal} routes open`
  if (startProfile) {
    startProfile.innerHTML = saved
      ? `<span class="start-profile-kicker">SAVED GUILD</span><b>${esc(rank.title)}</b><span>${s.wins} win${s.wins === 1 ? '' : 's'} · progress saved in this browser</span>`
      : `<span class="start-profile-kicker">NEW GUILD</span><span>Progress saves automatically in this browser.</span>`
  }
  syncStartFocus()
}

function openStartPage() {
  if (mode !== 'lobby' && mode !== 'board') return
  mode = 'lobby'
  startScreen = true
  aboutOpen = false
  paused = false
  closePadTest()
  closeLedger()
  hide(lobby); hide(contractBoard); hide(endEl); hide(pauseEl); hide(hud); hide(aboutEl)
  hideToast(); hideTooltip(); hide(mapPrompt)
  startFocus = 0
  navLockUntil = performance.now() + 160
  show(startEl)
  renderStartMenu()
  syncLobbyFocus()
  playMusic('title')
  sfx('uiBack', 0.26)
  if (renderer) renderer.draw(null)
}

function openHeroSelect() {
  if (mode !== 'lobby' || !startScreen) return
  startScreen = false
  aboutOpen = false
  navLockUntil = performance.now() + 160
  closePadTest()
  closeLedger()
  hide(startEl); hide(aboutEl)
  show(lobby)
  renderLobby()
  syncStartFocus()
  syncLobbyFocus()
  sfx('uiConfirm', 0.32)
}

function openAbout() {
  if (mode !== 'lobby' || !startScreen || ledgerOpen) return
  aboutOpen = true
  navLockUntil = performance.now() + 180
  hideToast(); hideTooltip()
  show(aboutEl)
  syncStartFocus()
  sfx('uiConfirm', 0.28)
  if (document.activeElement && document.activeElement.blur) document.activeElement.blur()
}

function closeAbout() {
  if (!aboutOpen) return
  aboutOpen = false
  hide(aboutEl)
  syncStartFocus()
  sfx('uiBack', 0.26)
}

function activateStartItem(index) {
  const now = performance.now()
  if (now - startActivateAt < 220) return
  startActivateAt = now
  maybeAutoFullscreen()
  const item = startMenuEls[index]?.dataset.menu
  if (item === 'new') openHeroSelect()
  else if (item === 'unlocks') openLedger()
  else if (item === 'about') openAbout()
}

function bossHtml(id) {
  const meta = enemyMeta[id] || enemyMeta[String(id)] || {}
  const name = meta.name || enemyName(id)
  let sprite = ''
  if (meta.img) {
    const fw = meta.frameW || meta.cellW || 64
    const fh = meta.frameH || meta.cellH || 64
    const cols = meta.type === 'pw' ? 16 : 1
    // Compact route-list sprites: the Missions page's dossier has at most 424px of
    // height, so bosses sit on the text line instead of taking a poster each.
    const scale = Math.min(30 / fw, 20 / fh)
    const w = Math.max(16, Math.round(fw * scale))
    const h = Math.max(16, Math.round(fh * scale))
    sprite = `<span class="boss-sprite" style="width:${w}px;height:${h}px;background-image:url('${meta.img}');background-size:${Math.round(cols * fw * scale)}px auto"></span>`
  }
  return `<span class="boss">${sprite}<span class="boss-name">${esc(name)}</span></span>`
}

function pickupsFor(room, floor) {
  const kinds = FLOOR_PICKUP_KINDS[floor] || [1, 2]
  let positions = room.pickupSpawns
  if (!positions) positions = FALLBACK_PICKUP_SPAWNS[floor] || FALLBACK_PICKUP_SPAWNS[1]
  return kinds.map((kind, i) => {
    let pos = positions[i] || positions[0] || [160, 90]
    if (typeof pos === 'object' && !Array.isArray(pos)) pos = [pos.x, pos.y]
    return { kind, x: pos[0], y: pos[1] }
  })
}

/**
 * Side rooms hold one guaranteed weapon pickup on the treasure spot. The roll
 * is a stable hash of the run seed + map so a given run's side-room reward is
 * reproducible without consuming the engine's combat RNG.
 */
function sideWeaponFor(floor) {
  let h = ((run?.seed || 1) ^ Math.imul(Number(floor) || 1, 0x9e3779b1)) >>> 0
  h ^= h >>> 16
  h = Math.imul(h, 0x7feb352d)
  h ^= h >>> 15
  h = Math.imul(h, 0x846ca68b)
  h ^= h >>> 16
  return 5 + ((h >>> 0) % 17)
}

function sidePickupsFor(room, floor) {
  const spot = room?.treasureSpawn || [160, 64]
  return [{ kind: 100 + sideWeaponFor(floor), x: spot[0], y: spot[1] }]
}

// ---------------------------------------------------------------------------
// Map helpers: optional shop, multiple exits and contextual prompts
// ---------------------------------------------------------------------------

function exitDestination(room, index) {
  const to = room?.doors?.[index]?.to || 'next'
  const floor = snap?.floor || run?.floor || 1
  // Camp: its north gate returns to the same map's guardian room when the
  // camp was entered from a side room; otherwise it advances/finishes.
  if (mapKind === 'shop') {
    if (run?.campReturn === 'guardian') return guardianChamber(floor)
    if (isFinalStage(activeContract(), floor, 'guardian')) return 'Close the contract'
    return floorName(nextMap(activeContract(), floor) ?? floor + 1)
  }
  if (to === 'shop') return "The Fence's Camp"
  if (room?.stage === 'skirmish') return to === 'side' ? sideChamber(floor) : guardianChamber(floor)
  if (room?.stage === SIDE_STAGE) return guardianChamber(floor)
  if (room?.stage === 'guardian') {
    if (isFinalStage(activeContract(), floor, 'guardian')) return 'Close the contract'
    return floorName(nextMap(activeContract(), floor) ?? floor + 1)
  }
  if (isFinalStage(activeContract(), floor, 'guardian')) return 'Close the contract'
  return floorName(nextMap(activeContract(), floor) ?? floor + 1)
}

function nearestDoorForPlayer(s, p, room = currentRoom, radius = 46) {
  if (!s || !room || !p) return null
  let best = null
  let bestD = radius
  for (let i = 0; i < (s.doors || []).length; i++) {
    const d = s.doors[i]
    if (!d.active) continue
    const cx = d.x + d.w / 2
    const cy = d.y + d.h / 2
    const dist = Math.hypot(p.x - cx, p.y - cy)
    if (dist < bestD) { bestD = dist; best = { index: i, door: d, dist } }
  }
  return best
}

function doorApproach(door) {
  // Bottom doors are entered from above; the camp's north gate from below.
  return door.y > 90
    ? { x: door.x + door.w / 2, y: door.y - 10 }
    : { x: door.x + door.w / 2, y: door.y + door.h + 10 }
}

function doorGoalFor(p, door) {
  const a = doorApproach(door)
  if (Math.hypot(p.x - a.x, p.y - a.y) > 10) return a
  return { x: door.x + door.w / 2, y: door.y + door.h / 2 }
}

function demoDoorGoals(snap, doorIndex) {
  const door = snap.doors?.[doorIndex]
  const goals = [null, null, null, null]
  if (!door || !door.active) return goals
  for (let i = 0; i < 4; i++) {
    const p = snap.players[i]
    if (p.active && p.hp > 0) goals[i] = doorGoalFor(p, door)
  }
  return goals
}

// Curses are keyed by kind (1-8) in CURSES and stored as mask bits 1..128.
function curseBit(id) { return 1 << (id - 1) }
function curseIds(mask) {
  return Object.keys(CURSES).map(Number).sort((a, b) => a - b).filter((id) => (mask & curseBit(id)) !== 0)
}
/** The first curse a hero carries, matching Blood's redemption order. */
function nextCurseBit(mask) {
  return curseIds(mask)[0] || 0
}

function shopActionFor(slot, s = snap, room = currentRoom) {
  if (!s || !room || room.kind !== 'shop' || mapKind !== 'shop') return null
  const p = s.players[slot]
  if (!p || !p.active || p.hp <= 0) return null
  let best = null
  let bestD = Infinity
  const altars = room.altars || []
  for (let i = 0; i < altars.length; i++) {
    const [x, y] = altars[i]
    const d = Math.hypot(p.x - x, p.y - y)
    if (d <= (room.altarRadius || 16) && d < bestD) {
      const curseId = nextCurseBit(p.curse)
      const curse = CURSES[curseId]
      bestD = d
      best = {
        kind: 'altar', index: i, slot, x, y, dist: d,
        optionId: (run && run.shopOptions ? run.shopOptions[i] : 0) || 0,
        canRedeem: curseId !== 0,
        curseId,
        curseName: curse ? curse.name : '',
      }
    }
  }
  const weapons = room.weapons || []
  for (let i = 0; i < weapons.length; i++) {
    const [x, y] = weapons[i]
    const d = Math.hypot(p.x - x, p.y - y)
    if (d <= (room.weaponRadius || 24) && d < bestD) {
      const wid = s.shop[i] || 0
      if (!wid) continue // sold out: the display has disappeared
      const price = s.shopPrices[i] || 0
      const equipped = p.weaponId === wid
      bestD = d
      best = {
        kind: 'weapon', index: i, slot, x, y, dist: d, wid, price,
        equipped, canBuy: !equipped && s.coins >= price,
      }
    }
  }
  return best
}

function actionPrompt(act) {
  if (act.kind === 'altar') {
    const b = BLESSINGS[act.optionId]
    const name = b ? b.name : 'blessing'
    if (act.canRedeem) return `<kbd>SPACE</kbd> / <kbd>Y</kbd> — Redeem ${esc(act.curseName || '1 curse')} at the ${esc(name)} altar`
    return `No curses to redeem — ${esc(name)} altar`
  }
  const w = WEAPONS[act.wid]
  const name = w ? w.name : 'weapon'
  if (act.equipped) return `Already equipped — ${esc(name)}`
  if (!act.canBuy && act.price > snap.coins) return `Need ${act.price} coins for ${esc(name)} (tin has ${snap.coins})`
  return `<kbd>SPACE</kbd> / <kbd>Y</kbd> — Buy ${esc(name)} for ${act.price} coins`
}

function pickupActionText(act) {
  if (!act) return ''
  if (act.kind >= 100) {
    const w = WEAPONS[act.kind - 100]
    return `Swap to ${esc(w ? w.name : 'weapon')}`
  }
  const c = CURSES[act.kind]
  return c ? `Pick up ${esc(c.name)} (risk ${c.risk})` : 'Pick up item'
}

function pickupPrompt(act) {
  return `<kbd>SPACE</kbd> / <kbd>Y</kbd> — ${pickupActionText(act)}`
}

/** Item info block used inside the single combined pickup card. */
function pickupInfoHtml(k) {
  if (!k) return ''
  if (k.kind >= 100) {
    const w = WEAPONS[k.kind - 100]
    if (!w) return ''
    return `<div class="info-head"><span class="tip-kind weapon">WEAPON DROP</span> <b>${esc(w.name)}</b></div>
      <div class="info-desc">${esc(w.desc)}</div>
      ${w.trait ? `<div class="info-trait"><span class="mini-tag">TRAIT</span> ${esc(w.trait)}</div>` : ''}
      ${weaponVitalsHtml(w)}`
  }
  const c = CURSES[k.kind]
  if (!c) return ''
  return `<div class="info-head"><span class="tip-kind">CURSE · RISK ${c.risk}</span> <b>${esc(c.name)}</b></div><div class="info-desc">${esc(c.desc)}</div>`
}

/** Vitals tiles: the four numbers up front, with an explicit label for each. */
function weaponVitalsHtml(w, { pack = 0, pack2 = 0, compact = false } = {}) {
  if (!w) return ''
  const parts = weaponVitals(w, pack, pack2)
  const anyMod = vitalsModified(parts)
  const tiles = parts.map((x) => `<div class="vital${x.mod ? ' mod' : ''}">
      <span class="vital-label">${x.label}</span>
      <span class="vital-value">${x.value}${x.unit ? `<small>${x.unit}</small>` : ''}</span>
      <span class="vital-note">${esc(x.note)}</span>
    </div>`).join('')
  return `<div class="vitals${compact ? ' compact' : ''}" role="group" aria-label="Weapon vitals">
    <div class="vitals-title">VITALS${anyMod ? ' <span class="vitals-hint">gold = blessing applied</span>' : ''}</div>
    <div class="vitals-grid">${tiles}</div>
  </div>`
}

function shopDetailHtml(act) {
  if (!act) return ''
  if (act.kind === 'weapon') {
    const w = WEAPONS[act.wid]
    if (!w) return ''
    const p = snap?.players?.[act.slot]
    const cur = p ? WEAPONS[p.weaponId] : null
    const compare = cur
      ? (p.weaponId === act.wid ? 'Currently equipped.' : `Replaces ${esc(cur.name)}.`)
      : ''
    return `<div class="info-head"><span class="tip-kind weapon">WEAPON DISPLAY · ${act.price} COINS</span> <b>${esc(w.name)}</b></div>
      <div class="info-desc">${esc(w.desc)}</div>
      ${w.trait ? `<div class="info-trait"><span class="mini-tag">TRAIT</span> ${esc(w.trait)}</div>` : ''}
      ${weaponVitalsHtml(w)}
      <div class="info-note">${compare} One copy — this display disappears once bought.</div>`
  }
  const b = BLESSINGS[act.optionId]
  if (!b) return ''
  return `<div class="info-head"><span class="tip-kind">BLESSING ALTAR</span> <b>${esc(b.name)}</b></div><div class="info-desc">${esc(b.desc)}</div><div class="info-note">Redeem one curse per use (risk −2) and gain this blessing; the altar stays open and can be reused.</div>`
}

function updateMapPrompt() {
  if (!mapPrompt) return
  if (!snap || mode !== 'play' || paused || guideOpen || !currentRoom) { hide(mapPrompt); return }
  let html = ''
  let itemCard = false
  // Doors: stepping into an open doorway exits; show the destination near it.
  let nearDoor = null
  for (let i = 0; i < 4; i++) {
    const p = snap.players[i]
    if (!p.active || p.hp <= 0) continue
    const nd = nearestDoorForPlayer(snap, p, currentRoom, 46)
    if (nd && (!nearDoor || nd.dist < nearDoor.dist)) nearDoor = nd
  }
  let exitHtml = ''
  if (mapKind === 'shop') {
    if (nearDoor && nearDoor.door.open) exitHtml = `Step through the north door → ${esc(exitDestination(currentRoom, nearDoor.index))}`
  } else if (snap.enemiesLeft === 0) {
    if (nearDoor && nearDoor.door.open) exitHtml = `Step through → ${esc(exitDestination(currentRoom, nearDoor.index))}`
    else {
      // Doors are icon-only; the prompt points at the signs and names the
      // destination as soon as a hero approaches one.
      exitHtml = 'Room clear — choose a door by its sign'
    }
  }
  if (mapKind === 'shop') {
    const actions = []
    let bestActionInfo = null
    let bestInfo = null
    for (let i = 0; i < 4; i++) {
      const act = shopActionFor(i, snap, currentRoom)
      if (!act) continue
      const actionable = act.kind === 'altar' ? act.canRedeem : act.canBuy
      if (actionable) {
        actions.push({ slot: i, act })
        if (!bestActionInfo || act.dist < bestActionInfo.dist) bestActionInfo = act
      }
      if (!bestInfo || act.dist < bestInfo.dist) bestInfo = act
    }
    if (actions.length && bestActionInfo) {
      itemCard = true
      const actionHtml = actions.map(({ slot, act }) => `<div class="info-action"><b>${esc(heroLabel(slot))}</b>: ${actionPrompt(act)}</div>`).join('')
      html = `<div class="info-line">${shopDetailHtml(bestActionInfo)}</div><div class="info-actions">${actionHtml}</div>`
      if (exitHtml) html += `<div class="info-exit">${exitHtml}</div>`
    }
    else if (nearDoor && nearDoor.door.open) html = exitHtml
    else if (bestInfo) {
      itemCard = true
      html = `<div class="info-line">${shopDetailHtml(bestInfo)}</div><div class="info-actions"><div class="info-action">${actionPrompt(bestInfo)}</div></div>`
      if (exitHtml) html += `<div class="info-exit">${exitHtml}</div>`
    }
    else if (snap.doors.some((d) => d.active && d.open)) html = 'The Fence\'s Camp — <kbd>H</kbd> opens the stock guide; step through the north door to leave'
  } else {
    // Combat pickups are deliberate: one card combines the item info and who can
    // take it. Actions and item info share the same per-hero reach (28px plus
    // Magnet Paws, cap +60px), so the card only appears when a press can take it.
    const actions = []
    let infoPick = null
    for (let i = 0; i < 4; i++) {
      const p = snap.players[i]
      if (!p || !p.active || p.hp <= 0) continue
      let best = null
      let bestD = pickupReach(p)
      for (const k of snap.pickups) {
        const d = Math.hypot(p.x - k.x, p.y - k.y)
        if (d <= bestD) { bestD = d; best = k }
      }
      if (best) actions.push({ slot: i, act: { kind: best.kind, slot: i, dist: bestD }, pickup: best, dist: bestD })
    }
    if (actions.length) {
      let bestD = Infinity
      for (const a of actions) {
        if (a.dist < bestD) { bestD = a.dist; infoPick = a.pickup }
      }
    }
    if (actions.length && infoPick) {
      itemCard = true
      const actionHtml = actions.map(({ slot, act }) => `<div class="info-action"><b>${esc(heroLabel(slot))}</b>: ${pickupPrompt(act)}</div>`).join('')
      html = `<div class="info-line">${pickupInfoHtml(infoPick)}</div><div class="info-actions">${actionHtml}</div>`
      if (exitHtml) html += `<div class="info-exit">${exitHtml}</div>`
    } else html = exitHtml
  }
  if (!html) { hide(mapPrompt); return }
  mapPrompt.classList.toggle('item-card', itemCard)
  mapPrompt.innerHTML = html
  show(mapPrompt)
}

function buildShopGuide() {
  if (!snap || !currentRoom || currentRoom.kind !== 'shop' || !run) return
  const draft = engine.draft()
  const opts = run.shopOptions || (draft[0]?.options || [])
  const weapons = currentRoom.weapons || []
  const altars = currentRoom.altars || []
  const loadout = []
  const cursed = []
  for (let i = 0; i < 4; i++) {
    const p = snap.players[i]
    if (!p || !p.active || p.hp <= 0) continue
    const def = heroFor(i)
    const w = WEAPONS[p.weaponId]
    loadout.push(`<b>${esc(def.name)}</b> — ${esc(w ? w.name : 'Unarmed')}`)
    if (p.risk > 0) {
      const names = curseIds(p.curse).map((id) => CURSES[id]?.name).filter(Boolean)
      cursed.push(`<b>${esc(def.name)}</b> — ${esc(names.join(' + ') || 'curse')} · risk ${p.risk}`)
    }
  }
  shopGuideMeta.innerHTML = `<b>${snap.coins}</b> coins<br>${mapTag(snap.floor)} · The Fence's Camp`
  const weaponCards = weapons.map((_, i) => {
    const wid = snap.shop[i]
    const w = WEAPONS[wid]
    const price = snap.shopPrices[i]
    if (!w) return '' // sold out: the display disappears
    const tag = i === 0 ? 'LEFT DISPLAY' : 'RIGHT DISPLAY'
    return `<div class="shop-card guide-card weapon">
      <img class="shop-icon" src="${esc(w.icon)}" alt="">
      <div class="shop-body">
        <div class="shop-top"><span class="shop-name">${esc(w.name)}</span><span class="shop-price">${price} coins</span></div>
        <div class="shop-desc">${esc(w.desc)}</div>
        ${w.trait ? `<div class="shop-trait"><span class="mini-tag">TRAIT</span> ${esc(w.trait)}</div>` : ''}
        ${weaponVitalsHtml(w)}
        <div class="shop-keys">${tag} · one copy · any hero with coins can buy it · replaces the buyer's weapon</div>
      </div>
    </div>`
  }).join('')
  const altarCards = altars.map((_, i) => {
    const b = BLESSINGS[opts[i]]
    if (!b) return ''
    return `<div class="shop-card guide-card blessing">
      <img class="shop-icon" src="${esc(b.icon)}" alt="">
      <div class="shop-body">
        <div class="shop-top"><span class="shop-name">${esc(b.name)}</span><span class="shop-price">ALTAR ${i + 1}</span></div>
        <div class="shop-desc">${esc(b.desc)}</div>
        <div class="shop-stats">Redeems 1 curse and lowers risk by 2 per use; grants this blessing · shared, reusable, no per-visit cap</div>
      </div>
    </div>`
  }).join('')
  shopGuideBody.innerHTML = `
    <div class="fence-grid">
      <section class="fence-section">
        <h3>Weapon displays <span>2 on the cart · one copy each · bought displays disappear</span></h3>
        <div class="shop-list">${weaponCards || '<p class="shop-empty">Both displays are sold.</p>'}</div>
        <div class="guide-loadout">Current weapons: ${loadout.join(' · ') || 'no active heroes'}</div>
      </section>
      <section class="fence-section">
        <h3>Blessing altars <span>3 shared options · reusable while a hero has curses</span></h3>
        <div class="shop-list">${altarCards || '<p class="shop-empty">No altars are lit.</p>'}</div>
        <div class="guide-cursed">${cursed.length
          ? `Cursed right now: ${cursed.join('; ')}. Each altar use redeems one curse; a risk-4 hero still gets a rare (4–6) option.`
          : 'No one is carrying a curse right now. Each altar use redeems one curse (risk −2) and grants that altar’s blessing; a hero with two curses can redeem twice.'}</div>
      </section>
    </div>`
}

function syncShopGuideUi() {
  const inPlay = mode === 'play' && !paused && !guideOpen
  shopGuideBtn.classList.toggle('hidden', !(inPlay && mapKind === 'shop'))
  pauseBtn.classList.toggle('hidden', !inPlay)
}

function openShopGuide() {
  if (mode !== 'play' || paused || guideOpen || mapKind !== 'shop' || !snap) return
  guideOpen = true
  acc = 0
  hideToast(); hideTooltip(); hide(mapPrompt)
  buildShopGuide()
  show(shopGuide)
  syncShopGuideUi()
}

function closeShopGuide() {
  if (!guideOpen) return
  guideOpen = false
  hide(shopGuide)
  lastT = performance.now()
  acc = 0
  updateMapPrompt()
  syncShopGuideUi()
}

function resetShopGuide() {
  guideOpen = false
  if (shopGuide) hide(shopGuide)
}

// ---------------------------------------------------------------------------
// Tooltips and nearby item detail
// ---------------------------------------------------------------------------

function showTipElement(el, clientX = null, clientY = null) {
  const raw = el.dataset.tip
  if (!raw) return
  tooltip.innerHTML = decodeURIComponent(raw)
  tooltip.classList.remove('hidden')
  const sr = stage.getBoundingClientRect()
  const scale = sr.width / 1280 || 1
  const er = el.getBoundingClientRect()
  const x = clientX != null ? (clientX - sr.left) / scale : (er.left + er.width / 2 - sr.left) / scale
  const y = clientY != null ? (clientY - sr.top) / scale : (er.top - sr.top) / scale
  const tw = tooltip.offsetWidth
  const th = tooltip.offsetHeight
  tooltip.style.left = `${Math.max(8, Math.min(1280 - tw - 8, x + 14))}px`
  tooltip.style.top = `${Math.max(8, Math.min(720 - th - 8, y + 18))}px`
}
function hideTooltip() { tooltip.classList.add('hidden') }

function bindTooltips() {
  stage.addEventListener('mouseover', (e) => {
    const el = e.target.closest?.('[data-tip]')
    if (!el) return
    if (e.relatedTarget && el.contains(e.relatedTarget)) return
    showTipElement(el, e.clientX, e.clientY)
  })
  stage.addEventListener('mousemove', (e) => {
    if (tooltip.classList.contains('hidden')) return
    const el = e.target.closest?.('[data-tip]')
    if (el) showTipElement(el, e.clientX, e.clientY)
  })
  stage.addEventListener('mouseout', (e) => {
    const el = e.target.closest?.('[data-tip]')
    if (el && (!e.relatedTarget || !el.contains(e.relatedTarget))) hideTooltip()
  })
  stage.addEventListener('focusin', (e) => {
    const el = e.target.closest?.('[data-tip]')
    if (el) showTipElement(el)
  })
  stage.addEventListener('focusout', (e) => {
    if (e.target.closest?.('[data-tip]')) hideTooltip()
  })
}

// ---------------------------------------------------------------------------
// Lobby
// ---------------------------------------------------------------------------

function heroKitHtml(def) {
  const w = WEAPONS[def.weaponId]
  const a = ABILITIES[def.abilityId]
  return `<div class="hero-kit">
    <div class="kit-row"><span class="kit-tag weapon">WEAPON</span><b>${esc(w?.name || 'Weapon')}</b><span class="kit-desc">${esc(def.weaponShort || w?.desc || '')}</span></div>
    <div class="kit-row"><span class="kit-tag ability">ABILITY</span><b>${esc(a?.name || 'Ability')}</b><span class="kit-desc">${esc(def.abilityShort || a?.desc || '')}</span></div>
  </div>`
}

function renderLobby() {
  const projected = projectedHeroes()
  lobbySlots.innerHTML = [0, 1, 2, 3].map((i) => {
    const j = input.joined[i]
    const def = PLAYER_SLOTS[projected[i]] || PLAYER_SLOTS[i]
    const kind = j ? (j.kind === 'kbm' ? 'Keyboard + mouse' : `Gamepad ${j.pad + 1}`) : ''
    const hint = j
      ? (j.kind === 'kbm' ? 'Switch with ◀ ▶, A / D or ← →' : 'Switch with ◀ ▶, D-pad or LB / RB')
      : 'Open seat — press a pad button, or click Join'
    return `<div class="slot ${j ? 'joined' : 'open'}" style="--pc:${def.color}" data-slot="${i}">
      <div class="slot-main">
        <img class="slot-face" src="${def.face}" alt="">
        <div class="slot-id">
          <div class="slot-topline"><span class="slot-p">P${i + 1}</span><span class="slot-name">${esc(def.name)}</span><span class="slot-role">${esc(def.role)}</span></div>
          <div class="slot-kind">${j ? `${esc(kind)} · ${hint}` : hint}</div>
        </div>
        ${j ? `<div class="slot-arrows">
          <button type="button" class="hero-arrow" data-hero-slot="${i}" data-hero-dir="-1" aria-label="P${i + 1}: previous hero">◀</button>
          <button type="button" class="hero-arrow" data-hero-slot="${i}" data-hero-dir="1" aria-label="P${i + 1}: next hero">▶</button>
        </div>` : ''}
      </div>
      ${heroKitHtml(def)}
    </div>`
  }).join('')
  if (lobbyRoster) {
    lobbyRoster.innerHTML = `<div class="roster-head"><span class="roster-title">GUILD ROSTER</span><span class="roster-note">${PLAYER_SLOTS.length} members · open seats preview the first free hero</span></div>
      <div class="roster-chips" role="list">${PLAYER_SLOTS.map((h, idx) => {
        const holders = []
        for (let i = 0; i < 4; i++) if (input.joined[i] && projected[i] === idx) holders.push(`P${i + 1}`)
        return `<div class="roster-chip ${holders.length ? 'held' : ''}" role="listitem" style="--pc:${h.color}" data-hero="${h.id}">
          <img src="${h.face}" alt=""><span class="roster-name">${esc(h.name)}</span>${holders.length ? `<span class="roster-holder">${holders.join(' ')}</span>` : ''}
        </div>`
      }).join('')}</div>`
  }
  const joinedCount = input.joinedCount()
  joinKbmBtn.disabled = input.keyboardSlot() >= 0 || joinedCount >= 4
  startBtn.disabled = false
  startBtn.textContent = joinedCount > 0 ? 'Open Missions ▸' : 'Join & pick a hero ▸'
  if (lobbyHint) {
    lobbyHint.innerHTML = joinedCount > 0
      ? 'Press <b>Enter / OK</b> or click <b>Open Missions ▸</b> to continue · switch with <b>◀ ▶</b> / <b>A D</b> / <b>D-pad</b> · Pads: <b>any face button or Start</b> continues · <b>Select/Back</b> returns.'
      : 'Press <b>Enter / OK</b> to join P1 · pick a hero with <b>◀ ▶</b> or <b>A / D</b> · pads: any button joins; <b>D-pad / LB / RB</b> switches.'
  }
  syncLobbyFocus()
}

function joinKeyboard() {
  if (mode !== 'lobby' || startScreen) return
  const slot = input.joinKeyboard()
  if (slot >= 0) {
    lobbyActivateAt = performance.now()
    assignHeroForJoin(slot)
    renderLobby()
    syncLobbyFocus()
    sfx('uiConfirm', 0.3)
  }
}

// ---------------------------------------------------------------------------
// Missions page (formerly the guild map): scenario pins, unlock requirements,
// modifiers and the guild ledger.
// ---------------------------------------------------------------------------

function mapProfileHtml() {
  const s = profileSummary(profile)
  const rank = guildRank(profile)
  return `<div class="purse-kicker">GUILD PROGRESS</div><b>${s.purse}</b> coins<br><span class="contract-meta-note">${esc(rank.title)} · ${s.wins} win${s.wins === 1 ? '' : 's'}<br>${s.achievements}/${s.achievementTotal} badges · ${s.scenariosUnlocked}/${s.scenarioTotal} routes open</span>`
}

function scenarioDetailHtml(sc, unlocked) {
  const cleared = Number(profile?.cleared?.[sc.id]) || 0
  const routeHtml = routeFor(sc).map((floor, idx) => {
    const bosses = (FLOOR_BOSSES[floor] || []).map(bossHtml).join('')
    const final = idx === routeFor(sc).length - 1
    return `<div class="route-row ${final ? 'final' : ''}">
      <span class="route-num">${idx + 1}</span>
      <span class="route-name">${esc(floorName(floor))}</span>
      <span class="route-bosses">${bosses || '<span class="boss-none">No boss — clear room</span>'}</span>
    </div>`
  }).join('')
  const mods = (sc.modNotes || []).map((n) => `<span class="mod-chip">${esc(n)}</span>`).join('')
  const req = requirementStatus(sc, profile)
  const best = profile?.best?.[sc.id]
  const lock = unlocked ? '' : `<div class="scenario-lock"><span class="lock-tag">LOCKED</span><span>${esc(req.text)}${req.target > 1 ? ` (${req.current}/${req.target})` : ''}</span></div>`
  return `<div class="scenario-detail-top">
      <span class="diff-badge">${esc(sc.difficulty)}</span>
      ${cleared ? `<span class="cleared-stamp">CLEARED ×${cleared}</span>` : unlocked ? '<span class="open-stamp">OPEN</span>' : '<span class="locked-stamp">LOCKED</span>'}
    </div>
    <div class="scenario-title">${esc(sc.name)}</div>
    <p class="scenario-blurb">${esc(sc.blurb)}</p>
    <div class="scenario-label">ROUTE</div>
    <div class="contract-route">${routeHtml}</div>
    ${mods ? `<div class="scenario-label">MODIFIERS</div><div class="scenario-mods">${mods}</div>` : ''}
    <div class="contract-reward"><span class="reward-label">REWARD</span><b>${sc.reward}</b> coins <span class="reward-note">paid into the guild purse</span></div>
    ${best ? `<div class="scenario-best">Best win: ${formatTime(best.time)} · ${best.kills} kills</div>` : ''}
    ${lock}
    ${unlocked
      ? `<button type="button" class="primary take-scenario-btn" id="take-contract-btn" data-take="${esc(sc.id)}">Take contract ▸</button>`
      : '<button type="button" class="ghost take-scenario-btn" id="take-contract-btn" disabled>Locked</button>'}` 
}

function renderGuildMap() {
  if (!mapNodes || !scenarioDetail) return
  const n = SCENARIOS.length
  mapIndex = ((mapIndex % n) + n) % n
  if (contractMeta) contractMeta.innerHTML = mapProfileHtml()
  mapNodes.innerHTML = SCENARIOS.map((sc, i) => {
    const unlocked = scenarioUnlocked(sc, profile)
    const cleared = Number(profile?.cleared?.[sc.id]) || 0
    const req = requirementStatus(sc, profile)
    const state = !unlocked ? 'LOCKED' : cleared ? `CLEARED ×${cleared}` : 'OPEN'
    return `<button type="button" class="scenario-node diff-${sc.difficulty.toLowerCase()} ${i === mapIndex ? 'selected' : ''} ${unlocked ? '' : 'locked'} ${cleared ? 'cleared' : ''}" data-scenario="${esc(sc.id)}" data-index="${i}" style="left:${sc.pin[0]}%;top:${sc.pin[1]}%" aria-label="${esc(sc.name)} — ${unlocked ? (cleared ? `cleared ${cleared} times` : 'open') : `locked: ${esc(req.text)}`}" aria-pressed="${i === mapIndex}">
      <span class="scenario-pin"><img src="${esc(sc.icon)}" alt=""></span>
      <span class="scenario-node-name">${esc(sc.name)}</span>
      <span class="scenario-node-state">${state}</span>
    </button>`
  }).join('')
  const current = SCENARIOS[mapIndex]
  scenarioDetail.className = `scenario-detail diff-${current.difficulty.toLowerCase()}`
  scenarioDetail.innerHTML = scenarioDetailHtml(current, scenarioUnlocked(current, profile))
}

function selectScenario(index) {
  const n = SCENARIOS.length
  const next = ((index % n) + n) % n
  const changed = next !== mapIndex
  mapIndex = next
  lastScenarioId = SCENARIOS[mapIndex]?.id || lastScenarioId
  renderGuildMap()
  if (changed) sfx('uiMove', 0.18)
}

function confirmMapSelection() {
  const sc = SCENARIOS[mapIndex]
  if (!sc) return
  takeScenario(sc.id)
}

function openGuildMap() {
  if (mode !== 'lobby' && mode !== 'end') return
  if (mode === 'lobby' && startScreen) return
  // Going to the map from an empty lobby claims P1 and shows the hero select
  // first, so nobody is locked into the default hero by accident.
  if (mode === 'lobby' && input.joinedCount() === 0) {
    joinKeyboard()
    return
  }
  mode = 'board'
  paused = false
  closeAbout()
  closePadTest()
  closeLedger()
  for (const b of [againBtn, boardBtn, lobbyBtn]) b?.classList.remove('pad-focus')
  resetShopGuide()
  hide(startEl); hide(lobby); hide(endEl); hide(pauseEl); hide(hud); hide(contractBoard); hide(aboutEl)
  hideToast(); hideTooltip(); hide(mapPrompt)
  const currentId = run?.contract?.id || lastScenarioId || DEFAULT_SCENARIO_ID
  mapIndex = Math.max(0, SCENARIOS.findIndex((c) => c.id === currentId))
  renderGuildMap()
  show(contractBoard)
  playMusic('title')
  sfx('uiConfirm', 0.28)
  if (renderer) renderer.draw(null)
  if (document.activeElement && document.activeElement.blur) document.activeElement.blur()
}

function closeGuildMap() {
  if (mode !== 'board') return
  mode = 'lobby'
  startScreen = false
  closeLedger()
  // Drop the finished run's snapshot; the next contract starts fresh. Joined
  // controllers, chosen heroes and the saved profile survive back to the lobby.
  snap = null
  run = null
  currentRoom = null
  mapKind = 'combat'
  hide(startEl); hide(aboutEl); hide(contractBoard)
  show(lobby)
  if (renderer) {
    renderer.currentRoom = null
    renderer.shopOptions = null
    renderer.heroes = PLAYER_SLOTS
    renderer.draw(null)
  }
  renderLobby()
  syncLobbyFocus()
  sfx('uiBack', 0.26)
}

function takeScenario(id) {
  const sc = contractById(id)
  if (!sc) return
  mapIndex = Math.max(0, SCENARIOS.indexOf(sc))
  lastScenarioId = sc.id
  if (!scenarioUnlocked(sc, profile)) {
    showToast(`Locked — ${requirementStatus(sc, profile).text}.`, 1900)
    sfx('hit', 0.25)
    return
  }
  sfx('uiConfirm', 0.3)
  startGame({ contractId: sc.id })
}

// ---------------------------------------------------------------------------
// Guild ledger: persistent stats, badges, routes and recent expeditions
// ---------------------------------------------------------------------------

function achievementCardHtml(a) {
  const pr = achievementProgress(a, profile)
  const pct = Math.max(0, Math.min(100, Math.round(pr.current / Math.max(1, pr.target) * 100)))
  return `<div class="ach-card ${pr.unlocked ? 'unlocked' : 'locked'}" data-achievement="${esc(a.id)}">
    <img class="ach-icon" src="${esc(a.icon)}" alt="">
    <div class="ach-main">
      <div class="ach-head"><b>${esc(a.name)}</b><span class="ach-state">${pr.unlocked ? 'UNLOCKED' : `${pr.current}/${pr.target}`}</span></div>
      <div class="ach-desc">${esc(a.desc)}</div>
      <div class="ach-bar" aria-hidden="true"><i style="width:${pct}%"></i></div>
    </div>
  </div>`
}

function renderLedger() {
  if (!ledgerBody) return
  const s = profileSummary(profile)
  const rank = guildRank(profile)
  const st = profile?.stats || {}
  const nextRank = rank.next ? `${rank.next.wins - rank.wins} more win${rank.next.wins - rank.wins === 1 ? '' : 's'} to ${rank.next.title}` : 'Top guild rank reached'
  if (ledgerMeta) {
    ledgerMeta.innerHTML = `<div class="purse-kicker">GUILD RECORD</div><b>${esc(rank.title)}</b><br><span class="contract-meta-note">${s.wins} win${s.wins === 1 ? '' : 's'} · ${s.purse} coins in the purse<br>${nextRank}</span>`
  }
  const stats = [
    ['Contracts closed', s.wins],
    ['Expeditions', s.runs],
    ['Team wipes', s.wipes],
    ['Maps cleared', Number(st.mapsCleared) || 0],
    ['Enemies defeated', Number(st.kills) || 0],
    ['Coins earned', Number(st.coinsEarned) || 0],
    ['Curses picked', Number(st.cursesPicked) || 0],
    ['Weapons bought', Number(st.weaponsBought) || 0],
    ['Bosses defeated', `${s.bosses}/${s.bossTotal}`],
  ].map(([label, val]) => `<div class="ledger-stat"><b>${esc(String(val))}</b><span>${esc(label)}</span></div>`).join('')
  const scenarios = SCENARIOS.map((sc) => {
    const unlocked = scenarioUnlocked(sc, profile)
    const cleared = Number(profile?.cleared?.[sc.id]) || 0
    const req = requirementStatus(sc, profile)
    return `<div class="ledger-scenario ${unlocked ? '' : 'locked'}" title="${unlocked ? esc(sc.name) : `Locked — ${esc(req.text)}`}">
      <span class="ledger-scenario-name">${esc(sc.name)}</span>
      <span class="ledger-scenario-state">${cleared ? `CLEARED ×${cleared}` : unlocked ? 'OPEN' : esc(req.text)}</span>
    </div>`
  }).join('')
  const recentRuns = (profile?.recent || []).slice(0, 5)
  const runs = recentRuns.length
    ? recentRuns.map((r) => `<div class="ledger-run ${r.win ? 'win' : 'wipe'}">
        <span class="ledger-run-result">${r.win ? 'CLOSED' : 'WIPED'}</span>
        <span class="ledger-run-name">${esc(r.name)}</span>
        <span class="ledger-run-meta">${formatTime(r.time)} · ${r.kills} kills · ${r.win ? `+${r.reward} coins` : `${r.cleared} maps`}</span>
      </div>`).join('')
    : '<div class="muted">No expeditions yet — pick a mission.</div>'
  const badges = ACHIEVEMENTS.map(achievementCardHtml).join('')
  ledgerBody.innerHTML = `<div class="ledger-grid">
    <section class="ledger-col">
      <h3>Badges <span>${s.achievements}/${s.achievementTotal}</span></h3>
      <div class="ach-grid">${badges}</div>
    </section>
    <section class="ledger-col ledger-side">
      <h3>Guild record</h3>
      <div class="ledger-stats">${stats}</div>
      <h3>Routes <span>${s.scenariosUnlocked}/${s.scenarioTotal} open</span></h3>
      <div class="ledger-scenarios">${scenarios}</div>
      <h3>Recent expeditions <span>latest ${recentRuns.length || 5}</span></h3>
      <div class="ledger-runs">${runs}</div>
    </section>
  </div>`
}

function openLedger() {
  if (mode !== 'lobby' && mode !== 'board') return
  if (padTestOpen) closePadTest()
  closeAbout()
  ledgerOpen = true
  renderLedger()
  hideToast(); hideTooltip()
  if (ledgerClose) ledgerClose.textContent = mode === 'board' ? 'Back to the map' : (startScreen ? 'Back to menu' : 'Back to hero select')
  startMenuEls.forEach((el) => el.classList.remove('pad-focus'))
  syncLobbyFocus()
  show(ledger)
  sfx('uiConfirm', 0.28)
  if (document.activeElement && document.activeElement.blur) document.activeElement.blur()
}

function closeLedger() {
  if (!ledgerOpen) return
  ledgerOpen = false
  hide(ledger)
  syncStartFocus()
  syncLobbyFocus()
  sfx('uiBack', 0.26)
}

function endUnlocksHtml(newAchievements, newScenarios) {
  const groups = []
  if (newAchievements?.length) {
    groups.push(`<div class="unlock-group"><span class="unlock-label">NEW BADGE${newAchievements.length === 1 ? '' : 'S'}</span>${newAchievements.map((a) => `<span class="unlock-chip"><img src="${esc(a.icon)}" alt=""><b>${esc(a.name)}</b></span>`).join('')}</div>`)
  }
  if (newScenarios?.length) {
    groups.push(`<div class="unlock-group"><span class="unlock-label">ROUTE${newScenarios.length === 1 ? '' : 'S'} UNLOCKED</span>${newScenarios.map((s) => `<span class="unlock-chip route"><img src="${esc(s.icon)}" alt=""><b>${esc(s.name)}</b></span>`).join('')}</div>`)
  }
  return groups.join('')
}

// ---------------------------------------------------------------------------
// HUD
// ---------------------------------------------------------------------------

function heartRow(hp, maxHp) {
  let out = ''
  for (let i = 0; i < Math.max(1, Math.round(maxHp)); i++) {
    out += `<img class="heart ${i < hp ? '' : 'lost'}" src="assets/items/heart.png" alt="">`
  }
  return out
}

function curseText(mask) {
  return curseIds(mask).map((id) => CURSES[id]?.name).filter(Boolean)
}

function curseHtml(mask) {
  const items = curseIds(mask).map((id) => {
    const c = CURSES[id]
    return c ? `<span class="curse"><img src="${c.icon}" alt=""><b>${esc(c.name)}</b></span>` : ''
  }).filter(Boolean)
  return items.length ? items.join('') : '<span class="muted">no curses</span>'
}

function buildHud(mask) {
  hudTop.innerHTML = PLAYER_SLOTS.map((_, i) => {
    if (!(mask & (1 << i))) return ''
    return `<div class="pcard" data-slot="${i}" style="--pc:${heroFor(i).color}"></div>`
  }).join('')
}

/** Primary ability key for a HUD slot: Q on keyboard/mouse, X on a pad. */
function abilityKeyFor(slot) {
  const j = input?.joined?.[slot]
  return j && j.kind === 'pad' ? 'X' : 'Q'
}

/**
 * Keep the Pause / Shop-guide buttons below the tallest player card. The top
 * cards grew with the ability row (and again when a hero carries curses), so a
 * fixed top offset would let a four-player card sit underneath the buttons.
 */
function syncHudButtons() {
  if (!hudButtons || !hudTop) return
  const top = Math.max(108, hudTop.offsetHeight - 14)
  hudButtons.style.top = `${top}px`
}

// ---------------------------------------------------------------------------
// Boss HUD + phase banners (v0.11.0; HUD compacted v0.11.3)
// ---------------------------------------------------------------------------

const ROMAN = ['I', 'II', 'III', 'IV']
function roman(n) { return ROMAN[Math.max(0, Math.min(ROMAN.length - 1, (n || 1) - 1))] }

/** Live telegraph warning for a boss row; empty when the boss is between attacks. */
function bossTelegraph(e) {
  let text = ''
  if (e.kind === 9 && e.specialKind === 1) text = 'BLINK — MIND THE RING'
  else if (e.kind === 10 && e.specialKind === 1) text = 'GAZE — LEAVE THE CONE'
  else if (e.kind === 11) {
    if (e.specialKind === 1) text = 'CHARGE — LEAVE THE LANE'
    else if (e.specialKind === 2) text = 'RAMPAGE!'
    else if (e.specialKind === 3) text = 'SLAM — CLEAR THE RING'
  } else if (e.kind === 12) {
    if (e.specialKind === 1) text = 'DIVE — LEAVE THE LANE'
    else if (e.specialKind === 2) text = 'DIVE!'
    else if (e.specialKind === 3) text = 'LIGHTNING — LEAVE THE CIRCLE'
  } else if (e.kind === 13) {
    if (e.specialKind === 1) text = 'SLAM — LEAVE THE RING'
    else if (e.specialKind === 2) text = 'SLAM!'
  }
  if (e.shiftT > 0) text = 'PHASE SHIFT — INVULNERABLE'
  return text
}

function showBossBanner({ kicker, title, sub, color = '#ffd98a', intro = false }) {
  if (!bossBanner) return
  bossBanner.style.setProperty('--boss-color', color)
  bossBanner.innerHTML = `
    <div class="boss-banner-kicker">${esc(kicker)}</div>
    <div class="boss-banner-title">${esc(title)}</div>
    <div class="boss-banner-sub">${esc(sub)}</div>`
  bossBanner.classList.toggle('intro', intro)
  bossBanner.classList.remove('hidden', 'show')
  // Restart the entrance animation when phases chain quickly.
  void bossBanner.offsetWidth
  bossBanner.classList.add('show')
  stage.classList.add('boss-banner-open')
  clearTimeout(bossBannerTimer)
  bossBannerTimer = setTimeout(() => {
    if (bossBanner) {
      bossBanner.classList.add('hidden')
      bossBanner.classList.remove('show')
    }
    stage.classList.remove('boss-banner-open')
  }, intro ? 2700 : 1400)
}

function hideBossBanner() {
  clearTimeout(bossBannerTimer)
  stage.classList.remove('boss-banner-open')
  if (bossBanner) {
    bossBanner.classList.add('hidden')
    bossBanner.classList.remove('show')
  }
}

function showPhaseBanner(e) {
  const info = BOSS_INFO[e.kind]
  const phase = info?.phases?.[e.phase - 1]
  if (!info || !phase) return
  const color = info.colors[Math.min(info.colors.length - 1, e.phase - 1)]
  showBossBanner({
    kicker: `${info.name.toUpperCase()} · PHASE ${roman(e.phase)} OF ${roman(info.phases.length)}`,
    title: phase.title,
    sub: `${phase.blurb} — the fight shifts`,
    color,
  })
}

/** Dramatic opening card the first time a map's boss pack appears. */
function announceBossIntro(s) {
  const bosses = (s?.enemies || []).filter((e) => BOSS_INFO[e.kind]).sort((a, b) => b.kind - a.kind)
  if (!bosses.length) { hideBossBanner(); return }
  sfx('bossRoar', 0.52)
  if (bosses.length > 1) {
    const names = bosses.map((e) => BOSS_INFO[e.kind].name).join(' & ')
    const phases = bosses.reduce((n, e) => n + BOSS_INFO[e.kind].phases.length, 0)
    showBossBanner({
      kicker: 'THE VAULT AWAKENS',
      title: names,
      sub: `${bosses.length} bosses · ${phases} phases · hold the line`,
      color: '#ffd98a',
      intro: true,
    })
    return
  }
  const e = bosses[0]
  const info = BOSS_INFO[e.kind]
  const phase = info.phases[0]
  showBossBanner({
    kicker: `${info.name.toUpperCase()} · PHASE I OF ${roman(info.phases.length)}`,
    title: phase.title,
    sub: `${info.epithet} — ${phase.blurb}`,
    color: info.colors[0],
    intro: true,
  })
}

function updateBossHud(s) {
  if (!bossHud) return
  const bosses = (s?.enemies || []).filter((e) => BOSS_INFO[e.kind]).sort((a, b) => b.kind - a.kind)
  if (!bosses.length) {
    if (!bossHud.classList.contains('hidden')) {
      hide(bossHud)
      hud.classList.remove('boss-fight')
      bossHud.innerHTML = ''
      bossHudSig = ''
    }
    return
  }
  show(bossHud)
  hud.classList.add('boss-fight')
  const duo = bosses.length > 1
  const sig = bosses.map((e) => `${e.kind}:${e.phase}:${bossTelegraph(e)}`).join('|')
  if (sig !== bossHudSig) {
    bossHudSig = sig
    bossHud.innerHTML = bosses.map((e) => {
      const info = BOSS_INFO[e.kind]
      const phases = info.phases
      const ci = Math.max(0, Math.min(phases.length - 1, (e.phase || 1) - 1))
      const phase = phases[ci]
      const color = info.colors[Math.min(info.colors.length - 1, ci)]
      const warning = bossTelegraph(e)
      const pips = phases.map((_, i) => `<i class="${i < e.phase - 1 ? 'done' : i === e.phase - 1 ? 'now' : ''}"></i>`).join('')
      const ticks = bossPhaseBounds(e.kind).slice(1, -1).map((f) => `<span class="boss-tick" style="left:${(f * 100).toFixed(2)}%"></span>`).join('')
      const pct = Math.max(0, Math.min(100, (e.hp / e.maxHp) * 100))
      return `<div class="boss-row ${duo ? 'duo' : 'solo'}" data-kind="${e.kind}" style="--boss:${color}">
        <div class="boss-head">
          <span class="boss-pips" aria-hidden="true">${pips}</span>
          <span class="boss-phase">PHASE ${roman(e.phase)}/${roman(phases.length)} · ${esc(phase.title)}</span>
          <span class="boss-warn ${warning ? 'urgent' : ''}">${esc(warning || phase.blurb)}</span>
        </div>
        <div class="boss-name">${esc(info.name)}</div>
        <div class="boss-bar" role="progressbar" aria-valuemin="0" aria-valuemax="${e.maxHp}" aria-valuenow="${e.hp.toFixed(1)}" aria-label="${esc(info.name)} health">
          <i class="boss-fill" style="width:${pct.toFixed(2)}%"></i>${ticks}
        </div>
      </div>`
    }).join('')
  }
  for (const e of bosses) {
    const row = bossHud.querySelector(`.boss-row[data-kind="${e.kind}"]`)
    const fill = row?.querySelector('.boss-fill')
    if (fill) fill.style.width = `${Math.max(0, Math.min(100, (e.hp / e.maxHp) * 100)).toFixed(2)}%`
    const bar = row?.querySelector('.boss-bar')
    if (bar) bar.setAttribute('aria-valuenow', e.hp.toFixed(1))
  }
}

function updateHud(s) {
  if (!s) return
  let changed = false
  for (let i = 0; i < 4; i++) {
    const p = s.players[i]
    if (!p.active) continue
    const card = hudTop.querySelector(`.pcard[data-slot="${i}"]`)
    if (!card) continue
    const w = WEAPONS[p.weaponId]
    const a = ABILITIES[p.abilityId]
    const cdKey = Math.ceil(p.abilityCd * 10)
    const sig = `${p.hp}|${p.maxHp}|${p.risk}|${p.curse}|${p.shield}|${p.lives}|${p.weaponId}|${p.abilityId}|${cdKey}|${p.hp <= 0}|${p.slowT > 0.05}`
    if (card.dataset.sig === sig) continue
    card.dataset.sig = sig
    changed = true
    const def = heroFor(i)
    const ready = p.abilityCd <= 0.01
    const maxCd = abilityMaxCd(p)
    const pct = ready ? 100 : Math.max(0, Math.min(100, Math.round((1 - p.abilityCd / maxCd) * 100)))
    const abilityCd = p.abilityCd.toFixed(1)
    card.classList.toggle('downed', p.hp <= 0)
    card.innerHTML = `
      <img class="pface" src="${def.face}" alt="">
      <div class="pbody">
        <div class="pname">${esc(def.name)}<span class="ptag ${p.hp <= 0 ? 'down' : p.slowT > 0.05 ? 'stone' : ''}">${p.hp <= 0 ? 'DOWN' : p.slowT > 0.05 ? 'PETRIFIED' : 'LIVE'}</span></div>
        <div class="hearts">${heartRow(p.hp, p.maxHp)}${p.shield > 0 ? `<span class="ward">WARD ×${p.shield}</span>` : ''}${p.lives > 0 ? `<span class="ward lives">9 LIVES ×${p.lives}</span>` : ''}</div>
        <div class="pweapon">${esc(w ? w.name : 'Unarmed')}</div>
        <div class="pability ${ready ? 'ready' : 'cooling'}" data-cd="${p.abilityCd.toFixed(2)}" role="group" aria-label="${esc(a ? a.name : 'Ability')} — ${ready ? 'ready' : `cooldown ${abilityCd} seconds`}">
          <img class="pability-icon" src="${esc(a?.icon || '')}" alt="">
          <div class="pability-main">
            <div class="pability-head">
              <span class="pability-label">ABILITY</span>
              <kbd class="pability-key">${abilityKeyFor(i)}</kbd>
              <span class="pability-name">${esc(a ? a.name : 'Ability')}</span>
            </div>
            <div class="pability-foot">
              <span class="pability-meter" aria-hidden="true"><i style="width:${pct}%"></i></span>
              <span class="pability-cd">${ready ? 'READY' : `<span class="cd-cap">CD</span>${abilityCd}<small>s</small>`}</span>
            </div>
          </div>
        </div>
        ${p.curse ? `<div class="curses">${curseHtml(p.curse)}</div>` : ''}
      </div>`
  }
  if (changed) syncHudButtons()
  const demo = run && run.demo ? ' · DEMO' : ''
  const tag = mapKind === 'combat' ? `${mapTag(s.floor)} · ${roomLabel()}` : mapTag(s.floor)
  if (mapKind === 'shop') {
    hudStatus.textContent = `${tag} · THE FENCE'S CAMP · COINS ${s.coins} · ${formatTime(s.time)}${demo}`
  } else if (s.enemiesLeft === 0 && s.roomCleared) {
    hudStatus.textContent = `${tag} · ${floorName(s.floor).toUpperCase()} · ROOM CLEAR · EXITS OPEN · COINS ${s.coins} · ${formatTime(s.time)}${demo}`
  } else {
    hudStatus.textContent = `${tag} · ${floorName(s.floor).toUpperCase()} · ENEMIES ${s.enemiesLeft} · KILLS ${s.kills} · COINS ${s.coins} · ${formatTime(s.time)}${demo}`
  }
  updateBossHud(s)
}

// ---------------------------------------------------------------------------
// Run lifecycle
// ---------------------------------------------------------------------------

function startGame({ demoMode = false, contractId = null } = {}) {
  if (mode !== 'lobby' && mode !== 'end' && mode !== 'board') return
  startScreen = false
  aboutOpen = false
  const contract = contractById(contractId) || contractById(DEFAULT_SCENARIO_ID) || SCENARIOS[0]
  const route = routeFor(contract)
  const firstMap = route[0] || 1
  const scenarioBonus = Math.max(0, Math.floor(Number(contract?.mods?.startCoins) || 0))
  if (demoMode) {
    run = {
      demo: true, activeMask: 15, seed: demoSeed, picks: [], buys: [], floor: firstMap,
      contract, heroes: [0, 1, 2, 3], startBonus: 0, scenarioBonus,
      curseSeen: 0, floorCurses: 0, recorded: false, rewardPaid: 0, newAchievements: [], newScenarios: [],
      campReturn: null,
    }
  } else {
    if (input.joinedCount() === 0) {
      const slot = input.joinKeyboard()
      if (slot >= 0) assignHeroForJoin(slot)
    }
    let mask = 0
    input.joined.forEach((j, i) => { if (j) mask |= (1 << i) })
    if (mask === 0) {
      const slot = input.joinKeyboard()
      if (slot >= 0) assignHeroForJoin(slot)
      mask = 1
    }
    // The guild purse becomes starting coins for this contract.
    const bonus = spendPurse(profile)
    saveProfile(profile)
    run = {
      demo: false, activeMask: mask,
      seed: ((Date.now() ^ Math.floor(Math.random() * 0x7fffffff)) >>> 0) || 1,
      picks: [], buys: [], floor: firstMap,
      contract, heroes: lobbyHeroes.slice(), startBonus: bonus, scenarioBonus,
      curseSeen: 0, floorCurses: 0, recorded: false, rewardPaid: 0, newAchievements: [], newScenarios: [],
      campReturn: null,
    }
  }
  lastScenarioId = contract.id
  mapIndex = Math.max(0, SCENARIOS.findIndex((c) => c.id === contract.id))
  run.demoGoal = null
  run.demoDoor = null
  run.shopOptions = null
  run.demoPlan = null
  resetBotNav()
  mode = 'play'
  paused = false
  closePadTest()
  closeLedger()
  for (const b of [againBtn, boardBtn, lobbyBtn]) b?.classList.remove('pad-focus')
  for (const b of pauseButtons()) b.classList.remove('pad-focus')
  input.pickupQueue.fill(false)
  resetShopGuide()
  acc = 0
  lastT = performance.now()
  hide(startEl); hide(aboutEl); hide(lobby); hide(contractBoard); hide(pauseEl); hide(endEl); hide(loading); hideToast(); hide(mapPrompt); hide(ledger)
  hideBossBanner()
  hide(bossHud)
  hud.classList.remove('boss-fight')
  bossHudSig = ''
  show(hud)
  renderer.heroes = runHeroDefs()
  buildHud(run.activeMask)
  snap = engine.init(run.seed, run.activeMask)
  for (let i = 0; i < 4; i++) {
    if (run.activeMask & (1 << i)) engine.setHero(i, run.heroes[i])
  }
  const startingCoins = (run.startBonus || 0) + (run.scenarioBonus || 0)
  if (startingCoins > 0) engine.addCoins(startingCoins)
  loadCombatMap(firstMap, 'skirmish')
  if (startingCoins > 0) {
    let msg
    if (run.startBonus > 0 && run.scenarioBonus > 0) msg = `Guild purse: ${run.startBonus} + field advance: ${run.scenarioBonus} coins into the tin!`
    else if (run.startBonus > 0) msg = `Guild purse: ${run.startBonus} coins into the tin!`
    else msg = `Field advance: ${run.scenarioBonus} coins into the tin!`
    showToast(msg, 2400)
    sfx('coin', 0.4)
  }
  stopMusic()
  playMusic(combatMusicKey(firstMap, snap))
  if (document.activeElement && document.activeElement.blur) document.activeElement.blur()
  drawScene(performance.now() / 1000)
  hideTooltip()
}

function loadCombatMap(floor, phase = 'guardian') {
  mapKind = 'combat'
  const skirmish = phase === 'skirmish'
  const side = phase === SIDE_STAGE
  const guardian = !skirmish && !side
  resetShopGuide()
  renderer.resetEffects()
  const base = skirmish ? skirmishFor(floor) : side ? (sideFor(floor) || roomFor(floor)) : roomFor(floor)
  currentRoom = {
    ...base,
    doors: base.doors || [],
    stage: skirmish ? 'skirmish' : side ? SIDE_STAGE : 'guardian',
    finalMap: guardian ? isFinalMap(activeContract(), floor) : false,
  }
  // Curse pickups and the contract's extra-enemy hook belong to the guardian
  // room only; the skirmish room is a plain fight, and the side room holds one
  // guaranteed weapon pickup on its treasure spot.
  const pickups = skirmish ? [] : side ? sidePickupsFor(currentRoom, floor) : pickupsFor(currentRoom, floor)
  const extra = guardian ? (activeContract()?.mods?.extraEnemies?.[floor] || []) : []
  const roster = skirmish ? [...(FLOOR_SKIRMISH_ROSTERS[floor] || [])]
    : side ? [...(FLOOR_SIDE_ROSTERS[floor] || [])]
      : [...(FLOOR_ROSTERS[floor] || []), ...extra]
  snap = engine.configureFloor(floor, currentRoom, roster, pickups)
  renderer.currentRoom = currentRoom
  renderer.shopOptions = null
  run.floor = floor
  run.phase = phase
  run.room = currentRoom
  run.demoGoal = null
  run.demoDoor = null
  run.demoPlan = null
  run.shopOptions = null
  // Demo bots skip the optional side room and only detour to the Fence after
  // a guardian room on odd maps.
  run.demoVisitShop = run.demo ? (guardian && floor % 2 === 1) : false
  acc = 0
  lastShot = 0
  lastEnemyShot = 0
  lastT = performance.now()
  prev = capturePrev(snap)
  hideTooltip()
  updateHud(snap)
  updateMapPrompt()
  announceBossIntro(snap)
}

function loadShopMap(fromStage = run?.phase) {
  mapKind = 'shop'
  hideBossBanner()
  resetShopGuide()
  const shopFloor = snap.floor || run.floor || 1
  // A camp entered from a side room returns into the same map's guardian room;
  // a camp entered after the guardian advances/finishes as before. The engine
  // keeps the same stock/sold state/altars across camp returns on one map.
  run.campReturn = fromStage === SIDE_STAGE ? 'guardian' : 'next'
  currentRoom = {
    ...shopRoom,
    finalMap: run.campReturn === 'next' && isFinalStage(activeContract(), shopFloor, 'guardian'),
  }
  renderer.resetEffects()
  snap = engine.configureFloor(shopFloor, currentRoom, [], [])
  renderer.currentRoom = currentRoom
  const draft = engine.draft()
  run.shopOptions = (draft[0]?.options || []).slice()
  renderer.shopOptions = run.shopOptions
  run.demoPlan = run.demo ? buildDemoShopPlan() : null
  run.floor = snap.floor
  run.phase = 'camp'
  run.room = currentRoom
  run.demoGoal = null
  run.demoDoor = null
  acc = 0
  lastShot = 0
  lastEnemyShot = 0
  lastT = performance.now()
  prev = capturePrev(snap)
  hideTooltip(); hideToast()
  stopMusic()
  playMusic('appraiser')
  updateHud(snap)
  updateMapPrompt()
  renderer.flash('10, 14, 12', 0.22)
  drawScene(performance.now() / 1000)
}

function exitThroughDoor(now) {
  if (mode !== 'play' || !snap) return
  const idx = (snap.exitDoor || 0) - 1
  if (idx < 0 || !currentRoom || !currentRoom.doors?.[idx]) return
  const door = currentRoom.doors[idx]
  if (mapKind === 'combat' && door.to === 'shop') {
    loadShopMap(run.phase)
    sfx('pickup', 0.28)
    return
  }
  const floor = snap.floor || run.floor || 1
  // Skirmish room: the left door takes the optional side/treasure branch; the
  // right door goes straight into the guardian room.
  if (mapKind === 'combat' && run.phase === 'skirmish') {
    if (door.to === 'side') {
      loadCombatMap(floor, SIDE_STAGE)
      stopMusic()
      playMusic(combatMusicKey(floor, snap))
      showToast(`Side chamber: ${sideChamber(floor)}`, 1500)
    } else {
      loadCombatMap(floor, 'guardian')
      stopMusic()
      playMusic(combatMusicKey(floor, snap))
      showToast(`Next: ${guardianChamber(floor)}`, 1500)
    }
    renderer.flash('10, 14, 12', 0.22)
    sfx('pickup', 0.28)
    return
  }
  // Side room → the same map's guardian room (its left camp door was handled
  // above and returns here from the camp's north gate).
  if (mapKind === 'combat' && run.phase === SIDE_STAGE) {
    loadCombatMap(floor, 'guardian')
    stopMusic()
    playMusic(combatMusicKey(floor, snap))
    showToast(`Next: ${guardianChamber(floor)}`, 1500)
    renderer.flash('10, 14, 12', 0.22)
    sfx('pickup', 0.28)
    return
  }
  // Camp entered from a side room exits into that map's guardian room.
  if (mapKind === 'shop' && run.campReturn === 'guardian') {
    loadCombatMap(floor, 'guardian')
    stopMusic()
    playMusic(combatMusicKey(floor, snap))
    showToast(`Next: ${guardianChamber(floor)}`, 1500)
    renderer.flash('10, 14, 12', 0.22)
    sfx('pickup', 0.28)
    return
  }
  // The finish only happens after the final map's guardian room (or its
  // post-guardian camp), never from a skirmish, side room or mid-map camp.
  if (isFinalStage(activeContract(), floor, 'guardian')) {
    snap = engine.finishRun(true)
    finishRun(true)
    return
  }
  const next = nextMap(activeContract(), floor) ?? floor + 1
  loadCombatMap(next, 'skirmish')
  stopMusic()
  playMusic(combatMusicKey(next, snap))
  showToast(`Next stop: ${floorName(next)}`, 1600)
  renderer.flash('10, 14, 12', 0.22)
  sfx('pickup', 0.28)
}

function backToLobby() {
  mode = 'lobby'
  hideBossBanner()
  startScreen = false
  aboutOpen = false
  paused = false
  closePadTest()
  closeLedger()
  for (const b of [againBtn, boardBtn, lobbyBtn]) b?.classList.remove('pad-focus')
  for (const b of pauseButtons()) b.classList.remove('pad-focus')
  lobbyHeroes = [0, 1, 2, 3]
  mapIndex = Math.max(0, SCENARIOS.findIndex((c) => c.id === DEFAULT_SCENARIO_ID))
  lastScenarioId = DEFAULT_SCENARIO_ID
  resetShopGuide()
  snap = null
  run = null
  currentRoom = null
  mapKind = 'combat'
  renderer.currentRoom = null
  renderer.shopOptions = null
  renderer.heroes = PLAYER_SLOTS
  hideToast(); hideTooltip(); hide(mapPrompt)
  hide(startEl); hide(aboutEl); hide(hud); hide(pauseEl); hide(endEl); hide(contractBoard); hide(ledger)
  show(lobby)
  stopMusic()
  playMusic('title')
  sfx('uiBack', 0.26)
  input.reset()
  renderLobby()
  syncLobbyFocus()
  renderer.draw(null)
}

function capturePrev(s) {
  return {
    players: s.players.map((p) => ({
      hp: p.hp, risk: p.risk, curse: p.curse, pulse: p.pulse, abilityCd: p.abilityCd,
      weaponId: p.weaponId, shield: p.shield, slowT: p.slowT, lives: p.lives,
    })),
    enemies: s.enemies.map((e) => ({
      kind: e.kind, x: e.x, y: e.y, hp: e.hp, maxHp: e.maxHp, aggro: e.aggro,
      phase: e.phase, shiftT: e.shiftT, specialKind: e.specialKind, specialT: e.specialT,
    })),
    covers: s.covers.map((c) => ({ x: c.x, y: c.y, hp: c.hp })),
    playerBulletList: s.bullets.filter((b) => b.owner < 4).map((b) => ({ owner: b.owner, x: b.x, y: b.y })),
    playerBullets: s.bullets.filter((b) => b.owner < 4).length,
    enemyBullets: s.bullets.filter((b) => b.owner >= 100).length,
  }
}

function observeSnapshot(s, nowMs) {
  if (!prev) { prev = capturePrev(s); return }
  const q = prev

  // Players: pickups, hurt and ability feedback.
  for (let i = 0; i < 4; i++) {
    const p = s.players[i]
    const old = q.players[i]
    if (!p.active) continue
    if (p.weaponId !== old.weaponId && p.weaponId) {
      const w = WEAPONS[p.weaponId]
      showToast(`${heroLabel(i)} swapped to ${w ? w.name : 'a new weapon'}!`, 1600)
      renderer.burst(p.x, p.y - 4, { count: 9, colors: ['#ffe09a', '#ffd34d', '#fff6d8'], speed: 45, life: 0.5 })
      sfx('pickup', 0.45)
    }
    if (p.risk > old.risk || (p.curse & ~old.curse)) {
      const added = p.curse & ~old.curse
      if (run && added) {
        run.curseSeen = (run.curseSeen || 0) | added
        run.floorCurses = (run.floorCurses || 0) + curseIds(added).length
      }
      const names = curseIds(added).map((id) => CURSES[id]?.name).filter(Boolean)
      if (names.length || p.risk > old.risk) {
        showToast(`${heroLabel(i)} picked up ${names.join(' + ') || 'a curse'}!`, 1800)
        renderer.burst(p.x, p.y - 4, { count: 12, colors: ['#c79aff', '#f0ddff', '#8f5bd8'], speed: 46, life: 0.5 })
        renderer.ring(p.x, p.y, { radius: 16, color: '#d9abff', life: 0.3 })
        sfx('pickup', 0.5)
      }
    }
    // Nine Lives: a lethal hit was caught at 1 heart (lives decreased, still up).
    if (old.lives > 0 && p.lives < old.lives && p.hp > 0) {
      renderer.ring(p.x, p.y, { radius: 22, color: '#ffe09a', life: 0.45, width: 3 })
      renderer.burst(p.x, p.y - 2, { count: 16, colors: ['#ffe09a', '#fff6d8', '#f7d24b'], speed: 62, life: 0.5, gravity: -20 })
      renderer.text(p.x, p.y - 26, 'NINE LIVES!', '#ffe09a', true)
      renderer.flash('255, 224, 154', 0.08)
      showToast(`${heroLabel(i)} used Nine Lives and hangs on with 1 heart!`, 2000)
      sfx('blessing', 0.5)
    }
    if (p.hp < old.hp - 0.01) {
      sfx('hit', 0.42)
      renderer.shake(1.5, 0.18)
      renderer.flash('214, 58, 44', 0.13)
      if (p.hp <= 0 && old.hp > 0) {
        renderer.text(p.x, p.y - 24, 'DOWN!', '#ffb0a8', true)
        renderer.shake(2.6, 0.25)
        showToast(`${heroLabel(i)} is down — The Fence can revive them.`, 1900)
      }
    }
    if (p.slowT > 0.05 && old.slowT <= 0.05 && p.hp > 0) {
      renderer.text(p.x, p.y - 24, 'PETRIFIED!', '#ffe6a0')
      renderer.burst(p.x, p.y + 3, { count: 9, colors: ['#e8dfb6', '#b9ae86', '#fff2c8'], speed: 38, life: 0.4, gravity: 80 })
      renderer.ring(p.x, p.y + 4, { radius: 14, color: '#ffe6a0', life: 0.3 })
      renderer.shake(1.0, 0.12)
      sfx('hit', 0.28)
      if (run && !run.demo && !run.slowHintShown) {
        run.slowHintShown = true
        showToast("Petrified — the Basilisk's stone shards slow your movement.", 2200)
      }
    }
    const pulseKind = classifyPulse(p, old)
    if (pulseKind === 'ability') {
      const a = p.abilityId
      const col = heroFor(i).color
      if (a === 1) {
        renderer.ring(p.x, p.y, { radius: 18, color: col, life: 0.28 })
        renderer.burst(p.x, p.y + 4, { count: 8, colors: ['#d9c8a8', '#fff2c8', '#8b7a62'], speed: 36, life: 0.36, gravity: 40 })
        renderer.text(p.x, p.y - 22, 'POUNCE', '#ffe09a')
        renderer.shake(1.2, 0.12)
        sfx('shock', 0.24)
      } else if (a === 2) {
        renderer.burst(p.x + p.aimX * 10, p.y + p.aimY * 10, { count: 9, colors: ['#ffcf8a', '#e7aa6c', '#fff2c8'], speed: 50, life: 0.32 })
        renderer.text(p.x, p.y - 22, 'HAIRBALL!', '#ffe09a')
        renderer.shake(1.1, 0.12)
        sfx('fireball', 0.32)
      } else if (a === 3) {
        renderer.ring(p.x, p.y, { radius: 34, color: '#fff2c8', life: 0.34, width: 3 })
        renderer.burst(p.x, p.y, { count: 20, colors: ['#fff2c8', '#ffb347', '#ff8a5c'], speed: 95, life: 0.42 })
        renderer.text(p.x, p.y - 26, 'BARK!', '#fff2c8', true)
        renderer.flash('255, 224, 154', 0.1)
        renderer.shake(3.4, 0.24)
        sfx('shock', 0.55)
      } else if (a === 4) {
        renderer.burst(p.x, p.y + 4, { count: 10, colors: [col, '#fff2c8', '#ffe09a'], speed: 60, life: 0.4 })
        renderer.text(p.x, p.y - 22, 'ZOOMIES!', '#ffe09a')
        renderer.shake(0.9, 0.12)
        sfx('pickup', 0.32)
      } else if (a === 5) {
        renderer.burst(p.x + p.aimX * 12, p.y + p.aimY * 12, { count: 8, colors: ['#e9dcff', '#a78bfa', '#fff2c8'], speed: 82, life: 0.3 })
        renderer.text(p.x, p.y - 22, 'SNIPE!', '#e2d4ff')
        renderer.shake(0.8, 0.1)
        sfx('shoot', 0.42)
      } else if (a === 6) {
        renderer.ring(p.x, p.y, { radius: 30, color: '#a8ffe8', life: 0.44, width: 3 })
        renderer.burst(p.x, p.y + 2, { count: 14, colors: ['#b8ffe6', '#fff2c8', '#5fd4c4'], speed: 44, life: 0.46, gravity: -26 })
        renderer.text(p.x, p.y - 24, 'FIRST AID!', '#b8ffe6')
        sfx('blessing', 0.42)
      } else if (a === 7) {
        renderer.ring(p.x, p.y, { radius: 40, color: '#ffd6e8', life: 0.36, width: 3 })
        renderer.burst(p.x, p.y, { count: 16, colors: ['#ffd6e8', '#fff2c8', '#f472b6'], speed: 70, life: 0.42 })
        renderer.text(p.x, p.y - 26, 'WATCHDOG!', '#ffd6e8')
        renderer.shake(1.1, 0.12)
        sfx('shock', 0.34)
      } else {
        renderer.ring(p.x, p.y, { radius: 26, color: '#ffd9a8', life: 0.3, width: 2 })
        renderer.burst(p.x, p.y, { count: 12, colors: ['#ffd9a8', '#ff9f43', '#fff2c8'], speed: 62, life: 0.38 })
        renderer.text(p.x, p.y - 22, 'TAIL SPIN!', '#ffd9a8')
        renderer.shake(0.9, 0.1)
        sfx('fireball', 0.32)
      }
    } else if (pulseKind === 'mirror') {
      // Cursed Mirror reuses the engine's ability_pulse flag every 2.4s. Give it
      // distinct purple feedback so it never reads as the hero's active ability.
      renderer.ring(p.x, p.y, { radius: 24, color: '#d9abff', life: 0.36, width: 2 })
      renderer.burst(p.x, p.y - 2, { count: 14, colors: ['#c79aff', '#f0ddff', '#8f5bd8'], speed: 58, life: 0.42 })
      renderer.text(p.x, p.y - 26, 'MIRROR!', '#e7c8ff')
      renderer.shake(0.9, 0.1)
      sfx('shock', 0.2)
    }
  }

  // Impact feedback for one-shot special rounds: Fizzbang burst / Static Yarn arc.
  for (let i = 0; i < 4; i++) {
    const oldW = q.players[i]?.weaponId
    const w = WEAPONS[oldW]
    if (!w || (w.behavior !== 'explosive' && w.behavior !== 'chain')) continue
    const oldShots = (q.playerBulletList || []).filter((b) => b.owner === i)
    if (!oldShots.length || s.bullets.some((b) => b.owner === i)) continue
    const hit = oldShots[oldShots.length - 1]
    if (!hit) continue
    if (w.behavior === 'explosive') {
      renderer.ring(hit.x, hit.y, { radius: 26, color: '#ffb347', life: 0.34, width: 3 })
      renderer.ring(hit.x, hit.y, { radius: 12, color: '#fff2c8', life: 0.24, width: 2 })
      renderer.burst(hit.x, hit.y, { count: 20, colors: ['#ffe09a', '#ffb347', '#ff8a5c', '#fff2c8'], speed: 95, life: 0.46, size: 2.1 })
      renderer.flash('255, 196, 110', 0.08)
      renderer.shake(1.6, 0.15)
      sfx('shock', 0.22)
    } else {
      const targets = s.enemies.filter((e) => Math.hypot(e.x - hit.x, e.y - hit.y) <= 64).slice(0, 3)
      for (const e of targets) renderer.zap(hit.x, hit.y, e.x, e.y, { color: '#9ff2ff', life: 0.24 })
      renderer.ring(hit.x, hit.y, { radius: 10, color: '#9ff2ff', life: 0.2 })
      sfx('shock', 0.18)
    }
  }

  // Enemy matches: damage numbers / hit sparks, deaths and rare-drop bursts.
  const usedPrev = new Set()
  for (const e of s.enemies) {
    let match = -1
    // Bosses can teleport (Kitsune's blink) or dive far in one tick, so match
    // them by kind across a wide radius; ordinary enemies match locally.
    let best = e.kind >= 9 ? 260 : 38
    for (let j = 0; j < q.enemies.length; j++) {
      if (usedPrev.has(j)) continue
      const pe = q.enemies[j]
      if (pe.kind !== e.kind) continue
      const d = Math.hypot(pe.x - e.x, pe.y - e.y)
      if (d < best) { best = d; match = j }
    }
    if (match >= 0) {
      usedPrev.add(match)
      const pe = q.enemies[match]
      if (e.hp < pe.hp - 0.01) {
        const dmg = pe.hp - e.hp
        const label = Number.isInteger(dmg) ? String(dmg) : dmg.toFixed(1)
        renderer.text(e.x, e.y - 14, `-${label}`, '#ffe9a8')
        renderer.burst(e.x, e.y - 3, { count: 4, colors: ['#fff2c8', '#ffd34d'], speed: 34, life: 0.22, size: 1.3, gravity: 20 })
        renderer.shake(0.45, 0.07)
      }
      if (e.phase > pe.phase && BOSS_INFO[e.kind]) {
        const info = BOSS_INFO[e.kind]
        const col = info.colors[Math.min(info.colors.length - 1, e.phase - 1)]
        showPhaseBanner(e)
        renderer.ring(e.x, e.y, { radius: 26, color: col, life: 0.5, width: 3 })
        renderer.ring(e.x, e.y, { radius: 14, color: '#fff2c8', life: 0.34, width: 2 })
        renderer.burst(e.x, e.y, { count: 26, colors: [col, '#fff2c8', '#ffe09a'], speed: 105, life: 0.55, size: 2.2 })
        renderer.flash('255, 236, 180', 0.16)
        renderer.shake(4.2, 0.34)
        sfx('bossRoar', 0.62)
        sfx('shock', 0.3)
        playMusic('boss')
      } else if (e.kind >= 9 && e.specialKind && e.specialKind !== pe.specialKind) {
        if (e.specialKind === 2 || e.specialKind === 3) sfx('shock', 0.28)
        else sfx(e.kind === 9 ? 'pickup' : e.kind === 12 ? 'fireball' : 'shock', 0.26)
      }
    }
  }
  for (let j = 0; j < q.enemies.length; j++) {
    if (usedPrev.has(j)) continue
    const dead = q.enemies[j]
    const bossInfo = BOSS_INFO[dead.kind]
    const boss = Boolean(bossInfo)
    const elite = dead.kind >= 9 && !boss
    const colors = boss ? [...new Set([...bossInfo.colors, '#fff2c8'])] : ['#ffe09a', '#ffb347', '#fff2c8', '#c9a26a']
    renderer.burst(dead.x, dead.y + 2, { count: boss ? 30 : elite ? 18 : 12, colors, speed: boss ? 110 : 75, life: boss ? 0.65 : 0.45, size: boss ? 2.4 : 1.9 })
    renderer.ring(dead.x, dead.y, { radius: boss ? 30 : 18, color: boss ? '#ffe09a' : '#ffd34d', life: 0.32, width: boss ? 3 : 2 })
    renderer.text(dead.x, dead.y - 16, boss ? `${bossInfo.name.toUpperCase()} DOWN!` : elite ? 'ELITE DOWN!' : 'POOF!', boss ? '#fff2c8' : '#ffe09a', boss)
    renderer.shake(boss ? 4.5 : elite ? 2.4 : 1.2, boss ? 0.32 : 0.18)
    if (elite || boss) {
      renderer.flash('255, 196, 110', boss ? 0.16 : 0.1)
      sfx('explosion', boss ? 0.6 : 0.35)
    }
    if (boss && !s.enemies.some((e) => BOSS_INFO[e.kind])) hideBossBanner()
  }

  // Destroyed destructible cover: an actual little explosion.
  const currentCovers = new Set(s.covers.map((c) => `${Math.round(c.x)}:${Math.round(c.y)}`))
  for (const c of q.covers) {
    if (currentCovers.has(`${Math.round(c.x)}:${Math.round(c.y)}`)) continue
    const cx = c.x + 8
    const cy = c.y + 8
    renderer.burst(cx, cy, { count: 26, colors: ['#ffe09a', '#ffb347', '#ff8a5c', '#d7b381', '#8a5a3a'], speed: 105, life: 0.55, size: 2.2, gravity: 150 })
    renderer.ring(cx, cy, { radius: 30, color: '#ffcf7a', life: 0.36, width: 3 })
    renderer.burst(cx, cy + 6, { count: 10, colors: ['#5b4634', '#8a6a4c', '#d7b381'], speed: 45, life: 0.6, size: 2.2, gravity: 160 })
    renderer.text(cx, cy - 16, 'CRATE!', '#ffe9a8', true)
    renderer.flash('255, 190, 90', 0.12)
    renderer.shake(3.2, 0.26)
    sfx('explosion', 0.52)
  }

  // Gunfire sounds, throttled.
  const pShots = s.bullets.filter((b) => b.owner < 4).length
  if (pShots > q.playerBullets && nowMs - lastShot > 85) {
    sfx('shoot', 0.14)
    lastShot = nowMs
  }
  const eShots = s.bullets.filter((b) => b.owner >= 100).length
  if (eShots > q.enemyBullets && nowMs - lastEnemyShot > 140) {
    sfx('fireball', 0.18)
    lastEnemyShot = nowMs
  }

  prev = capturePrev(s)
}

// ---------------------------------------------------------------------------
// The Fence's Camp: a walkable shop with altars and weapon displays
// ---------------------------------------------------------------------------

function drawScene(now = performance.now() / 1000) {
  if (!renderer || !snap) return
  renderer.shopOptions = mapKind === 'shop' && run ? run.shopOptions : null
  renderer.draw(snap, { now })
}

function buildDemoShopPlan() {
  const plan = [[], [], [], []]
  if (!snap || !currentRoom || currentRoom.kind !== 'shop') return plan
  const altars = currentRoom.altars || []
  const weapons = currentRoom.weapons || []
  const approachY = currentRoom.weaponApproachY || 107
  // One altar step per carried curse; a hero can redeem several times.
  for (let i = 0; i < 4; i++) {
    const p = snap.players[i]
    if (!p.active || p.hp <= 0) continue
    const curses = curseIds(p.curse).length
    if (curses > 0 && altars.length) {
      const idx = i % altars.length
      let riskAfter = p.risk
      for (let c = 0; c < curses; c++) {
        riskAfter = Math.max(0, riskAfter - 2)
        plan[i].push({ type: 'altar', index: idx, x: altars[idx][0], y: altars[idx][1], done: false, riskAfter })
      }
    }
  }
  // Shared one-copy stock: each display goes to at most one hero, and only
  // while the shared coin tin can afford the planned purchases.
  let budget = snap.coins
  const assigned = new Set()
  for (let sIdx = 0; sIdx < 2; sIdx++) {
    const wid = snap.shop[sIdx]
    const price = snap.shopPrices[sIdx]
    if (!wid || price > budget) continue
    let buyer = -1
    for (let i = 0; i < 4; i++) {
      const p = snap.players[i]
      if (!p.active || p.hp <= 0 || assigned.has(i) || p.weaponId === wid) continue
      buyer = i
      break
    }
    if (buyer < 0) continue
    assigned.add(buyer)
    budget -= price
    plan[buyer].push({ type: 'buy', slot: sIdx, x: weapons[sIdx][0], y: approachY, done: false })
  }
  return plan
}

function updateDemoShop() {
  if (!run || !run.demo || mapKind !== 'shop' || !snap) return
  const plan = run.demoPlan || []
  const goals = [null, null, null, null]
  for (let i = 0; i < 4; i++) {
    const p = snap.players[i]
    if (!p.active || p.hp <= 0) continue
    const steps = plan[i] || []
    let step = steps.find((st) => !st.done)
    if (step && !autoDemoInteract) {
      // No-auto QA: mark steps the human already resolved (risk lowered by a
      // redemption, or the display sold and gone from the cart).
      while (step) {
        if (step.type === 'altar' && p.risk <= (step.riskAfter ?? 0)) step.done = true
        else if (step.type === 'buy' && snap.shop[step.slot] === 0) step.done = true
        else break
        step = steps.find((st) => !st.done)
      }
    }
    if (step) {
      const d = Math.hypot(p.x - step.x, p.y - step.y)
      if (autoDemoInteract && d <= 9) {
        if (step.type === 'altar') performRedeem(i, step.index)
        else performBuy(i, step.slot)
        step.done = true
        step = steps.find((st) => !st.done)
      }
      if (step) { goals[i] = { x: step.x, y: step.y }; continue }
    }
    // Only leave once every guildmate has finished their shopping; otherwise
    // bots with nothing to do would walk out early and cut the visit short.
    // A downed hero cannot act, so their pending steps must not hold the camp
    // open (Cursed Mirror pulses can down a bot inside camp).
    const allDone = plan.every((steps, k) => {
      const q = snap.players[k]
      return !q || !q.active || q.hp <= 0 || steps.every((st) => st.done)
    })
    if (!allDone) continue
    const door = snap.doors?.[0]
    if (door && door.active) goals[i] = doorGoalFor(p, door)
  }
  run.demoGoal = goals
}

function performRedeem(slot, altarIndex) {
  if (!snap || mapKind !== 'shop' || !run) return false
  const altar = currentRoom.altars?.[altarIndex] || [snap.players[slot].x, snap.players[slot].y]
  const choice = altarIndex + 1
  const optionId = run.shopOptions?.[altarIndex]
  const curseId = nextCurseBit(snap.players[slot].curse)
  const curseName = CURSES[curseId]?.name || 'a curse'
  if (!engine.redeem(slot, choice)) return false
  snap = engine.snapshot()
  run.picks.push({ slot, id: optionId })
  const def = heroFor(slot)
  const b = BLESSINGS[optionId]
  renderer.ring(altar[0], altar[1], { radius: 20, color: '#c79aff', life: 0.34, width: 2 })
  renderer.burst(altar[0], altar[1] - 6, { count: 16, colors: ['#c79aff', '#f0ddff', '#ffe09a'], speed: 52, life: 0.5 })
  renderer.text(altar[0], altar[1] - 20, 'CURSE REDEEMED!', '#ffe09a', true)
  sfx('blessing', 0.58)
  showToast(`${def.name} redeemed ${curseName} for ${b ? b.name : 'a blessing'}!`, 1700)
  prev = capturePrev(snap)
  updateHud(snap)
  updateMapPrompt()
  return true
}

function performBuy(slot, shopSlot) {
  if (!snap || mapKind !== 'shop' || !run) return false
  const wid = snap.shop[shopSlot]
  const price = snap.shopPrices[shopSlot]
  const def = WEAPONS[wid]
  if (!engine.buy(slot, shopSlot)) return false
  snap = engine.snapshot()
  run.buys.push({ slot, id: wid, price })
  const p = snap.players[slot]
  const pl = heroFor(slot)
  renderer.ring(p.x, p.y, { radius: 16, color: '#ffe09a', life: 0.28, width: 2 })
  renderer.burst(p.x, p.y - 4, { count: 12, colors: ['#ffe09a', '#ffd34d', '#fff6d8'], speed: 50, life: 0.45 })
  renderer.text(p.x, p.y - 22, 'NEW WEAPON!', '#ffe09a', true)
  const display = currentRoom.weapons?.[shopSlot]
  if (display) renderer.text(display[0], display[1] - 16, 'SOLD!', '#ffe29a', true)
  sfx('coin', 0.55)
  showToast(`${pl.name} bought ${def ? def.name : 'a weapon'} for ${price} coins!`, 1700)
  prev = capturePrev(snap)
  updateHud(snap)
  updateMapPrompt()
  return true
}

function processShopInteractions() {
  if (!snap || mapKind !== 'shop' || mode !== 'play' || paused) return
  const pressed = input.interactSlots()
  if (!pressed.length) return
  for (const slot of pressed) {
    const p = snap.players[slot]
    if (!p || !p.active || p.hp <= 0) continue
    const act = shopActionFor(slot, snap, currentRoom)
    if (!act) continue
    if (act.kind === 'altar') {
      if (act.canRedeem) performRedeem(slot, act.index)
      else showToast('No curses to redeem.', 1400)
    } else {
      if (act.canBuy) performBuy(slot, act.index)
      else if (act.equipped) showToast('Already equipped.', 1200)
      else if (snap.coins < act.price) showToast(`Need ${act.price} coins for ${WEAPONS[act.wid]?.name || 'that weapon'}.`, 1500)
    }
  }
}

// ---------------------------------------------------------------------------
// Pause / inventory
// ---------------------------------------------------------------------------

function pauseItemLine(def, { curse = false, count = 0 } = {}) {
  const name = count > 1 ? `${def.name} ×${count}` : def.name
  return `<div class="item-line ${curse ? 'curse' : ''}"${tipAttr(def.name, def.desc || def.blurb || '')}>
    <img src="${def.icon}" alt="">
    <div><b>${esc(name)}</b> — <span class="item-desc">${esc(def.desc || def.blurb || '')}</span></div>
  </div>`
}

function buildPauseDom() {
  if (!snap) return
  pauseTitle.textContent = 'The guild takes five.'
  const where = mapKind === 'shop' ? "The Fence's Camp" : `${floorName(snap.floor)} · ${roomLabel().toLowerCase()}`
  const enemies = mapKind === 'shop' ? '' : ` · ${snap.enemiesLeft} enemies left`
  pauseMeta.innerHTML = `<b>${esc(activeContract().name)} · ${esc(where)}</b> · map ${routePos(snap.floor) + 1}/${routeCount()}<br>${formatTime(snap.time)} run time · ${snap.coins} coins${enemies}`
  let html = ''
  for (let i = 0; i < 4; i++) {
    const p = snap.players[i]
    if (!p.active) continue
    const def = heroFor(i)
    const w = WEAPONS[p.weaponId]
    const a = ABILITIES[p.abilityId]
    const cursesHeld = curseIds(p.curse)
    const blessings = { ...decodeBlessingPack(p.blessingPack), ...decodeExtraBlessingPack(p.blessingPack2), ...decodeThirdBlessingPack(p.blessingPack3) }
    const blessingIds = Object.keys(blessings).map(Number).sort((x, y) => x - y)
    const curseHTML = cursesHeld.length
      ? cursesHeld.map((id) => pauseItemLine(CURSES[id], { curse: true })).join('')
      : '<div class="muted">No curses right now.</div>'
    const blessHTML = blessingIds.length
      ? blessingIds.map((id) => pauseItemLine(BLESSINGS[id], { count: blessings[id] })).join('')
      : '<div class="muted">No blessings collected yet.</div>'
    const ready = p.abilityCd <= 0.01
    const maxCd = abilityMaxCd(p)
    const shortFuse = (p.curse & (1 << 5)) !== 0
    const quickWit = Math.min(((p.blessingPack3 || 0) >>> 0) & 0xf, 3)
    const cdMods = []
    if (shortFuse) cdMods.push('Short Fuse ×1.35')
    if (quickWit > 0) cdMods.push(`Quick Wit ×${(1 - 0.15 * quickWit).toFixed(2)}`)
    const abPct = ready ? 100 : Math.max(0, Math.min(100, Math.round((1 - p.abilityCd / maxCd) * 100)))
    html += `<div class="pause-player ${p.hp <= 0 ? 'downed' : ''}" style="--pc:${def.color}">
      <img class="pause-face" src="${def.face}" alt="">
      <div>
        <div class="pause-head">
          <div><div class="pause-name">${esc(def.name)}</div><div class="pause-role">P${i + 1} · ${esc(def.role)}</div></div>
          <div class="pstatus ${p.hp <= 0 ? 'down' : ''}">${p.hp <= 0 ? 'DOWN — waiting for The Fence' : 'LIVE'}</div>
        </div>
        <div class="pause-hp">${heartRow(p.hp, p.maxHp)}${p.shield > 0 ? `<span class="ward">WARD ×${p.shield}</span>` : ''}${p.lives > 0 ? `<span class="ward lives">9 LIVES ×${p.lives}</span>` : ''}${p.risk > 0 ? `<span class="curse" style="margin-left:6px"><b>risk ${p.risk}</b></span>` : ''}</div>
        <div class="loadout">
          <div class="loadout-box">
            <h4>Equipped weapon</h4>
            <div class="loadout-title">${esc(w ? w.name : 'Unarmed')}</div>
            <div class="loadout-sub">${esc(w ? w.desc : '')}</div>
            ${w?.trait ? `<div class="loadout-trait"><span class="mini-tag">TRAIT</span> ${esc(w.trait)}</div>` : ''}
            ${w ? weaponVitalsHtml(w, { pack: p.blessingPack, pack2: p.blessingPack2, compact: true }) : ''}
          </div>
          <div class="loadout-box">
            <h4>Active ability</h4>
            <div class="loadout-title">${esc(a ? a.name : 'Ability')}</div>
            <div class="loadout-sub">${esc(a ? a.desc : '')}</div>
            <div class="pause-ability-state ${ready ? 'ready' : 'cooling'}">
              <b>${ready ? 'READY' : `COOLDOWN ${p.abilityCd.toFixed(1)}s`}</b>
              <span>base ${a ? a.cd.toFixed(1) : '?'}s${cdMods.length ? ` · ${cdMods.join(' · ')} (${maxCd.toFixed(1)}s)` : ''}</span>
            </div>
            <div class="pause-ability-bar ${ready ? 'ready' : 'cooling'}" aria-hidden="true"><i style="width:${abPct}%"></i></div>
          </div>
        </div>
        <div class="items-title">Curses</div>
        <div class="pause-items">${curseHTML}</div>
        <div class="items-title">Blessings &amp; items</div>
        <div class="pause-items">${blessHTML}</div>
      </div>
    </div>`
  }
  pausePlayers.innerHTML = html
}

function openPause() {
  if (mode !== 'play' || paused) return
  paused = true
  acc = 0
  hideToast()
  hideTooltip()
  hide(mapPrompt)
  buildPauseDom()
  hide(hud)
  syncShopGuideUi()
  pauseFocus = 0
  show(pauseEl)
  syncPauseFocus()
}

function closePause() {
  if (!paused) return
  paused = false
  for (const b of pauseButtons()) b.classList.remove('pad-focus')
  hide(pauseEl)
  hideTooltip()
  show(hud)
  syncShopGuideUi()
  updateMapPrompt()
  lastT = performance.now()
  acc = 0
}

// ---------------------------------------------------------------------------
// End-of-contract report
// ---------------------------------------------------------------------------

function leaders(players, key) {
  let max = 0
  for (const p of players) if (p[key] > max) max = p[key]
  if (max <= 0) return { max, slots: [] }
  return { max, slots: players.filter((p) => p[key] === max).map((p) => p.slot) }
}
function killerActorName(slot) {
  return slot >= 0 && slot < 4 ? (heroFor(slot)?.name || '') : ''
}

// ---------------------------------------------------------------------------
// Wipe report: each fallen hero gets one compact card naming what killed them,
// with the real enemy/hero sheet animated (or the map's real hazard art).
// ---------------------------------------------------------------------------

const KILLER_STAGE = { w: 152, h: 124 }
let endAnims = []
let endAnimStart = 0

/** Fit a native sprite frame into the stage; small pixel sprites stay integer-scaled. */
function fitKillerScale(frameW, frameH) {
  const fit = Math.min(KILLER_STAGE.w / frameW, KILLER_STAGE.h / frameH)
  return frameW <= 20 && frameH <= 24 ? Math.max(1, Math.floor(fit)) : fit
}

function killerSpriteHtml(spec) {
  const scale = fitKillerScale(spec.frameW, spec.frameH)
  return `<span class="killer-sprite" aria-hidden="true" style="width:${spec.frameW}px;height:${spec.frameH}px;background-image:url('${spec.img}');--killer-scale:${scale.toFixed(3)}" data-fw="${spec.frameW}" data-fh="${spec.frameH}" data-frames="${spec.frames}" data-fps="${spec.fps}" data-row="${spec.row}" data-start="${spec.start}"></span>`
}

function killerHazardHtml(crop) {
  const scale = Math.min(KILLER_STAGE.w / crop.w, KILLER_STAGE.h / crop.h)
  const w = (crop.w * scale).toFixed(2)
  const h = (crop.h * scale).toFixed(2)
  const sw = (crop.stageW * scale).toFixed(2)
  const sh = (crop.stageH * scale).toFixed(2)
  const px = (-crop.x * scale).toFixed(2)
  const py = (-crop.y * scale).toFixed(2)
  return `<span class="killer-hazard-crop" aria-hidden="true" style="width:${w}px;height:${h}px;background-image:url('${crop.img}');background-size:${sw}px ${sh}px;background-position:${px}px ${py}px"></span>`
}

function killerVisual(p, k, stats) {
  if (k.type === 'enemy' && k.sprite) {
    return { kind: 'enemy', html: killerSpriteHtml(k.sprite), badge: k.badge }
  }
  if (k.type === 'hero') {
    const who = heroFor(k.actorSlot >= 0 && k.actorSlot < 4 ? k.actorSlot : p.slot)
    const spec = heroIdleSprite(who)
    if (spec) return { kind: 'hero', html: killerSpriteHtml(spec), badge: k.badge }
  }
  if (k.type === 'hazard') {
    const crop = hazardCrop(roomFor(p.downFloor || stats.floor))
    if (crop) return { kind: 'hazard', html: killerHazardHtml(crop), badge: null }
  }
  const downed = heroDownedSprite(heroFor(p.slot))
  return { kind: 'downed', html: downed ? killerSpriteHtml(downed) : '', badge: null }
}

function wipeCardHtml(p, stats) {
  const def = heroFor(p.slot)
  const finalP = snap.players[p.slot]
  const alive = finalP && finalP.hp > 0
  const k = killerDescriptor(p.deathCause, p.deathActor, p.slot, { enemyMeta, heroName: killerActorName })
  const idle = heroIdleSprite(def)
  const visual = alive
    ? { kind: 'survived', html: idle ? killerSpriteHtml(idle) : '', badge: null }
    : killerVisual(p, k, stats)
  const mapNo = routePos(p.downFloor || stats.floor) + 1
  const mapLine = alive ? `Map ${routePos(stats.floor) + 1}/${routeCount()}` : `Fell on map ${mapNo}/${routeCount()}`
  const count = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`
  const meta = `${mapLine} · ${count(p.kills, 'kill')} · ${Math.round(p.damageDealt)} damage`
  const verb = alive ? 'Still standing' : k.verb
  const name = alive ? (p.downs > 0 ? `Went down ${p.downs}×` : 'Never went down') : k.killerName
  const label = alive ? `${def.name}: still standing.` : `${def.name}: ${k.sentence}`
  return `<div class="killer-card${alive ? ' survived' : ''}" style="--pc:${def.color}" data-slot="${p.slot}" data-cause="${p.deathCause}" data-actor="${p.deathActor}" aria-label="${esc(label)}">
    <div class="killer-hero">
      <img class="killer-face" src="${def.face}" alt="">
      <div class="killer-who"><span class="killer-name-tag">${esc(def.name)}</span><span class="killer-fell">${alive ? 'SURVIVED' : 'FELL'}</span></div>
    </div>
    <div class="killer-viz ${visual.kind}">
      ${visual.html}
      ${visual.badge ? `<img class="killer-badge" src="${visual.badge}" alt="">` : ''}
    </div>
    <div class="killer-cause"><span class="killer-verb">${esc(verb)}</span><b class="killer-name">${esc(name)}</b></div>
    <div class="killer-meta">${esc(meta)}</div>
  </div>`
}

// Win-report card: the same animated visual language as the wipe report, but a
// living hero's status is the story. Heroes who never went down show their own
// idle loop; heroes who went down and got back up show the actual killer that
// last put them down; heroes still down at the close show their killer too.
function winCardHtml(p, stats, badges = []) {
  const def = heroFor(p.slot)
  const finalP = snap.players[p.slot]
  const alive = finalP && finalP.hp > 0
  const downs = Number(p.downs) || 0
  const haveKiller = p.deathCause > 0
  const k = killerDescriptor(p.deathCause, p.deathActor, p.slot, { enemyMeta, heroName: killerActorName })
  const idle = heroIdleSprite(def)
  const downed = heroDownedSprite(def)
  const badFallback = { kind: 'downed', html: downed ? killerSpriteHtml(downed) : '', badge: null }
  let visual, verb, name, outcome, state, meta, label
  if (!alive) {
    visual = haveKiller ? killerVisual(p, k, stats) : badFallback
    verb = haveKiller ? k.verb : 'Fell'
    name = haveKiller ? k.killerName : 'in the line of duty'
    outcome = 'FELL'
    state = 'fell'
    meta = `Fell on map ${routePos(p.downFloor || stats.floor) + 1}/${routeCount()}`
    label = `${def.name}: ${haveKiller ? k.sentence : 'fell in the line of duty.'}`
  } else if (downs > 0) {
    visual = haveKiller ? killerVisual(p, k, stats) : badFallback
    verb = haveKiller ? k.verb : 'Went down'
    name = haveKiller ? k.killerName : `${downs}×`
    outcome = 'SURVIVED'
    state = 'revived'
    meta = `Went down ${downs}× and got back up`
    label = `${def.name}: survived after being downed — ${haveKiller ? k.sentence : 'got back up.'}`
  } else {
    visual = { kind: 'survived', html: idle ? killerSpriteHtml(idle) : '', badge: null }
    verb = 'Still standing'
    name = 'Never went down'
    outcome = 'SURVIVED'
    state = 'never-down'
    meta = ''
    label = `${def.name}: still standing, never went down.`
  }
  const awards = badges.length
    ? `<div class="killer-awards">${badges.map((b) => `<span class="end-badge">${esc(b)}</span>`).join('')}</div>`
    : ''
  return `<div class="killer-card win-card ${state}" style="--pc:${def.color}" data-slot="${p.slot}" data-state="${state}" data-outcome="${alive ? 'survived' : 'fell'}" data-downs="${downs}" data-cause="${p.deathCause}" data-actor="${p.deathActor}" aria-label="${esc(label)}">
    <div class="killer-hero">
      <img class="killer-face" src="${def.face}" alt="">
      <div class="killer-who"><span class="killer-name-tag">${esc(def.name)}</span><span class="killer-fell ${alive ? 'survived' : 'dead'}">${outcome}</span></div>
    </div>
    <div class="killer-viz ${visual.kind}">
      ${visual.html}
      ${visual.badge ? `<img class="killer-badge" src="${visual.badge}" alt="">` : ''}
    </div>
    <div class="killer-cause"><span class="killer-verb">${esc(verb)}</span><b class="killer-name">${esc(name)}</b></div>
    <div class="killer-foot">
      ${meta ? `<div class="killer-meta">${esc(meta)}</div>` : ''}
      ${awards}
    </div>
  </div>`
}

function setupEndAnims() {
  endAnims = [...endKillers.querySelectorAll('.killer-sprite')].map((el, i) => ({
    el,
    fw: Number(el.dataset.fw),
    fh: Number(el.dataset.fh),
    frames: Math.max(1, Number(el.dataset.frames) || 1),
    fps: Number(el.dataset.fps) || 1,
    row: Number(el.dataset.row) || 0,
    start: Number(el.dataset.start) || 0,
    phase: i * 0.37,
    last: null,
  }))
  endAnimStart = performance.now()
  updateEndAnims(endAnimStart)
}

function updateEndAnims(now) {
  if (!endAnims.length) return
  const t = Math.max(0, (now - endAnimStart) / 1000)
  for (const a of endAnims) {
    const idx = Math.floor(t * a.fps + a.phase) % a.frames
    const col = a.start + idx
    if (col === a.last) continue
    a.last = col
    a.el.style.backgroundPosition = `${-col * a.fw}px ${-a.row * a.fh}px`
  }
}

// ---------------------------------------------------------------------------
// Controller-first navigation for the end and pause screens, plus the lobby's
// Controller test overlay. A Bluetooth pad must be able to finish a run and
// start the next one without a mouse or keyboard.
// ---------------------------------------------------------------------------

function endButtons() {
  return [againBtn, boardBtn, lobbyBtn].filter((b) => b && !b.classList.contains('hidden'))
}

function syncEndFocus() {
  for (const b of [againBtn, boardBtn, lobbyBtn]) b?.classList.remove('pad-focus')
  const btns = endButtons()
  if (!btns.length) return
  endFocus = ((endFocus % btns.length) + btns.length) % btns.length
  btns[endFocus].classList.add('pad-focus')
}

function handleEndNav() {
  const nav = input.menuNav()
  if (nav.back) { backToLobby(); return }
  if (nav.dir) { endFocus += nav.dir; syncEndFocus(); sfx('uiMove', 0.18); return }
  if (nav.confirm) {
    const btn = endButtons()[endFocus]
    if (btn) { sfx('uiConfirm', 0.28); btn.click() }
  }
}

function pauseButtons() {
  return [pauseResume, pauseAbandon].filter(Boolean)
}

function syncPauseFocus() {
  const btns = pauseButtons()
  for (const b of btns) b.classList.remove('pad-focus')
  if (!btns.length) return
  pauseFocus = ((pauseFocus % btns.length) + btns.length) % btns.length
  btns[pauseFocus].classList.add('pad-focus')
}

function handlePauseNav() {
  const nav = input.menuNav()
  if (nav.back) { sfx('uiBack', 0.22); closePause(); return }
  if (nav.dir) { pauseFocus += nav.dir; syncPauseFocus(); sfx('uiMove', 0.18); return }
  if (nav.confirm) {
    const btn = pauseButtons()[pauseFocus]
    if (btn) { sfx('uiConfirm', 0.26); btn.click() }
  }
}

function padActionMark(label, on, extra = '') {
  return `<span class="${on ? 'on' : ''}">${label}${extra}</span>`
}

function updatePadTest() {
  if (!input) return
  const d = input.padDiagnostics()
  let summary = ''
  if (!d.supported) {
    summary = 'This browser does not expose the Gamepad API (navigator.getGamepads). Use a Chromium-based browser such as sideloaded Chrome/Chromium on Android TV, or stream the PC browser.'
  } else if (!d.pads.length) {
    summary = 'Gamepad API is available. Press any button on a Bluetooth controller to wake it — pads appear only after their first button press.'
  } else {
    summary = `Gamepad API is available — ${d.pads.length} controller${d.pads.length === 1 ? '' : 's'} detected. Move the sticks and press buttons to check the readings below.`
  }
  const body = d.pads.map((p) => {
    const a = p.actions
    const dpad = `${a.dpadLeft ? '◀' : ''}${a.dpadRight ? '▶' : ''}` || '—'
    return `<div class="pad-card">
      <div class="pad-card-head"><span class="pad-card-id">#${p.index} ${esc(p.id)}</span><span class="pad-card-meta">${p.slot >= 0 ? `P${p.slot + 1}` : 'not joined'} · mapping: ${esc(p.mapping)}</span></div>
      <div class="pad-card-meta">Pressed buttons: <b>${p.pressed.length ? p.pressed.join(', ') : '—'}</b> · Axes: <b>${p.axes.length ? p.axes.join(', ') : '—'}</b></div>
      <div class="pad-grid">
        <span>Move (LS) <b>${a.moveX}, ${a.moveY}</b></span>
        <span>Aim (RS) <b>${a.aimX}, ${a.aimY}</b></span>
        ${padActionMark('Fire (RT/A)', a.fire)}
        ${padActionMark('Ability (X/RB)', a.ability)}
        ${padActionMark('Action (Y/B)', a.action)}
        ${padActionMark('Guide (Back)', a.guide)}
        ${padActionMark('Pause (Start)', a.pause)}
        ${padActionMark('D-pad L/R', a.dpadLeft || a.dpadRight, ` <b>${dpad}</b>`)}
      </div>
    </div>`
  }).join('')
  if (summary !== padTestLastSummary) {
    padTestSummary.textContent = summary
    padTestLastSummary = summary
  }
  const html = body || '<div class="pad-empty">No controllers visible yet. Press a button on each pad.</div>'
  if (html !== padTestLastBody) {
    padTestBody.innerHTML = html
    padTestLastBody = html
  }
}

function openPadTest() {
  if (mode !== 'lobby') return
  padTestOpen = true
  padTestLastSummary = ''
  padTestLastBody = ''
  padTestLastUpdate = 0
  hideToast(); hideTooltip()
  startMenuEls.forEach((el) => el.classList.remove('pad-focus'))
  syncLobbyFocus()
  updatePadTest()
  show(padTest)
  sfx('uiConfirm', 0.26)
  if (document.activeElement && document.activeElement.blur) document.activeElement.blur()
}

function closePadTest() {
  if (!padTestOpen) return
  padTestOpen = false
  hide(padTest)
  syncStartFocus()
  syncLobbyFocus()
  sfx('uiBack', 0.24)
}

function buildAwards(activePlayers) {
  const bySlot = {}
  for (const p of activePlayers) bySlot[p.slot] = []
  const top = {
    kills: leaders(activePlayers, 'kills'),
    cursePicks: leaders(activePlayers, 'cursePicks'),
    weaponsBought: leaders(activePlayers, 'weaponsBought'),
    downs: leaders(activePlayers, 'downs'),
    damageDealt: leaders(activePlayers, 'damageDealt'),
    abilitiesUsed: leaders(activePlayers, 'abilitiesUsed'),
    timePlayed: leaders(activePlayers, 'timePlayed'),
  }
  for (const slot of top.kills.slots) bySlot[slot].push('Top Fetch')
  for (const slot of top.cursePicks.slots) bySlot[slot].push('Curse Magnet')
  for (const slot of top.weaponsBought.slots) bySlot[slot].push('Cart Fiend')
  for (const slot of top.downs.slots) bySlot[slot].push('Frequent Napper')
  for (const slot of top.damageDealt.slots) bySlot[slot].push('Biggest Bite')
  for (const slot of top.abilitiesUsed.slots) bySlot[slot].push('Show-off')
  for (const slot of top.timePlayed.slots) bySlot[slot].push('Last One Standing')
  for (const p of activePlayers) {
    if (p.kills === 0) bySlot[p.slot].push('Chief Morale Officer')
    if (p.cursePicks === 0) bySlot[p.slot].push('Clean Paws')
    if (p.weaponsBought === 0) bySlot[p.slot].push('Frugal Paws')
    if (p.downs === 0) bySlot[p.slot].push('Never Napped')
  }
  for (const slot of Object.keys(bySlot)) bySlot[slot] = [...new Set(bySlot[slot])].slice(0, 3)
  return { bySlot }
}

function finishRun(win) {
  mode = 'end'
  paused = false
  hideBossBanner()
  resetShopGuide()
  stopMusic()
  hide(hud); hide(pauseEl); hide(toast); hideTooltip(); hide(mapPrompt)
  const stats = engine.runStats()
  snap = engine.snapshot()
  run.stats = stats
  run.endSnap = snap
  const contract = activeContract()
  const cname = contract?.name || 'Contract'
  const activePlayers = stats.players.map((p, slot) => ({ ...p, slot })).filter((p) => p.active)
  const survivors = activePlayers.filter((p) => snap.players[p.slot]?.hp > 0).length
  const downs = activePlayers.reduce((n, p) => n + (Number(p.downs) || 0), 0)
  // Every real run lands in the saved guild profile exactly once: wipes count
  // toward the record and can earn badges, wins also pay the reward, clear the
  // route and may unlock new pins. Demo runs never touch the profile.
  let paid = 0
  if (!run.demo && !run.recorded) {
    run.recorded = true
    const result = recordRun(profile, {
      scenario: contract,
      win,
      demo: false,
      cleared: stats.cleared,
      kills: stats.kills,
      time: stats.time,
      coinsEarned: stats.coinsEarned,
      cursesPicked: run.picks.length + (run.floorCurses || 0),
      curseSeen: run.curseSeen || 0,
      weaponsBought: run.buys.length,
      downs,
      activePlayers: activePlayers.length,
      survivors,
    })
    if (!result.skipped) {
      saveProfile(profile)
      paid = result.paid
      run.rewardPaid = paid
      run.newAchievements = result.newAchievements
      run.newScenarios = result.newScenarios
    }
  } else if (run.demo) {
    run.recorded = true
  }
  const purseNow = profile?.purse || 0
  const startBonus = run.startBonus || 0
  const bonusNote = startBonus > 0 ? ` ${startBonus} starting coins came from the purse.` : ''
  if (win) sfx('win', 0.65)
  else sfx('wipe', 0.70)
  show(endEl)
  endPanel.classList.toggle('wipe', !win)
  endPanel.classList.toggle('win', win)
  endKicker.textContent = win ? 'CONTRACT REPORT' : 'WIPE REPORT'
  endTitle.textContent = win ? 'CONTRACT CLOSED' : 'THE GUILD WIPED'
  endTitle.className = win ? 'win' : 'lose'
  endSub.textContent = win
    ? (run.demo
        ? `${cname} closed in demo mode — no guild purse payout. The Fence got a cut; every cat and dog came home with a story.`
        : `${cname} closed. +${paid} coins paid into the guild purse (now ${purseNow}).${bonusNote} The Fence got a cut; every cat and dog came home with a story.`)
    : `${cname} failed on map ${routePos(stats.floor) + 1}/${routeCount()} — ${floorName(stats.floor)}. No reward — the Fence kept the deposit.`
  if (endUnlocks) {
    const unlocks = run.demo ? '' : endUnlocksHtml(run.newAchievements, run.newScenarios)
    endUnlocks.innerHTML = unlocks
    endUnlocks.classList.toggle('hidden', !unlocks)
  }
  endAnims = []
  if (win) {
    endStats.innerHTML = `
      <div><b>${stats.cleared}/${routeCount()}</b><span>maps cleared</span></div>
      <div><b>${stats.kills}</b><span>enemies defeated</span></div>
      <div><b>${formatTime(stats.time)}</b><span>run time</span></div>
      <div><b>${stats.coinsEarned}</b><span>coins earned</span></div>
      <div><b>${run.picks.length}</b><span>curses traded</span></div>
      <div><b>${run.demo ? '—' : `+${paid}`}</b><span>guild purse</span></div>`

    const awards = buildAwards(activePlayers)
    endKillers.className = `end-killers win count-${activePlayers.length}`
    endKillers.innerHTML = activePlayers.map((p) => winCardHtml(p, stats, awards.bySlot[p.slot] || [])).join('')

    const picks = []
    for (const pick of run.picks) {
      const def = heroFor(pick.slot)
      const b = BLESSINGS[pick.id]
      if (!b) continue
      picks.push(`<div class="pick" style="--pc:${def.color}"><img class="pick-face" src="${def.face}" alt=""><span class="pick-who">${esc(def.name)}</span><span class="pick-arrow">→</span><img class="pick-icon" src="${b.icon}" alt=""><span class="pick-name">${esc(b.name)}</span></div>`)
    }
    for (const buy of run.buys) {
      const def = heroFor(buy.slot)
      const w = WEAPONS[buy.id]
      if (!w) continue
      picks.push(`<div class="pick" style="--pc:${def.color}"><img class="pick-face" src="${def.face}" alt=""><span class="pick-who">${esc(def.name)}</span><span class="pick-arrow">bought</span><img class="pick-icon" src="${w.icon}" alt=""><span class="pick-name">${esc(w.name)}</span></div>`)
    }
    endPicks.innerHTML = picks.length ? picks.join('') : '<span class="muted">No blessings traded or weapons bought this contract.</span>'

    show(endKillers); show(endPicks)
  } else {
    // Wipe report: keep it to four run totals and one killer card per fallen
    // hero. No awards, picks ledger, per-player KPI grid or bottom trivia — the
    // cause and the animated enemy that did it are the story.
    endStats.innerHTML = `
      <div><b>${stats.cleared}/${routeCount()}</b><span>maps cleared</span></div>
      <div><b>${stats.kills}</b><span>enemies defeated</span></div>
      <div><b>${formatTime(stats.time)}</b><span>run time</span></div>
      <div><b>${stats.coinsEarned}</b><span>coins earned</span></div>`
    endKillers.className = `end-killers count-${activePlayers.length}`
    endKillers.innerHTML = activePlayers.map((p) => wipeCardHtml(p, stats)).join('')
    endPicks.innerHTML = ''
    show(endKillers); hide(endPicks)
  }
  setupEndAnims()

  againBtn.textContent = run.demo ? 'Run demo again' : 'Run it again'
  if (boardBtn) {
    boardBtn.classList.toggle('hidden', !!run.demo)
    boardBtn.textContent = 'Pick another contract'
  }
  endFocus = 0
  syncEndFocus()
  if (document.activeElement && document.activeElement.blur) document.activeElement.blur()
  drawScene(performance.now() / 1000)
}

// ---------------------------------------------------------------------------
// Input loop
// ---------------------------------------------------------------------------

function loop(now) {
  requestAnimationFrame(loop)
  if (!lastT) lastT = now
  const dt = Math.min((now - lastT) / 1000, 0.05)
  lastT = now
  input.poll()
  syncShopGuideUi()
  renderer.update(paused || guideOpen ? 0 : dt)

  if (mode === 'lobby') {
    if (padTestOpen) {
      if (!padTestLastUpdate || now - padTestLastUpdate > 80) {
        updatePadTest()
        padTestLastUpdate = now
      }
      if (input.dismissPressed() || input.keyPressed.has('KeyT')) closePadTest()
      return
    }
    if (input.keyPressed.has('KeyT')) {
      openPadTest()
      return
    }
    if (now < navLockUntil) return
    if (aboutOpen) {
      if (input.dismissPressed()) {
        closeAbout()
        return
      }
      const nav = input.menuNav()
      if (nav.confirm) closeAbout()
      return
    }
    if (ledgerOpen) {
      if (input.keyPressed.has('KeyL') || input.ledgerPressed() || input.dismissPressed()) closeLedger()
      return
    }
    if (startScreen) {
      const joined = input.joinNewPads()
      if (joined.length) {
        for (const slot of joined) assignHeroForJoin(slot)
        renderLobby()
        sfx('uiConfirm', 0.3)
      }
      if (input.keyPressed.has('KeyL') || input.ledgerPressed()) {
        openLedger()
        return
      }
      const nav = input.menuNav(true)
      if (nav.dir) focusStartItem(startFocus + nav.dir)
      if (nav.confirm || input.confirmPressed()) activateStartItem(startFocus)
      return
    }
    if (input.keyPressed.has('KeyL') || input.ledgerPressed()) {
      openLedger()
      return
    }
    const hadJoined = input.joinedCount() > 0
    const joined = input.joinNewPads()
    if (joined.length) {
      for (const slot of joined) assignHeroForJoin(slot)
      renderLobby()
      syncLobbyFocus()
      sfx('uiConfirm', 0.3)
    }
    for (const sw of input.heroSwitchEdges()) switchHero(sw.slot, sw.dir)
    const enter = input.keyPressed.has('Enter') || input.keyPressed.has('NumpadEnter')
    // Esc/B backs out to the start page once a hero is joined (or from the
    // keyboard). Pad B on an unassigned pad is treated as its join press.
    if (input.keyPressed.has('Escape') || input.keyPressed.has('Backspace') ||
        (hadJoined && input.backPressed())) {
      openStartPage()
      return
    }
    // Pad A/Start/face advances only when no pad just joined on this press, so
    // the press that joins a new pad still leaves time to pick that hero.
    if (enter || (hadJoined && joined.length === 0 && input.confirmPressed())) lobbyPrimaryAction()
    return
  }

  if (mode === 'board') {
    if (ledgerOpen) {
      if (input.keyPressed.has('KeyL') || input.ledgerPressed() || input.dismissPressed()) closeLedger()
      return
    }
    if (input.keyPressed.has('KeyL') || input.ledgerPressed()) {
      openLedger()
      return
    }
    const nav = input.menuNav()
    if (nav.dir) selectScenario(mapIndex + nav.dir)
    if (nav.back) closeGuildMap()
    else if (nav.confirm) confirmMapSelection()
    return
  }

  if (mode === 'play') {
    if (guideOpen) {
      if (input.guidePressed() || input.pausePressed()) closeShopGuide()
      drawScene(now / 1000)
      return
    }
    if (mapKind === 'shop' && !paused && input.guidePressed()) {
      openShopGuide()
      drawScene(now / 1000)
      return
    }
    if (!paused && input.pausePressed()) { openPause(); drawScene(now / 1000); return }
    if (paused) {
      if (input.pausePressed()) {
        closePause()
        drawScene(now / 1000)
        return
      }
      handlePauseNav()
      drawScene(now / 1000)
      return
    }
    // Demo bots choose an exit once the room is clear; humans choose for themselves.
    if (run && run.demo && mapKind === 'combat' && snap.roomCleared && !snap.exitDoor) {
      if (!run.demoDoor) {
        // Skirmish rooms offer side index 0 or guardian index 1; the optional
        // side room leads on via index 1; guardian rooms offer camp index 0 or
        // onward index 1. Demo bots always skip the side branch.
        run.demoDoor = {
          index: run.phase === 'skirmish' ? 1 : run.phase === SIDE_STAGE ? 1 : (run.demoVisitShop ? 0 : 1),
        }
      }
      run.demoGoal = demoDoorGoals(snap, run.demoDoor.index)
    }
    if (mapKind === 'shop') {
      if (run && run.demo) updateDemoShop()
      if (!(run && run.demo && autoDemoInteract)) processShopInteractions()
    }
    acc += dt
    while (acc >= STEP && mode === 'play') {
      const incoming = run && run.demo
        ? botInputs(snap, snap.time, currentRoom, run.demoGoal)
        : input.readGameplay(snap)
      snap = engine.tick(incoming, STEP)
      observeSnapshot(snap, now)
      acc -= STEP
      if (snap.phase === PHASE.END) { finishRun(false); break }
      if (snap.exitDoor) { exitThroughDoor(now); break }
    }
    if (mode === 'play') {
      drawScene(now / 1000)
      updateHud(snap)
      updateMapPrompt()
    }
    return
  }

  if (mode === 'end') {
    updateEndAnims(now)
    drawScene(now / 1000)
    handleEndNav()
  }
}

function showBootError(message) {
  if (window.__pawboneBootError) { window.__pawboneBootError(message); return }
  const box = document.querySelector('#loading .loading-box')
  if (box) box.textContent = message || 'Could not start the contract.'
}

async function main() {
  const params = new URLSearchParams(location.search)
  autoDemo = params.has('demo')
  const seedParam = params.get('seed')
  if (seedParam != null && /^\d+$/.test(seedParam)) demoSeed = (Number(seedParam) >>> 0) || 1
  autoDemoInteract = !params.has('noauto')
  fitStage()
  addEventListener('resize', fitStage)
  addEventListener('orientationchange', () => { fitStage(); setTimeout(fitStage, 120); setTimeout(fitStage, 400) })
  addEventListener('pageshow', fitStage)
  document.addEventListener('visibilitychange', () => { if (!document.hidden) fitStage() })
  if (window.visualViewport) {
    window.visualViewport.addEventListener('resize', fitStage)
    window.visualViewport.addEventListener('scroll', fitStage)
  }
  const onFullscreenChange = () => {
    syncFullscreenButton()
    restoreStartFocus()
    fitStage()
    setTimeout(fitStage, 80)
    setTimeout(fitStage, 350)
  }
  document.addEventListener('fullscreenchange', onFullscreenChange)
  document.addEventListener('webkitfullscreenchange', onFullscreenChange)
  for (const delay of [0, 150, 500, 1500]) setTimeout(fitStage, delay)
  // F toggles fullscreen. On TV-like browsers, the first navigation/confirm
  // press on the start page also asks for fullscreen while we still have a
  // user gesture (a maximised, centred stage is what a couch player expects).
  addEventListener('keydown', (e) => {
    if (e.repeat || e.ctrlKey || e.metaKey || e.altKey) return
    if (e.code === 'KeyF') { e.preventDefault(); toggleFullscreen(); return }
    if (mode === 'lobby' && startScreen && !aboutOpen && !ledgerOpen && !padTestOpen &&
        ['Enter', 'NumpadEnter', 'Space', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'KeyW', 'KeyA', 'KeyS', 'KeyD'].includes(e.code)) {
      maybeAutoFullscreen()
    }
  }, true)
  renderer = new Renderer(canvas)
  try {
    const [roomsRaw, skirmishRaw, sideRaw, enemyRaw, shopRaw] = await Promise.all([
      fetch('assets/rooms/rooms.json?v=0.19.0').then((r) => { if (!r.ok) throw new Error(`rooms.json (${r.status})`); return r.json() }),
      fetch('assets/rooms/skirmish.json?v=0.19.0').then((r) => { if (!r.ok) throw new Error(`skirmish.json (${r.status})`); return r.json() }),
      fetch('assets/rooms/side.json?v=0.19.0').then((r) => { if (!r.ok) throw new Error(`side.json (${r.status})`); return r.json() }),
      fetch('assets/enemies/enemies.json?v=0.19.0').then((r) => { if (!r.ok) throw new Error(`enemies.json (${r.status})`); return r.json() }),
      fetch('assets/rooms/fence.json?v=0.19.0').then((r) => { if (!r.ok) throw new Error(`fence.json (${r.status})`); return r.json() }),
    ])
    rooms = normalizeRooms(roomsRaw)
    skirmishRooms = normalizeRooms(skirmishRaw)
    sideRooms = normalizeRooms(sideRaw)
    shopRoom = normalizeRoom(shopRaw, 0)
    shopRoom.kind = 'shop'
    enemyMeta = enemyRaw
    renderer.rooms = rooms
    renderer.enemyMeta = enemyMeta
    const images = [
      ...STATIC_IMAGES,
      ...rooms.map((r) => r.bg).filter(Boolean),
      ...skirmishRooms.map((r) => r.bg).filter(Boolean),
      ...sideRooms.map((r) => r.bg).filter(Boolean),
      shopRoom.bg,
      ...Object.values(enemyMeta).flatMap((e) => [e.img, ...(e.forms || []).map((f) => f?.img)]),
    ].filter(Boolean)
    await Promise.all([
      renderer.load(images),
      loadEngine('wasm/spike.wasm?v=0.19.0').then((e) => { engine = e }),
      document.fonts.load('16px NormalFont').catch(() => {}),
    ])
  } catch (err) {
    console.error(err)
    showBootError(err.message || String(err))
    return
  }
  try {
    input = new InputManager(canvas)
    bindTooltips()
    // Start page menu: mouse/keyboard/pad focus + activation.
    startMenuEls.forEach((el, i) => {
      bindPress(el, () => {
        if (mode !== 'lobby' || !startScreen || aboutOpen || ledgerOpen) return
        startFocus = i
        activateStartItem(i)
      })
      el.addEventListener('mouseenter', () => {
        if (mode !== 'lobby' || !startScreen || aboutOpen || ledgerOpen) return
        if (startFocus !== i) focusStartItem(i)
      })
      el.addEventListener('focus', () => {
        if (mode !== 'lobby' || !startScreen || aboutOpen || ledgerOpen) return
        if (startFocus !== i) focusStartItem(i)
      })
    })
    bindPress(aboutClose, closeAbout)
    aboutEl?.addEventListener('click', (e) => { if (e.target === aboutEl) closeAbout() })
    bindPress(lobbyBack, openStartPage)
    bindPress(joinKbmBtn, joinKeyboard)
    bindPress(startBtn, lobbyPrimaryAction)
    bindPress(demoBtn, () => startGame({ demoMode: true }))
    bindPress(padTestBtn, openPadTest)
    bindPress(padTestClose, closePadTest)
    bindPress(fullscreenBtn, toggleFullscreen)
    padTest?.addEventListener('click', (e) => { if (e.target === padTest) closePadTest() })
    // Any pointer/key input is a browser user gesture: unblock pending audio.
    addEventListener('pointerdown', unlockAudio, true)
    addEventListener('keydown', unlockAudio, true)
    lobbySlots.addEventListener('click', (e) => {
      if (mode !== 'lobby') return
      const btn = e.target.closest?.('.hero-arrow')
      if (!btn) return
      switchHero(Number(btn.dataset.heroSlot), Number(btn.dataset.heroDir))
    })
    bindPress(contractBack, closeGuildMap)
    contractBoard.addEventListener('click', (e) => {
      if (e.target === contractBoard && !ledgerOpen) closeGuildMap()
    })
    mapNodes?.addEventListener('click', (e) => {
      if (mode !== 'board') return
      const node = e.target.closest?.('.scenario-node')
      if (!node) return
      const i = Number(node.dataset.index)
      if (Number.isInteger(i)) selectScenario(i)
    })
    mapNodes?.addEventListener('focusin', (e) => {
      if (mode !== 'board') return
      const node = e.target.closest?.('.scenario-node')
      if (!node) return
      const i = Number(node.dataset.index)
      if (Number.isInteger(i) && i !== mapIndex) selectScenario(i)
    })
    scenarioDetail?.addEventListener('click', (e) => {
      if (mode !== 'board') return
      const btn = e.target.closest?.('#take-contract-btn')
      if (btn && !btn.disabled) takeScenario(btn.dataset.take)
    })
    bindPress(mapLedgerBtn, openLedger)
    bindPress(ledgerClose, closeLedger)
    ledger?.addEventListener('click', (e) => { if (e.target === ledger) closeLedger() })
    bindPress(shopGuideBtn, openShopGuide)
    bindPress(pauseBtn, () => {
      if (mode === 'play' && !paused && !guideOpen) openPause()
    })
    bindPress(shopGuideClose, closeShopGuide)
    shopGuide.addEventListener('click', (e) => { if (e.target === shopGuide) closeShopGuide() })
    bindPress(againBtn, () => startGame({ demoMode: run ? run.demo : false, contractId: run?.contract?.id }))
    bindPress(boardBtn, openGuildMap)
    bindPress(lobbyBtn, backToLobby)
    bindPress(pauseResume, closePause)
    bindPress(pauseAbandon, () => {
      paused = false
      hide(pauseEl)
      backToLobby()
    })
    installPointerClickFallback()
    syncFullscreenButton()
    profile = loadProfile()
    renderer.heroes = PLAYER_SLOTS
    startScreen = true
    hide(lobby)
    renderStartMenu()
    renderLobby()
    hide(loading)
    fitStage()
    if (autoDemo) {
      const contractParam = params.get('contract')
      startGame({ demoMode: true, contractId: contractParam && contractById(contractParam) ? contractParam : null })
    } else {
      playMusic('title')
    }
    requestAnimationFrame(loop)
  } catch (err) {
    console.error(err)
    showBootError(err.message || String(err))
  }
}

main()
