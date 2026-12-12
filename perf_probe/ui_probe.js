// node ui_probe.js [msedge|chromium] : opens the PERF case, clicks "חשב זכויות", times it, reopens. Port 8799.
const { chromium } = require('playwright');
const BASE = 'http://127.0.0.1:8799';
(async () => {
  const channel = process.argv[2] || 'msedge';
  const b = await chromium.launch(channel === 'chromium' ? {} : { channel, headless: false, args: ['--start-maximized'] });
  const ctx = await b.newContext(channel === 'chromium' ? { viewport: { width: 1920, height: 1040 } } : { viewport: null });
  const p = await ctx.newPage();
  let T0 = Date.now();
  const t = () => ((Date.now() - T0) / 1000).toFixed(2);
  p.on('request', r => { const u = r.url(); if (/calculate|cases\/(save|load)/.test(u)) console.log('REQ ', t(), r.method(), u.replace(BASE, ''), 'body', (r.postData() || '').length); });
  p.on('requestfinished', r => { const u = r.url(); if (/calculate|cases\/(save|load)/.test(u)) { const tm = r.timing(); console.log('DONE', t(), u.replace(BASE, ''), 'server', Math.round(tm.responseStart - tm.requestStart) + 'ms', 'download', Math.round(tm.responseEnd - tm.responseStart) + 'ms'); } });
  // Start without results, so "חשב זכויות" is enabled
  const inp = JSON.parse(require('fs').readFileSync(require('path').join(__dirname, 'case_input.json'), 'utf8'));
  await fetch(BASE + '/cases/save', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ case_id: '11111111-1111-4111-8111-111111111111', input: inp, cache: null }) });
  await p.goto(BASE + '/'); await p.waitForTimeout(2500);
  await p.getByText('מנהל התיקים').first().click(); await p.waitForTimeout(2000);
  await p.getByText('PERF').first().click(); await p.waitForTimeout(2500);
  await p.evaluate(() => { window.__lt = []; new PerformanceObserver(l => { for (const e of l.getEntries()) window.__lt.push([Math.round(e.startTime - window.__t0), Math.round(e.duration)]); }).observe({ type: 'longtask' }); window.__t0 = performance.now(); });
  T0 = Date.now();
  await p.getByRole('button', { name: 'חשב זכויות' }).last().click();
  await p.waitForFunction(() => document.body.innerText.includes('ריכוז') || document.body.innerText.includes('סה"כ'), null, { timeout: 180000, polling: 100 });
  console.log('RESULTS VISIBLE', t());
  await p.waitForTimeout(15000);
  const lt = await p.evaluate(() => window.__lt);
  console.log('LONGTASKS [start_ms,duration_ms]', JSON.stringify(lt), 'total busy ms', lt.reduce((a, x) => a + x[1], 0));
  await p.getByText('מנהל התיקים').first().click(); await p.waitForTimeout(2500);
  T0 = Date.now(); console.log('--- reopen');
  await p.getByText('PERF').first().click();
  await p.waitForTimeout(8000);
  console.log('reopen done (a REQ /calculate line above after "--- reopen" means it recalculated)');
  await b.close();
})().catch(e => { console.error(e); process.exit(1); });
