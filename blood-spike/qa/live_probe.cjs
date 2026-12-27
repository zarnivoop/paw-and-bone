const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright-core');
const URL = 'http://127.0.0.1:8765/';
const exe = process.env.CHROME_PATH;
(async()=>{
  const b = await chromium.launch({ executablePath: exe, headless: true, args: ['--no-sandbox','--disable-dev-shm-usage','--autoplay-policy=no-user-gesture-required'] });
  try {
    // boot probe: assets + audio + console
    {
      const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
      const logs=[], bad=[], assets=[], audio=[];
      p.on('console', m => { if (m.type()==='error') logs.push(m.text()) });
      p.on('pageerror', e => logs.push('PAGEERROR '+e.message));
      p.on('response', r => {
        if (r.status() >= 400) bad.push(r.status()+' '+r.url());
        if (/\/assets\/audio\//.test(r.url())) audio.push(r.status()+' '+r.url().split('/').pop());
        if (/\/(w(18|19|20|21)|warmmilk|magnet|fury|glasscannon)\.png/.test(r.url())) assets.push(r.status()+' '+r.url().split('/').pop());
      });
      await p.goto(URL + '?v=0.19.0', { waitUntil: 'load' });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      await p.waitForTimeout(700);
      const info = await p.evaluate(() => ({
        title: document.title,
        startVisible: !document.getElementById('start').classList.contains('hidden'),
        version: document.querySelector('.start-version')?.textContent,
        newWeapons: [18,19,20,21].map(id => document.querySelector(`script`) ? null : null),
      }));
      console.log('BOOT', JSON.stringify(info));
      console.log('BOOT new icons:', JSON.stringify([...new Set(assets)]));
      console.log('BOOT audio requests:', JSON.stringify([...new Set(audio)]));
      console.log('BOOT bad:', JSON.stringify(bad), 'logs:', JSON.stringify(logs));
      await p.close();
    }
    // demo probe: full default run
    {
      const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
      const logs=[], bad=[];
      p.on('console', m => { if (m.type()==='error') logs.push(m.text()) });
      p.on('pageerror', e => logs.push('PAGEERROR '+e.message));
      p.on('response', r => { if (r.status() >= 400) bad.push(r.status()+' '+r.url()) });
      await p.goto(URL + '?demo=1&v=0.19.0', { waitUntil: 'load' });
      await p.waitForFunction(() => document.getElementById('loading')?.classList.contains('hidden'), { timeout: 30000 });
      const t0 = Date.now();
      await p.waitForSelector('#end:not(.hidden)', { timeout: 120000 });
      await p.waitForTimeout(500);
      const info = await p.evaluate(() => ({
        end: document.getElementById('end').innerText.replace(/\n+/g,' | ').slice(0, 700),
        cards: [...document.querySelectorAll('#end-killers .killer-card')].map(c => c.dataset.state + ': ' + c.innerText.replace(/\n+/g,' | ').slice(0, 100)),
        picks: [...document.querySelectorAll('#end-picks .pick')].map(e => e.innerText.replace(/\n+/g,' ')),
        panel: (()=>{const el=document.getElementById('end-panel');const r=el.getBoundingClientRect();return {top:+r.top.toFixed(1),bottom:+r.bottom.toFixed(1),scrollH:el.scrollHeight,clientH:el.clientHeight}})(),
        audio: performance.getEntriesByType('resource').filter(r => /\.(ogg|wav)(\?|$)/.test(r.name)).map(r => r.name.split('/').pop()),
      }));
      console.log('DEMO wall ms:', Date.now()-t0);
      console.log('DEMO', JSON.stringify(info));
      console.log('DEMO bad:', JSON.stringify(bad), 'logs:', JSON.stringify(logs));
      await p.close();
    }
  } finally { await b.close(); }
})().catch(e => { console.error(e); process.exit(1); });
