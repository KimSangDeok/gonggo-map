# -*- coding: utf-8 -*-
"""단지 관리비 — K-apt(공동주택관리정보시스템)에 공개된 월별 값 → data/fees.json
왜: SH 주택정보는 한 달 값만 줘서 덜 채워진 달이면 '월 2,580원'처럼 나와 카드에 '모름'이 됐고, 장기전세·LH·청년안심 단지는 아예 없었음(2026-12-28 "내가 물어봐야지만 뭘 수정하는거야?")
값: 원/㎡(주거전용면적) — 공용관리비(publicTot) · 개별사용료(privateTot: 전기·수도·난방·급탕 등 단지 평균). 장기수선충당금은 집주인이 내는 돈이라 안 씀
단지 찾기: 건축물대장 고유번호(PNU, data/parking.json)의 법정동·번지가 K-apt 주소와 같은 곳만 — 이름만 비슷한 남의 단지를 안 붙이려고
사용: python tools/kapt_fee.py   (한 달에 한 번 · update-fees 워크플로)
      python tools/kapt_fee.py 'sh:신정숲속마을'   그 카드만 다시 받아 지난 것에 더함"""
import datetime, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import facts, sources as src
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HDR = {'X-Requested-With': 'XMLHttpRequest', 'Accept': 'application/json, text/javascript, */*; q=0.01', 'Referer': src.KAPT + '/web/main/index.do'}
log = src.log
RULE = 2   # 단지 찾는 법이 바뀌면 올림 → '없음'으로 적어 둔 것도 다시 찾음
TODAY = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).date()


def load(f, d=None):
    try: return json.load(open(os.path.join(ROOT, f), encoding='utf-8'))
    except FileNotFoundError: return d


def norm(x): return re.sub(r'[\s()\[\]_·,.\-~]|아파트$', '', str(x or '')).lower()


def search(kw):
    r = src.S.get(src.KAPT + '/cmmn/getMinViewAptInfo.do', params={'keyword': kw}, timeout=40, headers=HDR); time.sleep(0.6)
    return ((r.json().get('data') or {}).get('list')) or []


