// v0.19.0 run-structure probe: side/treasure branch off the skirmish room,
// camp detour from the side room into the guardian room (and post-guardian
// camp onward), two main rooms + optional SIDE ROOM, and the sequential vault.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
const BASE = 'http://127.0.0.1:8765/';
const V = '0.19.0';
const OUT = 'docs/screenshots';
const exe = process.env.CHROME_PATH;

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

async function installQa(p) {
  await p.route('**/js/main.js*', async (route) => {
    const resp = await route.fetch();
    let body = await resp.text();
    body += `\nwindow.__qaV19 = {
      teleport(slot, x, y) { engine.setSpawn(slot, x, y); snap = engine.snapshot(); prev = capturePrev(snap); updateHud(snap); updateMapPrompt(); },
      info() {
        const p = snap && snap.players[0];
        const st = engine.runStats();
        const promptEl = document.getElementById('map-prompt');
        const endEl = document.getElementById('end');
        const bossHudEl = document.getElementById('boss-hud');
        return {
          mode, mapKind, phase: run && run.phase, floor: snap && snap.floor,
          stage: currentRoom && currentRoom.stage, finalMap: currentRoom && currentRoom.finalMap,
          campReturn: run && run.campReturn,
          roomLabel: mapKind === 'combat' ? roomLabel() : '',
          status: document.getElementById('hud-status') ? document.getElementById('hud-status').textContent : '',
          prompt: promptEl ? { hidden: promptEl.classList.contains('hidden'), text: promptEl.innerText.replace(/\\n+/g, ' | ') } : null,
          doors: snap ? snap.doors.map((d, i) => ({ i, active: d.active, open: d.open, x: d.x, y: d.y, w: d.w, h: d.h })) : [],
          pickups: snap ? snap.pickups.map((k) => ({ kind: k.kind, x: k.x, y: k.y })) : [],
          enemies: snap ? snap.enemies.map((e) => ({ kind: e.kind, hp: e.hp, phase: e.phase })) : [],
          cleared: st.cleared, kills: st.kills, coins: snap ? snap.coins : 0,
          player: p ? { x: p.x, y: p.y, hp: p.hp } : null,
          shop: snap ? snap.shop : [], shopPrices: snap ? snap.shopPrices : [],
          shopOptions: run && run.shopOptions ? run.shopOptions.slice() : [],
          bossRows: bossHudEl ? [...bossHudEl.querySelectorAll('.boss-row .boss-name')].map((e) => e.innerText) : [],
          bossDetail: bossHudEl ? [...bossHudEl.querySelectorAll('.boss-row')].map((r) => ({ name: r.querySelector('.boss-name') ? r.querySelector('.boss-name').innerText : '', text: r.innerText.replace(/\\\\n+/g, ' | ') })) : [],
          bossHudHidden: bossHudEl ? bossHudEl.classList.contains('hidden') : true,
          endVisible: endEl ? !endEl.classList.contains('hidden') : false,
          endText: endEl && !endEl.classList.contains('hidden') ? endEl.innerText.replace(/\\n+/g, ' | ').slice(0, 700) : '',
        };
      },
    };\n`;
    await route.fulfill({ response: resp, body, headers: { ...resp.headers(), 'content-type': 'text/javascript' } });
  });
}

const info = (p) => p.evaluate(() => window.__qaV19.info());
const promptOf = (p) => p.evaluate(() => {
  const el = document.getElementById('map-prompt');
  return { hidden: el.classList.contains('hidden'), text: el.innerText.replace(/\n+/g, ' | ') };
});
const activeDoors = (s) => s.doors.filter((d) => d.active);
const doorXs = (s) => activeDoors(s).map((d) => d.x).sort((a, b) => a - b).join(',');
async function teleport(p, x, y) { await p.evaluate(([px, py]) => window.__qaV19.teleport(0, px, py), [x, y]); await p.waitForTimeout(300); }
async function waitEnd(p) { await p.waitForSelector('#end:not(.hidden)', { timeout: 10000 }); await p.waitForTimeout(500); }

