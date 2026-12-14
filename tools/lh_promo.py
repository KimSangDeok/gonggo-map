# -*- coding: utf-8 -*-
"""LH 매입임대 홍보물(호실사진·평면도 PDF) → 쪽마다 JPG — data/lh_promo/<sn>_<쪽>.jpg(크게 보기) · _t.jpg(작은 그림) · data/lh_promo.json.
2026-12-14 사용자 "공고에 홍보물있는데 왜 사진안해놨어".
- 대상: data/lh.json 의 열린 매입임대 공고(접수 끝난 회차 뺌)에서 8평↑ 호실이 있는 집(사이트 지도에 올리는 집과 같음)의 houses[].promo(sn)
- 이미 만든 sn 은 건너뜀 · 더는 안 쓰이는 sn 의 그림은 지움(저장소가 회차마다 불어나지 않게)
- 개인정보 없음(LH 공개 홍보물)."""
import os, sys, re, json, time, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sources import S, log

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'lh_promo')
IDX = os.path.join(ROOT, 'data', 'lh_promo.json')
LH_FILE = 'https://apply.lh.or.kr/lhapply/lhFile.do?fileid='
FLOOR = 26.45                     # 8평(사이트 FLOOR_M2)
MAXP = {'호실사진': 6, '평면도': 3}  # PDF 한 개에서 쪽 수 상한
FULLW, THW = 1100, 360            # 크게 보기·작은 그림 폭(px)
KST = datetime.timezone(datetime.timedelta(hours=9))


def wanted():
    lh = json.load(open(os.path.join(ROOT, 'data', 'lh.json'), encoding='utf-8'))
    today = datetime.datetime.now(KST).strftime('%Y-%m-%d')
    want = {}
    for it in lh.get('items', []):
        hs = it.get('houses') or []
        if not hs or re.search(r'마감|종료|완료', it.get('status') or '') or (it.get('deadline') and it['deadline'] < today): continue
        meta = {}
        for u in it.get('units') or []:
            for f in u.get('files') or []: meta[f['sn']] = f
        bld = {}
        for h in hs: bld.setdefault(h.get('addr'), []).append(h)
        for addr, g in bld.items():
            if not any((h.get('m2') or 0) >= FLOOR for h in g): continue
            for h in g:
                for sn in h.get('promo') or []:
                    if sn and sn not in want: want[sn] = {'kind': (meta.get(sn) or {}).get('kind', ''), 'name': (meta.get(sn) or {}).get('name', ''), 'ref': it.get('url') or ''}
    return want


def render(sn, meta):
    import pypdfium2 as pdfium
    r = S.get(LH_FILE + sn, timeout=150, headers={'Referer': meta['ref']}); r.raise_for_status()
    if r.content[:5] != b'%PDF-': raise RuntimeError('PDF 아님: ' + r.headers.get('content-type', '?') + ' ' + r.content[:8].hex())
    pdf = pdfium.PdfDocument(r.content); pages = []
    for i in range(min(len(pdf), MAXP.get(meta['kind'], 4))):
        pg = pdf[i]; w, h = pg.get_size()
        img = pg.render(scale=FULLW / max(w, 1)).to_pil().convert('RGB')
        fn = f'{sn}_{i + 1}.jpg'; img.save(os.path.join(OUT, fn), 'JPEG', quality=78, optimize=True, progressive=True)
        t = img.copy(); t.thumbnail((THW, THW * 2)); t.save(os.path.join(OUT, f'{sn}_{i + 1}_t.jpg'), 'JPEG', quality=70, optimize=True)
        pages.append({'u': 'data/lh_promo/' + fn, 'th': f'data/lh_promo/{sn}_{i + 1}_t.jpg', 'w': img.width, 'h': img.height})
    return {'kind': meta['kind'], 'name': meta['name'], 'n': len(pdf), 'pages': pages}


def main():
    os.makedirs(OUT, exist_ok=True)
    idx = json.load(open(IDX, encoding='utf-8')) if os.path.exists(IDX) else {'items': {}}
    want = wanted(); made = 0; fail = 0
    for sn, meta in want.items():
        old = idx['items'].get(sn)
        if old and old.get('pages') and all(os.path.exists(os.path.join(ROOT, p['u'])) for p in old['pages']): continue
        try:
            idx['items'][sn] = render(sn, meta); made += 1
        except Exception as e:
            fail += 1; log('LH 홍보물 그림 fail', sn, meta.get('name'), repr(e))
        time.sleep(0.5)
    gone = [sn for sn in idx['items'] if sn not in want]
    for sn in gone:
        for p in idx['items'][sn].get('pages') or []:
            for k in ('u', 'th'):
                f = os.path.join(ROOT, p[k])
                if os.path.exists(f): os.remove(f)
        del idx['items'][sn]
    idx['updated'] = datetime.datetime.now(KST).strftime('%Y-%m-%d %H:%M KST')
    idx['note'] = 'LH 매입임대 공고 홍보물(호실사진·평면도 PDF)을 쪽마다 JPG 로 — tools/lh_promo.py'
    json.dump(idx, open(IDX, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    log(f'LH 홍보물: 대상 {len(want)}개 · 새로 {made} · 실패 {fail} · 지움 {len(gone)}')


if __name__ == '__main__':
    main()
