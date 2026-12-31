# -*- coding: utf-8 -*-
"""지도에 적은 값이 공고문 글자와 같은지 대조 — 2026-12-27 사용자 "왜 해도해도 계속 틀렸다고만 하는거지"
(형님이 누른 곳만 그때그때 고치다 보니 누를 때마다 하나씩 나왔음 → 사람이 누르기 전에 전부 걸리게 함).
  행복주택 : 공고문 단지표의 '청년' 줄(전용 8평↑)이 전부 PLACES 에 있고, 공가(우선+일반)·예비·보증금·월세·최대 전환 금액이 같은지
  장기전세 : 전세금 3억 이하·8평↑ '일반' 줄이 전부 data/jeon.json 에 있고, 모집 수·전세금·전용이 같은지 · 내 순위의 접수일(ap)이 공고문 '인터넷 청약 신청 기간'과 같은지
  청년안심 : data/claude_notes.json 의 u 칸(이번에 나온 집) 금액·면적·호수가 공고문 그 쪽에 그대로 있는지
다른 것이 있으면 [{k:'diff', what, why}] 를 돌려줌 — check_gap.py 가 data/gaps.json 에 넣고, 매일 공고를 정리하는 Claude 가 그걸 봄.
사용: python tools/check_truth.py            (접수 안 끝난 공고 — data/notice_docs 사본)
      python tools/check_truth.py 행복 "2026 1차" 공고문.txt   (지난 회차를 글자 파일로 다시 대조)"""
import datetime, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY8 = 26.45   # 8평(1평 = 3.3058㎡)


def load(f): return json.load(open(os.path.join(ROOT, f), encoding='utf-8'))
def sq(t): return re.sub(r'[ \t\u00a0]+', ' ', t)
def won(s):   # '1억 1,318만' → 113180 (천원)
    m = re.match(r'(?:(\d+)억)?\s*(?:([\d,]+)만)?$', str(s).strip()); return ((int(m.group(1) or 0) * 10000) + int((m.group(2) or '0').replace(',', ''))) * 10 if m else None
def places():
    h = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read(); i = h.index('var PLACES = ') + 13; return json.JSONDecoder().raw_decode(h[i:])[0]


def happy(out, t, round_, P):   # 행복주택 공고문 글자 t ↔ PLACES(notice = round_)
    t = sq(t); mine = [p for p in P if p['kind'] == '행복주택' and p.get('notice') == round_]; used = set()
    # 청년 줄: '형 합계 우선 일반 예비 전용 주거공용 기타공용 합계'로만 된 줄(신혼·고령자 줄은 구분 글자와 금액이 같은 줄에 있음)
    rows = [(m.group(1), *map(int, m.group(2, 3, 4, 5)), float(m.group(6))) for m in re.finditer(r'(?m)(?:^|\s)(\d{2}) (\d+) (\d+) (\d+) (\d+) (\d{2}\.\d{2}) \d+\.\d{2} \d+\.\d{2} \d+\.\d{2}\s*$', t)]
    rows = [r for r in rows if r[1] == r[2] + r[3] + r[4]]
    for r in rows:
        if r[5] < PY8: continue
        hit = [p for p in mine if abs(p['m2'] - r[5]) < 0.006 and p.get('vac') == r[2] + r[3] and p.get('wait') == r[4]]
        if hit: used.update(id(p) for p in hit); continue
        near = [p for p in mine if abs(p['m2'] - r[5]) < 0.006]
        out.append({'k': 'diff', 'what': f'행복주택 {round_} · 전용 {r[5]}㎡({r[5] / 3.3058:.1f}평) 청년 {r[1]}명(공가 {r[2] + r[3]} · 예비 {r[4]})',
                    'why': (f"지도 {near[0]['name']} 은 공가 {near[0].get('vac')} · 예비 {near[0].get('wait')} — 공고문과 다름" if near else '공고문 단지표에 있는데 지도에 없음')})
    for p in mine:
        if id(p) not in used and not any(abs(p['m2'] - r[5]) < 0.006 for r in rows): out.append({'k': 'diff', 'what': f"{p['name']} {p['m2']}㎡", 'why': f'행복주택 {round_} 공고문 단지표에서 이 면적의 청년 줄을 못 찾음'})
        d, r_ = won(p.get('dep')), round(float(p['rent'].replace('만', '')) * 10000); c = p.get('conv') or {}
        s = f"{d:,} {d // 5:,} {d - d // 5:,} {r_:,}"
        if s not in t: out.append({'k': 'diff', 'what': f"{p['name']} {p['m2']}㎡", 'why': f"보증금 {p['dep']} · 월세 {p['rent']} 조합이 {round_} 공고문에 없음"})
        elif c.get('up') and c.get('down') and f"{s} {c['up'][0]:,} {c['up'][1]:,} {c['down'][0]:,} {c['down'][1]:,}" not in t: out.append({'k': 'diff', 'what': f"{p['name']} {p['m2']}㎡", 'why': f'최대 전환 금액이 {round_} 공고문 별표1 과 다름'})
    return len(rows), len(mine)


