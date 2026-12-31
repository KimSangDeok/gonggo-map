# -*- coding: utf-8 -*-
"""SH 청년 매입임대 새 회차(data/mi_round.json) 집들의 사진·평면도 후보 모으기
공고 첨부 '도면 및 사진(링크)' PDF 에 적힌 SH 웹하드(구마다 zip 하나 — 재공급)와 SH 전자팸플릿 게시판(신규공급)에서 받음. 공고가 신청자에게 받으라고 준 공개 자료.
zip 안 이름이 '[도면] 관악구 이도파크빌(남부순환로159길 35, 신림동 489-17).pdf' · '[사진] ….zip' · '[전자팸플릿] ….pdf' 꼴 → 주소로 우리 집(지도에 올리는 건물)과 맞춤
사용: python tools/mi_photos.py --names   → zip 안 파일 이름만 data/debug/mi_zip.json
      python tools/mi_photos.py --cand    → audit_out/mi/<번호>/NN.jpg(PDF 쪽 그림·사진) + audit_out/mi/index.json — photo-audit 갈래로만 올림(사이트에는 안 들어감).
        사람이(Claude) 보고 고른 것만 data/mi_photos/·data/mi_photos.json 으로 옮김
      python tools/mi_photos.py --zoom '자동차시장3길 93|6|.3,.6,.5,.75'   → 그 쪽의 그 자리만 크게 audit_out/mi/zoom_<n>.png
환경변수 LINKS='관악구=<lid> …' 를 주면 그 링크만"""
import io, json, os, re, sys, time, zipfile, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sources import S, log
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOST = 'https://webhard.i-sh.co.kr/pm/linkdown.htm'
PAM = 'https://www.i-sh.co.kr/app/lay2/program/S48T582C583/www/brd/m_134/list.do'
DL = 'https://www.i-sh.co.kr/app/com/file/innoFD.do'
OUT = os.path.join(ROOT, 'audit_out', 'mi')
MAXP, MAXI = 30, 12   # 집 하나에서 PDF 쪽(신규 도면은 15쪽 뒤에 '단위세대 평면도'가 있음) · (호수 이름이 없는) 사진 몇 장까지
HOP, EXP = 6, 3        # 이번 공고 호실 하나에서 사진 몇 장 · 건물 겉모습 몇 장
EXT = re.compile(r'(?<!내부)(?<!내부 )(?:전경|외관|외부|정면|배면|본건|건물)'); SUR = re.compile(r'주위|주변|도로|환경|접면'); BAD = re.compile(r'베란다|테라스|발코니|출입|옥탑|옥상|계단|승강|엘리|엘레|주차|기계|전기|소방|우편|택배|무인|복도|CCTV|태양|현판|간판|명판|분리수거|쓰레기|계량|보일러실?$', re.I)


def load(f): return json.load(open(os.path.join(ROOT, 'data', f), encoding='utf-8'))


def links():
    env = os.environ.get('LINKS', '').split()
    return dict(x.split('=', 1) for x in env) if env else (load('mi_round.json').get('zips') or {})


def name_of(i):   # zip 안 한글 이름: UTF-8 표시가 없으면 cp949
    if i.flag_bits & 0x800: return i.filename
    try: return i.filename.encode('cp437').decode('cp949')
    except Exception: return i.filename


def fetch(lid):
    for k in range(4):   # 웹하드가 가끔 502 를 냄(2026-12-28 영등포구가 통째 빠짐) → 쉬었다 다시
        f = tempfile.NamedTemporaryFile(suffix='.zip', delete=False); n = 0
        try:
            with S.post(HOST + '?lid=' + lid, data={'lid': lid, 'act': 'down', 'linkpwd': ''}, headers={'Referer': HOST + '?lid=' + lid}, timeout=600, stream=True) as r:
                r.raise_for_status()
                for b in r.iter_content(1 << 20): f.write(b); n += len(b)
            f.close(); return f.name, n, r.headers.get('content-type')
        except Exception as e:
            f.close(); os.remove(f.name); log('다시', lid, k, repr(e)[:120])
            if k == 3: raise
            time.sleep(20 * (k + 1))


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
        by[g['addr']]['tys'].append([g['ty'], g['m2s'], g['struct'], [int(re.sub(r'\D', '', h) or 0) for h in g['hos']]])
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


