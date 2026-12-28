# -*- coding: utf-8 -*-
"""SH 청년안심주택(공공임대) 새 회차 공고문 PDF → data/ya_round.json — 지도의 청년안심 단지(data/ya.json)에 '이번 SH 공고에 나온 집'을 붙임(index.html yaRd)
사용: python tools/ya_round.py <공고문.pdf> <seq> <회차 이름> <게시일> <접수 시작> <접수 끝> <발표>
        예: … 315688 '2026년 3차' 2026-12-28 2027-01-25T10:00 2027-01-27T17:00 2027-05-21
      python tools/ya_round.py --auto   update-notices 가 매번: 새 회차가 뜨면 첨부를 받아 만들고, 아니면 단지 코드만 다시 맞춤
      python tools/ya_round.py --hi     8평 이상 청년형이 나온 단지의 형별 방 수·평면도·실내 사진(SH 주택정보)을 받아 붙임
행 = 공고문 '임대조건' 표(금액) + '공급현황' 표(전용면적) 한 줄씩. A = 1순위(시세 30%), B = 2·3순위(시세 50%), 만 원 단위. 결과가 나오면 ya_join.py 로 data/ya_notice.json 에 넣음"""
import importlib.util, json, os, re, sys, tempfile
D = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(D); OUT = os.path.join(ROOT, 'data/ya_round.json')
URL = 'https://www.i-sh.co.kr/app/lay2/program/S1T294C295/www/brd/m_241/view.do?multi_itm_seqs=1%2C2%2C4%2C8%2C16%2C32%2C64%2C128%2C256&seq='
TITLE = re.compile(r'(20\d\d)년\s*(\d)차\s*(?:서울시\s*)?청년안심주택\s*\(공공임대\)\s*입주자\s*모집공고')
# 이름·지번으로 못 맞춘 단지(공고문 이름 → 서울시 단지 이름의 일부). 2026 3차에서 눈으로 확인
ROOM = {('20000406', '29'): '33', ('20000364', '32'): '33D'}   # 공고문 형 번호와 서울시 표의 형 이름이 다른 곳(도면을 보고 적음): 용산 원효 루미니 29형(29.96㎡) = 서울시 33형(셰어형이 같이 있는 형은 이것뿐) · 천호 한강리슈빌 32형(32.72㎡) = 33D
SAME = {'서교동효성해링턴타워': '서교효성해링턴타워', '천호역한강리슈빌': '천호한강청년주택', '하트리움': '회기역하트리움'}


def mod(n):
    s = importlib.util.spec_from_file_location(n, os.path.join(D, n + '.py')); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def load(f):
    try: return json.load(open(os.path.join(ROOT, 'data', f), encoding='utf-8'))
    except Exception: return {}


