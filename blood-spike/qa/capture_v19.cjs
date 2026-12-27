// v0.19.0 end-report capture: default two-room demo (end.png) and the
// three-state QA seed (end-killers.png). Side room/camp branch is covered by
// structure_probe_v19.cjs; the default demo still skips the side branch.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
const path = require('path');
const OUT = path.resolve('docs/screenshots');
const BASE = 'http://127.0.0.1:8765/';
const V = '0.19.0';
const SEED = 58;
const exe = process.env.CHROME_PATH;

(async () => {
  const b = await chromium.launch({ executablePath: exe, headless: true, args: ['--no-sandbox', '--disable-dev-shm-usage', '--autoplay-policy=no-user-gesture-required'] });
  try {
    const errors = [];
    async function capture(label, query, shot) {
      const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
      const logs = [];
      p.on('console', (m) => { if (m.type() === 'error') logs.push(m.text()); });
      p.on('pageerror', (e) => logs.push('PAGEERROR ' + e.message));
      await p.goto(`${BASE}?${query}&v=${V}`, { waitUntil: 'load', timeout: 60000 });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await p.waitForSelector('#end:not(.hidden)', { timeout: 150000 });
      await p.waitForTimeout(500);
      const info = await p.evaluate(() => ({
        end: document.getElementById('end').innerText.replace(/\n+/g, ' | ').slice(0, 900),
        cards: [...document.querySelectorAll('#end-killers .killer-card')].map((c) => ({ state: c.dataset.state || '', text: c.innerText.replace(/\n+/g, ' | '), img: c.querySelector('.killer-sprite')?.style.backgroundImage || '', badge: c.querySelector('.killer-badge')?.getAttribute('src') || '' })),
        picks: [...document.querySelectorAll('#end-picks .pick')].map((e) => e.innerText.replace(/\n+/g, ' ')),
        panel: (() => { const el = document.getElementById('end-panel'); const r = el.getBoundingClientRect(); return { top: +r.top.toFixed(1), bottom: +r.bottom.toFixed(1), scrollH: el.scrollHeight, clientH: el.clientHeight }; })(),
      }));
      await p.screenshot({ path: path.join(OUT, shot) });
      console.log(label, JSON.stringify({ end: info.end, cards: info.cards.map((c) => `${c.state}:${c.text.slice(0, 100)}`), picks: info.picks, panel: info.panel }), 'errs:', JSON.stringify(logs.slice(0, 4)));
      if (!(info.panel.top >= 0 && info.panel.bottom <= 720)) errors.push(`${label}: report does not fit: ${JSON.stringify(info.panel)}`);
      if (info.panel.scrollH > info.panel.clientH + 1) errors.push(`${label}: report scrolls: ${JSON.stringify(info.panel)}`);
      errors.push(...logs);
      await p.close();
      return info;
    }

    // Default two-room demo: 4/4 maps, 17 enemies, 178 coins, 6 curses, 10 picks.
    // All four heroes never went down (the v0.19.0 default cards; the seeded
    // three-state run below covers revived/fell/never-down).
    const demo = await capture('END', 'demo=1', 'end.png');
    if (!/00:39/.test(demo.end) || !/178/.test(demo.end) || !/17\s*\|\s*ENEMIES DEFEATED/.test(demo.end) || !/6 \| CURSES TRADED/.test(demo.end) || !/4\/4/.test(demo.end)) errors.push('default demo numbers changed: ' + demo.end.slice(0, 320));
    if (demo.picks.length !== 10) errors.push('default demo picks rows: ' + demo.picks.length);
    const demoStates = demo.cards.map((c) => c.state).sort().join(',');
    if (demoStates !== 'never-down,never-down,never-down,never-down') errors.push('default demo card states changed: ' + demoStates);
    for (const name of ['Whiskers', 'Marmalade', 'Biscuit', 'Mochi']) {
      if (!demo.cards.some((c) => c.state === 'never-down' && new RegExp(`^${name} \\|`).test(c.text))) errors.push(`default demo never-down card missing for ${name}`);
    }
    for (const c of demo.cards) {
      if (!/STILL STANDING/.test(c.text) || !/Never went down/.test(c.text) || !/assets\/heroes\//.test(c.img)) errors.push('default demo never-down card wrong: ' + JSON.stringify(c));
    }

    // Seeded three-state run: one revived, one fallen, two never-down.
    const seed = await capture('SEED', `demo=1&seed=${SEED}`, 'end-killers.png');
    if (!/00:40/.test(seed.end) || !/179/.test(seed.end) || !/17\s*\|\s*ENEMIES DEFEATED/.test(seed.end) || !/5 \| CURSES TRADED/.test(seed.end) || !/4\/4/.test(seed.end)) errors.push(`seed ${SEED} numbers changed: ` + seed.end.slice(0, 320));
    if (seed.picks.length !== 9) errors.push(`seed ${SEED} picks rows: ` + seed.picks.length);
    const states = new Set(seed.cards.map((c) => c.state));
    for (const st of ['revived', 'fell', 'never-down']) if (!states.has(st)) errors.push(`seed ${SEED} missing state ${st}: ${[...states].join(',')}`);
    if (seed.cards.length !== 4) errors.push(`seed ${SEED} cards: ${seed.cards.length}`);
    const rev = seed.cards.find((c) => c.state === 'revived');
    if (!rev || !/Whiskers/.test(rev.text) || !/SHOT DOWN BY/.test(rev.text) || !/Kitsune/.test(rev.text) || !/Went down 1× and got back up/.test(rev.text) || !/kitsune\.png/.test(rev.img) || rev.badge) errors.push(`seed ${SEED} revived card wrong: ` + JSON.stringify(rev));
    const fell = seed.cards.find((c) => c.state === 'fell');
    if (!fell || !/Biscuit/.test(fell.text) || !/CAUGHT IN/.test(fell.text) || !/their own Bark/.test(fell.text) || !/Fell on map 4\/4/.test(fell.text) || !/biscuit\.png/.test(fell.img) || !/scroll\.png/.test(fell.badge || '')) errors.push(`seed ${SEED} fallen card wrong: ` + JSON.stringify(fell));
    for (const c of seed.cards.filter((c) => c.state === 'never-down')) {
      if (!/STILL STANDING/.test(c.text) || !/Never went down/.test(c.text) || !/assets\/heroes\//.test(c.img)) errors.push(`seed ${SEED} never-down card wrong: ` + JSON.stringify(c));
    }
    console.log('ERRORS', JSON.stringify(errors));
    if (errors.length) process.exitCode = 1;
  } finally { await b.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
