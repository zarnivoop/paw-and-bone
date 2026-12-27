const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
const URL = 'http://127.0.0.1:8765/';
const exe = process.env.CHROME_PATH;
const vis = async (p, sel) => p.locator(sel).isVisible().catch(() => false);
async function setPad(p, padIndex, id, buttons = {}) {
  await p.evaluate(([padIndex, id, buttons]) => {
    if (!window.__pads) window.__pads = [];
    let pad = window.__pads.find(x => x.index === padIndex);
    if (!pad) {
      pad = { connected: true, index: padIndex, id, mapping: 'standard', axes: [0,0,0,0], buttons: Array.from({length:17},()=>({pressed:false,value:0,touched:false})) };
      window.__pads.push(pad);
    }
    for (const [i, on] of Object.entries(buttons)) pad.buttons[i] = { pressed: !!on, value: on ? 1 : 0, touched: !!on };
  }, [padIndex, id, buttons]);
}
(async () => {
  const b = await chromium.launch({ executablePath: exe, headless: true, args: ['--no-sandbox','--disable-dev-shm-usage'] });
  try {
    // ---- 8BitDo D-input pad: physical A arrives as button 1, B as button 0 ----
    {
      const ctx = await b.newContext({ viewport: { width: 1280, height: 720 } });
      const p = await ctx.newPage();
      const errs = []; p.on('console', m => { if (m.type()==='error') errs.push(m.text()) }); p.on('pageerror', e => errs.push('PAGEERROR '+e.message));
      await p.addInitScript(() => {
        window.__pads = [];
        try { Object.defineProperty(navigator, 'getGamepads', { value: () => window.__pads, configurable: true }) } catch (e) {}
      });
      await p.goto(URL + '?v=0.12.3', { waitUntil: 'load' });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await p.waitForTimeout(350);
      const press = async (padIndex, btn, ms = 140) => {
        await setPad(p, padIndex, padIndex === 0 ? '8BitDo Pro 2' : '8BitDo SN30 Pro', { [btn]: true });
        await p.waitForTimeout(ms);
        await setPad(p, padIndex, padIndex === 0 ? '8BitDo Pro 2' : '8BitDo SN30 Pro', { [btn]: false });
        await p.waitForTimeout(160);
      };
      const state = () => p.evaluate(() => ({
        start: !document.getElementById('start').classList.contains('hidden'),
        lobby: !document.getElementById('lobby').classList.contains('hidden'),
        board: !document.getElementById('contract-board').classList.contains('hidden'),
        hud: !document.getElementById('hud').classList.contains('hidden'),
        focus: document.activeElement?.id,
        lbl: document.getElementById('start-btn').textContent,
        p1: document.querySelector('.slot[data-slot="0"]')?.innerText.replace(/\n+/g,' | ').slice(0,60),
        p2: document.querySelector('.slot[data-slot="1"]')?.innerText.replace(/\n+/g,' | ').slice(0,60),
        selected: document.querySelector('.scenario-node.selected')?.dataset.scenario || '',
        hint: document.getElementById('lobby-hint')?.innerText.slice(0,120)
      }));
      // reveal pad with A(1) press: start page should open hero select and join P1
      await press(0, 1);
      console.log('8BitDo physical A on start page ->', JSON.stringify(await state()));
      // D-pad right switches P1 hero
      await press(0, 15, 90);
      console.log('8BitDo D-pad right ->', JSON.stringify(await state()));
      // P2 joins with physical A(1) while P1 already joined: must NOT open Missions
      await press(1, 1);
      console.log('P2 joins with physical A ->', JSON.stringify(await state()));
      // P1 physical A(1) should now continue to Missions
      await press(0, 1);
      console.log('8BitDo physical A continue ->', JSON.stringify(await state()));
      // On Missions, physical A(1) should take the selected contract (not back)
      await press(0, 1);
      await p.waitForTimeout(500);
      console.log('8BitDo physical A on Missions ->', JSON.stringify(await state()));
      // Go back to hero select if board open by pressing Back/Select(8) from HUD? We'll test map separately.
      console.log('8BitDo errs:', errs);
      await ctx.close();
    }
    // ---- Board back with Back/Select(8), and confirm with physical A ----
    {
      const ctx = await b.newContext({ viewport: { width: 1280, height: 720 } });
      const p = await ctx.newPage();
      const errs = []; p.on('console', m => { if (m.type()==='error') errs.push(m.text()) }); p.on('pageerror', e => errs.push('PAGEERROR '+e.message));
      await p.addInitScript(() => {
        window.__pads = [{ connected: true, index: 0, id: '8BitDo Pro 2', mapping: 'standard', axes: [0,0,0,0], buttons: Array.from({length:17},()=>({pressed:false,value:0,touched:false})) }];
        try { Object.defineProperty(navigator, 'getGamepads', { value: () => window.__pads, configurable: true }) } catch (e) {}
      });
      await p.goto(URL + '?v=0.12.3', { waitUntil: 'load' });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await p.waitForTimeout(350);
      const press = async (btn, ms=140) => { await p.evaluate(btn => { window.__pads[0].buttons[btn] = { pressed:true, value:1, touched:true } }, btn); await p.waitForTimeout(ms); await p.evaluate(btn => { window.__pads[0].buttons[btn] = { pressed:false, value:0, touched:false } }, btn); await p.waitForTimeout(160); };
      await press(1); // start page physical A -> hero select + P1 join
      await press(1); // hero select -> Missions
      await p.waitForTimeout(300);
      console.log('on Missions:', await vis(p, '#contract-board'));
      await press(8, 120); // Back/Select -> hero select
      await p.waitForTimeout(300);
      console.log('Back/Select from Missions -> board:', await vis(p, '#contract-board'), 'lobby:', await vis(p, '#lobby'));
      console.log('board/back errors:', errs);
      await ctx.close();
    }
  } finally { await b.close(); }
})().catch(e => { console.error(e); process.exit(1); });
