// 글자가 잘리거나 옆 칸과 겹치는 곳 찾기 — 단지 카드 전부 + 목록·공고·자격·내 조건 화면. 결과: data/layout.json {day, build, items:[{k:'layout', what, why}]} → tools/check_gap.py 가 data/gaps.json 에 합침
// 왜: 2026-12-28 사용자 "잘리잖아" — 크롬으로만 보고 올려서, 아이폰(사파리)에서만 형별 물량 표의 보증금·월세가 43px 로 눌려 잘린 것을 59곳에서 놓침. 폰은 사파리라서 WebKit 으로 봐야 함
// 카드마다 집 고를 때 볼 것이 빠졌는지도 봄 — 2026-12-28 사용자 "내가 물어봐야지만 뭘 수정하는거야? 알아서 체크 도저히 불가능해?"(그 전엔 글자가 잘리는지·오류가 나는지만 봤고, 빠진 정보는 사용자가 찾아냄)
//   건물: '단지 정보' 맨 앞 여덟 줄(준공·세대·건물 종류·방 구조·주차·지하철·관리비·후기) · 목록·맨 위 한 줄에 몇 년식·역 · 역까지 거리
//   지금 넣을 수 있는 곳(접수 전·접수 중): 맨 위 표에 접수 날짜·일정(발표·계약·입주)·신청하는 곳 · 평면도·사진 · 맨 위 한 줄에 '모름'이 없음(찾아봐도 없는 것은 아래 NONE 에 날짜와 함께 적음 — 30일 뒤 다시 물음)
// 즐겨찾기가 살아 있는지도 눌러 봄(favTry)
// 쓰는 법: node tools/check_layout.js  (ENGINE=webkit|chromium, 기본 webkit · QUICK=1 이면 단지 카드는 빼고 화면·즐겨찾기·제외·공고 묶음만, 결과 저장 안 함)
const http = require('http'), fs = require('fs'), path = require('path');
const ROOT = path.join(__dirname, '..'), ENGINE = process.env.ENGINE || 'webkit', pw = require('playwright');
const MT = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.json': 'application/json', '.svg': 'image/svg+xml', '.jpg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp' };
const PREF = JSON.stringify({ v: 1, k: { pysel: { v: [8, 9, 10], t: 1 }, live: { v: false, t: 1 } } });   // 형이 많이 보이게 8평 이상 전부

