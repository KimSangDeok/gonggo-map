#!/usr/bin/env python3
"""상상도 한 장: 원본 도면 옆에 같은 크기로 바로 위에서 본 입체(tools/room3d.py) — 넓은 집은 위아래로
쓰는 법: python tools/room3d_sheet.py <그림(png·json) 폴더> [열쇠 …]        만들어 data/room3d/ 와 data/room3d.json 에
        python tools/room3d_sheet.py check <낼 폴더> [열쇠 …] [src=자료.json]  도면 위에 읽은 벽·문·창·가구를 겹쳐 봄(그리기 전에 꼭)
자료 = data/plan_easy.json(쉬운 평면도가 있는 집)·data/room3d_src.json(원본이 이미 쉬운 집) 의 그 집: im = [원본 그림, 바로 세운 각도, 1px 가 몇 mm, 왼쪽 위 벽 중심선 자리 x, y(px)] · r3 = 가구·설비(끝에 '?' = 도면에 없어 넣어 본 자리) · by = 도면 낸 곳
그림 안에 '상상도 · 실제 모습 아님'을 적음(그림만 따로 저장돼도 실제 사진으로 오해하지 않게). 방마다 그린 그림은 2026-12-30 '방마다 상세까지는 필요 없겠다'로 뺌."""
import json, math, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import room3d_geo as G
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, 'data', 'room3d'); RJ = os.path.join(ROOT, 'data', 'room3d.json')
slug = G.slug
FN = lambda s: ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc', s)
PAD = 280   # 집 둘레 여백(mm) — room3d.py 와 같게


def upright(it):
    f, a, mm, ox, oy = it['im'][:5]; im = Image.open(os.path.join(ROOT, f)).convert('RGB'); return im.rotate(a, Image.BICUBIC, expand=True, fillcolor=(255, 255, 255)) if a else im


def crop(im, it, box, W, H, sc=1):   # 도면에서 box(mm) 만큼을 W×H 로
    f, a, mm, ox, oy = it['im'][:5]; pd = 400; p = Image.new('RGB', (im.width + 2 * pd, im.height + 2 * pd), (255, 255, 255)); p.paste(im, (pd, pd)); b = [pd + ox + box[0] / mm, pd + oy + box[1] / mm, pd + ox + box[2] / mm, pd + oy + box[3] / mm]
    return p.transform((round(W * sc), round(H * sc)), Image.EXTENT, b, Image.BICUBIC)


