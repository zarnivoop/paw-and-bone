const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
const URL = 'http://127.0.0.1:8765/';
const exe = process.env.CHROME_PATH;
const visible = async (p, sel) => p.locator(sel).isVisible().catch(() => false);
(async () => {
  const b = await chromium.launch({ executablePath: exe, headless: true, args: ['--no-sandbox', '--disable-dev-shm-usage'] });
  try {
    // --- layout across viewports ---
    for (const [w, h, dpr] of [[3840,2160,1],[3840,2000,1],[1920,1080,1],[2560,1440,1],[1280,720,1],[3840,2160,2]]) {
      const p = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: dpr });
      const errs = []; p.on('console', m => { if (m.type()==='error') errs.push(m.text()) }); p.on('pageerror', e => errs.push('PAGEERROR '+e.message));
      await p.goto(URL, { waitUntil: 'load' });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await p.waitForTimeout(300);
      const info = await p.evaluate(() => {
        const sr = document.getElementById('stage').getBoundingClientRect();
        const panel = document.querySelector('.start-panel').getBoundingClientRect();
        const fbtn = document.getElementById('fullscreen-btn').getBoundingClientRect();
        const hint = document.querySelector('.start-hint').getBoundingClientRect();
        return { inner:[innerWidth,innerHeight], vv: window.visualViewport ? [+visualViewport.width.toFixed(1), +visualViewport.height.toFixed(1)] : null,
          stage:{left:+sr.left.toFixed(1),top:+sr.top.toFixed(1),width:+sr.width.toFixed(1),height:+sr.height.toFixed(1)},
          panel:{left:+panel.left.toFixed(1),right:+panel.right.toFixed(1),top:+panel.top.toFixed(1),bottom:+panel.bottom.toFixed(1)},
          fbtn:{top:+fbtn.top.toFixed(1),bottom:+fbtn.bottom.toFixed(1),w:+fbtn.width.toFixed(1)}, hint:{top:+hint.top.toFixed(1),bottom:+hint.bottom.toFixed(1)} };
      });
      const cx = info.stage.left + info.stage.width/2, cy = info.stage.top + info.stage.height/2;
      const centerErr = [Math.abs(cx - w/2), Math.abs(cy - h/2)].map(n => +n.toFixed(2));
      const fits = info.stage.left >= -0.5 && info.stage.top >= -0.5 && info.stage.left + info.stage.width <= w + 0.5 && info.stage.top + info.stage.height <= h + 0.5;
      const panelIn = info.panel.left >= info.stage.left-0.5 && info.panel.right <= info.stage.left+info.stage.width+0.5 && info.panel.top >= info.stage.top-0.5 && info.panel.bottom <= info.stage.top+info.stage.height+0.5;
      const fill = (info.stage.width / w).toFixed(3) + 'x' + (info.stage.height / h).toFixed(3);
      console.log(`LAYOUT ${w}x${h}@${dpr} centerErr=${centerErr} fits=${fits} fill=${fill} panelIn=${panelIn} hintBottom=${info.hint.bottom} errs=${errs.length}`);
      await p.close();
    }

    // --- mouse activation at 1080p ---
    const p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
    const errs = []; p.on('console', m => { if (m.type()==='error') errs.push(m.text()) }); p.on('pageerror', e => errs.push('PAGEERROR '+e.message));
    await p.goto(URL, { waitUntil: 'load' });
    await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
    // click very early on purpose: ensure no startup dead window
    await p.locator('#menu-unlocks').click();
    await p.waitForTimeout(350);
    console.log('EARLY click Unlocks -> ledger:', await visible(p, '#ledger'));
    await p.locator('#ledger-close').click(); await p.waitForTimeout(250);
    console.log('ledger-close -> hidden:', !(await visible(p, '#ledger')), 'focus:', await p.evaluate(() => document.activeElement?.id));

    await p.locator('#menu-about').click(); await p.waitForTimeout(300);
    console.log('click About -> about:', await visible(p, '#about'));
    await p.locator('#about-close').click(); await p.waitForTimeout(250);
    console.log('about-close -> hidden:', !(await visible(p, '#about')), 'focus:', await p.evaluate(() => document.activeElement?.id));

    // pointerup-only (no click) should still activate menu because bindPress listens to pointerup
    await p.evaluate(() => {
      const el = document.getElementById('menu-about');
      el.dispatchEvent(new PointerEvent('pointerup', { bubbles: true, pointerType: 'mouse', button: 0 }));
    });
    await p.waitForTimeout(300);
    console.log('pointerup-only About -> about:', await visible(p, '#about'));
    await p.locator('#about-close').click(); await p.waitForTimeout(250);

    // delegated fallback: map node click without native click
    await p.locator('#menu-new').click(); await p.waitForTimeout(300);
    console.log('click New Game -> lobby:', await visible(p, '#lobby'), 'start hidden:', !(await visible(p, '#start')));
    await p.locator('#join-kbm').click(); await p.waitForTimeout(200);
    console.log('click Join -> label:', (await p.locator('#join-kbm').innerText()).trim());
    await p.locator('#start-btn').click(); await p.waitForTimeout(350);
    console.log('click Join & pick -> board:', await visible(p, '#contract-board'));
    // pick a scenario pin via pointerup-only: should synthesize click and select pin
    const nodes = p.locator('.scenario-node');
    console.log('scenario nodes:', await nodes.count());
    if (await nodes.count() > 1) {
      const before = await p.locator('.scenario-node.pad-focus, .scenario-node.selected').count();
      await p.evaluate(() => {
        const n = document.querySelectorAll('.scenario-node')[1];
        n.dispatchEvent(new PointerEvent('pointerup', { bubbles: true, pointerType: 'mouse', button: 0 }));
      });
      await p.waitForTimeout(500);
      console.log('pointerup-only node -> detail changed:', (await p.locator('#scenario-detail').innerText()).slice(0, 80).replace(/\n+/g, ' | '));
    }
    await p.locator('#contract-back').click(); await p.waitForTimeout(300);
    console.log('contract-back -> lobby:', await visible(p, '#lobby'));
    if (await visible(p, '#lobby')) { await p.locator('#lobby-back').click(); await p.waitForTimeout(350); }
    console.log('lobby-back -> start:', await visible(p, '#start'));

    // controller test + fullscreen button
    await p.locator('#pad-test-btn').click(); await p.waitForTimeout(200);
    console.log('Controller test -> overlay:', await visible(p, '#pad-test'));
    await p.locator('#pad-test-close').click(); await p.waitForTimeout(250);
    console.log('pad-test-close -> hidden:', !(await visible(p, '#pad-test')), 'focus:', await p.evaluate(() => document.activeElement?.id));
    await p.locator('#fullscreen-btn').click(); await p.waitForTimeout(600);
    const fs = await p.evaluate(() => ({ el: !!(document.fullscreenElement || document.webkitFullscreenElement), btn: document.getElementById('fullscreen-btn').textContent }));
    console.log('fullscreen click:', JSON.stringify(fs));
    if (fs.el) { await p.locator('#fullscreen-btn').click(); await p.waitForTimeout(400); console.log('fullscreen click again -> btn:', await p.locator('#fullscreen-btn').innerText()); }

    // keyboard nav: ArrowDown twice to About, Enter opens once
    await p.waitForTimeout(250);
    await p.keyboard.press('ArrowDown'); await p.waitForTimeout(150);
    await p.keyboard.press('ArrowDown'); await p.waitForTimeout(150);
    console.log('2x ArrowDown focus:', await p.evaluate(() => document.activeElement?.id), 'padfocus:', await p.evaluate(() => [...document.querySelectorAll('.start-item')].map(e => e.classList.contains('pad-focus'))));
    await p.keyboard.press('Enter'); await p.waitForTimeout(400);
    console.log('Enter on About -> about:', await visible(p, '#about'), 'start still:', await visible(p, '#start'), 'focus:', await p.evaluate(() => document.activeElement?.id));
    await p.keyboard.press('Escape'); await p.waitForTimeout(300);
    console.log('Esc closes about:', !(await visible(p, '#about')), 'refocus:', await p.evaluate(() => document.activeElement?.id));

    // F toggles fullscreen
    await p.keyboard.press('KeyF'); await p.waitForTimeout(500);
    console.log('F -> fs:', await p.evaluate(() => !!document.fullscreenElement), 'btn:', await p.locator('#fullscreen-btn').innerText());
    if (await p.evaluate(() => !!document.fullscreenElement)) { await p.keyboard.press('KeyF'); await p.waitForTimeout(400); console.log('F again -> fs:', await p.evaluate(() => !!document.fullscreenElement)); }
    console.log('console errors:', errs);
    await p.close();

    // --- touch / TV-like context ---
    const ctx = await b.newContext({ viewport: { width: 1920, height: 1080 }, hasTouch: true, userAgent: 'Mozilla/5.0 (Linux; Android 11; SHIELD Android TV Build/RQ1A) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36' });
    const tp = await ctx.newPage();
    const terrs = []; tp.on('console', m => { if (m.type()==='error') terrs.push(m.text()) }); tp.on('pageerror', e => terrs.push('PAGEERROR '+e.message));
    await tp.goto(URL, { waitUntil: 'load' });
    await tp.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
    await tp.waitForTimeout(300);
    console.log('TV media:', await tp.evaluate(() => ({ hoverNone: matchMedia('(hover: none)').matches, coarse: matchMedia('(pointer: coarse)').matches, ua: navigator.userAgent.slice(0, 40) })));
    await tp.locator('#menu-unlocks').tap(); await tp.waitForTimeout(500);
    console.log('TV tap Unlocks -> ledger:', await visible(tp, '#ledger'), 'fullscreen:', await tp.evaluate(() => !!(document.fullscreenElement || document.webkitFullscreenElement)), 'btn:', await tp.locator('#fullscreen-btn').innerText());
    if (await visible(tp, '#ledger')) { await tp.locator('#ledger-close').tap(); await tp.waitForTimeout(400); }
    await tp.locator('#menu-about').tap(); await tp.waitForTimeout(400);
    console.log('TV tap About -> about:', await visible(tp, '#about'));
    console.log('TV console errors:', terrs);
    await ctx.close();
  } finally { await b.close(); }
})().catch(e => { console.error(e); process.exit(1); });
