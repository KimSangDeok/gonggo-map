# -*- coding: utf-8 -*-
"""SH 청년 매입임대 새 회차(아직 경쟁률이 없는 것) 주택목록 PDF + 공고문 PDF → data/mi_round.json (지도 '매' 마커 · 1차 mi_notice.json 과 같은 모양)
사용: python tools/mi_round.py <주택목록.pdf> <공고문.pdf> <seq> <회차 이름> <게시일> <접수 시작> <접수 끝> <발표> [도면·사진 링크.pdf]
  예: … 315686 '2026년 2차' 2026-12-28 2027-01-18T10:00 2027-01-20T17:00 2027-05-20
결과가 나오면(최종 경쟁률 PDF) tools/mi_join.py 로 경쟁률까지 붙임"""
import collections, importlib.util, json, os, re, sys
D = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(D)


def mod(n):
    s = importlib.util.spec_from_file_location(n, os.path.join(D, n + '.py')); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def norm(s): return re.sub(r'[\s\-_·,.\(\)\[\]]', '', s or '').lower()


def groups(list_pdf, notice_pdf):
    ml, mt = mod('mi_list'), mod('mi_types'); rows, bad = ml.parse(list_pdf); H, H2 = {}, {}
    for r in rows: r['addr'] = re.sub(r'\s*\(', ' (', r['addr'], count=1)   # 1차 주소와 같은 모양('46 (미아동 …)') — 좌표·건축물대장 열쇠가 주소라서
    road = lambda a: re.sub(r'^(?:강남|강동|강북|강서|관악|광진|구로|금천|노원|도봉|동대문|동작|마포|서대문|서초|성동|성북|송파|양천|영등포|용산|은평|종로|중|중랑)구', '', mt.key(a))   # 2차 공고문 표는 도로명에 구가 없고('거마로9길24-5') 지번 뒤에 '외'가 붙기도 함 → 구를 뗀 도로명으로 먼저 맞춤
    for h in mt.parse(notice_pdf): H.setdefault(road(h['addr']), h); H2.setdefault(mt.lot_key(h['addr'], h['gu']), h)
    G = collections.OrderedDict()
    for r in rows: G.setdefault((r['sec'], road(r['addr']), norm(r['name']), norm(r['ty']), r['sex'], r['struct'] if r['ty'] == '-' else ''), []).append(r)   # 신청 단위 = 주소지(주택형)(공고문 29쪽) — 같은 구에 이름·형이 같은 건물이 둘 있음(송파 서도휴빌 26B)
    out, no = [], 0; lo = lambda us, k, f: min([u[k][f] for u in us if u[k][f]] or [0]) or None; hi = lambda us, k, f: max([u[k][f] for u in us if u[k][f]] or [0]) or None
    for us in G.values():
        r = us[0]; h = H.get(road(r['addr'])) or H2.get(mt.lot_key(r['addr'], r['gu'])) or {}; ty = [t for t in h.get('types') or []]
        bl = sorted({t['bld'] for t in ty if t['ty'] == r['ty']}) or sorted({t['bld'] for t in ty}); no += not h; m2 = sorted(u['m2'] for u in us)
        g = {'sec': r['sec'], 'gu': r['gu'], 'name': r['name'], 'ty': r['ty'], 'sex': r['sex'], 'addr': r['addr'], 'struct': r['struct'], 'n': len(us), 'bld': '·'.join(b.replace(' ', '·') for b in bl) or None, 'lift': h.get('lift') or None, 'park': h.get('park') or None, 'tot': h.get('tot') or None, 'star': bool(h.get('star')), 'm2_min': m2[0], 'm2_max': m2[-1], 'm2s': m2, 'hos': sorted(u['ho'] for u in us)}   # hos = 호수('0202' → 2층 202호)
        for k in ('p1', 'p23'): g[k] = {'dep': lo(us, k, 'dep'), 'rent': lo(us, k, 'rent'), 'dep_hi': hi(us, k, 'dep'), 'rent_hi': hi(us, k, 'rent')}
        out.append(g)
    return rows, bad, out, no


def pages(notice_pdf):   # 사이트가 '(공고문 n쪽)'으로 적을 쪽수 — 못 찾은 것은 빼고, 화면엔 쪽수 없이 나옴
    import pdfplumber
    want = {'unit': '주소지(주택형)단위로신청', 'rate': '감정평가액의30%', 'cost': '관리비를부담', 'pt': '가점사항배점표'}; out = {}
    with pdfplumber.open(notice_pdf) as d:
        for i, pg in enumerate(d.pages, 1):
            t = re.sub(r'[\s\x00]+', '', pg.extract_text() or '')
            for k, w in want.items():
                if k not in out and w in t: out[k] = str(i)
    return out


