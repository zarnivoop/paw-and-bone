const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
(async()=>{const b=await chromium.launch({executablePath: process.env.CHROME_PATH,headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});try{
 const p=await b.newPage({viewport:{width:1280,height:720}}); const errs=[]; p.on('console',m=>{if(m.type()==='error')errs.push(m.text())}); p.on('pageerror',e=>errs.push('PAGEERROR '+e.message));
 await p.goto('http://127.0.0.1:8765/?v=0.19.0',{waitUntil:'load'}); await p.waitForFunction(()=>document.getElementById('loading')?.classList.contains('hidden')&&document.querySelector('.start-item.pad-focus'),{timeout:30000}); await p.waitForTimeout(400);
 await p.keyboard.press('ArrowDown'); await p.waitForTimeout(140); await p.keyboard.press('ArrowDown'); await p.waitForTimeout(140); await p.keyboard.press('Enter'); await p.waitForTimeout(500);
 const info=await p.evaluate(()=>{const el=document.querySelector('.about-panel');const r=el.getBoundingClientRect();return {top:+r.top.toFixed(1),bottom:+r.bottom.toFixed(1),scrollH:el.scrollHeight,clientH:el.clientHeight,copy:el.innerText.replace(/\n+/g,' | ').slice(-500)}});
 await p.screenshot({path:'docs/screenshots/about.png'}); console.log(JSON.stringify(info), 'errs', errs);
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
