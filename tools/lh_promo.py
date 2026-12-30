# -*- coding: utf-8 -*-
"""LH 매입임대 홍보물(호실사진·평면도 PDF) → 그 집(호실)이 나온 쪽만 JPG — data/lh_promo/<sn>_<쪽>.jpg(크게 보기) · _t.jpg(작은 그림) · data/lh_promo.json.
2026-12-14 사용자 "공고에 홍보물있는데 왜 사진안해놨어" → 처음엔 PDF 앞 몇 쪽만 그림으로 만듦.
2026-12-14 사용자 "사진 내 순위에 해당하는 사진 맞아?" → 아니었음: 에이크로아이트 평면도 PDF 는 23쪽(2층~17층 38개 호)인데 앞 3쪽 = 2~4층이라
1202호(12층)가 없었고, 주택사진도 '2~10층'·'11~17층' 두 쪽 중 다른 층 것이 섞였음. 그래서 쪽마다 글자(없으면 OCR)를 읽어
그 공고 집의 호수(1202)·층(12층, 11~17층)이 나온 쪽만 고름. 못 찾으면 앞 3쪽 + 'miss' 표시(사이트가 그렇다고 적음).
- 대상: data/lh.json 의 열린 매입임대 공고(접수 끝난 회차 뺌)에서 8평↑ 호실이 있는 집(사이트 지도에 올리는 집과 같음)의 houses[].promo(sn)
- 이미 만든 sn 은 건너뜀(VER·대상 호수가 같을 때) · 더는 안 쓰이는 그림은 지움(저장소가 회차마다 불어나지 않게)
- OCR: tesseract(kor+eng, psm 11) — 워크플로가 apt 로 깖. 없으면 글자 있는 PDF 만 고르고 나머진 앞 3쪽.
- 개인정보 없음(LH 공개 홍보물)."""
import os, sys, re, json, time, datetime, shutil, subprocess, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sources import S, log

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'lh_promo')
IDX = os.path.join(ROOT, 'data', 'lh_promo.json')
LH_FILE = 'https://apply.lh.or.kr/lhapply/lhFile.do?fileid='
FLOOR = 26.45                     # 8평(사이트 FLOOR_M2)
MAXP = 6                          # PDF 한 개에서 고르는 쪽 수 상한
FALLBACK = 3                      # 맞는 쪽을 못 찾으면 앞 몇 쪽
FULLW, THW = 1100, 360            # 크게 보기·작은 그림 폭(px)
VER = 2                           # 2 = 호수·층으로 쪽 고르기(2026-12-14) — 1(앞 몇 쪽)로 만든 건 다시 만듦
KST = datetime.timezone(datetime.timedelta(hours=9))
HAS_OCR = shutil.which('tesseract') is not None


def floor_of(h):
    m = re.search(r'(\d+)\s*층', str(h.get('floor') or ''))
    if m: return int(m.group(1))
    ho = re.sub(r'\D', '', str(h.get('ho') or ''))
    return int(ho[:-2]) if len(ho) >= 3 else None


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
        for f in it.get('files') or []: meta[f['sn']] = f   # 집주인임대: 공고에 바로 붙은 건물 사진
        bld = {}
        for h in hs: bld.setdefault(h.get('addr'), []).append(h)
        for addr, g in bld.items():
            if not any((h.get('m2') or 0) >= FLOOR for h in g): continue
            for h in g:
                for sn in h.get('promo') or []:
                    if not sn: continue
                    w = want.setdefault(sn, {'kind': (meta.get(sn) or {}).get('kind', ''), 'name': (meta.get(sn) or {}).get('name', ''), 'ref': it.get('url') or '', 'tg': {}})
                    ho = re.sub(r'\D', '', str(h.get('ho') or ''))
                    if ho: w['tg'][ho] = floor_of(h)
    for w in want.values(): w['tg'] = [{'ho': k, 'fl': v} for k, v in sorted(w['tg'].items())]
    return want


def ocr(img):
    with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tf: img.save(tf.name)
    try: return subprocess.run(['tesseract', tf.name, '-', '-l', 'kor+eng', '--psm', '11'], capture_output=True, text=True, timeout=120).stdout or ''
    except Exception: return ''
    finally: os.unlink(tf.name)


