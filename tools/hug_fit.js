// HUG 든든전세 모집 중: 사용자 필터에 맞는 집과, 필터 하나만 모자란 집 — 역 거리·방 수·신청자 수(많을수록 당첨이 어려움: 집마다 2명 추첨)
// 왜: 2026-12-30 '투룸 어렵나' — 1세대 1채만 넣을 수 있고 마감 전까지 다른 집으로 바꿀 수 있어, 마감 직전에 신청자 수를 견줘 고르는 게 이득
// 쓰는 법: node tools/hug_fit.js [--min 8] [--all]   (--min 평, --all = 필터 두 개 이상 모자란 집까지) · 신청자 수는 data/etc.json(update-hug 가 3시간마다) 그대로
const http = require('http'), fs = require('fs'), path = require('path'), { execFileSync } = require('child_process'), pw = require('playwright');
const ROOT = path.join(__dirname, '..'), ALL = process.argv.includes('--all'), git = (...a) => execFileSync('git', ['-C', ROOT, ...a], { encoding: 'utf8', maxBuffer: 1 << 26 });
const MT = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.json': 'application/json', '.svg': 'image/svg+xml' }, MIN = +(process.argv[process.argv.indexOf('--min') + 1] || 0) || 8;   // 10평으로 두면 '평형만 안 맞는' 집(마곡사이언스파크뷰 9.2평)이 빠짐(2026-12-30)
(async () => {
  git('fetch', '-q', 'origin', '+prefs:refs/tmp/prefs'); const prefs = process.env.PREFS ? fs.readFileSync(process.env.PREFS, 'utf8') : git('show', 'refs/tmp/prefs:prefs.json');
  const etc = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'etc.json'), 'utf8')), rm = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'hug_rooms.json'), 'utf8')).items;
  if (!(etc.hug_houses || []).length) { console.log('HUG 든든전세: 지금 모집 없음'); return; }
  const srv = http.createServer((q, r) => { let u = decodeURIComponent(q.url.split('?')[0]); if (u.endsWith('/')) u += 'index.html'; const f = path.join(ROOT, u); if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'content-type': MT[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(r); }).listen(0);
  await new Promise(ok => srv.on('listening', ok)); const base = 'http://127.0.0.1:' + srv.address().port, mock = fs.readFileSync(path.join(__dirname, 'map_mock.js'), 'utf8'), b = await pw.chromium.launch();
  const c = await b.newContext({ timezoneId: 'Asia/Seoul', locale: 'ko-KR', serviceWorkers: 'block' }); await c.addInitScript(p => { try { localStorage.setItem('kkk-pref-v1', p); } catch (e) {} }, prefs);
  await c.route('**/*', r => { const u = r.request().url(); return u.startsWith(base) ? r.continue() : /oapi\.map\.naver\.com/.test(u) ? r.fulfill({ status: 200, contentType: 'application/javascript', body: mock }) : r.abort(); });
  const p = await c.newPage(); await p.goto(base + '/index.html#map', { waitUntil: 'load' }); await p.waitForFunction(() => typeof nmMarkers !== 'undefined' && nmMarkers.length > 150, null, { timeout: 60000 });
  for (let i = 0, k = 0, n = 0; i < 40 && k < 5; i++) { await p.waitForTimeout(1000); const m = await p.evaluate(() => nmMarkers.length); k = m === n ? k + 1 : 0; n = m; }
  const L = await p.evaluate(min => nmMarkers.map(m => m.__p).filter(q => /^HUG/.test(q.kind || '') && !isEx(q)).flatMap(q => q.jus.filter(u => u.m2 >= min).map(u => { const s = stnOf(q).L[0]; return { nm: q.name, gu: guOf(q), ty: u.ty, m2: u.m2, dep: u.dep / 1e4, no: String(u.url || '').replace(/.*no=/, ''), st: s ? s.n : '', d: s ? Math.round(s.d) : 9e4, hh: hhShort(q), yr: yrShort(q), bt: btLabel(q), why: mapWhyOf(q) }; })), MIN * 3.3058);
  await b.close(); srv.close(); const N = {}; etc.hug_houses.forEach(h => { N[String(h.url || '').replace(/.*no=/, '')] = h.n || 0; });
  const line = x => { const loan = Math.min(15000, Math.floor(x.dep * .8)); return `신청 ${N[x.no]}명 | ${x.nm} ${x.ty} | ${x.gu} ${x.st}역 ${x.d}m | ${x.m2}㎡(${(x.m2 / 3.3058).toFixed(1)}평) 방 ${rm[x.no] ? rm[x.no][0] + '개 ' + rm[x.no][1] : '모름'} | 전세 ${x.dep.toLocaleString()}만 = 내 돈 ${(x.dep - loan).toLocaleString()}만 + 이자 월 ${(loan * .025 / 12).toFixed(1)}만 | ${x.hh} · ${x.yr} · ${x.bt}${x.why.length ? ' | 모자람: ' + x.why.join(' · ') : ''}`; };
  const G = [L.filter(x => !x.why.length), L.filter(x => x.why.length === 1), L.filter(x => x.why.length > 1)]; G.forEach(g => g.sort((a, b) => (N[a.no] || 0) - (N[b.no] || 0) || a.dep - b.dep));
  console.log(`HUG 든든전세 ${etc.hug_at} 기준 · 서울 ${etc.hug_houses.length}호 가운데 ${MIN}평↑(지도에 올린 3억 이하) ${L.length}호 — 신청자 합 ${etc.hug_houses.reduce((a, h) => a + (h.n || 0), 0)}명`);
  console.log('\n★ 필터에 다 맞음 ' + G[0].length + '호'); G[0].forEach(x => console.log(line(x))); console.log('\n△ 하나만 모자람 ' + G[1].length + '호(신청자 적은 순)'); G[1].forEach(x => console.log(line(x)));
  if (ALL) { console.log('\n· 둘 이상 모자람 ' + G[2].length + '호'); G[2].forEach(x => console.log(line(x))); }
})().catch(e => { console.error(e); process.exit(1); });
