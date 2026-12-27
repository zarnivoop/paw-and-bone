// v0.19.0 blessing pass 2 probe: all 16 blessing icons, the new altar cards and
// stock guide, Quick Wit / Sure Footed / Second Helping / Nine Lives redemption,
// pause + HUD readouts, the Quick Wit cooldown, and the Nine Lives lethal save.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
const BASE = 'http://127.0.0.1:8765/';
const V = '0.19.0';
const OUT = 'docs/screenshots';
const exe = process.env.CHROME_PATH;
const BLESSING_ICONS = ['heart', 'feather', 'scroll', 'hourglass', 'upgrade', 'clover', 'bell', 'hawkeye', 'warmmilk', 'magnet', 'fury', 'glasscannon', 'quickwit', 'surefooted', 'secondhelping', 'ninelives'];
const PICKUP_SEQ = [[104, 112], [216, 112], [64, 90], [256, 90]]; // map 3 cursed cache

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
  await p.waitForTimeout(650);
}

async function installQa(p, rosters) {
  await p.route('**/js/data.js*', async (route) => {
    const resp = await route.fetch();
    let body = await resp.text();
    body = body.replace(/export const FLOOR_ROSTERS = \{[\s\S]*?\n\}/, `export const FLOOR_ROSTERS = ${rosters}`);
    await route.fulfill({ response: resp, body, headers: { ...resp.headers(), 'content-type': 'text/javascript' } });
  });
  await p.route('**/js/main.js*', async (route) => {
    const resp = await route.fetch();
    let body = await resp.text();
    body += `\nwindow.__qaV17 = {
      teleport(slot, x, y) { engine.setSpawn(slot, x, y); snap = engine.snapshot(); prev = capturePrev(snap); updateHud(snap); updateMapPrompt(); },
      seed(s) { run.seed = s; run.picks = []; run.buys = []; run.curseSeen = 0; run.floorCurses = 0; snap = engine.init(s, run.activeMask); for (let i = 0; i < 4; i++) if (run.activeMask & (1 << i)) engine.setHero(i, run.heroes[i]); loadCombatMap(run.floor); },
      info() {
        const p = snap && snap.players[0];
        const guideEl = document.getElementById('shop-guide');
        const promptEl = document.getElementById('map-prompt');
        return {
          mapKind, mode, floor: snap && snap.floor,
          shopOptions: run && run.shopOptions ? run.shopOptions.slice() : null,
          pickups: snap ? snap.pickups.map((k) => ({ kind: k.kind, x: k.x, y: k.y })) : [],
          player: p ? { x: p.x, y: p.y, hp: p.hp, maxHp: p.maxHp, curse: p.curse, risk: p.risk, pack: p.blessingPack, pack2: p.blessingPack2, pack3: p.blessingPack3, lives: p.lives, abilityCd: p.abilityCd, abilityId: p.abilityId } : null,
          guide: !!guideEl && !guideEl.classList.contains('hidden'),
          guideText: guideEl && !guideEl.classList.contains('hidden') ? guideEl.innerText.replace(/\\n+/g, ' | ') : '',
          prompt: promptEl ? { hidden: promptEl.classList.contains('hidden'), text: promptEl.innerText.replace(/\\n+/g, ' | ') } : null,
          guideOpen,
          toast: document.getElementById('toast') ? document.getElementById('toast').innerText : '',
          status: document.getElementById('hud-status') ? document.getElementById('hud-status').innerText : '',
        };
      },
      stats() { const st = engine.runStats(); return { downs: st.players.map((q) => q.downs), hp: snap.players.map((q) => q.hp), lives: snap.players.map((q) => q.lives), phase: snap.phase }; },
    };\n`;
    await route.fulfill({ response: resp, body, headers: { ...resp.headers(), 'content-type': 'text/javascript' } });
  });
}

