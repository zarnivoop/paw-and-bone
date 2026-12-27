const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
const URL = 'http://127.0.0.1:8765/';
const exe = process.env.CHROME_PATH;
const vis = async (p, sel) => p.locator(sel).isVisible().catch(() => false);
(async () => {
  const b = await chromium.launch({ executablePath: exe, headless: true, args: ['--no-sandbox','--disable-dev-shm-usage'] });
  try {
    // ---- keyboard + mouse ----
    {
      const ctx = await b.newContext({ viewport: { width: 1280, height: 720 } });
      const p = await ctx.newPage();
      const errs = []; p.on('console', m => { if (m.type()==='error') errs.push(m.text()) }); p.on('pageerror', e => errs.push('PAGEERROR '+e.message));
      await p.goto(URL + '?v=0.12.3', { waitUntil: 'load' });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await p.waitForTimeout(350);
      console.log('title:', await p.title());
      await p.keyboard.press('Enter'); await p.waitForTimeout(400);
      const s1 = await p.evaluate(() => ({
        lobby: !document.getElementById('lobby').classList.contains('hidden'),
        focus: document.activeElement?.id,
        primaryRing: document.getElementById('start-btn').classList.contains('pad-focus'),
        label: document.getElementById('start-btn').textContent,
        hint: document.getElementById('lobby-hint').innerText,
        panel: (()=>{const r=document.querySelector('.hero-select-panel').getBoundingClientRect();return {top:+r.top.toFixed(1),bottom:+r.bottom.toFixed(1)}})(),
        p1: document.querySelector('.slot[data-slot="0"]')?.innerText.replace(/\n+/g,' | ').slice(0,80),
        hintLines: (()=>{const el=document.getElementById('lobby-hint');return Math.round(el.getBoundingClientRect().height)})()
      }));
      console.log('ENTER opens hero select:', JSON.stringify(s1));
      // Enter joins P1
      await p.keyboard.press('Enter'); await p.waitForTimeout(350);
      const s2 = await p.evaluate(() => ({
        lobby: !document.getElementById('lobby').classList.contains('hidden'),
        board: !document.getElementById('contract-board').classList.contains('hidden'),
        focus: document.activeElement?.id,
        primaryRing: document.getElementById('start-btn').classList.contains('pad-focus'),
        label: document.getElementById('start-btn').textContent,
        hint: document.getElementById('lobby-hint').innerText,
        p1: document.querySelector('.slot[data-slot="0"]')?.innerText.replace(/\n+/g,' | ').slice(0,80),
        joinDisabled: document.getElementById('join-kbm').disabled
      }));
      console.log('ENTER joins P1:', JSON.stringify(s2));
      // Enter opens Missions
      await p.keyboard.press('Enter'); await p.waitForTimeout(450);
      console.log('ENTER continues -> board:', await vis(p, '#contract-board'), 'lobby hidden:', !(await vis(p, '#lobby')));
      // back -> hero select; click arrow, then click Open Missions
      await p.locator('#contract-back').click(); await p.waitForTimeout(350);
      const s3 = await p.evaluate(() => ({ lobby: !document.getElementById('lobby').classList.contains('hidden'), focus: document.activeElement?.id, ring: document.getElementById('start-btn').classList.contains('pad-focus'), hero: document.querySelector('.slot[data-slot="0"] .slot-name')?.textContent }));
      console.log('Back to hero select:', JSON.stringify(s3));
      await p.locator('.hero-arrow[data-hero-slot="0"][data-hero-dir="1"]').click(); await p.waitForTimeout(250);
      const s4 = await p.evaluate(() => ({ focus: document.activeElement?.id, ring: document.getElementById('start-btn').classList.contains('pad-focus'), hero: document.querySelector('.slot[data-slot="0"] .slot-name')?.textContent }));
      console.log('Click arrow -> hero:', JSON.stringify(s4));
      await p.screenshot({ path: 'docs/screenshots/lobby.png' });
      await p.locator('#start-btn').click(); await p.waitForTimeout(450);
      console.log('Click Open Missions -> board:', await vis(p, '#contract-board'));
      console.log('keyboard/mouse errs:', errs);
      await ctx.close();
    }
    // ---- simulated standard pad ----
    {
      const ctx = await b.newContext({ viewport: { width: 1280, height: 720 } });
      const p = await ctx.newPage();
      const errs = []; p.on('console', m => { if (m.type()==='error') errs.push(m.text()) }); p.on('pageerror', e => errs.push('PAGEERROR '+e.message));
      await p.addInitScript(() => {
        window.__pad = { connected: true, index: 0, id: 'Simulated Shield Controller', mapping: 'standard', axes: [0,0,0,0], buttons: Array.from({length:17},()=>({pressed:false,value:0,touched:false})) };
        try { Object.defineProperty(navigator, 'getGamepads', { value: () => [window.__pad], configurable: true }) } catch (e) {}
      });
      await p.goto(URL + '?v=0.12.3', { waitUntil: 'load' });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await p.waitForTimeout(350);
      const press = async (i, ms=130) => { await p.evaluate(i => { window.__pad.buttons[i] = { pressed:true, value:1, touched:true } }, i); await p.waitForTimeout(ms); await p.evaluate(i => { window.__pad.buttons[i] = { pressed:false, value:0, touched:false } }, i); await p.waitForTimeout(150); };
      const state = () => p.evaluate(() => ({
        start: !document.getElementById('start').classList.contains('hidden'),
        lobby: !document.getElementById('lobby').classList.contains('hidden'),
        board: !document.getElementById('contract-board').classList.contains('hidden'),
        focus: document.activeElement?.id,
        ring: document.getElementById('start-btn').classList.contains('pad-focus'),
        label: document.getElementById('start-btn').textContent,
        hint: document.getElementById('lobby-hint').innerText.slice(0,80),
        p1: document.querySelector('.slot[data-slot="0"]')?.innerText.replace(/\n+/g,' | ').slice(0,70)
      }));
      // pad A on start page opens hero select and joins P1
      await press(0);
      console.log('Pad A on start ->', JSON.stringify(await state()));
      // D-pad right switches hero
      await press(15, 80);
      console.log('Pad D-pad right ->', JSON.stringify(await state()));
      // A on joined pad should open Missions
      await press(0);
      console.log('Pad A on hero select ->', JSON.stringify(await state()));
      // back to hero select, test Start
      await p.locator('#contract-back').click(); await p.waitForTimeout(350);
      console.log('Back to hero select ->', JSON.stringify(await state()));
      await press(9, 80);
      console.log('Pad Start on hero select ->', JSON.stringify(await state()));
      console.log('pad errs:', errs);
      await ctx.close();
    }
  } finally { await b.close(); }
})().catch(e => { console.error(e); process.exit(1); });
