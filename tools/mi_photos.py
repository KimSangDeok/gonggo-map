# -*- coding: utf-8 -*-
"""SH 청년 매입임대 새 회차(data/mi_round.json) 집들의 사진·평면도
공고 첨부 '도면 및 사진(링크)' PDF 에 적힌 SH 웹하드(구마다 zip 하나 — 재공급)와 SH 전자팸플릿(신규공급)에서 받음. 공고가 신청자에게 받으라고 준 공개 자료.
사용: python tools/mi_photos.py --names              → zip 안 파일 이름만 data/debug/mi_zip.json 에(무엇이 들었는지 보기)
      python tools/mi_photos.py                       → data/mi_photos/*.jpg + data/mi_photos.json
환경변수 LINKS='관악구=<lid> …' 를 주면 그 링크만"""
import io, json, os, re, sys, time, zipfile, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sources import S, log
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOST = 'https://webhard.i-sh.co.kr/pm/linkdown.htm'


def links():
    env = os.environ.get('LINKS', '').split()
    if env: return dict(x.split('=', 1) for x in env)
    return json.load(open(os.path.join(ROOT, 'data/mi_round.json'), encoding='utf-8')).get('zips') or {}


def name_of(i):   # zip 안 한글 이름: UTF-8 표시가 없으면 cp949
    if i.flag_bits & 0x800: return i.filename
    try: return i.filename.encode('cp437').decode('cp949')
    except Exception: return i.filename


def fetch(lid):
    f = tempfile.NamedTemporaryFile(suffix='.zip', delete=False); n = 0
    with S.post(HOST + '?lid=' + lid, data={'lid': lid, 'act': 'down', 'linkpwd': ''}, headers={'Referer': HOST + '?lid=' + lid}, timeout=600, stream=True) as r:
        r.raise_for_status()
        for b in r.iter_content(1 << 20): f.write(b); n += len(b)
    f.close(); return f.name, n, r.headers.get('content-type')


def names():
    out = {}
    for gu, lid in links().items():
        try:
            p, n, ct = fetch(lid); z = zipfile.ZipFile(p); out[gu] = {'bytes': n, 'files': [[name_of(i), i.file_size] for i in z.infolist() if not i.is_dir()]}; os.remove(p)
        except Exception as e: out[gu] = {'err': repr(e)[:200], 'ct': locals().get('ct')}
        log('zip', gu, out[gu].get('bytes'), len(out[gu].get('files') or []), out[gu].get('err') or ''); time.sleep(1)
    os.makedirs(os.path.join(ROOT, 'data/debug'), exist_ok=True); json.dump(out, open(os.path.join(ROOT, 'data/debug/mi_zip.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)


if __name__ == '__main__':
    if '--names' in sys.argv: names()
    else: print('사진 고르기는 아직')
