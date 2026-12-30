# -*- coding: utf-8 -*-
"""건축물대장 자동 수집 — 주차(옥내·옥외 자주식·기계식 대수)·세대/호/가구 수·주용도·사용승인일 → data/parking.json · data/bldtype.json.
2026-12-15 사용자 "그냥 크롤링해서 사진이나 주차 등등 프로그램 못만들어?" — 그때까지 주차·건물 종류는 2026-11-02에 Claude 가
서울시 부동산정보조회(kras.seoul.go.kr)에서 손으로 찾은 값뿐이라, 새로 올라온 LH 매입 집(193호)은 주차가 전부 '모름'이었음.
흐름: 주소 → 주소정보누리집(juso.go.kr) 검색 = 법정동코드·지번 → PNU 19자리 → 서울시 부동산 통합열람 '건축물정보'(총괄표제부·표제부) → 숫자.
- 대상: 전세형(jn:주소 — SH 장기전세·HUG 든든전세) · LH 매입 집(열린 회차, lhmi:주소) · 청년안심 단지(ya:코드) · LH 단지(lh:이름) · SH 매입 1차(mi:주소) — parking.json/bldtype.json 에 없는 것만
- 사람이 손으로 넣은 값(auto 없음)과 손으로 '모름'이라 적은 것(why)은 그대로 둠 · 자동 값은 90일마다 다시 봄
- 주차 0대(기재 누락일 수 있음)·세대 0 은 per 없이(모름) 두고 why 에 적음(손으로 할 때와 같은 규칙)
- 주택+오피스텔 건물은 총호수에 오피스텔이 빠져 있어 층별 용도에서 더함(sd 주택 · of 오피스텔 · hh 합계, 호수를 모르면 ofx) — fill_mixed
- 키(API 인증키) 없이 두 사이트의 공개 화면이 쓰는 요청만, 한 건마다 쉼 · 개인정보 없음.
사용: python tools/bld_reg.py  (수집)  |  python tools/bld_reg.py probe  (응답 모양 확인 → data/debug/)"""
import os, sys, re, json, time, html, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
DBG = os.path.join(DATA, 'debug')
KST = datetime.timezone(datetime.timedelta(hours=9))
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36'
KRAS = 'https://kras.seoul.go.kr/land_info/info/baseInfo/baseInfo.do'
JUSO = 'https://www.juso.go.kr/api/solr/solrKeywordSearch'
REDO_DAYS = 90
VER = 2                # 자동 값 형식 — 다르면 다시 찾음(2 = 층별 호수 floor·가구 fm 표시)
MAX_NEW = 150          # 한 번에 새로 찾는 곳 상한(사이트에 부담 안 주게)
BUDGET = 22 * 60       # 한 번 돌 때 쓰는 시간 상한(초) — 워크플로 30분 안에 저장까지 끝나게, 남은 곳은 다음 번에


def log(*a): print(*a, flush=True)
def today(): return datetime.datetime.now(KST).strftime('%Y-%m-%d')


def sess():
    s = requests.Session(); s.headers.update({'User-Agent': UA, 'Accept-Language': 'ko-KR,ko;q=0.9'}); return s


# ---------- 주소 → PNU (주소정보누리집 검색) ----------
def kw_of(addr):
    """공고 주소 → 검색어(구 + 도로명 + 건물번호, 또는 구 + 동 + 지번). 건물 이름·괄호는 뺌"""
    a = re.sub(r'\s+', ' ', str(addr or '')).strip()
    a = re.sub(r'^서울(?:특별시|시)?\s*', '서울특별시 ', a)
    m = re.match(r'(서울특별시 \S+구) (\S+(?:로|길))\s+(\d+(?:-\d+)?)', a) or re.match(r'(서울특별시 \S+구) (\S*?\d*(?:로|길))(\d+(?:-\d+)?)(?!\d*(?:로|길))', a)   # '양재대로95길 36-9' = 도로명 '양재대로95길' + 건물번호 '36-9'
    if m: return f'{m.group(1)} {m.group(2)} {m.group(3)}', 'road', m.group(3)
    m = re.match(r'(서울특별시 \S+구) (\S+?(?:동\d*가?|가))\s*(산\s*)?(\d+(?:-\d+)?)', a)
    if m: return f'{m.group(1)} {m.group(2)} {(m.group(3) or "").strip()}{m.group(4)}', 'jibun', m.group(4)
    return a, '?', ''


GEO_F = os.path.join(DATA, 'bld_geo.json')   # 주소 검색 결과 캐시(같은 주소를 매번 다시 묻지 않게)
GEO = json.load(open(GEO_F, encoding='utf-8')) if os.path.exists(GEO_F) else {}


def juso(s, kw):
    if kw in GEO: return GEO[kw]
    last = None
    for wait in (0, 8, 25):
        time.sleep(wait)
        try:
            res = _juso(s, kw)
            GEO[kw] = [{k: x.get(k) for k in ('admCd', 'lndnMaSn', 'lndnSbSn', 'mtYn', 'bdMaSn', 'bdSbSn', 'schKorJibunNm', 'schKorRoadNm', 'bdNm')} for x in res]
            return GEO[kw]
        except Exception as e: last = e
    raise last


def _juso(s, kw):
    body = {'keyword': kw, 'strSearchType': 'HSTRY', 'strFirstSort': 'none', 'strAblYn': 'N', 'strAotYn': 'N', 'strSynnYn': None, 'strHstryYn': 'Y',
            'reqFrom': 'RN_SEARCH_KOR_MAP', 'checkMoblieYn': 'N', 'strFunctionName': 'Y', 'pageTotal': None, 'pageable': {'page': 0, 'size': 10}}
    r = s.post(JUSO, json=body, timeout=(12, 30), headers={'Referer': 'https://www.juso.go.kr/map', 'Origin': 'https://www.juso.go.kr', 'Accept': 'application/json, text/plain, */*'})
    r.raise_for_status()
    return ((r.json() or {}).get('results') or {}).get('content') or []


def pick(res, how, num):
    """검색 결과 중 번호가 맞는 것 — 도로명이면 건물번호(본번-부번), 지번이면 지번"""
    if not res: return None
    a, _, b = num.partition('-'); a = int(a) if a.isdigit() else None; b = int(b) if b.isdigit() else 0
    for x in res:
        if how == 'road' and a is not None and x.get('bdMaSn') == a and int(x.get('bdSbSn') or 0) == b: return x
        if how == 'jibun' and a is not None and x.get('lndnMaSn') == a and int(x.get('lndnSbSn') or 0) == b: return x
    return res[0] if len(res) == 1 else None