// 브라우저 안에서 도는 함수: 보이는 글자마다 (1) 담는 상자 밖으로 잘림 (2) 옆 칸과 겹침 (3) 칸이 좁아 몇 글자씩 꺾임
function scan(sel) {
  const root = document.querySelector(sel); if (!root) return [['화면이 없음', sel, '', '']];
  const out = [], seen = {}, R = root.getBoundingClientRect(), vw = document.documentElement.clientWidth, w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT); let n;
  while ((n = w.nextNode())) {
    const s = n.nodeValue.replace(/\s+/g, ' ').trim(), e = n.parentElement; if (!s || !e || !e.getClientRects().length) continue;
    const cs = getComputedStyle(e); if (cs.visibility === 'hidden' || cs.opacity === '0') continue;
    const r = document.createRange(); r.selectNodeContents(n); const rs = [...r.getClientRects()].filter(x => x.width > 0.5 && x.height > 0.5); if (!rs.length) continue;
    const right = Math.max(...rs.map(x => x.right)), left = Math.min(...rs.map(x => x.left));
    let a = e, why = '', scr = false, cell = null;
    while (a && a !== document.documentElement) {
      const c = getComputedStyle(a), b = a.getBoundingClientRect(), hid = /hidden|clip/.test(c.overflowX);
      if (!cell && (a.tagName === 'TD' || a.tagName === 'TH')) cell = a;
      if ((/auto|scroll/.test(c.overflowX) && a.scrollWidth > a.clientWidth + 1) || (hid && c.textOverflow === 'ellipsis')) { scr = true; break; }   // 옆으로 미는 줄·일부러 … 로 줄인 글
      if (hid && b.width > 0 && (right > b.right + 1.5 || left < b.left - 1.5)) { why = '오른쪽 ' + Math.round(right - b.right) + 'px 잘림'; break; }
      if (c.position === 'fixed' || a === root) break; a = a.parentElement;
    }
    if (!why && !scr && right > Math.min(R.right, vw) + 1.5) why = '화면 밖으로 ' + Math.round(right - Math.min(R.right, vw)) + 'px';
    if (!why && cell) { const cb = cell.getBoundingClientRect(), L = new Set(rs.map(x => Math.round(x.top))).size;
      if (right > cb.right + 1.5 && cell.nextElementSibling) why = '옆 칸과 ' + Math.round(right - cb.right) + 'px 겹침';
      else if (L >= 3 && s.length / L < 4.2 && s.length < 40) why = '칸이 좁아(' + Math.round(cb.width) + 'px) ' + L + '줄로 꺾임'; }
    if (!why) continue;
    const sec = e.closest('.iw-sec'), h = sec && sec.querySelector('.iw-sh'), t = e.closest('table'), sc = h ? h.childNodes[0].textContent.trim() : '', k = why.replace(/\d+/g, '#') + sc + (t ? t.className : '');
    if (!seen[k]) { seen[k] = 1; out.push([why, sc || '맨 위', t ? t.className : String(e.className || e.tagName).slice(0, 30), s.slice(0, 40)]); }
  }
  return out;
}
// 찾아봤는데 아직 없는 값: '단지 이름|값' → 본 날. 30일이 지나면 다시 찾아보라고 나옴
const NONE = {
  '정목빌|주차': '2026-12-28', '도곡로62길 11-8|주차': '2026-12-28',   // 정목빌 = 대장을 지번으로 못 찾음 · 도곡로62길 = 대장 주차 칸이 0 — 세 곳 다 공고문 표엔 '자주식'만 있고 대수 없음
  '수명산롯데캐슬|평면도': '2026-12-28',   // SH 주택정보에 평면도·사진 칸이 비어 있고 52차 공고문에도 없음(웹 검색 0)
  '터틀하우스|평면도': '2026-12-30', '더 원 남산|평면도': '2026-12-30', '은평구 통일로92다길 16-14|평면도': '2026-12-30',   // LH 집주인임대: 공고 첨부가 사진·위치도뿐(평면도는 홍은동 집만), 터틀하우스는 첨부 자체가 없음
  '마곡그린필|몇 년식인지 모름 — 자료를 찾아 BUILT_FIX 에 적을 것': '2026-12-30', '마곡그린필|몇 년식인지': '2026-12-30', '마곡그린필|세대수': '2026-12-30', '마곡그린필|주차': '2026-12-30',   // HUG 집(방화동 323-3 외 1필지): 323-3·323-5 둘 다 대장 목록이 비어 있음
  '상도 청석채|종류': '2026-12-28', '상도 청석채|주차': '2026-12-28',   // 새 건물이라 건축물대장에 아직 없음(bld_reg 가 자동으로 다시 찾음) · 공고문·검색에도 없음
  '미림에이클래스|주차': '2026-12-30',   // 독산동 336-8: 건축물대장 총괄·동별 모두 주차 대수가 비어 있음(층별 용도엔 주차관리실) · 검색에도 대수는 없음
};
// 카드에 꼭 있어야 하는 것이 빠졌나
function rowsMiss(i) {
  const m = nmMarkers[i], p = m.__p, d = document.querySelector('#nm-detail'), it = [...document.querySelectorAll('#nm-list .it')].find(x => x.__mk === m); if (p.planOnly) return [];
  const T = e => ((e || {}).textContent || '').replace(/\s+/g, ' ').trim(), s = [...d.querySelectorAll('.iw-sec')].find(x => /^단지 정보/.test(T(x.querySelector('.iw-sh')))), want = '준공·세대·건물 종류·방 구조·주차·지하철·관리비·후기', got = s ? [...s.querySelectorAll('th')].slice(0, 8).map(T).join('·') : '칸 없음', yr = e => /\d{4}년식|입주 예정/.test(T(e)), r = [], bar = d.querySelector('.det-bld'), tag = it && it.querySelector('.yr-tag');
  if (got !== want) r.push("'단지 정보' 앞 여덟 줄이 " + got);
  if (!builtInfo(p)) r.push('몇 년식인지 모름 — 자료를 찾아 BUILT_FIX 에 적을 것'); else { if (!yr(bar)) r.push('상세 맨 위 한 줄에 몇 년식 없음'); if (it && !yr(tag)) r.push('목록 줄에 몇 년식 없음'); if (s && !yr(s.querySelector('td'))) r.push("'단지 정보' 준공 줄에 몇 년식 없음"); }
  const w0 = stnOf(p).w0; if (p.ya && w0 && w0.ln > w0.d + 400) r.push('지도 위치가 서울시 글과 안 맞음(' + w0.n + '역까지 글 ' + w0.d + 'm · 지도 ' + Math.round(w0.ln) + 'm) — 주소로 좌표를 확인해 data/ya_fix.json ll 에');
  if (!stnOf(p).L.length) r.push('역까지 거리 모름'); else { if (!/역[^·]* \d/.test(T(bar))) r.push('상세 맨 위 한 줄에 역 없음'); if (it && !/역[^·]* \d/.test(T(it))) r.push('목록 줄에 역 없음'); }
  const bi = burdInfo(p), h2 = T(d.querySelector('.det-hero .dh-2')); if (bi && d.querySelector('.det-hero') && !/^내 돈.*월부담/.test(h2)) r.push("상세 맨 위 금액 칸에 '내 돈'과 '월부담'이 나란히 없음"); if (bi && it && it.dataset.pr && !/내 돈 /.test(T(it.querySelector('.num')))) r.push("목록 줄 금액에 '내 돈'이 없음");   // 2027-01-02 '내돈 7천이나 필요한데 월부담이 뭔 의미냐'
  if (!Object.keys(WALK).length) r.push('걷는 길 자료(data/walk.json)가 비어 있음 — update-walk 를 볼 것'); else if (stnOf(p).L[0] && !stnOf(p).L[0].k && /걸어/.test(T(bar))) r.push('걷는 길을 안 잰 곳인데 걸어서 몇 분이라고 적음');
  const r3 = d.querySelector('.iw-strip.r3'); if (r3 && !/실제 모습 아님/.test(T(r3.closest('.iw-sec')))) r.push("상상도 칸에 '실제 모습 아님'이 없음");   // 상상도는 사진으로 안 셈(아래 A)
  const im = [...d.querySelectorAll('.iw-strip:not(.r3) a')], inn = im.filter(x => !x.classList.contains('pl') && !/평면|도면|배치|층 전체|입체|위치|조감|투시|전경|겉모습|외관|건물|단지/.test(x.title || T(x))).length;   // inn = 실제 실내 사진
  if (!r3 && !inn && im.some(x => /plan_easy\//.test(x.getAttribute('href')))) r.push('쉬운 평면도는 있는데 실내 사진도 상상도도 없음 — data/plan_easy.json 그 집에 r3(가구·설비)를 적고 깃허브 room3d → tools/room3d_sheet.py');   // 2026-12-31 디딤하우스 방배
  if (liveIds(p).length) {
    const top = [...d.querySelectorAll('table.iw-t')].filter(t => !t.closest('.iw-sec')), row = n => { const h = top.flatMap(t => [...t.querySelectorAll('th')]).find(x => T(x) === n); return h ? T(h.nextElementSibling) : ''; }, a = row('일정'), b = row('신청');
    if (!/접수\D*\d/.test(row('공고'))) r.push('접수 전·중인 곳인데 공고 줄에 접수 날짜 없음');
    if (!a || /공고문에서 확인$/.test(a)) r.push('접수 전·중인 곳인데 발표·계약·입주 날짜가 없음 — 공고문을 읽고 data/sched_fix.json 에 적을 것');
    if (!b || /공고문에서 확인$/.test(b)) r.push('접수 전·중인 곳인데 신청하는 곳이 없음 — 공고문을 읽고 data/sched_fix.json 에 적을 것');
    if (p.cat !== 'na' && nrLive(p)) T(bar).split(' · ').filter(x => /모름/.test(x)).forEach(x => r.push('접수 전·중인 곳인데 ' + x + ' — 찾아서 적을 것'));
    if (p.cat !== 'na' && nrLive(p)) { const A = [...d.querySelectorAll('.iw-strip:not(.r3) a')], pl = A.filter(x => x.classList.contains('pl') || /평면|도면/.test(x.title || T(x))).length;
    if (!pl) r.push('접수 전·중인 곳인데 평면도 모름 — SH 매입임대는 update-miphotos → tools/mi_pick.py, 그 밖은 공고 팸플릿·SH 주택정보. CAD 도면뿐이면 data/plan_easy.json 에 쉬운 평면도');
    if (A.length === pl && ![...d.querySelectorAll('.iw-nophoto')].some(x => /사진 없음/.test(T(x)))) r.push('접수 전·중인 곳인데 사진 모름 — 공고 자료에서 찾고, 없으면 카드에 사진 없음이라고 적을 것'); }   // na = 내 평수에 맞는 형이 아예 없는 곳
  }
  return r;
}
// 즐겨찾기(2026-12-28): 별을 누르면 목록·상세·지도 핀·저장이 같이 바뀌는지, 필터에 걸리거나 접수가 끝난 곳·자료에서 빠진 곳도 '★ 즐겨찾기'에 남는지 — 저장해 둔 단지가 말없이 사라지는 고장 막기
function favTry() {
  const r = [], $ = s => document.querySelector(s), vis = () => nmMarkers.filter(m => m.__vis), row = m => [...document.querySelectorAll('#nm-list .it')].find(x => x.__mk === m), L0 = LIVE;
  const a = vis().find(m => nrLive(m.__p) && m.__p.cat !== 'na'), b = vis().find(m => !nrLive(m.__p) && m.__p.cat !== 'na' && favKey(m.__p) !== favKey(a.__p)); if (!a || !b) return ['즐겨찾기를 시험할 단지가 없음'];
  row(a).querySelector('.fv-b').click(); if (!isFav(a.__p)) r.push('목록 줄의 별을 눌러도 안 들어감');
  nmFocusMarker(b); $('#detail-fav').click(); if (!isFav(b.__p) || $('#detail-fav').getAttribute('aria-pressed') !== 'true') r.push('상세의 별을 눌러도 안 들어감'); hideDetail();
  if (Object.keys(PREF.mget('fav')).length !== 2) r.push('별이 저장 안 됨(기기 동기화로도 안 감)');
  if (![a, b].every(m => { const w = $('#nmap .nm-mkw[data-mk="' + m.__p.__mkid + '"]'); return w && w.querySelector('.fv-m'); })) r.push('지도 핀에 별이 없음');
  LIVE = true; __applyFilter(); if (b.__vis) r.push("'접수 끝난 곳 빼기'가 안 먹음"); $('[data-own="fav"]').click();
  if (!favOn() || !a.__vis || !b.__vis || vis().length !== 2) r.push('★ 즐겨찾기에서 접수 끝난 곳이 사라짐(보이는 곳 ' + vis().length + ')');
  favSet('mi:없는구 없는로 1', { n: '없는집', k: '매입임대', g: '없는구', d: '2026-12-28' }); if (!/없는집/.test($('#nm-selnote').textContent)) r.push('자료에서 빠진 즐겨찾기 이름이 안 남음');
  return r;
}
function favDone() { Object.keys(FAV).forEach(k => favSet(k, 0)); LIVE = false; __applyFilter(); return favOn() || favN() ? ['즐겨찾기를 다 빼도 보통 지도로 안 돌아옴'] : []; }
// 지도에서 제외(2026-12-29): 목록·상세에서 누르면 지도에서 빠지고 저장되는지, 필터를 잠깐 꺼도 안 나오는지, 목록 맨 위 '전체 | 즐겨찾기 | 제외' 칸으로 모아 보고 다시 넣을 수 있는지 — 뺀 단지를 되찾을 길이 없어지는 고장 막기
function exTry() {
  const r = [], $ = s => document.querySelector(s), row = m => [...document.querySelectorAll('#nm-list .it')].find(x => x.__mk === m), tap = b => { EX_T = 0; b.click(); }, A = nmMarkers.filter(m => m.__vis && m.__p.cat !== 'na'), a = A[0], b = A.find(m => a && favKey(m.__p) !== favKey(a.__p)); if (!b) return ['제외를 시험할 단지가 없음'];
  tap(row(a).querySelector('.ex-b')); if (a.__vis || $('#nmap .nm-mkw[data-mk="' + a.__p.__mkid + '"]')) r.push("목록 줄의 '제외'를 눌러도 지도에 남음"); if (!PREF.mget('ex')[favKey(a.__p)]) r.push('제외가 저장 안 됨(기기 동기화로도 안 감)');
  mapFoff(true); if (a.__vis) r.push("'잠깐 끄기' 중에 제외한 곳이 다시 나옴"); mapFoff(false);
  nmFocusMarker(b); tap($('#detail-ex')); if (b.__vis || $('#side').classList.contains('show-detail')) r.push("상세의 '제외'를 눌러도 남음");
  const c = $('#lg-sum-txt [data-own="ex"]'); if (!c || c.querySelector('b').textContent !== '2') return r.concat("목록 맨 위 '제외' 칸이 없거나 숫자가 안 맞음 — 뺀 단지를 되찾을 길이 없음"); c.click(); if (!exOn() || !a.__vis || !b.__vis) r.push("'제외한 단지' 보기에 안 나옴");
  exPut('mi:없는구 없는로 1', { n: '없는집', k: '매입임대', g: '없는구', d: '2026-12-29' }); exRefresh(); if (!/없는집/.test($('#nm-selnote').textContent)) r.push('자료에서 빠진 제외 이름이 안 남음');
  return r;
}
function exDone() { const g = document.querySelector('#nm-selnote button[data-k]'), a = document.getElementById('ex-all'); if (!a) return ["'전부 다시 넣기'가 없음"]; if (g) g.click(); document.getElementById('ex-all').click(); const k = Object.keys(PREF.mget('ex')); k.forEach(x => exPut(x, 0)); if (k.length) __applyFilter(); return k.length || exOn() || document.querySelector('[data-own="ex"] b').textContent !== '0' ? ['다 다시 넣어도 보통 지도로 안 돌아옴'] : []; }
// 내 돈(2027-01-02 '내돈 7천이나 필요한데 월부담이 뭔 의미냐'): 내 돈이 정한 것보다 많이 드는 집이 '맞음'으로 안 나오는지, 제한을 풀면 다시 나오는지, 칩·걸린 까닭에 보이는지
function ownTry() {   // 형이 여럿이면 내 돈이 덜 드는 형으로 바꿔 세므로(burdInfo), 제한을 건 뒤의 값으로 견줌
  const r = [], vis = () => nmMarkers.filter(m => m.__vis), b0 = Object.assign({}, BURD), over = m => ownOf(m.__p) > 4e7 + 5000; if (b0.own !== 4000) r.push('내 돈을 고른 적 없을 때 4천만 이하가 아님(' + b0.own + ')');
  __burdSet(0, 0, true, 0); const all = vis(); if (!all.some(over)) return r.concat('내 돈 4천만 넘는 단지가 하나도 없음(시험 못 함)'); if (all.some(m => mapWhyOf(m.__p).some(x => /^내 돈/.test(x)))) r.push('제한이 없는데 내 돈에 걸림');
  __burdSet(0, 0, true, 4000); const now = vis(), out = all.filter(m => !m.__vis); if (now.some(over)) r.push('내 돈 4천만 이하인데 넘는 단지가 나옴: ' + now.find(over).__p.name); if (!out.length) r.push('내 돈 제한이 안 먹음'); const ok = out.find(m => !over(m)); if (ok) r.push('내 돈 4천만 이하인데 빠짐: ' + ok.__p.name);
  if (!/내 돈 ~4천만/.test(document.getElementById('qf-burd').textContent)) r.push('지도 위 칩에 내 돈이 안 보임'); const no = out.find(m => !mapWhyOf(m.__p).some(x => /^내 돈 [\d억,. ]+만?\(4천만 이하\)$/.test(x))); if (no) r.push('걸린 까닭에 내 돈이 없음: ' + no.__p.name + ' — ' + mapWhyOf(no.__p).join(' · '));
  __burdSet(b0.min, b0.max, b0.unk, b0.own); return r;
}
// 공고 카드 안 '단지별 안 맞는 조건'(2026-12-30): 묶음 숫자의 합이 그 공고 단지 수와 같은지, 누르면 단지가 나오는지 — 이어서 단지를 누르면 지도에 뜨고, 돌아오면 펼친 그대로인지(cxGo·cxBack)
function cxTry() {
  const r = [], C = [...document.querySelectorAll('#alerts-list .n2-cx')]; if (!C.length) return ['묶음이 있는 공고가 하나도 없음'];
  C.forEach(c => { const S = __cxS[c.dataset.cx], n = [...c.querySelectorAll('.cx-b b')].reduce((a, b) => a + parseInt(b.textContent, 10), 0), f = c.closest('details'); if (f) f.open = true;
    if (n !== S.tot) r.push(S.s + ' — 묶음 합 ' + n + '곳인데 단지는 ' + S.tot + '곳'); const b = [...c.querySelectorAll('.cx-b')].find(x => +x.dataset.k), k = +b.dataset.k; if (b.getAttribute('aria-expanded') !== 'true') b.click();
    const m = c.querySelectorAll('.cx-i').length; if (m < Math.min(20, S.g[k].length)) r.push(S.s + ' — ' + k + '개 묶음을 눌러도 단지가 ' + m + '곳만 나옴');
    let v0 = null; for (const e of c.querySelector('.cx-l').children) { const v = e.matches('.cx-i') ? (((e.querySelector('small') || {}).textContent || '').match(/월부담\s([\d.,]+)만/) || [])[1] : ''; if (v === '') v0 = null; else if (v) { const x = +v.replace(/,/g, ''); if (v0 != null && x < v0 - 0.06) { r.push(S.s + ' — 단지가 월부담 적은 순이 아님: ' + v0 + '만 다음 ' + x + '만'); break; } v0 = x; } } });   // 2026-12-30~2027-01-01: 늘어세우는 코드가 주석 뒤에 붙어 안 돌았는데 아무도 몰랐음
  return r;
}
const cxGo = () => { const b = document.querySelector('#alerts-list .n2-cx .cx-i'), t = b.querySelector('b').textContent.replace(/^★ | ×\d+$/g, ''); b.click(); return t; };
const cxAt = t => { const d = document.getElementById('nm-detail'); return location.hash === '#map' && d.getClientRects().length && d.textContent.indexOf(t) >= 0 && nmMarkers.some(m => m.__vis && m.__p.name === t) ? [] : ['단지를 눌러도 지도에 안 뜸: ' + t]; };
const cxBack = () => { const n = document.querySelectorAll('#alerts-list .n2-cx .cx-i').length; CXO = {}; sessionStorage.removeItem('kkk-cx'); return n ? [] : ['지도에 다녀오면 펼친 묶음이 접힘']; };
// 공고 탭 보기(2026-12-30 '1.5룸으로 바꿨는데 허그는 공고탭 어디에서도 안나오는데' · '내 맘대로 다양하게 보고싶은데'): 무엇을 고르든 접수 중·곧 접수인 공고가 목록에서 안 빠지는지 · 집별 줄 수가 단추 숫자와 같은지 · 순서대로인지 · 여기서 방을 바꾸면 지도 필터도 바뀌고 메뉴가 안 닫히는지
function vwTry() {
  const r = [], B = '#alerts-list ', $ = q => document.querySelector(B + q), $$ = q => [...document.querySelectorAll(B + q)], ids = () => $$('> .nc.n2').map(c => c.dataset.id).concat($$('> details.vw-th').map(d => d.dataset.ok.slice(3)));
  const must = Object.keys(NREG).filter(id => nrLiveId(id) && nrMarkers(id).length), all = __vwOrgN.all, nm = l => ({ 0: '없음', 1: '1개까지', 2: '2개까지', 99: '전부' })[l], back = () => { vwSet('by', 'n'); vwSet('lim', 1); vwSet('ord', 'end'); vwSet('org', 'all'); };
  // 2027-01-01 사용자 '지금 신청가능은 위에 필터랑 연관없는거 아니야?': 안 맞는 공고가 맞는 공고 사이에 섞이지 않는지 · 단추의 건수 = 카드 수 = 제목 옆 숫자의 합
  const rel = w => { const K = [...$$('> *')], cd = K.filter(e => e.matches('.nc.n2')), th = K.filter(e => e.matches('details.vw-th')), H = K.filter(e => e.matches('.n2-grp')), sum = off => H.filter(e => e.classList.contains('vw-off') === off).reduce((a, e) => a + parseInt(e.querySelector('span').textContent, 10), 0), bn = parseInt($('[data-vw^="lim"][aria-pressed="true"] b').textContent, 10);
    if (th.length && cd.length && K.indexOf(cd[cd.length - 1]) > K.indexOf(th[0])) r.push(w + ' — 안 맞는 공고가 맞는 공고 사이에 섞임'); if (bn !== cd.length || sum(false) !== cd.length || sum(true) !== th.length) r.push(w + ' — 단추 ' + bn + '건 · 제목 ' + sum(false) + '건인데 카드 ' + cd.length + '장(안 맞는 칸 ' + sum(true) + '건 · ' + th.length + '줄)'); };
  vwSet('by', 'n'); vwSet('org', 'all');
  [0, 1, 2, 99].forEach(l => { vwSet('lim', l); rel(nm(l) + ' 보기'); const L = ids(), no = must.filter(id => L.indexOf(id) < 0); if (L.length !== all || new Set(L).size !== all) r.push(nm(l) + " 보기 — 공고 " + all + '건인데 ' + L.length + '줄'); if (no.length) r.push(nm(l) + ' 보기에서 빠진 공고: ' + no.map(id => NREG[id].name).join(', ')); });
  vwSet('lim', 0); ['burd', 'py', 'few'].forEach(o => { vwSet('ord', o); rel('순서 ' + o); if (ids().length !== all) r.push('순서를 바꾸면 공고 수가 달라짐: ' + o); });
  vwSet('by', 'h'); VWN = 9999; const T = e => e.textContent.replace(/\s+/g, ' '), num = (e, re, f) => { const a = [...T(e).matchAll(re)].map(x => +x[1].replace(/,/g, '')); return a.length ? f(...a) : null; };
  [0, 1, 2, 99].forEach(l => { vwSet('lim', l); VWN = 9999; renderNoticePanel(); const L = $$('.vw-l .cx-i'), n = L.reduce((a, e) => a + +((e.querySelector('b').textContent.match(/ ×(\d+)$/) || [0, 1])[1]), 0), k = parseInt($('[data-vw="lim:' + l + '"] b').textContent, 10); if (n !== k) r.push('집별 ' + nm(l) + ' — 단추는 ' + k + '곳인데 줄은 ' + n + '곳'); });
  [['burd', /월부담 ([\d.,]+)만/g, 1, '월부담 적은 순'], ['py', /([\d.]+)㎡/g, -1, '평수 큰 순']].forEach(([o, re, s, t]) => { vwSet('ord', o); VWN = 9999; renderNoticePanel(); const V = $$('.vw-l .cx-i').map(e => num(e.querySelector('small') || e, re, Math.max)).filter(v => v != null), i = V.findIndex((v, i) => i && (v - V[i - 1]) * s < -0.06); if (i > 0) r.push(t + '이 아님: ' + V[i - 1] + ' 다음 ' + V[i]); });
  VWN = 30; back(); renderNoticePanel();
  $('.vw-p[data-p="rm"]').click(); const c = $('[data-vrm="two"]'), was = RM_ON.two; if (!c) return r.concat('방 메뉴가 안 열림'); c.click(); return new Promise(ok => setTimeout(() => { if (RM_ON.two === was) r.push('여기서 방을 바꿔도 지도 필터가 안 바뀜'); const d = $('[data-vrm="two"]'); if (!d) r.push('방을 바꾸면 메뉴가 닫힘'); else d.click(); if (/목록에서 뺀 공고|모든 공고 단지/.test(document.getElementById('alerts-list').textContent)) r.push('없앤 칸 이름이 남아 있음'); setTimeout(() => { document.body.click(); if ($('.vw-m')) r.push('바깥을 눌러도 메뉴가 안 닫힘'); ok(r); }, 900); }, 900));
}
// 상세 맨 위가 머리줄(이름·바로가기) 밑에 깔리거나 벌어지는지(2026-12-29 사용자 지적 '위에 잘리는데' — PC에서 목록을 접은 채 핀을 누르면 21px 가려짐). PC 는 목록을 접은 채로도 몇 곳 새로 열어 봄
const topCut = i => { const d = document.getElementById('nm-detail'), t = d.querySelector('.det-top') || d.querySelector('.detail-bar'), b = d.querySelector('.detail-bar').getBoundingClientRect(), n = document.getElementById('det-nav').getBoundingClientRect(), c = document.getElementById('nm-detail-body').firstElementChild.getBoundingClientRect(), e = Math.max(b.bottom, n.height ? n.bottom : 0);
  return d.scrollTop ? [] : [c.top < e - 1.5 ? '상세 맨 위가 머리줄에 ' + Math.round(e - c.top) + 'px 가려짐' : '', n.height && Math.abs(n.top - b.bottom) > 1.5 ? '상세 이름 줄과 바로가기 줄 사이가 ' + Math.round(n.top - b.bottom) + 'px 벌어짐' : ''].filter(Boolean); };
// 누르는 자리(2027-01-01): 애플 HIG Buttons = 44×44pt 이상(마이크로소프트 Fluent 2 도 iOS·웹 44×44) — 그려진 크기가 아니라 실제로 눌리는 높이·폭을 잼. 옆 단추와 붙어 1~2 깎이는 것은 봐줌(높이 42·폭 36)
// 안 보는 것은 W3C WCAG 2.2 2.5.5 에 적힌 예외만: 글 덩어리 속 링크(Inline) · 같은 화면에 같은 일을 하는 큰 단추가 있는 것(Equivalent: 목록 줄 공고 꼬리표 ↔ '공고별', 구 이름표 ↔ 구 모양, 시트 손잡이 ↔ 시트 끌기). 내 판단으로 예외를 더하지 말 것(2027-01-01 '왜? 근거아니야?')
// 글 사이에 낀 '근거 ▾'·ⓘ 와 목록 맨 위 줄(×·초기화)은 바로 옆 글 링크·'펼치기'와 자리를 나눠 32(폭 28)까지 — HIG Accessibility 의 아이폰 최소 28×28 은 넘음. 나란한 칸은 5개까지(HIG Segmented controls)
function tapTry(root) {
  const r = [], sel = 'button,summary,select,a.iw-btn,a.n2-doc,.n2-go,.srclist a,tr.nw-a td a', no = '.handle,.gu-lb', any = 'a[href],label,input,' + sel, seen = {};
  document.querySelectorAll(root).forEach(v => { v.querySelectorAll(sel).forEach(e => { if (e.closest(no) || !e.getClientRects().length) return; e.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'instant' }); const q = e.getBoundingClientRect(), x = q.left + q.width / 2, y = q.top + q.height / 2, hit = (x, y) => { const t = document.elementFromPoint(x, y), c = t && t.closest(any); return !!c && (c === e || e.contains(c)); }; if (!hit(x, y)) return;
      const go = (dx, dy) => { let i = 0; while (i < 30 && hit(x + dx * (i + 1), y + dy * (i + 1))) i++; return i; }, w = go(-1, 0) + go(1, 0) + 1, h = go(0, -1) + go(0, 1) + 1, k = e.tagName + '.' + e.className + e.id; const mid = e.matches('.k-tg,.bt-i,#lg-sum-txt button'); if (h < (mid || q.height >= 42 ? 32 : 42) || w < (mid ? 28 : 36)) seen[k] = seen[k] || "'" + e.textContent.trim().replace(/\s+/g, ' ').slice(0, 16) + "' " + w + '×' + h; });
    v.querySelectorAll('.cx-r').forEach(g => { if (g.getClientRects().length && g.children.length > 5) seen['seg'] = '나란한 칸이 ' + g.children.length + '개(5개까지)'; }); });
  return Object.values(seen); }
