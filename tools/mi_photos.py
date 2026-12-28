# -*- coding: utf-8 -*-
"""SH 청년 매입임대 새 회차(data/mi_round.json) 집들의 사진·평면도 후보 모으기
공고 첨부 '도면 및 사진(링크)' PDF 에 적힌 SH 웹하드(구마다 zip 하나 — 재공급)와 SH 전자팸플릿 게시판(신규공급)에서 받음. 공고가 신청자에게 받으라고 준 공개 자료.
zip 안 이름이 '[도면] 관악구 이도파크빌(남부순환로159길 35, 신림동 489-17).pdf' · '[사진] ….zip' · '[전자팸플릿] ….pdf' 꼴 → 주소로 우리 집(지도에 올리는 건물)과 맞춤
사용: python tools/mi_photos.py --names   → zip 안 파일 이름만 data/debug/mi_zip.json
      python tools/mi_photos.py --cand    → audit_out/mi/<번호>/NN.jpg(PDF 쪽 그림·사진) + audit_out/mi/index.json — photo-audit 갈래로만 올림(사이트에는 안 들어감).
        사람이(Claude) 보고 고른 것만 data/mi_photos/·data/mi_photos.json 으로 옮김
환경변수 LINKS='관악구=<lid> …' 를 주면 그 링크만"""
import io, json, os, re, sys, time, zipfile, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sources import S, log
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOST = 'https://webhard.i-sh.co.kr/pm/linkdown.htm'
PAM = 'https://www.i-sh.co.kr/app/lay2/program/S48T582C583/www/brd/m_134/list.do'
DL = 'https://www.i-sh.co.kr/app/com/file/innoFD.do'
OUT = os.path.join(ROOT, 'audit_out', 'mi')
MAXP, MAXI = 14, 18   # 집 하나에서 PDF 쪽·사진 몇 장까지


def load(f): return json.load(open(os.path.join(ROOT, 'data', f), encoding='utf-8'))


def links():
    env = os.environ.get('LINKS', '').split()
    return dict(x.split('=', 1) for x in env) if env else (load('mi_round.json').get('zips') or {})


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


sq = lambda s: re.sub(r'[\s_.,()\[\]]+', '', s or '')


def targets():   # 지도에 올리는 건물: 호실이 전부 8평 이상인 주택형이 있는 곳(여성전용 뺌) → [{id, gu, name, addr, road, lot, tys}]
    T, by = [], {}
    for g in load('mi_round.json')['groups']:
        if g['sex'] == '여성' or min(g['m2s']) < 26.44: continue
        if g['addr'] not in by:
            m = re.match(r'서울특별시 (\S+구) (.+?)\s*\((.+)\)$', g['addr']); road = m.group(2).split(',')[0]
            by[g['addr']] = {'id': '%03d' % len(T), 'gu': g['gu'], 'name': g['name'], 'addr': g['addr'], 'road': sq(road), 'lot': sq(m.group(3)), 'tys': []}; T.append(by[g['addr']])
        by[g['addr']]['tys'].append([g['ty'], g['m2s'], g['struct']])
    return T


def match(T, fn):   # 파일 이름의 도로명 → 없으면 지번(오타가 있는 이름이 몇 개 있음)
    s = sq(fn); hit = lambda k: re.search(re.escape(k) + r'(?![\d-])', s)
    return next((t for t in T if hit(t['road'])), None) or next((t for t in T if hit(t['lot'])), None)


def shrink(im, w, q):
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(im).convert('RGB')
    if max(im.size) > w: im.thumbnail((w, w), Image.LANCZOS)
    b = io.BytesIO(); im.save(b, 'JPEG', quality=q, optimize=True); return b.getvalue(), im.size


def add(t, kind, src, data, size, extra=None):
    d = os.path.join(OUT, t['id']); os.makedirs(d, exist_ok=True); L = t.setdefault('items', []); f = '%02d.jpg' % len(L)
    open(os.path.join(d, f), 'wb').write(data); L.append(dict({'f': f, 'k': kind, 'src': src, 'w': size[0], 'h': size[1]}, **(extra or {})))


