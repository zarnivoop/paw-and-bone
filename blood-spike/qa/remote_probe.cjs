const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
(async()=>{const b=await chromium.launch({executablePath: process.env.CHROME_PATH,headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});try{
 const p=await b.newPage({viewport:{width:1920,height:1080}});
 const logs=[]; p.on('console',m=>logs.push(m.type()+': '+m.text())); p.on('pageerror',e=>logs.push('PAGEERROR '+e.message));
 await p.goto('http://127.0.0.1:8765/',{waitUntil:'load'}); await p.waitForFunction(()=>document.getElementById('loading')?.classList.contains('hidden'),{timeout:30000}); await p.waitForTimeout(350);
 const st=async label=>console.log(label, await p.evaluate(()=>({start:!document.getElementById('start').classList.contains('hidden'), ledger:!document.getElementById('ledger').classList.contains('hidden'), about:!document.getElementById('about').classList.contains('hidden'), lobby:!document.getElementById('lobby').classList.contains('hidden'), active:document.activeElement?.id, pf:[...document.querySelectorAll('.start-item')].map(e=>e.classList.contains('pad-focus'))})));
 await p.keyboard.press('ArrowDown'); await p.waitForTimeout(200); await st('down -> Unlocks');
 // Select alias should confirm Unlocks
 await p.evaluate(()=>dispatchEvent(new KeyboardEvent('keydown', {code:'Select', key:'Select', bubbles:true})));
 await p.evaluate(()=>dispatchEvent(new KeyboardEvent('keyup', {code:'Select', key:'Select', bubbles:true})));
 await p.waitForTimeout(400); await st('Select -> ledger');
 // GoBack alias should close ledger
 await p.evaluate(()=>dispatchEvent(new KeyboardEvent('keydown', {code:'GoBack', key:'GoBack', bubbles:true})));
 await p.evaluate(()=>dispatchEvent(new KeyboardEvent('keyup', {code:'GoBack', key:'GoBack', bubbles:true})));
 await p.waitForTimeout(350); await st('GoBack -> start');
 // Empty code, key Enter on focused item
 await p.keyboard.press('ArrowDown'); await p.waitForTimeout(200); await st('down -> About');
 await p.evaluate(()=>dispatchEvent(new KeyboardEvent('keydown', {code:'', key:'Enter', bubbles:true})));
 await p.evaluate(()=>dispatchEvent(new KeyboardEvent('keyup', {code:'', key:'Enter', bubbles:true})));
 await p.waitForTimeout(350); await st('key Enter empty code -> about');
 await p.keyboard.press('Escape'); await p.waitForTimeout(300); await st('Esc -> start');
 console.log('logs',logs);
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
