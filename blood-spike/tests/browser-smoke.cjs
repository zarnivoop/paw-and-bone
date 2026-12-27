// Browser smoke tests for Paw & Bone v0.19.0 (start page New Game/Unlocks/About, concise hero select, pixel-art guild map + pins/unlocks, persistent profile, badges, Unlocks overlay, icon door signs, Space/Y action key, deliberate pickups, combined prompt card, weapon variety, end report).
// Run: node tests/browser-smoke.cjs   (server expected at http://127.0.0.1:8765/)
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core')
const path = require('path')
const fs = require('fs')

const BASE = process.env.SPIKE_URL || 'http://127.0.0.1:8765/'
const OUT = path.resolve(__dirname, '..', 'docs', 'screenshots')
const CHROME = process.env.CHROME_PATH || ''

async function launch() {
  return chromium.launch({
    executablePath: CHROME || undefined,
    headless: true,
    args: ['--no-sandbox', '--disable-dev-shm-usage', '--autoplay-policy=no-user-gesture-required'],
  })
}

function watch(page, logs) {
  page.on('console', (m) => {
    if (m.type() === 'error') logs.push(`[console.error] ${m.text()}`)
  })
  page.on('pageerror', (e) => logs.push(`[pageerror] ${e.stack || e.message}`))
  page.on('requestfailed', (r) => {
    const f = r.failure()
    if (f && f.errorText !== 'net::ERR_ABORTED') logs.push(`[requestfailed] ${r.url()} ${f.errorText}`)
  })
}

async function patchEmptyRosters(page) {
  await page.route('**/js/data.js*', async (route) => {
    const resp = await route.fetch()
    let body = await resp.text()
    body = body.replace(/export const FLOOR_ROSTERS = \{[\s\S]*?\n\}/, 'export const FLOOR_ROSTERS = { 1: [], 2: [], 3: [], 4: [] }')
    body = body.replace(/export const FLOOR_SKIRMISH_ROSTERS = \{[\s\S]*?\n\}/, 'export const FLOOR_SKIRMISH_ROSTERS = { 1: [], 2: [], 3: [], 4: [] }')
    body = body.replace(/export const FLOOR_SIDE_ROSTERS = \{[\s\S]*?\n\}/, 'export const FLOOR_SIDE_ROSTERS = { 1: [], 2: [], 3: [], 4: [] }')
    await route.fulfill({ response: resp, body, headers: { ...resp.headers(), 'content-type': 'text/javascript' } })
  })
}

// QA-only hooks appended to main.js in the browser smoke: spawn an enemy,
// teleport a hero, or preview the wipe cards for the remaining death causes.
async function patchWipeQa(page) {
  await page.route('**/js/main.js*', async (route) => {
    const resp = await route.fetch()
    let body = await resp.text()
    body += `\nwindow.__qaWipe = {
      addEnemy(kind, x, y) { engine.addEnemy(kind, x, y); snap = engine.snapshot(); prev = capturePrev(snap); updateHud(snap); updateMapPrompt(); },
      teleport(slot, x, y) { engine.setSpawn(slot, x, y); snap = engine.snapshot(); prev = capturePrev(snap); updateHud(snap); updateMapPrompt(); },
      preview(cards) {
        const st = engine.runStats();
        endKillers.className = 'end-killers count-' + cards.length;
        endKillers.innerHTML = cards.map((c, i) => wipeCardHtml({ ...st.players[i], slot: i, deathCause: c.cause, deathActor: c.actor, downFloor: c.floor || st.floor, kills: c.kills || 0, damageDealt: c.damage || 0 }, st)).join('');
        setupEndAnims();
      },
    };\n`
    await route.fulfill({ response: resp, body, headers: { ...resp.headers(), 'content-type': 'text/javascript' } })
  })
}

// Open the guild map from the lobby, and take a scenario pin. These mirror the
// real mouse path: the pin selects the dossier, then its primary button starts.
async function openGuildMap(page) {
  await page.click('#start-btn')
  await page.waitForSelector('#contract-board:not(.hidden)', { timeout: 5000 })
  await page.waitForTimeout(140)
}

// Start page -> hero select (New Game). Pads are not touched; keyboard/mouse
// tests click Join afterwards, while pad-only tests press a button on the start page.
async function enterHeroSelect(page) {
  await page.waitForSelector('#start:not(.hidden)', { timeout: 15000 })
  await page.click('#menu-new')
  await page.waitForSelector('#lobby:not(.hidden)', { timeout: 5000 })
  await page.waitForTimeout(140)
}

async function takeScenario(page, id, wait = 450) {
  await page.click(`.scenario-node[data-scenario="${id}"]`)
  await page.waitForTimeout(100)
  await page.click('#take-contract-btn')
  await page.waitForSelector('#hud:not(.hidden)', { timeout: 10000 })
  await page.waitForTimeout(wait)
}

async function readEnd(page) {
  return page.evaluate(() => {
    const panel = document.getElementById('end-panel')
    const pr = panel.getBoundingClientRect()
    const cards = [...document.querySelectorAll('.killer-card')].map((c) => {
      const r = c.getBoundingClientRect()
      const sp = c.querySelector('.killer-sprite')
      const hz = c.querySelector('.killer-hazard-crop')
      const vis = (sp || hz)?.getBoundingClientRect() || null
      return {
        slot: c.dataset.slot,
        state: c.dataset.state || '',
        outcome: c.dataset.outcome || '',
        downs: Number(c.dataset.downs || 0),
        cause: Number(c.dataset.cause),
        actor: Number(c.dataset.actor),
        text: c.innerText.replace(/\n+/g, ' | '),
        rect: { top: +r.top.toFixed(1), bottom: +r.bottom.toFixed(1), left: +r.left.toFixed(1), right: +r.right.toFixed(1), w: +r.width.toFixed(1) },
        sprite: sp ? { img: sp.style.backgroundImage, pos: sp.style.backgroundPosition, w: +(vis?.width || 0).toFixed(1), h: +(vis?.height || 0).toFixed(1) } : null,
        hazard: hz ? { img: hz.style.backgroundImage, w: +(vis?.width || 0).toFixed(1), h: +(vis?.height || 0).toFixed(1) } : null,
        badge: c.querySelector('.killer-badge')?.getAttribute('src') || null,
      }
    })
    const actions = document.querySelector('#end .lobby-actions').getBoundingClientRect()
    return {
      title: document.getElementById('end-title').innerText,
      kicker: document.getElementById('end-kicker').innerText,
      sub: document.getElementById('end-sub').innerText,
      wipe: panel.classList.contains('wipe'),
      panel: { top: +pr.top.toFixed(1), bottom: +pr.bottom.toFixed(1), scrollH: panel.scrollHeight, clientH: panel.clientHeight },
      stats: [...document.querySelectorAll('#end-stats > div')].map((d) => d.innerText.replace(/\n+/g, ' ')),
      visible: {
        picks: !document.getElementById('end-picks').classList.contains('hidden'),
        killers: !document.getElementById('end-killers').classList.contains('hidden'),
      },
      counts: {
        picks: document.querySelectorAll('#end-picks .pick').length,
        cards: cards.length,
      },
      picksText: document.getElementById('end-picks')?.innerText.replace(/\n+/g, ' | ') || '',
      legacyDom: !!document.querySelector('#end-players, #end-trivia, .trivia-pill, .end-result-grid, .end-player'),
      cards,
      buttons: [...document.querySelectorAll('#end .lobby-actions button:not(.hidden)')].map((b) => b.innerText),
      endHint: !document.getElementById('end-pad-hint')?.classList.contains('hidden'),
      endHintText: document.getElementById('end-pad-hint')?.innerText || '',
      endFocus: document.querySelector('#end .pad-focus')?.innerText || '',
      actions: { top: +actions.top.toFixed(1), bottom: +actions.bottom.toFixed(1) },
    }
  })
}

function checkWipeLayout(info, label, errors) {
  if (info.title !== 'THE GUILD WIPED') errors.push(`${label}: title is ${info.title}`)
  if (info.kicker !== 'WIPE REPORT') errors.push(`${label}: kicker is ${info.kicker}`)
  if (!info.wipe) errors.push(`${label}: panel is not in wipe mode`)
  if (/demo mode|guild purse payout/.test(info.sub)) errors.push(`${label}: wipe subtitle still talks about the win payout: ${info.sub}`)
  if (info.stats.length !== 4) errors.push(`${label}: expected 4 run stats, saw ${info.stats.length}`)
  if (info.visible.picks || !info.visible.killers) errors.push(`${label}: compact wipe sections are wrong: ${JSON.stringify(info.visible)}`)
  if (info.counts.picks) errors.push(`${label}: win-report picks are still visible in the wipe report: ${JSON.stringify(info.counts)}`)
  if (!(info.panel.top >= 0 && info.panel.bottom <= 720)) errors.push(`${label}: panel does not fit 1280x720: ${JSON.stringify(info.panel)}`)
  if (info.panel.scrollH > info.panel.clientH + 1) errors.push(`${label}: wipe panel needs to scroll: ${info.panel.scrollH} > ${info.panel.clientH}`)
  if (!/Run it again/.test(info.buttons.join(' ')) || !/Pick another contract/.test(info.buttons.join(' ')) || !/Back to lobby/.test(info.buttons.join(' '))) errors.push(`${label}: wipe buttons missing: ${info.buttons.join(' / ')}`)
  if (!info.endHint || !/D-pad/.test(info.endHintText) || !/confirm/.test(info.endHintText)) errors.push(`${label}: end-screen controller hint is missing: ${JSON.stringify({ endHint: info.endHint, text: info.endHintText })}`)
}

function checkWinLayout(info, label, errors, expectedCards) {
  if (info.title !== 'CONTRACT CLOSED') errors.push(`${label}: title is ${info.title}`)
  if (info.kicker !== 'CONTRACT REPORT') errors.push(`${label}: kicker is ${info.kicker}`)
  if (info.wipe) errors.push(`${label}: panel is still in wipe mode`)
  if (info.stats.length !== 6) errors.push(`${label}: expected 6 run totals, saw ${info.stats.length}`)
  if (!info.visible.killers || !info.visible.picks) errors.push(`${label}: win-report sections are wrong: ${JSON.stringify(info.visible)}`)
  if (info.legacyDom) errors.push(`${label}: old per-player KPI grids or bottom trivia are still in the DOM`)
  if (expectedCards != null && info.cards.length !== expectedCards) errors.push(`${label}: expected ${expectedCards} hero cards, saw ${info.cards.length}`)
  if (!(info.panel.top >= 0 && info.panel.bottom <= 720)) errors.push(`${label}: panel does not fit 1280x720: ${JSON.stringify(info.panel)}`)
  if (info.panel.scrollH > info.panel.clientH + 1) errors.push(`${label}: win report needs to scroll: ${info.panel.scrollH} > ${info.panel.clientH}`)
  // Per-player KPIs and trivia lived in the cards/stats, not the picks ledger;
  // keep the empty-picks sentence ("No blessings traded or weapons bought…")
  // out of the legacy-label check.
  const allText = `${info.stats.join(' ')} ${info.cards.map((c) => c.text).join(' ')}`
  if (/HOW FAR THEY GOT|TIME PLAYED|ENEMIES KILLED|CURSES PICKED UP|WEAPONS BOUGHT|DAMAGE DEALT/i.test(allText)) errors.push(`${label}: per-player KPI grid is still on the win report: ${allText.slice(0, 400)}`)
  if (/MOST ENEMIES BONKED|CURSEDEST|BIGGEST SPENDER|MOST DOWNED|FULL HOUSE/i.test(allText)) errors.push(`${label}: bottom trivia KPIs are still on the win report: ${allText.slice(0, 400)}`)
  for (const c of info.cards) {
    if (!c.sprite && !c.hazard) errors.push(`${label}: hero card ${c.slot} has no animated visual: ${c.text}`)
    if (!(c.rect.top >= info.panel.top && c.rect.bottom <= info.panel.bottom)) errors.push(`${label}: hero card ${c.slot} leaves the panel: ${JSON.stringify(c.rect)}`)
    if (!(c.rect.left >= 0 && c.rect.right <= 1280)) errors.push(`${label}: hero card ${c.slot} leaves the stage: ${JSON.stringify(c.rect)}`)
  }
  const tops = new Set(info.cards.map((c) => Math.round(c.rect.top)))
  if (info.cards.length > 1 && tops.size !== 1) errors.push(`${label}: all hero cards should share one row, saw tops ${[...tops]}`)
  for (let i = 1; i < info.cards.length; i++) {
    if (info.cards[i - 1].rect.right > info.cards[i].rect.left) errors.push(`${label}: hero cards ${i - 1} and ${i} overlap`)
  }
}