def take(t, kind, fn, raw):
    from PIL import Image
    low = fn.lower(); Image.MAX_IMAGE_PIXELS = None
    if low.endswith('.pdf'):
        import fitz
        d = fitz.open(stream=raw, filetype='pdf')
        for i, pg in enumerate(d):
            if i >= MAXP: t.setdefault('more', []).append([fn, len(d)]); break
            z = 1700 / max(pg.rect.width, pg.rect.height); pm = pg.get_pixmap(matrix=fitz.Matrix(z, z)); im = Image.frombytes('RGB', (pm.width, pm.height), pm.samples)
            b, sz = shrink(im, 1700, 70); add(t, kind, fn, b, sz, {'pg': i + 1, 'of': len(d), 'txt': ' '.join(pg.get_text().split())[:260]})
    elif low.endswith('.zip'):
        z = zipfile.ZipFile(io.BytesIO(raw)); L = sorted((i for i in z.infolist() if not i.is_dir()), key=lambda i: name_of(i)); im = [i for i in L if re.search(r'\.(jpe?g|png|bmp|webp)$', name_of(i), re.I)]
        t.setdefault('names', []).extend(name_of(i) for i in L[:80])
        pick = im if len(im) <= MAXI else [im[round(k * (len(im) - 1) / (MAXI - 1))] for k in range(MAXI)]
        for i in pick:
            try: b, sz = shrink(Image.open(io.BytesIO(z.read(i))), 1200, 68); add(t, kind, fn, b, sz, {'n': name_of(i)})
            except Exception as e: t.setdefault('err', []).append(name_of(i) + ' ' + repr(e)[:80])
        for i in L:
            if name_of(i).lower().endswith('.pdf'): take(t, kind, name_of(i), z.read(i))
    else: t.setdefault('err', []).append('못 여는 형식 ' + fn)


def cand():
    T = targets(); os.makedirs(OUT, exist_ok=True); lost = []
    # 신규공급: 전자팸플릿 게시판(최근 3쪽) — 제목이 '…(청년 매입임대)' 인 PDF
    for page in (1, 2, 3):
        try:
            h = S.get(PAM + '?page=%d' % page, timeout=60).text; m = re.search(r'initParam\.downList\s*=\s*(\[.*?\]);', h, re.S)
            for x in json.loads(m.group(1)) if m else []:
                nm = x.get('oriFileNm') or ''; t = match(T, nm)
                if '매입' not in nm or not t or t.get('pam'): continue
                r = S.get(DL, params={'brdId': 'JI1901', 'seq': x['seq'], 'fileTp': '', 'fileSeq': x.get('fileSeq') or '1'}, headers={'Referer': PAM}, timeout=300); r.raise_for_status()
                if r.content[:5] == b'%PDF-': t['pam'] = x['seq']; take(t, '전자팸플릿', nm, r.content); log('팸플릿', nm, len(r.content))
                time.sleep(1)
        except Exception as e: log('팸플릿 실패', page, repr(e)[:160])
    for gu, lid in links().items():
        if gu == '신규': continue   # 2GB — 신규는 전자팸플릿에 평면도·사진이 다 있음
        try:
            p, n, ct = fetch(lid); z = zipfile.ZipFile(p)
            for i in sorted((i for i in z.infolist() if not i.is_dir()), key=lambda i: ('전자' not in name_of(i), name_of(i))):
                fn = name_of(i); t = match(T, fn)
                if not t: lost.append(fn); continue
                try: take(t, (re.match(r'\s*\[(.+?)\]', os.path.basename(fn)) or [0, '?'])[1], fn, z.read(i))
                except Exception as e: t.setdefault('err', []).append(fn + ' ' + repr(e)[:100])
            os.remove(p); log('zip', gu, n)
        except Exception as e: log('zip 실패', gu, repr(e)[:200])
        time.sleep(1)
    json.dump({'targets': T, 'lost': lost}, open(os.path.join(OUT, 'index.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print('집', len(T), '· 자료 있는 집', sum(1 for t in T if t.get('items')), '· 그림', sum(len(t.get('items') or []) for t in T), '· 안 맞은 파일', len(lost))


if __name__ == '__main__':
    if '--names' in sys.argv: names()
    else: cand()
