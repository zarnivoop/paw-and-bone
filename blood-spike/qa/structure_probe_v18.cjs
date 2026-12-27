// v0.19.0 run-structure probe: two-room maps (skirmish → guardian), a single
// right-hand skirmish exit, camp-after-guardian flow, room labels/prompts, and
// the sequential vault finale (Owlbear room 1/2, then Griffin room 2/2).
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
    body += `\nwindow.__qaV18 = {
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
          roomLabel: mapKind === 'combat' ? roomLabel() : '',
          status: document.getElementById('hud-status') ? document.getElementById('hud-status').textContent : '',
          prompt: promptEl ? { hidden: promptEl.classList.contains('hidden'), text: promptEl.innerText.replace(/\\n+/g, ' | ') } : null,
          doors: snap ? snap.doors.map((d, i) => ({ i, active: d.active, open: d.open, x: d.x, y: d.y, w: d.w, h: d.h })) : [],
          pickups: snap ? snap.pickups.map((k) => ({ kind: k.kind, x: k.x, y: k.y })) : [],
          enemies: snap ? snap.enemies.map((e) => ({ kind: e.kind, hp: e.hp, phase: e.phase })) : [],
          cleared: st.cleared, kills: st.kills, coins: snap ? snap.coins : 0,
          player: p ? { x: p.x, y: p.y, hp: p.hp } : null,
          bossRows: bossHudEl ? [...bossHudEl.querySelectorAll('.boss-row .boss-name')].map((e) => e.innerText) : [],
          bossDetail: bossHudEl ? [...bossHudEl.querySelectorAll('.boss-row')].map((r) => ({ name: r.querySelector('.boss-name') ? r.querySelector('.boss-name').innerText : '', text: r.innerText.replace(/\\n+/g, ' | ') })) : [],
          bossHudHidden: bossHudEl ? bossHudEl.classList.contains('hidden') : true,
          endVisible: endEl ? !endEl.classList.contains('hidden') : false,
          endText: endEl && !endEl.classList.contains('hidden') ? endEl.innerText.replace(/\\n+/g, ' | ').slice(0, 700) : '',
        };
      },
    };\n`;
    await route.fulfill({ response: resp, body, headers: { ...resp.headers(), 'content-type': 'text/javascript' } });
  });
}

const info = (p) => p.evaluate(() => window.__qaV18.info());
const promptOf = (p) => p.evaluate(() => {
  const el = document.getElementById('map-prompt');
  return { hidden: el.classList.contains('hidden'), text: el.innerText.replace(/\n+/g, ' | ') };
});
const activeDoors = (s) => s.doors.filter((d) => d.active);

