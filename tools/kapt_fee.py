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


def board(code, year, bjd=''):
    d = {'searchYYYY': str(year), 'searchDate': f'{year}01', 'kaptCode': code, 'comboKaptCode': code, 'bjdCode': bjd, 'kaptDuty': 'ALL', 'type': 'BOTTOM', '_csrf': src._kapt_tok}
    r = src.S.post(src.KAPT + '/cmmn/getMainBoard.do', data=d, timeout=40, headers=HDR); r.raise_for_status(); time.sleep(0.7)
    return r.json()


def detail(code):
    r = src.S.post(src.KAPT + '/kaptinfo/getKaptInfo_detail.do', data={'kaptCode': code, '_csrf': src._kapt_tok}, timeout=40, headers=HDR); time.sleep(0.7)
    return r.json().get('resultMap_kapt') or {}


def probe():
    src.kapt_init(); y = datetime.date.today().year; out = {}
    for c, b in (('A10025649', '1147010100'), ('A10027396', '1147010100'), ('A15809502', ''), ('A10023959', '')):
        if not b:
            nm = detail(c).get('kaptName') or ''; b = next((x.get('bjdCode') or '' for x in search(nm) if x.get('kaptCode') == c), '')
        for bb in (b, b[:5] + '00000'):
            try:
                j = board(c, y, bb); out[f'{c}|{bb}'] = {'searchType': j.get('searchType'), 'fee': [[x.get('occuDate'), x.get('publicTot'), x.get('privateTot'), x.get('sLevy')] for x in j.get('aptFeeList') or []], 'mk': [[x.get('occuDate'), x.get('publicTot'), x.get('privateTot'), x.get('sLevy')] for x in j.get('aptMarketCostList') or []]}
            except Exception as e: out[f'{c}|{bb}'] = repr(e)[:300]
    os.makedirs(os.path.join(ROOT, 'data/debug'), exist_ok=True)
    json.dump(out, open(os.path.join(ROOT, 'data/debug/kapt_probe.json'), 'w', encoding='utf-8'), ensure_ascii=False)


if __name__ == '__main__':
    probe() if 'probe' in sys.argv else sys.exit('아직 probe 만 있음')
