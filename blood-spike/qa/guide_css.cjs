const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
(async()=>{const b=await chromium.launch({executablePath: process.env.CHROME_PATH,headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});try{
 const p=await b.newPage({viewport:{width:1280,height:720}});
 await p.goto('http://127.0.0.1:8765/?demo=1&noauto=1&seed=6&v=0.19.0',{waitUntil:'load'}); await p.waitForFunction(()=>document.getElementById('loading')?.classList.contains('hidden'),{timeout:30000});
 let ready=false; for(let i=0;i<900;i++){await p.waitForTimeout(30);ready=await p.evaluate(()=>((document.getElementById('hud-status')?.textContent)||'').includes("THE FENCE'S CAMP")&&!document.getElementById('shop-guide-btn')?.classList.contains('hidden'));if(ready)break;}
 if(ready){await p.click('#shop-guide-btn');await p.waitForSelector('#shop-guide:not(.hidden)',{timeout:5000});await p.waitForTimeout(200);
  console.log(await p.evaluate(()=>{const el=document.querySelector('#shop-guide .shop-guide-panel');const cs=getComputedStyle(el);const overlay=document.getElementById('shop-guide');const oc=getComputedStyle(overlay);return {maxH:cs.maxHeight,height:cs.height,padding:cs.padding,display:cs.display,overlayPadding:oc.padding,overlayAlign:oc.alignItems,overlayOverflow:oc.overflow,panelClass:el.className,html:el.outerHTML.slice(0,180)}}));}
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
