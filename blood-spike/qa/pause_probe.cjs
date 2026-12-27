const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
const URL = 'http://127.0.0.1:8765/';
const exe = process.env.CHROME_PATH;
(async()=>{const b=await chromium.launch({executablePath:exe,headless:true,args:['--no-sandbox','--disable-dev-shm-usage','--autoplay-policy=no-user-gesture-required']});try{
 const p=await b.newPage({viewport:{width:1280,height:720}});
 const logs=[]; p.on('console',m=>{if(m.type()==='error')logs.push(m.text())}); p.on('pageerror',e=>logs.push('PAGEERROR '+e.message));
 await p.route('**/js/main.js*', async route => {
   const resp = await route.fetch(); let body = await resp.text();
   body += `\nwindow.__qaV13 = { state() { return { mode, mapKind, options: run?.shopOptions || [], players: (snap?.players || []).map((p, i) => ({ i, active: p.active, curse: p.curse, risk: p.risk, pack2: p.blessingPack2, weaponId: p.weaponId, maxHp: p.maxHp })) } }, redeem(slot, altarIndex) { return performRedeem(slot, altarIndex) }, openPause() { if (mode === 'play' && !paused) openPause() } };\n`;
   await route.fulfill({ response: resp, body, headers: { ...resp.headers(), 'content-type': 'text/javascript' } });
 });
 await p.goto(URL + '?demo=1&noauto=1&seed=6&v=0.19.0', { waitUntil:'load' });
 await p.waitForFunction(()=>document.getElementById('loading')?.classList.contains('hidden'),{timeout:30000});
 let ready=false; for(let i=0;i<900;i++){await p.waitForTimeout(30);ready=await p.evaluate(()=>((document.getElementById('hud-status')?.textContent)||'').includes("THE FENCE'S CAMP")&&!document.getElementById('shop-guide-btn')?.classList.contains('hidden'));if(ready)break;}
 console.log('camp ready:', ready);
 let state=await p.evaluate(()=>window.__qaV13.state()); console.log('state:', JSON.stringify(state));
 const opts=state.options; const gcIdx=opts.indexOf(12); console.log('options', opts, 'gcIdx', gcIdx);
 if (gcIdx>=0) {
   const victim=state.players.find(pl=>pl.active && (pl.curse&3));
   if (!victim) console.log('no cursed hero');
   else { const ok=await p.evaluate(([slot,idx])=>window.__qaV13.redeem(slot,idx),[victim.i,gcIdx]); await p.waitForTimeout(400); state=await p.evaluate(()=>window.__qaV13.state()); console.log('redeem Glass Cannon for slot', victim.i, 'ok', ok, 'state', JSON.stringify(state.players[victim.i])); }
 }
 // Also redeem Warm Milk for anyone still cursed at its altar if present
 state=await p.evaluate(()=>window.__qaV13.state());
 const wmIdx=state.options.indexOf(9);
 if (wmIdx>=0) { const v2=state.players.find(pl=>pl.active && (pl.curse&3)); if (v2) { const ok=await p.evaluate(([slot,idx])=>window.__qaV13.redeem(slot,idx),[v2.i,wmIdx]); await p.waitForTimeout(400); state=await p.evaluate(()=>window.__qaV13.state()); console.log('redeem Warm Milk for slot', v2.i, 'ok', ok, 'state', JSON.stringify(state.players[v2.i])); } }
 await p.evaluate(()=>window.__qaV13.openPause()); await p.waitForTimeout(500);
 const pause=await p.evaluate(()=>({visible:!document.getElementById('pause').classList.contains('hidden'),text:document.getElementById('pause').innerText.replace(/\n+/g,' | ').slice(0,2000),pack2:document.querySelectorAll('#pause .pause-player').length}));
 console.log('PAUSE', JSON.stringify(pause));
 console.log('logs', logs);
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
