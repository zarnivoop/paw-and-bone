const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
const URL = 'http://127.0.0.1:8765/';
const exe = process.env.CHROME_PATH;
(async()=>{const b=await chromium.launch({executablePath:exe,headless:true,args:['--no-sandbox','--disable-dev-shm-usage','--autoplay-policy=no-user-gesture-required']});try{
 // 1) seeded end-killers run
 {
  const p=await b.newPage({viewport:{width:1280,height:720}}); const logs=[]; p.on('console',m=>{if(m.type()==='error')logs.push(m.text())}); p.on('pageerror',e=>logs.push('PAGEERROR '+e.message));
  await p.goto(URL+'?demo=1&seed=305419896&v=0.19.0',{waitUntil:'load'}); await p.waitForFunction(()=>document.getElementById('loading')?.classList.contains('hidden'),{timeout:30000});
  await p.waitForSelector('#end:not(.hidden)',{timeout:120000}); await p.waitForTimeout(500);
  const info=await p.evaluate(()=>({end:document.getElementById('end').innerText.replace(/\n+/g,' | ').slice(0,520),cards:[...document.querySelectorAll('#end-killers .killer-card')].map(c=>({state:c.dataset.state,text:c.innerText.replace(/\n+/g,' | ').slice(0,120)})),picks:[...document.querySelectorAll('#end-picks .pick')].map(e=>e.innerText.replace(/\n+/g,' ')),panel:(()=>{const el=document.getElementById('end-panel');const r=el.getBoundingClientRect();return {top:+r.top.toFixed(1),bottom:+r.bottom.toFixed(1),scrollH:el.scrollHeight,clientH:el.clientHeight}})()}));
  console.log('SEED305',JSON.stringify(info)); console.log('SEED305 logs',logs);
  await p.close();
 }
 // 2) camp guide for seed 6 (options [2,12,7], shop [20,11] from probe): inspect new blessing + weapon UI
 {
  const p=await b.newPage({viewport:{width:1280,height:720}}); const logs=[]; p.on('console',m=>{if(m.type()==='error')logs.push(m.text())}); p.on('pageerror',e=>logs.push('PAGEERROR '+e.message));
  await p.goto(URL+'?demo=1&noauto=1&seed=6&v=0.19.0',{waitUntil:'load'}); await p.waitForFunction(()=>document.getElementById('loading')?.classList.contains('hidden'),{timeout:30000});
  let campReady=false; for(let i=0;i<900;i++){await p.waitForTimeout(30); campReady=await p.evaluate(()=>((document.getElementById('hud-status')?.textContent)||'').includes("THE FENCE'S CAMP")&&!document.getElementById('shop-guide-btn')?.classList.contains('hidden')); if(campReady) break;}
  console.log('campReady seed6:',campReady);
  if(campReady){
    await p.click('#shop-guide-btn'); await p.waitForSelector('#shop-guide:not(.hidden)',{timeout:5000}); await p.waitForTimeout(200);
    const info=await p.evaluate(()=>({weapons:[...document.querySelectorAll('#shop-guide .guide-card.weapon')].map(c=>({name:c.querySelector('.shop-name')?.innerText,desc:c.querySelector('.shop-desc')?.innerText,labels:[...c.querySelectorAll('.vital-label')].map(e=>e.innerText),values:[...c.querySelectorAll('.vital-value')].map(e=>e.innerText)})),altars:[...document.querySelectorAll('#shop-guide .guide-card.blessing')].map(c=>c.innerText.replace(/\n+/g,' | ').slice(0,180)),panel:(()=>{const el=document.querySelector('#shop-guide .shop-guide-panel');const r=el.getBoundingClientRect();return {top:+r.top.toFixed(1),bottom:+r.bottom.toFixed(1),scrollH:el.scrollHeight,clientH:el.clientHeight}})()}));
    console.log('GUIDE6',JSON.stringify(info));
    await p.screenshot({path:'docs/screenshots/shop-guide-v13.png'});
  }
  console.log('GUIDE logs',logs); await p.close();
 }
 // 3) start menu UI sfx requests
 {
  const p=await b.newPage({viewport:{width:1280,height:720}}); const audio=[]; p.on('response',r=>{if(/\/assets\/audio\/(ui-|title)/.test(r.url()))audio.push(r.status()+' '+r.url().split('/').pop())});
  await p.goto(URL+'?v=0.19.0',{waitUntil:'load'}); await p.waitForFunction(()=>document.getElementById('loading')?.classList.contains('hidden'),{timeout:30000}); await p.waitForTimeout(400);
  await p.keyboard.press('ArrowDown'); await p.waitForTimeout(200);
  await p.keyboard.press('ArrowUp'); await p.waitForTimeout(200);
  await p.keyboard.press('Enter'); await p.waitForTimeout(400);
  await p.keyboard.press('Escape'); await p.waitForTimeout(300);
  console.log('UI audio:',JSON.stringify([...new Set(audio)]));
  await p.close();
 }
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
