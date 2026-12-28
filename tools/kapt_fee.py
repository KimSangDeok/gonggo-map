# -*- coding: utf-8 -*-
"""단지 관리비 — K-apt(공동주택관리정보시스템)에 공개된 월별 값(원/㎡: 공용관리비 · 개별사용료 · 장기수선충당금) → data/fees.json
왜: SH 주택정보는 한 달 값만 줘서 덜 채워진 달이면 '월 2,580원'처럼 나와 카드에 '모름'이 됐고, 장기전세·LH 단지는 아예 없었음(2026-12-28 "내가 물어봐야지만 뭘 수정하는거야?")
사용: python tools/kapt_fee.py            전체(한 달에 한 번이면 됨)
      python tools/kapt_fee.py probe      몇 곳만 받아 data/debug/kapt_probe.json 에 원본 그대로"""
import datetime, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sources as src
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HDR = {'X-Requested-With': 'XMLHttpRequest', 'Accept': 'application/json, text/javascript, */*; q=0.01', 'Referer': src.KAPT + '/web/main/index.do'}


def load(f): return json.load(open(os.path.join(ROOT, f), encoding='utf-8'))


def search(kw):
    r = src.S.get(src.KAPT + '/cmmn/getMinViewAptInfo.do', params={'keyword': kw}, timeout=40, headers=HDR); time.sleep(0.7)
    return ((r.json().get('data') or {}).get('list')) or []


def board(code, year, bjd, nm='', v=1):
    base = {'searchYYYY': str(year), 'searchDate': f'{year}01', 'kaptDuty': 'ALL', 'searchAjaxYn': 'Y', '_csrf': src._kapt_tok}   # K-apt 첫 화면의 단지 검색과 같은 요청
    d = dict(base, aptSearchType='apt', comboSIDO='', comboSGG='', comboEMD='', keyword=nm, comboKaptCode=code, bjdCode=bjd, kaptCode=code) if v == 1 else \
        dict(base, aptSearchType='addr', comboSIDO=bjd[:2], comboSGG=bjd[2:5], comboEMD=bjd[5:], keyword='', comboKaptCode=code, bjdCode=bjd, kaptCode=code) if v == 2 else \
        dict(base, aptSearchType='addr', comboSIDO=bjd[:2], comboSGG=bjd[2:5], comboEMD=bjd[5:8], comboKaptCode=code, bjdCode=bjd[:8]) if v == 3 else \
        dict(base, aptSearchType='apt', bjdCode=bjd[:8], kaptCode=code, comboKaptCode=code, kaptDuty='')
    r = src.S.post(src.KAPT + '/cmmn/getMainBoard.do', data=d, timeout=40, headers=HDR); r.raise_for_status(); time.sleep(0.7)
    return r.json()


def detail(code):
    r = src.S.post(src.KAPT + '/kaptinfo/getKaptInfo_detail.do', data={'kaptCode': code, '_csrf': src._kapt_tok}, timeout=40, headers=HDR); time.sleep(0.7)
    return r.json().get('resultMap_kapt') or {}


def probe():
    src.kapt_init(); y = datetime.date.today().year; out = {}
    for c, b, nm in (('A10025649', '1147010100', '신정이든채'),):
        for v in (1, 2, 3, 4):
            try:
                r = board(c, y, b, nm, v); out[f'{c}|{v}'] = {'searchType': r.get('searchType'), 'fee': [[x.get('occuDate'), x.get('publicTot'), x.get('privateTot'), x.get('sLevy')] for x in r.get('aptFeeList') or []], 'mk': [[x.get('occuDate'), x.get('publicTot'), x.get('privateTot'), x.get('sLevy')] for x in r.get('aptMarketCostList') or []]}
            except Exception as e: out[f'{c}|{v}'] = repr(e)[:300]
    for u in ('/apiinfo/goApiInfoSearch.do', '/cmmn/knewMapView.do'):   # 우리단지 관리비등 조회 화면이 쓰는 요청 이름 찾기
        try:
            r = src.S.post(src.KAPT + u, data={'go_url': '/apiinfo/goApiInfoSearch.do', 'kaptCode': 'A10025649', 'bjdCode': '1147010100', '_csrf': src._kapt_tok}, timeout=40, headers={'Referer': src.KAPT + '/web/main/index.do'}); time.sleep(0.7)
            out[u] = [r.status_code, len(r.text), sorted(set(re.findall(r'["\'](/[A-Za-z]+/[A-Za-z_/]*?\.do)', r.text)))[:120], [re.sub(r'\s+', ' ', x)[:700] for x in re.findall(r'\$\.ajax\((.{0,900})', r.text, re.S)][:8]]
        except Exception as e: out[u] = repr(e)[:300]
    os.makedirs(os.path.join(ROOT, 'data/debug'), exist_ok=True)
    json.dump(out, open(os.path.join(ROOT, 'data/debug/kapt_probe.json'), 'w', encoding='utf-8'), ensure_ascii=False)


if __name__ == '__main__':
    probe() if 'probe' in sys.argv else sys.exit('아직 probe 만 있음')