// 글자(2027-01-01): 애플 HIG Typography·Accessibility = 아이폰 11pt 이상, 대비 4.5:1(18pt 이상이나 굵은 글자 3:1) — 그림·배경 사진 위 글자와 꺼진 단추(disabled)는 안 봄
function txtTry(root) {
  const cx = Object.assign(document.createElement('canvas'), { width: 1, height: 1 }).getContext('2d', { willReadFrequently: true }), memo = {}, out = {};
  const rgb = c => { if (memo[c]) return memo[c]; cx.clearRect(0, 0, 1, 1); cx.fillStyle = '#000'; cx.fillStyle = c; cx.fillRect(0, 0, 1, 1); const a = cx.getImageData(0, 0, 1, 1).data; return memo[c] = [a[0], a[1], a[2], a[3] / 255]; }, over = (f, b) => [0, 1, 2].map(i => f[i] * f[3] + b[i] * (1 - f[3])).concat(1);
  const lum = c => { const f = c.slice(0, 3).map(v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); }); return .2126 * f[0] + .7152 * f[1] + .0722 * f[2]; };
  const back = e => { const st = []; for (let x = e; x; x = x.parentElement) { const c = getComputedStyle(x); if (/url\(/.test(c.backgroundImage)) return null; const k = rgb(c.backgroundColor); if (k[3] > 0) st.push(k); if (k[3] === 1) break; } let b = [255, 255, 255, 1]; while (st.length) b = over(st.pop(), b); return b; };
  document.querySelectorAll(root).forEach(R => { const w = document.createTreeWalker(R, NodeFilter.SHOW_TEXT); let t; while (t = w.nextNode()) { const s = t.textContent.trim(), e = t.parentElement; if (!/[가-힣A-Za-z0-9]/.test(s) || e.closest('svg,.iw-strip,option,script,style,:disabled,label:has(> input:disabled)')) continue; const c = getComputedStyle(e), fs = parseFloat(c.fontSize); if (!fs || e.offsetParent === null || c.visibility === 'hidden' || e.getBoundingClientRect().width < 1) continue;
    const bg = back(e); if (!bg) continue; let op = 1; for (let x = e; x; x = x.parentElement) op *= +getComputedStyle(x).opacity; const f = rgb(c.color), a = lum(over([f[0], f[1], f[2], f[3] * op], bg)), q = lum(bg), k = (Math.max(a, q) + .05) / (Math.min(a, q) + .05), need = fs >= 18 || +c.fontWeight >= 700 ? 3 : 4.5;
    if (fs < 10.95 || k < need - .05) { const key = e.tagName + (typeof e.className === 'string' ? e.className : ''); out[key] = out[key] || "'" + s.replace(/\s+/g, ' ').slice(0, 16) + "' " + fs + 'px · 대비 ' + k.toFixed(1) + ':1'; } } });
  return Object.values(out); }
