// v0.19.0 curse pass 2 probe: map-3 four-relic cursed cache, map-2 utility pair,
// Butterfingers prompt reach, Short Fuse HUD/pause cooldown, and the new icons.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
const BASE = 'http://127.0.0.1:8765/';
const V = '0.19.0';
const OUT = 'docs/screenshots';
const exe = process.env.CHROME_PATH;
const CURSE_ICONS = ['panflute', 'mirror', 'leadboots', 'loosetrigger', 'dullclaws', 'shortfuse', 'motheatenpurse', 'butterfingers'];

async function enterSelect(p) {
  await p.waitForSelector('#start:not(.hidden)', { timeout: 15000 });
  await p.click('#menu-new');
  await p.waitForSelector('#lobby:not(.hidden)', { timeout: 5000 });
  await p.waitForTimeout(160);
  await p.click('#join-kbm');
  await p.waitForTimeout(340);
}

async function takeContract(p, id) {
  await p.click('#start-btn');
  await p.waitForSelector('#contract-board:not(.hidden)', { timeout: 5000 });
  await p.waitForTimeout(160);
  await p.click(`.scenario-node[data-scenario="${id}"]`);
  await p.waitForTimeout(140);
  await p.click('#take-contract-btn');
  await p.waitForSelector('#hud:not(.hidden)', { timeout: 10000 });
  await p.waitForTimeout(550);
}

async function installQa(p, rosters, roomPatch) {
  await p.route('**/js/data.js*', async (route) => {
    const resp = await route.fetch();
    let body = await resp.text();
    body = body.replace(/export const FLOOR_ROSTERS = \{[\s\S]*?\n\}/, `export const FLOOR_ROSTERS = ${rosters}`);
    await route.fulfill({ response: resp, body, headers: { ...resp.headers(), 'content-type': 'text/javascript' } });
  });
  if (roomPatch) {
    await p.route('**/assets/rooms/rooms.json*', async (route) => {
      const resp = await route.fetch();
      const data = await resp.json();
      roomPatch(data);
      await route.fulfill({ response: resp, body: JSON.stringify(data), headers: { ...resp.headers(), 'content-type': 'application/json' } });
    });
  }
  await p.route('**/js/main.js*', async (route) => {
    const resp = await route.fetch();
    let body = await resp.text();
    body += `\nwindow.__qaV16 = {
      teleport(slot, x, y) { engine.setSpawn(slot, x, y); snap = engine.snapshot(); prev = capturePrev(snap); updateHud(snap); updateMapPrompt(); },
      pickups() { return snap.pickups.map((k) => ({ kind: k.kind, x: k.x, y: k.y })); },
      player(slot) { const p = snap.players[slot]; return { x: p.x, y: p.y, curse: p.curse, risk: p.risk, abilityCd: p.abilityCd, abilityId: p.abilityId }; },
    };\n`;
    await route.fulfill({ response: resp, body, headers: { ...resp.headers(), 'content-type': 'text/javascript' } });
  });
}

const promptState = (p) => p.evaluate(() => {
  const el = document.getElementById('map-prompt');
  return { hidden: el.classList.contains('hidden'), text: el.innerText.replace(/\n+/g, ' | ') };
});
const p1Curses = (p) => p.evaluate(() => ({
  curses: [...document.querySelectorAll('#hud-top .pcard[data-slot="0"] .curse b')].map((e) => e.innerText),
  imgs: [...document.querySelectorAll('#hud-top .pcard[data-slot="0"] .curse img')].map((i) => i.getAttribute('src')),
}));