def save(j): json.dump(j, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
def key(s): return re.sub(r'[\s·,.\-_]', '', re.sub(r'\([^)]*\)', '', s or '')).lower()
def name(s): return re.sub(r'^\s*\S+?역(?:\(예정\))?\s+', '', s or '')   # 앞의 'OO역 ' 떼기


def areas(pdf):
    """'3 공급현황' 표: [{ty, n, m2, heat, pg}] — 금액 표의 전용 칸은 '33B'·'14A-1'·'17.0' 처럼 덜 적힌 곳이 있음"""
    import pdfplumber
    out = []
    with pdfplumber.open(pdf) as d:
        for i, pg in enumerate(d.pages, 1):
            for tb in pg.extract_tables():
                h = re.sub(r'\s', '', ' '.join(x or '' for r in tb[:3] for x in r))
                if '단지명' not in h or '전용' not in h or '입주' not in h: continue
                heat = ''
                for r in tb[3:]:
                    r = [(x or '').strip() for x in r]; n = r[2].replace(',', '') if len(r) > 7 else ''
                    if not re.search(r'\d', r[1]) or not n.isdigit(): continue
                    heat = r[7] or heat; out.append({'ty': re.sub(r'\s+', ' ', r[1]), 'n': int(n), 'm2': float(re.match(r'[\d.]+', r[3]).group(0)), 'heat': heat, 'pg': i})
    return out


def build(pdf, seq, label, posted, a0, a1, result):
    rows, A = mod('ya_notice').parse(pdf), areas(pdf); out, k, bad = [], 0, []
    man = lambda x: [round(x['dep'] / 10, 1), round(x['rent'] / 10000, 1)] if x and x.get('dep') and x.get('rent') else None   # 천 원 → 만 원 · 원 → 만 원
    for r in rows:
        t, n0 = [], r['n'] or 0   # 면적 표는 같은 순서 — 금액 표의 한 줄이 면적 표에선 여러 줄일 수 있음(리스트강남 14A-1 / 14A-2,3 / 14A-4,5)
        while k < len(A) and sum(x['n'] for x in t) < n0: t.append(A[k]); k += 1
        if sum(x['n'] for x in t) != n0: bad.append((r['danji'], r['ty'], n0))
        full = ' '.join((r['danji'] + ' ' + r['addr']).split()); m = re.match(r'^(.*?)\s*\(?([가-힣]+구 [가-힣0-9]+(?: \d가)? \d+(?:-\d+)?)\)?$', full); nm, lot = (m.group(1) or m.group(2), m.group(2)) if m else (full, '')
        ty = re.sub(r'^(\S+)\s+\1', r'\1', r['ty']) if ' ' not in r['ty'] else r['ty'].split(' ', 1)[1].replace(' ', '·')
        o = {'d': nm.strip(' ('), 'lot': lot, 's': r['sec'], 'ty': ty, 'm2': max((x['m2'] for x in t), default=r['m2']), 'w': r['who'].split()[0], 'n': n0, 'pg': r['page']}
        for g in 'ABCD':
            if man(r.get(g)): o[g] = man(r[g])
        out.append(o)
    j = {'id': 'S' + seq, 'seq': seq, 'label': label, 'name': label + ' 청년안심주택(공공임대) 입주자 모집공고', 'url': URL + seq, 'posted': posted, 'apply': [a0, a1], 'result': result,
         'source': f'SH {label} 청년안심주택(공공임대) 입주자 모집공고문({seq}) 공급현황·임대조건 표', 'total': sum(r['n'] for r in out), 'rows': out}
    print('집', j['total'], '· 줄', len(out), '· 면적 표와 안 맞는 줄', bad, '· 면적 표 남은 줄', len(A) - k)
    return j, bad or k != len(A)


def codes(j):
    """공고문 단지 → 서울시 단지 코드(지번이 같거나 이름이 같은 것)"""
    C = load('ya.json').get('complexes') or []; mp, no = {}, []
    for r in j['rows']:
        d = r['d']
        if d in mp: continue
        lt = re.sub(r'^\S+구\s+', '', r['lot']); gu = r['lot'].split()[0] if r['lot'] else ''; kd = key(SAME.get(key(d), d)); kn = key(name(SAME.get(key(d), d))) or kd
        hit = [c for c in C if lt and re.search(re.escape(lt) + r'(?!\d|-\d)', c['addr'])] or [c for c in C if kd in key(c['name'])] or [c for c in C if len(kn) >= 3 and (kn in key(c['name']) or len(key(name(c['name']))) >= 3 and key(name(c['name'])) in kd)]
        hit = [c for c in hit if gu in c['addr']] or hit
        if len(hit) == 1: mp[d] = hit[0]['code']
        elif d not in no: no.append(d)
    for r in j['rows']: r.pop('c', None); r.update({'c': mp[r['d']]} if r['d'] in mp else {})
    j['none'] = no; print('단지', len(mp) + len(no), '· 서울시 단지 목록에 없는 곳', no); return j


def forms(j):
    """8평 이상 청년형마다 방 구조(rm)·서울시 표의 형 이름(rt). 공고문엔 방 수가 없어 같은 건물 서울시 표에서 전용면적이 같은 형을 봄 — 신혼부부 몫 형도 방 구조는 같으므로 자격은 안 가림"""
    C = {c['code']: c for c in load('ya.json').get('complexes') or []}; fix = (load('ya_fix.json').get('types') or {}); no = []
    for r in j['rows']:
        if r['w'] != '청년' or r['m2'] < 26.44 or r.get('c') not in C: continue
        c = C[r['c']]; fx = fix.get(c['name']) or {}; Q = [q for g in ('special', 'general') for q in (c.get('rows') or {}).get(g) or [] if q.get('room') and not re.search('셰어|쉐어', (q.get('ty') or '') + q['room'])]
        ar = lambda t: fx.get(t) or next((float(x) for x in re.findall(r'\d{2,3}\.\d{1,2}', t)), None); num = lambda t: next(iter(re.findall(r'\d{2}', t)), '')
        t0 = ROOM.get((r['c'], r['ty'])) or r['ty']
        hit = [q for q in Q if q['ty'] == t0] or [q for q in Q if ar(q['ty']) and abs(ar(q['ty']) - r['m2']) < 0.06] or [q for q in Q if num(q['ty']) == str(int(r['m2'])) and not ar(q['ty'])]
        r.pop('rm', None); r.pop('rt', None)
        if hit: r['rm'] = '·'.join(dict.fromkeys(re.sub(r'^2(?=1\.5룸)', '', re.sub(r'\s', '', q['room'])) for q in hit)); r['rt'] = '·'.join(dict.fromkeys(q['ty'].strip() for q in hit))   # '21.5룸' = 서울시 표 오타(준타워 31형 — 특별공급 줄엔 1.5룸)
        else: no.append((r['d'], r['ty']))
    print('방 구조를 못 찾은 형', no); return j


def housing(j):
    """SH 주택정보(형별 방 수·평면도·실내 사진·관리비) — 8평(26.45㎡) 이상 청년형이 나온 단지만. 이름이 다른 단지(구산주택 = '서해그랑블')는 같은 구에서 전용면적이 똑같은 형이 있는 곳"""
    import time
    sys.path.insert(0, D); import sources as src
    src.hi_init(); old, hi, W, F = j.get('hi') or {}, {}, {}, {}
    for r in j['rows']:
        if r['w'] == '청년' and r['m2'] >= 26.44 and r.get('c'): W.setdefault((r['d'], r['c'], (r['lot'].split() or ['-'])[0]), set()).add(r['m2'])
    def find(kw, gu):
        try: return [x['cd'] for x in src.hi_search(kw) if x['cd'].startswith('74') and gu in str(x['addr'])]   # 74○○○ = 청년안심주택
        except Exception as e: src.log('hi_search fail', kw, repr(e)); return []
    def get(cd):
        if cd not in F: F[cd] = src.hi_fetch(cd); time.sleep(0.3)
        return F[cd]
    same = lambda o, ms: any(abs(float(t[2] or 0) - m) < 0.06 for t in o['types'] for m in ms)
    for (d, c, gu), ms in W.items():
        try:
            nm = list(dict.fromkeys(cd for kw in dict.fromkeys([key(name(d)), key(d), key(name(d))[-4:]]) for cd in find(kw, gu)))
            hit = next((cd for cd in nm if same(get(cd), ms)), '') or next((cd for cd in dict.fromkeys(find(gu, gu)) if same(get(cd), ms)), '') or (nm[0] if len(nm) == 1 else '')
        except Exception as e: src.log('SH 주택정보 실패', d, repr(e)); hit = ''
        if hit: hi[c] = F[hit]; print(d, '→', hit, sorted(ms), [(t[0], t[2], t[4]) for t in F[hit]['types']], '평면도', len(F[hit]['plans']), '사진', len(F[hit].get('rooms') or []))
        else: print(d, '→ SH 주택정보에 없음'); hi.update({c: old[c]} if c in old else {})
    j['hi'] = hi; return j


def auto():
    cur = load('ya_round.json'); hit = [(x, m) for x in load('notices.json').get('items') or [] for m in [TITLE.search(x.get('title') or '')] if m and int(x['seq']) > int(cur.get('seq') or 0)]
    if hit:
        x, m = max(hit, key=lambda q: int(q[0]['seq'])); st = {s[0]: s for s in (load('sched.json').get('items') or {}).get('sh:' + x['seq'], {}).get('steps') or []}; a = st.get('접수')
        if not a or not a[1]: print('접수일을 아직 못 읽음 — 다음 수집 때', x['seq']); return
        sys.path.insert(0, D); import notice_docs as nd
        _, files = nd.sh_page(x['seq'], x.get('url')); get = next((g for n, g in files if n.lower().endswith('.pdf') and '공고문' in n), None)
        if not get: print('공고문 PDF 를 못 찾음', [n for n, _ in files]); return
        with tempfile.NamedTemporaryFile(suffix='.pdf') as f:
            f.write(get()); f.flush(); j, bad = build(f.name, x['seq'], f'{m.group(1)}년 {m.group(2)}차', (x.get('date') or '')[:10], a[1], a[2] or a[1], (st.get('당첨 발표') or [0, ''])[1][:10])
        if bad or j['total'] < 100: print('표를 제대로 못 읽음 — 안 바꿈'); return
        save(housing(forms(codes(j))))
    elif cur.get('rows'):
        a = json.dumps(cur, ensure_ascii=False); forms(codes(cur))
        if json.dumps(cur, ensure_ascii=False) != a: save(cur)
    else: print('청년안심 공공임대 새 회차 없음')


if __name__ == '__main__':
    if '--auto' in sys.argv: auto()
    elif '--hi' in sys.argv: save(housing(load('ya_round.json')))
    else: save(forms(codes(build(*sys.argv[1:8])[0])))
