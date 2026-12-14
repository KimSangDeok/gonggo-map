# -*- coding: utf-8 -*-
"""건축물대장 자동 수집 — 주차(옥내·옥외 자주식·기계식 대수)·세대/호/가구 수·주용도 → data/parking.json · data/bldtype.json.
2026-12-15 사용자 "그냥 크롤링해서 사진이나 주차 등등 프로그램 못만들어?" — 그때까지 주차·건물 종류는 2026-11-02에 Claude 가
서울시 부동산정보조회(kras.seoul.go.kr)에서 손으로 찾은 값뿐이라, 새로 올라온 LH 매입 집(193호)은 주차가 전부 '모름'이었음.
흐름: 주소 → (주소정보누리집 juso.go.kr 검색) 법정동코드·지번 → PNU 19자리 → kras 부동산 통합열람 '건축물정보'(총괄표제부·표제부) → 숫자.
키(API 인증키) 없이 공개 화면이 쓰는 요청만 씀 · 사람 손으로 넣은 기존 값(auto 없음)은 덮어쓰지 않음 · 개인정보 없음.
사용: python tools/bld_reg.py probe  (러너에서 응답 모양 확인 → data/debug/)  |  python tools/bld_reg.py  (수집)"""
import os, sys, re, json, time, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DBG = os.path.join(ROOT, 'data', 'debug')
KST = datetime.timezone(datetime.timedelta(hours=9))
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36'
KRAS = 'https://kras.seoul.go.kr/land_info/info/baseInfo/baseInfo.do'
JUSO = 'https://www.juso.go.kr/api/solr/solrKeywordSearch'


def sess():
    s = requests.Session(); s.headers.update({'User-Agent': UA, 'Accept-Language': 'ko-KR,ko;q=0.9'}); return s


def juso(s, kw):
    body = {'keyword': kw, 'strSearchType': 'HSTRY', 'strFirstSort': 'none', 'strAblYn': 'N', 'strAotYn': 'N', 'strSynnYn': None, 'strHstryYn': 'Y',
            'reqFrom': 'RN_SEARCH_KOR_MAP', 'checkMoblieYn': 'N', 'strFunctionName': 'Y', 'pageTotal': None, 'pageable': {'page': 0, 'size': 10}}
    r = s.post(JUSO, json=body, timeout=30, headers={'Referer': 'https://www.juso.go.kr/map', 'Origin': 'https://www.juso.go.kr', 'Accept': 'application/json, text/plain, */*'})
    return r


def kras_open(s):
    r = s.get(KRAS, timeout=30); r.encoding = 'euc-kr'
    m = re.search(r'name="_csrf" value="([^"]+)"', r.text)
    s.cookies.set('landuse', 'landuse', domain='kras.seoul.go.kr', path='/land_info/info/baseInfo/')
    return m.group(1) if m else ''


def kras_list(s, csrf, pnu):
    url = f'{KRAS}?service=baseInfo&landcode={pnu}&gblDivName=bldInfo&scale=0&gyujae=0&label_type=false'
    data = {'sidonm': '서울특별시', 'sggnm': '', 'umdnm': '', 'rinm': '', 'bobn': str(int(pnu[11:15])), 'bubn': str(int(pnu[15:19])), '_csrf': csrf,
            'selectLandType_': pnu[10], 'textfield': str(int(pnu[11:15])), 'textfield2': str(int(pnu[15:19]))}
    r = s.post(url, data={k: v.encode('euc-kr') if isinstance(v, str) else v for k, v in data.items()}, timeout=40, headers={'Referer': KRAS, 'Origin': 'https://kras.seoul.go.kr'})
    r.encoding = 'euc-kr'; return r


def kras_title(s, pnu, pk, kind):
    svc = 'bldRecapTitle' if str(kind) == '1' else 'bldTitle'
    url = f'{KRAS}?service={svc}&mgmBldrgstPk={pk}' + ('&regstrKindCd=1' if svc == 'bldRecapTitle' else '') + f'&landcode={pnu}'
    r = s.post(url, timeout=40, headers={'Referer': KRAS, 'X-Requested-With': 'XMLHttpRequest'}); r.encoding = 'euc-kr'; return r


def probe():
    os.makedirs(DBG, exist_ok=True)
    for f in os.listdir(DBG): os.remove(os.path.join(DBG, f))
    out = {}; s = sess()
    for kw in ['서울특별시 마포구 만리재로 125', '서울특별시 광진구 긴고랑로3길 12', '서울특별시 강서구 강서로33가길 4']:
        try:
            r = juso(s, kw); out['juso:' + kw] = {'status': r.status_code, 'ct': r.headers.get('content-type'), 'len': len(r.content)}
            open(os.path.join(DBG, 'juso_%d.json' % len(out)), 'wb').write(r.content[:400000])
        except Exception as e: out['juso:' + kw] = {'error': repr(e)}
    try:
        csrf = kras_open(s); out['kras_open'] = {'csrf': bool(csrf), 'cookies': sorted(c.name for c in s.cookies)}
        pnu = '1150010100103130000'   # 염창역 동문디이스트(parking.json 에 손으로 넣은 값과 맞춰 보기)
        r = kras_list(s, csrf, pnu); open(os.path.join(DBG, 'kras_list.html'), 'w', encoding='utf-8').write(r.text)
        pks = re.findall(r"getTitleInfo\('?(\d+)'?\s*,\s*'?(\d*)'?\s*,\s*'?(\d)'?\)", r.text)
        out['kras_list'] = {'status': r.status_code, 'len': len(r.text), 'pks': pks[:20]}
        for i, (pk, up, kd) in enumerate(pks[:3]):
            t = kras_title(s, pnu, pk, kd); open(os.path.join(DBG, f'kras_title_{i}_{kd}.html'), 'w', encoding='utf-8').write(t.text)
            out[f'kras_title_{i}'] = {'status': t.status_code, 'len': len(t.text), 'pk': pk, 'kind': kd}
            time.sleep(1)
    except Exception as e: out['kras_error'] = repr(e)
    json.dump(out, open(os.path.join(DBG, 'bld_probe.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'probe': probe()
