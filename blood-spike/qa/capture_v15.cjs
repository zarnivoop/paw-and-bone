// v0.19.0 hero-pass probe: 8-hero roster, hero-select roster strip, new rigs and
// the four new abilities in play. Also refreshes start/about/lobby/new-heroes shots.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
const path = require('path');
const OUT = path.resolve('docs/screenshots');
const BASE = 'http://127.0.0.1:8765/';
const V = '0.19.0';
const exe = process.env.CHROME_PATH;
const NEW_HEROES = ['pickle', 'tofu', 'bramble', 'pepper'];
const NEW_ABILITIES = ['ability-snipe', 'ability-firstaid', 'ability-watchdog', 'ability-tailspin'];

async function enterHeroSelect(p) {
  await p.waitForSelector('#start:not(.hidden)', { timeout: 15000 });
  await p.click('#menu-new');
  await p.waitForSelector('#lobby:not(.hidden)', { timeout: 5000 });
  await p.waitForTimeout(160);
}

(async () => {
  const b = await chromium.launch({ executablePath: exe, headless: true, args: ['--no-sandbox', '--disable-dev-shm-usage', '--autoplay-policy=no-user-gesture-required'] });
  try {
    const errors = [];
    const badResponses = [];

    // 1. Boot: 8-face start roster, all new assets 200, About refresh, lobby roster strip.
    {
      const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
      const logs = [];
      p.on('console', (m) => { if (m.type() === 'error') logs.push(m.text()); });
      p.on('pageerror', (e) => logs.push('PAGEERROR ' + e.message));
      p.on('response', (r) => { if (r.status() >= 400) badResponses.push(r.status() + ' ' + r.url()); });
      await p.goto(BASE + '?v=' + V, { waitUntil: 'load', timeout: 30000 });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await p.waitForTimeout(500);
      const boot = await p.evaluate(() => ({
        title: document.title,
        version: document.querySelector('.start-version')?.textContent,
        legend: [...document.querySelectorAll('#start-party .start-hero')].map((el) => el.innerText.trim()),
        start: (() => { const r = document.querySelector('.start-panel').getBoundingClientRect(); return { top: +r.top.toFixed(1), bottom: +r.bottom.toFixed(1), width: +r.width.toFixed(1) }; })(),
        legendBroken: [...document.querySelectorAll('#start-party img')].filter((i) => !(i.complete && i.naturalWidth > 0)).map((i) => i.getAttribute('src')),
      }));
      console.log('BOOT', JSON.stringify(boot));
      if (boot.version !== 'v' + V) errors.push('start version is ' + boot.version);
      if (boot.legend.length !== 8) errors.push(`start legend shows ${boot.legend.length} faces`);
      if (JSON.stringify(boot.legend) !== JSON.stringify(['Whiskers', 'Marmalade', 'Biscuit', 'Mochi', 'Pickle', 'Tofu', 'Bramble', 'Pepper'])) errors.push('start legend names are wrong: ' + boot.legend.join(','));
      if (boot.legendBroken.length) errors.push('broken start faces: ' + boot.legendBroken.join(','));
      if (!(boot.start.top >= 0 && boot.start.bottom <= 720)) errors.push('start panel does not fit: ' + JSON.stringify(boot.start));
      // Direct checks for the new hero sheets/faces and ability icons.
      const assets = []
      for (const id of NEW_HEROES) assets.push(`assets/heroes/${id}.png`, `assets/heroes/${id}-face.png`)
      for (const n of NEW_ABILITIES) assets.push(`assets/items/${n}.png`)
      const assetStatus = []
      for (const a of assets) {
        const r = await p.request.get(BASE + a)
        assetStatus.push(`${r.status()} ${a}`)
        if (r.status() !== 200) errors.push(`asset ${a} is HTTP ${r.status()}`)
      }
      console.log('ASSETS', JSON.stringify(assetStatus));

      // About refresh (version).
      await p.click('#menu-about');
      await p.waitForSelector('#about:not(.hidden)', { timeout: 4000 });
      await p.waitForTimeout(300);
      const about = await p.evaluate(() => { const r = document.querySelector('.about-panel').getBoundingClientRect(); return { top: +r.top.toFixed(1), bottom: +r.bottom.toFixed(1), scrollH: document.querySelector('.about-panel').scrollHeight, clientH: document.querySelector('.about-panel').clientHeight, version: document.querySelector('.about-version')?.innerText.replace(/\n+/g, ' ') }; });
      console.log('ABOUT', JSON.stringify(about));
      if (!(about.top >= 0 && about.bottom <= 720)) errors.push('About does not fit: ' + JSON.stringify(about));
      await p.screenshot({ path: path.join(OUT, 'about.png') });
      await p.keyboard.press('Escape');
      await p.waitForTimeout(200);

      // Lobby with P1 Pickle: roster strip of 8, held marker, kit + fit.
      await p.click('#menu-new');
      await p.waitForSelector('#lobby:not(.hidden)', { timeout: 5000 });
      await p.waitForTimeout(200);
      await p.click('#join-kbm');
      await p.waitForTimeout(220);
      for (let i = 0; i < 4; i++) { await p.locator('.hero-arrow[data-hero-slot="0"][data-hero-dir="1"]').click(); await p.waitForTimeout(140); }
      const lobby = await p.evaluate(() => {
        const r = document.querySelector('.hero-select-panel').getBoundingClientRect();
        const p1 = document.querySelector('#lobby-slots .slot[data-slot="0"]').innerText.replace(/\n+/g, ' | ');
        const chips = [...document.querySelectorAll('#lobby-roster .roster-chip')].map((c) => ({ name: c.querySelector('.roster-name')?.innerText, held: c.classList.contains('held'), holder: c.querySelector('.roster-holder')?.innerText || '' }));
        return { top: +r.top.toFixed(1), bottom: +r.bottom.toFixed(1), scrollH: r.height, p1, chips, broken: [...document.querySelectorAll('#lobby img')].filter((i) => !(i.complete && i.naturalWidth > 0)).map((i) => i.getAttribute('src')) };
      });
      console.log('LOBBY', JSON.stringify({ ...lobby, p1: lobby.p1.slice(0, 220), chips: lobby.chips }));
      if (lobby.chips.length !== 8) errors.push(`roster strip has ${lobby.chips.length} chips`);
      if (lobby.chips.filter((c) => c.held).length !== 1 || lobby.chips[4]?.name !== 'Pickle' || lobby.chips[4]?.holder !== 'P1') errors.push('roster strip does not mark P1 Pickle: ' + JSON.stringify(lobby.chips));
      if (!/P1 \| Pickle/.test(lobby.p1) || !/Guild Popper/.test(lobby.p1) || !/Snipe/.test(lobby.p1) || !/3 damage/.test(lobby.p1)) errors.push('P1 Pickle kit copy is wrong: ' + lobby.p1.slice(0, 200));
      if (lobby.broken.length) errors.push('broken lobby images: ' + lobby.broken.join(','));
      if (!(lobby.top >= 0 && lobby.bottom <= 720)) errors.push('lobby does not fit: ' + JSON.stringify(lobby));
      await p.screenshot({ path: path.join(OUT, 'lobby.png') });

      // Fresh start page screenshot with the 8-face roster.
      await p.goto(BASE + '?v=' + V, { waitUntil: 'load', timeout: 30000 });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await p.waitForTimeout(450);
      await p.screenshot({ path: path.join(OUT, 'start.png') });
      console.log('start/about/lobby done; boot bad:', JSON.stringify(badResponses), 'logs:', JSON.stringify(logs.slice(0, 5)));
      errors.push(...logs);
      await p.close();
    }

    // 2. Four new heroes in one arena, each casting their ability.
    {
      const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
      const logs = [];
      p.on('console', (m) => { if (m.type() === 'error') logs.push(m.text()); });
      p.on('pageerror', (e) => logs.push('PAGEERROR ' + e.message));
      await p.addInitScript(() => {
        window.__pads = [0, 1, 2].map((i) => ({
          connected: true, index: i, id: `Simulated Pad ${i}`, mapping: 'standard', axes: [0, 0, 0, 0],
          buttons: Array.from({ length: 17 }, () => ({ pressed: false, value: 0, touched: false })),
        }));
        try { Object.defineProperty(navigator, 'getGamepads', { value: () => window.__pads, configurable: true }); } catch (e) {}
      });
      await p.route('**/js/data.js*', async (route) => {
        const resp = await route.fetch();
        let body = await resp.text();
        body = body.replace(/export const FLOOR_ROSTERS = \{[\s\S]*?\n\}/, 'export const FLOOR_ROSTERS = { 1: [8], 2: [], 3: [], 4: [] }');
        body = body.replace(/export const FLOOR_PICKUP_KINDS = \{[^\n]*\}/, 'export const FLOOR_PICKUP_KINDS = { 1: [], 2: [], 3: [], 4: [] }');
        await route.fulfill({ response: resp, body, headers: { ...resp.headers(), 'content-type': 'text/javascript' } });
      });
      // Keep one harmless far-away slime on the floor so the room is not "clear"
      // (the neutral door prompt would cover the showcase), and keep the curse
      // pickups off the floor.
      await p.route('**/assets/rooms/rooms.json*', async (route) => {
        const resp = await route.fetch();
        const data = await resp.json();
        const f1 = data.floors.find((f) => f.id === 1);
        f1.enemySpawns = [[40, 138]];
        await route.fulfill({ response: resp, body: JSON.stringify(data), headers: { ...resp.headers(), 'content-type': 'application/json' } });
      });
      // QA-only hook: place the four heroes apart in the open forest floor for a
      // clean showcase shot (no prompts, no overlapping ability labels).
      await p.route('**/js/main.js*', async (route) => {
        const resp = await route.fetch();
        let body = await resp.text();
        body += `\nwindow.__qaV15 = { teleport(slot, x, y) { engine.setSpawn(slot, x, y); snap = engine.snapshot(); prev = capturePrev(snap); updateHud(snap); updateMapPrompt(); } };\n`;
        await route.fulfill({ response: resp, body, headers: { ...resp.headers(), 'content-type': 'text/javascript' } });
      });
      const pressPad = async (pad, i, ms = 110) => {
        await p.evaluate(([pad, i]) => { window.__pads[pad].buttons[i] = { pressed: true, value: 1, touched: true }; }, [pad, i]);
        await p.waitForTimeout(ms);
        await p.evaluate(([pad, i]) => { window.__pads[pad].buttons[i] = { pressed: false, value: 0, touched: false }; }, [pad, i]);
        await p.waitForTimeout(90);
      };
      await p.goto(BASE + '?v=' + V, { waitUntil: 'load', timeout: 30000 });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await enterHeroSelect(p);
      // Join P1 (keyboard) and P2-P4 (three pads), all at their default heroes.
      await p.click('#join-kbm');
      await p.waitForTimeout(200);
      for (let pad = 0; pad < 3; pad++) await pressPad(pad, 0);
      const before = await p.evaluate(() => [...document.querySelectorAll('#lobby-slots .slot')].map((s) => s.querySelector('.slot-name')?.innerText));
      // Cycle from the last seat backwards so the paths 3→7, 2→6, 1→5, 0→4 never cross a held hero.
      for (const slot of [3, 2, 1, 0]) {
        for (let i = 0; i < 4; i++) { await p.locator(`.hero-arrow[data-hero-slot="${slot}"][data-hero-dir="1"]`).click(); await p.waitForTimeout(140); }
      }
      const picks = await p.evaluate(() => ({
        slots: [...document.querySelectorAll('#lobby-slots .slot')].map((s) => ({ name: s.querySelector('.slot-name')?.innerText, kit: s.querySelector('.hero-kit')?.innerText.replace(/\n+/g, ' | ') })),
        held: [...document.querySelectorAll('#lobby-roster .roster-chip.held')].map((c) => c.innerText.replace(/\n+/g, ' ')),
      }));
      console.log('PICKS before', JSON.stringify(before), 'after', JSON.stringify(picks));
      const want = ['Pickle', 'Tofu', 'Bramble', 'Pepper'];
      if (JSON.stringify(picks.slots.map((s) => s.name)) !== JSON.stringify(want)) errors.push('four new heroes not selected: ' + JSON.stringify(picks.slots.map((s) => s.name)));
      if (picks.held.length !== 4 || !picks.held.some((t) => /Pickle P1/.test(t)) || !picks.held.some((t) => /Pepper P4/.test(t))) errors.push('roster strip held markers wrong: ' + JSON.stringify(picks.held));
      const kits = picks.slots.map((s) => s.kit)
      for (const [i, needle] of [[0, 'Snipe'], [1, 'First Aid'], [2, 'Watchdog'], [3, 'Tail Spin']]) {
        if (!kits[i].includes(needle)) errors.push(`hero ${want[i]} kit missing ${needle}: ${kits[i]}`);
      }
      if (!kits[0].includes('Guild Popper') || !kits[1].includes('Scatter Yarn') || !kits[2].includes('Bone Thrower') || !kits[3].includes('Squeak Shot')) errors.push('new hero starter weapons are wrong: ' + JSON.stringify(kits));
      await p.click('#start-btn');
      await p.waitForSelector('#contract-board:not(.hidden)', { timeout: 5000 });
      await p.waitForTimeout(180);
      await p.click('#take-contract-btn');
      await p.waitForSelector('#hud:not(.hidden)', { timeout: 10000 });
      await p.waitForTimeout(650);
      if (await p.evaluate(() => !!window.__qaV15)) {
        await p.evaluate(() => {
          window.__qaV15.teleport(0, 70, 90)
          window.__qaV15.teleport(1, 140, 70)
          window.__qaV15.teleport(2, 200, 70)
          window.__qaV15.teleport(3, 265, 100)
        })
        await p.waitForTimeout(180)
      }
      const arena = await p.evaluate(() => ({
        hud: document.getElementById('hud-top')?.innerText.replace(/\n+/g, ' | ').slice(0, 500),
        names: [...document.querySelectorAll('#hud-top .pname')].map((e) => e.innerText.trim().split('\n')[0]),
        abilities: [...document.querySelectorAll('#hud-top .pability-name')].map((e) => e.innerText.trim()),
        icons: [...document.querySelectorAll('#hud-top .pability-icon')].map((e) => e.getAttribute('src')),
      }));
      console.log('ARENA', JSON.stringify(arena));
      if (JSON.stringify(arena.names) !== JSON.stringify(want)) errors.push('HUD names are wrong: ' + JSON.stringify(arena.names));
      if (JSON.stringify(arena.abilities) !== JSON.stringify(['Snipe', 'First Aid', 'Watchdog', 'Tail Spin'])) errors.push('HUD ability names are wrong: ' + JSON.stringify(arena.abilities));
      for (const icon of arena.icons) if (!/assets\/items\/ability-/.test(icon || '')) errors.push('HUD ability icon is not a new ability icon: ' + icon);
      // Cast all four: Q for P1, pad X for P2/P3/P4.
      await p.keyboard.press('KeyQ');
      await p.waitForTimeout(60);
      for (let pad = 0; pad < 3; pad++) {
        await p.evaluate((pad) => { window.__pads[pad].buttons[2] = { pressed: true, value: 1, touched: true }; }, pad);
        await p.waitForTimeout(60);
        await p.evaluate((pad) => { window.__pads[pad].buttons[2] = { pressed: false, value: 0, touched: false }; }, pad);
        await p.waitForTimeout(40);
      }
      await p.waitForTimeout(120);
      const cast = await p.evaluate(() => ({
        hud: document.getElementById('hud-top')?.innerText.replace(/\n+/g, ' | ').slice(0, 600),
        cooling: [...document.querySelectorAll('#hud-top .pability')].map((e) => e.className),
        cds: [...document.querySelectorAll('#hud-top .pability')].map((e) => e.getAttribute('data-cd')),
      }));
      console.log('CAST', JSON.stringify(cast));
      if (cast.cooling.filter((c) => /cooling/.test(c)).length !== 4) errors.push('not all four new abilities went on cooldown: ' + JSON.stringify(cast.cooling));
      await p.screenshot({ path: path.join(OUT, 'new-heroes.png') });
      console.log('arena errors:', JSON.stringify(logs.slice(0, 5)));
      errors.push(...logs);
      await p.close();
    }

    console.log('ERRORS', JSON.stringify(errors));
    if (errors.length) process.exitCode = 1;
  } finally { await b.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