def pnu_of(x):
    if not x or not x.get('admCd') or x.get('lndnMaSn') is None: return None
    mt = '2' if str(x.get('mtYn') or '') in ('1', '산', 'Y') else '1'
    return f"{x['admCd']}{mt}{int(x['lndnMaSn']):04d}{int(x.get('lndnSbSn') or 0):04d}"


BJD_F = os.path.join(DATA, 'bjd_seoul.json')   # 서울 법정동코드(구·동 이름 → 10자리) — kras 지번 검색 화면의 구·동 목록에서 한 번 받아 둠


def bjd_table(s):
    if os.path.exists(BJD_F):
        j = json.load(open(BJD_F, encoding='utf-8'))
        if j.get('dong'): return j['dong']
    url = 'https://kras.seoul.go.kr/land_info/common/landCode.do?service=selectLandCodeComboBox&searchKey={}&code={}'
    opts = lambda h: [(v, re.sub(r'\s+', '', html.unescape(n))) for v, n in re.findall(r'<option[^>]*value="?(\d+)"?[^>]*>([^<]+)</option>', h)]
    r = s.post(url.format('11', '0'), timeout=30, headers={'Referer': KRAS}); r.encoding = 'euc-kr'
    gus = opts(r.text); dong = {}
    for gv, gn in gus:
        time.sleep(0.5); r = s.post(url.format(gv, '1'), timeout=30, headers={'Referer': KRAS}); r.encoding = 'euc-kr'
        for dv, dn in opts(r.text):
            code = dv if len(dv) == 10 else (gv + dv)[-10:] if len(gv + dv) >= 10 else (gv.ljust(5, '0')[:5] + dv.rjust(5, '0'))
            dong[gn + ' ' + dn] = code
    json.dump({'updated': today(), 'source': 'kras.seoul.go.kr 지번 검색 화면 구·동 목록(landCode.do)', 'gu': gus, 'dong': dong}, open(BJD_F, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return dong


def jibun_of(addr):
    """주소에 든 지번: '(성내동 404-10)' 또는 '서울 성동구 마장동 783-5' → (구, 동, 산여부, 본번, 부번)"""
    a = re.sub(r'\s+', ' ', str(addr or ''))
    g = re.search(r'(\S+구)\s', a); g = g.group(1) if g else ''
    m = re.search(r'\((\S+?(?:동\d*가?|가))\s*(산\s*)?(\d+)(?:-(\d+))?\s*(?:번지)?\)', a) or re.search(r'\S+구\s+(\S+?(?:동\d*가?|가))\s*(산\s*)?(\d+)(?:-(\d+))?(?:\s|$)', a)
    if not (g and m): return None
    return g, m.group(1), bool(m.group(2)), int(m.group(3)), int(m.group(4) or 0)


# ---------- 서울시 부동산 통합열람(kras) ----------
def kras_open(s):
    for i in range(4):   # 접속이 늦어 통째로 실패하던 것(2026-12-27 ConnectTimeout) → 잠깐 쉬고 다시
        try: r = s.get(KRAS, timeout=30); r.raise_for_status(); break
        except Exception as e:
            if i == 3: raise
            print('일사편리 접속 실패', i + 1, repr(e)[:120]); time.sleep(20 * (i + 1))
    r.encoding = 'euc-kr'
    m = re.search(r'name="_csrf" value="([^"]+)"', r.text)
    s.cookies.set('landuse', 'landuse', domain='kras.seoul.go.kr', path='/land_info/info/baseInfo/')   # 페이지 스크립트가 검색 때 심는 쿠키
    return m.group(1) if m else ''


def kras_list(s, csrf, pnu):
    url = f'{KRAS}?service=baseInfo&landcode={pnu}&gblDivName=bldInfo&scale=0&gyujae=0&label_type=false'
    bo, bu = str(int(pnu[11:15])), str(int(pnu[15:19]))
    data = {'sidonm': '서울특별시', 'sggnm': '', 'umdnm': '', 'rinm': '', 'bobn': bo, 'bubn': bu, '_csrf': csrf, 'selectLandType_': pnu[10], 'textfield': bo, 'textfield2': bu}
    r = s.post(url, data={k: v.encode('euc-kr') for k, v in data.items()}, timeout=40, headers={'Referer': KRAS, 'Origin': 'https://kras.seoul.go.kr'})
    r.encoding = 'euc-kr'; return r.text


def cells(tr):
    out = {}
    for h, v in re.findall(r'<td[^>]*headers="(\w+)"[^>]*>(.*?)</td>', tr, re.S):
        out[h] = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', v))).strip()
    return out


def parse_list(h):
    rows, seen = [], set()
    for tr in re.findall(r'<tr[^>]*getTitleInfo\([^)]*\)[^>]*>.*?</tr>', h, re.S):
        m = re.search(r"getTitleInfo\('(\d+)'\s*,\s*'(\d*)'\s*,\s*'(\d)'\)", tr)
        if not m or m.group(1) + m.group(3) in seen: continue
        seen.add(m.group(1) + m.group(3)); c = cells(tr)
        rows.append({'pk': m.group(1), 'up': m.group(2), 'kind': m.group(3), 'kname': c.get('regstrKindNm', ''), 'plat': c.get('platNm', ''), 'nm': c.get('bldNm', ''),
                     'dong': c.get('dongNm', ''), 'use': c.get('purpsNm', ''), 'area': c.get('totarea', '')})
    return rows


def kras_title(s, pnu, row):
    svc = 'bldRecapTitle' if row['kind'] == '1' else 'bldTitle'
    url = f"{KRAS}?service={svc}&mgmBldrgstPk={row['pk']}" + ('&regstrKindCd=1' if svc == 'bldRecapTitle' else '') + f'&landcode={pnu}'
    r = s.post(url, timeout=40, headers={'Referer': KRAS, 'X-Requested-With': 'XMLHttpRequest'}); r.encoding = 'euc-kr'; return r.text


HOUSING = re.compile(r'주택|아파트|오피스텔|기숙사|도시형|다세대|연립')   # '단지형다세대(2세대)'처럼 '주택' 글자가 없는 칸도(휴먼에코빌4차 — 종류가 '모름'이던 까닭)


def flat(h):
    h = re.sub(r'<script.*?</script>|<style.*?</style>', ' ', h, flags=re.S)
    t = html.unescape(re.sub(r'<[^>]+>', ' | ', h)); t = re.sub(r'\s*\|\s*(?:\|\s*)+', ' | ', t); return re.sub(r'\s+', ' ', t)


def num(x):
    try: return int(float(str(x).replace(',', '')))
    except Exception: return None


def fl_units(f):
    """층별 용도 한 칸의 집 수 — '오피스텔(4실)'뿐 아니라 괄호 없는 '오피스텔4호'도(2026-12-30 화곡동 서호가: 31호인데 '세대수 모름'이었음). '101호' 같은 호실 번호는 안 셈"""
    m = re.findall(r'(\d+)\s*(실|세대|호|가구)(?=\s*(?:[),/·\]]|-|$))', f)[-1:]
    return int(m[0][0]) if m and (m[0][1] != '호' or int(m[0][0]) <= 60) else 0


def parse_title(h):
    t = flat(h); o = {}
    m = re.search(r'총호수 \| ([\d,]*) \| 세대\.호/ \| ([\d,]*) \| 가구', t)
    if m: o['ho'], o['ga'] = num(m.group(1)) or 0, num(m.group(2)) or 0
    for k, lab in (('in_m', '옥내기계식'), ('in_s', '옥내자주식'), ('out_m', '옥외기계식'), ('out_s', '옥외자주식')):
        m = re.search(lab + r' \| ([\d,]*) \| 대', t); o[k] = num(m.group(1)) if m and m.group(1) else 0
    o['park_found'] = bool(re.search(r'옥내기계식 \| [\d,]* \| 대', t))
    m = re.search(r'주용도 \| (.*?) \| 주구조', t); o['use'] = m.group(1).strip() if m else ''
    m = re.search(r'명칭 및 번호 \| (.*?) \| 건축면적', t); o['nm'] = m.group(1).strip() if m and '|' not in m.group(1) else ''
    m = re.search(r'사용승인일자 \| ([\d.]+)', t); o['appr'] = m.group(1).strip('.') if m else ''
    o['floors'] = [u.strip() for u in re.findall(r'(?:지상|지하|옥탑)\([^)]*\) \| [^|]+ \| [^|]+ \| ([^|]+) \| [\d.,]+', t)]
    o['units_fl'] = sum(fl_units(f) for f in o['floors'] if HOUSING.search(f))
    m = re.search(r'승강기 \| 승용 \| ([\d,]*) \| 대 \| 비상용 \| ([\d,]*) \| 대', t)
    if m: o['lift'] = (num(m.group(1)) or 0) + (num(m.group(2)) or 0)
    return o


def bt_from_text(s):
    """사이트 btFromText 와 같은 규칙(index.html) — 오피스텔 > 도시형 > 다세대 > 다가구 > 연립 > 기숙사 > 아파트. '단지형 다세대·단지형 연립'은 도시형생활주택의 종류(주택법 시행령 제10조)"""
    t = []
    for x in re.split(r'[·,/]|및', str(s or '')):   # '오피스텔 및 도시형생활주택'이 오피스텔 하나로만 잡히던 것(2026-12-27)
        k = 'opst' if '오피스텔' in x else 'dosi' if '도시형' in x or '단지형' in x else 'dase' if '다세대' in x else 'dagu' if '다가구' in x else 'yeon' if '연립' in x else 'gisuk' if '기숙사' in x else 'apt' if '아파트' in x else ''
        if k and k not in t: t.append(k)
    return t


def home_floors(fl):   # 층별 용도 가운데 집이 있는 층 수('공동주택(계단실)' 같은 칸은 빼고)
    return sum(1 for f in fl or [] if re.search(r'공동주택|청년주택', f) and not re.search(r'계단|기계|전기|주차|관리|시설|휀룸', f))


def lookup(s, csrf, addr, bjd=None):
    pnu, x = None, {}
    jb = jibun_of(addr)
    if jb and bjd:
        code = bjd.get(jb[0] + ' ' + jb[1])
        if code: pnu = f"{code}{'2' if jb[2] else '1'}{jb[3]:04d}{jb[4]:04d}"; x = {'schKorJibunNm': f'서울특별시 {jb[0]} {jb[1]} {"산 " if jb[2] else ""}{jb[3]}' + (f'-{jb[4]}' if jb[4] else '')}
    rows = []
    if pnu:
        rows = parse_list(kras_list(s, csrf, pnu)); time.sleep(1.0)
    if not rows:   # 지번이 없거나, 공고 지번으로 대장이 안 나옴(여러 필지를 합친 건물은 대표 지번이 다름) → 주소정보누리집의 대표 지번
        kw, how, n = kw_of(addr)
        if how == '?': return None, f'주소 모양을 못 읽음: {addr}'
        res = juso(s, kw); time.sleep(0.6)
        x2 = pick(res, how, n) or {}; p2 = pnu_of(x2)
        if not p2: return None, (f'공고 지번(PNU {pnu})으로 대장이 안 나오고 ' if pnu else '') + f'주소정보누리집에서 "{kw}"를 못 찾음(결과 {len(res)}건)'
        if p2 != pnu:
            pnu, x = p2, x2; rows = parse_list(kras_list(s, csrf, pnu)); time.sleep(1.0)
    if not rows: return None, f'건축물대장 목록 없음(PNU {pnu}, {x.get("schKorJibunNm", "").strip()})'
    recap = [r for r in rows if r['kind'] == '1']; titles = [r for r in rows if r['kind'] != '1']
    use_rows = recap[:1] if recap else titles[:12]
    T = []
    for r in use_rows:
        T.append(parse_title(kras_title(s, pnu, r))); time.sleep(1.0)
    floors = []; hfl = 0   # hfl = 집이 있는 층수(가장 높은 동)
    if not recap or not any(bt_from_text(r['use']) for r in rows):   # 주용도에 세부 종류가 없으면 표제부 층별 용도까지
        T2 = []
        for r in (titles if recap else [])[:6]: T2.append(parse_title(kras_title(s, pnu, r))); time.sleep(1.0)
        for t in T2 + T: floors += t.get('floors') or []; hfl = max(hfl, home_floors(t.get('floors')))
    tot = {'in_m': 0, 'in_s': 0, 'out_m': 0, 'out_s': 0, 'ho': 0, 'ga': 0}; by_floor = False
    for t in T:
        for k in tot: tot[k] += t.get(k) or 0
        if not (t.get('ho') or t.get('ga')) and t.get('units_fl'): tot['ho'] += t['units_fl']; by_floor = True   # 총호수 0 = 집합건물(호수는 전유부) → 층별 용도의 (N실)
    if recap and not (tot['ho'] or tot['ga']):   # 총괄표제부엔 층별 용도가 없음 → 동마다 표제부를 열어 셈(2026-12-30 라르플레이스1단지: 두 동 144호인데 '세대수 모름'이었음)
        for r in titles[:12]: t = parse_title(kras_title(s, pnu, r)); time.sleep(1.0); tot['ho'] += (t.get('ho') or 0) + (t.get('ga') or 0) or t.get('units_fl') or 0; by_floor = True
    uses = [t.get('use') for t in T if t.get('use')] or [r['use'] for r in use_rows if r['use']]
    use = ' / '.join(dict.fromkeys(uses))
    t_all = tot['in_m'] + tot['in_s'] + tot['out_m'] + tot['out_s']; mech = tot['in_m'] + tot['out_m']; hh = tot['ho'] + tot['ga']
    nonh = sorted({r['use'] for r in rows if r['use'] and not HOUSING.search(r['use'])})
    nm = next((t.get('nm') for t in T if t.get('nm')), '') or next((r['nm'] for r in rows if r['nm']), '')
    appr = next((t.get('appr') for t in T if t.get('appr')), '')
    return {'pnu': pnu, 'jibun': (x.get('schKorJibunNm') or '').strip(), 'nm': nm, 'src': 'recap' if recap else 'title', 'n': len(rows), 'use': use,
            'floors': sorted(set(f for f in floors if HOUSING.search(f)))[:6], 't': t_all, 'mech': mech, 'hh': hh, 'appr': appr, 'mixed': '·'.join(nonh),
            'lift': sum(t.get('lift') or 0 for t in T) if any('lift' in t for t in T) else None, 'park_found': any(t.get('park_found') for t in T),
            'floor': by_floor, 'fm': tot['ho'] == 0 and tot['ga'] > 0, 'hfl': hfl}, ''


# ---------- 대상 ----------
def targets():
    T = {}; d = today()
    lh = json.load(open(os.path.join(DATA, 'lh.json'), encoding='utf-8'))
    for it in lh.get('items', []):
        shut = re.search(r'마감|종료|완료', it.get('status') or '') or (it.get('deadline') and it['deadline'] < d)
        if not shut:
            for h in it.get('houses') or []:
                if h.get('addr'): T.setdefault('lhmi:' + h['addr'], {'addr': h['addr'], 'name': h.get('grp') or ''})
        for c in it.get('complexes') or []:
            if c.get('name') and c.get('addr'): T.setdefault('lh:' + c['name'], {'addr': c['addr'], 'name': c['name'], 'hh': num(c.get('hh')) or 0})
    ya = json.load(open(os.path.join(DATA, 'ya.json'), encoding='utf-8'))
    for c in ya.get('complexes') or []:
        if c.get('code') and c.get('addr'): T.setdefault('ya:' + str(c['code']), {'addr': c['addr'], 'name': c.get('name') or ''})
    try:   # SH 청년안심(공공임대) 공고문의 지번 — 서울시 단지정보 도로명으로 찾은 대표 지번에 대장이 없을 때 씀(강변 스카이타워: 도로명 → 587-5, 대장은 587-6. 2026-12-28)
        for r in json.load(open(os.path.join(DATA, 'ya_round.json'), encoding='utf-8'))['rows']:
            if r.get('c') and r.get('lot') and 'ya:' + r['c'] in T: T['ya:' + r['c']]['alt'] = '서울특별시 ' + r['lot']
    except Exception as e: log('ya_round 못 읽음', repr(e)[:80])
    # SH 행복주택 단지표(index.html PLACES) — 새 회차 단지를 넣으면 주차·건물 종류도 따라오게(2026-12-23 3차). 주소에 번지가 있는 곳만
    m = re.search(r"var PLACES = (\[.*?\]);\n", open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read(), re.S)
    for p in (json.loads(m.group(1)) if m else []):
        if p.get('kind') == '행복주택' and re.search(r'\d', p.get('addr') or ''): T.setdefault('sh:' + p['name'], {'addr': p['addr'], 'name': p['name']})
    # 월세 없는 전세(2026-12-25): SH 장기전세 단지(data/jeon.json) · HUG 든든전세 모집 중인 서울 집의 건물(data/etc.json) — 8평↑·3억 이하 집이 있는 곳만 · 큰 집부터(한 번에 150곳까지라 10평↑이 먼저 채워지게, 2026-12-30)
    for f, get in (('jeon.json', lambda j: [(x.get('addr'), x.get('name'), x.get('pk')) for x in j.get('items') or []]),
                   ('etc.json', lambda j: [(h.get('base'), h.get('bname'), '') for h in sorted(j.get('hug_houses') or [], key=lambda h: -(h.get('m2') or 0)) if (h.get('m2') or 0) >= 26.45 and 0 < (h.get('dep') or 0) <= 300_000_000])):
        try: rows = get(json.load(open(os.path.join(DATA, f), encoding='utf-8')))
        except Exception: rows = []
        for a, n, pk in rows:
            if a and not pk: T.setdefault('jn:' + a, {'addr': a, 'name': n or ''})
    mi = json.load(open(os.path.join(DATA, 'mi_notice.json'), encoding='utf-8'))
    for g in mi.get('groups') or []:
        if g.get('addr'): T.setdefault('mi:' + g['addr'], {'addr': g['addr'], 'name': g.get('name') or ''})
    try:   # 접수 전·중인 새 회차(tools/mi_round.py) — 지도에 올라가는 집(호실이 전부 8평 이상인 주택형이 있는 건물)만
        for g in json.load(open(os.path.join(DATA, 'mi_round.json'), encoding='utf-8'))['groups']:
            if g.get('addr') and g.get('sex') != '여성' and all(m >= 26.4 for m in g['m2s']): T.setdefault('mi:' + g['addr'], {'addr': g['addr'], 'name': g.get('name') or ''})
    except FileNotFoundError: pass
    try:   # SH 특화형 매입임대(접수 일정 있는 공고의 집)
        for n in json.load(open(os.path.join(DATA, 'mi_special.json'), encoding='utf-8')).get('notices') or []:
            for u in n.get('units') or []:
                if u.get('addr'): T.setdefault('mi:' + u['addr'], {'addr': u['addr'], 'name': u.get('name') or ''})
    except Exception as e: log('특화형 목록 못 읽음', repr(e)[:80])
    return T


def fill_appr(s, csrf, PI, tried, t0, save):
    """사용승인일(appr)만 비어 있는 곳 — PNU 로 대장을 바로 열어 그 칸만 채움(주차·세대 값은 그대로). 손으로 넣은 값(2026-11-02)엔 사용승인일이 없어서 '몇 년식'이 안 나오던 것(사용자 2026-12-27 "몇년식인지 왜안나와")"""
    order = {'jn': 0, 'lhmi': 1, 'mi': 2, 'lh': 3, 'ya': 4, 'sh': 5}; d = today(); ok = no = 0
    def due(k):
        a = tried.get(k)
        try: return not a or (datetime.date.fromisoformat(d) - datetime.date.fromisoformat(a)).days >= REDO_DAYS
        except Exception: return True
    todo = sorted((k for k, v in PI.items() if v.get('pnu') and not v.get('appr') and due(k)), key=lambda k: order.get(k.split(':')[0], 9))
    log(f'사용승인일 비어 있는 곳 {len(todo)}')
    for i, k in enumerate(todo):
        if time.time() - t0 > BUDGET: log(f'  시간 상한 — 남은 {len(todo) - i}곳은 다음 번에'); break
        if i and i % 20 == 0: save()
        v = PI[k]
        try:
            rows = parse_list(kras_list(s, csrf, v['pnu'])); time.sleep(0.8)
            recap = [r for r in rows if r['kind'] == '1']; titles = [r for r in rows if r['kind'] != '1']
            nm = re.sub(r'\s', '', v.get('nm') or '')
            titles.sort(key=lambda r: (0 if nm and nm in re.sub(r'\s', '', r['nm'] + r['dong']) else 1, 0 if HOUSING.search(r['use'] or '') else 1))
            appr = ''
            for r in recap[:1] + titles[:3]:
                appr = parse_title(kras_title(s, v['pnu'], r)).get('appr') or ''; time.sleep(0.8)
                if appr: break
        except Exception as e:
            log('  사용승인일 fail', k[:50], repr(e)[:100])
            try: csrf = kras_open(s)
            except Exception: pass
            continue
        tried[k] = d
        if appr: v['appr'] = appr; ok += 1
        else: no += 1; log('  사용승인일 없음', k[:60], f'(대장 {len(rows)}줄)')
    log(f'사용승인일: 채움 {ok} · 대장에 없음 {no}')


# ---------- 주택 + 오피스텔이 한 건물 ----------
# 대장 '총호수'는 그런 건물에서 주택 세대만 적고 오피스텔 호수를 뺌 → 세대당 주차가 부풀려짐(목동 솔리스타 40면 ÷ 18 = 2.22대로 나왔는데 실제 74집이라 0.54대, SH 팸플릿 '총 74세대' — 2026-12-27 전체 대조)
# → 층별 용도의 '오피스텔-4호' 를 더함. 층별 용도에 호수가 없으면 모름으로
# 대장엔 주차 0면인데 공고문에 '주차장 없음'이라 적힌 곳 → '모름'이 아니라 '주차장 없음'
NO_PARK = {'ya:20000610': '민간임대 공고문(서울시 게시판 2026.12) 3쪽 "본 건물은 주차장이 없으므로 주차가 불가능하며, 별도의 외부 주차장도 제공되지 않습니다"'}
OF_HAND = {'jn:서울특별시 성동구 청계천로 474': (28, 'SH 전자팸플릿(왕십리 주상복합) 5쪽 동호수표'),
           'jn:서울특별시 동대문구 답십리로 27': (528, '머니투데이방송 2020.4.8 분양 보도(오피스텔 총 528실)')}   # 층별 용도에 호수가 없는 곳을 다른 공식 자료로 센 것


# 대장에 호수가 아예 없는 오피스텔(층별 용도에 '오피스텔'뿐): HUG 배치도의 한 층 집 수 × 대장의 오피스텔 층수 — 2026-12-30 그림을 보고 셈
HH_HAND = {'jn:서울특별시 강서구 화곡동 935-15': (90, 'HUG 배치도 9층이 6집 × 대장 오피스텔 15개 층으로 어림한'),
           'jn:서울특별시 강서구 화곡동 981-3': (68, 'HUG 배치도 16층이 4집 × 대장 오피스텔 17개 층으로 어림한'),
           'jn:서울특별시 금천구 시흥동 888-14': (110, 'HUG 배치도 3층이 11집 × 대장 오피스텔 10개 층으로 어림한'),
           'jn:서울특별시 강서구 화곡동 24-42': (60, 'HUG 배치도 6층이 6집 × 대장 오피스텔 10개 층으로 어림한'),
           'jn:서울특별시 관악구 신림동 1474-15': (77, 'HUG 배치도 9층이 7집 × 대장 오피스텔 11개 층으로 어림한')}


def no_park(PI, PW):
    for k, w in NO_PARK.items():
        if PI.get(k) and not PI[k].get('t'): PI[k].update(per=0, none=w); PW.pop(k, None)


def mixed_use(b):   # b = bldtype.json 한 곳(주용도 raw · 층별 용도 flo). '업무시설'만 적힌 곳도 층별 용도를 봐야 오피스텔인지 앎(공공업무시설은 아님)
    raw = str((b or {}).get('raw') or ''); x = raw + ' ' + str((b or {}).get('flo') or '')
    return bool(('오피스텔' in x or re.search(r'(?<!공공)업무시설', raw)) and HOUSING.search(x.replace('오피스텔', '')))


def hug_opst():
    """HUG 가 '오피스텔(주거용)'으로 올린 집이 있는 건물 — 대장에 '업무시설(3호)'로만 적혀 있어도 그 업무시설은 오피스텔"""
    try: return {'jn:' + h['base'] for h in json.load(open(os.path.join(DATA, 'etc.json'), encoding='utf-8')).get('hug_houses') or [] if '오피스텔' in (h.get('kind') or '')}
    except Exception: return set()


def count_mixed(use, floors, opst=False):
    """→ (오피스텔 호수 · 오피스텔이 아예 없으면 0 · 있는데 호수를 모르면 None, 주택 세대수 합 또는 0)"""
    of = hs = miss = 0
    for f in floors:
        u = re.search(r'업무시설\s*\(\s*(\d+)\s*(?:호|실)\s*\)', f) if opst and '오피스텔' not in f else None
        if u:   # '아파트(6세대)및업무시설(3호)' — 2026-12-30 남광아파트: 오피스텔 42호를 빼먹고 '84세대·주차 1.23대'라고 적었음(실제 126집·0.82대)
            h = re.search(r'(\d+)\s*세대', f); of += int(u.group(1)); hs += int(h.group(1)) if h else 0; continue
        if '오피스텔' in f or ('오피스텔(주거용)' in use and re.search(r'\d+\s*호\s*\(주거용\)', f)):
            m = re.search(r'오피스텔[^\d]{0,9}(\d+)\s*(?:호|실)', f) or re.search(r'(\d+)\s*호\s*\(주거용\)', f)
            if m: of += int(m.group(1))
            elif re.fullmatch(r'\s*(?:업무시설\s*\(\s*)?(?:주거용\s*)?오피스텔(?:\s*\(주거용\))?\s*\)?\s*', f): miss += 1
        elif HOUSING.search(f):
            m = re.search(r'(\d+)\s*(?:세대|호|실)', f); hs += int(m.group(1)) if m else 0
    if not of and not miss:
        m = re.search(r'오피스텔\s*(?:\(|[-_:])\s*(\d+)\s*(?:호|실|\))', use); of = int(m.group(1)) if m else 0
    if miss or (not of and any('오피스텔' in f for f in floors + [use])): return None, hs
    return of, hs


def guess_of(sd, floors):
    """오피스텔 칸에 호수가 없는 건물의 어림 — 주택 층마다 집 수가 똑같이 떨어지면(예: 29세대 = 3집 × 9개 층 + 섞인 층 2) 오피스텔 층도 같은 수로. → (호수, 까닭) 또는 (None, '')
    2026-12-30 발산역 에스엠파크뷰: '29세대'로 보여 50세대 필터에 걸렸는데 오피스텔 7개 층이 빠진 값(배치도의 한 층 3집과 맞음)"""
    F = [f for f in floors if not re.search(r'계단|기계|전기|주차|통신|저수|방재|복도|정화|화장실|관리|경비|펌프|창고|제외|MDF|중수도|빗물|ELEV', f)]
    hs = lambda f: HOUSING.search(f.replace('오피스텔', '')); n = lambda f: sum(int(x) for x in re.findall(r'(\d+)\s*(?:세대|가구)', f)[-1:])
    home, both, of = [f for f in F if '오피스텔' not in f and hs(f)], [f for f in F if '오피스텔' in f and hs(f)], [f for f in F if '오피스텔' in f and not hs(f)]
    hn = [f for f in home if n(f)]
    if len(hn) >= 2 and sum(n(f) for f in hn + both) == sd: home = hn   # 집 수가 적힌 층만으로 총세대수가 맞으면 나머지 칸(기계실 등)은 집이 아님
    if len(home) < 2 or not of or any(re.search(r'\d+\s*(?:호|실)', f) for f in of): return None, ''
    per = (sd - sum(n(f) for f in both)) / len(home)
    if per < 1 or per > 30 or abs(per - round(per)) > 0.01: return None, ''
    per = round(per); return per * len(of) + sum(max(0, per - n(f)) for f in both if n(f)), f'층별 용도로 어림한(오피스텔 칸에 호수가 없음 → 주택 층마다 {per}집 × 오피스텔 {len(of)}개 층' + (' + 섞인 층' if both else '') + ')'


def fill_mixed(s, csrf, PI, BI, PW, t0):
    todo = [k for k, v in PI.items() if v.get('pnu') and v.get('hh') and v.get('of') is None and v.get('ofx') != 3 and mixed_use(BI.get(k))]   # ofx: 3 = 지금 방식으로 어림해 봤는데 안 떨어짐(그 밖의 값 = 예전 방식 → 한 번 더)
    ho = hug_opst(); todo += [k for k, v in PI.items() if k in ho and v.get('of') == 0 and v.get('pnu') and v.get('hh') and k not in todo and not v.get('of2')]   # of 0 = '업무시설(사무실)뿐'이라 본 곳인데 HUG 는 오피스텔로 올림 → 한 번 더
    log(f'주택+오피스텔 건물(오피스텔 호수 더할 곳) {len(todo)}')
    for k in todo:
        if time.time() - t0 > BUDGET: log('  시간 상한 — 다음 번에'); break
        v = PI[k]; use = BI[k].get('raw') or ''; why = '건축물대장 층별 용도'
        if k in OF_HAND: of, hs, why = OF_HAND[k][0], 0, OF_HAND[k][1]
        else:
            try:
                rows = parse_list(kras_list(s, csrf, v['pnu'])); time.sleep(0.8); fl = []
                for r in [r for r in rows if r['kind'] != '1'][:12]: fl += parse_title(kras_title(s, v['pnu'], r)).get('floors') or []; time.sleep(0.8)
            except Exception as e: log('  실패', k[:50], repr(e)[:100]); continue
            if not fl: log('  층별 용도 없음', k[:60]); continue
            of, hs = count_mixed(use, fl, k in ho); b = BI[k]; ty = [x for f in fl if re.search(r'\d+\s*(?:세대|호|실)', f) for x in bt_from_text(f)]   # 주용도에 안 적힌 종류(공동주택 → 도시형)도 층별 용도에서
            if b.get('auto'): b['t'] = list(dict.fromkeys((b.get('t') or []) + ty))
        sd = v['hh']
        if of is None:
            of, w = guess_of(sd, fl)
            if of: hs, why = 0, w; v['ofe'] = True; v.pop('ofx', None); PW.pop(k, None)
        if of == 0: v['of'] = 0; v['of2'] = 1; log('  오피스텔 없음(업무시설 = 사무실 등)', k[:60]); continue
        if of and hs and hs + of == sd: v['sd'], v['of'] = hs, of   # 총호수가 이미 둘을 합친 수
        elif of: v['sd'], v['of'], v['hh'] = sd, of, sd + of
        else:
            v['ofx'] = 3; v['per'] = None
            PW[k] = f"[자동] 주차 {v['t']}면을 주택 {sd}세대와 오피스텔이 같이 쓰는데 건축물대장에 오피스텔 호수가 안 적혀 있음 → 세대당 {v['t'] / sd:.2f}대보다 적음(정확한 값은 모름)" if v.get('t') else '[자동] 건축물대장 주차 대수가 0으로 적혀 있음'
            log('  오피스텔 호수 모름', k[:60], sd); continue
        v['ofs'] = why; v['per'] = round(v['t'] / v['hh'], 3) if v.get('t') else None
        log(f"  {k[:60]} → 주택 {v['sd']} + 오피스텔 {v['of']} = {v['hh']} · 세대당 {v['per']}")


def juso_type(why, hh):
    """대장은 아직 없는데 도로명주소에 건물 이름이 'OO아파트'로 등록된 큰 단지 → 아파트. 300세대 이상만(도시형생활주택은 300세대 미만이라 이름만 아파트인 것과 안 섞임) — 2026-12-28 LH 수서 1·2단지가 '건물 종류 모름'이라 종류 필터에서 빠지던 것"""
    w = re.sub(r'\s*\(\d{4}-\d{2}-\d{2}\)\s*$', '', str(why or '').split(' · 공고문 지번')[0])
    m = re.search(r'건축물대장 목록 없음\(PNU (\d{19}), (\S+ \S+ \S+\s+(?:산\s*)?[\d-]+)\s+(.+)\)$', w)
    return {'pnu': m.group(1), 'nm': m.group(3).strip(), 't': ['apt'], 's': 'juso', 'raw': m.group(3).strip(), 'hh': hh} if m and '아파트' in m.group(3) and (hh or 0) >= 300 else None


def stale(v):
    a = (v or {}).get('auto')
    if not a: return False
    if v.get('v') != VER: return True
    try: return (datetime.date.fromisoformat(today()) - datetime.date.fromisoformat(a)).days >= REDO_DAYS
    except Exception: return True


def juso_all():   # python tools/bld_reg.py juso : 이미 적어 둔 '대장 없음' 까닭만으로 채움(인터넷 안 씀)
    P = json.load(open(os.path.join(DATA, 'parking.json'), encoding='utf-8')); BJ = os.path.join(DATA, 'bldtype.json'); B = json.load(open(BJ, encoding='utf-8')); T = targets(); n = 0
    for k, w in (P.get('why') or {}).items():
        jt = juso_type(w, (T.get(k) or {}).get('hh'))
        if jt and not (B['items'].get(k) or {}).get('t'): B['items'][k] = dict(jt, auto=today(), v=VER); n += 1; log(k, '→ 아파트', jt['nm'], jt['hh'])
    if n: json.dump(B, open(BJ, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    log('도로명주소 이름으로 채움', n)


def main():
    PJ = os.path.join(DATA, 'parking.json'); BJ = os.path.join(DATA, 'bldtype.json')
    P = json.load(open(PJ, encoding='utf-8')); B = json.load(open(BJ, encoding='utf-8'))
    PI, BI, PW = P.setdefault('items', {}), B.setdefault('items', {}), P.setdefault('why', {})
    T = targets(); todo = []; TR = P.setdefault('auto_tried', {})
    def due(k):
        a = TR.get(k)
        try: return not a or (datetime.date.fromisoformat(today()) - datetime.date.fromisoformat(a)).days >= REDO_DAYS
        except Exception: return True
    for k, v in T.items():
        p, b = PI.get(k), BI.get(k)
        need_p = p is None or stale(p) or (p.get('per') is None and not p.get('auto') and due(k)) or (not p.get('hh') and '비어 있음' in PW.get(k, '') and p.get('b2') != 2)   # b2 = 동마다 층별 용도까지 세어 본 곳(2 = 이 방식으로 이미 한 번)
        if p is None and k in PW and not PW[k].startswith('[자동]') and not due(k): need_p = False
        need_b = b is None or stale(b) or (not b.get('t') and due(k))
        if need_p or need_b: todo.append((k, v, need_p, need_b))
    log(f'건축물대장: 대상 {len(T)}곳 · 찾을 곳 {len(todo)}곳(한 번에 {MAX_NEW}곳까지)')
    t0 = time.time()
    def save():
        now = datetime.datetime.now(KST).strftime('%Y-%m-%d %H:%M KST')
        P['auto_updated'] = now; B['auto_updated'] = now
        P['auto_source'] = B['auto_source'] = '자동(tools/bld_reg.py): 주소정보누리집 검색으로 지번·법정동코드 → 서울시 부동산 통합열람(kras.seoul.go.kr) 건축물정보 총괄표제부·표제부 — auto 가 붙은 항목'
        json.dump(P, open(PJ, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        json.dump(B, open(BJ, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        json.dump(GEO, open(GEO_F, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    s = sess(); csrf = kras_open(s); ok = fail = 0; d = today()
    try: bjd = bjd_table(s)
    except Exception as e: bjd = {}; log('법정동표 실패', repr(e)[:120])
    log(f'법정동표 {len(bjd)}개')
    done = 0
    for i, (k, v, need_p, need_b) in enumerate(todo[:MAX_NEW]):
        if time.time() - t0 > BUDGET: log(f'  시간 상한({BUDGET // 60}분) — 남은 {len(todo[:MAX_NEW]) - i}곳은 다음 번에'); break
        if i and i % 15 == 0: save()   # 중간 저장(끊겨도 찾은 건 남게)
        done = i + 1
        try:
            r, why = lookup(s, csrf, v['addr'], bjd)
            if not r and v.get('alt'): r, w2 = lookup(s, csrf, v['alt'], bjd); why += ' · 공고문 지번: ' + w2
            if r and not r['t'] and not r['hh']:   # 같은 건물이 한 번은 '5면·15호', 다음엔 빈칸으로 온 적 있음(2026-12-28 아트라움) → 한 번 더
                time.sleep(4); r2 = lookup(s, csrf, v['addr'], bjd)[0]; r = r2 if r2 and (r2['t'] or r2['hh']) else r
        except Exception as e:
            r, why = None, repr(e)[:160]
            try: csrf = kras_open(s)   # 세션이 끊겼을 수 있음
            except Exception: pass
        TR[k] = d
        if not r:
            fail += 1; log('  못 찾음', k, '—', why)
            if need_p and k not in PI: PW[k] = '[자동] ' + why + f' ({d})'
            jt = juso_type(why, v.get('hh'))
            if jt and not (BI.get(k) or {}).get('t'): BI[k] = dict(jt, auto=d, v=VER); log('    도로명주소 건물 이름으로 아파트', jt['nm'])
            continue
        ok += 1; was = PI.get(k) or {}
        if need_p and (was.get('t') or was.get('hh')) and not r['t'] and not r['hh']: was['auto'] = d; need_p = False   # 있던 값을 빈칸으로 덮지 않음
        if need_p:
            per = round(r['t'] / r['hh'], 3) if r['t'] > 0 and r['hh'] > 0 else None
            e = {'t': r['t'], 'mech': r['mech'], 'hh': r['hh'], 'per': per, 'src': r['src'], 'n': r['n'], 'pnu': r['pnu'], 'nm': r['nm'], 'auto': d, 'v': VER, 'jibun': r['jibun']}
            if r.get('floor'): e['floor'] = True
            if not r['hh'] and k in HH_HAND: e['hh'], e['ofs'] = HH_HAND[k]; e['ofe'] = True; e['per'] = per = round(e['t'] / e['hh'], 3) if e['t'] else None
            elif not r['hh']: e['b2'] = 2
            if r.get('fm'): e['fm'] = True
            if r['mixed']: e['mixed'] = r['mixed']
            if r['appr']: e['appr'] = r['appr']
            if r['lift'] is not None: e['lift'] = r['lift']
            if k in PW and not PW[k].startswith('[자동]'): e['was'] = PW[k][:120]   # 손으로 '모름'이라 적었던 까닭(그때 대장을 못 찾음)
            PI[k] = e; PW.pop(k, None)
            if per is None:
                PW[k] = '[자동] ' + ('건축물대장 주차 대수가 0으로 적혀 있음(' + str(r['hh']) + '세대·호) — 기재 누락일 수 있어 모름으로 둠' if r['t'] == 0 else '건축물대장에 세대·호수가 비어 있음 (주차 ' + str(r['t']) + '면)') + f' ({d})'
        if need_b:
            t = bt_from_text(r['use'])
            e = {'pnu': r['pnu'], 'nm': r['nm'], 't': t, 's': 'bld', 'raw': r['use'], 'auto': d, 'v': VER}
            if not t and r['floors']:
                t = []
                for f in r['floors']:
                    for x in bt_from_text(f):
                        if x not in t: t.append(x)
                e['t'] = t; e['flo'] = ', '.join(r['floors'])
            nf = r.get('hfl') or 0
            if not e['t'] and re.search(r'공동주택|청년주택', r['use']) and nf >= 5:   # 세부 종류 없이 '공동주택(청년주택)'뿐이면 법 정의(집이 5개 층 이상 = 아파트, 건축법 시행령 별표1)로 — 손으로 넣던 것과 같은 규칙
                e['t'] = ['apt']; e['est'] = f'대장 주용도가 "{r["use"]}"뿐(세부 종류 없음) — 집이 {nf}개 층이라 건축법 시행령 별표1 정의(주택 5개 층 이상 공동주택 = 아파트)로 아파트' + (f' · {r["hh"]:,}세대라 도시형생활주택(300세대 미만)도 아님' if r['hh'] >= 300 else '')
            if not e['t']: e['s'] = 'none'; e['why'] = '건축물대장 주용도 "' + r['use'] + '"에 세부 종류가 없음'
            old = BI.get(k)
            if old and not old.get('auto') and old.get('t'): pass   # 손으로 넣은 종류가 있으면 그대로
            else:
                if old and old.get('why') and not old.get('auto'): e['was'] = old['why'][:120]
                if e['t'] or not old: BI[k] = e
        log(f"  {k[:60]} → 주차 {r['t']}(기계식 {r['mech']}) / {r['hh']}세대·호 · {r['use'][:30]} · {r['pnu']}")
    fill_mixed(s, csrf, PI, BI, PW, t0); no_park(PI, PW)
    fill_appr(s, csrf, PI, P.setdefault('appr_tried', {}), t0, save)
    save()
    log(f'건축물대장: 찾음 {ok} · 못 찾음 {fail} · 남은 곳 {max(0, len(todo) - done)}')


def probe():
    """손으로 넣은 값(auto 없음)과 자동 값을 몇 곳 맞춰 봄 → data/debug/bld_probe.json (저장소 값은 안 바꿈)"""
    os.makedirs(DBG, exist_ok=True)
    for f in os.listdir(DBG): os.remove(os.path.join(DBG, f))
    s = sess(); csrf = kras_open(s); bjd = bjd_table(s); out = {'bjd_n': len(bjd), 'bjd_sample': list(bjd.items())[:5]}
    P = json.load(open(os.path.join(DATA, 'parking.json'), encoding='utf-8'))['items']; T = targets()
    man = [k for k in T if k in P and not P[k].get('auto')]
    pick_ = [k for k in man if k.startswith('mi:')][:6] + [k for k in man if k.startswith('ya:')][:6] + [k for k in T if k.startswith('lhmi:')][:3]
    for k in pick_:
        try: r, why = lookup(s, csrf, T[k]['addr'], bjd)
        except Exception as e: r, why = None, repr(e)[:200]
        m = P.get(k) or {}
        out[k] = {'hand': {x: m.get(x) for x in ('t', 'mech', 'hh', 'per', 'pnu', 'src')}, 'auto': r and {x: r.get(x) for x in ('t', 'mech', 'hh', 'pnu', 'src', 'use', 'appr')}, 'why': why}
    json.dump(out, open(os.path.join(DBG, 'bld_probe.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(GEO, open(GEO_F, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))


def probe_mixed():
    """주택+오피스텔 건물의 대장 글자 그대로 → data/debug/bld_mixed.json"""
    os.makedirs(DBG, exist_ok=True)
    for f in os.listdir(DBG): os.remove(os.path.join(DBG, f))
    P = json.load(open(os.path.join(DATA, 'parking.json'), encoding='utf-8'))['items']; B = json.load(open(os.path.join(DATA, 'bldtype.json'), encoding='utf-8'))['items']
    s = sess(); csrf = kras_open(s); out = {}
    for k, b in B.items():
        pnu = (P.get(k) or {}).get('pnu') or b.get('pnu')
        if not mixed_use(b) or not pnu: continue
        try:
            h = kras_list(s, csrf, pnu); rows = parse_list(h); time.sleep(0.8); o = {'hh': (P.get(k) or {}).get('hh'), 't': (P.get(k) or {}).get('t'), 'raw': b.get('raw'), 'rows': rows[:12], 'n': len(rows), 'title': []}
            for r in rows[:6]:
                h2 = kras_title(s, pnu, r); time.sleep(0.8); t = flat(h2); i = t.find('총호수'); o['title'].append({'kind': r['kind'], 'nm': r['nm'], 'dong': r['dong'], 'ho': t[max(0, i - 200):i + 200], 'floors': parse_title(h2).get('floors'), 'links': re.findall(r"(\w+Info\([^)]*\))", h2)[:8]})
            out[k] = o
        except Exception as e: out[k] = {'err': repr(e)[:200]}
    json.dump(out, open(os.path.join(DBG, 'bld_mixed.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1); print(len(out))


def retype():   # python tools/bld_reg.py retype : 이미 받아 둔 대장 글자의 '단지형 다세대·연립'을 도시형생활주택으로(인터넷 안 씀). fill_mixed 가 층별 용도에서 더한 종류는 그대로 둠
    BJ = os.path.join(DATA, 'bldtype.json'); B = json.load(open(BJ, encoding='utf-8')); n = 0
    for k, b in B['items'].items():
        x = str(b.get('raw') or '') + ',' + str(b.get('flo') or '')
        if '단지형' not in x or not b.get('t'): continue
        ks = bt_from_text(x); t = list(dict.fromkeys('dosi' if y in ('dase', 'yeon') and y not in ks else y for y in b['t']))
        if t != b['t']: log(k, b['t'], '→', t, '|', x); b['t'] = t; n += 1
    if n: json.dump(B, open(BJ, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    log('다시 센 곳', n)


def probe_pnu(arg):
    """probe-pnu=<PNU 19자리>[,…] : 그 지번의 대장 목록·주용도·층별 용도를 로그로만 봄(저장 안 함) — '건물 종류 모름'을 채울 때"""
    s = sess(); csrf = kras_open(s)
    for pnu in re.findall(r'\d{19}', arg):
        rows = parse_list(kras_list(s, csrf, pnu)); time.sleep(0.8); log('##', pnu, len(rows), '줄'); [log('  ', json.dumps({k: r.get(k) for k in ('kind', 'nm', 'dong', 'use')}, ensure_ascii=False)) for r in rows]
        for r in rows[:8]:
            t = parse_title(kras_title(s, pnu, r)); time.sleep(0.8); log('  >', r['nm'], r['dong'], '|', t.get('use'), '|', {k: t.get(k) for k in ('ho', 'ga', 'appr', 'nm')}, '|', {f: (t.get('floors') or []).count(f) for f in dict.fromkeys(t.get('floors') or [])})


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'probe-mixed': probe_mixed()
    elif len(sys.argv) > 1 and sys.argv[1].startswith('probe-pnu='): probe_pnu(sys.argv[1])
    elif len(sys.argv) > 1 and sys.argv[1] == 'probe': probe()
    elif len(sys.argv) > 1 and sys.argv[1] == 'juso': juso_all()
    elif len(sys.argv) > 1 and sys.argv[1] == 'retype': retype()
    else: main()
