// 지도에 오른 집의 좌표를 모두 뽑음 → node tools/walk_pos.js <나올 파일>   [[열쇠(위도,경도 다섯 자리), 위도, 경도, 이름, 세대수(모르면 0)], …]
// 왜: 집 좌표가 자료 파일 여러 개와 index.html 에 흩어져 있어, 화면이 실제로 쓰는 좌표(posOf)를 그대로 가져와야 어긋나지 않음 → tools/walk.py 가 걷는 길을 잼
const http = require('http'), fs = require('fs'), path = require('path'), pw = require('playwright'), ROOT = path.join(__dirname, '..'), OUT = process.argv[2] || 'pos.json';
const MT = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.json': 'application/json', '.svg': 'image/svg+xml' };
(async () => {
  const srv = http.createServer((q, r) => { let u = decodeURIComponent(q.url.split('?')[0]); if (u.endsWith('/')) u += 'index.html'; const f = path.join(ROOT, u); if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'content-type': MT[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(r); }).listen(0);
  await new Promise(ok => srv.on('listening', ok)); const base = 'http://127.0.0.1:' + srv.address().port, mock = fs.readFileSync(path.join(__dirname, 'map_mock.js'), 'utf8'), b = await pw.chromium.launch();
  const c = await b.newContext({ timezoneId: 'Asia/Seoul', locale: 'ko-KR', serviceWorkers: 'block' });
  await c.route('**/*', r => { const u = r.request().url(); return u.startsWith(base) ? r.continue() : /oapi\.map\.naver\.com/.test(u) ? r.fulfill({ status: 200, contentType: 'application/javascript', body: mock }) : r.abort(); });
  const p = await c.newPage(); await p.goto(base + '/index.html#map', { waitUntil: 'load' }); await p.waitForFunction(() => typeof nmMarkers !== 'undefined' && nmMarkers.length > 150, null, { timeout: 60000 });
  for (let i = 0, k = 0, n = 0; i < 40 && k < 6; i++) { await p.waitForTimeout(1000); const m = await p.evaluate(() => nmMarkers.length); k = m === n ? k + 1 : 0; n = m; }
  const L = await p.evaluate(() => nmMarkers.map(m => [posOf(m.__p), m.__p.name, +hhOf(m.__p) || 0]).filter(x => x[0])), seen = {}, out = [];
  L.forEach(([q, nm, hh]) => { const k = q[0].toFixed(5) + ',' + q[1].toFixed(5); if (seen[k]) seen[k][4] = Math.max(seen[k][4], hh); else out.push(seen[k] = [k, q[0], q[1], nm, hh]); }); await b.close(); srv.close();
  if (out.length < 150) { console.error('집이 너무 적음', out.length); process.exit(1); }
  fs.writeFileSync(OUT, JSON.stringify(out)); console.log('집', L.length, '· 다른 좌표', out.length);
})().catch(e => { console.error(e); process.exit(1); });