def zips(links_pdf):   # '도면 및 사진(링크)' PDF → {구: 웹하드 번호, '신규': …} (tools/mi_photos.py 가 씀)
    import pdfplumber
    with pdfplumber.open(links_pdf) as d: t = '\n'.join(p.extract_text() or '' for p in d.pages)
    z = dict(re.findall(r'(\S+구)\(재공급\)\s+https?://webhard\.i-sh\.co\.kr/pm/linkdown\.htm\?lid=([0-9a-f]+)', t)); n = re.search(r'신규공급\s*\n\s*https?://webhard\S+lid=([0-9a-f]+)', t)
    if n: z['신규'] = n.group(1)
    return z


def build(L, N, seq, nm, posted, a0, a1, res, K=''):
    rows, bad, gs, no = groups(L, N)
    url = 'https://www.i-sh.co.kr/app/lay2/program/S1T294C295/www/brd/m_241/view.do?multi_itm_seqs=1%2C2%2C4%2C8%2C16%2C32%2C64%2C128%2C256&seq=' + seq
    j = {'updated': posted, 'source': f'SH {nm} 청년 매입임대주택 입주자 모집공고({seq}) 첨부 주택목록(홈페이지 공개용) + 공고문 1. 공급주택 표 — pdfplumber 로 읽음', 'id': 'S' + seq, 'seq': seq, 'label': nm, 'notice_url': url, 'posted': posted, 'apply': [a0, a1], 'result': res, 'total': len(rows), 'zips': zips(K) if K else {}, 'pg': pages(N), 'groups': gs}
    print('집', len(rows), '· 못 읽은 줄', len(bad), '· 주택형', len(gs), '· 건물 표에 없는 주택형', no); return j, bad


def save(j): json.dump(j, open(os.path.join(ROOT, 'data/mi_round.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))


def auto():
    """update-notices 가 매번 부름: 새 회차 모집공고가 게시판에 뜨면 첨부 세 PDF 를 받아 바로 지도에(2026-12-28 2차 — 손으로 넣기 전까지 지도에 없던 것). 접수일은 data/sched.json(tools/notice_facts.py)"""
    import tempfile
    load = lambda f: json.load(open(os.path.join(ROOT, 'data', f), encoding='utf-8'))
    try: cur = load('mi_round.json')
    except Exception: cur = {}
    hit = [(x, m) for x in load('notices.json').get('items') or [] for m in [re.search(r'(20\d\d)년\s*(\d)차\s*청년\s*매입임대주택\s*입주자\s*모집공고', x.get('title') or '')] if m and '여성' not in x['title'] and int(x['seq']) > int(cur.get('seq') or 0)]
    if not hit: print('새 매입임대 회차 없음'); return
    x, m = max(hit, key=lambda q: int(q[0]['seq'])); st = {s[0]: s for s in (load('sched.json').get('items') or {}).get('sh:' + x['seq'], {}).get('steps') or []}; a = st.get('접수')
    if not a or not a[1]: print('접수일을 아직 못 읽음 — 다음 수집 때', x['seq']); return
    sys.path.insert(0, D); import notice_docs as nd
    _, files = nd.sh_page(x['seq'], x.get('url')); pick = lambda rx: next((get for n, get in files if n.lower().endswith('.pdf') and re.search(rx, n)), None)
    got = {}
    for k, rx in (('L', r'주택\s*목록'), ('N', r'공고문'), ('K', r'도면|링크')):
        get = pick(rx)
        if get: f = tempfile.NamedTemporaryFile(suffix='.pdf', delete=False); f.write(get()); f.close(); got[k] = f.name
    if 'L' not in got or 'N' not in got: print('첨부를 못 찾음', [n for n, _ in files]); return
    j, bad = build(got['L'], got['N'], x['seq'], f'{m.group(1)}년 {m.group(2)}차', (x.get('date') or '')[:10], a[1], a[2] or a[1], (st.get('당첨 발표') or [0, ''])[1][:10], got.get('K') or '')
    if len(j['groups']) < 10 or len(bad) > len(j['groups']) / 10: print('표를 제대로 못 읽음 — 안 바꿈'); return
    save(j)


if __name__ == '__main__':
    if '--auto' in sys.argv: auto(); sys.exit(0)
    a = sys.argv[1:]; save(build(a[0], a[1], *a[2:8], a[8] if len(a) > 8 else '')[0])
