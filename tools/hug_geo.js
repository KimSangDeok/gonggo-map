// HUG 든든전세 집 주소 → 좌표(data/hug_geo.json) — 지도 자체의 네이버 주소 검색(Geocoder)을 그대로 씀. 키가 이 사이트 주소에만 열려 있어서 실제 사이트를 열고 그 안에서 물어봄.
// 왜: 한 회차에 서울 400채가 넘어, 폰에서 지도를 열 때마다 주소를 하나씩 물으면 느리고 역까지 거리도 늦게 나옴(2026-12-30 13차). 못 찾은 주소는 지도가 예전처럼 그 자리에서 물음.
const fs = require('fs'), path = require('path'), pw = require('playwright');
const D = f => path.join(__dirname, '..', 'data', f), read = f => { try { return JSON.parse(fs.readFileSync(D(f), 'utf8')); } catch (e) { return null; } };
const etc = read('etc.json') || {}, geo = (read('hug_geo.json') || {}).items || {}, all = [...new Set((etc.hug_houses || []).filter(h => h.base && h.m2 >= 26.44 && h.dep > 0 && h.dep <= 3e8).map(h => h.base))];
// LH 공고 첨부 목록의 집(2026-12-30 집주인임대) — 공고 페이지에 좌표가 없는 8평↑ 집만. 열쇠 = 주소의 '(' 앞
((read('lh.json') || {}).items || []).forEach(it => (it.houses || []).forEach(h => { const a = String(h.addr || '').replace(/\s*\(.*$/, '').trim(); if (a && !h.lat && h.m2 >= 26.44 && !all.includes(a)) all.push(a); }));
const need = all.filter(a => !geo[a]);
if (!need.length) { console.log('새 주소 없음 · 있는 좌표', Object.keys(geo).length); process.exit(0); }
(async () => {
  const b = await pw.chromium.launch(), p = await b.newPage(); await p.goto('https://kimsangdeok.github.io/gonggo-map/', { waitUntil: 'domcontentloaded', timeout: 90000 });
  await p.waitForFunction(() => window.naver && naver.maps && naver.maps.Service && naver.maps.Service.geocode, null, { timeout: 90000 });
  let ok = 0; const miss = [];
  for (let i = 0; i < need.length; i += 4) {
    const L = need.slice(i, i + 4), r = await p.evaluate(async L => Promise.all(L.map(a => new Promise(done => {
      const t = setTimeout(() => done(null), 12000);
      naver.maps.Service.geocode({ query: a }, (s, x) => { clearTimeout(t); const q = s === naver.maps.Service.Status.OK && x.v2 && x.v2.addresses && x.v2.addresses[0]; done(q ? [+(+q.y).toFixed(6), +(+q.x).toFixed(6)] : null); });
    }))), L);
    L.forEach((a, k) => { if (r[k] && r[k][0] > 37.3 && r[k][0] < 37.75 && r[k][1] > 126.7 && r[k][1] < 127.25) { geo[a] = r[k]; ok++; } else miss.push(a); });
    await p.waitForTimeout(250);
  }
  await b.close(); const keep = {}; all.forEach(a => { if (geo[a]) keep[a] = geo[a]; }); Object.keys(geo).forEach(a => { if (!keep[a] && Object.keys(keep).length < 1500) keep[a] = geo[a]; });
  fs.writeFileSync(D('hug_geo.json'), JSON.stringify({ about: 'HUG 든든전세 집 주소 → [위도, 경도] (네이버 지도 주소 검색) — tools/hug_geo.js', items: keep }, null, 0).replace(/\],"/g, '],\n"'));
  console.log('물어본 주소', need.length, '찾음', ok, '못 찾음', miss.length, miss.slice(0, 8).join(' / '));
})().catch(e => { console.error('좌표 못 구함', e.message); process.exit(0); });