def texts_of(pdf):
    """쪽마다 [글자, 'txt'|'ocr'|'none'] — 글자층이 없으면(스캔) OCR(긴 변 1260px, 회색)"""
    out = []
    for i in range(len(pdf)):
        pg = pdf[i]
        try: t = pg.get_textpage().get_text_range() or ''
        except Exception: t = ''
        if len(re.sub(r'\s', '', t)) >= 20: out.append([t, 'txt']); continue
        if not HAS_OCR: out.append(['', 'none']); continue
        w, h = pg.get_size(); out.append([ocr(pg.render(scale=1260 / max(w, h, 1), grayscale=True).to_pil()), 'ocr'])
    return out


def ocr_again(pdf, tx):
    """첫 판에서 한 쪽도 못 맞추면 OCR 쪽만 한 번 더 — 크게(긴 변 1680px) + 빨간 글자(도면의 호수)도 검게(G 채널) + 흑백"""
    for i, x in enumerate(tx):
        if x[1] != 'ocr': continue
        pg = pdf[i]; w, h = pg.get_size()
        g = pg.render(scale=1680 / max(w, h, 1)).to_pil().convert('RGB').getchannel('G').point(lambda v: 0 if v < 160 else 255)
        x[0] += '\n' + ocr(g)


def look(t, tg):
    hos = [x['ho'] for x in tg]; fls = sorted({x['fl'] for x in tg if x.get('fl')})
    hh = [h for h in hos if re.search(r'(?<!\d)' + re.escape(h) + r'(?!\d)', t)]
    single = {int(a) for a in re.findall(r'(?<![\d~∼\-])(\d{1,2})\s*[층증]', t)}          # OCR 이 '층'을 '증'으로 읽기도 함
    rng = [(int(a), int(b)) for a, b in re.findall(r'(\d{1,2})\s*[~∼\-]\s*(\d{1,2})\s*[층증]', t) if int(a) <= int(b)]
    ff = [f for f in fls if f in single or any(a <= f <= b for a, b in rng)]
    rr = [f'{a}~{b}층' for a, b in rng if any(a <= f <= b for f in ff)]
    seen = [f'{a}~{b}층' for a, b in rng] + [f'{f}층' for f in sorted(single)]
    return {'hh': hh, 'ff': ff, 'rr': rr, 'seen': seen, 'loc': bool(re.search(r'LOCATION|위치도', t, re.I)), 'plan': bool(re.search(r'평\s*면\s*도', t)), 'pho': bool(re.search(r'주택\s*사진|[내외]부\s*\d', t)), 'rep': bool(re.search(r'대표\s*\d*\s*호', t))}


def choose(info):
    sc = lambda c: 2 * bool(c['hh']) + bool(c['ff'])
    hits = sorted([i for i, c in enumerate(info) if sc(c)], key=lambda i: (-sc(info[i]), i))[:MAXP]
    if hits:
        sel = hits + ([i for i, c in enumerate(info) if i not in hits and not c['seen']] if len(info) <= 3 else [])   # 쪽이 3쪽 이하면 층 표시 없는 쪽(위치도·외관)도 같이
        return sorted(sel, key=lambda i: (0 if i in hits else (2 if info[i]['loc'] else 1), hits.index(i) if i in hits else i)), False
    return sorted(range(min(len(info), FALLBACK)), key=lambda i: (info[i]['loc'], i)), True   # 위치도는 맨 뒤(사진 먼저)


def label(c, i):
    if c['hh']: return '·'.join(h + '호' for h in c['hh'])
    if c['ff']: return c['rr'][0] if c['rr'] else f"{c['ff'][0]}층"
    if c['loc']: return '위치도'
    if c['plan']: return '평면도'
    if c['pho']: return '주택사진'
    if c['seen']: return '다른 층(' + ', '.join(c['seen'][:2]) + ')'
    return f'{i + 1}쪽'


# 사진에 사람이 비친 칸(화장실 거울) — '그림 이름': [(왼쪽, 위, 오른쪽, 아래)] 비율. 그 자리만 뭉갬
HIDE = {'70205625_2': [(.880, .727, .925, .754)], '70205629_2': [(.880, .727, .925, .754)]}


def hide(img, key):
    for x0, y0, x1, y1 in HIDE.get(key, []):
        b = tuple(round(v) for v in (x0 * img.width, y0 * img.height, x1 * img.width, y1 * img.height)); p = img.crop(b); img.paste(p.resize((3, 2)).resize(p.size, 0), b)
    return img


