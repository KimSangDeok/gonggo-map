// ★ 즐겨찾기한 단지에 오늘·내일 걸린 일 — 매일 요약 맨 위에 쓸 것(새 공고·접수 시작·마감·발표). 2026-12-28 즐겨찾기를 만들면서 같이 만듦
// 왜: 저장해 두기만 하면 다시 열어 봐야 앎 — 호갱노노도 관심 단지에 청약 일정·경쟁률을 붙이고, 관심 매물이 바뀌면 바로 알림(App Store 설명)
// 자료: prefs 가지 prefs.json 의 'fav'(기기 동기화로 폰·PC 가 올린 것) + 이 저장소 index.html(지도와 같은 셈)
// 쓰는 법: node tools/favs.js [--all]   (--all = 일정이 없는 단지까지 전부)
const http = require('http'), fs = require('fs'), path = require('path'), { execFileSync } = require('child_process'), pw = require('playwright');
const ROOT = path.join(__dirname, '..'), ALL = process.argv.includes('--all'), git = (...a) => execFileSync('git', ['-C', ROOT, ...a], { encoding: 'utf8', maxBuffer: 1 << 26 });
const MT = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.json': 'application/json', '.svg': 'image/svg+xml' };
(async () => {
  git('fetch', '-q', 'origin', '+prefs:refs/tmp/prefs'); const prefs = process.env.PREFS ? fs.readFileSync(process.env.PREFS, 'utf8') : git('show', 'refs/tmp/prefs:prefs.json');
  const fav = Object.entries(((JSON.parse(prefs).k || {}).fav || {}).m || {}).filter(([, x]) => x.v); if (!fav.length) { console.log('★ 즐겨찾기 0곳'); return; }
  const srv = http.createServer((q, r) => { let u = decodeURIComponent(q.url.split('?')[0]); if (u.endsWith('/')) u += 'index.html'; const f = path.join(ROOT, u); if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'content-type': MT[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(r); }).listen(0);
  await new Promise(ok => srv.on('listening', ok)); const base = 'http://127.0.0.1:' + srv.address().port, mock = fs.readFileSync(path.join(__dirname, 'map_mock.js'), 'utf8'), b = await pw.chromium.launch();
  const c = await b.newContext({ timezoneId: 'Asia/Seoul', locale: 'ko-KR', serviceWorkers: 'block' }); await c.addInitScript(p => { try { localStorage.setItem('kkk-pref-v1', p); } catch (e) {} }, prefs);
  await c.route('**/*', r => { const u = r.request().url(); return u.startsWith(base) ? r.continue() : /oapi\.map\.naver\.com/.test(u) ? r.fulfill({ status: 200, contentType: 'application/javascript', body: mock }) : r.abort(); });
  const p = await c.newPage(); await p.goto(base + '/index.html#map', { waitUntil: 'load' }); await p.waitForFunction(() => typeof nmMarkers !== 'undefined' && nmMarkers.length > 150, null, { timeout: 60000 });
  for (let i = 0, k = 0, n = 0; i < 40 && k < 5; i++) { await p.waitForTimeout(1000); const m = await p.evaluate(() => nmMarkers.length); k = m === n ? k + 1 : 0; n = m; }
  const out = await p.evaluate(() => {
    const day = d => new Date(+d + 9 * 36e5).toISOString().slice(0, 10), t0 = kstDay(), t1 = day(Date.now() + 864e5), y1 = day(Date.now() - 864e5), when = d => d === t0 ? '오늘' : d === t1 ? '내일' : '';
    return Object.keys(FAV).map(k => { const v = FAV[k], ms = nmMarkers.filter(m => favKey(m.__p) === k), ids = [...new Set(ms.flatMap(m => m.__p.nids || [m.__p.nid]).filter(Boolean))].filter(id => NREG[id]), ev = [], st = [];
      ids.forEach(id => { const m = ms.find(x => (x.__p.nids || [x.__p.nid]).includes(id)), r = m.__p.jeon ? jnR(m.__p) : NREG[id], nm = ngName(id), s = nrState(r), fit = ntFit(id, m.__p), o = schOf(id, m.__p) || {};
        const e1 = []; if (String(NREG[id].posted || '').slice(0, 10) >= y1 && s !== 'ended') e1.push('새 공고');
        const a0 = r.a0 && when(day(r.a0)), a1 = r.a1 && when(day(r.a1)); if (a0) e1.push(a0 + ' 접수 시작'); if (a1) e1.push(a1 + ' 접수 마감');
        (o.raw || o.steps || []).forEach(x => { if (x[0] === '접수') return; const f = String(x[1] || '').slice(0, 10), e = String(x[2] || '').slice(0, 10); if (when(f)) e1.push(when(f) + ' ' + x[0]); else if (when(e)) e1.push(when(e) + '까지 ' + x[0]); });
        if (e1.length) ev.push(e1.join(', ') + ' — ' + nm + ' · ' + nrApplyTxt(r) + (fit ? '' : ' · 내 조건 밖: ' + ntWhy(id, m.__p)));   // 공고 하나에 한 줄
        if (s !== 'ended') st.push(nrStateTxt(r) + ' ' + nrApplyTxt(r).replace(/^접수 /, '') + ' · ' + nm); else { const nx = schNext(id, m.__p); if (nx) st.push('다음 ' + nx + ' · ' + nm); } });
      return { n: v.n, k: v.k, g: v.g, gone: !ms.length, ev, st }; }); });
  await b.close(); srv.close(); const E = out.filter(x => x.ev.length);
  console.log('★ 즐겨찾기 ' + out.length + '곳 · 오늘·내일 걸린 곳 ' + E.length + '곳'); E.forEach(x => console.log('★ ' + x.n + ' (' + [x.k, x.g].filter(Boolean).join(' · ') + ')\n   ' + x.ev.join('\n   ')));
  const G = out.filter(x => x.gone); if (G.length) console.log('자료에서 빠진 즐겨찾기: ' + G.map(x => x.n).join(' · ')); if (ALL) out.filter(x => !x.ev.length && !x.gone).forEach(x => console.log('- ' + x.n + ': ' + (x.st.join(' / ') || '지금 공고 없음')));
})().catch(e => { console.error(e); process.exit(1); });
