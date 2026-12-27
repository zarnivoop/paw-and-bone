const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
(async()=>{const b=await chromium.launch({executablePath: process.env.CHROME_PATH,headless:true,args:['--no-sandbox','--disable-dev-shm-usage','--autoplay-policy=no-user-gesture-required']});try{
 const p=await b.newPage({viewport:{width:1280,height:720}}); const logs=[]; p.on('console',m=>{if(m.type()==='error')logs.push(m.text())}); p.on('pageerror',e=>logs.push('PAGEERROR '+e.message));
 await p.goto('http://127.0.0.1:8765/?v=0.19.0',{waitUntil:'load'}); await p.waitForFunction(()=>document.getElementById('loading')?.classList.contains('hidden'),{timeout:30000}); await p.waitForTimeout(500);
 const result=await p.evaluate(async()=>{
   const files=['title.ogg','fight.ogg','boss.ogg','appraiser.ogg','shoot.wav','hit.wav','pickup.wav','shock.wav','explosion.wav','fireball.wav','coin.wav','boss-roar.wav','win.wav','wipe.wav','ui-move.wav','ui-confirm.wav','ui-back.wav','blessing.wav'];
   const out=[];
   for (const f of files) {
     const a=new Audio('assets/audio/'+f); a.preload='auto';
     const res=await new Promise(resolve=>{
       const t=setTimeout(()=>resolve({file:f, ok:false, err:'timeout', dur:a.duration}), 4000);
       a.addEventListener('loadedmetadata',()=>{clearTimeout(t);resolve({file:f, ok:true, dur:+a.duration.toFixed(2)})});
       a.addEventListener('error',()=>{clearTimeout(t);resolve({file:f, ok:false, err:'decode/load error', dur:a.duration})});
       a.load();
     });
     out.push(res);
   }
   return out;
 });
 console.log(JSON.stringify(result,null,0));
 console.log('logs',logs);
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
