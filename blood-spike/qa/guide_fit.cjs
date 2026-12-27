const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
(async()=>{const b=await chromium.launch({executablePath: process.env.CHROME_PATH,headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});try{
 const p=await b.newPage({viewport:{width:1280,height:720}});
 await p.goto('http://127.0.0.1:8765/?demo=1&noauto=1&seed=6&v=0.19.0',{waitUntil:'load'}); await p.waitForFunction(()=>document.getElementById('loading')?.classList.contains('hidden'),{timeout:30000});
 let ready=false; for(let i=0;i<900;i++){await p.waitForTimeout(30);ready=await p.evaluate(()=>((document.getElementById('hud-status')?.textContent)||'').includes("THE FENCE'S CAMP")&&!document.getElementById('shop-guide-btn')?.classList.contains('hidden'));if(ready)break;}
 if(ready){await p.click('#shop-guide-btn');await p.waitForSelector('#shop-guide:not(.hidden)',{timeout:5000});await p.waitForTimeout(200);
  console.log(JSON.stringify(await p.evaluate(()=>{const el=document.querySelector('#shop-guide .shop-guide-panel');const r=el.getBoundingClientRect();const back=document.querySelector('#shop-guide .primary')?.getBoundingClientRect();return {top:+r.top.toFixed(1),bottom:+r.bottom.toFixed(1),scrollH:el.scrollHeight,clientH:el.clientHeight,backBottom:back?+back.bottom.toFixed(1):null,viewportH:innerHeight}})));}
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