async function patchRosters(p, { skirmish = 'empty', guardian = 'empty', side = 'empty' } = {}) {
  await p.route('**/js/data.js*', async (route) => {
    const resp = await route.fetch();
    let body = await resp.text();
    const empty = (name) => `export const ${name} = { 1: [], 2: [], 3: [], 4: [] }`;
    if (skirmish === 'empty') body = body.replace(/export const FLOOR_SKIRMISH_ROSTERS = \{[\s\S]*?\n\}/, empty('FLOOR_SKIRMISH_ROSTERS'));
    if (guardian === 'empty') body = body.replace(/export const FLOOR_ROSTERS = \{[\s\S]*?\n\}/, empty('FLOOR_ROSTERS'));
    if (side === 'empty') body = body.replace(/export const FLOOR_SIDE_ROSTERS = \{[\s\S]*?\n\}/, empty('FLOOR_SIDE_ROSTERS'));
    await route.fulfill({ response: resp, body, headers: { ...resp.headers(), 'content-type': 'text/javascript' } });
  });
}

(async () => {
  const b = await chromium.launch({ executablePath: exe, headless: true, args: ['--no-sandbox', '--disable-dev-shm-usage', '--autoplay-policy=no-user-gesture-required'] });
  try {
    const errors = [];

    // Boot + all eight approach/side backgrounds and both room JSON files.
    {
      const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
      const logs = [], bad = [];
      p.on('console', (m) => { if (m.type() === 'error') logs.push(m.text()); });
      p.on('pageerror', (e) => logs.push('PAGEERROR ' + e.message));
      p.on('response', (r) => { if (r.status() >= 400) bad.push(r.status() + ' ' + r.url()); });
      await p.goto(BASE + '?v=' + V, { waitUntil: 'load', timeout: 30000 });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await p.waitForTimeout(350);
      const boot = await p.evaluate(() => ({ title: document.title, version: document.querySelector('.start-version')?.textContent }));
      console.log('BOOT', JSON.stringify(boot));
      if (boot.version !== 'v' + V) errors.push('start version is ' + boot.version);
      const status = [];
      for (const n of ['skirmish1-forest', 'skirmish2-desert', 'skirmish3-ruins', 'skirmish4-vault', 'side1-forest', 'side2-desert', 'side3-ruins', 'side4-vault']) {
        const r = await p.request.get(`${BASE}assets/rooms/${n}.png`);
        status.push(`${r.status()} ${n}.png`);
        if (r.status() !== 200) errors.push(`room background ${n}.png is HTTP ${r.status()}`);
      }
      for (const f of ['skirmish.json', 'side.json']) {
        const r = await p.request.get(`${BASE}assets/rooms/${f}`);
        status.push(`${r.status()} ${f}`);
        if (r.status() !== 200) errors.push(`${f} is HTTP ${r.status()}`);
      }
      console.log('ROOM ART', JSON.stringify(status), 'bad:', JSON.stringify(bad), 'logs:', JSON.stringify(logs.slice(0, 4)));
      errors.push(...logs, ...bad);
      await p.close();
    }

    // A. Controlled sweep (all rosters empty): map 1 skirmish → SIDE ROOM → camp
    //    from the side room → guardian room → post-guardian camp → map 2 skirmish
    //    → direct guardian room → finish.
    {
      const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
      const logs = [], bad = [];
      p.on('console', (m) => { if (m.type() === 'error') logs.push(m.text()); });
      p.on('pageerror', (e) => logs.push('PAGEERROR ' + e.message));
      p.on('response', (r) => { if (r.status() >= 400) bad.push(r.status() + ' ' + r.url()); });
      await installQa(p);
      await patchRosters(p);
      await p.goto(BASE + '?v=' + V, { waitUntil: 'load', timeout: 30000 });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await enterSelect(p);
      await takeContract(p, 'sweep');
      await p.waitForTimeout(500);

      // Map 1 skirmish: two exits (left side x84, right guardian x208), cleared=0.
      let st = await info(p);
      console.log('A SKIRMISH', JSON.stringify({ phase: st.phase, room: st.roomLabel, status: st.status, doors: activeDoors(st), cleared: st.cleared, pickups: st.pickups }));
      if (st.floor !== 1 || st.phase !== 'skirmish' || st.roomLabel !== 'ROOM 1/2') errors.push('A: sweep did not start in map 1 skirmish room: ' + JSON.stringify(st));
      if (!/MAP 1\/2 · ROOM 1\/2 · MOSSLIGHT GLADE/.test(st.status)) errors.push('A: map 1 skirmish HUD status is wrong: ' + st.status);
      if (activeDoors(st).length !== 2 || doorXs(st) !== '84,208') errors.push('A: skirmish room should have side (x84) and guardian (x208) doors: ' + JSON.stringify(activeDoors(st)));
      if (st.cleared !== 0) errors.push('A: the skirmish room must not count a map: cleared=' + st.cleared);
      if (st.pickups.length !== 0) errors.push('A: skirmish room should have no pickups: ' + JSON.stringify(st.pickups));
      await p.keyboard.press('Escape');
      await p.waitForSelector('#pause:not(.hidden)', { timeout: 4000 });
      await p.waitForTimeout(250);
      const pause = await p.evaluate(() => document.getElementById('pause').innerText.replace(/\n+/g, ' | '));
      if (!/Mosslight Glade · room 1\/2/.test(pause) || !/map 1\/2/.test(pause)) errors.push('A: pause does not name room 1/2: ' + pause.slice(0, 260));
      await p.keyboard.press('Escape');
      await p.waitForFunction(() => document.getElementById('pause').classList.contains('hidden'), { timeout: 4000 });
      await p.waitForTimeout(220);

      // Right prompt names the guardian chamber; left prompt names the side room.
      await teleport(p, 222, 130);
      let pr = await promptOf(p);
      console.log('A SKIRMISH RIGHT PROMPT', JSON.stringify(pr));
      if (pr.hidden || !/Step through → King Slime's chamber/.test(pr.text)) errors.push('A: skirmish right-door prompt is wrong: ' + JSON.stringify(pr));
      await teleport(p, 98, 130);
      pr = await promptOf(p);
      console.log('A SKIRMISH LEFT PROMPT', JSON.stringify(pr));
      if (pr.hidden || !/Step through → Briar Cache/.test(pr.text)) errors.push('A: skirmish left-door prompt should name the side room: ' + JSON.stringify(pr));
      await p.screenshot({ path: `${OUT}/skirmish-clear.png` });

      // Left door → SIDE ROOM (ROOM label, two doors, cleared stays 0, one weapon pickup).
      await teleport(p, 98, 146);
      await p.waitForFunction(() => { const i = window.__qaV19.info(); return i.floor === 1 && i.phase === 'side'; }, { timeout: 6000 });
      await p.waitForTimeout(500);
      st = await info(p);
      console.log('A SIDE', JSON.stringify({ phase: st.phase, room: st.roomLabel, status: st.status, doors: activeDoors(st), cleared: st.cleared, pickups: st.pickups, shop: st.shop }));
      if (st.roomLabel !== 'SIDE ROOM') errors.push('A: side room label should be SIDE ROOM: ' + st.roomLabel);
      if (!/MAP 1\/2 · SIDE ROOM · MOSSLIGHT GLADE/.test(st.status)) errors.push('A: side room HUD status is wrong: ' + st.status);
      if (activeDoors(st).length !== 2 || doorXs(st) !== '84,208') errors.push('A: side room should have camp (x84) and guardian (x208) doors: ' + JSON.stringify(activeDoors(st)));
      if (st.cleared !== 0) errors.push('A: the side room must not count a map: cleared=' + st.cleared);
      if (st.pickups.length !== 1 || st.pickups[0].kind < 105 || st.pickups[0].kind > 121) errors.push('A: side room should hold one weapon pickup (105..121): ' + JSON.stringify(st.pickups));
      await p.keyboard.press('Escape');
      await p.waitForSelector('#pause:not(.hidden)', { timeout: 4000 });
      await p.waitForTimeout(250);
      const pauseSide = await p.evaluate(() => document.getElementById('pause').innerText.replace(/\n+/g, ' | '));
      if (!/Mosslight Glade · side room/.test(pauseSide)) errors.push('A: pause does not name the side room: ' + pauseSide.slice(0, 260));
      await p.keyboard.press('Escape');
      await p.waitForFunction(() => document.getElementById('pause').classList.contains('hidden'), { timeout: 4000 });
      await p.waitForTimeout(220);

      await teleport(p, 98, 130);
      pr = await promptOf(p);
      if (pr.hidden || !/Step through → The Fence's Camp/.test(pr.text)) errors.push('A: side room left door should name the camp: ' + JSON.stringify(pr));
      await teleport(p, 222, 130);
      pr = await promptOf(p);
      if (pr.hidden || !/Step through → King Slime's chamber/.test(pr.text)) errors.push('A: side room right door should name the guardian: ' + JSON.stringify(pr));
      // Show the side-room treasure card + both open doors.
      await teleport(p, 160, 92);
      await p.waitForTimeout(260);
      const treasurePrompt = await promptOf(p);
      console.log('A SIDE TREASURE PROMPT', JSON.stringify(treasurePrompt).slice(0, 300));
      if (!/WEAPON DROP|Swap to/.test(treasurePrompt.text)) errors.push('A: side room treasure card is missing: ' + treasurePrompt.text.slice(0, 200));
      await p.screenshot({ path: `${OUT}/side-clear.png` });

      // Side room left door → camp entered from the side room (returns to guardian).
      await teleport(p, 98, 146);
      await p.waitForFunction(() => window.__qaV19.info().mapKind === 'shop', { timeout: 6000 });
      await p.waitForTimeout(500);
      let camp = await info(p);
      const campStock = { shop: [...camp.shop], prices: [...camp.shopPrices], options: [...camp.shopOptions] };
      console.log('A CAMP FROM SIDE', JSON.stringify({ status: camp.status, campReturn: camp.campReturn, shop: camp.shop, options: camp.shopOptions }));
      if (!/THE FENCE'S CAMP/.test(camp.status)) errors.push('A: camp HUD status is wrong: ' + camp.status);
      if (camp.campReturn !== 'guardian') errors.push('A: camp entered from a side room should return to the guardian, saw ' + camp.campReturn);
      await teleport(p, 160, 50);
      pr = await promptOf(p);
      console.log('A CAMP FROM SIDE PROMPT', JSON.stringify(pr));
      if (pr.hidden || !/Step through the north door → King Slime's chamber/.test(pr.text)) errors.push('A: camp-from-side north gate should name the guardian: ' + JSON.stringify(pr));
      await p.screenshot({ path: `${OUT}/camp-detour.png` });
      await teleport(p, 160, 34);
      await p.waitForFunction(() => { const i = window.__qaV19.info(); return i.mapKind === 'combat' && i.floor === 1 && i.phase === 'guardian'; }, { timeout: 6000 });
      await p.waitForTimeout(500);
      st = await info(p);
      console.log('A GUARDIAN', JSON.stringify({ phase: st.phase, room: st.roomLabel, status: st.status, doors: activeDoors(st), cleared: st.cleared, finalMap: st.finalMap }));
      if (st.roomLabel !== 'ROOM 2/2' || activeDoors(st).length !== 2 || doorXs(st) !== '84,208') errors.push('A: guardian room should be ROOM 2/2 with two doors: ' + JSON.stringify(st));
      if (st.cleared !== 1) errors.push('A: clearing the guardian room should count map 1: cleared=' + st.cleared);
      if (st.finalMap !== false) errors.push('A: map 1 guardian room should not be final');
      await teleport(p, 222, 130);
      pr = await promptOf(p);
      if (pr.hidden || !/Step through → Sunscorch Oasis/.test(pr.text)) errors.push('A: map 1 guardian right prompt should name map 2: ' + JSON.stringify(pr));
      await teleport(p, 98, 130);
      pr = await promptOf(p);
      if (pr.hidden || !/Step through → The Fence's Camp/.test(pr.text)) errors.push('A: map 1 guardian left prompt should name the camp: ' + JSON.stringify(pr));
      await p.screenshot({ path: `${OUT}/room-clear.png` });

      // Post-guardian camp: same stock/altars as the mid-map visit, north gate → map 2.
      await teleport(p, 98, 146);
      await p.waitForFunction(() => window.__qaV19.info().mapKind === 'shop', { timeout: 6000 });
      await p.waitForTimeout(500);
      camp = await info(p);
      const sameStock = JSON.stringify(camp.shop) === JSON.stringify(campStock.shop) && JSON.stringify(camp.shopOptions) === JSON.stringify(campStock.options) && JSON.stringify(camp.shopPrices) === JSON.stringify(campStock.prices);
      console.log('A CAMP POST-GUARDIAN', JSON.stringify({ status: camp.status, campReturn: camp.campReturn, sameStock, shop: camp.shop, options: camp.shopOptions }));
      if (camp.campReturn !== 'next') errors.push('A: post-guardian camp should advance onward, saw ' + camp.campReturn);
      if (!sameStock) errors.push('A: camp stock/altars changed between the side-room visit and the post-guardian visit: ' + JSON.stringify({ before: campStock, after: { shop: camp.shop, options: camp.shopOptions } }));
      await teleport(p, 160, 50);
      pr = await promptOf(p);
      if (pr.hidden || !/Step through the north door → Sunscorch Oasis/.test(pr.text)) errors.push('A: post-guardian camp north gate should name map 2: ' + JSON.stringify(pr));
      await teleport(p, 160, 34);
      await p.waitForFunction(() => { const i = window.__qaV19.info(); return i.floor === 2 && i.mapKind === 'combat' && i.phase === 'skirmish'; }, { timeout: 6000 });
      await p.waitForTimeout(500);
      st = await info(p);
      console.log('A MAP2 SKIRMISH', JSON.stringify({ phase: st.phase, status: st.status, doors: activeDoors(st), cleared: st.cleared }));
      if (st.roomLabel !== 'ROOM 1/2' || activeDoors(st).length !== 2 || st.cleared !== 1) errors.push('A: map 2 should start in room 1/2 with two doors and cleared=1: ' + JSON.stringify(st));
      if (!/MAP 2\/2 · ROOM 1\/2 · SUNSCORCH OASIS/.test(st.status)) errors.push('A: map 2 skirmish HUD status is wrong: ' + st.status);
      await teleport(p, 222, 130);
      pr = await promptOf(p);
      if (pr.hidden || !/Step through → Kitsune's chamber/.test(pr.text)) errors.push('A: map 2 skirmish right prompt is wrong: ' + JSON.stringify(pr));

      // Direct right door → final guardian room (ROOM 2/2, finalMap true, cleared=2).
      await teleport(p, 222, 146);
      await p.waitForFunction(() => { const i = window.__qaV19.info(); return i.floor === 2 && i.phase === 'guardian'; }, { timeout: 6000 });
      await p.waitForTimeout(500);
      st = await info(p);
      console.log('A FINAL GUARDIAN', JSON.stringify({ room: st.roomLabel, status: st.status, cleared: st.cleared, finalMap: st.finalMap, doors: activeDoors(st) }));
      if (st.roomLabel !== 'ROOM 2/2' || activeDoors(st).length !== 2 || st.cleared !== 2 || st.finalMap !== true) errors.push('A: map 2 final guardian state is wrong: ' + JSON.stringify(st));
      await teleport(p, 222, 130);
      pr = await promptOf(p);
      if (pr.hidden || !/Step through → Close the contract/.test(pr.text)) errors.push('A: final-map right door prompt is wrong: ' + JSON.stringify(pr));
      await p.screenshot({ path: `${OUT}/contract-final-door.png` });
      await teleport(p, 222, 146);
      await waitEnd(p);
      const end = await p.evaluate(() => ({ text: document.getElementById('end').innerText.replace(/\n+/g, ' | '), cards: [...document.querySelectorAll('#end-killers .killer-card')].map((c) => c.dataset.state) }));
      console.log('A END', JSON.stringify({ text: end.text.slice(0, 220), cards: end.cards }));
      if (!/CONTRACT CLOSED/.test(end.text) || !/2\/2/.test(end.text) || !/MAPS CLEARED/.test(end.text)) errors.push('A: controlled sweep end report is wrong: ' + end.text.slice(0, 240));
      if (!end.cards.every((s) => s === 'never-down')) errors.push('A: controlled empty-roster sweep should have only never-down cards: ' + JSON.stringify(end.cards));
      console.log('A logs:', JSON.stringify(logs.slice(0, 5)), 'bad:', JSON.stringify(bad.slice(0, 5)));
      errors.push(...logs, ...bad);
      await p.close();
    }

    // B. Final-map side branch: map 2 skirmish → side room → camp → guardian
    //    (must NOT finish) → finish from the guardian room.
    {
      const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
      const logs = [], bad = [];
      p.on('console', (m) => { if (m.type() === 'error') logs.push(m.text()); });
      p.on('pageerror', (e) => logs.push('PAGEERROR ' + e.message));
      p.on('response', (r) => { if (r.status() >= 400) bad.push(r.status() + ' ' + r.url()); });
      await installQa(p);
      await patchRosters(p);
      await p.goto(BASE + '?v=' + V, { waitUntil: 'load', timeout: 30000 });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await enterSelect(p);
      await takeContract(p, 'sweep');
      await p.waitForTimeout(500);
      // Map 1: skirmish right → guardian, guardian right → map 2 skirmish.
      await teleport(p, 222, 146);
      await p.waitForFunction(() => { const i = window.__qaV19.info(); return i.floor === 1 && i.phase === 'guardian'; }, { timeout: 6000 });
      await p.waitForTimeout(450);
      await teleport(p, 222, 146);
      await p.waitForFunction(() => { const i = window.__qaV19.info(); return i.floor === 2 && i.phase === 'skirmish'; }, { timeout: 6000 });
      await p.waitForTimeout(450);
      // Map 2 skirmish left → side room.
      await teleport(p, 98, 130);
      let pr = await promptOf(p);
      if (pr.hidden || !/Step through → Sunscorch Reliquary/.test(pr.text)) errors.push('B: map 2 skirmish left prompt should name its side room: ' + JSON.stringify(pr));
      await teleport(p, 98, 146);
      await p.waitForFunction(() => { const i = window.__qaV19.info(); return i.floor === 2 && i.phase === 'side'; }, { timeout: 6000 });
      await p.waitForTimeout(500);
      let st = await info(p);
      if (st.roomLabel !== 'SIDE ROOM' || st.cleared !== 1 || !/MAP 2\/2 · SIDE ROOM · SUNSCORCH OASIS/.test(st.status)) errors.push('B: final-map side room state is wrong: ' + JSON.stringify(st));
      await teleport(p, 98, 146);
      await p.waitForFunction(() => window.__qaV19.info().mapKind === 'shop', { timeout: 6000 });
      await p.waitForTimeout(450);
      st = await info(p);
      if (st.campReturn !== 'guardian' || st.endVisible) errors.push('B: final-map side camp should return to the guardian and not finish: ' + JSON.stringify({ campReturn: st.campReturn, endVisible: st.endVisible }));
      await teleport(p, 160, 50);
      pr = await promptOf(p);
      if (pr.hidden || !/Step through the north door → Kitsune's chamber/.test(pr.text)) errors.push('B: final-map side camp north gate should name the guardian: ' + JSON.stringify(pr));
      await teleport(p, 160, 34);
      await p.waitForFunction(() => { const i = window.__qaV19.info(); return i.floor === 2 && i.phase === 'guardian'; }, { timeout: 6000 });
      await p.waitForTimeout(500);
      st = await info(p);
      console.log('B FINAL GUARDIAN FROM SIDE CAMP', JSON.stringify({ phase: st.phase, room: st.roomLabel, cleared: st.cleared, finalMap: st.finalMap, endVisible: st.endVisible }));
      if (st.phase !== 'guardian' || st.roomLabel !== 'ROOM 2/2' || st.cleared !== 2 || st.finalMap !== true || st.endVisible) errors.push('B: final-map camp-from-side should land in the guardian room, not end: ' + JSON.stringify(st));
      // Post-guardian camp on the final map still closes the contract on exit.
      await teleport(p, 98, 146);
      await p.waitForFunction(() => window.__qaV19.info().mapKind === 'shop', { timeout: 6000 });
      await p.waitForTimeout(450);
      st = await info(p);
      if (st.campReturn !== 'next' || st.finalMap !== true) errors.push('B: final-map post-guardian camp should be the finish camp: ' + JSON.stringify({ campReturn: st.campReturn, finalMap: st.finalMap }));
      await teleport(p, 160, 50);
      pr = await promptOf(p);
      if (pr.hidden || !/Step through the north door → Close the contract/.test(pr.text)) errors.push('B: final-map post-guardian camp north gate should close the contract: ' + JSON.stringify(pr));
      await teleport(p, 160, 34);
      await waitEnd(p);
      const end = await p.evaluate(() => document.getElementById('end').innerText.replace(/\n+/g, ' | '));
      if (!/CONTRACT CLOSED/.test(end) || !/2\/2/.test(end)) errors.push('B: final finish report is wrong: ' + end.slice(0, 220));
      console.log('B END', JSON.stringify(end.slice(0, 200)));
      errors.push(...logs, ...bad);
      await p.close();
    }

    // C. Real skirmish content: map 1 room 1/2 has four non-boss enemies, two
    //    bottom doors and no boss HUD.
    {
      const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
      const logs = [];
      p.on('console', (m) => { if (m.type() === 'error') logs.push(m.text()); });
      p.on('pageerror', (e) => logs.push('PAGEERROR ' + e.message));
      await installQa(p);
      await p.goto(BASE + '?v=' + V, { waitUntil: 'load', timeout: 30000 });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await enterSelect(p);
      await takeContract(p, 'sweep');
      await p.waitForTimeout(500);
      const st = await info(p);
      console.log('C REAL SKIRMISH', JSON.stringify({ status: st.status, enemies: st.enemies, bossRows: st.bossRows, doors: activeDoors(st).map((d) => d.x) }));
      if (st.phase !== 'skirmish' || st.roomLabel !== 'ROOM 1/2') errors.push('C: real run did not start in room 1/2');
      const kinds = st.enemies.map((e) => e.kind);
      if (JSON.stringify(kinds) !== JSON.stringify([1, 1, 2, 8])) errors.push('C: map 1 skirmish enemies should be goblin, goblin, imp, slime; got ' + JSON.stringify(kinds));
      if (st.bossRows.length !== 0 || !st.bossHudHidden) errors.push('C: the skirmish room should not show a boss HUD: ' + JSON.stringify(st.bossRows));
      if (activeDoors(st).length !== 2) errors.push('C: real skirmish room should have two doors: ' + JSON.stringify(activeDoors(st)));
      await p.screenshot({ path: `${OUT}/skirmish-forest.png` });
      errors.push(...logs);
      await p.close();
    }

    // D. Real side room content: skirmish/guardian rosters empty so the run can
    //    reach the left branch; the side room keeps its three heavier guards,
    //    guaranteed weapon pickup, two crates and no boss HUD.
    {
      const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
      const logs = [], bad = [];
      p.on('console', (m) => { if (m.type() === 'error') logs.push(m.text()); });
      p.on('pageerror', (e) => logs.push('PAGEERROR ' + e.message));
      p.on('response', (r) => { if (r.status() >= 400) bad.push(r.status() + ' ' + r.url()); });
      await installQa(p);
      await patchRosters(p, { skirmish: 'empty', guardian: 'empty', side: 'real' });
      await p.goto(BASE + '?v=' + V, { waitUntil: 'load', timeout: 30000 });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await enterSelect(p);
      await takeContract(p, 'sweep');
      await p.waitForTimeout(500);
      await teleport(p, 98, 146);
      await p.waitForFunction(() => { const i = window.__qaV19.info(); return i.floor === 1 && i.phase === 'side'; }, { timeout: 6000 });
      await p.waitForTimeout(600);
      const st = await info(p);
      console.log('D REAL SIDE ROOM', JSON.stringify({ status: st.status, enemies: st.enemies, pickups: st.pickups, bosses: st.bossRows, doors: activeDoors(st).map((d) => d.x), cleared: st.cleared }));
      if (st.phase !== 'side' || st.roomLabel !== 'SIDE ROOM') errors.push('D: did not enter the real side room');
      const kinds = st.enemies.map((e) => e.kind);
      if (JSON.stringify(kinds) !== JSON.stringify([4, 5, 6])) errors.push('D: map 1 side guards should be chort, orc warrior, orc shaman; got ' + JSON.stringify(kinds));
      if (st.pickups.length !== 1 || st.pickups[0].kind < 105 || st.pickups[0].kind > 121) errors.push('D: side room should hold one weapon pickup: ' + JSON.stringify(st.pickups));
      if (st.bossRows.length !== 0 || !st.bossHudHidden) errors.push('D: side room should not show a boss HUD');
      if (st.cleared !== 0 || activeDoors(st).length !== 2) errors.push('D: side room state is wrong: ' + JSON.stringify({ cleared: st.cleared, doors: activeDoors(st) }));
      await p.screenshot({ path: `${OUT}/side-forest.png` });
      errors.push(...logs, ...bad);
      await p.close();
    }

    // E. Real vault demo: map 3 skirmish (non-boss) → Basilisk room, then the
    //    sequential vault: Owlbear (ROOM 1/2) → Griffin (ROOM 2/2). Demo bots
    //    skip the optional side branch.
    {
      const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
      const logs = [], bad = [];
      p.on('console', (m) => { if (m.type() === 'error') logs.push(m.text()); });
      p.on('pageerror', (e) => logs.push('PAGEERROR ' + e.message));
      p.on('response', (r) => { if (r.status() >= 400) bad.push(r.status() + ' ' + r.url()); });
      await installQa(p);
      await p.goto(BASE + '?demo=1&contract=vault&v=' + V, { waitUntil: 'load', timeout: 30000 });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      const roomBosses = {};
      const seen = new Set();
      let maxRows = 0;
      let endText = '';
      const start = Date.now();
      while (Date.now() - start < 120000) {
        const st = await info(p);
        if (st.endVisible) { endText = st.endText; break; }
        const sm = /MAP ([12])\/2 · (ROOM ([12])\/2|SIDE ROOM)/.exec(st.status);
        if (sm && sm[3]) {
          const key = `map${sm[1]}r${sm[3]}`;
          seen.add(key);
          if (!roomBosses[key]) roomBosses[key] = new Set();
          for (const n of st.bossRows) roomBosses[key].add(n);
          maxRows = Math.max(maxRows, st.bossRows.length);
          if (key === 'map2r1' && st.bossRows.includes('Owlbear') && !roomBosses.__shotOwlAt) roomBosses.__shotOwlAt = Date.now();
          if (key === 'map2r1' && st.bossRows.includes('Owlbear') && roomBosses.__shotOwlAt && Date.now() - roomBosses.__shotOwlAt > 1800 && !roomBosses.__shotOwl) {
            roomBosses.__shotOwl = true;
            await p.evaluate(() => {
              const el = document.getElementById('boss-banner');
              if (el) { el.classList.add('hidden'); el.classList.remove('show'); }
              document.getElementById('stage')?.classList.remove('boss-banner-open');
            });
            await p.waitForTimeout(120);
            await p.screenshot({ path: `${OUT}/vault-owlbear.png` });
          }
          if (key === 'map2r1' && (st.bossDetail || []).some((b) => b.name === 'Owlbear' && /PHASE II/.test(b.text)) && !roomBosses.__shotOwlPhase) {
            roomBosses.__shotOwlPhase = true;
            await p.evaluate(() => {
              const el = document.getElementById('boss-banner');
              if (el) { el.classList.add('hidden'); el.classList.remove('show'); }
              document.getElementById('stage')?.classList.remove('boss-banner-open');
            });
            await p.waitForTimeout(100);
            await p.screenshot({ path: `${OUT}/boss-owlbear.png` });
          }
          if (key === 'map2r2' && st.bossRows.includes('Griffin') && !roomBosses.__shotGriffinAt) roomBosses.__shotGriffinAt = Date.now();
          if (key === 'map2r2' && st.bossRows.includes('Griffin') && roomBosses.__shotGriffinAt && Date.now() - roomBosses.__shotGriffinAt > 1800 && !roomBosses.__shotGriffin) {
            roomBosses.__shotGriffin = true;
            await p.evaluate(() => {
              const el = document.getElementById('boss-banner');
              if (el) { el.classList.add('hidden'); el.classList.remove('show'); }
              document.getElementById('stage')?.classList.remove('boss-banner-open');
            });
            await p.waitForTimeout(120);
            await p.screenshot({ path: `${OUT}/vault-griffin.png` });
          }
          if (key === 'map2r2' && (st.bossDetail || []).some((b) => b.name === 'Griffin' && /PHASE III/.test(b.text)) && !roomBosses.__shotGriffinPhase) {
            roomBosses.__shotGriffinPhase = true;
            await p.evaluate(() => {
              const el = document.getElementById('boss-banner');
              if (el) { el.classList.add('hidden'); el.classList.remove('show'); }
              document.getElementById('stage')?.classList.remove('boss-banner-open');
            });
            await p.waitForTimeout(100);
            await p.screenshot({ path: `${OUT}/boss-griffin.png` });
          }
        }
        await p.waitForTimeout(60);
      }
      const summary = {};
      for (const [k, v] of Object.entries(roomBosses)) if (!k.startsWith('__') && v instanceof Set) summary[k] = [...v];
      console.log('E VAULT RUN', JSON.stringify({ seen: [...seen].sort(), bosses: summary, maxRows, end: endText.slice(0, 260) }), 'logs:', JSON.stringify(logs.slice(0, 5)));
      if (!seen.has('map1r1') || !seen.has('map1r2') || !seen.has('map2r1') || !seen.has('map2r2')) errors.push('E: vault run did not visit all four rooms: ' + JSON.stringify([...seen].sort()));
      if ((summary.map1r1 || []).length !== 0) errors.push('E: map 3 skirmish room (map1r1) should have no boss HUD: ' + JSON.stringify(summary.map1r1));
      if (JSON.stringify(summary.map1r2) !== JSON.stringify(['Basilisk'])) errors.push('E: map 3 guardian room should be Basilisk alone: ' + JSON.stringify(summary.map1r2));
      if (JSON.stringify(summary.map2r1) !== JSON.stringify(['Owlbear'])) errors.push('E: vault room 1/2 should be Owlbear alone: ' + JSON.stringify(summary.map2r1));
      if (JSON.stringify(summary.map2r2) !== JSON.stringify(['Griffin'])) errors.push('E: vault room 2/2 should be Griffin alone: ' + JSON.stringify(summary.map2r2));
      if (maxRows > 1) errors.push('E: the vault showed both bosses in one room (maxRows=' + maxRows + ')');
      if (!/CONTRACT CLOSED/.test(endText) || !/2\/2/.test(endText) || !/7\s*\|\s*ENEMIES DEFEATED/.test(endText)) errors.push('E: vault demo end report is wrong: ' + endText.slice(0, 260));
      errors.push(...logs, ...bad);
      await p.close();
    }

    console.log('ERRORS', JSON.stringify(errors));
    if (errors.length) process.exitCode = 1;
  } finally { await b.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