const info = (p) => p.evaluate(() => window.__qaV17.info());
const stats = (p) => p.evaluate(() => window.__qaV17.stats());
const promptOf = (p) => p.evaluate(() => {
  const el = document.getElementById('map-prompt');
  return { hidden: el.classList.contains('hidden'), text: el.innerText.replace(/\n+/g, ' | ') };
});
const hudP0 = (p) => p.evaluate(() => {
  const card = document.querySelector('#hud-top .pcard[data-slot="0"]');
  return {
    text: card ? card.innerText.replace(/\n+/g, ' | ') : '',
    lives: card ? [...card.querySelectorAll('.hearts .ward.lives')].map((e) => e.innerText) : [],
    abilityCd: card?.querySelector('.pability')?.getAttribute('data-cd') || '',
    abilityClass: card?.querySelector('.pability')?.className || '',
  };
});
const pauseText = async (p) => {
  await p.waitForSelector('#pause:not(.hidden)', { timeout: 5000 });
  await p.waitForTimeout(320);
  return p.evaluate(() => ({
    text: document.getElementById('pause').innerText.replace(/\n+/g, ' | ').slice(0, 2200),
    icons: [...document.querySelectorAll('#pause img')].map((i) => i.getAttribute('src')).filter((s) => /assets\/items\//.test(s)),
  }));
};

async function pickCurses(p) {
  for (const [x, y] of PICKUP_SEQ) {
    await p.evaluate(([px, py]) => window.__qaV17.teleport(0, px, py), [x, y]);
    await p.waitForTimeout(220);
    await p.keyboard.press('Space');
    await p.waitForTimeout(280);
  }
}

async function enterCamp(p) {
  await p.evaluate(() => window.__qaV17.teleport(0, 98, 140));
  await p.waitForFunction(() => window.__qaV17.info().mapKind === 'shop', { timeout: 5000 });
  await p.waitForTimeout(420);
}

async function openAtAltar(p, x, y) {
  await p.evaluate(([px, py]) => window.__qaV17.teleport(0, px, py), [x, y]);
  await p.waitForTimeout(320);
}

(async () => {
  const b = await chromium.launch({ executablePath: exe, headless: true, args: ['--no-sandbox', '--disable-dev-shm-usage', '--autoplay-policy=no-user-gesture-required'] });
  try {
    const errors = [];

    // Boot: version, no console/page errors, all 16 blessing icons HTTP 200.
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
      if (!/v0\.17\.0/.test(boot.title)) errors.push('title does not carry v0.19.0: ' + boot.title);
      const iconStatus = [];
      for (const n of BLESSING_ICONS) {
        const r = await p.request.get(`${BASE}assets/items/${n}.png`);
        iconStatus.push(`${r.status()} ${n}.png`);
        if (r.status() !== 200) errors.push(`blessing icon ${n}.png is HTTP ${r.status()}`);
      }
      console.log('BLESSING ICONS', JSON.stringify(iconStatus), 'bad:', JSON.stringify(bad), 'logs:', JSON.stringify(logs.slice(0, 4)));
      errors.push(...logs, ...bad);
      await p.close();
    }

    // A. Camp altars with new blessings; Sure Footed + Quick Wit x3; guide + pause.
    {
      const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
      const logs = [], bad = [];
      p.on('console', (m) => { if (m.type() === 'error') logs.push(m.text()); });
      p.on('pageerror', (e) => logs.push('PAGEERROR ' + e.message));
      p.on('response', (r) => { if (r.status() >= 400) bad.push(r.status() + ' ' + r.url()); });
      await installQa(p, '{ 3: [], 4: [] }');
      await p.goto(BASE + '?v=' + V, { waitUntil: 'load', timeout: 30000 });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await enterSelect(p);
      await takeContract(p, 'vault');
      await p.evaluate(() => window.__qaV17.seed(3));
      await p.waitForTimeout(380);
      let st = await info(p);
      console.log('A MAP3', JSON.stringify({ pickups: st.pickups, status: st.status }));
      if (JSON.stringify(st.pickups.map((k) => k.kind)) !== JSON.stringify([3, 4, 5, 6])) errors.push('A: map 3 pickups are not [3,4,5,6]: ' + JSON.stringify(st.pickups));
      await pickCurses(p);
      st = await info(p);
      console.log('A PICKS', JSON.stringify({ curse: st.player.curse, risk: st.player.risk, hp: st.player.hp }));
      if (st.player.curse !== 60 || st.player.risk !== 8) errors.push('A: four map-3 curses were not picked: ' + JSON.stringify(st.player));
      await enterCamp(p);
      st = await info(p);
      console.log('A CAMP', JSON.stringify({ mapKind: st.mapKind, options: st.shopOptions, status: st.status }));
      if (st.mapKind !== 'shop') errors.push('A: did not enter the camp');
      if (JSON.stringify(st.shopOptions) !== JSON.stringify([14, 13, 7])) errors.push('A: seed 3 camp options should be [14,13,7], got ' + JSON.stringify(st.shopOptions));

      // Sure Footed altar prompt + camp screenshot.
      await openAtAltar(p, 160, 92);
      const sfPrompt = await promptOf(p);
      console.log('A SUREFOOTED PROMPT', JSON.stringify(sfPrompt));
      if (sfPrompt.hidden || !/BLESSING ALTAR/.test(sfPrompt.text) || !/Sure Footed/.test(sfPrompt.text) || !/movement slows/.test(sfPrompt.text) || !/Redeem Lead Boots at the Sure Footed altar/.test(sfPrompt.text)) errors.push('A: Sure Footed altar prompt is wrong: ' + JSON.stringify(sfPrompt));
      await p.screenshot({ path: `${OUT}/blessings-altar.png` });

      // Stock guide shows the new blessings with icons and descriptions.
      await p.keyboard.press('KeyH');
      await p.waitForSelector('#shop-guide:not(.hidden)', { timeout: 5000 });
      await p.waitForTimeout(320);
      const guide = await p.evaluate(() => ({
        text: document.getElementById('shop-guide').innerText.replace(/\n+/g, ' | '),
        icons: [...document.querySelectorAll('#shop-guide img')].map((i) => i.getAttribute('src')),
      }));
      console.log('A GUIDE', guide.text.slice(0, 760));
      for (const name of ['Sure Footed', 'Quick Wit', 'Lucky Bell', 'Ability cooldowns are 15% shorter per stack', 'movement slows', 'Gain 2 shields; each absorbs the next hit.']) {
        if (!guide.text.includes(name)) errors.push(`A: stock guide missing ${name}`);
      }
      for (const icon of ['assets/items/surefooted.png', 'assets/items/quickwit.png', 'assets/items/bell.png']) {
        if (!guide.icons.includes(icon)) errors.push(`A: stock guide missing icon ${icon}`);
      }
      await p.screenshot({ path: `${OUT}/blessings-guide.png` });
      await p.keyboard.press('KeyH');
      await p.waitForFunction(() => !window.__qaV17.info().guide, { timeout: 4000 });
      await p.waitForTimeout(240);

      // Redeem Sure Footed once (altar 1), then Quick Wit three times (altar 2).
      await openAtAltar(p, 160, 92);
      await p.keyboard.press('Space');
      await p.waitForTimeout(380);
      st = await info(p);
      console.log('A AFTER SUREFOOTED', JSON.stringify({ pack3: st.player.pack3, curse: st.player.curse, risk: st.player.risk }));
      if (st.player.pack3 !== 16 || st.player.curse !== 56 || st.player.risk !== 6) errors.push('A: Sure Footed redemption state is wrong: ' + JSON.stringify(st.player));
      await openAtAltar(p, 184, 98);
      const qwPrompt = await promptOf(p);
      if (qwPrompt.hidden || !/Quick Wit/.test(qwPrompt.text) || !/shorter per stack/.test(qwPrompt.text)) errors.push('A: Quick Wit altar prompt is wrong: ' + JSON.stringify(qwPrompt));
      for (let i = 0; i < 3; i++) {
        await p.keyboard.press('Space');
        await p.waitForTimeout(380);
      }
      st = await info(p);
      console.log('A AFTER QUICK WIT x3', JSON.stringify({ pack3: st.player.pack3, pack2: st.player.pack2, curse: st.player.curse, risk: st.player.risk }));
      if (st.player.pack3 !== 19) errors.push('A: Quick Wit x3 + Sure Footed should pack3=19, got ' + st.player.pack3);
      if ((st.player.pack2 & 0xffff) !== 0) errors.push('A: low pack2 leaked into blessings 9-12: ' + st.player.pack2);
      if (st.player.curse !== 0 || st.player.risk !== 0) errors.push('A: curses should all be redeemed: ' + JSON.stringify(st.player));

      // Pause shows both new blessings and the effective Quick Wit cooldown.
      await p.keyboard.press('Escape');
      const pause = await pauseText(p);
      console.log('A PAUSE', pause.text.slice(0, 900));
      for (const s of ['Quick Wit ×3', 'Sure Footed', 'Quick Wit ×0.55', 'base 5.0s', '(2.8s)', 'No curses right now.']) {
        if (!pause.text.includes(s)) errors.push(`A: pause missing ${s}`);
      }
      if (/9 LIVES/.test(pause.text)) errors.push('A: pause shows 9 LIVES without Nine Lives');
      for (const icon of ['assets/items/quickwit.png', 'assets/items/surefooted.png']) {
        if (!pause.icons.includes(icon)) errors.push(`A: pause missing blessing icon ${icon}: ${JSON.stringify(pause.icons)}`);
      }
      await p.screenshot({ path: `${OUT}/blessings.png` });
      await p.keyboard.press('Escape');
      await p.waitForFunction(() => document.getElementById('pause').classList.contains('hidden'), { timeout: 4000 });
      await p.waitForTimeout(260);

      // Quick Wit: Pounce (base 5.0s) now starts on a 5.0 * 0.55 = 2.75s cooldown.
      await p.keyboard.press('KeyQ');
      await p.waitForTimeout(120);
      st = await info(p);
      const hud = await hudP0(p);
      console.log('A Q AFTER QUICK WIT', JSON.stringify({ abilityCd: st.player.abilityCd, hud }));
      if (!(st.player.abilityCd > 2.4 && st.player.abilityCd <= 2.75)) errors.push('A: Quick Wit cooldown should start at 2.75s, got ' + st.player.abilityCd);
      if (!/cooling/.test(hud.abilityClass)) errors.push('A: HUD ability is not cooling after Q: ' + hud.abilityClass);
      if (!(Number(hud.abilityCd) > 2.4 && Number(hud.abilityCd) <= 2.75)) errors.push('A: HUD ability cooldown is not the Quick Wit value: ' + hud.abilityCd);
      console.log('A errors:', JSON.stringify(logs.slice(0, 5)), 'bad:', JSON.stringify(bad.slice(0, 5)));
      errors.push(...logs, ...bad);
      await p.close();
    }

    // B. Second Helping x2 + Nine Lives x2; the save feedback on map 4 and the down after.
    {
      const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
      const logs = [], bad = [];
      p.on('console', (m) => { if (m.type() === 'error') logs.push(m.text()); });
      p.on('pageerror', (e) => logs.push('PAGEERROR ' + e.message));
      p.on('response', (r) => { if (r.status() >= 400) bad.push(r.status() + ' ' + r.url()); });
      await installQa(p, '{ 3: [], 4: [] }');
      await p.goto(BASE + '?v=' + V, { waitUntil: 'load', timeout: 30000 });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await enterSelect(p);
      await takeContract(p, 'vault');
      await p.evaluate(() => window.__qaV17.seed(117));
      await p.waitForTimeout(380);
      let st = await info(p);
      if (JSON.stringify(st.pickups.map((k) => k.kind)) !== JSON.stringify([3, 4, 5, 6])) errors.push('B: map 3 pickups are not [3,4,5,6]: ' + JSON.stringify(st.pickups));
      await pickCurses(p);
      await enterCamp(p);
      st = await info(p);
      console.log('B CAMP', JSON.stringify({ mapKind: st.mapKind, options: st.shopOptions, status: st.status }));
      if (JSON.stringify(st.shopOptions) !== JSON.stringify([15, 16, 6])) errors.push('B: seed 117 camp options should be [15,16,6], got ' + JSON.stringify(st.shopOptions));

      // Nine Lives twice (altar 2).
      await openAtAltar(p, 184, 98);
      const nlPrompt = await promptOf(p);
      console.log('B NINE LIVES PROMPT', JSON.stringify(nlPrompt));
      if (nlPrompt.hidden || !/BLESSING ALTAR/.test(nlPrompt.text) || !/Nine Lives/.test(nlPrompt.text) || !/lethal hit/.test(nlPrompt.text) || !/Redeem Lead Boots at the Nine Lives altar/.test(nlPrompt.text)) errors.push('B: Nine Lives altar prompt is wrong: ' + JSON.stringify(nlPrompt));
      for (let i = 0; i < 2; i++) {
        await p.keyboard.press('Space');
        await p.waitForTimeout(380);
      }
      st = await info(p);
      console.log('B AFTER NINE LIVES x2', JSON.stringify({ pack3: st.player.pack3, lives: st.player.lives, curse: st.player.curse, risk: st.player.risk }));
      if ((st.player.pack3 >>> 12) !== 2) errors.push('B: Nine Lives x2 should be pack3 nibble 16=2, got pack3 ' + st.player.pack3);
      if (st.player.lives !== 2) errors.push('B: two Nine Lives stacks should give 2 lives, got ' + st.player.lives);
      if (st.player.curse !== 48 || st.player.risk !== 4) errors.push('B: two redemptions should leave two curses: ' + JSON.stringify(st.player));

      // Second Helping twice (altar 1).
      await openAtAltar(p, 160, 92);
      const shPrompt = await promptOf(p);
      console.log('B SECOND HELPING PROMPT', JSON.stringify(shPrompt));
      if (shPrompt.hidden || !/BLESSING ALTAR/.test(shPrompt.text) || !/Second Helping/.test(shPrompt.text) || !/extra heart/.test(shPrompt.text) || !/Redeem Dull Claws at the Second Helping altar/.test(shPrompt.text)) errors.push('B: Second Helping altar prompt is wrong: ' + JSON.stringify(shPrompt));
      for (let i = 0; i < 2; i++) {
        await p.keyboard.press('Space');
        await p.waitForTimeout(380);
      }
      st = await info(p);
      console.log('B AFTER SECOND HELPING x2', JSON.stringify({ pack3: st.player.pack3, lives: st.player.lives, curse: st.player.curse, risk: st.player.risk }));
      if (st.player.pack3 !== 8704) errors.push('B: Second Helping x2 + Nine Lives x2 should be pack3=8704, got ' + st.player.pack3);
      if (st.player.curse !== 0 || st.player.risk !== 0) errors.push('B: curses should all be redeemed: ' + JSON.stringify(st.player));

      // Leave the camp through the north door; Nine Lives refills to 2 on map 4.
      await p.evaluate(() => window.__qaV17.teleport(0, 160, 34));
      try {
        await p.waitForFunction(() => { const i = window.__qaV17.info(); return i.floor === 4 && i.mapKind === 'combat'; }, { timeout: 2500 });
      } catch {
        await p.evaluate(() => window.__qaV17.teleport(0, 160, 62));
        await p.keyboard.down('KeyW');
        await p.waitForTimeout(900);
        await p.keyboard.up('KeyW');
        await p.waitForFunction(() => { const i = window.__qaV17.info(); return i.floor === 4 && i.mapKind === 'combat'; }, { timeout: 5000 });
      }
      await p.waitForTimeout(500);
      st = await info(p);
      console.log('B MAP4', JSON.stringify({ floor: st.floor, mapKind: st.mapKind, lives: st.player.lives, hp: st.player.hp, status: st.status }));
      if (st.floor !== 4 || st.mapKind !== 'combat') errors.push('B: did not reach map 4 after the camp: ' + JSON.stringify({ floor: st.floor, mapKind: st.mapKind }));
      if (st.player.lives !== 2) errors.push('B: Nine Lives should refill to 2 on map 4, got ' + st.player.lives);

      // Vault floor spikes: first lethal hit is caught (lives 2 -> 1, hp 1).
      await p.evaluate(() => window.__qaV17.teleport(0, 262, 118));
      await p.waitForFunction(() => { const i = window.__qaV17.info(); return i.player.lives === 1 && i.player.hp > 0; }, { timeout: 12000, polling: 30 });
      const saveInfo = await info(p);
      const saveHud = await hudP0(p);
      await p.screenshot({ path: `${OUT}/nine-lives.png` });
      console.log('B NINE LIVES SAVE', JSON.stringify({ hp: saveInfo.player.hp, lives: saveInfo.player.lives, toast: saveInfo.toast, hud: saveHud.text.slice(0, 180), livesChips: saveHud.lives }));
      if (saveInfo.player.hp !== 1) errors.push('B: a caught lethal hit should leave 1 heart, got ' + saveInfo.player.hp);
      if (saveInfo.player.lives !== 1) errors.push('B: a caught lethal hit should spend one life, got ' + saveInfo.player.lives);
      if (!/used Nine Lives and hangs on with 1 heart/.test(saveInfo.toast)) errors.push('B: Nine Lives toast missing: ' + JSON.stringify(saveInfo.toast));
      if (!saveHud.lives.includes('9 LIVES ×1')) errors.push('B: HUD should show 9 LIVES ×1 after the save: ' + JSON.stringify(saveHud.lives));
      let stat = await stats(p);
      if (stat.downs[0] !== 0) errors.push('B: the caught hit must not count as a down: ' + JSON.stringify(stat));
      if (saveInfo.player.hp === 0) errors.push('B: hero went down on the caught hit');

      // Pause after the save: Second Helping ×2, Nine Lives ×2, 9 LIVES ×1.
      await p.keyboard.press('Escape');
      const pause = await pauseText(p);
      console.log('B PAUSE', pause.text.slice(0, 900));
      for (const s of ['Second Helping ×2', 'Nine Lives ×2', '9 LIVES ×1']) {
        if (!pause.text.includes(s)) errors.push(`B: pause missing ${s}`);
      }
      for (const icon of ['assets/items/secondhelping.png', 'assets/items/ninelives.png']) {
        if (!pause.icons.includes(icon)) errors.push(`B: pause missing blessing icon ${icon}: ${JSON.stringify(pause.icons)}`);
      }
      await p.screenshot({ path: `${OUT}/second-helping.png` });
      await p.keyboard.press('Escape');
      await p.waitForFunction(() => document.getElementById('pause').classList.contains('hidden'), { timeout: 4000 });
      await p.waitForTimeout(280);

      // Second lethal hit spends the last life; the third downs the hero.
      await p.waitForFunction(() => { const i = window.__qaV17.info(); return i.player.lives === 0 && i.player.hp > 0; }, { timeout: 12000, polling: 30 });
      stat = await stats(p);
      console.log('B SECOND SAVE', JSON.stringify({ lives: stat.lives[0], hp: stat.hp[0], downs: stat.downs[0] }));
      if (stat.downs[0] !== 0) errors.push('B: the second caught hit must not count as a down: ' + JSON.stringify(stat));
      await p.waitForFunction(() => window.__qaV17.info().player.hp === 0, { timeout: 12000, polling: 30 });
      await p.waitForTimeout(500);
      stat = await stats(p);
      console.log('B DOWN', JSON.stringify({ lives: stat.lives[0], hp: stat.hp[0], downs: stat.downs[0], phase: stat.phase }));
      if (stat.downs[0] !== 1) errors.push('B: the third lethal hit should down the hero: ' + JSON.stringify(stat));
      console.log('B errors:', JSON.stringify(logs.slice(0, 5)), 'bad:', JSON.stringify(bad.slice(0, 5)));
      errors.push(...logs, ...bad);
      await p.close();
    }

    console.log('ERRORS', JSON.stringify(errors));
    if (errors.length) process.exitCode = 1;
  } finally { await b.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