def check(key, it, d):
    x0, y0, x1, y1 = G.bbox(it); b = [x0 - 700, y0 - 700, x1 + 700, y1 + 700]; k = 1500 / max(b[2] - b[0], b[3] - b[1]); W, H = round((b[2] - b[0]) * k), round((b[3] - b[1]) * k); im = crop(upright(it), it, b, W, H).point(lambda v: 120 + v * 135 // 255); o = Image.new('RGBA', im.size, (0, 0, 0, 0)); g = ImageDraw.Draw(o); X = lambda x: (x - b[0]) * k; Y = lambda y: (y - b[1]) * k
    for r in it['rooms']:
        P = [(X(x), Y(y)) for x, y in G.poly(r)]
        if r['k'] == 'fix': g.polygon(P, fill=(255, 140, 0, 70), outline=(220, 100, 0, 255))
        elif G.solid(r): g.polygon(P, fill=(90, 90, 90, 90))
        c = (sum(p[0] for p in P) / len(P), sum(p[1] for p in P) / len(P)); g.text((c[0] - 30, c[1] - 12), r['t'], fill=(120, 40, 160, 255) if r['k'] != 'fix' else (170, 80, 0, 255), font=FN(20))
    for a0, c0, a1, c1, th, t, *_ in G.walls(it):
        L = math.hypot(a1 - a0, c1 - c0) or 1; nx, ny = -(c1 - c0) / L * th / 2, (a1 - a0) / L * th / 2; g.polygon([(X(a0 + nx), Y(c0 + ny)), (X(a1 + nx), Y(c1 + ny)), (X(a1 - nx), Y(c1 - ny)), (X(a0 - nx), Y(c0 - ny))], fill=(230, 0, 40, 95) if t == 'full' else (0, 170, 60, 130))
    for q in it.get('doors') or []: h = (X(q['x']), Y(q['y'])); L = math.hypot(q['dx'], q['dy']); g.line([h, (X(q['x'] + q['dx']), Y(q['y'] + q['dy']))], fill=(0, 60, 255, 170), width=5); g.line([h, (X(q['x'] + q['sx'] * L), Y(q['y'] + q['sy'] * L))], fill=(0, 60, 255, 255), width=4); g.ellipse([h[0] - 6, h[1] - 6, h[0] + 6, h[1] + 6], fill=(0, 60, 255, 255))
    for s in it.get('slides') or []: g.line([(X(s[0]), Y(s[1])), (X(s[2]), Y(s[3]))], fill=(0, 190, 220, 230), width=7)
    for s in it.get('opens') or []: g.line([(X(s[0]), Y(s[1])), (X(s[2]), Y(s[3]))], fill=(250, 200, 0, 255), width=5)
    for q in it.get('r3') or []:
        N, dr, w, dp = size(q)
        if q[0] == 'gl': g.line([X(N[0]), Y(N[1]), X(N[2]), Y(N[3])], fill=(0, 170, 220, 255), width=5); c = (X(N[0]), Y(N[1]))
        elif len(N) >= 4: g.rectangle([X(min(N[0], N[2])), Y(min(N[1], N[3])), X(max(N[0], N[2])), Y(max(N[1], N[3]))], outline=(150, 0, 200, 255), width=3); c = (X((N[0] + N[2]) / 2), Y((N[1] + N[3]) / 2))
        else: B = rect(N[0], N[1], dr, w, dp, q[0] in ('rt', 'dt', 'pl')); g.rectangle([X(B[0]), Y(B[1]), X(B[2]), Y(B[3])], outline=(150, 0, 200, 255), width=3); c = (X((B[0] + B[2]) / 2), Y((B[1] + B[3]) / 2))
        g.text((c[0] - 12, c[1] - 12), q[0], fill=(150, 0, 200, 255), font=FN(18))
    im = Image.alpha_composite(im.convert('RGBA'), o).convert('RGB'); ImageDraw.Draw(im).text((8, 4), f"{it['name']} {it['ty']} {it['m2']}㎡", fill=(200, 0, 0), font=FN(24)); im.save(os.path.join(d, 'chk_' + slug(key) + '.png')); return im


SZ = {'wc': (370, 660), 'ba': (500, 400), 'sh': (170, 160), 'bq': (1580, 2050), 'bs': (1180, 2050), 'so': (1600, 810), 'dk': (1100, 960), 'lo': (1200, 366), 'bk': (800, 300), 'hn': (1000, 520), 'wa': (600, 625), 'bo': (440, 300), 'rt': (540, 540), 'dt': (750, 1360), 'pl': (300, 300)}


def size(q):   # r3 한 줄 → (숫자들 mm, 방향, 폭, 깊이)
    N = [v for v in q[1:] if not isinstance(v, str)]; dr = next((v for v in q[1:] if v in ('n', 'e', 's', 'w')), 's'); w, dp = SZ.get(q[0], (0, 0)); return N, dr, (N[2] if len(N) == 3 else w), dp


def rect(x, y, d, w, dp, mid=False):   # mid = 가운데를 적는 것(식탁·탁자·화분)
    if mid: a, b = (w, dp) if d in 'ns' else (dp, w); return (x - a / 2, y - b / 2, x + a / 2, y + b / 2)
    return {'s': (x - w / 2, y, x + w / 2, y + dp), 'n': (x - w / 2, y - dp, x + w / 2, y), 'e': (x, y - w / 2, x + dp, y + w / 2), 'w': (x - dp, y - w / 2, x, y + w / 2)}[d]


def cad(it, box, W, H):   # 원본 도면을 입체와 같은 자리·크기로 — 한 층 전체 도면(HUG)은 옆집·복도를 흐리게
    im = crop(upright(it), it, box, W, H, 2); k = W * 2 / (box[2] - box[0]); up = k * it['im'][2]; im = im.filter(ImageFilter.UnsharpMask(max(1, up * .7), 70, 2)); one = len(it['im']) > 5   # 'c' = 이 집만 그린 색 도면
    if not one:
        m = Image.new('L', (W * 2, H * 2), 0); g = ImageDraw.Draw(m)
        for q in G.body(it): g.polygon([((x - box[0]) * k, (y - box[1]) * k) for x, y in G.poly(q)], fill=255)
        for q in it['rooms']:
            if q['k'] == 'fix': g.polygon([((x - box[0]) * k, (y - box[1]) * k) for x, y in G.poly(q)], fill=255)
        e = round(190 * k); m = m.resize((m.width // 4, m.height // 4)).filter(ImageFilter.MaxFilter(max(3, e // 4 * 2 + 1))).resize(im.size); m = (.25 + np.asarray(m).astype(float) / 255 * .75)[..., None]; im = Image.fromarray((255 - (255 - np.asarray(im).astype(float)) * m).astype('uint8'))
    return im.resize((W, H), Image.LANCZOS)


def labels(it, k, big):   # 입체 위 이름표 [글, 덧글, 도면 mm x, y, 글자 크기]
    out = []; B = []; hit = lambda q: any(q[0] < p[2] and p[0] < q[2] and q[1] < p[3] and p[1] < q[3] for p in B)
    def put(t, s, x, y, fs, must):
        for f in range(fs, fs - 9 if must else fs - 5, -2):
            w = max(FN(f).getlength(t), FN(f - 5).getlength(s) if s else 0) + 16; h = f * 1.3 * (2 if s else 1) + 4; q = [x * k - w / 2, y * k - h / 2, x * k + w / 2, y * k + h / 2]
            if not hit(q): B.append(q); out.append([t, s, x, y, f]); return True
        if s: return put(t, '', x, y, fs, must)
        if must: B.append(q); out.append([t, s, x, y, fs - 8])
    for r in sorted(it['rooms'], key=lambda r: r['k'] == 'fix'):
        P = G.poly(r); n = len(P); A = sum(P[i][0] * P[(i + 1) % n][1] - P[(i + 1) % n][0] * P[i][1] for i in range(n)) / 2; cx, cy = (sum((P[i][j] + P[(i + 1) % n][j]) * (P[i][0] * P[(i + 1) % n][1] - P[(i + 1) % n][0] * P[i][1]) for i in range(n)) / (6 * A) for j in (0, 1))
        if G.solid(r): continue
        q = r.get('l3') or [0, 0]; bw = max(p[0] for p in P) - min(p[0] for p in P); bh = max(p[1] for p in P) - min(p[1] for p in P)
        if r['k'] == 'fix':
            if any(k in r['t'] for k in ('싱크', '레인지', '가스', '책상')) or r.get('l3') is False: continue
            fs = big - 9; w = FN(fs - 4).getlength(r['t']) + 10
            if max(bw, bh) * k > w * .62 and min(bw, bh) * k > 20: put(r['t'], '', cx + q[0], cy + q[1], fs, False)
            continue
        s = r.get('sub3') or ''
        if not s and r.get('sz') and not r.get('nosz') and r['k'] in ('live', 'bed', 'kit'): s = '%.1f×%.1fm' % (r['sz'][0] / 1000, r['sz'][1] / 1000)
        if not s and 'w' in r and not r.get('sz') and not r.get('nosz') and r['k'] == 'bed': s = '%.1f×%.1fm' % ((r['w'] - 130) / 1000, (r['h'] - 130) / 1000)
        small = r['k'] not in ('live', 'bed', 'kit'); fs = big - (7 if small else 0); w = FN(fs).getlength(r['t']) + 14
        while w > bw * k * 1.12 and fs > 21: fs -= 1; w = FN(fs).getlength(r['t']) + 14
        if s and FN(fs - 5).getlength(s) + 14 > bw * k * 1.25: s = ''
        put(r['t'], s, cx + q[0], cy + q[1], fs, True)
    return out


def words(it):   # 무엇이 도면이고 무엇이 지어낸 것인지 — 짧게
    R = it.get('r3') or []; NM = {'wc': '변기', 'ba': '세면대', 'tub': '욕조', 'si': '싱크대', 'ho': '싱크대', 'ho2': '싱크대', 'ct': '싱크대', 'wa': '세탁기', 'bo': '보일러', 'fr': '냉장고', 'cl': '붙박이장'}; q = lambda c: '?' in c; uniq = lambda L: list(dict.fromkeys(L)); FT = lambda t: '싱크대' if any(k in t for k in ('싱크', '레인지', '조리', '가스')) else '붙박이장' if any(k in t for k in ('장', '선반', '수납')) and '신발' not in t and '냉장' not in t else t
    fx = [FT(r['t']) for r in it['rooms'] if r['k'] == 'fix']; dr = uniq(fx + [NM[c[0]] for c in R if c[0] in NM and not q(c)]); no = [n for n in uniq([NM[c[0]] for c in R if c[0] in NM and q(c)]) if n not in dr]
    m = lambda v: ('%.1f' % (v / 1000)).rstrip('0').rstrip('.'); K = [c[0] for c in R]; F = [n for k, n in (('bq', '2인 침대 1.5×2.0m'), ('bs', '1인 침대 1.1×2.0m')) if k in K]; so = [size(c)[2] for c in R if c[0] == 'so']; F += ['소파 폭 %sm' % m(so[0])] if so else []; dt = [size(c)[2] for c in R if c[0] == 'dt']; F += ['식탁'] if dt else []; F += [n for k, n in (('dk', '책상'), ('hn', '옷걸이'), ('lo', '서랍장'), ('bk', '책장')) if k in K]
    return dict(**({'nt': it['nt3']} if it.get('nt3') else {}), plan='방 크기, 창과 문' + (', ' + '·'.join(dr) + ' 자리' if dr else '') + ' — ' + (it.get('acc') or '도면에 치수가 없어 전용면적에 맞춰 잼(10%쯤 다를 수 있음)'), made='벽·바닥·타일 색, 샤워기' + (', ' + '·'.join(no) + ' 자리(도면에 안 나옴)' if no else ''), furn=' · '.join(F) + ' — 들어가는지 보려고 실제 크기로', none=it['none3'] if 'none3' in it else '' if 'wa' in K or any('세탁' in x for x in fx) else '세탁기 자리는 도면에 없음')


def sheet(key, it, src, out, scale=1):
    sl = slug(key); M = json.load(open(f'{src}/{sl}.json')); W, H = M['W'], M['H']; box = [M['x0'] * 1000, M['y0'] * 1000, (M['x0'] + M['w']) * 1000, (M['y0'] + M['h']) * 1000]; side = W / H <= 1.12; PWd = 1680; mg = 46; gap = 48
    pw = (PWd - 2 * mg - gap) / 2 if side else PWd - 2 * mg; ph = pw * H / W; lim = 1800 if side else 1040
    if ph > lim: pw, ph = lim * W / H, lim
    y0 = 172; col = (PWd - 2 * mg - gap) / 2; px = [mg + (col - pw) / 2, mg + col + gap + (col - pw) / 2] if side else [(PWd - pw) / 2] * 2; py = [y0, y0] if side else [y0, y0 + ph + 84]; HH = round(py[1] + ph + 78); k = pw / (box[2] - box[0]); w = words(it)
    with tempfile.TemporaryDirectory() as d:
        cad(it, box, round(pw), round(ph)).save(d + '/cad.png'); m2 = it['m2']; by = it.get('by') or 'HUG'
        h = f'<div style="position:relative;width:{PWd}px;height:{HH}px"><div style="position:absolute;left:{mg}px;right:{mg}px;top:22px;font-size:44px;font-weight:800;white-space:nowrap">{it["name"]} {it["ty"]} <span style="font-size:34px;font-weight:600;color:#4A5563">전용 {m2}㎡({m2 / 3.3058:.1f}평)</span></div>'
        for i, (a, c) in enumerate(((by + ' 원본 도면', '#1F2328'), ('상상도 · 실제 모습 아님', '#B3262B'))): h += f'<div style="position:absolute;left:{px[i] if side else 0:.0f}px;width:{pw if side else PWd:.0f}px;top:{py[i] - 68:.0f}px;text-align:center;font-size:40px;font-weight:800;color:{c}"><span style="white-space:nowrap">{a}</span></div>'
        h += f'<img src="file://{d}/cad.png" style="position:absolute;left:{px[0]:.0f}px;top:{py[0]:.0f}px;width:{pw:.0f}px;height:{ph:.0f}px"><img src="file://{os.path.abspath(src)}/{sl}.png" style="position:absolute;left:{px[1]:.0f}px;top:{py[1]:.0f}px;width:{pw:.0f}px;height:{ph:.0f}px">'
        for a, b, x, y, fs in labels(it, k, 34 if k > .15 else 30 if k > .1 else 27): h += f'<div style="position:absolute;left:{px[1] + (x - box[0]) * k:.0f}px;top:{py[1] + (y - box[1]) * k:.0f}px;transform:translate(-50%,-50%);background:rgba(255,255,255,.88);border-radius:8px;padding:1px 7px 3px;font-size:{fs}px;font-weight:800;line-height:1.2;text-align:center;white-space:nowrap">{a}{"<br><span style=font-weight:600;font-size:" + str(fs - 5) + "px>" + b + "</span>" if b else ""}</div>'
        h += f'<div style="position:absolute;left:0;right:0;top:{py[1] + ph + 12:.0f}px;text-align:center;font-size:31px;font-weight:600;color:#4A5563;white-space:nowrap">{"같은 크기로 나란히 놓음" if side else "위아래를 같은 크기로 놓음"} {"" if len(it["im"]) > 5 else " · 도면의 옆집은 흐리게 함"} · 가구는 넣어 본 것{" · 욕실 설비 자리는 어림" if "변기" in w["made"] else ""}</div></div>'
        open(d + '/a.html', 'w', encoding='utf-8').write("<!doctype html><meta charset=\"utf-8\"><style>*{box-sizing:border-box;margin:0}body{background:#fff;font-family:'Noto Sans KR','Noto Sans CJK KR','Apple SD Gothic Neo',sans-serif;color:#1F2328;word-break:keep-all}</style>" + h)
        js = f"const {{chromium}}=require('playwright');(async()=>{{const b=await chromium.launch({{args:['--allow-file-access-from-files']}});const p=await b.newPage({{viewport:{{width:{PWd},height:{HH}}},deviceScaleFactor:{scale}}});await p.goto('file://{d}/a.html');await p.waitForTimeout(300);await p.screenshot({{path:'{d}/a.png'}});await b.close()}})().catch(e=>{{console.error(e);process.exit(1)}})"
        subprocess.run(['node', '-e', js], check=True); im = Image.open(d + '/a.png').convert('RGB'); im.save(out, 'JPEG', quality=84, optimize=True, progressive=True)
    return im, w


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if '=' not in x]; op = dict(x.split('=', 1) for x in sys.argv[1:] if '=' in x and not x.startswith(('mi:', 'jeon:', 'ya:'))); ck = a and a[0] == 'check'; a = a[1:] if ck else a; src = a[0]; I = G.load(ROOT, op.get('src')); keys = a[1:] or [k for k, v in I.items() if v.get('r3') and v.get('im') and (ck or os.path.exists(f'{src}/{slug(k)}.png'))]
    if ck: os.makedirs(src, exist_ok=True); [check(k, I[k], src) for k in keys]; print(len(keys), '곳'); sys.exit()
    out = op.get('out') or OUT; os.makedirs(out, exist_ok=True); R = json.load(open(RJ, encoding='utf-8')) if os.path.exists(RJ) else {'items': {}}
    for k in keys:
        im, w = sheet(k, I[k], src, f'{out}/{slug(k)}.jpg'); t = im.resize((840, round(im.height * 840 / im.width)), Image.LANCZOS); t.save(f'{out}/{slug(k)}_t.jpg', 'JPEG', quality=80, optimize=True, progressive=True); print(k, im.size, os.path.getsize(f'{out}/{slug(k)}.jpg') // 1024, 'KB')
        R['items'][k] = {'u': f'data/room3d/{slug(k)}.jpg', 'th': f'data/room3d/{slug(k)}_t.jpg', 'w': im.width, 'h': im.height, **w}
    if not op.get('out'): json.dump(R, open(RJ, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
