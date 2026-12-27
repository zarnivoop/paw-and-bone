const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
(async()=>{const b=await chromium.launch({executablePath: process.env.CHROME_PATH,headless:true,args:['--no-sandbox','--disable-dev-shm-usage','--autoplay-policy=no-user-gesture-required']});try{
 const p=await b.newPage({viewport:{width:1280,height:720}}); const logs=[],bad=[],seen=[];
 p.on('console',m=>{if(m.type()==='error')logs.push(m.text())}); p.on('pageerror',e=>logs.push('PAGEERROR '+e.message));
 p.on('response',r=>{if(r.status()>=400)bad.push(r.status()+' '+r.url());if(/\.(png|ogg|wav)$/.test(r.url()))seen.push(r.status()+' '+r.url().split('/').pop())});
 await p.goto('http://127.0.0.1:8767/?v=0.19.0',{waitUntil:'load'}); await p.waitForFunction(()=>document.getElementById('loading')?.classList.contains('hidden'),{timeout:30000}); await p.waitForTimeout(700);
 const info=await p.evaluate(()=>({title:document.title,version:document.querySelector('.start-version')?.textContent,startVisible:!document.getElementById('start').classList.contains('hidden'),focus:document.activeElement?.id,icons:[18,19,20,21].map(id=>document.querySelector(`img[src*="w${id}.png"]`)?1:0)}));
 console.log('ZIP',JSON.stringify(info));
 console.log('ZIP audio',JSON.stringify([...new Set(seen.filter(x=>/\.(ogg|wav)$/.test(x)))]));
 console.log('ZIP new icons',JSON.stringify([...new Set(seen.filter(x=>/w(18|19|20|21)\.png|warmmilk|magnet|fury|glasscannon\.png/.test(x)))]));
 console.log('ZIP bad',JSON.stringify(bad),'logs',JSON.stringify(logs));
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
