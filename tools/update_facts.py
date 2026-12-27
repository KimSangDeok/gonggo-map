# -*- coding: utf-8 -*-
"""매월 실행: SH 주택정보 + K-apt에서 단지 수치(공가·1년 퇴거·관리비·주차 등)를 다시 받아 data/fact.json 생성."""
import json, re, datetime, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sources as src, facts
html = open('index.html', encoding='utf-8').read()
PLACES = json.loads(re.search(r"var PLACES = (\[.*?\]);\n", html, re.S).group(1))
src.hi_init(); SH = {}
# MAP 에 없는 PLACES 단지는 주택정보 검색으로 biznsCd 를 찾아 자동 매핑(신정숲속마을처럼 나중에 넣은 단지). K-apt 코드는 관리비 응답의 kaptCode 로 따라옴
ALIAS = {'상도 청석채': '청석'}   # 자료마다 이름이 다른 곳(전자팸플릿엔 '청석 거주자우선주차장 복합화사업', 경쟁률표엔 '청석 행복주택 건설사업')
def _norm(x): return re.sub(r'[\s()\[\]_·,.\-~]', '', x or '')
for p in PLACES:
    nm = p['name']
    if nm in facts.MAP: continue
    key = _norm(re.sub(r'\d+(?:~\d+)?단지|\d+(?:,\d+)*단지|지구', '', nm))
    found = []
    addr_kw = _norm(re.sub(r'^서울특별시\s*\S+구\s*', '', p.get('addr') or ''))   # '신정로 110' 처럼 주소로도 찾아짐(주택정보 이름이 '신정4지구 보금자리주택'인 경우)
    for kw in [key, key[:6], key[:4], addr_kw] + ([ALIAS[nm]] if nm in ALIAS else []):
        if len(kw) < 3: continue
        try: res = src.hi_search(kw)
        except Exception as e: src.log('hi_search fail', kw, repr(e)); res = []
        found = [x for x in res if kw in _norm(x['nm'])] or ([x for x in res] if kw == addr_kw else [])
        # 이름이 똑같은 것(괄호 안 주소는 떼고)이 있으면 그것만 — '초행지붕 미아'를 찾으면 미아-2·미아-3 까지 세 곳이 합쳐져 역 거리·형별 자료가 남의 것이었음(2026-12-27)
        same = [x for x in found if _norm(re.sub(r'\([^)]*\)', '', x['nm'])) == _norm(nm)]
        if same: found = same
        if found: break
        time.sleep(0.3)
    if found:
        facts.MAP[nm] = (sorted({x['cd'] for x in found}), None); src.log('auto-mapped', nm, [(x['cd'], x['nm'], x['addr']) for x in found][:6])
    else:
        src.log('no houseinfo match for', nm, 'key', key)
# SH 장기전세 단지(data/jeon.json)도 같은 자료를 받음 — 카드에 준공·공가·관리비·역 거리·사진이 없던 것(2026-12-27 사용자 "몇년식인지 왜안나와")
try: JEON = [x for x in json.load(open('data/jeon.json', encoding='utf-8')).get('items') or [] if x.get('units')]
except Exception as e: JEON = []; src.log('jeon.json 못 읽음', repr(e))
for x in JEON:
    if x['name'] in facts.MAP: continue
    cd = str(x.get('hi') or '')
    if not cd:
        nm = re.sub(r'\([^)]*\)', '', x['name'])
        try: got = {str(r['cd']) for k in (nm, nm.split(' ')[0]) for r in src.hi_search(k) if (x.get('gu') or '-') in str(r.get('addr') or '')}
        except Exception as e: got = set(); src.log('hi_search fail', nm, repr(e))
        cd = got.pop() if len(got) == 1 else ''
    facts.MAP[x['name']] = ([cd] if cd else [], None)
    if not cd: src.log('장기전세 단지를 SH 주택정보에서 못 찾음', x['name'])
cds = sorted({cd for cds, _ in facts.MAP.values() for cd in cds})
for cd in cds:
    try: SH[cd] = src.hi_fetch(cd)
    except Exception as e: src.log('SH houseinfo fail', cd, repr(e))
    time.sleep(0.3)
src.log('SH houseinfo:', len(SH), 'of', len(cds))
facts.SH.update(SH)
codes = set()
for cds_, kapts in facts.MAP.values():
    if kapts is not None: codes.update(kapts)
    else:
        for cd in cds_:
            k = SH.get(cd, {}).get('kapt')
            if k and k not in facts.BAD_KAPT: codes.add(k)
# 주소가 동 단위뿐인 단지(SH 공고에 '마포구 염리동'처럼만 나옴): SH 주택정보 검색 결과 전체와 K-apt 상세 전체를 남겨 도로명주소·좌표로 바로잡음
DONG = {}
for p in PLACES:
    if re.search(r'\d', p.get('addr') or ''): continue
    nm = p['name']; cds_, kapts = facts.MAP.get(nm, ([], None))
    try: res = src.hi_post('/main/selectSearchList.do', {'keyword': re.sub(r'\s', '', nm)})
    except Exception as e: res = {}; src.log('dong search fail', nm, repr(e))
    hits = [x for k in ('result1', 'result2', 'result5') for x in (res.get(k) or []) if str(x.get('biznsCd')) in cds_ or not cds_]
    DONG[nm] = {'addr': p.get('addr'), 'cds': cds_, 'kapts': kapts or [], 'sh': hits[:4]}
    for c in (kapts or []): src.KAPT_FULL[c] = None
    time.sleep(0.3)
K = {}
try:
    src.kapt_init()
    for c in sorted(codes):
        try: K[c] = src.kapt_fetch(c)
        except Exception as e: src.log('K-apt fail', c, repr(e))
        time.sleep(0.3)
except Exception as e:
    src.log('K-apt init fail', repr(e))
src.log('K-apt:', len(K), 'of', len(codes))
facts.load(SH, K)
now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime('%Y-%m-%d %H:%M KST')
F = {facts.fact_key(p): facts.facts_for(p['name'], p.get('m2'), p['kind']) for p in PLACES}   # 열쇠는 화면 factOf 와 같은 모양(39.0 → '39')
for x in JEON:
    for u in x['units']: F[facts.fact_key({'name': x['name'], 'm2': u['m2']})] = facts.facts_for(x['name'], u['m2'], '장기전세')
ok = sum(1 for v in F.values() if v.get('k') or v.get('type') or v.get('types'))
os.makedirs('data', exist_ok=True)
if ok >= 40:   # 수집이 크게 실패한 날은 기존 파일을 덮어쓰지 않음
    json.dump({'updated': now, 'n': ok, 'fact': F, 'log': src.LOG[-30:]}, open('data/fact.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    for nm, v in DONG.items(): v['kapt_full'] = {c: src.KAPT_FULL.get(c) for c in v['kapts']}
    json.dump({'updated': now, 'sh': SH, 'kapt': K, 'dong': DONG}, open('data/raw.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('fact ok', ok)
else:
    print('fact too few', ok); sys.exit(1)