def render(sn, meta):
    import pypdfium2 as pdfium
    r = S.get(LH_FILE + sn, timeout=150, headers={'Referer': meta['ref']}); r.raise_for_status()
    if r.content[:5] != b'%PDF-': raise RuntimeError('PDF 아님: ' + r.headers.get('content-type', '?') + ' ' + r.content[:8].hex())
    return render_pdf(sn, meta, r.content)


def render_pdf(sn, meta, data, out=OUT, rel='data/lh_promo/'):
    import pypdfium2 as pdfium
    pdf = pdfium.PdfDocument(data); tg = meta.get('tg') or []
    tx = texts_of(pdf); info = [look(t, tg) for t, _ in tx]
    if not any(c['hh'] or c['ff'] for c in info) and any(h == 'ocr' for _, h in tx):
        ocr_again(pdf, tx); info = [look(t, tg) for t, _ in tx]
    sel, miss = choose(info); pages = []
    for i in sel:
        pg = pdf[i]; w, h = pg.get_size()
        img = hide(pg.render(scale=FULLW / max(w, 1)).to_pil().convert('RGB'), f'{sn}_{i + 1}')
        fn = f'{sn}_{i + 1}.jpg'; img.save(os.path.join(out, fn), 'JPEG', quality=78, optimize=True, progressive=True)
        t = img.copy(); t.thumbnail((THW, THW * 2)); t.save(os.path.join(out, f'{sn}_{i + 1}_t.jpg'), 'JPEG', quality=70, optimize=True)
        c = info[i]
        pages.append({'u': rel + fn, 'th': f'{rel}{sn}_{i + 1}_t.jpg', 'w': img.width, 'h': img.height, 'p': i + 1, 'lab': label(c, i), 'hit': bool(c['hh'] or c['ff'])})
    hows = {h for _, h in tx}
    return {'kind': meta['kind'], 'name': meta['name'], 'n': len(pdf), 'pages': pages, 'v': VER, 'tg': [x['ho'] for x in tg], 'miss': miss,
            'rep': any(info[i]['rep'] for i in sel), 'how': '+'.join(sorted(hows))}


def main():
    os.makedirs(OUT, exist_ok=True)
    idx = json.load(open(IDX, encoding='utf-8')) if os.path.exists(IDX) else {'items': {}}
    want = wanted(); made = 0; fail = 0; miss = 0
    log(f'LH 홍보물: OCR {"있음" if HAS_OCR else "없음(글자 있는 PDF 만 쪽 고름)"}')
    for sn, meta in want.items():
        old = idx['items'].get(sn)
        if old and old.get('v') == VER and old.get('tg') == [x['ho'] for x in meta['tg']] and old.get('pages') and all(os.path.exists(os.path.join(ROOT, p['u'])) for p in old['pages']):
            if not (old.get('miss') and HAS_OCR and 'none' in (old.get('how') or '')): continue   # OCR 없이 못 찾았던 건 OCR 생기면 다시
        try:
            idx['items'][sn] = dict(render(sn, meta), **({'memo': old['memo']} if old and old.get('memo') else {})); made += 1; miss += idx['items'][sn]['miss']
        except Exception as e:
            fail += 1; log('LH 홍보물 그림 fail', sn, meta.get('name'), repr(e))
        time.sleep(0.5)
    gone = [sn for sn in idx['items'] if sn not in want]
    for sn in gone: del idx['items'][sn]
    keep = {os.path.basename(p[k]) for v in idx['items'].values() for p in v.get('pages') or [] for k in ('u', 'th')}
    swept = 0
    for f in os.listdir(OUT):   # 쪽을 다시 고르면 안 쓰게 된 그림도 지움
        if f not in keep: os.remove(os.path.join(OUT, f)); swept += 1
    idx['updated'] = datetime.datetime.now(KST).strftime('%Y-%m-%d %H:%M KST')
    idx['note'] = ('LH 매입임대 공고 홍보물(호실사진·평면도 PDF)에서 그 공고 집의 호수·층이 나온 쪽만 JPG 로(글자 없으면 OCR) — tools/lh_promo.py · '
                   'pages[].lab = 맞은 호수/층, hit = 맞음, miss = 못 찾아 앞쪽만, rep = PDF 에 "대표 1호를 촬영" 표시')
    json.dump(idx, open(IDX, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    log(f'LH 홍보물: 대상 {len(want)}개 · 새로 {made}(못 찾음 {miss}) · 실패 {fail} · 지움 {len(gone)}개·그림 {swept}장')


if __name__ == '__main__':
    main()