(async () => {
  const b = await chromium.launch({ executablePath: exe, headless: true, args: ['--no-sandbox', '--disable-dev-shm-usage', '--autoplay-policy=no-user-gesture-required'] });
  try {
    const errors = [];

    // Boot + all eight curse icons HTTP 200.
    {
      const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
      const logs = [], bad = [];
      p.on('console', (m) => { if (m.type() === 'error') logs.push(m.text()); });
      p.on('pageerror', (e) => logs.push('PAGEERROR ' + e.message));
      p.on('response', (r) => { if (r.status() >= 400) bad.push(r.status() + ' ' + r.url()); });
      await p.goto(BASE + '?v=' + V, { waitUntil: 'load', timeout: 30000 });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await p.waitForTimeout(400);
      const boot = await p.evaluate(() => ({ title: document.title, version: document.querySelector('.start-version')?.textContent }));
      console.log('BOOT', JSON.stringify(boot));
      if (boot.version !== 'v' + V) errors.push('start version is ' + boot.version);
      const status = [];
      for (const n of CURSE_ICONS) {
        const r = await p.request.get(`${BASE}assets/items/${n}.png`);
        status.push(`${r.status()} ${n}.png`);
        if (r.status() !== 200) errors.push(`curse icon ${n}.png is HTTP ${r.status()}`);
      }
      console.log('CURSE ICONS', JSON.stringify(status), 'bad:', JSON.stringify(bad), 'logs:', JSON.stringify(logs.slice(0, 4)));
      errors.push(...logs, ...bad);
      await p.close();
    }

    // A. Map 3 cursed cache: Lead Boots, Loose Trigger, Dull Claws, Short Fuse.
    {
      const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
      const logs = [];
      p.on('console', (m) => { if (m.type() === 'error') logs.push(m.text()); });
      p.on('pageerror', (e) => logs.push('PAGEERROR ' + e.message));
      await installQa(p, '{ 1: [], 2: [], 3: [8], 4: [] }', (data) => {
        const f3 = data.floors.find((f) => f.id === 3);
        f3.enemySpawns = [[290, 145]];
      });
      await p.goto(BASE + '?v=' + V, { waitUntil: 'load', timeout: 30000 });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await enterSelect(p);
      await takeContract(p, 'vault');
      const pk = await p.evaluate(() => window.__qaV16.pickups());
      console.log('MAP3 pickups', JSON.stringify(pk), 'status:', (await p.locator('#hud-status').innerText()).slice(0, 80));
      if (JSON.stringify(pk.map((k) => k.kind)) !== JSON.stringify([3, 4, 5, 6])) errors.push('map 3 pickups are not [3,4,5,6]: ' + JSON.stringify(pk));
      // Show the combined card at Lead Boots and grab the cursed-cache shot.
      await p.evaluate(() => window.__qaV16.teleport(0, 104, 112));
      await p.waitForTimeout(280);
      const p0 = await promptState(p);
      console.log('MAP3 prompt', JSON.stringify(p0));
      if (p0.hidden || !/Lead Boots/.test(p0.text) || !/CURSE · RISK 2/.test(p0.text)) errors.push('map 3 Lead Boots card is wrong: ' + JSON.stringify(p0));
      await p.screenshot({ path: `${OUT}/cursed-cache.png` });
      const seq = [[104, 112, 'Lead Boots', 'assets/items/leadboots.png'], [216, 112, 'Loose Trigger', 'assets/items/loosetrigger.png'], [64, 90, 'Dull Claws', 'assets/items/dullclaws.png'], [256, 90, 'Short Fuse', 'assets/items/shortfuse.png']];
      for (const [x, y, name, icon] of seq) {
        await p.evaluate(([x, y]) => window.__qaV16.teleport(0, x, y), [x, y]);
        await p.waitForTimeout(240);
        const before = await promptState(p);
        if (before.hidden || !before.text.includes(name)) errors.push(`map 3 pickup card did not name ${name}: ${JSON.stringify(before)}`);
        await p.keyboard.press('Space');
        await p.waitForTimeout(320);
        const state = await p1Curses(p);
        if (!state.curses.includes(name)) errors.push(`HUD curse chip missing ${name}: ${JSON.stringify(state)}`);
        if (!state.imgs.includes(icon)) errors.push(`HUD curse icon missing ${icon}: ${JSON.stringify(state)}`);
      }
      const after = await p.evaluate(() => ({ picks: window.__qaV16.pickups().length, player: window.__qaV16.player(0) }));
      console.log('MAP3 after four picks', JSON.stringify(after), 'curses:', JSON.stringify(await p1Curses(p)));
      if (after.picks !== 0) errors.push('map 3 pickups left: ' + after.picks);
      if (after.player.curse !== 60 || after.player.risk !== 8) errors.push('map 3 curse mask/risk wrong: ' + JSON.stringify(after.player));
      await p.evaluate(() => window.__qaV16.teleport(0, 150, 130));
      await p.waitForTimeout(200);
      await p.keyboard.press('Escape');
      await p.waitForSelector('#pause:not(.hidden)', { timeout: 4000 });
      await p.waitForTimeout(320);
      const pause = await p.evaluate(() => document.getElementById('pause').innerText.replace(/\n+/g, ' | ').slice(0, 1400));
      console.log('MAP3 pause', pause.slice(0, 900));
      for (const name of ['Lead Boots', 'Loose Trigger', 'Dull Claws', 'Short Fuse', 'risk 8', 'Short Fuse ×1.35', '6.8s']) {
        if (!pause.includes(name)) errors.push(`pause missing ${name}`);
      }
      await p.screenshot({ path: `${OUT}/curses.png` });
      await p.keyboard.press('Escape');
      await p.waitForTimeout(260);
      // Short Fuse: Pounce (base 5s) now takes 6.75s.
      await p.keyboard.press('KeyQ');
      await p.waitForTimeout(140);
      const cd = await p.evaluate(() => ({
        p: window.__qaV16.player(0),
        dom: document.querySelector('#hud-top .pcard[data-slot="0"] .pability')?.getAttribute('data-cd'),
        cls: document.querySelector('#hud-top .pcard[data-slot="0"] .pability')?.className,
      }));
      console.log('MAP3 Q after Short Fuse', JSON.stringify(cd));
      if (!(cd.p.abilityCd > 6.2)) errors.push('Short Fuse did not lengthen Pounce cooldown: ' + cd.p.abilityCd);
      if (!/cooling/.test(cd.cls || '')) errors.push('HUD ability not cooling: ' + cd.cls);
      console.log('map 3 errors:', JSON.stringify(logs.slice(0, 5)));
      errors.push(...logs);
      await p.close();
    }

    // B. Map 2 utility pair: Moth-eaten Purse + Butterfingers, plus the 16px reach card.
    {
      const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
      const logs = [];
      p.on('console', (m) => { if (m.type() === 'error') logs.push(m.text()); });
      p.on('pageerror', (e) => logs.push('PAGEERROR ' + e.message));
      await installQa(p, '{ 1: [], 2: [], 3: [], 4: [] }');
      await p.goto(BASE + '?v=' + V, { waitUntil: 'load', timeout: 30000 });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await enterSelect(p);
      await takeContract(p, 'sweep');
      // Walk through the open right-hand door from map 1 to map 2.
      await p.keyboard.down('KeyD');
      let map2 = false;
      for (let i = 0; i < 80 && !map2; i++) {
        await p.waitForTimeout(50);
        map2 = (await p.locator('#hud-status').innerText()).includes('MAP 2/2');
      }
      await p.keyboard.up('KeyD');
      await p.waitForTimeout(350);
      if (!map2) errors.push('did not reach map 2 for the utility-pair probe');
      const pk = await p.evaluate(() => window.__qaV16.pickups());
      console.log('MAP2', map2, 'pickups', JSON.stringify(pk), 'status:', (await p.locator('#hud-status').innerText()).slice(0, 90));
      if (JSON.stringify(pk.map((k) => k.kind)) !== JSON.stringify([7, 8])) errors.push('map 2 pickups are not [7,8]: ' + JSON.stringify(pk));
      // Pick Butterfingers first, then test the shortened reach against Moth-eaten Purse.
      await p.evaluate(() => window.__qaV16.teleport(0, 216, 112));
      await p.waitForTimeout(260);
      const bf = await promptState(p);
      if (bf.hidden || !/Butterfingers/.test(bf.text)) errors.push('Butterfingers card missing: ' + JSON.stringify(bf));
      await p.keyboard.press('Space');
      await p.waitForTimeout(320);
      // 20px away: outside the new 16px reach, so the card must not name the purse.
      await p.evaluate(() => window.__qaV16.teleport(0, 124, 112));
      await p.waitForTimeout(280);
      const far = await promptState(p);
      console.log('MAP2 20px prompt', JSON.stringify(far));
      if (/Moth-eaten Purse/.test(far.text)) errors.push('Butterfingers reach still shows the purse card at 20px: ' + JSON.stringify(far));
      // 10px away: within 16px reach, card names it; grab the utility screenshot.
      await p.evaluate(() => window.__qaV16.teleport(0, 114, 112));
      await p.waitForTimeout(280);
      const near = await promptState(p);
      console.log('MAP2 10px prompt', JSON.stringify(near));
      if (near.hidden || !/Moth-eaten Purse/.test(near.text) || !/25% smaller/.test(near.text)) errors.push('Moth-eaten Purse card missing at 10px: ' + JSON.stringify(near));
      await p.screenshot({ path: `${OUT}/curses-utility.png` });
      await p.keyboard.press('Space');
      await p.waitForTimeout(320);
      const state = await p1Curses(p);
      const pl = await p.evaluate(() => ({ picks: window.__qaV16.pickups().length, player: window.__qaV16.player(0) }));
      console.log('MAP2 picked', JSON.stringify(state), JSON.stringify(pl));
      if (JSON.stringify(state.curses) !== JSON.stringify(['Moth-eaten Purse', 'Butterfingers'])) errors.push('map 2 HUD chips wrong: ' + JSON.stringify(state));
      if (!state.imgs.includes('assets/items/motheatenpurse.png') || !state.imgs.includes('assets/items/butterfingers.png')) errors.push('map 2 HUD icons wrong: ' + JSON.stringify(state.imgs));
      if (pl.picks !== 0 || pl.player.curse !== 192 || pl.player.risk !== 4) errors.push('map 2 curse state wrong: ' + JSON.stringify(pl));
      await p.keyboard.press('Escape');
      await p.waitForSelector('#pause:not(.hidden)', { timeout: 4000 });
      await p.waitForTimeout(300);
      const pause = await p.evaluate(() => document.getElementById('pause').innerText.replace(/\n+/g, ' | ').slice(0, 1200));
      for (const name of ['Moth-eaten Purse', 'Butterfingers', '25% smaller', '12px shorter']) {
        if (!pause.includes(name)) errors.push(`utility pause missing ${name}`);
      }
      console.log('map 2 errors:', JSON.stringify(logs.slice(0, 5)));
      errors.push(...logs);
      await p.close();
    }

    console.log('ERRORS', JSON.stringify(errors));
    if (errors.length) process.exitCode = 1;
  } finally { await b.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
