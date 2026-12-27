const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
const path = require('path');
const OUT = path.resolve('docs/screenshots');
const URL = 'http://127.0.0.1:8765/';
const exe = process.env.CHROME_PATH;
(async()=>{
  const b = await chromium.launch({ executablePath: exe, headless: true, args: ['--no-sandbox','--disable-dev-shm-usage','--autoplay-policy=no-user-gesture-required'] });
  try {
    // start/about/lobby
    {
      const ctx = await b.newContext({ viewport: { width: 1280, height: 720 } });
      const p = await ctx.newPage();
      const errs=[]; p.on('console', m => { if (m.type()==='error') errs.push(m.text()) }); p.on('pageerror', e => errs.push('PAGEERROR '+e.message));
      await p.goto(URL + '?v=0.19.0', { waitUntil: 'load' });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden') && document.querySelector('.start-item.pad-focus'), { timeout: 30000 });
      await p.waitForTimeout(400);
      await p.screenshot({ path: path.join(OUT, 'start.png') });
      await p.keyboard.press('ArrowDown'); await p.waitForTimeout(140); await p.keyboard.press('ArrowDown'); await p.waitForTimeout(140); await p.keyboard.press('Enter'); await p.waitForTimeout(400);
      await p.screenshot({ path: path.join(OUT, 'about.png') });
      await p.keyboard.press('Escape'); await p.waitForTimeout(300);
      await p.keyboard.press('ArrowUp'); await p.waitForTimeout(140); await p.keyboard.press('ArrowUp'); await p.waitForTimeout(140);
      await p.keyboard.press('Enter'); await p.waitForTimeout(400);
      await p.keyboard.press('Enter'); await p.waitForTimeout(350);
      for (let i=0;i<2;i++){ await p.locator('.hero-arrow[data-hero-slot="0"][data-hero-dir="1"]').click(); await p.waitForTimeout(160); }
      await p.waitForTimeout(200);
      await p.screenshot({ path: path.join(OUT, 'lobby.png') });
      console.log('start/about/lobby captured; errs', errs);
      await ctx.close();
    }
    // default demo end
    {
      const ctx = await b.newContext({ viewport: { width: 1280, height: 720 } });
      const p = await ctx.newPage();
      const errs=[]; p.on('console', m => { if (m.type()==='error') errs.push(m.text()) }); p.on('pageerror', e => errs.push('PAGEERROR '+e.message));
      await p.goto(URL + '?demo=1&v=0.19.0', { waitUntil: 'load' });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await p.waitForSelector('#end:not(.hidden)', { timeout: 120000 }); await p.waitForTimeout(500);
      const info = await p.evaluate(() => ({
        end: document.getElementById('end').innerText.replace(/\n+/g,' | ').slice(0, 520),
        cards: [...document.querySelectorAll('#end-killers .killer-card')].map(c => c.dataset.state + ': ' + c.innerText.replace(/\n+/g,' | ').slice(0, 100)),
        picks: [...document.querySelectorAll('#end-picks .pick')].map(e => e.innerText.replace(/\n+/g,' ')),
        panel: (()=>{const el=document.getElementById('end-panel');const r=el.getBoundingClientRect();return {top:+r.top.toFixed(1),bottom:+r.bottom.toFixed(1),scrollH:el.scrollHeight,clientH:el.clientHeight}})()
      }));
      await p.screenshot({ path: path.join(OUT, 'end.png') });
      console.log('END', JSON.stringify(info), 'errs', errs);
      await ctx.close();
    }
    // seed 4 end-killers
    {
      const ctx = await b.newContext({ viewport: { width: 1280, height: 720 } });
      const p = await ctx.newPage();
      const errs=[]; p.on('console', m => { if (m.type()==='error') errs.push(m.text()) }); p.on('pageerror', e => errs.push('PAGEERROR '+e.message));
      await p.goto(URL + '?demo=1&seed=4&v=0.19.0', { waitUntil: 'load' });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await p.waitForSelector('#end:not(.hidden)', { timeout: 120000 }); await p.waitForTimeout(500);
      const info = await p.evaluate(() => ({
        end: document.getElementById('end').innerText.replace(/\n+/g,' | ').slice(0, 520),
        cards: [...document.querySelectorAll('#end-killers .killer-card')].map(c => c.dataset.state + ': ' + c.innerText.replace(/\n+/g,' | ').slice(0, 120)),
        picks: [...document.querySelectorAll('#end-picks .pick')].map(e => e.innerText.replace(/\n+/g,' ')),
        panel: (()=>{const el=document.getElementById('end-panel');const r=el.getBoundingClientRect();return {top:+r.top.toFixed(1),bottom:+r.bottom.toFixed(1),scrollH:el.scrollHeight,clientH:el.clientHeight}})()
      }));
      await p.screenshot({ path: path.join(OUT, 'end-killers.png') });
      console.log('SEED4', JSON.stringify(info), 'errs', errs);
      await ctx.close();
    }
    // stock guide (new blessings/weapons) from seed 6 camp
    {
      const ctx = await b.newContext({ viewport: { width: 1280, height: 720 } });
      const p = await ctx.newPage();
      const errs=[]; p.on('console', m => { if (m.type()==='error') errs.push(m.text()) }); p.on('pageerror', e => errs.push('PAGEERROR '+e.message));
      await p.goto(URL + '?demo=1&noauto=1&seed=6&v=0.19.0', { waitUntil: 'load' });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      let ready=false; for(let i=0;i<900;i++){ await p.waitForTimeout(30); ready=await p.evaluate(()=>((document.getElementById('hud-status')?.textContent)||'').includes("THE FENCE'S CAMP")&&!document.getElementById('shop-guide-btn')?.classList.contains('hidden')); if(ready) break; }
      if (ready) {
        await p.click('#shop-guide-btn'); await p.waitForSelector('#shop-guide:not(.hidden)', { timeout: 5000 }); await p.waitForTimeout(300);
        await p.screenshot({ path: path.join(OUT, 'shop-guide.png') });
        console.log('GUIDE captured', JSON.stringify(await p.evaluate(()=>({altars:[...document.querySelectorAll('#shop-guide .guide-card.blessing .shop-name')].map(e=>e.innerText),weapons:[...document.querySelectorAll('#shop-guide .guide-card.weapon .shop-name')].map(e=>e.innerText),panel:(()=>{const el=document.querySelector('#shop-guide .shop-guide-panel');const r=el.getBoundingClientRect();return {top:+r.top.toFixed(1),bottom:+r.bottom.toFixed(1),scrollH:el.scrollHeight,clientH:el.clientHeight}})()}))), 'errs', errs);
      } else console.log('GUIDE not ready');
      await ctx.close();
    }
  } finally { await b.close(); }
})().catch(e=>{ console.error(e); process.exit(1); });
