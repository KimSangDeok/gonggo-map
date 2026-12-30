// 공고 탭 '집별 · 안 맞는 조건 1개까지'에 나오는 집(사용자 필터 그대로) 가운데 쉬운 평면도를 그려야 할 집 — 원본이 흑백 도면(HUG 배치도·SH 매입임대 원본 도면)뿐이거나 평면도가 아예 없는 집
// 왜: 2026-12-30 마곡사이언스파크뷰(평형 하나만 안 맞음)에 원본 도면만 떠 있어 "아직 검사중인건가?" — 전엔 필터에 다 맞는 집만 그렸는데, 이제 하나만 안 맞는 집도 기본으로 보임
// 쓰는 법: node tools/plan_todo.js  (PREFS=파일 이면 그 필터로) · 나온 집은 도면을 보고 data/plan_easy.json 에 그린 뒤 python3 tools/plan_easy.py, index.html 의 PLAN_EASY(HUG) 도 같이
const http = require('http'), fs = require('fs'), path = require('path'), { execFileSync } = require('child_process'), pw = require('playwright');
const ROOT = path.join(__dirname, '..'), git = (...a) => execFileSync('git', ['-C', ROOT, ...a], { encoding: 'utf8', maxBuffer: 1 << 26 });
const MT = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.json': 'application/json', '.svg': 'image/svg+xml' };
// 찾아봐도 평면도가 없는 곳: 이름 → 본 날(30일 뒤 다시 나옴)
const NONE = { '수명산롯데캐슬': '2026-12-28' };
(async () => {
  let prefs; if (process.env.PREFS) prefs = fs.readFileSync(process.env.PREFS, 'utf8'); else { git('fetch', '-q', 'origin', '+prefs:refs/tmp/prefs'); prefs = git('show', 'refs/tmp/prefs:prefs.json'); }
  const srv = http.createServer((q, r) => { let u = decodeURIComponent(q.url.split('?')[0]); if (u.endsWith('/')) u += 'index.html'; const f = path.join(ROOT, u); if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'content-type': MT[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(r); }).listen(0);
  await new Promise(ok => srv.on('listening', ok)); const base = 'http://127.0.0.1:' + srv.address().port, mock = fs.readFileSync(path.join(__dirname, 'map_mock.js'), 'utf8'), b = await pw.chromium.launch();
  const c = await b.newContext({ timezoneId: 'Asia/Seoul', locale: 'ko-KR', serviceWorkers: 'block', viewport: { width: 1536, height: 900 } }); await c.addInitScript(p => { try { localStorage.setItem('kkk-pref-v1', p); } catch (e) {} }, prefs);
  await c.route('**/*', r => { const u = r.request().url(); return u.startsWith(base) ? r.continue() : /oapi\.map\.naver\.com/.test(u) ? r.fulfill({ status: 200, contentType: 'application/javascript', body: mock }) : r.abort(); });
  const p = await c.newPage(); await p.goto(base + '/index.html#map', { waitUntil: 'load' }); await p.waitForFunction(() => typeof nmMarkers !== 'undefined' && nmMarkers.length > 150, null, { timeout: 60000 });
  for (let i = 0, k = 0, n = 0; i < 40 && k < 5; i++) { await p.waitForTimeout(1000); const m = await p.evaluate(() => nmMarkers.length); k = m === n ? k + 1 : 0; n = m; }
  const L = await p.evaluate(async () => { vwSet('by', 'h'); vwSet('org', 'all'); vwSet('lim', 1); vwN(9999); renderNoticePanel(); const out = [], ks = [...document.querySelectorAll('#nm-notices .vw-l .cx-i')].map(e => [__nwPicks[+e.dataset.pk], e.dataset.id]).filter(x => x[0]);
    for (const [mk, id] of ks) { nmFocusMarker(mk); await new Promise(r => setTimeout(r, 200)); const A = [...document.querySelectorAll('#nm-detail .iw-strip a')].map(a => ((a.title || '') + ' ' + a.textContent + ' ' + (a.getAttribute('href') || '')).replace(/\s+/g, ' ')), easy = A.some(a => /쉬운 평면도|plan_easy\//.test(a)), raw = A.filter(a => /hug_plans\/|원본 도면/.test(a)).length, pl = A.filter(a => /평면/.test(a)).length;
      out.push({ nm: mk.__p.name, nt: (__vwT[id] || {}).s || '', why: (mk.__mw || []).map(cxShort).join(' · '), easy, raw, pl }); } return out; });
  await b.close(); srv.close(); const old = n => NONE[n] && Date.now() - Date.parse(NONE[n]) < 30 * 864e5, T = L.filter(x => !x.easy && (x.raw || !x.pl) && !old(x.nm));
  console.log(`공고 탭 1개까지에 나오는 집 ${L.length}곳 — 쉬운 평면도를 그릴 집 ${T.length}곳`); T.forEach(x => console.log(`  ${x.nm} | ${x.nt} | ${x.raw ? '원본 도면만 있음' : '평면도 없음'}${x.why ? ' | 안 맞음: ' + x.why : ' | 다 맞음'}`));
})().catch(e => { console.error(e); process.exit(1); });
