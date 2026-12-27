const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
const path = require('path');
const URL = 'http://127.0.0.1:8765/';
const exe = process.env.CHROME_PATH;
(async()=>{const b=await chromium.launch({executablePath:exe,headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});try{
 // keyboard back + recapture start/about/lobby at v0.12.3
 const ctx=await b.newContext({viewport:{width:1280,height:720}}); const p=await ctx.newPage();
 const errs=[]; p.on('console',m=>{if(m.type()==='error')errs.push(m.text())}); p.on('pageerror',e=>errs.push('PAGEERROR '+e.message));
 await p.goto(URL+'?v=0.12.3',{waitUntil:'load'}); await p.waitForFunction(()=>document.getElementById('loading')?.classList.contains('hidden')&&document.querySelector('.start-item.pad-focus'),{timeout:30000}); await p.waitForTimeout(350);
 await p.screenshot({path:'docs/screenshots/start.png'});
 await p.keyboard.press('ArrowDown'); await p.waitForTimeout(140); await p.keyboard.press('ArrowDown'); await p.waitForTimeout(140); await p.keyboard.press('Enter'); await p.waitForTimeout(380);
 await p.screenshot({path:'docs/screenshots/about.png'});
 await p.keyboard.press('Escape'); await p.waitForTimeout(300);
 await p.keyboard.press('ArrowUp'); await p.waitForTimeout(140); await p.keyboard.press('ArrowUp'); await p.waitForTimeout(140);
 await p.keyboard.press('Enter'); await p.waitForTimeout(400);
 await p.keyboard.press('Enter'); await p.waitForTimeout(350);
 // select Biscuit with two arrow clicks
 for (let i=0;i<2;i++){ await p.locator('.hero-arrow[data-hero-slot="0"][data-hero-dir="1"]').click(); await p.waitForTimeout(180); }
 await p.waitForTimeout(200);
 const shot=await p.evaluate(()=>({hero:document.querySelector('.slot[data-slot="0"] .slot-name')?.textContent, focus:document.activeElement?.id, ring:document.getElementById('start-btn').classList.contains('pad-focus'), hint:document.getElementById('lobby-hint').innerText}));
 await p.screenshot({path:'docs/screenshots/lobby.png'});
 console.log('lobby capture:',JSON.stringify(shot));
 // Escape back from hero select
 await p.keyboard.press('Escape'); await p.waitForTimeout(350);
 console.log('Esc back -> start visible:', await p.locator('#start').isVisible(), 'lobby hidden:', !(await p.locator('#lobby').isVisible()), 'focus:', await p.evaluate(()=>document.activeElement?.id), 'errs', errs);
 await ctx.close();
 // pad B back
 const ctx2=await b.newContext({viewport:{width:1280,height:720}}); const p2=await ctx2.newPage();
 const errs2=[]; p2.on('console',m=>{if(m.type()==='error')errs2.push(m.text())}); p2.on('pageerror',e=>errs2.push('PAGEERROR '+e.message));
 await p2.addInitScript(()=>{window.__pad={connected:true,index:0,id:'Simulated Shield Controller',mapping:'standard',axes:[0,0,0,0],buttons:Array.from({length:17},()=>({pressed:false,value:0,touched:false}))};try{Object.defineProperty(navigator,'getGamepads',{value:()=>[window.__pad],configurable:true})}catch(e){}});
 await p2.goto(URL+'?v=0.12.3',{waitUntil:'load'}); await p2.waitForFunction(()=>document.getElementById('loading')?.classList.contains('hidden'),{timeout:30000}); await p2.waitForTimeout(350);
 const press=async(i,ms=130)=>{await p2.evaluate(i=>{window.__pad.buttons[i]={pressed:true,value:1,touched:true}},i);await p2.waitForTimeout(ms);await p2.evaluate(i=>{window.__pad.buttons[i]={pressed:false,value:0,touched:false}},i);await p2.waitForTimeout(150)};
 await press(0); // open hero select + join P1
 await press(1); // B back
 console.log('Pad B back -> start:', await p2.locator('#start').isVisible(), 'lobby hidden:', !(await p2.locator('#lobby').isVisible()), 'pad B did not open map:', !(await p2.locator('#contract-board').isVisible()), 'errs', errs2);
 await ctx2.close();
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