def jeon(out, t, J):   # 장기전세 공고문 글자 t ↔ data/jeon.json
    t = sq(t); U = [(x['name'], u) for x in J['items'] for u in x['units']]; n = 0
    for m in re.finditer(r'(?m)(\d{2,3}) (?:(일반|주거약자) )?(\d+) (\d[\d,]{5,}) (\d[\d,]{4,}) (\d[\d,]{5,}) (\d{2,3}\.\d{2}) \d+\.\d{2} ', t):
        dep, mo, m2 = int(m.group(4).replace(',', '')), int(m.group(3)), float(m.group(7))
        if m.group(2) == '주거약자' or dep > 300000 or m2 < PY8: continue
        n += 1
        hit = [x for x in U if abs(x[1]['m2'] - m2) < 0.006 and x[1]['dep'] == dep * 1000]
        if not hit: out.append({'k': 'diff', 'what': f'장기전세 전용 {m2}㎡ · 전세 {dep:,}천원 · {mo}명', 'why': '공고문 단지표에 있는데(3억 이하·8평↑) 지도에 없거나 금액이 다름'})
        elif hit[0][1].get('n') != mo: out.append({'k': 'diff', 'what': f'{hit[0][0]} {m2}㎡', 'why': f"모집 {hit[0][1].get('n')}명으로 적었는데 공고문은 {mo}명"})
    for nm, u in U:
        if f"{u['dep'] // 1000:,}" not in t or f"{u['m2']:.2f}" not in t: out.append({'k': 'diff', 'what': f"{nm} {u['m2']}㎡", 'why': '전세금이나 전용면적이 공고문에 없음'})
    for x in J['items']:   # 순위마다 접수일이 다름(1순위 1.14~15 · 2순위 1.18 · 3·4순위 1.19) — 3순위 단지에 1순위 날짜가 적혀 있던 것(2026-12-27)
        r = re.match(r'(\d)순위', x.get('rank') or '')
        m = r and re.search(rf'(?:\d·)?{r.group(1)}(?:·\d)?순위 ?: ?(\d{{4}})\.(\d\d)\.(\d\d)\.\([^)]\) (\d\d:\d\d) ?~ ?(?:(?:\d{{4}}\.)?(\d\d)\.(\d\d)\.\([^)]\) )?(\d\d:\d\d)', t)
        want = [f'{m[1]}-{m[2]}-{m[3]}T{m[4]}', f'{m[1]}-{m[5] or m[2]}-{m[6] or m[3]}T{m[7]}'] if m else None
        if want and x.get('ap') != want: out.append({'k': 'diff', 'what': f"{x['name']} {r.group(0)} 접수일", 'why': f"jeon.json ap 이 {x.get('ap') or '없음'} — 공고문은 {want}"})
        elif not want and not x.get('ap'): out.append({'k': 'diff', 'what': x['name'], 'why': 'jeon.json 에 내 순위 접수일(ap: [시작, 끝])이 없음 — 순위마다 날짜가 다르니 공고문에서 확인'})
    return n, len(U)


def youth(out, key, c, t):   # 청년안심 u 칸 ↔ 공고문 그 쪽
    b = t[t.find('== 첨부 공고문'):]
    for x in c.get('u') or []:
        i = b.find(f"[p.{x.get('pg')}]"); j = b.find(f"[p.{(x.get('pg') or 0) + 1}]", i); pg = sq(b[i:j if j > 0 else None].replace('\n', ' ')); bad = []
        if '%g' % x['m2'] not in pg: bad.append(f"{x['m2']}㎡")
        if x.get('ho') and x['ho'] not in sq(b): bad.append(x['ho'])
        for d, r in x.get('p') or []:
            won = f'{d * 10000:,} {round(r * 10000):,}'   # 표가 원 단위인 공고문(서초꽃마을·루체스테이션 2026-12-31: '67,000,000 522,000') — 만원 단위만 보아 맞는 값이 걸렸음
            if not any(f'{d:,} {v}' in pg for v in {'%g' % r, f'{r:.1f}', f'{r:.2f}'}) and not re.search(rf'(?<![\d,]){re.escape(won)}(?![\d,])', pg): bad.append(f'{d:,}/{r:g}')
        if i < 0 or bad: out.append({'k': 'diff', 'what': (c.get('title') or key) + f" {x.get('ho') or x.get('ty') or ''}", 'why': f"{key} u 칸 값이 공고문 {x.get('pg')}쪽에 없음: {', '.join(bad) or '쪽 번호'}"})


def check(out):
    today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).date().isoformat()
    idx = load('data/notice_docs/index.json')['items']; html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read(); P = places(); done = []
    doc = lambda k: open(os.path.join(ROOT, idx[k]['file']), encoding='utf-8').read() if k in idx and os.path.exists(os.path.join(ROOT, idx[k]['file'])) else None
    for nid, seq, end in re.findall(r"'(H\d\d-\d)': \{[^\n]*?seq=(\d+)'.*?\n\s*steps: .*?'접수','[\d-]+','([\d-]+)'", html):
        t = doc('sh:' + seq)
        if end >= today and t: done.append((nid, *happy(out, t, f'20{nid[1:3]} {nid[-1]}차', P)))
    J = load('data/jeon.json')
    for k in {x.get('key') for x in J['items']}:
        t = doc(k)
        if t: done.append((k, *jeon(out, t, {'items': [x for x in J['items'] if x.get('key') == k]})))
    for k, c in (load('data/claude_notes.json').get('items') or {}).items():
        if k.startswith('ya:') and c.get('u'):
            t = doc(k)
            if t: youth(out, k, c, t); done.append((k, len(c['u'])))
    return done


if __name__ == '__main__':
    out = []
    if len(sys.argv) > 3 and sys.argv[1] == '행복': print(happy(out, open(sys.argv[3], encoding='utf-8').read(), sys.argv[2], places()))
    else: print(check(out))
    for o in out: print(o['k'], '|', o['what'], '|', o['why'])
    print('공고문과 다른 것', len(out), '건'); sys.exit(1 if out else 0)