def hos_of(s, H):   # 파일 이름·사진 설명에 적힌 호수 가운데 이번 공고에 나온 호
    return sorted({int(x) for x in re.findall(r'(?<!\d)0?(\d{3,4})(?!\d)', s)} & H)


def choose(t, L):   # [(이름, 여는 함수)] 에서 고르기: 주택형마다 두 호실까지 호수(또는 '38.44㎡' 폴더 = 전용면적)가 적힌 사진 + 겉모습 + 둘레. 아무것도 안 적혀 있으면 골고루
    H = {h for x in t['tys'] for h in x[3]}; A = {a for x in t['tys'] for a in x[1]}; by = {}; out = []
    for i, (n, _) in enumerate(L):
        for h in hos_of(re.sub(r'[\d.]+\s*㎡', '', n), H): by.setdefault(h, []).append(i)
        for a in {float(q) for q in re.findall(r'(\d+\.\d+)\s*㎡', n)} & A: by.setdefault(a, []).append(i)
    for x in t['tys']:
        for h in [h for h in dict.fromkeys(list(x[3]) + list(x[1])) if h in by][:3 if any(isinstance(h, float) for h in by) else 2]:
            out += [(i, h) for i in by[h][:HOP]]
    used = {i for i, _ in out}; rest = [i for i in range(len(L)) if i not in used and not any(i in v for v in by.values())]
    ex = [i for i in rest if EXT.search(L[i][0]) and not BAD.search(L[i][0])][:EXP]; su = [i for i in rest if SUR.search(L[i][0]) and not BAD.search(L[i][0]) and i not in ex][:1]
    out += [(i, 0) for i in ex + su]
    if not by:
        oth = [i for i in rest if i not in ex and i not in su and not BAD.search(L[i][0])]; k = min(MAXI, len(oth))
        out += [(oth[round(j * (len(oth) - 1) / max(1, k - 1))], 0) for j in range(k)]
    seen = set(); return [(i, h) for i, h in out if not (i in seen or seen.add(i))]


def pics_in(pg):   # PDF 쪽 안의 사진 낱장 + 설명(사진 안 위쪽 이름표 — 전자팸플릿 — 없으면 바로 아래, 없으면 위): 사진대장·전자팸플릿용 → [(네모, 설명)]
    W, H = pg.rect.width, pg.rect.height; R = []; ln = []
    for b in pg.get_text('dict')['blocks']:
        for l in b.get('lines') or []:
            tx = ''.join(s['text'] for s in l['spans']).strip()
            if tx: ln.append((l['bbox'], tx))
    for im in pg.get_image_info():
        x0, y0, x1, y1 = im['bbox']; w, h = x1 - x0, y1 - y0
        if w < W * .18 or h < H * .1 or w * h > W * H * .8 or im['width'] < 300: continue
        if any(abs(x0 - a[0]) < 4 and abs(y0 - a[1]) < 4 for a, _ in R): continue
        ov = [(b, t) for b, t in ln if min(b[2], x1) - max(b[0], x0) > 0]; inn = [t for b, t in ov if b[1] >= y0 - 2 and b[3] < y0 + (y1 - y0) * .3]; under = [(b[1] - y1, t) for b, t in ov if -4 <= b[1] - y1 < 45]; over = [(y0 - b[3], t) for b, t in ov if -4 <= y0 - b[3] < 45]
        R.append(((x0, y0, x1, y1), ' '.join(inn[:2]) or ' '.join(t for _, t in sorted(under)[:2]) or ' '.join(t for _, t in sorted(over)[:2])))
    return R


def photo_like(im):   # 흰 바탕 도면이 아니라 사진인지
    s = im.convert('RGB').resize((60, 60)); px = list(s.getdata()); return sum(1 for p in px if min(p) > 235) < 0.45 * len(px)