async function main() {
  fs.mkdirSync(OUT, { recursive: true })
  const browser = await launch()
  const errors = []

  // 1. Start page (New Game / Unlocks / About), concise hero select (P1 as Biscuit), pixel-art seven-pin guild map (unlocks/routes/rewards), solo start, deliberate pickup, Q ability, pause/inventory, tooltip.
  {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } })
    const logs = []
    watch(page, logs)
    await page.goto(BASE, { waitUntil: 'load', timeout: 60000 })
    await page.waitForSelector('#start:not(.hidden)', { timeout: 30000 })
    // Let the boot loader finish and the start menu take its first focus.
    await page.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden') && document.querySelector('.start-item.pad-focus'), { timeout: 30000 })
    await page.waitForTimeout(200)
    console.log('title:', await page.locator('#start-title').innerText())
    const startInfo = await page.evaluate(() => {
      const panel = document.querySelector('.start-panel').getBoundingClientRect()
      return {
        top: +panel.top.toFixed(1), bottom: +panel.bottom.toFixed(1),
        copy: document.getElementById('start').innerText.replace(/\n+/g, ' | '),
        items: [...document.querySelectorAll('.start-item-title')].map((e) => e.innerText),
        focus: document.querySelector('.start-item.pad-focus')?.dataset.menu || '',
        note: document.getElementById('menu-new-note').innerText,
        profile: document.getElementById('start-profile').innerText.replace(/\n+/g, ' | '),
        heroLegend: document.querySelectorAll('#start-party .start-hero').length,
        kicker: document.querySelector('.start-head .kicker')?.innerText || '',
      }
    })
    if (!(startInfo.top >= 0 && startInfo.bottom <= 720)) errors.push(`Start page does not fit 1280x720: ${startInfo.top}..${startInfo.bottom}`)
    if (startInfo.items.join(',') !== 'New Game,Unlocks,About') errors.push(`Start page menu is wrong: ${startInfo.items.join(' / ')}`)
    if (!/One very shady shopkeeper/.test(startInfo.copy)) errors.push('Start page tagline is missing')
    if (/guild purse|guild ledger/i.test(startInfo.copy)) errors.push(`Start page should say Unlocks, not Guild purse/ledger: ${startInfo.copy.slice(0, 220)}`)
    if (startInfo.focus !== 'new') errors.push(`Start page did not focus New Game first: ${startInfo.focus || '(none)'}`)
    if (!/Start a new guild/.test(startInfo.note) || !/Progress saves automatically/.test(startInfo.profile)) errors.push(`Fresh start page copy is wrong: ${startInfo.note} / ${startInfo.profile}`)
    if (startInfo.heroLegend !== 8) errors.push(`Start page should show the eight-face guild roster, saw ${startInfo.heroLegend}`)
    if (startInfo.kicker || /A CURSED RELICS JOB/i.test(startInfo.copy)) errors.push(`Start page still shows the PAW & BONE · A CURSED RELICS JOB kicker: ${startInfo.copy.slice(0, 220)}`)
    await page.screenshot({ path: path.join(OUT, 'start.png') })

    // Keyboard menu: Down -> Unlocks -> Enter opens Unlocks; Esc closes back to the start page.
    await page.keyboard.press('ArrowDown')
    await page.waitForTimeout(180)
    if ((await page.locator('.start-item.pad-focus').getAttribute('data-menu')) !== 'unlocks') errors.push('ArrowDown did not focus Unlocks on the start page')
    await page.keyboard.press('Enter')
    await page.waitForTimeout(350)
    const unlocks = await page.evaluate(() => ({
      visible: !document.getElementById('ledger').classList.contains('hidden'),
      title: document.getElementById('ledger-title').innerText,
      kicker: document.querySelector('#ledger .kicker').innerText,
      close: document.getElementById('ledger-close').innerText,
      badges: document.querySelectorAll('#ledger .ach-card').length,
      routes: document.querySelectorAll('#ledger .ledger-scenario').length,
    }))
    if (!unlocks.visible || unlocks.title !== 'Unlocks.' || unlocks.kicker !== 'GUILD UNLOCKS' || unlocks.close !== 'Back to menu') errors.push(`Unlocks overlay opened from the start page is wrong: ${JSON.stringify(unlocks)}`)
    if (unlocks.badges !== 13 || unlocks.routes !== 7) errors.push(`Unlocks overlay content is wrong: ${JSON.stringify(unlocks)}`)
    await page.keyboard.press('Escape')
    await page.waitForTimeout(260)
    if (!(await page.evaluate(() => document.getElementById('ledger').classList.contains('hidden') && !document.getElementById('start').classList.contains('hidden')))) errors.push('Esc from Unlocks did not return to the start page')

    // Down -> About -> Enter; controls, The Fence and credits live here, not on hero select.
    await page.keyboard.press('ArrowDown')
    await page.waitForTimeout(180)
    await page.keyboard.press('Enter')
    await page.waitForTimeout(350)
    const about = await page.evaluate(() => {
      const el = document.getElementById('about')
      const panel = document.querySelector('.about-panel')
      const pr = panel.getBoundingClientRect()
      return {
        visible: !el.classList.contains('hidden'),
        copy: el.innerText.replace(/\n+/g, ' | '),
        top: +pr.top.toFixed(1), bottom: +pr.bottom.toFixed(1),
        scrollH: panel.scrollHeight, clientH: panel.clientHeight,
      }
    })
    if (!about.visible) errors.push('About did not open from the start page')
    if (!/tanuki/i.test(about.copy) || !/raccoon-dog/i.test(about.copy) || !/old slang/i.test(about.copy)) errors.push(`About does not explain The Fence / tanuki: ${about.copy.slice(0, 260)}`)
    if (/guild map/i.test(about.copy)) errors.push(`About still says guild map instead of Missions: ${about.copy.slice(0, 420)}`)
    if (!/Missions/.test(about.copy)) errors.push(`About does not name the Missions page: ${about.copy.slice(0, 420)}`)
    if (!/wide boss panel/i.test(about.copy) || !/health bar/i.test(about.copy)) errors.push(`About does not describe the wide boss name/health panel: ${about.copy.slice(0, 520)}`)
    if (!/Controls/.test(about.copy) || !/WASD/.test(about.copy) || !/Gamepad/.test(about.copy) || !/Space/.test(about.copy)) errors.push(`About is missing the controls table: ${about.copy.slice(0, 320)}`)
    if (!/Credits/.test(about.copy) || !/Ninja Adventure/.test(about.copy) || !/CC0/.test(about.copy) || !/Pixelwright/.test(about.copy)) errors.push(`About is missing the credits: ${about.copy.slice(-320)}`)
    if (!(about.top >= 0 && about.bottom <= 720)) errors.push(`About does not fit 1280x720: ${about.top}..${about.bottom}`)
    if (about.scrollH > about.clientH + 1) errors.push(`About needs to scroll: ${about.scrollH} > ${about.clientH}`)
    await page.screenshot({ path: path.join(OUT, 'about.png') })
    await page.keyboard.press('Escape')
    await page.waitForTimeout(280)
    if (!(await page.evaluate(() => document.getElementById('about').classList.contains('hidden') && !document.getElementById('start').classList.contains('hidden')))) errors.push('Esc from About did not return to the start page')

    // Back up to New Game and Enter -> concise hero select.
    await page.keyboard.press('ArrowUp')
    await page.waitForTimeout(160)
    await page.keyboard.press('ArrowUp')
    await page.waitForTimeout(160)
    if ((await page.locator('.start-item.pad-focus').getAttribute('data-menu')) !== 'new') errors.push('ArrowUp did not return to New Game')
    await page.keyboard.press('Enter')
    await page.waitForSelector('#lobby:not(.hidden)', { timeout: 3000 })
    await page.waitForTimeout(320)
    const heroSelect = await page.evaluate(() => {
      const el = document.getElementById('lobby')
      const panel = document.querySelector('.hero-select-panel').getBoundingClientRect()
      return {
        copy: el.innerText.replace(/\n+/g, ' | '),
        top: +panel.top.toFixed(1), bottom: +panel.bottom.toFixed(1),
        startHidden: document.getElementById('start').classList.contains('hidden'),
      }
    })
    if (!heroSelect.startHidden) errors.push('Start page did not hide behind hero select')
    if (!/Who's joining\?/.test(heroSelect.copy) || !/Each guildmate brings their own weapon and ability/.test(heroSelect.copy)) errors.push(`Hero select copy is incomplete: ${heroSelect.copy.slice(0, 240)}`)
    if (/guild map/i.test(heroSelect.copy)) errors.push(`Hero select still says guild map instead of Missions: ${heroSelect.copy.slice(0, 260)}`)
    if (/Pick a hero, then choose a pin|choose a pin on the guild map|scenario pin/i.test(heroSelect.copy)) errors.push(`Hero select still shows the redundant pin hint: ${heroSelect.copy.slice(0, 260)}`)
    if (/Controls:|Credits|Ninja Adventure|WASD|guild ledger|guild purse/i.test(heroSelect.copy)) errors.push(`Hero select still carries controls/credits/ledger text: ${heroSelect.copy.slice(0, 320)}`)
    if (!(heroSelect.top >= 0 && heroSelect.bottom <= 720)) errors.push(`Hero select does not fit 1280x720: ${heroSelect.top}..${heroSelect.bottom}`)
    await page.click('#join-kbm')
    await page.waitForTimeout(200)
    const startBtnLabel = await page.locator('#start-btn').innerText()
    if (!/Open Missions/.test(startBtnLabel)) errors.push(`Hero-select start button is not labelled Open Missions: ${startBtnLabel}`)
    // Mouse arrows: Whiskers -> Marmalade -> Biscuit.
    for (let i = 0; i < 2; i++) {
      await page.click('.hero-arrow[data-hero-slot="0"][data-hero-dir="1"]')
      await page.waitForTimeout(130)
    }
    // Keyboard A/D also switches: back to Marmalade, then to Biscuit again.
    await page.keyboard.press('KeyA')
    await page.waitForTimeout(180)
    if (!/Marmalade/.test(await page.locator('.slot[data-slot="0"] .slot-name').innerText())) errors.push('Pressing A did not switch P1 to Marmalade')
    await page.keyboard.press('KeyD')
    await page.waitForTimeout(180)
    const p1Card = (await page.locator('.slot[data-slot="0"]').innerText()).replace(/\n+/g, ' | ')
    if (!/P1 \| Biscuit/.test(p1Card) || !/Bone Thrower/.test(p1Card) || !/Bark/.test(p1Card)) errors.push(`P1 hero select did not land on Biscuit / Bone Thrower / Bark: ${p1Card}`)
    if (!/Heavy bone/.test(p1Card) || !/Shockwave/.test(p1Card)) errors.push(`Hero-select explanations are missing their short descriptions: ${p1Card}`)
    const openNames = await page.locator('#lobby-slots .slot.open .slot-name').allInnerTexts()
    if (openNames.length !== 3 || new Set([...openNames, 'Biscuit']).size !== 4) errors.push(`Open seats do not preview three distinct other heroes: ${openNames.join(', ')}`)
    await page.screenshot({ path: path.join(OUT, 'lobby.png') })
    await page.click('#start-btn')
    await page.waitForSelector('#contract-board:not(.hidden)', { timeout: 5000 })
    await page.waitForTimeout(250)
    const board = await page.evaluate(() => {
      const panel = document.querySelector('.guild-map-panel')
      const pr = panel.getBoundingClientRect()
      const canvas = document.querySelector('.guild-map-canvas').getBoundingClientRect()
      const nodes = [...document.querySelectorAll('.scenario-node')].map((n) => {
        const r = n.getBoundingClientRect()
        return {
          id: n.dataset.scenario,
          text: n.innerText.replace(/\n+/g, ' | '),
          locked: n.classList.contains('locked'),
          cleared: n.classList.contains('cleared'),
          selected: n.classList.contains('selected'),
          rect: { left: r.left, top: r.top, right: r.right, bottom: r.bottom },
        }
      })
      return {
        top: pr.top, bottom: pr.bottom, scrollH: panel.scrollHeight, clientH: panel.clientHeight,
        canvas: { left: canvas.left, top: canvas.top, right: canvas.right, bottom: canvas.bottom },
        nodes,
        map: (() => {
          const img = document.querySelector('.guild-map-art')
          return { tag: img?.tagName || '', src: img?.getAttribute('src') || '', naturalW: img?.naturalWidth || 0, naturalH: img?.naturalHeight || 0, complete: !!img?.complete }
        })(),
        selected: document.querySelector('.scenario-node.selected')?.dataset.scenario || '',
        detail: document.getElementById('scenario-detail').innerText.replace(/\n+/g, ' | '),
        meta: document.getElementById('contract-meta').innerText.replace(/\n+/g, ' | '),
        kicker: document.querySelector('.guild-map-head .kicker')?.innerText.trim() || '',
        copy: document.getElementById('contract-board').innerText.replace(/\n+/g, ' | '),
        bottomText: {
          hint: !!document.querySelector('#contract-board .contract-hint'),
          footnote: !!document.querySelector('#contract-board .footnote'),
        },
      }
    })
    const byId = Object.fromEntries(board.nodes.map((n) => [n.id, n]))
    if (board.nodes.length !== 7) errors.push(`Guild map has ${board.nodes.length} scenario pins, expected 7`)
    if (board.nodes.filter((n) => !n.locked).length !== 3) errors.push(`Guild map should open with 3 unlocked pins, saw ${board.nodes.filter((n) => !n.locked).map((n) => n.id).join(', ')}`)
    for (const id of ['sweep', 'relics', 'vault']) if (byId[id]?.locked || !/OPEN/.test(byId[id]?.text || '')) errors.push(`Starting pin ${id} is not open: ${byId[id]?.text}`)
    for (const id of ['skirmish', 'gauntlet', 'descent', 'guild-gauntlet']) if (!byId[id]?.locked || !/LOCKED/.test(byId[id]?.text || '')) errors.push(`Unlockable pin ${id} is not locked on a fresh profile: ${byId[id]?.text}`)
    for (const n of board.nodes) {
      if (!(n.rect.left >= board.canvas.left - 1 && n.rect.right <= board.canvas.right + 1 && n.rect.top >= board.canvas.top - 1 && n.rect.bottom <= board.canvas.bottom + 1)) errors.push(`Map pin ${n.id} falls outside the map canvas: ${JSON.stringify(n.rect)} vs ${JSON.stringify(board.canvas)}`)
    }
    if (!(board.top >= 0 && board.bottom <= 720)) errors.push(`Missions page does not fit 1280x720: top ${board.top}, bottom ${board.bottom}`)
    if (board.scrollH > board.clientH + 1) errors.push(`Missions page needs to scroll: ${board.scrollH} > ${board.clientH}`)
    if (board.map.tag !== 'IMG' || !/guild-map\.png/.test(board.map.src) || board.map.naturalW !== 816 || board.map.naturalH !== 424 || !board.map.complete) errors.push(`Missions page is not the loaded 816x424 pixel-art image: ${JSON.stringify(board.map)}`)
    if (board.selected !== 'relics') errors.push(`Missions page did not start on The Cursed Relics Job: ${board.selected || '(none)'}`)
    if (board.kicker !== 'MISSIONS') errors.push(`Missions page kicker is wrong: ${board.kicker}`)
    if (/guild map/i.test(board.copy)) errors.push(`Missions page still says guild map: ${board.copy.slice(0, 260)}`)
    if (board.bottomText.hint || board.bottomText.footnote || /Pick a pin with mouse|Mosslight Sweep, The Cursed Relics Job and Vault Breaker are open from the start|Every expedition saves to this browser/.test(board.copy)) errors.push(`Missions page still shows bottom text: ${board.copy.slice(-360)}`)
    if (!/GUILD PROGRESS/.test(board.meta) || /GUILD PURSE/.test(board.meta) || !/0 coins/.test(board.meta) || !/Fresh Guild/.test(board.meta) || !/0\/13 badges/.test(board.meta) || !/3\/7 routes open/.test(board.meta)) errors.push(`Map profile card is wrong on a fresh profile: ${board.meta}`)
    if (!/STANDARD/.test(board.detail) || !/\b100\b/.test(board.detail) || !/Mosslight Glade/.test(board.detail) || !/Sunscorch Oasis/.test(board.detail) || !/Moonlit Temple Ruins/.test(board.detail) || !/The Cursed Vault/.test(board.detail) || !/King Slime/.test(board.detail) || !/Kitsune/.test(board.detail) || !/Basilisk/.test(board.detail) || !/Owlbear/.test(board.detail) || !/Griffin/.test(board.detail)) errors.push(`Cursed Relics dossier misses route/bosses/reward: ${board.detail}`)
    await page.click('.scenario-node[data-scenario="sweep"]')
    await page.waitForTimeout(180)
    const sweepDetail = (await page.locator('#scenario-detail').innerText()).replace(/\n+/g, ' | ')
    if (!/EASY/.test(sweepDetail) || !/\b40\b/.test(sweepDetail) || !/Mosslight Glade/.test(sweepDetail) || !/Sunscorch Oasis/.test(sweepDetail) || !/King Slime/.test(sweepDetail) || !/Kitsune/.test(sweepDetail) || !/Take contract/.test(sweepDetail)) errors.push(`Mosslight Sweep dossier is wrong: ${sweepDetail}`)
    // Locked pin: the dossier explains the requirement and confirm must not start.
    await page.click('.scenario-node[data-scenario="skirmish"]')
    await page.waitForTimeout(180)
    const lockedDetail = (await page.locator('#scenario-detail').innerText()).replace(/\n+/g, ' | ')
    if (!/LOCKED/.test(lockedDetail) || !/Clear Mosslight Sweep/.test(lockedDetail)) errors.push(`Sunscorch Skirmish lock is not explained: ${lockedDetail}`)
    if (!(await page.locator('#take-contract-btn').isDisabled())) errors.push('Locked scenario pin still offers an enabled Take contract button')
    await page.keyboard.press('Enter')
    await page.waitForTimeout(280)
    const lockState = await page.evaluate(() => ({
      board: !document.getElementById('contract-board').classList.contains('hidden'),
      hud: !document.getElementById('hud').classList.contains('hidden'),
      toast: document.getElementById('toast').innerText,
    }))
    if (!lockState.board || lockState.hud) errors.push(`Confirming a locked pin started a run instead of staying on the map: ${JSON.stringify(lockState)}`)
    if (!/Locked — Clear Mosslight Sweep/.test(lockState.toast)) errors.push(`Locked pin did not toast the requirement: ${lockState.toast}`)
    await page.click('.scenario-node[data-scenario="relics"]')
    await page.waitForTimeout(1850)
    await page.screenshot({ path: path.join(OUT, 'contract-board.png') })
    await page.click('#take-contract-btn')
    await page.waitForSelector('#hud:not(.hidden)', { timeout: 15000 })
    await page.waitForTimeout(700)
    await page.screenshot({ path: path.join(OUT, 'forest.png') })
    const hud = await page.locator('#hud-status').innerText()
    console.log('hud:', hud)
    if (!/MAP 1\/4/.test(hud)) errors.push(`HUD did not show MAP 1/4 for the standard contract: ${hud}`)
    const p1Hud = (await page.locator('#hud-top .pcard[data-slot="0"]').innerText()).replace(/\n+/g, ' | ')
    if (!/Biscuit/.test(p1Hud) || !/Bone Thrower/.test(p1Hud) || !/Bark/.test(p1Hud)) errors.push(`Biscuit did not start with her kit: ${p1Hud}`)
    const hudReady = await page.evaluate(() => {
      const card = document.querySelector('#hud-top .pcard[data-slot="0"]')
      const ab = card?.querySelector('.pability')
      const name = ab?.querySelector('.pability-name')
      const icon = ab?.querySelector('.pability-icon')
      return ab ? {
        cls: ab.className,
        cd: ab.dataset.cd,
        name: name?.innerText || '',
        nameFits: name ? name.scrollWidth <= name.clientWidth + 1 : false,
        key: ab.querySelector('.pability-key')?.innerText || '',
        label: ab.querySelector('.pability-label')?.innerText || '',
        cdText: (ab.querySelector('.pability-cd')?.innerText || '').replace(/\s+/g, ' ').trim(),
        meter: ab.querySelector('.pability-meter i')?.style.width || '',
        icon: icon?.getAttribute('src') || '',
        aria: ab.getAttribute('aria-label') || '',
        legend: (document.getElementById('hud-controls')?.innerText || '').replace(/\n+/g, ' | '),
        buttonsTop: +document.getElementById('hud-buttons').getBoundingClientRect().top.toFixed(1),
        cardBottom: +card.getBoundingClientRect().bottom.toFixed(1),
      } : null
    })
    if (!hudReady) errors.push('HUD has no active-ability row')
    else {
      if (!/\bready\b/.test(hudReady.cls)) errors.push(`HUD ability should start ready: ${hudReady.cls}`)
      if (hudReady.name !== 'Bark') errors.push(`HUD ability name is wrong: ${hudReady.name}`)
      if (hudReady.label !== 'ABILITY' || hudReady.key !== 'Q') errors.push(`HUD ability label/key is wrong: ${hudReady.label}/${hudReady.key}`)
      if (hudReady.cdText !== 'READY') errors.push(`HUD ability ready text is wrong: ${hudReady.cdText}`)
      if (hudReady.meter !== '100%') errors.push(`HUD ready meter should be full: ${hudReady.meter}`)
      if (!/scroll\.png$/.test(hudReady.icon)) errors.push(`HUD ability icon is missing: ${hudReady.icon}`)
      if (!/Bark — ready/.test(hudReady.aria)) errors.push(`HUD ability aria label is wrong: ${hudReady.aria}`)
      if (!hudReady.nameFits) errors.push('HUD ability name is truncated in the single-player card')
      if (!/PAD X\/RB/.test(hudReady.legend)) errors.push(`HUD legend is missing the pad ability hint: ${hudReady.legend}`)
      if (hudReady.buttonsTop < hudReady.cardBottom) errors.push(`HUD buttons overlap the player card (${hudReady.buttonsTop} < ${hudReady.cardBottom})`)
      console.log('HUD ability ready:', JSON.stringify({ name: hudReady.name, key: hudReady.key, cd: hudReady.cdText, meter: hudReady.meter, buttonsTop: hudReady.buttonsTop, cardBottom: hudReady.cardBottom }))
    }

    // Walk to ~22px from the left cursed relic (inside the 28px reach, but
    // farther than the old 15px reach). Walking near it must NOT collect it;
    // one combined prompt shows the item info and who can pick it up.
    await page.keyboard.down('KeyA')
    await page.keyboard.down('KeyW')
    await page.waitForTimeout(300)
    await page.keyboard.up('KeyA')
    await page.keyboard.up('KeyW')
    await page.waitForTimeout(250)
    const nearPickup = await page.evaluate(() => ({
      prompt: document.getElementById('map-prompt')?.textContent || '',
      promptHidden: document.getElementById('map-prompt')?.classList.contains('hidden'),
      popupCount: [...document.querySelectorAll('#map-prompt:not(.hidden), .nearby-tip:not(.hidden)')].length,
      p0: document.querySelector('#hud-top .pcard[data-slot="0"]')?.innerText || '',
      curseChips: document.querySelectorAll('#hud-top .pcard[data-slot="0"] .curse').length,
    }))
    if (nearPickup.promptHidden || !nearPickup.prompt.includes('Biscuit:') || !nearPickup.prompt.includes('SPACE') || !nearPickup.prompt.includes('Pick up')) errors.push(`Deliberate pickup action missing: ${nearPickup.prompt || '(hidden)'}`)
    if (!/CURSE/i.test(nearPickup.prompt) || !/Haunted Pan Flute/i.test(nearPickup.prompt) || !/Monsters notice you/i.test(nearPickup.prompt)) errors.push(`Pickup item info missing from the combined card: ${nearPickup.prompt || '(hidden)'}`)
    if (nearPickup.popupCount !== 1) errors.push(`Expected one combined pickup popup, saw ${nearPickup.popupCount}`)
    if (nearPickup.curseChips !== 0 || /Haunted Pan Flute|Cursed Mirror/.test(nearPickup.p0)) errors.push('A curse was auto-collected just by walking onto it')
    console.log('pickup prompt:', nearPickup.prompt || '(hidden)')
    await page.screenshot({ path: path.join(OUT, 'pickup-prompt.png') })
    await page.keyboard.press('Space')
    await page.waitForTimeout(350)
    const afterPickup = await page.evaluate(() => ({
      p0: document.querySelector('#hud-top .pcard[data-slot="0"]')?.innerText || '',
      promptHidden: document.getElementById('map-prompt')?.classList.contains('hidden'),
      popupCount: [...document.querySelectorAll('#map-prompt:not(.hidden), .nearby-tip:not(.hidden)')].length,
      toast: document.getElementById('toast')?.textContent || '',
      curseChips: document.querySelectorAll('#hud-top .pcard[data-slot="0"] .curse').length,
    }))
    if (!/Haunted Pan Flute/i.test(afterPickup.p0)) errors.push(`SPACE did not pick up the curse: ${afterPickup.p0}`)
    if (afterPickup.curseChips !== 1) errors.push(`HUD should show one curse chip after pickup, saw ${afterPickup.curseChips}`)
    if (!afterPickup.promptHidden || afterPickup.popupCount !== 0) errors.push('Pickup popup stayed visible after collecting')
    console.log('after Space:', afterPickup.p0.replace(/\s+/g, ' ').slice(0, 140), '|', afterPickup.toast)

    await page.keyboard.press('Escape')
    await page.waitForSelector('#pause:not(.hidden)', { timeout: 5000 })
    const pauseText = (await page.locator('#pause').innerText()).replace(/\n+/g, ' | ')
    console.log('pause:', pauseText.slice(0, 700))
    if (!/The Cursed Relics Job/.test(pauseText) || !/map 1\/4/.test(pauseText)) errors.push(`Pause does not show the contract route: ${pauseText.slice(0, 220)}`)
    if (!/Biscuit/.test(pauseText) || !/Bone Thrower/.test(pauseText) || !/Bark/.test(pauseText)) errors.push('Pause inventory does not show Biscuit’s selected weapon and ability')
    const pauseVitals = await page.evaluate(() => {
      const box = document.querySelector('#pause .pause-player .loadout-box')
      if (!box) return null
      return {
        title: box.querySelector('.loadout-title')?.innerText || '',
        desc: box.querySelector('.loadout-sub')?.innerText || '',
        trait: box.querySelector('.loadout-trait')?.innerText || '',
        heading: box.querySelector('.vitals-title')?.innerText || '',
        labels: [...box.querySelectorAll('.vital-label')].map((e) => e.innerText),
        values: [...box.querySelectorAll('.vital-value')].map((e) => e.innerText),
        notes: [...box.querySelectorAll('.vital-note')].map((e) => e.innerText),
      }
    })
    if (!pauseVitals || pauseVitals.title !== 'Bone Thrower') errors.push(`Pause weapon box is missing: ${JSON.stringify(pauseVitals)}`)
    else {
      if (pauseVitals.labels.join(',') !== 'DMG,COOLDOWN,SPEED,RANGE') errors.push(`Pause VITALS labels are wrong: ${pauseVitals.labels.join(',')}`)
      if (pauseVitals.values.join(' | ') !== '2 | 0.48s | 190px/s | 232px') errors.push(`Pause VITALS values are wrong: ${pauseVitals.values.join(' | ')}`)
      if (!pauseVitals.notes.every(Boolean)) errors.push(`Pause VITALS notes are missing: ${pauseVitals.notes.join(' | ')}`)
      if (!/^VITALS/.test(pauseVitals.heading)) errors.push(`Pause has no VITALS heading: ${pauseVitals.heading}`)
      if (/DMG|cooldown|px\/s/i.test(pauseVitals.desc)) errors.push(`Weapon stats are still inside the pause description: ${pauseVitals.desc}`)
      if (!/TRAIT/.test(pauseVitals.trait)) errors.push(`Pause weapon trait is not separated: ${pauseVitals.trait}`)
    }
    const pauseAbility = await page.evaluate(() => {
      const box = [...document.querySelectorAll('#pause .loadout-box')][1]
      return {
        title: box?.querySelector('.loadout-title')?.innerText || '',
        state: (box?.querySelector('.pause-ability-state')?.innerText || '').replace(/\s+/g, ' ').trim(),
        bar: box?.querySelector('.pause-ability-bar i')?.style.width || '',
      }
    })
    if (pauseAbility.title !== 'Bark') errors.push(`Pause ability box is not Bark: ${pauseAbility.title}`)
    if (pauseAbility.state !== 'READY base 5.0s') errors.push(`Pause ability ready readout is wrong: ${pauseAbility.state}`)
    if (pauseAbility.bar !== '100%') errors.push(`Pause ability bar should be full when ready: ${pauseAbility.bar}`)
    await page.screenshot({ path: path.join(OUT, 'pause.png') })
    const itemLine = page.locator('#pause .item-line').first()
    if (await itemLine.count()) {
      await itemLine.hover()
      await page.waitForTimeout(150)
      console.log('pause tooltip visible:', await page.locator('#tooltip').isVisible())
    }
    await page.keyboard.press('Escape')
    await page.waitForSelector('#pause', { state: 'hidden', timeout: 5000 })
    // The HUD now carries a visible Pause / Inventory button (Esc/Start still work).
    if (!(await page.locator('#pause-btn').isVisible().catch(() => false))) {
      errors.push('Pause / Inventory button is not visible during play')
    } else {
      await page.click('#pause-btn')
      await page.waitForSelector('#pause:not(.hidden)', { timeout: 5000 })
      const viaButton = (await page.locator('#pause').innerText()).replace(/\n+/g, ' | ')
      if (!/PAUSED · CONTRACT ON HOLD/.test(viaButton)) errors.push('Pause / Inventory button did not open the pause menu')
      console.log('pause button:', viaButton.slice(0, 120))
      await page.keyboard.press('Escape')
      await page.waitForSelector('#pause', { state: 'hidden', timeout: 5000 })
    }
    // Ability moved from Space to Q (right-click still works too). Biscuit's is
    // Bark. The HUD card should switch from READY to a clear CD countdown + bar.
    await page.keyboard.down('KeyQ')
    await page.waitForTimeout(120)
    await page.keyboard.up('KeyQ')
    await page.waitForTimeout(230)
    const readAbility = () => page.evaluate(() => {
      const ab = document.querySelector('#hud-top .pcard[data-slot="0"] .pability')
      const name = ab?.querySelector('.pability-name')
      return ab ? {
        cls: ab.className,
        cdNumber: Number(ab.dataset.cd),
        text: ab.innerText.replace(/\n+/g, ' | '),
        cdText: (ab.querySelector('.pability-cd')?.innerText || '').replace(/\s+/g, ' ').trim(),
        meterPct: parseFloat(ab.querySelector('.pability-meter i')?.style.width || '0'),
        name: name?.innerText || '',
        nameFits: name ? name.scrollWidth <= name.clientWidth + 1 : false,
        iconOpacity: +getComputedStyle(ab.querySelector('.pability-icon')).opacity,
      } : null
    })
    const coolingA = await readAbility()
    if (!coolingA) errors.push('HUD ability row disappeared after Q')
    else {
      if (!/\bcooling\b/.test(coolingA.cls)) errors.push(`HUD ability should be cooling after Q: ${coolingA.cls}`)
      if (coolingA.name !== 'Bark') errors.push(`HUD ability name changed after Q: ${coolingA.name}`)
      if (!/^CD\s*4\.[0-9]\s*s$/.test(coolingA.cdText)) errors.push(`HUD cooldown text is not clear after Q: ${coolingA.cdText}`)
      if (!(coolingA.cdNumber > 3.5 && coolingA.cdNumber < 5.0)) errors.push(`HUD cooldown value is wrong after Q: ${coolingA.cdNumber}`)
      if (!(coolingA.meterPct >= 1 && coolingA.meterPct <= 30)) errors.push(`HUD cooldown meter should be partly filled after Q: ${coolingA.meterPct}%`)
      if (!(coolingA.iconOpacity < 0.9)) errors.push(`HUD ability icon should dim while cooling: ${coolingA.iconOpacity}`)
      if (!coolingA.nameFits) errors.push('HUD ability name is truncated while cooling')
    }
    await page.screenshot({ path: path.join(OUT, 'hud-ability.png') })
    await page.waitForTimeout(650)
    const coolingB = await readAbility()
    if (!coolingB || !(coolingB.cdNumber < coolingA.cdNumber - 0.35)) errors.push(`HUD cooldown did not count down: ${coolingA?.cdNumber} -> ${coolingB?.cdNumber}`)
    if (!coolingB || !(coolingB.meterPct > coolingA.meterPct + 5)) errors.push(`HUD cooldown meter did not refill: ${coolingA?.meterPct}% -> ${coolingB?.meterPct}%`)
    console.log('ability after Q:', coolingA?.text, '| later:', coolingB?.text, '| meter:', `${coolingA?.meterPct}% -> ${coolingB?.meterPct}%`)
    // Pause uses the same clear state + bar while the ability is cooling.
    await page.keyboard.press('Escape')
    await page.waitForSelector('#pause:not(.hidden)', { timeout: 5000 })
    const pauseCooling = await page.evaluate(() => {
      const box = [...document.querySelectorAll('#pause .loadout-box')][1]
      return {
        state: (box?.querySelector('.pause-ability-state')?.innerText || '').replace(/\s+/g, ' ').trim(),
        bar: parseFloat(box?.querySelector('.pause-ability-bar i')?.style.width || '0'),
      }
    })
    const pauseCd = Number((/COOLDOWN ([0-9.]+)s/.exec(pauseCooling.state) || [])[1])
    if (!/^COOLDOWN [0-9.]+s base 5\.0s$/.test(pauseCooling.state) || !(pauseCd > 2.0 && pauseCd < 4.8)) errors.push(`Pause ability cooldown readout is wrong: ${pauseCooling.state}`)
    if (!(pauseCooling.bar > 5 && pauseCooling.bar < 90)) errors.push(`Pause ability bar should be partial while cooling: ${pauseCooling.bar}%`)
    await page.keyboard.press('Escape')
    await page.waitForSelector('#pause', { state: 'hidden', timeout: 5000 })
    console.log('pause ability cooling:', JSON.stringify(pauseCooling))
    console.log('lobby/pause errors:', logs.join(' ; ') || '(none)')
    errors.push(...logs)
    await page.close()
  }

  // 2. Full four-player demo: clear → two exits → optional Fence camp (no UI screen) → end report.
  {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } })
    const logs = []
    watch(page, logs)
    // Record short-lived HUD states in-page; polling can miss a one-frame clear.
    await page.addInitScript(() => {
      const state = { clears: [], camps: [], lastClearFloor: '', inCamp: false, lastStatus: '' }
      window.__smoke = state
      const attach = () => {
        const el = document.getElementById('hud-status')
        if (!el) return false
        const record = () => {
          const t = el.textContent || ''
          if (t === state.lastStatus) return
          state.lastStatus = t
          const prompt = document.getElementById('map-prompt')?.textContent || ''
          const fm = /MAP ([1-4])\/4/.exec(t)
          const floor = fm ? fm[1] : ''
          if (t.includes('ROOM CLEAR') && floor && state.lastClearFloor !== floor) {
            state.lastClearFloor = floor
            state.clears.push({ floor, prompt, t })
          }
          const isCamp = t.includes("THE FENCE'S CAMP")
          if (isCamp && !state.inCamp) state.camps.push({ prompt, t })
          state.inCamp = isCamp
        }
        new MutationObserver(record).observe(el, { childList: true, subtree: true, characterData: true })
        record()
        return true
      }
      const tryAttach = () => { if (!attach()) setTimeout(tryAttach, 20) }
      if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', tryAttach)
      else tryAttach()
    })
    await page.goto(BASE + '?demo=1', { waitUntil: 'load', timeout: 60000 })
    await page.waitForSelector('#hud:not(.hidden)', { timeout: 20000 })
    await page.waitForTimeout(350)
    const hud4 = await page.evaluate(() => {
      const abilities = [...document.querySelectorAll('#hud-top .pcard .pability')].map((ab) => {
        const n = ab.querySelector('.pability-name')
        return {
          name: n?.innerText || '',
          fits: n ? n.scrollWidth <= n.clientWidth + 1 : false,
          text: ab.innerText.replace(/\n+/g, ' | '),
        }
      })
      const cards = [...document.querySelectorAll('#hud-top .pcard')].map((c) => c.getBoundingClientRect().bottom)
      const b = document.getElementById('hud-buttons').getBoundingClientRect()
      return { abilities, cardBottom: Math.max(...cards), buttonsTop: b.top, legend: (document.getElementById('hud-controls')?.innerText || '').replace(/\n+/g, ' | ') }
    })
    if (hud4.abilities.length !== 4) errors.push(`4-player HUD has ${hud4.abilities.length} ability rows, expected 4`)
    for (const a of hud4.abilities) {
      if (!a.fits) errors.push(`4-player HUD ability name is truncated: ${a.name} (${a.text})`)
      if (!/^ABILITY \| [QX] \|/.test(a.text)) errors.push(`4-player HUD ability row is missing label/key/name: ${a.text}`)
    }
    if (hud4.buttonsTop < hud4.cardBottom) errors.push(`HUD buttons overlap the 4-player cards: ${hud4.buttonsTop} < ${hud4.cardBottom}`)
    if (!/PAD X\/RB/.test(hud4.legend)) errors.push(`HUD legend is missing the pad ability hint: ${hud4.legend}`)
    console.log('4-player HUD abilities:', JSON.stringify(hud4.abilities.map((a) => a.text)), '| cardBottom', +hud4.cardBottom.toFixed(1), 'buttonsTop', +hud4.buttonsTop.toFixed(1))
    await page.screenshot({ path: path.join(OUT, 'hud-4p.png') })
    const floors = new Set()
    let endText = ''
    let sawUiOverlay = false
    const start = Date.now()
    while (Date.now() - start < 120000 && !endText) {
      await page.waitForTimeout(40)
      const st = await page.evaluate(() => ({
        end: !document.getElementById('end').classList.contains('hidden'),
        hud: !document.getElementById('hud').classList.contains('hidden'),
        t: document.getElementById('hud-status')?.textContent || '',
        prompt: document.getElementById('map-prompt')?.textContent || '',
        overlay: Boolean(document.getElementById('fence') || document.getElementById('draft-list')),
      }))
      if (st.overlay) sawUiOverlay = true
      if (st.end) {
        await page.waitForTimeout(350)
        endText = (await page.locator('#end').innerText()).replace(/\n+/g, ' | ')
        await page.screenshot({ path: path.join(OUT, 'end.png') })
        break
      }
      if (!st.hud) continue
      const fm = /MAP ([1-4])\/4/.exec(st.t)
      if (fm) floors.add(fm[1])
    }
    const events = await page.evaluate(() => window.__smoke || { clears: [], camps: [] })
    const clears = events.clears.length
    const campEntries = events.camps.length
    for (const c of events.clears) console.log(`room clear floor ${c.floor}: ${c.t} | prompt: ${c.prompt}`)
    // Doors are icon-only now; the room-clear prompt points at the signs or
    // names the approached door's destination, never legacy label names.
    for (const c of events.clears) {
      if (!c.prompt || !/(Step through|choose a door|left door|right door)/.test(c.prompt)) errors.push(`Room-clear prompt on floor ${c.floor} does not point to or name a door: ${c.prompt || '(empty)'}`)
      if (/choose an exit: (SHOP|NEXT|FINISH)|SHOP or NEXT|SHOP or FINISH/.test(c.prompt)) errors.push(`Room-clear prompt still uses legacy door labels: ${c.prompt}`)
    }
    events.camps.forEach((c, i) => console.log(`camp visit ${i + 1} | prompt: ${c.prompt}`))
    if (!endText) {
      errors.push('Demo did not reach the end report in time')
      await page.screenshot({ path: path.join(OUT, 'demo-stuck.png') })
    } else {
      if (!/CONTRACT CLOSED|THE GUILD WIPED/.test(endText)) errors.push('End screen has no outcome title')
      if (sawUiOverlay) errors.push('An old Fence UI overlay was present; the shop must be a map only')
      if (!/4\/4/.test(endText)) errors.push('Demo did not clear 4/4 maps')
      if (!/demo mode — no guild purse payout/.test(endText)) errors.push('Demo end report should say that no guild purse was paid')
      const winEnd = await readEnd(page)
      checkWinLayout(winEnd, 'Demo win', errors, 4)
      const demoWinState = await page.evaluate(() => ({
        unlocksHidden: document.getElementById('end-unlocks').classList.contains('hidden'),
        profile: localStorage.getItem('pawbone.profile.v1'),
        sprites: [...document.querySelectorAll('#end-killers .killer-sprite')].map((el) => ({ img: el.style.backgroundImage, pos: el.style.backgroundPosition })),
        cards: [...document.querySelectorAll('#end-killers .killer-card')].map((c) => ({ state: c.dataset.state, outcome: c.dataset.outcome, text: c.innerText.replace(/\n+/g, ' | ') })),
      }))
      if (!demoWinState.unlocksHidden) errors.push('Demo report should not show saved-profile unlock notices')
      if (demoWinState.profile !== null) errors.push(`Demo run touched the guild profile: ${demoWinState.profile}`)
      for (const name of ['Whiskers', 'Marmalade', 'Biscuit', 'Mochi']) {
        if (!winEnd.cards.some((c) => new RegExp(`^${name} \\|`).test(c.text))) errors.push(`Demo win: ${name}'s animated card is missing from the end report`)
      }
      for (const c of demoWinState.cards) {
        if (!['never-down', 'revived', 'fell'].includes(c.state)) errors.push(`Demo win: unknown card state: ${JSON.stringify(c)}`)
        if (c.state === 'never-down' && (!/SURVIVED/.test(c.text) || !/STILL STANDING/i.test(c.text) || !/Never went down/i.test(c.text))) errors.push(`Demo win: never-down card text is wrong: ${c.text}`)
        if (c.state === 'revived' && (!/SURVIVED/.test(c.text) || !/WENT DOWN \d+× AND GOT BACK UP/i.test(c.text))) errors.push(`Demo win: revived card text is wrong: ${c.text}`)
        if (c.state === 'fell' && (!/FELL/.test(c.text) || !/Fell on map \d+\/\d+/i.test(c.text))) errors.push(`Demo win: fallen card text is wrong: ${c.text}`)
      }
      await page.waitForTimeout(450)
      const demoWinSprites = await page.evaluate(() => [...document.querySelectorAll('#end-killers .killer-sprite')].map((el) => el.style.backgroundPosition))
      if (JSON.stringify(demoWinSprites) === JSON.stringify(demoWinState.sprites.map((s) => s.pos))) errors.push(`Demo win: hero idle sprites did not animate: ${JSON.stringify(demoWinSprites)}`)
      if (clears !== 4) errors.push(`Expected 4 room-clear states, saw ${clears}`)
      if (campEntries !== 2) errors.push(`Expected 2 optional camp visits (floors 1 and 3), saw ${campEntries}`)
      if (floors.size !== 4) errors.push(`Expected floors 1-4, saw ${[...floors].join(',')}`)
      const picks = winEnd.counts.picks
      if (picks < 1) errors.push('End report has no picks/buys ledger')
      console.log('camp entries:', campEntries, 'clear events:', clears, 'floors:', [...floors].join(','), 'ledger rows:', picks)
      console.log('end:', endText.slice(0, 1600))
    }
    console.log('demo errors:', logs.join(' ; ') || '(none)')
    errors.push(...logs)
    await page.close()
  }

  // 3. Camp guide, combined card and human Space action.
  {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } })
    const logs = []
    watch(page, logs)
    await page.goto(BASE + '?demo=1&noauto=1', { waitUntil: 'load', timeout: 60000 })
    // The stock guide must explain every weapon and blessing, open from the
    // button and from H, and close again; the game stays frozen while it is open.
    let campReady = false
    for (let i = 0; i < 1000; i++) {
      await page.waitForTimeout(30)
      campReady = await page.evaluate(() => (
        (document.getElementById('hud-status')?.textContent || '').includes("THE FENCE'S CAMP") &&
        !document.getElementById('shop-guide-btn')?.classList.contains('hidden')
      ))
      if (campReady) break
    }
    if (!campReady) errors.push('Camp did not show the Shop guide button')
    if (campReady) {
      await page.click('#shop-guide-btn')
      await page.waitForSelector('#shop-guide:not(.hidden)', { timeout: 5000 })
      const guideText = await page.locator('#shop-guide').innerText()
      const guideWeapons = await page.locator('#shop-guide .guide-card.weapon').count()
      const guideAltars = await page.locator('#shop-guide .guide-card.blessing').count()
      const guideVitals = await page.evaluate(() => [...document.querySelectorAll('#shop-guide .guide-card.weapon')].map((c) => ({
        name: c.querySelector('.shop-name')?.innerText || '',
        desc: c.querySelector('.shop-desc')?.innerText || '',
        trait: c.querySelector('.shop-trait')?.innerText || '',
        heading: c.querySelector('.vitals-title')?.innerText || '',
        labels: [...c.querySelectorAll('.vital-label')].map((e) => e.innerText),
        values: [...c.querySelectorAll('.vital-value')].map((e) => e.innerText),
        notes: [...c.querySelectorAll('.vital-note')].map((e) => e.innerText),
      })))
      if (guideWeapons !== 2) errors.push(`Stock guide listed ${guideWeapons} weapons, expected 2`)
      if (guideAltars !== 3) errors.push(`Stock guide listed ${guideAltars} altars, expected 3`)
      if (!/WEAPON DISPLAYS/i.test(guideText) || !/BLESSING ALTARS/i.test(guideText)) errors.push('Stock guide is missing its section headings')
      for (const v of guideVitals) {
        const ranged = v.labels.join(',') === 'DMG,COOLDOWN,SPEED,RANGE'
        const melee = v.labels.join(',') === 'DMG,COOLDOWN,SWEEP,REACH'
        if (!ranged && !melee) errors.push(`Stock guide ${v.name} VITALS labels are wrong: ${v.labels.join(',')}`)
        if (v.values.length !== 4 || !v.values.every(Boolean) || !v.notes.every(Boolean)) errors.push(`Stock guide ${v.name} VITALS values/notes are incomplete: ${JSON.stringify(v)}`)
        if (!/^VITALS/.test(v.heading)) errors.push(`Stock guide ${v.name} has no VITALS heading: ${v.heading}`)
      if (/DMG|cooldown|px\/s/i.test(v.desc)) errors.push(`Stock guide ${v.name} still has stats inside its description: ${v.desc}`)
        // Basic weapons legitimately have no trait line; every special one does.
        const noTrait = new Set(['Guild Popper', 'Scatter Yarn', 'Squeak Shot', 'Pepper Grinder', 'Fishbone Fan'])
        if (!noTrait.has(v.name) && !/^TRAIT/.test(v.trait)) errors.push(`Stock guide ${v.name} is missing its separated TRAIT line: ${v.trait}`)
        if (noTrait.has(v.name) && /TRAIT/.test(v.trait)) errors.push(`Stock guide ${v.name} should not have a TRAIT line: ${v.trait}`)
      }
      const weaponStats = guideVitals.map((v) => `${v.name}: ${v.labels.map((l, i) => `${l} ${v.values[i]}`).join(' / ')}`)
      if (!/Redeems 1 curse and lowers risk by 2|redeems one curse/i.test(guideText) || !/Cursed right now|No one is carrying a curse/.test(guideText)) errors.push('Stock guide is missing altar/cursed-hero explanations')
      if (await page.locator('#map-prompt').isVisible()) errors.push('Map prompt stayed visible behind the stock guide')
      console.log('stock guide:', guideWeapons, 'weapons,', guideAltars, 'altars, vitals:', weaponStats.join(' | '))
      await page.screenshot({ path: path.join(OUT, 'shop-guide.png') })
      await page.keyboard.press('KeyH')
      await page.waitForSelector('#shop-guide', { state: 'hidden', timeout: 5000 })
      await page.keyboard.press('KeyH')
      await page.waitForSelector('#shop-guide:not(.hidden)', { timeout: 5000 })
      await page.keyboard.press('Escape')
      await page.waitForSelector('#shop-guide', { state: 'hidden', timeout: 5000 })
    }
    let prompt = ''
    let pressed = false
    let changed = false
    let after = {}
    let detailChecked = false
    for (let i = 0; i < 900 && !changed; i++) {
      await page.waitForTimeout(30)
      const st = await page.evaluate(() => ({
        camp: (document.getElementById('hud-status')?.textContent || '').includes("THE FENCE'S CAMP"),
        prompt: document.getElementById('map-prompt')?.textContent || '',
        promptHidden: document.getElementById('map-prompt')?.classList.contains('hidden'),
        p0: document.querySelector('#hud-top .pcard[data-slot="0"]')?.innerText || '',
        coins: (/COINS (\d+)/.exec(document.getElementById('hud-status')?.textContent || '') || [])[1] || '',
        toast: document.getElementById('toast')?.textContent || '',
        overlay: Boolean(document.getElementById('fence')),
        popupCount: [...document.querySelectorAll('#map-prompt:not(.hidden), .nearby-tip:not(.hidden)')].length,
      }))
      if (st.overlay) errors.push('Legacy Fence overlay appeared during human action test')
      // Wait for the keyboard player's own action line (P1 = Whiskers).
      if (!st.camp || st.promptHidden || !st.prompt.includes('Whiskers:') || !st.prompt.includes('SPACE / Y —')) continue
      if (!detailChecked) {
        detailChecked = true
        if (!/WEAPON DISPLAY|BLESSING ALTAR/.test(st.prompt)) errors.push(`Combined camp item info missing: ${st.prompt || '(hidden)'}`)
        else if (!/cooldown|reach|Redeem one curse|lowers risk by 2|risk −2|risk -2/i.test(st.prompt)) errors.push(`Combined camp item info lacks effect text: ${st.prompt}`)
        else if (st.popupCount !== 1) errors.push(`Expected one combined camp popup, saw ${st.popupCount}`)
        else console.log('camp combined card:', st.prompt.replace(/\s+/g, ' ').slice(0, 200))
        await page.screenshot({ path: path.join(OUT, 'fence-camp-detail.png') })
      }
      prompt = st.prompt
      const before = { p0: st.p0, coins: st.coins, prompt: st.prompt }
      pressed = true
      // Space is the unified action key in camp too (E/B remain alternatives).
      await page.keyboard.press('Space')
      await page.waitForTimeout(260)
      after = await page.evaluate(() => ({
        prompt: document.getElementById('map-prompt')?.textContent || '',
        p0: document.querySelector('#hud-top .pcard[data-slot="0"]')?.innerText || '',
        coins: (/COINS (\d+)/.exec(document.getElementById('hud-status')?.textContent || '') || [])[1] || '',
        toast: document.getElementById('toast')?.textContent || '',
      }))
      // The keyboard player must actually change state (weapon/curse text or team coins),
      // not merely see someone else's prompt rotate.
      changed = after.p0 !== before.p0 || after.coins !== before.coins
      if (!changed) {
        // The shown prompt may belong to another bot; wait for the group to settle and try again.
        await page.waitForTimeout(180)
      } else {
        console.log('human action prompt:', prompt.replace(/\s+/g, ' ').slice(0, 240))
        console.log('after Space:', JSON.stringify(after).slice(0, 500))
        if (after.coins !== before.coins && /bought/i.test(after.toast)) {
          // The bought display must disappear from the shared stock guide too.
          const bought = (/bought (.+?) for \d+ coins/.exec(after.toast) || [])[1] || ''
          await page.keyboard.press('KeyH')
          await page.waitForSelector('#shop-guide:not(.hidden)', { timeout: 5000 })
          const post = await page.evaluate(() => ({
            weapons: [...document.querySelectorAll('#shop-guide .guide-card.weapon .shop-name')].map((e) => e.textContent || ''),
          }))
          if (post.weapons.length !== 1) errors.push(`Sold display stayed in the stock guide: ${post.weapons.join(', ') || '(none)'}`)
          if (bought && post.weapons.includes(bought)) errors.push(`Bought weapon ${bought} is still listed in the stock guide`)
          console.log('stock after purchase:', post.weapons.join(', ') || '(none)')
          await page.keyboard.press('Escape')
          await page.waitForSelector('#shop-guide', { state: 'hidden', timeout: 5000 })
        }
      }
    }
    if (!pressed) errors.push('No SPACE / Y prompt appeared in the Fence camp')
    if (!changed) errors.push('Pressing Space did not perform an altar/weapon action')
    console.log('human-action errors:', logs.join(' ; ') || '(none)')
    errors.push(...logs)
    await page.close()
  }

  // 4. Cursed Mirror pulses must not masquerade as the hero's active ability.
  {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } })
    const logs = []
    watch(page, logs)
    // QA-only in-flight setup: isolate P1 in the corner, move the enemies far
    // away, and put Cursed Mirror at P1's feet so the 2.4s pulses are easy to
    // observe without combat noise. No files are changed.
    await page.route('**/assets/rooms/rooms.json*', async (route) => {
      const resp = await route.fetch()
      const data = await resp.json()
      const f1 = data.floors.find((f) => f.id === 1)
      f1.playerSpawns = [[300, 140], [180, 138], [122, 120], [198, 120]]
      f1.enemySpawns = [[20, 40]]
      f1.pickupSpawns = [[40, 150], [300, 141]]
      await route.fulfill({ response: resp, body: JSON.stringify(data), headers: { ...resp.headers(), 'content-type': 'application/json' } })
    })
    await page.route('**/js/main.js*', async (route) => {
      const resp = await route.fetch()
      let body = await resp.text()
      body += `\nwindow.__smokeMirror = {
        log: [],
        hook() {
          this.log = []
          const orig = renderer.text.bind(renderer)
          renderer.text = (x, y, str, color, big) => { this.log.push({ t: snap ? snap.time : 0, str, color }); return orig(x, y, str, color, big) }
        },
        state() {
          const s = engine.runStats()
          return { t: snap ? snap.time : 0, mode, curse: snap ? snap.players[0].curse : 0, cd: snap ? snap.players[0].abilityCd : 0, used: s.players[0].abilitiesUsed, ab: document.querySelector('#hud-top .pcard[data-slot="0"] .pability')?.textContent || '' }
        },
      };\n`
      await route.fulfill({ response: resp, body, headers: { ...resp.headers(), 'content-type': 'text/javascript' } })
    })
    await page.goto(BASE, { waitUntil: 'load', timeout: 30000 })
    await page.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 15000 })
    await enterHeroSelect(page)
    await page.click('#join-kbm')
    await page.waitForTimeout(150)
    await openGuildMap(page)
    await takeScenario(page, 'relics', 500)
    await page.evaluate(() => window.__smokeMirror.hook())
    await page.keyboard.press('Space')
    await page.waitForTimeout(250)
    const picked = await page.evaluate(() => window.__smokeMirror.state())
    if (!(picked.curse & 2)) errors.push(`Cursed Mirror was not picked up in the mirror QA run: ${JSON.stringify(picked)}`)
    if (picked.used !== 0 || picked.cd > 0.01) errors.push(`Ability fired while only picking up Cursed Mirror: ${JSON.stringify(picked)}`)
    // Wait for two Cursed Mirror pulses (~2.4s apart).
    let mirror = await page.evaluate(() => window.__smokeMirror.log)
    let sawState = picked
    const mirrorStart = Date.now()
    while (Date.now() - mirrorStart < 7000 && mirror.filter((m) => m.str === 'MIRROR!').length < 2) {
      await page.waitForTimeout(150)
      mirror = await page.evaluate(() => window.__smokeMirror.log)
      sawState = await page.evaluate(() => window.__smokeMirror.state())
    }
    const abilityNames = new Set(['POUNCE', 'HAIRBALL!', 'BARK!', 'ZOOMIES!'])
    const falseAbilities = mirror.filter((m) => abilityNames.has(m.str))
    const mirrorPulses = mirror.filter((m) => m.str === 'MIRROR!')
    if (mirrorPulses.length < 2) errors.push(`Expected two Cursed Mirror MIRROR! pulses, saw ${mirrorPulses.length} (${JSON.stringify(mirror)})`)
    if (falseAbilities.length) errors.push(`Cursed Mirror pulse showed active-ability text: ${JSON.stringify(falseAbilities)}`)
    if (sawState.used !== 0 || sawState.cd > 0.01) errors.push(`Cursed Mirror pulse changed the active ability: ${JSON.stringify(sawState)}`)
    if (!/ready/i.test(sawState.ab)) errors.push(`Ability HUD was not ready during Cursed Mirror pulses: ${sawState.ab}`)
    // A real Q cast still shows the ability and starts its cooldown.
    await page.evaluate(() => window.__smokeMirror.hook())
    await page.keyboard.press('KeyQ')
    await page.waitForTimeout(300)
    const qState = await page.evaluate(() => window.__smokeMirror.state())
    const qLog = await page.evaluate(() => window.__smokeMirror.log)
    if (!qLog.some((m) => m.str === 'POUNCE')) errors.push(`Real Q ability did not show POUNCE: ${JSON.stringify(qLog)}`)
    if (qState.used !== 1 || qState.cd < 3) errors.push(`Real Q ability did not trigger/cooldown: ${JSON.stringify(qState)}`)
    if (!/Pounce/i.test(qState.ab) || /ready/i.test(qState.ab)) errors.push(`Ability HUD did not cool down after Q: ${qState.ab}`)
    console.log('mirror QA:', JSON.stringify({ picked: { curse: picked.curse, used: picked.used, cd: picked.cd }, pulses: mirrorPulses.map((m) => +m.t.toFixed(2)), abilityTextsDuringMirror: falseAbilities.length, q: { used: qState.used, cd: +qState.cd.toFixed(2), text: qLog.map((m) => m.str).join(',') } }))
    console.log('mirror errors:', logs.join(' ; ') || '(none)')
    errors.push(...logs)
    await page.close()
  }

  // 5. Standard gamepad mapping (simulated): join, hero switch + swap, Start -> map,
  //    D-pad + A scenario pick, move/fire, Start pause. P2 is the pad, P1 the keyboard.
  {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } })
    const logs = []
    watch(page, logs)
    await page.addInitScript(() => {
      window.__pad = {
        connected: true, index: 0, id: 'Simulated Shield Controller', mapping: 'standard', axes: [0, 0, 0, 0],
        buttons: Array.from({ length: 17 }, () => ({ pressed: false, value: 0, touched: false })),
      }
      try {
        Object.defineProperty(navigator, 'getGamepads', { value: () => [window.__pad], configurable: true })
      } catch (e) {}
    })
    await page.route('**/js/main.js*', async (route) => {
      const resp = await route.fetch()
      let body = await resp.text()
      body += `\nwindow.__padDbg = () => ({ time: snap?.time, x: snap?.players?.[1]?.x, y: snap?.players?.[1]?.y, playerBullets: snap ? snap.bullets.filter((b) => b.owner === 1).length : 0, mode, paused, status: document.getElementById('hud-status')?.textContent || '', p2: document.querySelector('#hud-top .pcard[data-slot="1"]')?.innerText || '' });\n`
      await route.fulfill({ response: resp, body, headers: { ...resp.headers(), 'content-type': 'text/javascript' } })
    })
    await page.goto(BASE, { waitUntil: 'load', timeout: 30000 })
    await page.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 15000 })
    const pressPad = async (i, ms = 120) => {
      await page.evaluate((i) => { window.__pad.buttons[i] = { pressed: true, value: 1, touched: true } }, i)
      await page.waitForTimeout(ms)
      await page.evaluate((i) => { window.__pad.buttons[i] = { pressed: false, value: 0, touched: false } }, i)
      await page.waitForTimeout(80)
    }
    await enterHeroSelect(page)
    await page.click('#join-kbm') // P1 = keyboard Whiskers
    await page.waitForTimeout(150)
    await pressPad(0) // A joins P2
    const slot = (await page.locator('#lobby-slots .slot[data-slot="1"]').innerText()).replace(/\n+/g, ' | ')
    if (!/Gamepad 1/.test(slot) || !/Marmalade/.test(slot)) errors.push(`Pressing A did not join P2 as Gamepad 1 / Marmalade: ${slot}`)
    // P2 presses D-pad left for Whiskers, which P1 holds, so the two heroes swap.
    await pressPad(14)
    const p1After = (await page.locator('#lobby-slots .slot[data-slot="0"]').innerText()).replace(/\n+/g, ' | ')
    const p2After = (await page.locator('#lobby-slots .slot[data-slot="1"]').innerText()).replace(/\n+/g, ' | ')
    if (!/Marmalade/.test(p1After) || !/Whiskers/.test(p2After)) errors.push(`D-pad hero pick did not swap unique heroes (P1 ${p1After.slice(0, 40)}; P2 ${p2After.slice(0, 40)})`)
    await pressPad(9) // Start opens the guild map
    await page.waitForSelector('#contract-board:not(.hidden)', { timeout: 5000 })
    await page.waitForTimeout(200)
    await pressPad(14) // D-pad left selects Mosslight Sweep (relics is the default pin)
    const selected = await page.locator('.scenario-node.selected .scenario-node-name').innerText().catch(() => '')
    if (!/Mosslight Sweep/.test(selected)) errors.push(`D-pad left did not select Mosslight Sweep: ${selected || '(none)'}`)
    await pressPad(0) // A takes the scenario
    await page.waitForSelector('#hud:not(.hidden)', { timeout: 10000 })
    await page.waitForTimeout(500)
    const p0 = await page.evaluate(() => window.__padDbg())
    if (!/MAP 1\/2/.test(p0.status)) errors.push(`Gamepad contract pick did not start the two-map sweep: ${p0.status}`)
    if (!/Whiskers/.test(p0.p2) || !/Guild Popper/.test(p0.p2) || !/Pounce/.test(p0.p2)) errors.push(`Pad hero P2 is not Whiskers with the right kit: ${p0.p2}`)
    const padKey = await page.locator('#hud-top .pcard[data-slot="1"] .pability-key').innerText().catch(() => '')
    if (padKey !== 'X') errors.push(`Pad P2 ability key should be X, got: ${padKey || '(missing)'}`)
    await page.evaluate(() => { window.__pad.axes = [1, 0, 0.5, -1]; window.__pad.buttons[7] = { pressed: true, value: 1, touched: true } })
    await page.waitForTimeout(450)
    const p1 = await page.evaluate(() => window.__padDbg())
    await page.evaluate(() => { window.__pad.axes = [0, 0, 0, 0]; window.__pad.buttons[7] = { pressed: false, value: 0, touched: false } })
    if (!(p1.x > p0.x + 5)) errors.push(`Left stick did not move P2 (x ${p0.x} -> ${p1.x})`)
    if (!(p1.playerBullets > 0)) errors.push(`RT did not fire any player bullet: ${JSON.stringify(p1)}`)
    await pressPad(9) // Start pauses
    await page.waitForTimeout(150)
    const paused = await page.locator('#pause').isVisible().catch(() => false)
    if (!paused) errors.push('Start button did not pause the game')
    const pauseMeta = paused ? (await page.locator('#pause-meta').innerText()).replace(/\n+/g, ' | ') : ''
    if (paused && !/Mosslight Sweep/.test(pauseMeta)) errors.push(`Pause does not name the selected sweep contract: ${pauseMeta}`)
    console.log('gamepad QA:', JSON.stringify({ p2Joined: slot.slice(0, 46), swapped: `${p1After.match(/P1 \| (\w+)/)?.[1]} / ${p2After.match(/P2 \| (\w+)/)?.[1]}`, boardPick: selected, hud: p0.status, moved: `${p0.x.toFixed(1)}→${p1.x.toFixed(1)}`, bullets: p1.playerBullets, paused, pauseMeta }))
    console.log('gamepad errors:', logs.join(' ; ') || '(none)')
    errors.push(...logs)
    await page.close()
  }

  // 6. Route end-to-end: two-map Mosslight Sweep, final-map door prompt, reward
  //    into the saved profile, unlock notices, reload persistence, ledger and purse-as-starting-coins.
  {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } })
    const logs = []
    watch(page, logs)
    // QA-only: empty rosters so both maps clear immediately. Route, final-door
    // prompt, payout and purse logic are all the real game code.
    await page.route('**/js/data.js*', async (route) => {
      const resp = await route.fetch()
      let body = await resp.text()
      body = body.replace(/export const FLOOR_ROSTERS = \{[\s\S]*?\n\}/, 'export const FLOOR_ROSTERS = { 1: [], 2: [], 3: [], 4: [] }')
    body = body.replace(/export const FLOOR_SKIRMISH_ROSTERS = \{[\s\S]*?\n\}/, 'export const FLOOR_SKIRMISH_ROSTERS = { 1: [], 2: [], 3: [], 4: [] }')
    body = body.replace(/export const FLOOR_SIDE_ROSTERS = \{[\s\S]*?\n\}/, 'export const FLOOR_SIDE_ROSTERS = { 1: [], 2: [], 3: [], 4: [] }')
      await route.fulfill({ response: resp, body, headers: { ...resp.headers(), 'content-type': 'text/javascript' } })
    })
    await page.goto(BASE, { waitUntil: 'load', timeout: 30000 })
    await page.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 15000 })
    await enterHeroSelect(page)
    await page.click('#join-kbm')
    await page.waitForTimeout(120)
    await openGuildMap(page)
    await takeScenario(page, 'sweep', 450)
    const hud = await page.locator('#hud-status').innerText()
    if (!/MAP 1\/2 · ROOM 1\/2 · MOSSLIGHT GLADE/.test(hud)) errors.push(`Mosslight Sweep did not start on map 1/2 room 1/2: ${hud}`)
    // Hold right through map 1's skirmish room (guardian door), its guardian
    // room, then map 2's skirmish room, until map 2's guardian room (ROOM 2/2).
    await page.keyboard.down('KeyD')
    let map2 = ''
    for (let i = 0; i < 220 && !map2; i++) {
      await page.waitForTimeout(50)
      const t = await page.locator('#hud-status').innerText()
      if (/MAP 2\/2/.test(t) && /ROOM 2\/2/.test(t)) map2 = t
    }
    await page.keyboard.up('KeyD')
    if (!map2) errors.push('Walking through the right doors did not reach map 2/2 room 2/2 of the sweep')
    if (!/MAP 2\/2 · ROOM 2\/2 · SUNSCORCH OASIS/.test(map2)) errors.push(`Sweep map 2 final room is not the oasis guardian room: ${map2 || '(missing)'}`)
    await page.waitForTimeout(1500) // let the "Next stop" toast fade before the final-door shot
    // Walk up to (not into) the right door: its prompt must say the contract
    // closes here, while the left door is still the optional camp.
    await page.keyboard.down('KeyD')
    let nearPrompt = ''
    let steppedThrough = false
    for (let i = 0; i < 50; i++) {
      await page.waitForTimeout(25)
      if (await page.locator('#end').isVisible().catch(() => false)) { steppedThrough = true; break }
      const p = await page.locator('#map-prompt').innerText().catch(() => '')
      if (/Close the contract/.test(p)) { nearPrompt = p; break }
    }
    await page.keyboard.up('KeyD')
    if (!/Close the contract/.test(nearPrompt)) errors.push(`Final-map door prompt does not close the contract: ${nearPrompt || '(hidden)'}`)
    if (!steppedThrough) {
      await page.waitForTimeout(160)
      await page.screenshot({ path: path.join(OUT, 'contract-final-door.png') })
      await page.keyboard.down('KeyD')
      let ended = false
      for (let i = 0; i < 120 && !ended; i++) {
        await page.waitForTimeout(50)
        ended = await page.locator('#end').isVisible().catch(() => false)
      }
      await page.keyboard.up('KeyD')
      if (!ended) errors.push('Stepping through the final door did not end the sweep')
      else {
        await page.waitForTimeout(400)
        const endText = (await page.locator('#end').innerText()).replace(/\n+/g, ' | ')
        if (!/CONTRACT CLOSED/.test(endText)) errors.push('Sweep end report is not a win')
        if (!/Mosslight Sweep closed\. \+40 coins paid into the guild purse \(now 40\)/.test(endText)) errors.push(`Sweep payout is missing/wrong: ${endText.slice(0, 280)}`)
        if (!/2\/2/.test(endText) || !/MAPS CLEARED/i.test(endText)) errors.push(`Sweep cleared count is wrong: ${endText.slice(0, 180)}`)
        const endStats = (await page.locator('#end-stats').innerText()).replace(/\n+/g, ' | ')
        if (!/\+40/.test(endStats) || !/GUILD PURSE/i.test(endStats)) errors.push(`End stats do not show the +40 guild purse reward: ${endStats}`)
        const sweepEnd = await readEnd(page)
        checkWinLayout(sweepEnd, 'Sweep win', errors, 1)
        if (sweepEnd.cards.length === 1 && sweepEnd.cards[0].state !== 'never-down') errors.push(`Sweep win: the solo survivor should show the never-down card: ${sweepEnd.cards[0].text}`)
        const unlocks = await page.evaluate(() => {
          const el = document.getElementById('end-unlocks')
          const panel = document.getElementById('end-panel')
          const pr = panel.getBoundingClientRect()
          return {
            hidden: el.classList.contains('hidden'),
            text: el.innerText.replace(/\n+/g, ' | '),
            chips: [...el.querySelectorAll('.unlock-chip')].map((c) => c.innerText),
            panel: { top: +pr.top.toFixed(1), bottom: +pr.bottom.toFixed(1), scrollH: panel.scrollHeight, clientH: panel.clientHeight },
          }
        })
        if (unlocks.hidden || !/NEW BADGES/.test(unlocks.text) || !/ROUTE UNLOCKED/.test(unlocks.text)) errors.push(`Sweep end report did not announce badges + unlocked route: ${JSON.stringify(unlocks)}`)
        for (const badge of ['First Contract', 'Glade Sweeper', 'Clean Paws']) if (!unlocks.chips.includes(badge)) errors.push(`Sweep end report is missing the ${badge} badge: ${unlocks.chips.join(', ')}`)
        if (!unlocks.chips.includes('Sunscorch Skirmish')) errors.push(`Clearing Mosslight Sweep did not unlock Sunscorch Skirmish: ${unlocks.chips.join(', ')}`)
        if (!(unlocks.panel.top >= 0 && unlocks.panel.bottom <= 720)) errors.push(`Win report with unlocks does not fit 1280x720: ${JSON.stringify(unlocks.panel)}`)
        const stored = await page.evaluate(() => {
          const raw = localStorage.getItem('pawbone.profile.v1')
          const p = raw ? JSON.parse(raw) : null
          return {
            profile: p && {
              purse: p.purse, cleared: p.cleared, achievements: p.achievements,
              wins: p.stats?.wins, runs: p.stats?.runs, mapsCleared: p.stats?.mapsCleared,
              recent: p.recent?.length, recent0: p.recent?.[0]?.name,
            },
            legacyPurse: localStorage.getItem('pawbone.guild-purse.v1'),
            legacyCleared: localStorage.getItem('pawbone.contracts-cleared.v1'),
          }
        })
        if (stored.profile?.purse !== 40) errors.push(`Saved guild profile purse should be 40 after the win: ${JSON.stringify(stored.profile)}`)
        if (stored.profile?.cleared?.sweep !== 1) errors.push(`Cleared route was not saved in the profile: ${JSON.stringify(stored.profile)}`)
        if (!stored.profile?.achievements?.['first-win'] || !stored.profile?.achievements?.['glade-sweeper'] || !stored.profile?.achievements?.['clean-paws']) errors.push(`Sweep win did not award the expected badges: ${JSON.stringify(stored.profile?.achievements)}`)
        if (stored.profile?.wins !== 1 || stored.profile?.runs !== 1 || stored.profile?.recent !== 1 || stored.profile?.recent0 !== 'Mosslight Sweep') errors.push(`Profile run counters/history are wrong after the win: ${JSON.stringify(stored.profile)}`)
        if (stored.legacyPurse !== null || stored.legacyCleared !== null) errors.push(`New runs should write only the v0.9 profile, not the legacy keys: ${JSON.stringify(stored)}`)
        await page.screenshot({ path: path.join(OUT, 'contract-end.png') })
        // Pick another contract from the end report: the map shows the purse, cleared pin and new route.
        await page.click('#board-btn')
        await page.waitForSelector('#contract-board:not(.hidden)', { timeout: 5000 })
        await page.waitForTimeout(280)
        const boardMeta = (await page.locator('#contract-meta').innerText()).replace(/\n+/g, ' | ')
        const sweepNode = (await page.locator('.scenario-node[data-scenario="sweep"]').innerText()).replace(/\n+/g, ' | ')
        const skirmishNode = (await page.locator('.scenario-node[data-scenario="skirmish"]').innerText()).replace(/\n+/g, ' | ')
        if (!/40 coins/.test(boardMeta) || !/1 win/.test(boardMeta) || !/3\/13 badges/.test(boardMeta) || !/4\/7 routes open/.test(boardMeta)) errors.push(`Guild map profile card is wrong after the win: ${boardMeta}`)
        if (!/CLEARED ×1/.test(sweepNode)) errors.push(`Mosslight Sweep pin is not marked cleared after the win: ${sweepNode}`)
        if (/LOCKED/.test(skirmishNode) || !/OPEN/.test(skirmishNode)) errors.push(`Sunscorch Skirmish pin is not open after clearing Mosslight Sweep: ${skirmishNode}`)
        await page.screenshot({ path: path.join(OUT, 'contract-board-cleared.png') })
        // Reload: the profile must survive; then open the ledger and verify the record.
        await page.reload({ waitUntil: 'load', timeout: 30000 })
        await page.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 15000 })
        await page.waitForTimeout(350)
        const reloadStart = await page.evaluate(() => ({
          profile: document.getElementById('start-profile').innerText.replace(/\n+/g, ' | '),
          note: document.getElementById('menu-new-note').innerText,
          unlocks: document.getElementById('menu-unlocks-note').innerText,
        }))
        if (!/Odd-Job Crew/.test(reloadStart.profile) || !/1 win/.test(reloadStart.profile) || !/progress saved/.test(reloadStart.profile) || !/Continue your saved guild/.test(reloadStart.note) || !/3\/13 badges/.test(reloadStart.unlocks) || !/4\/7 routes open/.test(reloadStart.unlocks)) errors.push(`Reloaded start page lost the saved guild: ${JSON.stringify(reloadStart)}`)
        await enterHeroSelect(page)
        await page.click('#join-kbm')
        await page.waitForTimeout(150)
        await openGuildMap(page)
        await page.waitForTimeout(220)
        const reloadMeta = (await page.locator('#contract-meta').innerText()).replace(/\n+/g, ' | ')
        const reloadSweep = (await page.locator('.scenario-node[data-scenario="sweep"]').innerText()).replace(/\n+/g, ' | ')
        const reloadSkirmish = (await page.locator('.scenario-node[data-scenario="skirmish"]').innerText()).replace(/\n+/g, ' | ')
        if (!/40 coins/.test(reloadMeta) || !/1 win/.test(reloadMeta)) errors.push(`Reloaded map lost the saved purse/win: ${reloadMeta}`)
        if (!/CLEARED ×1/.test(reloadSweep)) errors.push(`Reloaded map lost the cleared pin: ${reloadSweep}`)
        if (/LOCKED/.test(reloadSkirmish) || !/OPEN/.test(reloadSkirmish)) errors.push(`Reloaded map lost the unlocked route: ${reloadSkirmish}`)
        await page.keyboard.press('KeyL')
        await page.waitForTimeout(320)
        const ledgerInfo = await page.evaluate(() => {
          const panel = document.querySelector('.ledger-panel')
          const pr = panel.getBoundingClientRect()
          const text = (e) => e.innerText.replace(/\n+/g, ' | ')
          return {
            visible: !document.getElementById('ledger').classList.contains('hidden'),
            meta: text(document.getElementById('ledger-meta')),
            achCards: document.querySelectorAll('.ach-card').length,
            unlocked: [...document.querySelectorAll('.ach-card.unlocked')].map((e) => e.dataset.achievement),
            stats: Object.fromEntries([...document.querySelectorAll('.ledger-stat')].map((e) => [e.querySelector('span').innerText, e.querySelector('b').innerText])),
            routes: Object.fromEntries([...document.querySelectorAll('.ledger-scenario')].map((e) => [e.querySelector('.ledger-scenario-name').innerText, e.querySelector('.ledger-scenario-state').innerText])),
            runs: [...document.querySelectorAll('.ledger-run')].map(text),
            panel: { top: +pr.top.toFixed(1), bottom: +pr.bottom.toFixed(1), scrollH: panel.scrollHeight, clientH: panel.clientHeight },
          }
        })
        if (!ledgerInfo.visible) errors.push('L did not open the guild ledger from the map')
        if (ledgerInfo.achCards !== 13) errors.push(`Guild ledger has ${ledgerInfo.achCards} badge cards, expected 13`)
        for (const id of ['first-win', 'glade-sweeper', 'clean-paws']) if (!ledgerInfo.unlocked.includes(id)) errors.push(`Guild ledger does not show ${id} unlocked: ${ledgerInfo.unlocked.join(', ')}`)
        if (ledgerInfo.unlocked.length !== 3) errors.push(`Guild ledger shows ${ledgerInfo.unlocked.length} unlocked badges, expected 3: ${ledgerInfo.unlocked.join(', ')}`)
        if (!/Odd-Job Crew/.test(ledgerInfo.meta) || !/1 win/.test(ledgerInfo.meta) || !/40 coins in the purse/.test(ledgerInfo.meta) || !/1 more win to Reliable Paws/.test(ledgerInfo.meta)) errors.push(`Guild ledger meta is wrong: ${ledgerInfo.meta}`)
        if (ledgerInfo.stats['Contracts closed'] !== '1' || ledgerInfo.stats['Expeditions'] !== '1' || ledgerInfo.stats['Maps cleared'] !== '2') errors.push(`Guild ledger stats are wrong: ${JSON.stringify(ledgerInfo.stats)}`)
        if (ledgerInfo.routes['Mosslight Sweep'] !== 'CLEARED ×1' || ledgerInfo.routes['Sunscorch Skirmish'] !== 'OPEN' || ledgerInfo.routes['Ruins Gauntlet'] !== 'Clear Vault Breaker') errors.push(`Guild ledger route states are wrong: ${JSON.stringify(ledgerInfo.routes)}`)
        if (ledgerInfo.runs.length !== 1 || !/CLOSED/.test(ledgerInfo.runs[0]) || !/Mosslight Sweep/.test(ledgerInfo.runs[0]) || !/\+40 coins/.test(ledgerInfo.runs[0])) errors.push(`Guild ledger recent expedition is wrong: ${JSON.stringify(ledgerInfo.runs)}`)
        if (!(ledgerInfo.panel.top >= 0 && ledgerInfo.panel.bottom <= 720)) errors.push(`Guild ledger does not fit 1280x720: ${JSON.stringify(ledgerInfo.panel)}`)
        if (ledgerInfo.panel.scrollH > ledgerInfo.panel.clientH + 1) errors.push(`Guild ledger needs to scroll after one run: ${ledgerInfo.panel.scrollH} > ${ledgerInfo.panel.clientH}`)
        await page.screenshot({ path: path.join(OUT, 'guild-ledger.png') })
        await page.keyboard.press('KeyL')
        await page.waitForTimeout(250)
        if (!(await page.evaluate(() => document.getElementById('ledger').classList.contains('hidden')))) errors.push('L did not close the guild ledger')
        if (!(await page.locator('#contract-board').isVisible())) errors.push('Closing the ledger did not return to the guild map')
        // Vault Breaker starts deep in the ruins and spends the purse into the coin tin.
        await takeScenario(page, 'vault', 500)
        const vaultHud = await page.locator('#hud-status').innerText()
        if (!/MAP 1\/2 · ROOM 1\/2 · MOONLIT TEMPLE RUINS/.test(vaultHud)) errors.push(`Vault Breaker did not start on map 1/2 room 1/2 in the ruins: ${vaultHud}`)
        if (!/COINS 40/.test(vaultHud)) errors.push(`Guild purse was not carried into the next contract as starting coins: ${vaultHud}`)
        const afterSpend = await page.evaluate(() => {
          const p = JSON.parse(localStorage.getItem('pawbone.profile.v1') || 'null')
          return { purse: p?.purse, clears: p?.cleared?.sweep, badges: Object.keys(p?.achievements || {}).length }
        })
        if (afterSpend.purse !== 0) errors.push(`Guild profile purse should be emptied into the next contract: ${JSON.stringify(afterSpend)}`)
        if (afterSpend.clears !== 1 || afterSpend.badges !== 3) errors.push(`Starting a new contract reset saved progress: ${JSON.stringify(afterSpend)}`)
        const p1Vault = (await page.locator('#hud-top .pcard[data-slot="0"]').innerText()).replace(/\n+/g, ' | ')
        if (!/Whiskers/.test(p1Vault)) errors.push(`Vault Breaker did not keep P1's hero choice: ${p1Vault}`)
        console.log('sweep QA:', JSON.stringify({ map1: hud, map2, nearPrompt, after: vaultHud, unlocks: unlocks.chips, ledger: { meta: ledgerInfo.meta, unlocked: ledgerInfo.unlocked, stats: ledgerInfo.stats, runs: ledgerInfo.runs }, afterSpend }))
      }
    } else {
      errors.push('The hero stepped through the final door before the prompt could be checked')
    }
    console.log('sweep errors:', logs.join(' ; ') || '(none)')
    errors.push(...logs)
    await page.close()
  }

  // 7. Weapon VITALS in the combined tooltip: DMG / COOLDOWN / SPEED / RANGE
  //    (or SWEEP / REACH for melee) sit in their own labelled tiles, apart from
  //    the description and TRAIT. QA teleports P1 to the camp's right display
  //    after empty-roster map 1; the card logic itself is the real game code.
  {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } })
    const logs = []
    watch(page, logs)
    await page.route('**/js/data.js*', async (route) => {
      const resp = await route.fetch()
      let body = await resp.text()
      body = body.replace(/export const FLOOR_ROSTERS = \{[\s\S]*?\n\}/, 'export const FLOOR_ROSTERS = { 1: [], 2: [], 3: [], 4: [] }')
    body = body.replace(/export const FLOOR_SKIRMISH_ROSTERS = \{[\s\S]*?\n\}/, 'export const FLOOR_SKIRMISH_ROSTERS = { 1: [], 2: [], 3: [], 4: [] }')
    body = body.replace(/export const FLOOR_SIDE_ROSTERS = \{[\s\S]*?\n\}/, 'export const FLOOR_SIDE_ROSTERS = { 1: [], 2: [], 3: [], 4: [] }')
      await route.fulfill({ response: resp, body, headers: { ...resp.headers(), 'content-type': 'text/javascript' } })
    })
    await page.route('**/js/main.js*', async (route) => {
      const resp = await route.fetch()
      let body = await resp.text()
      body += `\nwindow.__qaVitals = { teleport(slot, x, y) { engine.setSpawn(slot, x, y); snap = engine.snapshot(); prev = capturePrev(snap); updateHud(snap); updateMapPrompt(); drawScene(performance.now() / 1000); } };\n`
      await route.fulfill({ response: resp, body, headers: { ...resp.headers(), 'content-type': 'text/javascript' } })
    })
    await page.goto(BASE, { waitUntil: 'load', timeout: 30000 })
    await page.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 15000 })
    await enterHeroSelect(page)
    await page.click('#join-kbm')
    await page.waitForTimeout(120)
    await openGuildMap(page)
    await takeScenario(page, 'relics', 350)
    await page.keyboard.down('KeyA')
    let camp = false
    for (let i = 0; i < 80 && !camp; i++) {
      await page.waitForTimeout(50)
      camp = await page.evaluate(() => (document.getElementById('hud-status')?.textContent || '').includes("THE FENCE'S CAMP"))
    }
    await page.keyboard.up('KeyA')
    if (!camp) errors.push('VITALS QA: could not enter the camp')
    else {
      await page.waitForTimeout(300)
      await page.evaluate(() => window.__qaVitals.teleport(0, 120, 105))
      await page.waitForTimeout(350)
      const card = await page.evaluate(() => {
        const el = document.getElementById('map-prompt')
        const rect = el.getBoundingClientRect()
        return {
          hidden: el.classList.contains('hidden'),
          text: (el.innerText || '').replace(/\n+/g, ' | '),
          top: rect.top,
          bottom: rect.bottom,
          heading: el.querySelector('.vitals-title')?.innerText || '',
          labels: [...el.querySelectorAll('.vital-label')].map((e) => e.innerText),
          values: [...el.querySelectorAll('.vital-value')].map((e) => e.innerText),
          notes: [...el.querySelectorAll('.vital-note')].map((e) => e.innerText),
          desc: el.querySelector('.info-desc')?.innerText || '',
          trait: el.querySelector('.info-trait')?.innerText || '',
          note: el.querySelector('.info-note')?.innerText || '',
        }
      })
      if (card.hidden || !/WEAPON DISPLAY/.test(card.text)) errors.push(`VITALS QA: weapon display card did not appear: ${card.text || '(hidden)'}`)
      const ranged = card.labels.join(',') === 'DMG,COOLDOWN,SPEED,RANGE'
      const melee = card.labels.join(',') === 'DMG,COOLDOWN,SWEEP,REACH'
      if (!ranged && !melee) errors.push(`Combined weapon card VITALS labels are wrong: ${card.labels.join(',')}`)
      if (card.values.length !== 4 || !card.values.every(Boolean) || !card.notes.every(Boolean)) errors.push(`Combined weapon card VITALS incomplete: ${JSON.stringify(card)}`)
      if (!/^VITALS/.test(card.heading)) errors.push(`Combined weapon card has no VITALS heading: ${card.heading}`)
      if (/DMG|cooldown|px\/s/i.test(card.desc)) errors.push(`Combined weapon card still puts stats inside its description: ${card.desc}`)
      if (!/One copy — this display disappears once bought/.test(card.note)) errors.push(`Combined weapon card lost its one-copy note: ${card.note}`)
      if (!(card.top >= 0 && card.bottom <= 720)) errors.push(`Combined weapon card is off-screen: top ${card.top}, bottom ${card.bottom}`)
      console.log('weapon tooltip QA:', JSON.stringify({ labels: card.labels, values: card.values, heading: card.heading, desc: card.desc, trait: card.trait, top: +card.top.toFixed(1), bottom: +card.bottom.toFixed(1) }))
      await page.screenshot({ path: path.join(OUT, 'weapon-vitals.png') })
    }
    console.log('vitals errors:', logs.join(' ; ') || '(none)')
    errors.push(...logs)
    await page.close()
  }

  // 8. Hero idle animation: standing still must still breathe. Empty rosters
  //    keep the sampled canvas region free of enemies/projectiles; the hero's
  //    pixels around the sprite are hashed at two moments 450ms apart (more
  //    than one 0.4s idle frame at 2.5fps) and must differ.
  {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } })
    const logs = []
    watch(page, logs)
    await page.route('**/js/data.js*', async (route) => {
      const resp = await route.fetch()
      let body = await resp.text()
      body = body.replace(/export const FLOOR_ROSTERS = \{[\s\S]*?\n\}/, 'export const FLOOR_ROSTERS = { 1: [], 2: [], 3: [], 4: [] }')
    body = body.replace(/export const FLOOR_SKIRMISH_ROSTERS = \{[\s\S]*?\n\}/, 'export const FLOOR_SKIRMISH_ROSTERS = { 1: [], 2: [], 3: [], 4: [] }')
    body = body.replace(/export const FLOOR_SIDE_ROSTERS = \{[\s\S]*?\n\}/, 'export const FLOOR_SIDE_ROSTERS = { 1: [], 2: [], 3: [], 4: [] }')
      await route.fulfill({ response: resp, body, headers: { ...resp.headers(), 'content-type': 'text/javascript' } })
    })
    await page.goto(BASE, { waitUntil: 'load', timeout: 30000 })
    await page.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 15000 })
    await enterHeroSelect(page)
    await page.click('#join-kbm')
    await page.waitForTimeout(100)
    await openGuildMap(page)
    await takeScenario(page, 'relics', 650)
    const idleHash = () => page.evaluate(() => {
      // Native player spawn (140,138) -> screen (560,552); sample the sprite +
      // head marker and a little surrounding ground (all otherwise static).
      const d = document.getElementById('game').getContext('2d').getImageData(530, 470, 130, 140).data
      let h = 2166136261
      for (let i = 0; i < d.length; i++) { h ^= d[i]; h = Math.imul(h, 16777619) }
      return h >>> 0
    })
    // Sample across ~1s in 160ms steps: the 2-frame/2.5fps idle loop toggles every
    // 400ms, and three coarse samples can alias onto the same parity.
    const idleSamples = []
    for (let i = 0; i < 7; i++) {
      idleSamples.push(await idleHash())
      await page.waitForTimeout(160)
    }
    const idleDistinct = new Set(idleSamples).size
    if (idleDistinct < 2) errors.push(`Idle hero did not animate while standing still: ${idleSamples.join(', ')}`)
    console.log('idle animation hashes:', idleSamples.join(' → '), '| distinct:', idleDistinct)
    console.log('idle errors:', logs.join(' ; ') || '(none)')
    errors.push(...logs)
    await page.close()
  }

  // 9. Ability while firing + compact wipe report (real enemy kills).
  {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } })
    const logs = []
    watch(page, logs)
    await patchEmptyRosters(page)
    await patchWipeQa(page)
    await page.goto(BASE, { waitUntil: 'load', timeout: 30000 })
    await page.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 15000 })
    await enterHeroSelect(page)
    await page.click('#join-kbm')
    await page.waitForTimeout(120)
    await openGuildMap(page)
    await takeScenario(page, 'relics', 500)

    // 9a. Right-click ability while holding fire.
    const abilityRow = () => page.evaluate(() => {
      const ab = document.querySelector('#hud-top .pcard[data-slot="0"] .pability')
      return ab ? { cls: ab.className, cd: Number(ab.dataset.cd), text: ab.innerText.replace(/\n+/g, ' | '), aria: ab.getAttribute('aria-label') || '' } : null
    })
    const readyBefore = await abilityRow()
    if (!readyBefore || !/ready/.test(readyBefore.cls)) errors.push(`Ability-while-firing: ability was not READY before the test: ${JSON.stringify(readyBefore)}`)
    const box = await page.locator('#game').boundingBox()
    await page.mouse.move(box.x + box.width * 0.55, box.y + box.height * 0.55)
    await page.mouse.down({ button: 'left' })
    await page.waitForTimeout(250)
    await page.mouse.down({ button: 'right' })
    await page.waitForTimeout(160)
    const firing = await abilityRow()
    if (!firing || !/cooling/.test(firing.cls) || !(firing.cd > 0) || !/cooldown .* seconds/.test(firing.aria)) errors.push(`Right-click ability did not fire while the fire button was held: ${JSON.stringify(firing)}`)
    await page.mouse.up({ button: 'right' })
    await page.waitForTimeout(120)
    await page.mouse.up({ button: 'left' })
    await page.waitForTimeout(150)
    console.log('ability while firing QA:', JSON.stringify({ before: readyBefore?.text, holdingFire: firing?.text, cd: firing?.cd }))

    // 9b. Solo wipe by a Goblin (0x72 contact sheet).
    await page.evaluate(() => window.__qaWipe.teleport(0, 140, 138))
    await page.evaluate(() => window.__qaWipe.addEnemy(1, 140, 138))
    await page.waitForSelector('#end:not(.hidden)', { timeout: 20000 })
    await page.waitForTimeout(450)
    const goblinWipe = await readEnd(page)
    checkWipeLayout(goblinWipe, 'Goblin wipe', errors)
    if (goblinWipe.cards.length !== 1) errors.push(`Goblin wipe: expected 1 killer card, saw ${goblinWipe.cards.length}`)
    else {
      const c = goblinWipe.cards[0]
      if (c.cause !== 1 || c.actor !== 1) errors.push(`Goblin wipe: wrong cause/actor ${c.cause}/${c.actor}`)
      if (!/Whiskers/.test(c.text) || !/FELL/.test(c.text) || !/MAULED BY/i.test(c.text) || !/Goblin/.test(c.text)) errors.push(`Goblin wipe: killer card text is wrong: ${c.text}`)
      if (!/goblin\.png/.test(c.sprite?.img || '')) errors.push(`Goblin wipe: card is not showing the actual goblin sheet: ${JSON.stringify(c.sprite)}`)
      if (!(c.sprite && c.sprite.w >= 80 && c.sprite.h >= 80)) errors.push(`Goblin wipe: killer sprite is too small to read: ${JSON.stringify(c.sprite)}`)
      if (c.badge) errors.push(`Goblin wipe: enemy kill should not have an item badge: ${c.badge}`)
    }
    const g0 = await page.locator('.killer-sprite').evaluateAll((els) => els.map((el) => el.style.backgroundPosition))
    await page.waitForTimeout(450)
    const g1 = await page.locator('.killer-sprite').evaluateAll((els) => els.map((el) => el.style.backgroundPosition))
    if (JSON.stringify(g0) === JSON.stringify(g1)) errors.push(`Goblin killer sprite did not animate: ${JSON.stringify(g0)}`)
    await page.screenshot({ path: path.join(OUT, 'wipe-report.png') })
    console.log('wipe goblin QA:', JSON.stringify({ title: goblinWipe.title, kicker: goblinWipe.kicker, sub: goblinWipe.sub, cards: goblinWipe.cards.map((c) => c.text), sprite: goblinWipe.cards[0]?.sprite?.img, animation: `${g0.join(',')} → ${g1.join(',')}`, stats: goblinWipe.stats }))

    // 9c. Run it again, then die to Kitsune bullets (Pixel Crawler sheet).
    await page.click('#again-btn')
    await page.waitForSelector('#hud:not(.hidden)', { timeout: 10000 })
    await page.waitForTimeout(500)
    await page.evaluate(() => { window.__qaWipe.addEnemy(9, 140, 92); window.__qaWipe.addEnemy(9, 205, 128) })
    await page.waitForSelector('#end:not(.hidden)', { timeout: 25000 })
    await page.waitForTimeout(450)
    const kitsuneWipe = await readEnd(page)
    checkWipeLayout(kitsuneWipe, 'Kitsune wipe', errors)
    if (kitsuneWipe.cards.length !== 1) errors.push(`Kitsune wipe: expected 1 killer card, saw ${kitsuneWipe.cards.length}`)
    else {
      const c = kitsuneWipe.cards[0]
      if (c.cause !== 2 || c.actor !== 9) errors.push(`Kitsune wipe: expected bullet death by kind 9, got ${c.cause}/${c.actor}`)
      if (!/Whiskers/.test(c.text) || !/SHOT DOWN BY/i.test(c.text) || !/Kitsune/.test(c.text)) errors.push(`Kitsune wipe: killer card text is wrong: ${c.text}`)
      if (!/kitsune\.png/.test(c.sprite?.img || '')) errors.push(`Kitsune wipe: card is not showing the actual Kitsune sheet: ${JSON.stringify(c.sprite)}`)
      if (!(c.sprite && c.sprite.w >= 100 && c.sprite.h >= 70)) errors.push(`Kitsune wipe: killer sprite is too small to read: ${JSON.stringify(c.sprite)}`)
      if (c.badge) errors.push(`Kitsune wipe: enemy kill should not have an item badge: ${c.badge}`)
    }
    const k0 = await page.locator('.killer-sprite').evaluateAll((els) => els.map((el) => el.style.backgroundPosition))
    await page.waitForTimeout(450)
    const k1 = await page.locator('.killer-sprite').evaluateAll((els) => els.map((el) => el.style.backgroundPosition))
    if (JSON.stringify(k0) === JSON.stringify(k1)) errors.push(`Kitsune killer sprite did not animate: ${JSON.stringify(k0)}`)
    console.log('wipe kitsune QA:', JSON.stringify({ title: kitsuneWipe.title, cards: kitsuneWipe.cards.map((c) => c.text), sprite: kitsuneWipe.cards[0]?.sprite?.img, animation: `${k0.join(',')} → ${k1.join(',')}` }))
    console.log('wipe enemy errors:', logs.join(' ; ') || '(none)')
    errors.push(...logs)
    await page.close()
  }

  // 10. Compact wipe report: four-player hazard wipe with real map hazard art,
  //     then a controlled QA preview of Bark / Cursed Mirror / own Bark / Griffin.
  {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } })
    const logs = []
    watch(page, logs)
    await page.addInitScript(() => {
      window.__pads = [0, 1, 2].map((i) => ({
        connected: true, index: i, id: `Simulated Pad ${i}`, mapping: 'standard', axes: [0, 0, 0, 0],
        buttons: Array.from({ length: 17 }, () => ({ pressed: false, value: 0, touched: false })),
      }))
      try { Object.defineProperty(navigator, 'getGamepads', { value: () => window.__pads, configurable: true }) } catch (e) {}
    })
    await patchEmptyRosters(page)
    await patchWipeQa(page)
    await page.goto(BASE, { waitUntil: 'load', timeout: 30000 })
    await page.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 15000 })
    await enterHeroSelect(page)
    await page.click('#join-kbm')
    await page.waitForTimeout(150)
    const pressPad = async (pad, i, ms = 110) => {
      await page.evaluate(([pad, i]) => { window.__pads[pad].buttons[i] = { pressed: true, value: 1, touched: true } }, [pad, i])
      await page.waitForTimeout(ms)
      await page.evaluate(([pad, i]) => { window.__pads[pad].buttons[i] = { pressed: false, value: 0, touched: false } }, [pad, i])
      await page.waitForTimeout(90)
    }
    for (let pad = 0; pad < 3; pad++) await pressPad(pad, 0)
    for (const [slot, hero] of [[0, 'Whiskers'], [1, 'Marmalade'], [2, 'Biscuit'], [3, 'Mochi']]) {
      const txt = (await page.locator(`#lobby-slots .slot[data-slot="${slot}"]`).innerText()).replace(/\n+/g, ' | ')
      if (!new RegExp(`P${slot + 1} \\| ${hero}`).test(txt)) errors.push(`Four-player wipe setup: slot ${slot + 1} is not P${slot + 1} ${hero}: ${txt.slice(0, 90)}`)
    }
    await openGuildMap(page)
    await takeScenario(page, 'vault', 500)
    // Vault Breaker starts on map 3 (Moonlit Temple Ruins); its hazard is damaging spikes at 36,108,48,20.
    await page.evaluate(() => { for (let i = 0; i < 4; i++) window.__qaWipe.teleport(i, 55, 118) })
    await page.waitForSelector('#end:not(.hidden)', { timeout: 20000 })
    await page.waitForTimeout(350)
    const hazardWipe = await readEnd(page)
    checkWipeLayout(hazardWipe, 'Hazard wipe', errors)
    if (hazardWipe.cards.length !== 4) errors.push(`Hazard wipe: expected 4 killer cards, saw ${hazardWipe.cards.length}`)
    else {
      for (const c of hazardWipe.cards) {
        if (c.cause !== 3 || c.actor !== 0) errors.push(`Hazard wipe: wrong cause/actor ${c.cause}/${c.actor}`)
        if (!/FELL/.test(c.text) || !/CAUGHT ON/i.test(c.text) || !/a floor hazard/i.test(c.text)) errors.push(`Hazard wipe: killer card text is wrong: ${c.text}`)
        if (!/combat3-ruins\.png/.test(c.hazard?.img || '')) errors.push(`Hazard wipe: card is not showing the real ruins hazard art: ${JSON.stringify(c.hazard)}`)
        if (!(c.hazard && c.hazard.w >= 80 && c.hazard.h >= 50)) errors.push(`Hazard wipe: hazard crop is too small to read: ${JSON.stringify(c.hazard)}`)
        if (c.sprite || c.badge) errors.push(`Hazard wipe: hazard card should not show an enemy sprite or badge: ${JSON.stringify({ sprite: c.sprite, badge: c.badge })}`)
        if (c.rect.top < hazardWipe.panel.top || c.rect.bottom > hazardWipe.panel.bottom) errors.push(`Hazard wipe: card ${c.slot} leaves the panel: ${JSON.stringify(c.rect)}`)
        if (c.rect.left < 0 || c.rect.right > 1280) errors.push(`Hazard wipe: card ${c.slot} leaves the stage: ${JSON.stringify(c.rect)}`)
      }
      const tops = new Set(hazardWipe.cards.map((c) => Math.round(c.rect.top)))
      if (tops.size !== 1) errors.push(`Hazard wipe: four cards should share one row, saw tops ${[...tops]}`)
      for (let i = 1; i < hazardWipe.cards.length; i++) {
        if (hazardWipe.cards[i - 1].rect.right > hazardWipe.cards[i].rect.left) errors.push(`Hazard wipe: cards ${i - 1} and ${i} overlap`)
      }
    }
    await page.screenshot({ path: path.join(OUT, 'wipe-4p.png') })
    console.log('wipe hazard QA:', JSON.stringify({ title: hazardWipe.title, sub: hazardWipe.sub, cards: hazardWipe.cards.map((c) => c.text), hazard: hazardWipe.cards[0]?.hazard, panel: hazardWipe.panel, stats: hazardWipe.stats }))

    // Controlled QA preview of the other causes through the same card renderer
    // (real four-player friendly-fire sequences are impractical to stage).
    await page.evaluate(() => window.__qaWipe.preview([
      { cause: 4, actor: 3, kills: 4, damage: 36 },  // Whiskers caught in Biscuit's Bark (slot 2)
      { cause: 6, actor: 1, kills: 2, damage: 15 },  // Marmalade zapped by Whiskers' Cursed Mirror
      { cause: 5, actor: 3, kills: 1, damage: 8 },   // Biscuit's own Bark
      { cause: 2, actor: 12, kills: 6, damage: 44 }, // Mochi shot down by Griffin
    ]))
    await page.waitForTimeout(400)
    const mixed = await readEnd(page)
    checkWipeLayout(mixed, 'Mixed-cause preview', errors)
    if (mixed.cards.length !== 4) errors.push(`Mixed-cause preview: expected 4 cards, saw ${mixed.cards.length}`)
    else {
      const [bark, mirror, own, griffin] = mixed.cards
      if (!/CAUGHT IN/i.test(bark.text) || !/Biscuit's Bark/.test(bark.text) || !/biscuit\.png/.test(bark.sprite?.img || '') || !/scroll\.png/.test(bark.badge || '')) errors.push(`Mixed-cause preview: Bark card is wrong: ${JSON.stringify(bark)}`)
      if (!/ZAPPED BY/i.test(mirror.text) || !/Whiskers' Cursed Mirror/.test(mirror.text) || !/whiskers\.png/.test(mirror.sprite?.img || '') || !/mirror\.png/.test(mirror.badge || '')) errors.push(`Mixed-cause preview: Cursed Mirror card is wrong: ${JSON.stringify(mirror)}`)
      if (!/CAUGHT IN/i.test(own.text) || !/their own Bark/.test(own.text) || !/biscuit\.png/.test(own.sprite?.img || '') || !/scroll\.png/.test(own.badge || '')) errors.push(`Mixed-cause preview: own-Bark card is wrong: ${JSON.stringify(own)}`)
      if (!/SHOT DOWN BY/i.test(griffin.text) || !/Griffin/.test(griffin.text) || !/griffin\.png/.test(griffin.sprite?.img || '') || griffin.badge) errors.push(`Mixed-cause preview: Griffin card is wrong: ${JSON.stringify(griffin)}`)
      const tops = new Set(mixed.cards.map((c) => Math.round(c.rect.top)))
      if (tops.size !== 1) errors.push(`Mixed-cause preview: four cards should share one row, saw tops ${[...tops]}`)
      for (let i = 1; i < mixed.cards.length; i++) {
        if (mixed.cards[i - 1].rect.right > mixed.cards[i].rect.left) errors.push(`Mixed-cause preview: cards ${i - 1} and ${i} overlap`)
      }
      // Hero idle frames are only 2 at 2.5 fps, so sample a few times.
      const samples = []
      for (let i = 0; i < 6; i++) {
        samples.push(await page.locator('.killer-sprite').evaluateAll((els) => els.map((el) => el.style.backgroundPosition)))
        await page.waitForTimeout(140)
      }
      if (new Set(samples.map((s) => JSON.stringify(s))).size < 2) errors.push(`Mixed-cause preview: hero killer sprites did not animate: ${JSON.stringify(samples)}`)
      console.log('wipe mixed-cause QA:', JSON.stringify({ cards: mixed.cards.map((c) => c.text), sprites: mixed.cards.map((c) => c.sprite?.img), badges: mixed.cards.map((c) => c.badge), animationFrames: new Set(samples.map((s) => JSON.stringify(s))).size }))
    }
    // The wipe screen's "Pick another contract" button still opens the board.
    await page.click('#board-btn')
    await page.waitForSelector('#contract-board:not(.hidden)', { timeout: 5000 })
    if ((await page.locator('.scenario-node').count()) !== 7) errors.push('Pick another contract did not open the seven-pin guild map from the wipe screen')
    console.log('wipe hazard errors:', logs.join(' ; ') || '(none)')
    errors.push(...logs)
    await page.close()
  }

  // 11. Controller-only flow: two Bluetooth-style pads (a WebView-delayed
  //     standard Xbox pad and a non-standard-mapping pad), with no mouse or
  //     keyboard input at all: wake/join, hero select, board, move, fire,
  //     ability while firing, pause nav, wipe, end-screen navigation and rerun.
  {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } })
    const logs = []
    watch(page, logs)
    await patchEmptyRosters(page)
    await page.addInitScript(() => {
      const mk = (index, id, mapping) => ({
        connected: true, index, id, mapping, axes: [0, 0, 0, 0],
        buttons: Array.from({ length: 17 }, () => ({ pressed: false, value: 0, touched: false })),
      })
      window.__pads = [mk(0, 'Xbox Wireless Controller', 'standard'), mk(1, 'Android Bluetooth Pad', '')]
      window.__padVisible = [false, true] // pad 0 appears only on its first press, like Android WebView
      try {
        Object.defineProperty(navigator, 'getGamepads', {
          value: () => window.__pads.filter((p, i) => window.__padVisible[i]),
          configurable: true,
        })
      } catch (e) {}
    })
    await page.route('**/js/main.js*', async (route) => {
      const resp = await route.fetch()
      let body = await resp.text()
      body += `\nwindow.__qaPad = {
        teleport(slot, x, y) { engine.setSpawn(slot, x, y); snap = engine.snapshot(); prev = capturePrev(snap); updateHud(snap); updateMapPrompt(); },
        state() {
          const st = snap ? engine.runStats() : { players: [{ abilitiesUsed: 0 }] };
          return {
            mode, phase: snap ? snap.phase : -1,
            p1x: snap?.players?.[0]?.x, p1y: snap?.players?.[0]?.y,
            p2x: snap?.players?.[1]?.x, p2y: snap?.players?.[1]?.y,
            bullets: snap ? snap.bullets.filter(b => b.owner === 0).length : 0,
            used: st.players[0].abilitiesUsed, cd: snap?.players?.[0]?.abilityCd,
            status: document.getElementById('hud-status')?.textContent || '',
            selected: document.querySelector('.scenario-node.selected')?.dataset.scenario || '',
            mapNodes: document.querySelectorAll('.scenario-node').length,
            ledgerVisible: !document.getElementById('ledger').classList.contains('hidden'),
            ledgerBadges: document.querySelectorAll('#ledger .ach-card').length,
            startVisible: !document.getElementById('start').classList.contains('hidden'),
            aboutVisible: !document.getElementById('about').classList.contains('hidden'),
            lobbyVisible: !document.getElementById('lobby').classList.contains('hidden'),
            menuFocus: document.querySelector('.start-item.pad-focus')?.dataset.menu || '',
            endFocus: document.querySelector('#end .pad-focus')?.innerText || '',
            endHint: !document.getElementById('end-pad-hint')?.classList.contains('hidden'),
            endHintText: document.getElementById('end-pad-hint')?.innerText || '',
            pauseFocus: document.querySelector('#pause .pad-focus')?.innerText || '',
            hudCards: document.querySelectorAll('#hud-top .pcard').length,
            lobby: [...document.querySelectorAll('#lobby-slots .slot')].map(s => s.innerText.replace(/\\n+/g, ' | ')),
            cards: [...document.querySelectorAll('.killer-card')].map(c => c.innerText.replace(/\\n+/g, ' | ')),
          };
        },
      };\n`
      await route.fulfill({ response: resp, body, headers: { ...resp.headers(), 'content-type': 'text/javascript' } })
    })
    await page.goto(BASE, { waitUntil: 'load', timeout: 30000 })
    await page.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 15000 })
    await page.waitForTimeout(250)
    const padState = () => page.evaluate(() => window.__qaPad.state())
    const padPress = async (pad, btn, ms = 120) => {
      await page.evaluate(([pad, btn]) => { window.__pads[pad].buttons[btn] = { pressed: true, value: 1, touched: true } }, [pad, btn])
      await page.waitForTimeout(ms)
      await page.evaluate(([pad, btn]) => { window.__pads[pad].buttons[btn] = { pressed: false, value: 0, touched: false } }, [pad, btn])
      await page.waitForTimeout(100)
    }
    // 11a. The start page opens focused on New Game; the first A press wakes +
    // joins P1 and confirms New Game, landing on hero select. P2 joins with the
    // non-standard pad.
    {
      const s0 = await padState()
      if (!s0.startVisible || s0.lobbyVisible || s0.menuFocus !== 'new') errors.push(`Controller-only: start page is not the initial screen/focus: ${JSON.stringify({ startVisible: s0.startVisible, lobbyVisible: s0.lobbyVisible, menuFocus: s0.menuFocus })}`)
    }
    await page.evaluate(() => {
      window.__padVisible[0] = true
      window.__pads[0].buttons[0] = { pressed: true, value: 1, touched: true }
    })
    await page.waitForTimeout(180)
    await page.evaluate(() => { window.__pads[0].buttons[0] = { pressed: false, value: 0, touched: false } })
    await page.waitForTimeout(150)
    let s = await padState()
    if (s.startVisible || !s.lobbyVisible) errors.push(`Controller-only: first A press did not open hero select from the start page: ${JSON.stringify({ startVisible: s.startVisible, lobbyVisible: s.lobbyVisible })}`)
    if (!/P1 \| Whiskers/.test(s.lobby[0]) || !/Gamepad 1/.test(s.lobby[0])) errors.push(`Controller-only: first press did not join P1 on pad 1: ${s.lobby[0]}`)
    await padPress(1, 0)
    s = await padState()
    if (!/P2 \| Marmalade/.test(s.lobby[1]) || !/Gamepad 2/.test(s.lobby[1])) errors.push(`Controller-only: non-standard pad did not join P2: ${s.lobby[1]}`)
    // 11b. P1 switches hero with D-pad; taking P2's hero swaps the two picks.
    await padPress(0, 15)
    s = await padState()
    if (!/P1 \| Marmalade/.test(s.lobby[0]) || !/P2 \| Whiskers/.test(s.lobby[1])) errors.push(`Controller-only: D-pad hero switch/swap failed: P1=${s.lobby[0].slice(0, 40)} P2=${s.lobby[1].slice(0, 40)}`)
    // 11c. Start opens the map; Y opens the guild ledger and B closes it; D-pad right picks Vault Breaker; A starts.
    await padPress(0, 9)
    await page.waitForSelector('#contract-board:not(.hidden)', { timeout: 5000 })
    await page.waitForTimeout(180)
    s = await padState()
    if (s.selected !== 'relics') errors.push(`Controller-only: map did not open on The Cursed Relics Job: ${s.selected}`)
    if (s.mapNodes !== 7) errors.push(`Controller-only: map has ${s.mapNodes} pins, expected 7`)
    await padPress(0, 3) // Y opens the guild ledger
    s = await padState()
    if (!s.ledgerVisible || s.ledgerBadges !== 13) errors.push(`Controller-only: Y did not open the 13-badge guild ledger: ${JSON.stringify({ visible: s.ledgerVisible, badges: s.ledgerBadges })}`)
    await padPress(0, 1) // B closes the ledger, back to the map
    s = await padState()
    if (s.ledgerVisible || s.selected !== 'relics') errors.push(`Controller-only: B did not close the ledger back to the map: ${JSON.stringify({ visible: s.ledgerVisible, selected: s.selected })}`)
    await padPress(0, 15)
    s = await padState()
    if (s.selected !== 'vault') errors.push(`Controller-only: D-pad right did not select Vault Breaker: ${s.selected}`)
    await padPress(0, 0)
    await page.waitForSelector('#hud:not(.hidden)', { timeout: 10000 })
    await page.waitForTimeout(500)
    s = await padState()
    if (!/MAP 1\/2/.test(s.status) || !/MOONLIT TEMPLE RUINS/.test(s.status)) errors.push(`Controller-only: A did not start Vault Breaker: ${s.status}`)
    if (s.hudCards !== 2) errors.push(`Controller-only: expected 2 HUD player cards, saw ${s.hudCards}`)
    // 11d. Both pads move with the left stick (P2 proves the raw-mapping pad works).
    const startY1 = s.p1y
    const startY2 = s.p2y
    await page.evaluate(() => {
      window.__pads[0].axes = [0, -1, 0, 0]
      window.__pads[1].axes = [0, -1, 0, 0]
    })
    await page.waitForTimeout(450)
    await page.evaluate(() => {
      window.__pads[0].axes = [0, 0, 0, 0]
      window.__pads[1].axes = [0, 0, 0, 0]
    })
    await page.waitForTimeout(150)
    s = await padState()
    if (!(s.p1y < startY1 - 5)) errors.push(`Controller-only: P1 left stick did not move (${startY1} → ${s.p1y})`)
    if (!(s.p2y < startY2 - 5)) errors.push(`Controller-only: raw-mapping pad left stick did not move P2 (${startY2} → ${s.p2y})`)
    const movedY1 = s.p1y
    const movedY2 = s.p2y
    // 11e. RT fires; X triggers the ability while RT is still held.
    await page.evaluate(() => { window.__pads[0].buttons[7] = { pressed: true, value: 1, touched: true } })
    await page.waitForTimeout(280)
    const firing = await padState()
    if (!(firing.bullets > 0)) errors.push(`Controller-only: RT did not fire (bullets ${firing.bullets})`)
    await padPress(0, 2)
    const ability = await padState()
    await page.evaluate(() => { window.__pads[0].buttons[7] = { pressed: false, value: 0, touched: false } })
    await page.waitForTimeout(150)
    if (ability.used !== 1 || !(ability.cd > 0)) errors.push(`Controller-only: X ability while RT was held failed: used=${ability.used} cd=${ability.cd}`)
    // 11f. Pause navigation: D-pad picks Resume/Abandon, A confirms; Start also resumes.
    await padPress(0, 9)
    await page.waitForSelector('#pause:not(.hidden)', { timeout: 3000 })
    await page.waitForTimeout(120)
    s = await padState()
    if (s.pauseFocus !== 'Resume') errors.push(`Controller-only: pause should focus Resume first, saw ${s.pauseFocus || '(none)'}`)
    await padPress(0, 15)
    s = await padState()
    if (s.pauseFocus !== 'Abandon contract') errors.push(`Controller-only: D-pad right should focus Abandon, saw ${s.pauseFocus || '(none)'}`)
    await padPress(0, 14)
    s = await padState()
    if (s.pauseFocus !== 'Resume') errors.push(`Controller-only: D-pad left should return to Resume, saw ${s.pauseFocus || '(none)'}`)
    await padPress(0, 0)
    await page.waitForSelector('#pause', { state: 'hidden', timeout: 3000 })
    if ((await padState()).mode !== 'play') errors.push('Controller-only: A on Resume did not return to play')
    await padPress(0, 9)
    await page.waitForSelector('#pause:not(.hidden)', { timeout: 3000 })
    await page.waitForTimeout(100)
    await padPress(0, 9)
    await page.waitForSelector('#pause', { state: 'hidden', timeout: 3000 })
    // 11g. Real wipe; end screen focuses Run it again; D-pad+A picks another contract; B backs out.
    await page.evaluate(() => { window.__qaPad.teleport(0, 55, 118); window.__qaPad.teleport(1, 55, 118) })
    await page.waitForSelector('#end:not(.hidden)', { timeout: 15000 })
    await page.waitForTimeout(300)
    s = await padState()
    if (s.endFocus !== 'Run it again') errors.push(`Controller-only: wipe should focus Run it again, saw ${s.endFocus || '(none)'}`)
    if (!s.endHint || !/D-pad/.test(s.endHintText) || !/confirm/.test(s.endHintText)) errors.push(`Controller-only: end pad hint is wrong: ${JSON.stringify({ endHint: s.endHint, text: s.endHintText })}`)
    if (s.cards.length !== 2 || !/Marmalade/.test(s.cards[0]) || !/Whiskers/.test(s.cards[1]) || !/CAUGHT ON/.test(s.cards[0])) errors.push(`Controller-only: two-player wipe cards are wrong: ${JSON.stringify(s.cards)}`)
    await padPress(0, 15)
    s = await padState()
    if (s.endFocus !== 'Pick another contract') errors.push(`Controller-only: D-pad right should focus Pick another contract, saw ${s.endFocus || '(none)'}`)
    await padPress(0, 0)
    await page.waitForSelector('#contract-board:not(.hidden)', { timeout: 5000 })
    if ((await page.locator('.scenario-node').count()) !== 7) errors.push('Controller-only: Pick another contract did not open the seven-pin guild map')
    await padPress(0, 1) // B back to lobby
    await page.waitForSelector('#lobby:not(.hidden)', { timeout: 5000 })
    await page.waitForTimeout(150)
    s = await padState()
    if (!/P1 \| Marmalade/.test(s.lobby[0])) errors.push(`Controller-only: B from board should keep the joined lobby: ${s.lobby[0].slice(0, 50)}`)
    // 11h. Start again (pads stay joined); the map remembers the last pin (Vault
    // Breaker), so A starts it directly; wipe; A on default Run it again.
    await padPress(0, 9)
    await page.waitForSelector('#contract-board:not(.hidden)', { timeout: 5000 })
    await page.waitForTimeout(150)
    s = await padState()
    if (s.selected !== 'vault') errors.push(`Controller-only: map did not remember the last pin (vault), saw ${s.selected}`)
    await padPress(0, 0)
    await page.waitForSelector('#hud:not(.hidden)', { timeout: 10000 })
    await page.waitForTimeout(500)
    s = await padState()
    if (!/MAP 1\/2/.test(s.status)) errors.push(`Controller-only: second run did not start on Vault Breaker: ${s.status}`)
    await page.evaluate(() => { window.__qaPad.teleport(0, 55, 118); window.__qaPad.teleport(1, 55, 118) })
    await page.waitForSelector('#end:not(.hidden)', { timeout: 15000 })
    await page.waitForTimeout(300)
    s = await padState()
    if (s.endFocus !== 'Run it again') errors.push(`Controller-only: second wipe focus is ${s.endFocus || '(none)'}`)
    await padPress(0, 0) // A on Run it again
    await page.waitForSelector('#hud:not(.hidden)', { timeout: 10000 })
    await page.waitForTimeout(500)
    s = await padState()
    if (s.mode !== 'play' || !/MAP 1\/2/.test(s.status)) errors.push(`Controller-only: A on Run it again did not restart: ${s.mode} ${s.status}`)
    // 11i. Third wipe; B goes back to the lobby and resets the pads.
    await page.evaluate(() => { window.__qaPad.teleport(0, 55, 118); window.__qaPad.teleport(1, 55, 118) })
    await page.waitForSelector('#end:not(.hidden)', { timeout: 15000 })
    await page.waitForTimeout(300)
    await padPress(0, 1) // B back to lobby
    await page.waitForSelector('#lobby:not(.hidden)', { timeout: 5000 })
    await page.waitForTimeout(150)
    s = await padState()
    if (!/Open seat/.test(s.lobby[0]) || !/Open seat/.test(s.lobby[1])) errors.push(`Controller-only: B from the wipe should return to an open lobby: ${s.lobby[0].slice(0, 50)}`)
    console.log('controller-only QA:', JSON.stringify({ joined: 'P1 Marmalade + P2 Whiskers', moved: `P1 y ${startY1.toFixed(1)}→${movedY1.toFixed(1)}, P2 y ${startY2.toFixed(1)}→${movedY2.toFixed(1)}`, bullets: firing.bullets, ability: { used: ability.used, cd: +ability.cd.toFixed(2) }, pause: 'Resume/Abandon focus + A + Start', wipeCards: 2, endPaths: 'Run again / Pick contract / B lobby' }))
    console.log('controller-only errors:', logs.join(' ; ') || '(none)')
    errors.push(...logs)
    await page.close()
  }

  // 12. Controller test overlay (two profiles, raw-mapping pad, unsupported API)
  //     and the audio-unlock hint for a pad-only start (simulated NotAllowedError).
  {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } })
    const logs = []
    watch(page, logs)
    await page.addInitScript(() => {
      const mk = (index, id, mapping) => ({
        connected: true, index, id, mapping, axes: [0, 0, 0, 0],
        buttons: Array.from({ length: 17 }, () => ({ pressed: false, value: 0, touched: false })),
      })
      window.__pads = [mk(0, 'Xbox Wireless Controller', 'standard'), mk(1, 'Android Bluetooth Pad', '')]
      try { Object.defineProperty(navigator, 'getGamepads', { value: () => window.__pads, configurable: true }) } catch (e) {}
    })
    await page.goto(BASE, { waitUntil: 'load', timeout: 30000 })
    await page.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 15000 })
    await page.waitForTimeout(250)
    await page.click('#pad-test-btn')
    await page.waitForSelector('#pad-test:not(.hidden)', { timeout: 3000 })
    await page.waitForTimeout(220)
    let info = await page.evaluate(() => ({
      summary: document.getElementById('pad-test-summary').innerText,
      body: document.getElementById('pad-test-body').innerText,
    }))
    if (!/Gamepad API is available/.test(info.summary) || !/2 controllers/.test(info.summary)) errors.push(`Controller test: summary is wrong: ${info.summary}`)
    if (!/Xbox Wireless Controller/.test(info.body) || !/Android Bluetooth Pad/.test(info.body) || !/mapping: standard/.test(info.body) || !/mapping: non-standard/.test(info.body)) errors.push(`Controller test: pad list/mapping is wrong: ${info.body.replace(/\n+/g, ' | ').slice(0, 300)}`)
    await page.evaluate(() => {
      const p = window.__pads[0]
      p.buttons[2] = { pressed: true, value: 1, touched: true }
      p.buttons[7] = { pressed: true, value: 1, touched: true }
      p.axes = [0.5, -0.25, 0.75, 0]
    })
    await page.waitForTimeout(220)
    info = await page.evaluate(() => ({
      body: document.getElementById('pad-test-body').innerText.replace(/\n+/g, ' '),
      on: [...document.querySelectorAll('#pad-test-body .pad-grid .on')].map((e) => e.innerText),
    }))
    if (!/Pressed buttons: 2, 7/.test(info.body)) errors.push(`Controller test: pressed buttons not shown: ${info.body.slice(0, 200)}`)
    if (!/Axes: 0\.5, -0\.25, 0\.75, 0/.test(info.body)) errors.push(`Controller test: axes not shown: ${info.body.slice(0, 240)}`)
    if (!info.on.some((x) => /Fire/.test(x)) || !info.on.some((x) => /Ability/.test(x))) errors.push(`Controller test: mapped Fire/Ability not highlighted: ${info.on.join(' / ')}`)
    await page.screenshot({ path: path.join(OUT, 'controller-test.png') })
    // B closes the test even though the pads are not joined.
    await page.evaluate(() => { window.__pads[0].buttons[1] = { pressed: true, value: 1, touched: true } })
    await page.waitForTimeout(160)
    await page.evaluate(() => { window.__pads[0].buttons[1] = { pressed: false, value: 0, touched: false } })
    await page.waitForTimeout(140)
    if (!(await page.evaluate(() => document.getElementById('pad-test').classList.contains('hidden')))) errors.push('Controller test: pad B did not close the overlay')
    // No pads visible yet -> wake instructions.
    await page.evaluate(() => { window.__pads = [] })
    await page.click('#pad-test-btn')
    await page.waitForSelector('#pad-test:not(.hidden)', { timeout: 3000 })
    await page.waitForTimeout(180)
    if (!/Press any button/.test(await page.locator('#pad-test-summary').innerText())) errors.push('Controller test: empty-pad guidance is wrong')
    await page.click('#pad-test-close')
    await page.waitForSelector('#pad-test', { state: 'hidden', timeout: 3000 })
    // No Gamepad API at all -> explicit browser guidance.
    await page.evaluate(() => { try { Object.defineProperty(navigator, 'getGamepads', { value: undefined, configurable: true }) } catch (e) {} })
    await page.click('#pad-test-btn')
    await page.waitForSelector('#pad-test:not(.hidden)', { timeout: 3000 })
    await page.waitForTimeout(180)
    if (!/does not expose the Gamepad API/.test(await page.locator('#pad-test-summary').innerText())) errors.push('Controller test: unsupported-API guidance is wrong')
    await page.click('#pad-test-close')
    console.log('controller test QA:', JSON.stringify({ summary: info.summary?.slice(0, 80), mappedOn: info.on, rawPad: 'Android Bluetooth Pad (non-standard mapping shown)' }))
    console.log('controller test errors:', logs.join(' ; ') || '(none)')
    errors.push(...logs)
    await page.close()
  }

  {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } })
    const logs = []
    watch(page, logs)
    await page.addInitScript(() => {
      window.__pad = {
        connected: true, index: 0, id: 'Bluetooth Pad', mapping: 'standard', axes: [0, 0, 0, 0],
        buttons: Array.from({ length: 17 }, () => ({ pressed: false, value: 0, touched: false })),
      }
      try { Object.defineProperty(navigator, 'getGamepads', { value: () => [window.__pad], configurable: true }) } catch (e) {}
      window.__audioUnlocked = false
      window.__playCalls = 0
      const orig = HTMLMediaElement.prototype.play
      addEventListener('keydown', () => { window.__audioUnlocked = true }, true)
      addEventListener('pointerdown', () => { window.__audioUnlocked = true }, true)
      HTMLMediaElement.prototype.play = function () {
        window.__playCalls++
        if (!window.__audioUnlocked) return Promise.reject(new DOMException('blocked', 'NotAllowedError'))
        return orig.call(this)
      }
    })
    await page.goto(BASE, { waitUntil: 'load', timeout: 30000 })
    await page.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 15000 })
    await page.waitForTimeout(250)
    const tap = async (btn, ms = 110) => {
      await page.evaluate((i) => { window.__pad.buttons[i] = { pressed: true, value: 1, touched: true } }, btn)
      await page.waitForTimeout(ms)
      await page.evaluate((i) => { window.__pad.buttons[i] = { pressed: false, value: 0, touched: false } }, btn)
      await page.waitForTimeout(100)
    }
    // Pad-only join: no user activation, so the attempted SFX is blocked.
    await tap(0)
    await page.waitForTimeout(350)
    let hint = await page.evaluate(() => ({ hidden: document.getElementById('audio-hint').classList.contains('hidden'), text: document.getElementById('audio-hint').innerText }))
    if (hint.hidden || !/blocked/i.test(hint.text)) errors.push(`Audio hint: a pad-only join did not show the blocked-audio hint: ${JSON.stringify(hint)}`)
    // Pad-only start: fight music also blocked; hint stays up.
    await tap(9)
    await page.waitForSelector('#contract-board:not(.hidden)', { timeout: 5000 })
    await page.waitForTimeout(120)
    await tap(0)
    await page.waitForSelector('#hud:not(.hidden)', { timeout: 10000 })
    await page.waitForTimeout(500)
    hint = await page.evaluate(() => ({ hidden: document.getElementById('audio-hint').classList.contains('hidden'), text: document.getElementById('audio-hint').innerText }))
    if (hint.hidden) errors.push('Audio hint: blocked music in play did not keep the hint visible')
    const callsBefore = await page.evaluate(() => window.__playCalls)
    // A remote OK / keyboard key counts as user activation: hint clears and music retries.
    await page.keyboard.press('Shift')
    await page.waitForTimeout(350)
    const after = await page.evaluate(() => ({ hidden: document.getElementById('audio-hint').classList.contains('hidden'), calls: window.__playCalls }))
    if (!after.hidden) errors.push('Audio hint: hint did not clear after a key press')
    if (!(after.calls > callsBefore)) errors.push(`Audio hint: music was not retried after unlock (${callsBefore} → ${after.calls})`)
    console.log('audio hint QA:', JSON.stringify({ showedOnPadJoin: true, stayedWhileBlocked: true, clearedOnKey: after.hidden, playCalls: `${callsBefore} → ${after.calls}` }))
    console.log('audio hint errors:', logs.join(' ; ') || '(none)')
    errors.push(...logs)
    await page.close()
  }

  // 13. Legacy save migration and a real achievement-gated unlock: pick up both
  //     cursed relics in one sweep to earn Curse Collector and open Guild Gauntlet.
  {
    // 13a. v0.8.x purse/cleared keys migrate once into the v0.9 profile.
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } })
    const logs = []
    watch(page, logs)
    await page.addInitScript(() => {
      localStorage.setItem('pawbone.guild-purse.v1', '120')
      localStorage.setItem('pawbone.contracts-cleared.v1', JSON.stringify({ sweep: 1, relics: 2 }))
    })
    await page.goto(BASE, { waitUntil: 'load', timeout: 30000 })
    await page.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 15000 })
    await page.waitForTimeout(350)
    const migrated = await page.evaluate(() => {
      const p = JSON.parse(localStorage.getItem('pawbone.profile.v1') || 'null')
      return {
        saved: !!p,
        purse: p?.purse,
        cleared: p?.cleared,
        badges: Object.keys(p?.achievements || {}).sort(),
        wins: p?.stats?.wins,
        runs: p?.stats?.runs,
        maps: p?.stats?.mapsCleared,
        bosses: Object.keys(p?.stats?.bosses || {}).sort(),
        recent: p?.recent?.length,
      }
    })
    if (!migrated.saved || migrated.purse !== 120 || migrated.cleared?.sweep !== 1 || migrated.cleared?.relics !== 2) errors.push(`Legacy purse/clears did not migrate: ${JSON.stringify(migrated)}`)
    if (migrated.wins !== 3 || migrated.runs !== 3 || migrated.maps !== 10 || migrated.bosses.length !== 5) errors.push(`Legacy inferred stats are wrong: ${JSON.stringify(migrated)}`)
    if (migrated.badges.join(',') !== 'boss-hunter,first-win,full-job,glade-sweeper') errors.push(`Legacy inferred badges are wrong: ${migrated.badges.join(', ')}`)
    if (migrated.recent !== 0) errors.push(`Legacy migration should not invent recent runs: ${migrated.recent}`)
    const migratedStart = await page.evaluate(() => ({
      profile: document.getElementById('start-profile').innerText.replace(/\n+/g, ' | '),
      note: document.getElementById('menu-new-note').innerText,
      unlocks: document.getElementById('menu-unlocks-note').innerText,
      copy: document.getElementById('start').innerText.replace(/\n+/g, ' | '),
    }))
    if (!/Reliable Paws/.test(migratedStart.profile) || !/3 wins/.test(migratedStart.profile) || !/progress saved/.test(migratedStart.profile)) errors.push(`Start page profile is wrong after migration: ${migratedStart.profile}`)
    if (!/Continue your saved guild/.test(migratedStart.note)) errors.push(`Migrated start page should continue the saved guild: ${migratedStart.note}`)
    if (!/4\/13 badges/.test(migratedStart.unlocks) || !/5\/7 routes open/.test(migratedStart.unlocks)) errors.push(`Migrated start page Unlocks note is wrong: ${migratedStart.unlocks}`)
    await enterHeroSelect(page)
    await page.click('#join-kbm')
    await page.waitForTimeout(150)
    await openGuildMap(page)
    await page.waitForTimeout(280)
    const migratedMeta = (await page.locator('#contract-meta').innerText()).replace(/\n+/g, ' | ')
    const migratedNodes = Object.fromEntries(await page.evaluate(() => [...document.querySelectorAll('.scenario-node')].map((n) => [n.dataset.scenario, { text: n.innerText.replace(/\n+/g, ' | '), locked: n.classList.contains('locked') }])))
    if (!/120 coins/.test(migratedMeta) || !/Reliable Paws/.test(migratedMeta) || !/4\/13 badges/.test(migratedMeta) || !/5\/7 routes open/.test(migratedMeta)) errors.push(`Migrated map profile card is wrong: ${migratedMeta}`)
    if (!/CLEARED ×1/.test(migratedNodes.sweep.text) || !/CLEARED ×2/.test(migratedNodes.relics.text)) errors.push(`Migrated route clear counts are wrong: ${JSON.stringify(migratedNodes.sweep)} / ${JSON.stringify(migratedNodes.relics)}`)
    if (migratedNodes.skirmish.locked || migratedNodes.descent.locked) errors.push('Migrated clears did not unlock Sunscorch Skirmish and The Long Descent')
    if (!migratedNodes.gauntlet.locked || !migratedNodes['guild-gauntlet'].locked) errors.push('Migrated profile should still lock Ruins Gauntlet and Guild Gauntlet')
    // Reload must keep the migrated values (no double-counted wins).
    await page.reload({ waitUntil: 'load', timeout: 30000 })
    await page.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 15000 })
    await page.waitForTimeout(300)
    const afterReload = await page.evaluate(() => {
      const p = JSON.parse(localStorage.getItem('pawbone.profile.v1') || 'null')
      return { wins: p?.stats?.wins, purse: p?.purse, maps: p?.stats?.mapsCleared }
    })
    if (afterReload.wins !== 3 || afterReload.purse !== 120 || afterReload.maps !== 10) errors.push(`Reloading re-ran or lost the legacy migration: ${JSON.stringify(afterReload)}`)
    // Marking Curse Collector earned opens the achievement-gated pin (the real
    // pickup path for that badge is exercised in 13b below).
    await page.evaluate(() => {
      const p = JSON.parse(localStorage.getItem('pawbone.profile.v1'))
      p.achievements['curse-collector'] = Date.now()
      localStorage.setItem('pawbone.profile.v1', JSON.stringify(p))
    })
    await page.reload({ waitUntil: 'load', timeout: 30000 })
    await page.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 15000 })
    await page.waitForTimeout(300)
    await enterHeroSelect(page)
    await page.click('#join-kbm')
    await page.waitForTimeout(150)
    await openGuildMap(page)
    await page.waitForTimeout(280)
    const gatedMeta = (await page.locator('#contract-meta').innerText()).replace(/\n+/g, ' | ')
    const gatedNode = await page.locator('.scenario-node[data-scenario="guild-gauntlet"]').innerText()
    if (!/5\/13 badges/.test(gatedMeta) || !/6\/7 routes open/.test(gatedMeta)) errors.push(`Curse Collector did not update the map counts: ${gatedMeta}`)
    if (!/OPEN/.test(gatedNode) || /LOCKED/.test(gatedNode)) errors.push(`Curse Collector did not unlock Guild Gauntlet: ${gatedNode.replace(/\n+/g, ' | ')}`)
    await page.click('.scenario-node[data-scenario="guild-gauntlet"]')
    await page.waitForTimeout(180)
    const gatedDetail = (await page.locator('#scenario-detail').innerText()).replace(/\n+/g, ' | ')
    if (!/Guild Gauntlet/.test(gatedDetail) || !/Field advance: \+15 starting coins/.test(gatedDetail) || /Reinforcements/.test(gatedDetail) || !/Take contract/.test(gatedDetail)) errors.push(`Guild Gauntlet dossier is wrong after unlock: ${gatedDetail.slice(0, 360)}`)
    console.log('legacy migration QA:', JSON.stringify({ migrated, afterReload, meta: migratedMeta, gated: { meta: gatedMeta, node: gatedNode.replace(/\n+/g, ' | ') } }))
    console.log('legacy errors:', logs.join(' ; ') || '(none)')
    errors.push(...logs)
    await page.close()
  }

  {
    // 13b. Real both-curses run: pick up Haunted Pan Flute + Cursed Mirror in
    //     Mosslight Sweep (QA places both at the native spawn), close the
    //     contract and earn Curse Collector -> Guild Gauntlet opens.
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } })
    const logs = []
    watch(page, logs)
    await patchEmptyRosters(page)
    await page.route('**/assets/rooms/rooms.json*', async (route) => {
      const resp = await route.fetch()
      const data = await resp.json()
      const f1 = data.floors.find((f) => f.id === 1)
      f1.pickupSpawns = [[140, 139], [151, 140]]
      await route.fulfill({ response: resp, body: JSON.stringify(data), headers: { ...resp.headers(), 'content-type': 'application/json' } })
    })
    await page.goto(BASE, { waitUntil: 'load', timeout: 30000 })
    await page.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 15000 })
    await enterHeroSelect(page)
    await page.click('#join-kbm')
    await page.waitForTimeout(150)
    await openGuildMap(page)
    await takeScenario(page, 'sweep', 600)
    // Curse pickups live in the guardian room (ROOM 2/2), so take the empty
    // skirmish room's right-hand guardian door first (the left is the side room).
    await page.keyboard.down('KeyD')
    let cursesGuardian = ''
    for (let i = 0; i < 120 && !cursesGuardian; i++) {
      await page.waitForTimeout(50)
      const t = await page.locator('#hud-status').innerText()
      if (/MAP 1\/2/.test(t) && /ROOM 2\/2/.test(t)) cursesGuardian = t
    }
    await page.keyboard.up('KeyD')
    if (!cursesGuardian) errors.push('Both-curses QA: walking right did not reach map 1 room 2/2')
    await page.waitForTimeout(350)
    const firstPrompt = await page.locator('#map-prompt').innerText().catch(() => '')
    if (!/Haunted Pan Flute/.test(firstPrompt) || !/SPACE \/ Y/.test(firstPrompt)) errors.push(`Both-curses QA: the first curse prompt is missing: ${firstPrompt}`)
    await page.keyboard.press('Space')
    await page.waitForTimeout(350)
    const oneCurse = await page.evaluate(() => ({
      prompt: document.getElementById('map-prompt')?.innerText || '',
      curses: [...document.querySelectorAll('#hud-top .pcard[data-slot="0"] .curse b')].map((e) => e.innerText),
      toast: document.getElementById('toast')?.innerText || '',
    }))
    if (oneCurse.curses.join(',') !== 'Haunted Pan Flute' || !/Cursed Mirror/.test(oneCurse.prompt)) errors.push(`Both-curses QA: first pickup went wrong: ${JSON.stringify(oneCurse)}`)
    await page.keyboard.press('Space')
    await page.waitForTimeout(450)
    const twoCurses = await page.evaluate(() => ({
      curses: [...document.querySelectorAll('#hud-top .pcard[data-slot="0"] .curse b')].map((e) => e.innerText),
      toast: document.getElementById('toast')?.innerText || '',
      prompt: document.getElementById('map-prompt')?.innerText || '',
    }))
    if (twoCurses.curses.join(',') !== 'Haunted Pan Flute,Cursed Mirror') errors.push(`Both-curses QA: the second curse was not picked up: ${JSON.stringify(twoCurses)}`)
    // Close the two-map sweep through the right-hand doors.
    await page.keyboard.down('KeyD')
    let cursesMap2 = ''
    for (let i = 0; i < 100 && !cursesMap2; i++) {
      await page.waitForTimeout(50)
      const t = await page.locator('#hud-status').innerText()
      if (/MAP 2\/2/.test(t)) cursesMap2 = t
    }
    await page.keyboard.up('KeyD')
    if (!cursesMap2) errors.push('Both-curses QA: walking right did not reach map 2/2')
    await page.waitForTimeout(1200)
    await page.keyboard.down('KeyD')
    let cursesEnded = false
    for (let i = 0; i < 140 && !cursesEnded; i++) {
      await page.waitForTimeout(50)
      cursesEnded = await page.locator('#end').isVisible().catch(() => false)
    }
    await page.keyboard.up('KeyD')
    if (!cursesEnded) {
      errors.push('Both-curses QA: stepping through the final door did not end the sweep')
    } else {
      await page.waitForTimeout(450)
      const endInfo = await page.evaluate(() => {
        const el = document.getElementById('end-unlocks')
        const panel = document.getElementById('end-panel')
        const pr = panel.getBoundingClientRect()
        const p = JSON.parse(localStorage.getItem('pawbone.profile.v1') || 'null')
        const kpiText = [...document.querySelectorAll('#end-stats > div, #end-killers .killer-card')].map((e) => e.innerText).join(' ')
        return {
          end: document.getElementById('end').innerText.replace(/\n+/g, ' | '),
          unlocksHidden: el.classList.contains('hidden'),
          unlockChips: [...el.querySelectorAll('.unlock-chip')].map((c) => c.innerText),
          aliveCards: document.querySelectorAll('#end-killers .killer-card').length,
          legacyKpi: /HOW FAR THEY GOT|TIME PLAYED|ENEMIES KILLED|CURSES PICKED UP|WEAPONS BOUGHT|DAMAGE DEALT|MOST ENEMIES BONKED|CURSEDEST|BIGGEST SPENDER|MOST DOWNED|FULL HOUSE/i.test(kpiText),
          panel: { top: +pr.top.toFixed(1), bottom: +pr.bottom.toFixed(1), scrollH: panel.scrollHeight, clientH: panel.clientHeight },
          profile: {
            purse: p?.purse, wins: p?.stats?.wins, cleared: p?.cleared,
            badges: Object.keys(p?.achievements || {}).sort(), curses: p?.stats?.cursesPicked, bosses: Object.keys(p?.stats?.bosses || {}).sort(),
          },
        }
      })
      if (!/CONTRACT CLOSED/.test(endInfo.end) || !/Mosslight Sweep closed\. \+40 coins/.test(endInfo.end)) errors.push(`Both-curses QA: win report is wrong: ${endInfo.end.slice(0, 260)}`)
      if (endInfo.aliveCards !== 1 || endInfo.legacyKpi) errors.push(`Both-curses QA: win report should have one animated hero card and no legacy KPI grids/trivia: ${JSON.stringify({ cards: endInfo.aliveCards, legacyKpi: endInfo.legacyKpi })}`)
      if (endInfo.unlocksHidden || !endInfo.unlockChips.includes('Curse Collector')) errors.push(`Both-curses QA: Curse Collector was not announced on the end report: ${endInfo.unlockChips.join(', ')}`)
      if (!endInfo.unlockChips.includes('Guild Gauntlet') || !endInfo.unlockChips.includes('Sunscorch Skirmish')) errors.push(`Both-curses QA: unlocked routes are missing from the end report: ${endInfo.unlockChips.join(', ')}`)
      if (!(endInfo.panel.top >= 0 && endInfo.panel.bottom <= 720)) errors.push(`Both-curses QA: win report with 4 badges + 2 routes does not fit 1280x720: ${JSON.stringify(endInfo.panel)}`)
      if (endInfo.panel.scrollH > endInfo.panel.clientH + 1) errors.push(`Both-curses QA: win report with unlocks needs to scroll: ${endInfo.panel.scrollH} > ${endInfo.panel.clientH}`)
      if (!endInfo.profile.badges.includes('curse-collector') || !endInfo.profile.badges.includes('first-win') || !endInfo.profile.badges.includes('glade-sweeper')) errors.push(`Both-curses QA: profile badges are wrong: ${endInfo.profile.badges.join(', ')}`)
      if (endInfo.profile.cleared?.sweep !== 1 || endInfo.profile.purse !== 40 || endInfo.profile.curses !== 2) errors.push(`Both-curses QA: profile stats are wrong: ${JSON.stringify(endInfo.profile)}`)
      // From the end report, the map shows Guild Gauntlet open and its ledger card earned.
      await page.click('#board-btn')
      await page.waitForSelector('#contract-board:not(.hidden)', { timeout: 5000 })
      await page.waitForTimeout(300)
      const mapAfter = await page.evaluate(() => ({
        meta: document.getElementById('contract-meta').innerText.replace(/\n+/g, ' | '),
        nodes: Object.fromEntries([...document.querySelectorAll('.scenario-node')].map((n) => [n.dataset.scenario, { text: n.innerText.replace(/\n+/g, ' | '), locked: n.classList.contains('locked') }])),
      }))
      if (/LOCKED/.test(mapAfter.nodes['guild-gauntlet'].text) || !/OPEN/.test(mapAfter.nodes['guild-gauntlet'].text)) errors.push(`Both-curses QA: Guild Gauntlet is not open on the map: ${mapAfter.nodes['guild-gauntlet'].text}`)
      if (!/5\/7 routes open/.test(mapAfter.meta) || !/4\/13 badges/.test(mapAfter.meta)) errors.push(`Both-curses QA: map meta is wrong after the both-curses win: ${mapAfter.meta}`)
      await page.keyboard.press('KeyL')
      await page.waitForTimeout(320)
      const ledgerBadges = await page.evaluate(() => [...document.querySelectorAll('#ledger .ach-card.unlocked')].map((e) => e.dataset.achievement))
      if (!ledgerBadges.includes('curse-collector') || ledgerBadges.length !== 4) errors.push(`Both-curses QA: ledger unlocked badges are wrong: ${ledgerBadges.join(', ')}`)
      console.log('both-curses QA:', JSON.stringify({ curses: twoCurses.curses, unlockChips: endInfo.unlockChips, panel: endInfo.panel, profile: endInfo.profile, mapMeta: mapAfter.meta, ledgerBadges }))
    }
    console.log('both-curses errors:', logs.join(' ; ') || '(none)')
    errors.push(...logs)
    await page.close()
  }

  // 14. Multi-phase boss fights: the five guardians, their phase banners, the
  //     boss HUD/pips, telegraph warnings, phase-form art and screenshot set.
  {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } })
    const logs = []
    watch(page, logs)
    const art = new Map()
    page.on('response', (r) => {
      if (/\/assets\/enemies\/pw\/[a-z_]+\.png/.test(r.url())) art.set(r.url().split('/').pop(), r.status())
    })
    await page.goto(BASE + '?demo=1', { waitUntil: 'load', timeout: 60000 })
    await page.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 })
    const bossNames = { 13: 'King Slime', 9: 'Kitsune', 10: 'Basilisk', 11: 'Owlbear', 12: 'Griffin' }
    const targetPhase = { 13: 'II', 9: 'II', 10: 'II', 11: 'II', 12: 'III' }
    const targetFiles = {
      13: 'boss-king-slime.png', 9: 'boss-kitsune.png', 10: 'boss-basilisk.png',
      11: 'boss-owlbear.png', 12: 'boss-griffin.png',
    }
    const targetWarn = {
      13: /^SLAM/, 9: /^BLINK/, 10: /^GAZE/, 11: /^SLAM|^CHARGE|^RAMPAGE/, 12: /^LIGHTNING|^DIVE/,
    }
    const seenPhases = new Set()
    const seenHudNames = new Set()
    const seenBanners = new Set()
    const seenWarns = new Set()
    const shots = new Set()
    let bossHudFound = false
    let hudFit = true
    let toastOverlap = false
    let toastChecks = 0
    let promptOverlap = false
    let promptChecks = 0
    let pipMismatch = ''
    let endText = ''
    const vaultRooms = {}
    const start = Date.now()
    while (Date.now() - start < 120000) {
      const info = await page.evaluate(() => {
        const stage = document.getElementById('stage').getBoundingClientRect()
        const hudEl = document.getElementById('boss-hud')
        const hudRect = hudEl.getBoundingClientRect()
        const rows = [...document.querySelectorAll('#boss-hud .boss-row')].map((r) => {
          const nameEl = r.querySelector('.boss-name')
          const barEl = r.querySelector('.boss-bar')
          const rowRect = r.getBoundingClientRect()
          const nameRect = nameEl ? nameEl.getBoundingClientRect() : null
          const barRect = barEl ? barEl.getBoundingClientRect() : null
          return {
            kind: r.getAttribute('data-kind'),
            name: nameEl?.textContent || '',
            nameCount: r.querySelectorAll('.boss-name').length,
            nameFont: nameEl ? parseFloat(getComputedStyle(nameEl).fontSize) : 0,
            nameCenter: nameRect ? (nameRect.left + nameRect.right) / 2 : 0,
            nameTop: nameRect ? nameRect.top : 0,
            nameBottom: nameRect ? nameRect.bottom : 0,
            rowCenter: (rowRect.left + rowRect.right) / 2,
            rowTop: rowRect.top,
            barWidth: barRect ? barRect.width : 0,
            barHeight: barRect ? barRect.height : 0,
            barTop: barRect ? barRect.top : 0,
            phaseText: r.querySelector('.boss-phase')?.textContent || '',
            phase: ((r.querySelector('.boss-phase')?.textContent || '').match(/PHASE ([IVX]+)/) || [])[1] || '',
            warn: r.querySelector('.boss-warn')?.textContent || '',
            urgent: r.querySelector('.boss-warn')?.classList.contains('urgent') || false,
            pips: r.querySelectorAll('.boss-pips i').length,
            pct: r.querySelector('.boss-fill')?.style.width || '',
          }
        })
        const bannerEl = document.querySelector('#boss-banner:not(.hidden)')
        const banner = bannerEl ? {
          title: bannerEl.querySelector('.boss-banner-title')?.textContent || '',
          kicker: bannerEl.querySelector('.boss-banner-kicker')?.textContent || '',
          intro: bannerEl.classList.contains('intro'),
          rect: bannerEl.getBoundingClientRect().toJSON(),
        } : null
        const toastEl = document.querySelector('#toast:not(.hidden)')
        const toastRect = toastEl ? toastEl.getBoundingClientRect().toJSON() : null
        const promptEl = document.querySelector('#map-prompt:not(.hidden)')
        const promptRect = promptEl ? promptEl.getBoundingClientRect().toJSON() : null
        const bottomEl = document.getElementById('hud-bottom')
        const bottomRect = bottomEl.getBoundingClientRect().toJSON()
        const stageEl = document.getElementById('stage')
        return {
          rows, banner, toastRect, promptRect,
          stage: { top: stage.top, bottom: stage.bottom, left: stage.left, right: stage.right },
          bossHud: { top: hudRect.top, bottom: hudRect.bottom, left: hudRect.left, right: hudRect.right },
          bottomTop: bottomRect.top,
          bossFight: document.getElementById('hud').classList.contains('boss-fight'),
          mapPromptBottom: getComputedStyle(document.getElementById('map-prompt')).bottom,
          end: !document.getElementById('end')?.classList.contains('hidden'),
          endText: document.getElementById('end')?.innerText || '',
          status: document.getElementById('hud-status')?.textContent || '',
        }
      })
      if (info.end) { endText = info.endText.replace(/\n+/g, ' | '); break }
      if (/MAP 4\/4/.test(info.status)) {
        if (/ROOM 1\/2/.test(info.status)) vaultRooms.room1 = info.status
        if (/ROOM 2\/2/.test(info.status)) vaultRooms.room2 = info.status
      }
      if (info.rows.length) {
        bossHudFound = true
        if (!(info.bossHud.top >= 0 && info.bossHud.bottom <= info.bottomTop + 1 && info.bossHud.left >= 0 && info.bossHud.right <= 1280)) {
          hudFit = false
          errors.push(`Boss HUD overlaps the bottom band or leaves the stage: ${JSON.stringify({ hud: info.bossHud, bottomTop: info.bottomTop })}`)
        }
        if (info.bossFight && info.mapPromptBottom !== '228px') {
          promptOverlap = true
          errors.push(`Boss fight should lift the map prompt above the HUD, computed bottom: ${info.mapPromptBottom}`)
        }
      }
      if (info.banner && info.toastRect) {
        toastChecks++
        if (info.toastRect.top < info.banner.rect.bottom - 1) {
          toastOverlap = true
          errors.push(`Toast overlaps the boss banner: toast top ${info.toastRect.top.toFixed(1)}, banner bottom ${info.banner.rect.bottom.toFixed(1)}`)
        }
      }
      if (info.promptRect && info.rows.length) {
        promptChecks++
        if (info.promptRect.bottom > info.bossHud.top + 1) {
          promptOverlap = true
          errors.push(`Map prompt overlaps the boss HUD: prompt bottom ${info.promptRect.bottom.toFixed(1)}, hud top ${info.bossHud.top.toFixed(1)}`)
        }
      }
      if (info.banner) {
        seenBanners.add(`${info.banner.kicker}|${info.banner.title}`)
        if (!info.banner.intro && !shots.has('boss-phase-banner.png') && /Hound of Cinders|Tempest Wing|Cataclysm/.test(info.banner.title)) {
          shots.add('boss-phase-banner.png')
          await page.screenshot({ path: path.join(OUT, 'boss-phase-banner.png') })
        }
      }
      for (const r of info.rows) {
        seenPhases.add(`${r.kind}:${r.phase}`)
        seenHudNames.add(r.name)
        if (r.warn && r.urgent) seenWarns.add(r.warn)
        // Gungeon-style HUD: one large centred name directly above a long bar.
        const duoRow = info.rows.length > 1
        if (r.nameCount !== 1 || !r.name) errors.push(`Boss row should have exactly one visible name: ${JSON.stringify(r)}`)
        if (r.nameFont < (duoRow ? 19 : 28)) errors.push(`Boss name "${r.name}" is too small to read (${r.nameFont}px)`)
        if (Math.abs(r.nameCenter - r.rowCenter) > 6) errors.push(`Boss name "${r.name}" is not centred above its bar (name ${r.nameCenter.toFixed(1)}, row ${r.rowCenter.toFixed(1)})`)
        if (!(r.nameBottom <= r.barTop + 1 && r.nameTop >= r.rowTop - 1)) errors.push(`Boss name "${r.name}" should sit directly above its bar (name ${r.nameTop.toFixed(1)}-${r.nameBottom.toFixed(1)}, bar top ${r.barTop.toFixed(1)})`)
        if (r.barWidth < 640 || r.barHeight < (duoRow ? 10 : 13)) errors.push(`Boss "${r.name}" bar should be long and readable (${r.barWidth.toFixed(1)}x${r.barHeight.toFixed(1)})`)
        const expectedPips = r.kind === '12' ? 3 : 2
        if (r.pips !== expectedPips) pipMismatch = `${r.name} has ${r.pips} pips, expected ${expectedPips}`
        // Clean phase-form screenshots for the gallery: phase II/III + a live telegraph.
        const file = targetFiles[r.kind]
        if (file && r.phase === targetPhase[r.kind] && r.urgent && targetWarn[r.kind].test(r.warn) && !shots.has(file)) {
          // Capture the phase opening card once; then hide the banner so the form art reads clean.
          if (!shots.has('boss-phase-banner.png')) {
            shots.add('boss-phase-banner.png')
            await page.screenshot({ path: path.join(OUT, 'boss-phase-banner.png') })
          }
          shots.add(file)
          await page.evaluate(() => {
            const el = document.getElementById('boss-banner')
            if (el) { el.classList.add('hidden'); el.classList.remove('show') }
            document.getElementById('stage')?.classList.remove('boss-banner-open')
          })
          await page.waitForTimeout(80)
          await page.screenshot({ path: path.join(OUT, file) })
        }
      }
      await page.waitForTimeout(30)
    }
    if (!endText) errors.push('Boss QA: demo did not reach the end report in time')
    if (!/CONTRACT CLOSED/.test(endText) || !/4\/4/.test(endText) || !/17\s*\|\s*ENEMIES DEFEATED/.test(endText)) {
      errors.push(`Boss QA: the demo should clear 4/4 with 17 enemies (12 skirmish + 5 guardians), got: ${endText.slice(0, 220)}`)
    }
    for (const name of Object.values(bossNames)) {
      if (!seenHudNames.has(name)) errors.push(`Boss QA: HUD never showed ${name}`)
      if (![...seenBanners].some((b) => b.toUpperCase().includes(name.toUpperCase()))) errors.push(`Boss QA: no banner named ${name}`)
    }
    const expectedPhases = ['13:I', '13:II', '9:I', '9:II', '10:I', '10:II', '11:I', '11:II', '12:I', '12:II', '12:III']
    for (const p of expectedPhases) if (!seenPhases.has(p)) errors.push(`Boss QA: never saw boss phase ${p} (saw ${[...seenPhases].sort().join(' ')})`)
    for (const title of ['Crowned Glob', 'Royal Meltdown', 'Pale Trickster', 'Nine-Tail Ascendant', 'Stone Gaze', 'Gaze of Ruin', 'Hound of Cinders', 'Tempest Wing', 'Cataclysm']) {
      if (![...seenBanners].some((b) => b.endsWith('|' + title))) errors.push(`Boss QA: phase banner "${title}" was not shown`)
    }
    if (!vaultRooms.room1 || !vaultRooms.room2) errors.push(`Boss QA: the sequential vault should show ROOM 1/2 (Owlbear) then ROOM 2/2 (Griffin), saw ${JSON.stringify(vaultRooms)}`)
    for (const warn of ['SLAM — LEAVE THE RING', 'BLINK — MIND THE RING', 'GAZE — LEAVE THE CONE', 'CHARGE — LEAVE THE LANE', 'DIVE — LEAVE THE LANE', 'LIGHTNING — LEAVE THE CIRCLE']) {
      if (!seenWarns.has(warn)) errors.push(`Boss QA: warning "${warn}" was not shown`)
    }
    if (pipMismatch) errors.push(`Boss QA: phase pips mismatch: ${pipMismatch}`)
    for (const file of ['kitsune.png', 'wisp.png', 'basilisk.png', 'wyrm.png', 'owlbear.png', 'hellhound.png', 'griffin.png', 'dire_bat.png', 'phoenix.png', 'slime.png', 'king_slime.png']) {
      if (art.get(file) !== 200) errors.push(`Boss QA: phase/boss art ${file} was not requested successfully (${art.get(file) || 'missing'})`)
    }
    for (const file of ['boss-king-slime.png', 'boss-kitsune.png', 'boss-basilisk.png', 'boss-owlbear.png', 'boss-griffin.png', 'boss-phase-banner.png']) {
      if (!shots.has(file)) errors.push(`Boss QA: missing gallery screenshot ${file}`)
    }
    console.log('boss QA:', JSON.stringify({
      bosses: [...seenHudNames].sort(), phases: [...seenPhases].sort(), banners: seenBanners.size,
      warnings: [...seenWarns], art: Object.fromEntries([...art.entries()].sort()),
      screenshots: [...shots].sort(), hudFit, toastChecks, promptChecks, toastOverlap, promptOverlap,
      end: endText.slice(0, 140),
    }))
    console.log('boss errors:', logs.join(' ; ') || '(none)')
    errors.push(...logs)
    await page.close()
  }

  // 14b. Win report card states: a real seeded run (seed 58 in v0.19.0) where
  // one hero goes down and gets back up, one hero is still down when the contract
  // closes, and two never went down. The animated sprites must be the actual
  // killer/hero sheets.
  {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } })
    const logs = []
    watch(page, logs)
    await page.goto(BASE + '?demo=1&seed=58', { waitUntil: 'load', timeout: 60000 })
    await page.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 })
    await page.waitForSelector('#end:not(.hidden)', { timeout: 90000 })
    await page.waitForTimeout(600)
    const seededEnd = await readEnd(page)
    checkWinLayout(seededEnd, 'Seeded win', errors, 4)
    const states = new Set(seededEnd.cards.map((c) => c.state))
    for (const state of ['revived', 'fell', 'never-down']) {
      if (!states.has(state)) errors.push(`Seeded win: missing the ${state} card state (saw ${[...states].join(', ')})`)
    }
    const revived = seededEnd.cards.find((c) => c.state === 'revived')
    if (revived) {
      if (!/WENT DOWN 1× AND GOT BACK UP/i.test(revived.text)) errors.push(`Seeded win: revived card should say the hero got back up: ${revived.text}`)
      if (!/SHOT DOWN BY/i.test(revived.text) || !/Kitsune/i.test(revived.text)) errors.push(`Seeded win: revived card should name the real killer: ${revived.text}`)
      if (!/kitsune\.png/.test(revived.sprite?.img || '')) errors.push(`Seeded win: Kitsune revived card should animate the Kitsune sheet: ${JSON.stringify(revived.sprite)}`)
      if (revived.badge) errors.push(`Seeded win: Kitsune revived card should have no item badge: ${revived.badge}`)
    }
    const fell = seededEnd.cards.find((c) => c.state === 'fell')
    if (fell) {
      if (!/FELL/.test(fell.text) || !/CAUGHT IN/i.test(fell.text) || !/their own Bark/i.test(fell.text) || !/Fell on map 4\/4/.test(fell.text)) errors.push(`Seeded win: fallen card text is wrong: ${fell.text}`)
      if (!/biscuit\.png/.test(fell.sprite?.img || '')) errors.push(`Seeded win: fallen card should animate Biscuit's own sheet: ${JSON.stringify(fell.sprite)}`)
      if (!/scroll\.png/.test(fell.badge || '')) errors.push(`Seeded win: own-Bark card should carry the Bark badge: ${fell.badge}`)
    }
    for (const c of seededEnd.cards.filter((c) => c.state === 'never-down')) {
      if (!/STILL STANDING/i.test(c.text) || !/Never went down/i.test(c.text)) errors.push(`Seeded win: never-down card text is wrong: ${c.text}`)
      if (!/assets\/heroes\//.test(c.sprite?.img || '')) errors.push(`Seeded win: never-down card should animate the hero's idle loop: ${JSON.stringify(c.sprite)}`)
    }
    const a0 = await page.locator('#end-killers .killer-sprite').evaluateAll((els) => els.map((e) => e.style.backgroundPosition))
    await page.waitForTimeout(450)
    const a1 = await page.locator('#end-killers .killer-sprite').evaluateAll((els) => els.map((e) => e.style.backgroundPosition))
    if (JSON.stringify(a0) === JSON.stringify(a1)) errors.push(`Seeded win: killer/hero sprites did not animate: ${JSON.stringify(a0)}`)
    await page.screenshot({ path: path.join(OUT, 'end-killers.png') })
    console.log('win card states QA:', JSON.stringify({ cards: seededEnd.cards.map((c) => `${c.slot}:${c.state}:${c.text.split(' | ').slice(2, 5).join(' / ')}`), states: [...states], sprites: [...new Set(seededEnd.cards.map((c) => c.sprite?.img || c.hazard?.img))], animation: `${a0.join(',')} → ${a1.join(',')}` }))
    console.log('win card states errors:', logs.join(' ; ') || '(none)')
    errors.push(...logs)
    await page.close()
  }

  // 15. Optional side room + camp detour (v0.19.0): the cleared skirmish room
  //     offers left SIDE (treasure/elite) or right guardian; the side room's
  //     left door enters The Fence's camp, whose north gate exits into the
  //     guardian room. All main rosters are emptied for QA; the real route,
  //     door, camp, stock and prompt code runs.
  {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } })
    const logs = []
    watch(page, logs)
    await patchEmptyRosters(page)
    await page.route('**/js/main.js*', async (route) => {
      const resp = await route.fetch()
      let body = await resp.text()
      body += `\nwindow.__qaSide = {
        teleport(slot, x, y) { engine.setSpawn(slot, x, y); snap = engine.snapshot(); prev = capturePrev(snap); updateHud(snap); updateMapPrompt(); },
        state() {
          const promptEl = document.getElementById('map-prompt');
          return {
            mapKind, phase: run && run.phase, floor: snap && snap.floor,
            roomLabel: mapKind === 'combat' ? roomLabel() : '',
            status: document.getElementById('hud-status')?.textContent || '',
            doors: snap ? snap.doors.filter((d) => d.active).map((d) => d.x).sort((a, b) => a - b) : [],
            cleared: engine.runStats().cleared,
            campReturn: run && run.campReturn,
            shop: snap ? snap.shop.slice() : [],
            shopOptions: run && run.shopOptions ? run.shopOptions.slice() : [],
            prompt: promptEl && !promptEl.classList.contains('hidden') ? promptEl.innerText.replace(/\\n+/g, ' | ') : '',
          };
        },
      };\n`
      await route.fulfill({ response: resp, body, headers: { ...resp.headers(), 'content-type': 'text/javascript' } })
    })
    await page.goto(BASE, { waitUntil: 'load', timeout: 30000 })
    await page.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 15000 })
    await enterHeroSelect(page)
    await page.click('#join-kbm')
    await page.waitForTimeout(120)
    await openGuildMap(page)
    await takeScenario(page, 'sweep', 450)
    const st = () => page.evaluate(() => window.__qaSide.state())
    let x = await st()
    if (x.phase !== 'skirmish' || x.roomLabel !== 'ROOM 1/2' || x.doors.join(',') !== '84,208' || x.cleared !== 0) errors.push(`Side QA: map 1 skirmish state is wrong: ${JSON.stringify(x)}`)
    // Left door → SIDE ROOM.
    await page.evaluate(() => window.__qaSide.teleport(0, 98, 146))
    await page.waitForFunction(() => window.__qaSide.state().phase === 'side', { timeout: 6000 })
    await page.waitForTimeout(450)
    x = await st()
    if (x.roomLabel !== 'SIDE ROOM' || !/MAP 1\/2 · SIDE ROOM · MOSSLIGHT GLADE/.test(x.status) || x.doors.join(',') !== '84,208' || x.cleared !== 0) errors.push(`Side QA: side room state is wrong: ${JSON.stringify(x)}`)
    // Side room left door → camp; camp north gate → guardian room (not next map).
    await page.evaluate(() => window.__qaSide.teleport(0, 98, 146))
    await page.waitForFunction(() => window.__qaSide.state().mapKind === 'shop', { timeout: 6000 })
    await page.waitForTimeout(450)
    x = await st()
    const stock = { shop: [...x.shop], options: [...x.shopOptions] }
    if (!/THE FENCE'S CAMP/.test(x.status) || x.campReturn !== 'guardian') errors.push(`Side QA: camp-from-side state is wrong: ${JSON.stringify(x)}`)
    await page.evaluate(() => window.__qaSide.teleport(0, 160, 50))
    await page.waitForTimeout(300)
    x = await st()
    if (!/Step through the north door → King Slime's chamber/.test(x.prompt)) errors.push(`Side QA: camp-from-side north gate prompt is wrong: ${x.prompt}`)
    await page.evaluate(() => window.__qaSide.teleport(0, 160, 34))
    await page.waitForFunction(() => { const s = window.__qaSide.state(); return s.mapKind === 'combat' && s.floor === 1 && s.phase === 'guardian' }, { timeout: 6000 })
    await page.waitForTimeout(450)
    x = await st()
    if (x.roomLabel !== 'ROOM 2/2' || x.cleared !== 1 || x.doors.join(',') !== '84,208') errors.push(`Side QA: guardian after side camp is wrong: ${JSON.stringify(x)}`)
    // Post-guardian camp keeps the same stock/altars and its north gate goes on.
    await page.evaluate(() => window.__qaSide.teleport(0, 98, 146))
    await page.waitForFunction(() => window.__qaSide.state().mapKind === 'shop', { timeout: 6000 })
    await page.waitForTimeout(450)
    x = await st()
    if (x.campReturn !== 'next' || JSON.stringify(x.shop) !== JSON.stringify(stock.shop) || JSON.stringify(x.shopOptions) !== JSON.stringify(stock.options)) errors.push(`Side QA: post-guardian camp changed stock or destination: ${JSON.stringify({ x, stock })}`)
    console.log('side QA:', JSON.stringify({ stock, map1: 'skirmish→side→camp→guardian→camp' }))
    console.log('side errors:', logs.join(' ; ') || '(none)')
    errors.push(...logs)
    await page.close()
  }

  await browser.close()
  if (errors.length) {
    console.error('BROWSER ERRORS:', errors)
    process.exitCode = 1
  } else {
    console.log('browser smoke ok')
  }
}

main().catch((e) => { console.error(e); process.exit(1) })
