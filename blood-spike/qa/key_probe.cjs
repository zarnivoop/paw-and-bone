const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
(async()=>{const b=await chromium.launch({executablePath: process.env.CHROME_PATH,headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});try{
 const p=await b.newPage({viewport:{width:1920,height:1080}});
 const logs=[]; p.on('console',m=>logs.push(m.type()+': '+m.text())); p.on('pageerror',e=>logs.push('PAGEERROR '+e.message));
 await p.goto('http://127.0.0.1:8765/',{waitUntil:'load'}); await p.waitForFunction(()=>document.getElementById('loading')?.classList.contains('hidden'),{timeout:30000}); await p.waitForTimeout(400);
 const state=async label=>console.log(label, await p.evaluate(()=>({start:!document.getElementById('start').classList.contains('hidden'), lobby:!document.getElementById('lobby').classList.contains('hidden'), about:!document.getElementById('about').classList.contains('hidden'), active:document.activeElement?.id, pf:[...document.querySelectorAll('.start-item')].map(e=>e.classList.contains('pad-focus')), fs:!!document.fullscreenElement})));
 await state('initial');
 await p.keyboard.press('ArrowDown'); await p.waitForTimeout(200); await state('after down1');
 await p.keyboard.press('ArrowDown'); await p.waitForTimeout(200); await state('after down2');
 await p.keyboard.press('ArrowUp'); await p.waitForTimeout(200); await state('after up1');
 await p.keyboard.press('Enter'); await p.waitForTimeout(400); await state('after enter');
 await p.keyboard.press('Escape'); await p.waitForTimeout(300); await state('after esc');
 // now fullscreen button twice
 await p.locator('#fullscreen-btn').click(); await p.waitForTimeout(500); await state('after fs enter');
 await p.locator('#fullscreen-btn').click(); await p.waitForTimeout(500); await state('after fs exit');
 await p.keyboard.press('ArrowDown'); await p.waitForTimeout(250); await state('after down post-fs');
 await p.keyboard.press('ArrowDown'); await p.waitForTimeout(250); await state('after down2 post-fs');
 await p.keyboard.press('Enter'); await p.waitForTimeout(400); await state('after enter post-fs');
 console.log('logs',logs);
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