def hwpx(z):   # 한글 문서 안 사진: 문서에 나온 차례대로 (이름 = 사진 바로 뒤 글 — 사진대장은 설명이 사진 아래. 없으면 앞 글)
    ids = dict(re.findall(r'<opf:item[^>]*?id="([^"]+)"[^>]*?href="([^"]+)"', z.read('Contents/content.hpf').decode('utf-8', 'replace'))); L = []; names = set(z.namelist())
    for f in sorted(n for n in names if re.match(r'Contents/section\d+\.xml$', n)):
        tok = [(a.strip(), b) for a, b in re.findall(r'<hp:t>([^<]*)</hp:t>|binaryItemIDRef="([^"]+)"', z.read(f).decode('utf-8', 'replace')) if a.strip() or b]
        for i, (a, b) in enumerate(tok):
            if not b or b not in ids: continue
            p = next((x for x, y in reversed(tok[:i]) if x), ''); q = next((x for x, y in tok[i + 1:] if x), ''); h = ids[b] if ids[b] in names else 'Contents/' + ids[b]
            if h in names: L.append(((q or p)[:40], h))
    return L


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
        if kind != '도면':   # 사진대장·전자팸플릿 쪽에서 사진만 낱장으로 + 설명
            P = [(cap, (n, r)) for n, pg in enumerate(d) for r, cap in pics_in(pg)]; t.setdefault('names', []).extend('%d쪽 %s' % (v[0] + 1, c) for c, v in P)
            for i, h in choose(t, P):
                n, r = P[i][1]; z = min(4, 1200 / max(r[2] - r[0], r[3] - r[1])); pm = d[n].get_pixmap(matrix=fitz.Matrix(z, z), clip=fitz.Rect(r)); im = Image.frombytes('RGB', (pm.width, pm.height), pm.samples)
                if photo_like(im): b, sz = shrink(im, 1200, 68); add(t, '사진', fn, b, sz, {'pg': n + 1, 'n': P[i][0], 'ho': h})
    elif low.endswith(('.zip', '.hwpx')):
        z = zipfile.ZipFile(io.BytesIO(raw)); L = sorted((i for i in z.infolist() if not i.is_dir()), key=lambda i: name_of(i))
        im = hwpx(z) if low.endswith('.hwpx') else [(name_of(i), i) for i in L if re.search(r'\.(jpe?g|png|bmp|webp)$', name_of(i), re.I)]
        t.setdefault('names', []).extend(n for n, _ in im[:400])
        for i, h in choose(t, im):
            try: b, sz = shrink(Image.open(io.BytesIO(z.read(im[i][1]))), 1200, 68); add(t, kind, fn, b, sz, {'n': im[i][0], 'ho': h})
            except Exception as e: t.setdefault('err', []).append(im[i][0] + ' ' + repr(e)[:80])
        for i in L:
            if low.endswith('.zip') and name_of(i).lower().endswith(('.pdf', '.zip')): take(t, kind, name_of(i), z.read(i))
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


def zoom(q):   # 층 전체를 한 장에 그려 한 집이 손톱만 한 도면을 크게(2026-12-31 자동차시장3길 93: 44m 건물이 595px). q = '주소 조각|쪽|x0,y0,x1,y1(그림 비율)' 을 ; 로
    import fitz
    os.makedirs(OUT, exist_ok=True); W = [x.split('|') for x in q.split(';') if x.strip()]
    for gu, lid in links().items():
        p, n, ct = fetch(lid); z = zipfile.ZipFile(p)
        for i in z.infolist():
            fn = name_of(i)
            if not fn.lower().endswith('.pdf') or not any(sq(w[0]) in sq(fn) for w in W): continue
            d = fitz.open(stream=z.read(i), filetype='pdf')
            for k, w in enumerate(W):
                if sq(w[0]) not in sq(fn) or int(w[1]) > len(d): continue
                pg = d[int(w[1]) - 1]; r = pg.rect; a = [float(v) for v in w[2].split(',')]; c = fitz.Rect(r.x0 + r.width * a[0], r.y0 + r.height * a[1], r.x0 + r.width * a[2], r.y0 + r.height * a[3]); s = 2200 / max(c.width, c.height)
                pg.get_pixmap(matrix=fitz.Matrix(s, s), clip=c).save(os.path.join(OUT, 'zoom_%d.png' % k)); log('크게', fn, w[1], w[2], round(s, 1))
        os.remove(p)


if __name__ == '__main__':
    if '--zoom' in sys.argv: zoom(sys.argv[sys.argv.index('--zoom') + 1])
    elif '--names' in sys.argv: names()
    else: cand()
