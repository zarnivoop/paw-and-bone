// v0.19.0 end-report capture: default demo (end.png) and the seed-40 three-state
// run (end-killers.png) with the new curse distribution.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
const path = require('path');
const OUT = path.resolve('docs/screenshots');
const BASE = 'http://127.0.0.1:8765/';
const V = '0.19.0';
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
      await p.waitForSelector('#end:not(.hidden)', { timeout: 120000 });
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
    const demo = await capture('END', 'demo=1', 'end.png');
    if (!/00:32/.test(demo.end) || !/128/.test(demo.end) || !/6 \| CURSES TRADED/.test(demo.end) || !/4\/4/.test(demo.end)) errors.push('default demo numbers changed: ' + demo.end.slice(0, 260));
    if (demo.picks.length !== 9) errors.push('default demo picks rows: ' + demo.picks.length);
    const seed = await capture('SEED40', 'demo=1&seed=40', 'end-killers.png');
    const states = new Set(seed.cards.map((c) => c.state));
    for (const st of ['revived', 'fell', 'never-down']) if (!states.has(st)) errors.push('seed 40 missing state ' + st + ': ' + [...states].join(','));
    const rev = seed.cards.find((c) => c.state === 'revived');
    if (!rev || !/CAUGHT IN/.test(rev.text) || !/their own Bark/.test(rev.text) || !/biscuit\.png/.test(rev.img) || !/scroll\.png/.test(rev.badge || '')) errors.push('seed 40 revived card wrong: ' + JSON.stringify(rev));
    const fell = seed.cards.find((c) => c.state === 'fell');
    if (!fell || !/Griffin/.test(fell.text) || !/MAULED BY/.test(fell.text) || !/griffin\.png/.test(fell.img) || fell.badge) errors.push('seed 40 fallen card wrong: ' + JSON.stringify(fell));
    console.log('ERRORS', JSON.stringify(errors));
    if (errors.length) process.exitCode = 1;
  } finally { await b.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
