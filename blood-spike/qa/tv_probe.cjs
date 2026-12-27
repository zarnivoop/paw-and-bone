const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
(async()=>{const b=await chromium.launch({executablePath: process.env.CHROME_PATH,headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});try{
 const ctx=await b.newContext({viewport:{width:1920,height:1080},hasTouch:true,userAgent:'Mozilla/5.0 (Linux; Android 11; SHIELD Android TV Build/RQ1A) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'});
 const p=await ctx.newPage(); const logs=[]; p.on('console',m=>{if(m.type()==='error')logs.push(m.text())}); p.on('pageerror',e=>logs.push('PAGEERROR '+e.message));
 await p.goto('http://127.0.0.1:8765/',{waitUntil:'load'}); await p.waitForFunction(()=>document.getElementById('loading')?.classList.contains('hidden'),{timeout:30000}); await p.waitForTimeout(400);
 const st=async label=>console.log(label, await p.evaluate(()=>{const sr=document.getElementById('stage').getBoundingClientRect();return {fs:!!(document.fullscreenElement||document.webkitFullscreenElement), btn:document.getElementById('fullscreen-btn').textContent, active:document.activeElement?.id, pf:[...document.querySelectorAll('.start-item')].map(e=>e.classList.contains('pad-focus')), stage:{l:+sr.left.toFixed(1),t:+sr.top.toFixed(1),w:+sr.width.toFixed(1),h:+sr.height.toFixed(1)}, inner:[innerWidth,innerHeight], vv:window.visualViewport?[+visualViewport.width.toFixed(1),+visualViewport.height.toFixed(1)]:null}}));
 await st('initial TV');
 await p.keyboard.press('ArrowDown'); await p.waitForTimeout(600); await st('after ArrowDown (auto fs?)');
 await p.keyboard.press('ArrowDown'); await p.waitForTimeout(250); await st('after 2nd ArrowDown');
 // Select confirms focused item (About)
 await p.evaluate(()=>{ dispatchEvent(new KeyboardEvent('keydown',{code:'Select',key:'Select',bubbles:true})); dispatchEvent(new KeyboardEvent('keyup',{code:'Select',key:'Select',bubbles:true})); });
 await p.waitForTimeout(400); await st('after Select');
 // First interaction test: click Fullscreen button (if not already fs, toggle)
 await p.locator('#fullscreen-btn').tap(); await p.waitForTimeout(600); await st('after Fullscreen tap');
 console.log('errors',logs);
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