const unfold = sel => { const v = document.querySelector(sel); if (!v) return; v.querySelectorAll('details').forEach(d => { d.open = true; }); v.querySelectorAll('.nc.fold').forEach(c => { c.classList.remove('fold'); c.classList.add('op'); }); v.querySelectorAll('.k-tg[aria-expanded=false],.k-tgl[aria-expanded=false]').forEach(b => b.click()); };

(async () => {
  const srv = http.createServer((q, r) => { let u = decodeURIComponent(q.url.split('?')[0]); if (u.endsWith('/')) u += 'index.html'; if (u === '/version.json') { r.writeHead(200, { 'content-type': MT['.json'] }); return r.end(JSON.stringify({ build: (/SITE_BUILD = '(\w+)'/.exec(fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8')) || [])[1] })); }   // 새 판이 나온 줄 알고 저절로 새로고침하지 않게
    const f = path.join(ROOT, u); if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'content-type': MT[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(r); }).listen(0);
  await new Promise(ok => srv.on('listening', ok)); const base = 'http://127.0.0.1:' + srv.address().port, mock = fs.readFileSync(path.join(__dirname, 'map_mock.js'), 'utf8');
  const b = await pw[ENGINE].launch(), found = {}, bad = [], miss = {};
  const add = (where, screen, r) => r.forEach(x => { const k = x[1] + '|' + x[2] + '|' + x[0].replace(/\d+/g, '#'), f = found[k] = found[k] || { n: 0, ex: '', scr: new Set() }; f.n++; f.scr.add(screen); if (!f.ex) f.ex = where + ' · ' + x[1] + ' "' + x[3] + '" ' + x[0]; });
  const open = async (w, pc) => { const c = await b.newContext({ timezoneId: 'Asia/Seoul', locale: 'ko-KR', serviceWorkers: 'block', viewport: { width: w, height: pc ? 900 : 894 }, ...(pc ? {} : { isMobile: true, hasTouch: true, deviceScaleFactor: 2 }) });
    await c.addInitScript(p => { try { localStorage.setItem('kkk-pref-v1', p); } catch (e) {} }, PREF);
    await c.route('**/*', r => { const u = r.request().url(); return u.startsWith(base) ? r.continue() : /oapi\.map\.naver\.com/.test(u) ? r.fulfill({ status: 200, contentType: 'application/javascript', body: mock }) : r.abort(); });
    const p = await c.newPage(); p.on('pageerror', e => bad.push('화면 오류: ' + e.message)); await p.goto(base + '/index.html#map', { waitUntil: 'load' }); await p.waitForFunction(() => typeof nmMarkers !== 'undefined' && nmMarkers.length > 150, null, { timeout: 60000 }); for (let i = 0, k = 0, n = 0; i < 40 && k < 8; i++) { await p.waitForTimeout(1000); const m = await p.evaluate(() => nmMarkers.length); k = m === n ? k + 1 : 0; n = m; } return { c, p }; };   // 핀 수가 8초 동안 그대로일 때까지 기다림 — 느린 서버에서 381곳 중 364곳만 보고 끝낸 적 있음(2026-12-28)
  // 검사기가 살아 있는지: 일부러 잘린 표를 넣어 잡는지 봄(늘 0 이 나오는 고장 막기)
  { const { c, p } = await open(440, false); const t = await p.evaluate(() => { const d = document.createElement('div'); d.id = 'ztest'; d.style.cssText = 'position:absolute;left:0;top:0;width:200px;overflow:hidden'; d.innerHTML = '<table style="table-layout:fixed;width:200px"><tr><td style="width:160px">가</td><td style="white-space:nowrap">2억 2,537만 원 월 28만</td></tr></table>'; document.body.appendChild(d); }).then(() => p.evaluate(scan, '#ztest')); await p.evaluate(() => document.getElementById('ztest').remove()); if (!t.length) bad.push('검사기가 일부러 잘라 둔 글을 못 잡음');
    // 목록·공고·자격·내 조건 화면
    for (const w of [440, 375]) { await p.setViewportSize({ width: w, height: 894 }); await p.waitForTimeout(500); add('지도 목록', '폰 ' + w, await p.evaluate(scan, '#nm-list')); }
    await p.setViewportSize({ width: 440, height: 894 }); (await p.evaluate(tapTry, '.mapchips,.lg-sum,.ls-bar')).forEach(x => bad.push('누르는 자리 — 지도 목록 머리: ' + x)); (await p.evaluate(txtTry, '#mapchips,#side,.bnav,#nmap')).forEach(x => bad.push('글자 — 지도: ' + x));
    for (const [b, q, n] of [['qf-more', '#lg-body', '상세 필터'], ['qf-burd', '.burd-pop', '내 돈·월부담 창'], ['qf-gu', '.gu-pop', '구 고르기 창']]) { await p.evaluate(b => document.getElementById(b).click(), b); await p.waitForTimeout(900); (await p.evaluate(tapTry, q)).forEach(x => bad.push('누르는 자리 — ' + n + ': ' + x)); (await p.evaluate(txtTry, q)).forEach(x => bad.push('글자 — ' + n + ': ' + x)); await p.evaluate(b => { const a = document.querySelector('.lg-apply button'); if (b === 'qf-more' && a && a.getClientRects().length) a.click(); else document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })); }, b); await p.waitForTimeout(600); }
    for (const nm of await p.evaluate(() => { const o = {}; nmMarkers.forEach((m, i) => { const k = (m.__p.kind || m.__p.cat || '').slice(0, 6); if (!(k in o)) o[k] = i; }); return Object.values(o); })) { const t = await p.evaluate(i => { nmFocusMarker(nmMarkers[i]); document.querySelectorAll('#nm-detail details').forEach(d => { d.open = true; }); return nmMarkers[i].__p.name; }, nm); await p.waitForTimeout(500); (await p.evaluate(tapTry, '.detail-bar,.det-nav,#nm-detail')).forEach(x => bad.push('누르는 자리 — ' + t + ' 상세: ' + x)); (await p.evaluate(txtTry, '.detail-bar,.det-nav,#nm-detail')).forEach(x => bad.push('글자 — ' + t + ' 상세: ' + x)); } await p.evaluate(() => hideDetail());
    (await p.evaluate(favTry)).forEach(x => bad.push('즐겨찾기 — ' + x));
    for (const w of [440, 375]) { await p.setViewportSize({ width: w, height: 894 }); await p.waitForTimeout(500); for (const q of ['#nm-focus', '#nm-selnote', '#nm-list', '#fv-toast']) add('★ 즐겨찾기', '폰 ' + w, await p.evaluate(scan, q)); }
    (await p.evaluate(favDone)).forEach(x => bad.push('즐겨찾기 — ' + x));
    (await p.evaluate(exTry)).forEach(x => bad.push('제외 — ' + x));
    for (const w of [440, 375]) { await p.setViewportSize({ width: w, height: 894 }); await p.waitForTimeout(500); for (const q of ['#nm-focus', '#nm-selnote', '#nm-list', '#fv-toast']) add('제외한 단지', '폰 ' + w, await p.evaluate(scan, q)); }
    (await p.evaluate(exDone)).forEach(x => bad.push('제외 — ' + x));
    (await p.evaluate(ownTry)).forEach(x => bad.push('내 돈 — ' + x));
    { const no = await p.evaluate(() => nmMarkers.map(m => m.__p).filter(q => { const x = stnOf(q).L[0]; return posOf(q) && !(x && x.k); }).map(q => q.name)); if (no.length > 20) bad.push('걷는 길을 안 잰 단지 ' + no.length + '곳(update-walk 가 날마다 두 번 새 집을 잼 — 안 돌았는지 볼 것): ' + no.slice(0, 5).join(' · ')); }
    { const hh = v => p.evaluate(v => { const s = document.getElementById('nm-hh'); s.value = v; s.dispatchEvent(new Event('change')); }, v), go = h => p.evaluate(h => { location.hash = h; }, h);   // 필터가 없으면 다 맞아서 묶음이 안 생김 → 50세대 이상으로
      await hh('50'); await go('#calendar'); await p.waitForTimeout(2000); (await p.evaluate(vwTry)).forEach(x => bad.push('공고 보기 — ' + x));
      for (const v of [['by', 'h'], ['lim', 99], ['ord', 'burd'], ['by', 'n']]) { await p.evaluate(v => { vwSet(v[0], v[1]); vwOpen(v[0] === 'ord' ? 'py' : ''); }, v); for (const w of [440, 375]) { await p.setViewportSize({ width: w, height: 894 }); await p.waitForTimeout(400); add('공고 보기 ' + v[1], '폰 ' + w, await p.evaluate(scan, '#alerts-list')); } } await p.evaluate(() => { vwOpen(''); vwSet('lim', 1); vwSet('ord', 'end'); });
      for (const w of [440, 375]) { await p.setViewportSize({ width: w, height: 894 }); await p.evaluate(() => vwSet('lim', 99)); await p.waitForTimeout(500); (await p.evaluate(tapTry, '#alerts-list')).forEach(x => bad.push('누르는 자리 — 공고 탭 폰 ' + w + ': ' + x)); } (await p.evaluate(txtTry, '#view-calendar')).forEach(x => bad.push('글자 — 공고 탭: ' + x)); await p.evaluate(() => { vwSet('lim', 1); scrollTo(0, 0); });
      (await p.evaluate(cxTry)).forEach(x => bad.push('공고 단지별 조건 — ' + x));
      for (const w of [440, 375]) { await p.setViewportSize({ width: w, height: 894 }); await p.waitForTimeout(500); add('공고 단지별 조건', '폰 ' + w, await p.evaluate(scan, '#alerts-list')); }
      const t = await p.evaluate(cxGo); await p.waitForTimeout(2500); (await p.evaluate(cxAt, t)).concat(await go('#calendar') || []).forEach(x => bad.push('공고 단지별 조건 — ' + x)); await p.waitForTimeout(1200); (await p.evaluate(cxBack)).forEach(x => bad.push('공고 단지별 조건 — ' + x)); await go('#map'); await p.evaluate(() => { if (window.__FOC) nmFocusEnd(true); }); await hh('0'); await p.waitForTimeout(800); }
    for (const g of (await p.evaluate(() => [...new Set([...document.querySelectorAll('[data-g]')].map(e => e.getAttribute('data-g')))])).filter(g => g !== 'map')) {
      await p.evaluate(g => { const v = [...document.querySelectorAll('[data-g="' + g + '"]')]; (v.find(x => x.getClientRects().length) || v[0]).click(); }, g); await p.waitForTimeout(1500);
      for (const s of await p.evaluate(() => [...document.querySelectorAll('[id^="view-"]')].filter(v => v.id !== 'view-map' && v.getClientRects().length).map(v => '#' + v.id))) for (const w of [440, 375]) { await p.setViewportSize({ width: w, height: 894 }); await p.waitForTimeout(400); add('화면 ' + g, '폰 ' + w, await p.evaluate(scan, s)); if (w === 440) { await p.evaluate(unfold, s); await p.waitForTimeout(400); add('화면 ' + g + '(다 폄)', '폰 ' + w, await p.evaluate(scan, s)); (await p.evaluate(tapTry, s)).forEach(x => bad.push('누르는 자리 — 화면 ' + g + ': ' + x)); (await p.evaluate(txtTry, s)).forEach(x => bad.push('글자 — 화면 ' + g + ': ' + x)); } } }
    await c.close(); }
  let cards = 0;
  await Promise.all((process.env.QUICK ? [] : [[440, false, false], [440, false, true], [375, false, true], [1440, true, true]]).map(async ([w, pc, fold]) => {   // 단지 카드 전부 — 네 화면을 한꺼번에(차례로 돌면 HUG 모집 때 24분, 2026-12-30)
    const { c, p } = await open(w, pc), n = await p.evaluate(() => nmMarkers.length), hug = await p.evaluate(() => nmMarkers.map(m => /^HUG/.test(m.__p.kind || ''))); let hg = 0; cards = n;   // HUG 모집 땐 같은 틀의 카드가 200곳 넘게 늘어 25분 안에 못 끝남(2026-12-30) → 빠진 정보는 첫 바퀴에서 다 보고, 나머지 바퀴는 12곳에 하나만
    for (let i = 0; i < n; i++) { if (hug[i] && (pc || fold) && hg++ % 12) continue; const nm = await p.evaluate(i => { nmFocusMarker(nmMarkers[i]); return nmMarkers[i].__p.name; }, i); (await p.evaluate(topCut, i)).forEach(x => add(nm, (pc ? 'PC ' : '폰 ') + w, [[x, 'top', 'detail', nm]])); if (!pc && !fold) (await p.evaluate(rowsMiss, i)).forEach(x => { const o = NONE[nm + '|' + ((x.match(/인데 (.+?) 모름/) || [])[1] || x)]; if (o && Date.now() - Date.parse(o) < 30 * 864e5) return; (miss[x] = miss[x] || []).push(nm); }); if (fold) await p.evaluate(unfold, '#nm-detail'); add(nm, (pc ? 'PC ' : '폰 ') + w, await p.evaluate(scan, '#nm-detail')); }
    if (pc) { await p.evaluate(() => { hideDetail(); __listFold(true); }); for (let i = 0; i < n; i += 16) { const nm = await p.evaluate(i => { hideDetail(); nmFocusMarker(nmMarkers[i]); return nmMarkers[i].__p.name; }, i); (await p.evaluate(topCut, i)).forEach(x => add(nm, 'PC ' + w + ' 목록 접음', [[x, 'top', 'detail', nm]])); } }   // 목록을 접은 채 새로 열기
    await c.close(); }));
  await b.close(); srv.close();
  const items = Object.values(found).sort((a, z) => z.n - a.n).map(f => ({ k: 'layout', what: f.ex, why: '글자가 잘리거나 겹침 — 카드 ' + f.n + '번(' + [...f.scr].join('·') + ')' })).concat(Object.keys(miss).map(x => ({ k: 'layout', what: miss[x].slice(0, 6).join(' · ') + (miss[x].length > 6 ? ' 외 ' + (miss[x].length - 6) + '곳' : ''), why: x }))).concat([...new Set(bad)].slice(0, process.env.QUICK ? 80 : 8).map(x => ({ k: 'layout', what: '화면 검사', why: x.slice(0, 200) })));
  if (process.env.QUICK) { items.forEach(x => console.log(x.what, '|', x.why)); console.log('빠른 검사(카드 빼고) · 무리', items.length); return; }
  const day = new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10), build = JSON.parse(fs.readFileSync(path.join(ROOT, 'version.json'), 'utf8')).build;
  fs.writeFileSync(path.join(ROOT, 'data/layout.json'), JSON.stringify({ day, build, engine: ENGINE, cards, items }, null, 1)); items.forEach(x => console.log(x.what, '|', x.why)); console.log('엔진', ENGINE, '· 카드', cards, '· 잘리거나 겹치거나 빠진 무리', items.length);
})().catch(e => { console.error(e); process.exit(1); });