def board(code, year, bjd):   # K-apt 첫 화면 '주소 검색'으로 단지 하나를 고른 것과 같은 요청(이 모양이 아니면 전국 평균이 옴 → searchType 으로 가림)
    d = {'searchYYYY': str(year), 'searchDate': f'{year}01', 'aptSearchType': 'addr', 'comboSIDO': bjd[:2], 'comboSGG': bjd[2:5], 'comboEMD': bjd[5:], 'keyword': '', 'comboKaptCode': code, 'bjdCode': bjd, 'kaptCode': code, 'kaptDuty': 'ALL', 'searchAjaxYn': 'Y', '_csrf': src._kapt_tok}
    r = src.S.post(src.KAPT + '/cmmn/getMainBoard.do', data=d, timeout=40, headers=HDR); r.raise_for_status(); time.sleep(0.6)
    j = r.json()
    if j.get('searchType') != 'SOME': raise ValueError('전국 평균이 옴')
    m = [[x['occuDate'], int(x.get('publicTot') or 0), int(x.get('privateTot') or 0)] for x in j.get('aptFeeList') or [] if (x.get('publicTot') or 0) > 0]
    won = {x['occuDate']: (x.get('publicTot') or 0) * 1000 for x in j.get('aptMarketCostList') or []}   # 단지 전체 금액(천원)
    ar = sorted(won[x[0]] / x[1] for x in m if won.get(x[0]) and x[1])
    return m, round(ar[len(ar) // 2]) if ar else 0   # 나눈 면적(㎡) = 단지 전체 ÷ ㎡당 — 전용면적 합이 맞는지 보려고


def lot(pnu): return pnu[:10], str(int(pnu[11:15])) + (f'-{int(pnu[15:19])}' if int(pnu[15:19]) else '')


def cards():
    """카드 열쇠(index.html pkKey 와 같음) → {names, pnu, codes}"""
    P = load('data/parking.json')['items']; ya = {c['code']: c['name'] for c in load('data/ya.json')['complexes']}; jn = {'jn:' + x['addr']: x['name'] for x in load('data/jeon.json')['items']}; raw = load('data/raw.json'); out = {}
    byn = {v.get('nm'): c for c, v in raw['kapt'].items() if v.get('nm')}
    for k, v in P.items():
        if not v.get('pnu') or not v.get('hh') or v['hh'] < 90: continue   # K-apt 에 관리비를 내는 곳은 100세대 이상
        kd, _, nm = k.partition(':'); nm = ya.get(nm, nm) if kd == 'ya' else jn.get(k, nm) if kd == 'jn' else re.sub(r'^.*?\(|\).*$', '', nm) if kd in ('mi', 'lhmi') else nm
        out[k] = {'names': [x for x in (nm, v.get('nm')) if x], 'pnu': v['pnu'], 'codes': [], 'hh': v['hh']}
    for nm, (cds, kapts) in facts.MAP.items():
        cs = kapts if kapts is not None else [raw['sh'].get(c, {}).get('kapt') for c in cds]
        cs = [c for c in cs if c and c not in facts.BAD_KAPT]
        o = out.setdefault('sh:' + nm, {'names': [nm], 'pnu': '', 'codes': []}); o['codes'] = cs
    for key, v in (load('data/fact.json').get('fact') or {}).items():   # update_facts 가 주택정보 검색으로 저절로 이어 준 단지(홍제역 해링턴플레이스 등)
        o = out.get('sh:' + key.split('|')[0]); cs = [byn[n] for n in ((v.get('k') or {}).get('names') or []) if n in byn]
        if o and not o['codes'] and cs: o['codes'] = cs
    # 주차가 SH 카드 값인 장기전세 단지(pk)는 'sh:이름' 열쇠를 같이 씀
    return out, raw['kapt']


def keywords(names):
    ks = [n for n in names if len(n) >= 3][:2]
    for n in names:
        n = re.sub(r'\([^)]*\)', ' ', n); n = re.sub(r'(행복주택|통합공공임대주택|주상복합|아파트|청년주택|[A-Z]?\d*BL)', ' ', n)
        t = [x for x in re.split(r'\s+', n) if len(x) >= 2 and not re.search(r'역$', x)]
        ks += [''.join(t)] + sorted(t, key=len, reverse=True)[:1] + [re.sub(r'^서울', '', t[0]) if t and t[0].startswith('서울') and len(t[0]) > 3 else '']
    seen = []
    for k in ks:
        if len(k) >= 2 and k not in seen: seen.append(k)
    return seen[:5]


def mark(items, mp):
    """㎡당 값을 전용이 아니라 계약면적으로 나눠 올린 단지 표시(bad) — 그대로 곱하면 절반쯤으로 나옴(홍제센트럴아이파크 906세대인데 세대당 150㎡). 카드엔 세대당 평균만 적음"""
    big = {}
    for c in load('data/ya.json')['complexes']:
        n = [float(m.group(1)) for g in ('special', 'general') for r in ((c.get('rows') or {}).get(g) or []) for m in [re.search(r'(\d{2}(?:\.\d+)?)', str(r.get('ty') or ''))] if m]
        if n: big['ya:' + c['code']] = max(max(n) + 1, sum(n) / len(n) * 1.3)   # 평균이 가장 큰 형보다 클 수는 없음(형 번호 15 = 전용 15.9㎡ 같은 차이는 봐줌)
    for k, cs in mp.items():
        for c in cs:
            x = items.get(c)
            if not x: continue
            x.pop('bad', None)
            if x.get('hh') and x.get('ar') and x['ar'] / x['hh'] > (big.get(k, 60) if k.startswith('ya:') else 130): x['bad'] = 1; log('계약면적으로 나눈 듯', x['nm'], round(x['ar'] / x['hh'], 1), '㎡/세대')


def main():
    only = [a for a in sys.argv[1:] if a.strip()]; src.kapt_init(); C, K = cards(); old = load('data/fees.json', {}) or {}
    if only: C = {k: v for k, v in C.items() if k in only}
    none = {} if old.get('rule') != RULE and not only else {k: d for k, d in (old.get('none') or {}).items() if (TODAY - datetime.date.fromisoformat(d)).days < 80 and k not in only}
    items, mp, bjds = {}, {}, {c: x['b'] for c, x in (old.get('items') or {}).items() if x.get('b')}; fail = 0; om = old.get('map') or {}
    for k, o in C.items():
        codes = list(o['codes']) or list(om.get(k) or [])
        for c in codes:   # 코드를 아는 단지: 법정동 코드만 찾으면 됨
            if c in bjds: continue
            nm = (K.get(c) or {}).get('nm') or ''
            try: b = next((x.get('bjdCode') for x in search(re.sub(r'\(.*?\)', '', nm).strip()) if x.get('kaptCode') == c), None) if nm else None
            except Exception as e: b = None; log('찾기 실패', nm, repr(e)[:80])
            bjds[c] = b or (o['pnu'] or '')[:10]
        if not codes and k not in none and o['pnu']:
            bjd, no = lot(o['pnu']); hit = None
            for kw in keywords(o['names']):
                try: rs = search(kw)
                except Exception as e: log('찾기 실패', kw, repr(e)[:80]); fail += 1; continue
                same = [x for x in rs if x.get('bjdCode') == bjd]; me = [norm(n) for n in o['names'] if len(norm(n)) >= 4]
                hit = next((x for x in same if re.search(r'(?:^|\s)' + re.escape(no) + r'\s*$', (x.get('addr') or '').strip())), None) or next((x for x in same if norm(x['kaptName']) in me), None)   # 번지가 다르게 올라온 곳은 이름이 똑같고 같은 동일 때만(신정숲속마을 831 ↔ 1324)
                if hit: break
            if hit: codes = [hit['kaptCode']]; bjds[hit['kaptCode']] = bjd; log('찾음', k[:60], '→', hit['kaptName'], hit['addr'])
            elif not fail: none[k] = TODAY.isoformat()
        got = []
        for c in codes:
            if c not in items:
                try:
                    m, ar = board(c, TODAY.year, bjds.get(c) or '')
                    if len(m) < 10: m0, a0 = board(c, TODAY.year - 1, bjds.get(c) or ''); m = m0 + m; ar = ar or a0
                except Exception as e: log('관리비 실패', c, repr(e)[:90]); m = []
                if not m and c in (old.get('items') or {}): items[c] = old['items'][c]
                elif m: items[c] = {'nm': (K.get(c) or {}).get('nm') or o['names'][0], 'b': bjds.get(c) or '', 'ar': ar, 'hh': (K.get(c) or {}).get('hh') or o.get('hh') or 0, 'm': m[-12:]}
            if c in items: got.append(c)
        if got: mp[k] = got
    if not items: raise SystemExit('하나도 못 받음 — 지난 것을 그대로 둠')
    if only: items = dict(old.get('items') or {}, **items); mp = dict(om, **mp)
    mark(items, mp)
    json.dump({'updated': TODAY.isoformat(), 'source': 'K-apt 공동주택관리정보시스템 월별 관리비(원/㎡) — m: [연월, 공용관리비, 개별사용료] · ar: 나눈 면적(㎡) · hh: 세대수 · b: 법정동', 'rule': RULE if not only else old.get('rule'), 'items': items, 'map': mp, 'none': none}, open(os.path.join(ROOT, 'data/fees.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    log('관리비', len(items), '단지 · 카드', len(mp), '· K-apt 에 없는 카드', len(none))


if __name__ == '__main__':
    main()
