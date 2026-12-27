const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
const path = require('path');
const OUT = path.resolve('docs/screenshots');
const URL = 'http://127.0.0.1:8765/';
const exe = process.env.CHROME_PATH;
(async()=>{
  const b = await chromium.launch({ executablePath: exe, headless: true, args: ['--no-sandbox','--disable-dev-shm-usage'] });
  try {
    // start + about
    {
      const ctx = await b.newContext({ viewport: { width: 1280, height: 720 } });
      const p = await ctx.newPage();
      const errs = []; p.on('console', m => { if (m.type()==='error') errs.push(m.text()) }); p.on('pageerror', e => errs.push('PAGEERROR '+e.message));
      await p.goto(URL + '?v=0.12.1', { waitUntil: 'load' });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden') && document.querySelector('.start-item.pad-focus'), { timeout: 30000 });
      await p.waitForTimeout(350);
      await p.screenshot({ path: path.join(OUT, 'start.png') });
      await p.keyboard.press('ArrowDown'); await p.waitForTimeout(160);
      await p.keyboard.press('ArrowDown'); await p.waitForTimeout(160);
      await p.keyboard.press('Enter'); await p.waitForTimeout(400);
      await p.screenshot({ path: path.join(OUT, 'about.png') });
      console.log('start/about captured; errs', errs);
      await ctx.close();
    }
    // default demo end (end.png)
    {
      const ctx = await b.newContext({ viewport: { width: 1280, height: 720 } });
      const p = await ctx.newPage();
      const errs = []; p.on('console', m => { if (m.type()==='error') errs.push(m.text()) }); p.on('pageerror', e => errs.push('PAGEERROR '+e.message));
      await p.goto(URL + '?demo=1&v=0.12.1', { waitUntil: 'load' });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await p.waitForSelector('#end:not(.hidden)', { timeout: 120000 });
      await p.waitForTimeout(500);
      const info = await p.evaluate(() => ({
        totals: [...document.querySelectorAll('#end-totals .end-stat')].map(e => e.innerText.replace(/\n+/g, ' ')),
        cards: [...document.querySelectorAll('#end-killers .killer-card')].map(c => c.dataset.state + ': ' + c.innerText.replace(/\n+/g, ' | ').slice(0, 110)),
        panel: (()=>{const el=document.getElementById('end-panel');const r=el.getBoundingClientRect();return {top:+r.top.toFixed(1),bottom:+r.bottom.toFixed(1),scrollH:el.scrollHeight,clientH:el.clientHeight}})(),
        picks: [...document.querySelectorAll('#end-picks .pick')].map(e => e.innerText.replace(/\n+/g, ' ')),
      }));
      await p.screenshot({ path: path.join(OUT, 'end.png') });
      console.log('END', JSON.stringify(info));
      console.log('end errs', errs);
      await ctx.close();
    }
    // seeded end-killers (revived + fell + never-down)
    {
      const ctx = await b.newContext({ viewport: { width: 1280, height: 720 } });
      const p = await ctx.newPage();
      const errs = []; p.on('console', m => { if (m.type()==='error') errs.push(m.text()) }); p.on('pageerror', e => errs.push('PAGEERROR '+e.message));
      await p.goto(URL + '?demo=1&seed=305419896&v=0.12.1', { waitUntil: 'load' });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await p.waitForSelector('#end:not(.hidden)', { timeout: 120000 });
      await p.waitForTimeout(500);
      const info = await p.evaluate(() => ({
        totals: [...document.querySelectorAll('#end-totals .end-stat')].map(e => e.innerText.replace(/\n+/g, ' ')),
        cards: [...document.querySelectorAll('#end-killers .killer-card')].map(c => c.dataset.state + ': ' + c.innerText.replace(/\n+/g, ' | ').slice(0, 110)),
        panel: (()=>{const el=document.getElementById('end-panel');const r=el.getBoundingClientRect();return {top:+r.top.toFixed(1),bottom:+r.bottom.toFixed(1),scrollH:el.scrollHeight,clientH:el.clientHeight}})(),
        picks: [...document.querySelectorAll('#end-picks .pick')].map(e => e.innerText.replace(/\n+/g, ' ')),
      }));
      await p.screenshot({ path: path.join(OUT, 'end-killers.png') });
      console.log('SEEDED', JSON.stringify(info));
      console.log('seed errs', errs);
      await ctx.close();
    }
  } finally { await b.close(); }
})().catch(e => { console.error(e); process.exit(1); });