(async () => {
  const b = await chromium.launch({ executablePath: exe, headless: true, args: ['--no-sandbox', '--disable-dev-shm-usage', '--autoplay-policy=no-user-gesture-required'] });
  try {
    const errors = [];

    // Boot + the four new skirmish backgrounds.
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
      for (const n of ['skirmish1-forest', 'skirmish2-desert', 'skirmish3-ruins', 'skirmish4-vault']) {
        const r = await p.request.get(`${BASE}assets/rooms/${n}.png`);
        status.push(`${r.status()} ${n}.png`);
        if (r.status() !== 200) errors.push(`skirmish background ${n}.png is HTTP ${r.status()}`);
      }
      console.log('SKIRMISH ART', JSON.stringify(status), 'bad:', JSON.stringify(bad), 'logs:', JSON.stringify(logs.slice(0, 4)));
      errors.push(...logs, ...bad);
      await p.close();
    }

    // A. Controlled transitions with empty rosters: skirmish (1 door) → guardian
    //    (2 doors) → camp → next map's skirmish → final guardian → finish.
    {
      const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
      const logs = [], bad = [];
      p.on('console', (m) => { if (m.type() === 'error') logs.push(m.text()); });
      p.on('pageerror', (e) => logs.push('PAGEERROR ' + e.message));
      p.on('response', (r) => { if (r.status() >= 400) bad.push(r.status() + ' ' + r.url()); });
      await installQa(p);
      await p.route('**/js/data.js*', async (route) => {
        const resp = await route.fetch();
        let body = await resp.text();
        body = body.replace(/export const FLOOR_ROSTERS = \{[\s\S]*?\n\}/, 'export const FLOOR_ROSTERS = { 1: [], 2: [], 3: [], 4: [] }');
        body = body.replace(/export const FLOOR_SKIRMISH_ROSTERS = \{[\s\S]*?\n\}/, 'export const FLOOR_SKIRMISH_ROSTERS = { 1: [], 2: [], 3: [], 4: [] }');
        await route.fulfill({ response: resp, body, headers: { ...resp.headers(), 'content-type': 'text/javascript' } });
      });
      await p.goto(BASE + '?v=' + V, { waitUntil: 'load', timeout: 30000 });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await enterSelect(p);
      await takeContract(p, 'sweep');
      await p.waitForTimeout(450);

      // Map 1 skirmish room: ROOM 1/2, one active right-hand door, cleared stays 0.
      let st = await info(p);
      console.log('A SKIRMISH', JSON.stringify({ floor: st.floor, phase: st.phase, room: st.roomLabel, status: st.status, doors: activeDoors(st), cleared: st.cleared }));
      if (st.floor !== 1 || st.phase !== 'skirmish' || st.roomLabel !== 'ROOM 1/2') errors.push('A: sweep did not start in map 1 skirmish room: ' + JSON.stringify(st));
      if (!/MAP 1\/2 · ROOM 1\/2 · MOSSLIGHT GLADE/.test(st.status)) errors.push('A: map 1 skirmish HUD status is wrong: ' + st.status);
      if (activeDoors(st).length !== 1) errors.push('A: skirmish room should have one active door: ' + JSON.stringify(activeDoors(st)));
      if (activeDoors(st)[0].x !== 208) errors.push('A: the skirmish door should be the right-hand door at x=208: ' + JSON.stringify(activeDoors(st)));
      if (st.cleared !== 0) errors.push('A: the skirmish room should not count a map: cleared=' + st.cleared);
      if (st.pickups.length !== 0) errors.push('A: skirmish room should have no curse pickups: ' + JSON.stringify(st.pickups));
      // Pause meta names the room.
      await p.keyboard.press('Escape');
      await p.waitForSelector('#pause:not(.hidden)', { timeout: 4000 });
      await p.waitForTimeout(300);
      const pause = await p.evaluate(() => document.getElementById('pause').innerText.replace(/\n+/g, ' | '));
      if (!/Mosslight Glade · room 1\/2/.test(pause) || !/map 1\/2/.test(pause)) errors.push('A: pause does not name room 1/2: ' + pause.slice(0, 260));
      await p.keyboard.press('Escape');
      await p.waitForFunction(() => document.getElementById('pause').classList.contains('hidden'), { timeout: 4000 });
      await p.waitForTimeout(250);

      // Door prompt names the guardian chamber.
      await p.evaluate(() => window.__qaV18.teleport(0, 222, 130));
      await p.waitForTimeout(320);
      const p1 = await promptOf(p);
      console.log('A SKIRMISH PROMPT', JSON.stringify(p1));
      if (p1.hidden || !/Step through → King Slime's chamber/.test(p1.text)) errors.push('A: skirmish door prompt is wrong: ' + JSON.stringify(p1));
      await p.screenshot({ path: `${OUT}/skirmish-clear.png` });

      // Enter the guardian room: ROOM 2/2, two doors, map 1 now counts as cleared.
      await p.evaluate(() => window.__qaV18.teleport(0, 222, 146));
      await p.waitForFunction(() => { const i = window.__qaV18.info(); return i.phase === 'guardian' && i.floor === 1; }, { timeout: 5000 });
      await p.waitForTimeout(450);
      st = await info(p);
      console.log('A GUARDIAN', JSON.stringify({ floor: st.floor, phase: st.phase, room: st.roomLabel, status: st.status, doors: activeDoors(st), cleared: st.cleared }));
      if (st.roomLabel !== 'ROOM 2/2' || activeDoors(st).length !== 2) errors.push('A: guardian room should be ROOM 2/2 with two doors: ' + JSON.stringify(st));
      if (st.finalMap !== false) errors.push('A: map 1 guardian room should not be final');
      if (st.cleared !== 1) errors.push('A: clearing the guardian room should count map 1: cleared=' + st.cleared);
      await p.evaluate(() => window.__qaV18.teleport(0, 98, 130));
      await p.waitForTimeout(320);
      const campPrompt = await promptOf(p);
      if (campPrompt.hidden || !/Step through → The Fence's Camp/.test(campPrompt.text)) errors.push('A: guardian left door should name the camp: ' + JSON.stringify(campPrompt));
      await p.screenshot({ path: `${OUT}/room-clear.png` });

      // Enter the camp, then leave north into map 2's skirmish room.
      await p.evaluate(() => window.__qaV18.teleport(0, 98, 146));
      await p.waitForFunction(() => window.__qaV18.info().mapKind === 'shop', { timeout: 5000 });
      await p.waitForTimeout(420);
      const camp = await info(p);
      if (!/THE FENCE'S CAMP/.test(camp.status)) errors.push('A: camp HUD status is wrong: ' + camp.status);
      await p.evaluate(() => window.__qaV18.teleport(0, 160, 34));
      await p.waitForFunction(() => { const i = window.__qaV18.info(); return i.floor === 2 && i.mapKind === 'combat' && i.phase === 'skirmish'; }, { timeout: 5000 });
      await p.waitForTimeout(450);
      st = await info(p);
      console.log('A MAP2 SKIRMISH', JSON.stringify({ floor: st.floor, phase: st.phase, room: st.roomLabel, status: st.status, doors: activeDoors(st), cleared: st.cleared }));
      if (st.roomLabel !== 'ROOM 1/2' || activeDoors(st).length !== 1 || st.cleared !== 1) errors.push('A: map 2 should start in skirmish room 1/2 with cleared=1: ' + JSON.stringify(st));
      if (!/MAP 2\/2 · ROOM 1\/2 · SUNSCORCH OASIS/.test(st.status)) errors.push('A: map 2 skirmish HUD status is wrong: ' + st.status);
      await p.evaluate(() => window.__qaV18.teleport(0, 222, 130));
      await p.waitForTimeout(320);
      const p2 = await promptOf(p);
      if (p2.hidden || !/Step through → Kitsune's chamber/.test(p2.text)) errors.push('A: map 2 skirmish prompt is wrong: ' + JSON.stringify(p2));
      await p.evaluate(() => window.__qaV18.teleport(0, 222, 146));
      await p.waitForFunction(() => { const i = window.__qaV18.info(); return i.floor === 2 && i.phase === 'guardian'; }, { timeout: 5000 });
      await p.waitForTimeout(450);
      st = await info(p);
      if (st.roomLabel !== 'ROOM 2/2' || activeDoors(st).length !== 2 || st.cleared !== 2 || st.finalMap !== true) errors.push('A: map 2 final guardian state is wrong: ' + JSON.stringify({ room: st.roomLabel, doors: activeDoors(st).length, cleared: st.cleared, finalMap: st.finalMap }));
      await p.evaluate(() => window.__qaV18.teleport(0, 222, 130));
      await p.waitForTimeout(320);
      const finalPrompt = await promptOf(p);
      if (finalPrompt.hidden || !/Step through → Close the contract/.test(finalPrompt.text)) errors.push('A: final-map right door prompt is wrong: ' + JSON.stringify(finalPrompt));
      await p.screenshot({ path: `${OUT}/contract-final-door.png` });
      await p.evaluate(() => window.__qaV18.teleport(0, 222, 146));
      await p.waitForSelector('#end:not(.hidden)', { timeout: 8000 });
      await p.waitForTimeout(500);
      const end = await p.evaluate(() => ({ text: document.getElementById('end').innerText.replace(/\n+/g, ' | '), cards: [...document.querySelectorAll('#end-killers .killer-card')].map((c) => c.dataset.state) }));
      console.log('A END', JSON.stringify({ text: end.text.slice(0, 220), cards: end.cards }));
      if (!/CONTRACT CLOSED/.test(end.text) || !/2\/2/.test(end.text) || !/MAPS CLEARED/.test(end.text)) errors.push('A: controlled sweep end report is wrong: ' + end.text.slice(0, 240));
      if (!end.cards.every((s) => s === 'never-down')) errors.push('A: controlled empty-roster sweep should have only never-down cards: ' + JSON.stringify(end.cards));
      console.log('A errors:', JSON.stringify(logs.slice(0, 5)), 'bad:', JSON.stringify(bad.slice(0, 5)));
      errors.push(...logs, ...bad);
      await p.close();
    }

    // B. Real content: normal play shows the four non-boss skirmish enemies in
    //    room 1/2 on map 1 (no boss HUD).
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
      await p.waitForTimeout(350);
      const st = await info(p);
      console.log('B REAL SKIRMISH', JSON.stringify({ status: st.status, enemies: st.enemies, bossRows: st.bossRows, doors: activeDoors(st).length }));
      if (st.phase !== 'skirmish' || st.roomLabel !== 'ROOM 1/2') errors.push('B: real run did not start in room 1/2');
      const kinds = st.enemies.map((e) => e.kind)
      if (JSON.stringify(kinds) !== JSON.stringify([1, 1, 2, 8])) errors.push('B: map 1 skirmish enemies should be goblin, goblin, imp, slime; got ' + JSON.stringify(kinds));
      if (st.bossRows.length !== 0 || !st.bossHudHidden) errors.push('B: the skirmish room should not show a boss HUD: ' + JSON.stringify(st.bossRows));
      await p.screenshot({ path: `${OUT}/skirmish-forest.png` });
      console.log('B errors:', JSON.stringify(logs.slice(0, 5)));
      errors.push(...logs);
      await p.close();
    }

    // C. Real vault demo: bots clear map 3's skirmish (non-boss) → Basilisk room,
    //    then the sequential vault: Owlbear (ROOM 1/2) → Griffin (ROOM 2/2).
    {
      const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
      const logs = [], bad = [];
      p.on('console', (m) => { if (m.type() === 'error') logs.push(m.text()); });
      p.on('pageerror', (e) => logs.push('PAGEERROR ' + e.message));
      p.on('response', (r) => { if (r.status() >= 400) bad.push(r.status() + ' ' + r.url()); });
      await installQa(p);
      await p.goto(BASE + '?demo=1&contract=vault&v=' + V, { waitUntil: 'load', timeout: 30000 });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      const roomBosses = {}
      const seen = new Set()
      let maxRows = 0
      let endText = ''
      const start = Date.now()
      while (Date.now() - start < 120000) {
        const st = await info(p)
        if (st.endVisible) { endText = st.endText; break }
        const sm = /MAP ([12])\/2 · ROOM ([12])\/2/.exec(st.status)
        if (sm) {
          const key = `map${sm[1]}r${sm[2]}`
          seen.add(key)
          if (!roomBosses[key]) roomBosses[key] = new Set()
          for (const n of st.bossRows) roomBosses[key].add(n)
          maxRows = Math.max(maxRows, st.bossRows.length)
          if (key === 'map2r1' && st.bossRows.includes('Owlbear') && !roomBosses.__shotOwlAt) roomBosses.__shotOwlAt = Date.now()
          if (key === 'map2r1' && st.bossRows.includes('Owlbear') && roomBosses.__shotOwlAt && Date.now() - roomBosses.__shotOwlAt > 1800 && !roomBosses.__shotOwl) {
            roomBosses.__shotOwl = true
            await p.evaluate(() => {
              const el = document.getElementById('boss-banner')
              if (el) { el.classList.add('hidden'); el.classList.remove('show') }
              document.getElementById('stage')?.classList.remove('boss-banner-open')
            })
            await p.waitForTimeout(120)
            await p.screenshot({ path: `${OUT}/vault-owlbear.png` })
          }
          if (key === 'map2r1' && (st.bossDetail || []).some((b) => b.name === 'Owlbear' && /PHASE II/.test(b.text)) && !roomBosses.__shotOwlPhase) {
            roomBosses.__shotOwlPhase = true
            await p.evaluate(() => {
              const el = document.getElementById('boss-banner')
              if (el) { el.classList.add('hidden'); el.classList.remove('show') }
              document.getElementById('stage')?.classList.remove('boss-banner-open')
            })
            await p.waitForTimeout(100)
            await p.screenshot({ path: `${OUT}/boss-owlbear.png` })
          }
          if (key === 'map2r2' && st.bossRows.includes('Griffin') && !roomBosses.__shotGriffinAt) roomBosses.__shotGriffinAt = Date.now()
          if (key === 'map2r2' && st.bossRows.includes('Griffin') && roomBosses.__shotGriffinAt && Date.now() - roomBosses.__shotGriffinAt > 1800 && !roomBosses.__shotGriffin) {
            roomBosses.__shotGriffin = true
            await p.evaluate(() => {
              const el = document.getElementById('boss-banner')
              if (el) { el.classList.add('hidden'); el.classList.remove('show') }
              document.getElementById('stage')?.classList.remove('boss-banner-open')
            })
            await p.waitForTimeout(120)
            await p.screenshot({ path: `${OUT}/vault-griffin.png` })
          }
          if (key === 'map2r2' && (st.bossDetail || []).some((b) => b.name === 'Griffin' && /PHASE III/.test(b.text)) && !roomBosses.__shotGriffinPhase) {
            roomBosses.__shotGriffinPhase = true
            await p.evaluate(() => {
              const el = document.getElementById('boss-banner')
              if (el) { el.classList.add('hidden'); el.classList.remove('show') }
              document.getElementById('stage')?.classList.remove('boss-banner-open')
            })
            await p.waitForTimeout(100)
            await p.screenshot({ path: `${OUT}/boss-griffin.png` })
          }
        }
        await p.waitForTimeout(60)
      }
      const summary = {}
      for (const [k, v] of Object.entries(roomBosses)) if (!k.startsWith('__') && v instanceof Set) summary[k] = [...v]
      console.log('C VAULT RUN', JSON.stringify({ seen: [...seen].sort(), bosses: summary, maxRows, end: endText.slice(0, 260) }), 'logs:', JSON.stringify(logs.slice(0, 5)));
      if (!seen.has('map1r1') || !seen.has('map1r2') || !seen.has('map2r1') || !seen.has('map2r2')) errors.push('C: vault run did not visit all four rooms: ' + JSON.stringify([...seen].sort()));
      if ((summary.map1r1 || []).length !== 0) errors.push('C: map 3 skirmish room (map1r1) should have no boss HUD: ' + JSON.stringify(summary.map1r1));
      if (JSON.stringify(summary.map1r2) !== JSON.stringify(['Basilisk'])) errors.push('C: map 3 guardian room should be Basilisk alone: ' + JSON.stringify(summary.map1r2));
      if (JSON.stringify(summary.map2r1) !== JSON.stringify(['Owlbear'])) errors.push('C: vault room 1/2 should be Owlbear alone: ' + JSON.stringify(summary.map2r1));
      if (JSON.stringify(summary.map2r2) !== JSON.stringify(['Griffin'])) errors.push('C: vault room 2/2 should be Griffin alone: ' + JSON.stringify(summary.map2r2));
      if (maxRows > 1) errors.push('C: the vault showed both bosses in one room (maxRows=' + maxRows + ')');
      if (!/CONTRACT CLOSED/.test(endText) || !/2\/2/.test(endText) || !/7\s*\|\s*ENEMIES DEFEATED/.test(endText)) errors.push('C: vault demo end report is wrong: ' + endText.slice(0, 260));
      errors.push(...logs, ...bad);
      await p.close();
    }

    console.log('ERRORS', JSON.stringify(errors));
    if (errors.length) process.exitCode = 1;
  } finally { await b.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
