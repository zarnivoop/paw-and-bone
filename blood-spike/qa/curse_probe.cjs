const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
const BASE = 'http://127.0.0.1:8765/';
const exe = process.env.CHROME_PATH;
(async()=>{const b=await chromium.launch({executablePath:exe,headless:true,args:['--no-sandbox','--disable-dev-shm-usage','--autoplay-policy=no-user-gesture-required']});try{
 const p=await b.newPage({viewport:{width:1280,height:720}}); const errs=[]; p.on('console',m=>{if(m.type()==='error')errs.push(m.text())}); p.on('pageerror',e=>errs.push('PAGEERROR '+e.message));
 await p.route('**/js/data.js*', async route => {
   const resp=await route.fetch(); let body=await resp.text();
   body=body.replace(/export const FLOOR_ROSTERS = \{[\s\S]*?\n\}/, 'export const FLOOR_ROSTERS = { 1: [], 2: [], 3: [], 4: [] }');
   body=body.replace(/export const FLOOR_PICKUP_KINDS = \{[^\n]*\}/, 'export const FLOOR_PICKUP_KINDS = { 1: [3, 4], 2: [3, 4], 3: [3, 4], 4: [3, 4] }');
   await route.fulfill({response:resp, body, headers:{...resp.headers(), 'content-type':'text/javascript'}});
 });
 await p.route('**/assets/rooms/rooms.json*', async route => {
   const resp=await route.fetch(); const data=await resp.json();
   const f1=data.floors.find(f=>f.id===1); f1.pickupSpawns=[[140,139],[151,140]];
   await route.fulfill({response:resp, body:JSON.stringify(data), headers:{...resp.headers(), 'content-type':'application/json'}});
 });
 await p.goto(BASE+'?v=0.19.0',{waitUntil:'load'}); await p.waitForFunction(()=>document.getElementById('loading')?.classList.contains('hidden'),{timeout:30000});
 await p.click('#menu-new'); await p.waitForSelector('#lobby:not(.hidden)',{timeout:5000}); await p.waitForTimeout(200);
 await p.click('#join-kbm'); await p.waitForTimeout(250);
 console.log('after join:', await p.evaluate(()=>({lobby:!document.getElementById('lobby').classList.contains('hidden'),label:document.getElementById('start-btn').textContent,focus:document.activeElement?.id,startDisabled:document.getElementById('start-btn').disabled})));
 await p.click('#start-btn'); await p.waitForTimeout(500);
 console.log('after start:', await p.evaluate(()=>({board:!document.getElementById('contract-board').classList.contains('hidden'),lobby:!document.getElementById('lobby').classList.contains('hidden'),focus:document.activeElement?.id,toast:document.getElementById('toast')?.innerText})));
 await p.waitForSelector('#contract-board:not(.hidden)',{timeout:5000}); await p.waitForTimeout(200);
 await p.click('.scenario-node[data-scenario="sweep"]'); await p.waitForTimeout(150);
 await p.click('#take-contract-btn'); await p.waitForSelector('#hud:not(.hidden)',{timeout:10000}); await p.waitForTimeout(500);
 const prompt1=await p.locator('#map-prompt').innerText().catch(()=>'');
 console.log('prompt1:', prompt1.replace(/\n+/g,' | ').slice(0,220));
 await p.keyboard.press('Space'); await p.waitForTimeout(350);
 const one=await p.evaluate(()=>({prompt:document.getElementById('map-prompt')?.innerText||'',curses:[...document.querySelectorAll('#hud-top .pcard[data-slot="0"] .curse b')].map(e=>e.innerText),toast:document.getElementById('toast')?.innerText||'',imgs:[...document.querySelectorAll('#hud-top .pcard[data-slot="0"] .curse img')].map(i=>i.getAttribute('src'))}));
 console.log('one:', JSON.stringify(one));
 await p.keyboard.press('Space'); await p.waitForTimeout(450);
 const two=await p.evaluate(()=>({prompt:document.getElementById('map-prompt')?.innerText||'',curses:[...document.querySelectorAll('#hud-top .pcard[data-slot="0"] .curse b')].map(e=>e.innerText),toast:document.getElementById('toast')?.innerText||'',imgs:[...document.querySelectorAll('#hud-top .pcard[data-slot="0"] .curse img')].map(i=>i.getAttribute('src'))}));
 console.log('two:', JSON.stringify(two));
 await p.keyboard.press('Escape'); await p.waitForSelector('#pause:not(.hidden)',{timeout:4000}); await p.waitForTimeout(350);
 const pause=await p.evaluate(()=>({text:document.getElementById('pause').innerText.replace(/\n+/g,' | ').slice(0,1200)}));
 console.log('pause:', JSON.stringify(pause));
 await p.screenshot({path:'docs/screenshots/curses.png'});
 console.log('errs:', errs);
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
