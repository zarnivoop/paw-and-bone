const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
const URL = 'http://127.0.0.1:8765/';
const exe = process.env.CHROME_PATH;
const seeds = process.argv.slice(2).map(Number);
(async()=>{
  const b = await chromium.launch({ executablePath: exe, headless: true, args: ['--no-sandbox','--disable-dev-shm-usage','--autoplay-policy=no-user-gesture-required'] });
  try {
    async function run(seed) {
      const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
      const logs=[]; p.on('console', m => { if (m.type()==='error') logs.push(m.text()) }); p.on('pageerror', e => logs.push('PAGEERROR '+e.message));
      await p.goto(URL + '?demo=1&seed=' + seed + '&v=0.19.0', { waitUntil: 'load' });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await p.waitForSelector('#end:not(.hidden)', { timeout: 120000 });
      await p.waitForTimeout(400);
      const info = await p.evaluate(() => ({
        text: document.getElementById('end').innerText.replace(/\n+/g,' | ').slice(0, 420),
        cards: [...document.querySelectorAll('#end-killers .killer-card')].map(c => c.dataset.state + ':' + (c.innerText.replace(/\n+/g,' | ').split(' | ').slice(2,5).join(' / '))),
        panel: (()=>{const el=document.getElementById('end-panel');const r=el.getBoundingClientRect();return {top:+r.top.toFixed(1),bottom:+r.bottom.toFixed(1),scrollH:el.scrollHeight,clientH:el.clientHeight}})(),
      }));
      await p.close();
      return { seed, info, logs };
    }
    const results = [];
    for (let i = 0; i < seeds.length; i += 4) {
      const batch = seeds.slice(i, i + 4);
      const out = await Promise.all(batch.map(run));
      results.push(...out);
      for (const r of out) console.log('SEED', r.seed, JSON.stringify({ cards: r.info.cards, panel: r.info.panel, text: r.info.text.slice(0, 150), logs: r.logs }));
    }
    const good = results.filter(r => {
      const states = r.info.cards.map(c => c.split(':')[0]);
      return states.includes('revived') && states.includes('fell') && states.includes('never-down');
    });
    console.log('GOOD SEEDS:', good.map(r => r.seed).join(','));
  } finally { await b.close(); }
})().catch(e => { console.error(e); process.exit(1); });
