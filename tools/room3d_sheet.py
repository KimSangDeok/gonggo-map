#!/usr/bin/env python3
"""상상도 한 장: 쉬운 평면도 옆에 같은 크기로 바로 위에서 본 입체(tools/room3d.py) 
쓰는 법: python tools/room3d_sheet.py <그림(png·json) 폴더> [열쇠 …]        만들어 data/room3d/ 와 data/room3d.json 에
        python tools/room3d_sheet.py check <낼 폴더> [열쇠 …] [src=자료.json]  도면 위에 읽은 벽·문·창·가구를 겹쳐 봄(그리기 전에 꼭)
자료 = data/plan_easy.json(쉬운 평면도가 있는 집)·data/room3d_src.json(원본이 이미 쉬운 집) 의 그 집: im = [원본 그림, 바로 세운 각도, 1px 가 몇 mm, 왼쪽 위 벽 중심선 자리 x, y(px)] · r3 = 가구·설비(끝에 '?' = 도면에 없어 넣어 본 자리) · by = 도면 낸 곳
그림 안에 '상상도 · 실제 모습 아님'을 적음(그림만 따로 저장돼도 실제 사진으로 오해하지 않게). 방마다 그린 그림은 2026-12-30 '방마다 상세까지는 필요 없겠다'로 뺌. 옆 그림은 처음엔 원본 도면이었는데 같은 날 '쉬운평면도 옆에 상상도를 놔야지. 전체수정해'로 바꿈(원본은 상세의 평면도 칸에 그대로)."""
import json, math, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import room3d_geo as G, plan_easy as PE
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
        elif dr.isdigit():   # 비스듬히 놓은 것
            a = math.radians(int(dr) - 90); B = [(X(N[0] + u * math.cos(a) - v * math.sin(a)), Y(N[1] + u * math.sin(a) + v * math.cos(a))) for u, v in ((-w / 2, 0), (w / 2, 0), (w / 2, dp), (-w / 2, dp))]; g.polygon(B, outline=(150, 0, 200, 255), width=3); c = (sum(p[0] for p in B) / 4, sum(p[1] for p in B) / 4)
        else: B = rect(N[0], N[1], dr, w, dp, q[0] in ('rt', 'dt', 'pl')); g.rectangle([X(B[0]), Y(B[1]), X(B[2]), Y(B[3])], outline=(150, 0, 200, 255), width=3); c = (X((B[0] + B[2]) / 2), Y((B[1] + B[3]) / 2))
        g.text((c[0] - 12, c[1] - 12), q[0], fill=(150, 0, 200, 255), font=FN(18))
    im = Image.alpha_composite(im.convert('RGBA'), o).convert('RGB'); ImageDraw.Draw(im).text((8, 4), f"{it['name']} {it['ty']} {it['m2']}㎡", fill=(200, 0, 0), font=FN(24)); im.save(os.path.join(d, 'chk_' + slug(key) + '.png')); return im


SZ = {'wc': (370, 660), 'ba': (500, 400), 'sh': (170, 160), 'bq': (1580, 2050), 'bs': (1180, 2050), 'so': (1600, 810), 'dk': (1100, 960), 'lo': (1200, 366), 'bk': (800, 300), 'hn': (1000, 520), 'wa': (600, 625), 'bo': (440, 300), 'rt': (540, 540), 'dt': (750, 1360), 'pl': (300, 300)}


def size(q):   # r3 한 줄 → (숫자들 mm, 방향, 폭, 깊이)
    N = [v for v in q[1:] if not isinstance(v, str)]; dr = next((v for v in q[1:] if v in ('n', 'e', 's', 'w') or isinstance(v, str) and v.isdigit()), 's'); w, dp = SZ.get(q[0], (0, 0)); return N, dr, (N[2] if len(N) == 3 else w), dp


def rect(x, y, d, w, dp, mid=False):   # mid = 가운데를 적는 것(식탁·탁자·화분)
    if mid: a, b = (w, dp) if d in 'ns' else (dp, w); return (x - a / 2, y - b / 2, x + a / 2, y + b / 2)
    return {'s': (x - w / 2, y, x + w / 2, y + dp), 'n': (x - w / 2, y - dp, x + w / 2, y), 'e': (x, y - w / 2, x + dp, y + w / 2), 'w': (x - dp, y - w / 2, x, y + w / 2)}[d]


def names(it, k):   # 쉬운 평면도의 이름·크기·넓이 — 이 그림에서 읽히는 크기(px)로, 벽·붙박이·문 여는 자리를 비켜 빈 곳에
    x0, y0, x1, y1 = G.bbox(it); c = 40; X, Y = lambda x: (x - x0) / c + 6, lambda y: (y - y0) / c + 6; S = (int((x1 - x0) / c) + 13, int((y1 - y0) / c) + 13); out = []; cover = []; R = it['rooms']
    pg = lambda P: abs(sum(P[i][0] * P[(i + 1) % len(P)][1] - P[(i + 1) % len(P)][0] * P[i][1] for i in range(len(P)))) / 2; sq = lambda v: f'{v:.1f}㎡·{v / 3.3058:.1f}평'
    def text(L, x, y, lh=1.2):   # L = [(글, px, 굵기, 색)] 가운데 맞춤
        t = y - sum(f * lh for _, f, *_ in L) / k / 2
        for g, f, w, col in L: out.append(f'<text x="{x:.0f}" y="{t + f * .98 / k:.0f}" font-size="{f / k:.1f}" font-weight="{w}" fill="{col}" text-anchor="middle">{g}</text>'); t += f * lh / k
    def spot(free, w, h, cx, cy):   # free(참 = 빈 칸)에 w×h(mm)가 들어가는 자리 — 둘레가 넉넉한 곳 먼저, 그다음 가운데에 가까운 곳
        I = np.pad(np.cumsum(np.cumsum(~free, 0), 1), ((1, 0), (1, 0)))
        for g in (260, 160, 80, 0):
            a, b = math.ceil((w + 2 * g) / c), math.ceil((h + 2 * g) / c)
            if a >= S[0] or b >= S[1]: continue
            q = I[b:, a:] - I[:-b, a:] - I[b:, :-a] + I[:-b, :-a]; ys, xs = np.where(q == 0)
            if len(ys): px, py = (xs + a / 2 - 6) * c + x0, (ys + b / 2 - 6) * c + y0; i = int(np.argmin((px - cx) ** 2 + (py - cy) ** 2)); return float(px[i]), float(py[i])
    for r in R:
        if r['k'] in ('fix', 'out') or r['t'] in ('', '벽'): continue
        P = G.poly(r); m = Image.new('L', S, 0); g = ImageDraw.Draw(m); g.polygon([(X(x), Y(y)) for x, y in P], fill=255); m = m.filter(ImageFilter.MinFilter(5)); bare = np.asarray(m) > 0; g = ImageDraw.Draw(m); A = pg(P)
        for q in R:
            if q is not r and q.get('pts') and q['k'] != 'fix' and pg(G.poly(q)) < A: g.polygon([(X(x), Y(y)) for x, y in q['pts']], fill=0)
            elif q is not r and (q['k'] == 'fix' or pg(G.poly(q)) < A): z = G.poly(q); g.rectangle([X(min(p[0] for p in z)) - 1, Y(min(p[1] for p in z)) - 1, X(max(p[0] for p in z)) + 1, Y(max(p[1] for p in z)) + 1], fill=0)
        for a, b, e, d in it.get('walls') or []: g.line([(X(a), Y(b)), (X(e), Y(d))], fill=0, width=5)   # 방 안에 서 있는 벽
        hard = np.asarray(m) > 0
        for i, d in enumerate(it.get('doors') or []):
            if G.is_entry(it, d): continue
            L = math.hypot(d['dx'], d['dy']); u, v = math.atan2(d['dy'], d['dx']), math.atan2(d['sy'], d['sx']); v = v - 2 * math.pi if v - u > math.pi else v + 2 * math.pi if u - v > math.pi else v
            g.polygon([(X(d['x']), Y(d['y']))] + [(X(d['x'] + math.cos(u + (v - u) * j / 8) * L), Y(d['y'] + math.sin(u + (v - u) * j / 8) * L)) for j in range(9)], fill=0)
        soft = np.asarray(m) > 0; big = r['k'] in ('live', 'bed', 'kit'); f = (44, 33, 28) if big else (33, 25, 25); ink, mut = PE.INK, '#4A5563'
        if G.solid(r) or r['k'] == 'entry': add = []
        elif r.get('sub') and '×' in r['sub'] or r.get('sub') and not r.get('pts'): add = r['sub'].split(' · ')
        elif r.get('pts'): per = sum(math.dist(P[i], P[(i + 1) % len(P)]) for i in range(len(P))); z = G.dims(r, .9 if r['k'] == 'kit' else .75) if r['k'] in ('bed', 'kit') else ''; add = ([z] if z else []) + (['약 ' + sq((A - per * 65) / 1e6)] if big else [])
        else: z = r.get('sz') or [r['w'] - 130, r['h'] - 130]; add = [f'{z[0] / 1000:.1f}×{z[1] / 1000:.1f}m'] + ([sq(z[0] * z[1] / 1e6)] if big else [])
        L0 = [(r['t'], f[0], 800, ink)] + [(t, f[1] if i == 0 and '㎡' not in t else f[2], 700, '#2F3743' if i == 0 and '㎡' not in t else mut) for i, t in enumerate(add)]
        cx, cy = (min(p[0] for p in P) + max(p[0] for p in P)) / 2, (min(p[1] for p in P) + max(p[1] for p in P)) / 2; done = False
        for M, V in ((soft, [(n, e) for n in range(len(L0), 0, -1) for e in ((1, .9, .8, .72) if n > 1 else (1, .9, .8, .7, .62))]), (hard, [(1, .8), (1, .62), (1, .52)]), (bare, [(1, .8), (1, .62), (1, .52)])):   # bare = 붙박이를 덮고라도(벽장만 있는 좁은 칸) — 그 붙박이 이름은 안 적음
            for n, e in V:
                L = [(t, max(17, round(v * e)), w, q) for t, v, w, q in L0[:n]]; w = max(FN(v).getlength(t) for t, v, *_ in L) / k + 170; h = sum(v * 1.2 for _, v, *_ in L) / k; z = spot(M, w, h, cx, cy)
                if z: text(L, *z); done = True; break
            if done: break
        if done and M is bare: cover.append((z[0] - w / 2, z[1] - h / 2, z[0] + w / 2, z[1] + h / 2))
        if not done and not G.solid(r): text([(r['t'], 17, 800, ink)], cx, cy)
    seen = {}; R = [r for r in R if not (r['k'] == 'fix' and any(r['x'] < c1 and a1 < r['x'] + r['w'] and r['y'] < d1 and b1 < r['y'] + r['h'] for a1, b1, c1, d1 in cover))]
    for r in sorted((r for r in R if r['k'] == 'fix'), key=lambda r: -r['w'] * r['h']):   # 붙박이 이름: 싱크대는 큰 칸 하나만 · 좁으면 세로로 · 안 들어가면 안 적음
        w, h, t = (r['w'] - 45) * k, (r['h'] - 45) * k, r['t'].replace('싱크대·레인지', '싱크대').replace('싱크대·가스레인지', '싱크대'); cx, cy = r['x'] + 22 + r['w'] / 2, r['y'] + 22 + r['h'] / 2
        if t in seen and t.startswith('싱크'): continue
        f = next((f for f in (24, 22, 20, 18) if FN(f).getlength(t) <= w - 5 and f * 1.2 <= h), 0); v = next((f for f in (24, 22, 20, 18) if len(t.replace(' ', '')) * f * 1.05 <= h - 6 and f <= w - 3), 0) if len(t) < 6 else 0
        if f and f >= v - 2: text([(t, f, 700, '#5E523F')], cx, cy); seen[t] = (cx, cy)
        elif v: text([(ch, v, 700, '#5E523F') for ch in t if ch != ' '], cx, cy, 1.05); seen[t] = (cx, cy)
    return out


def plan(it, box, W, H):   # 쉬운 평면도를 입체와 같은 자리·크기로(현관문은 닫힌 문으로 — 여는 호가 그림 밖으로 나가므로)
    it = json.loads(json.dumps(it)); k = W / (box[2] - box[0]); o = PE.draw(it, [i for i, d in enumerate(it.get('doors') or []) if G.is_entry(it, d)]) + names(it, k)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box[0]:.0f} {box[1]:.0f} {box[2] - box[0]:.0f} {box[3] - box[1]:.0f}" width="{W:.0f}" height="{H:.0f}" style="display:block">' + ''.join(o) + '</svg>'


def labels(it, k, big):   # 입체 위 이름표 [글, 도면 mm x, y, 글자 크기] — 크기·넓이는 옆의 쉬운 평면도에 있음
    out = []; B = []; hit = lambda q: any(q[0] < p[2] and p[0] < q[2] and q[1] < p[3] and p[1] < q[3] for p in B)
    def put(t, x, y, fs, must):
        for f in range(fs, fs - 9 if must else fs - 5, -2):
            w = FN(f).getlength(t) + 16; h = f * 1.3 + 4; q = [x * k - w / 2, y * k - h / 2, x * k + w / 2, y * k + h / 2]
            if not hit(q): B.append(q); out.append([t, x, y, f]); return
        if must: B.append(q); out.append([t, x, y, fs - 8])
    for r in sorted(it['rooms'], key=lambda r: r['k'] == 'fix'):
        P = G.poly(r); n = len(P); A = sum(P[i][0] * P[(i + 1) % n][1] - P[(i + 1) % n][0] * P[i][1] for i in range(n)) / 2; cx, cy = (sum((P[i][j] + P[(i + 1) % n][j]) * (P[i][0] * P[(i + 1) % n][1] - P[(i + 1) % n][0] * P[i][1]) for i in range(n)) / (6 * A) for j in (0, 1))
        if G.solid(r) or not r['t'] or r['k'] == 'out': continue   # 공용 복도는 집 밖이라 안 적음(제목을 덮었음)
        q = r.get('l3') or [0, 0]; bw = max(p[0] for p in P) - min(p[0] for p in P); bh = max(p[1] for p in P) - min(p[1] for p in P)
        if r['k'] == 'fix':
            if any(k in r['t'] for k in ('싱크', '조리', '레인지', '인덕션', '가스', '책상')) or r.get('l3') is False: continue
            fs = big - 9; w = FN(fs - 4).getlength(r['t']) + 10
            if max(bw, bh) * k > w * .62 and min(bw, bh) * k > 20: put(r['t'], cx + q[0], cy + q[1], fs, False)
            continue
        fs = big - (7 if r['k'] not in ('live', 'bed', 'kit') else 0); w = FN(fs).getlength(r['t']) + 14
        while w > bw * k * 1.12 and fs > 21: fs -= 1; w = FN(fs).getlength(r['t']) + 14
        put(r['t'], cx + q[0], cy + q[1], fs, True)
    return out


def words(it):   # 무엇이 도면이고 무엇이 지어낸 것인지 — 짧게
    R = it.get('r3') or []; NM = {'wc': '변기', 'ba': '세면대', 'tub': '욕조', 'si': '싱크대', 'ho': '싱크대', 'ho2': '싱크대', 'ct': '싱크대', 'wa': '세탁기', 'bo': '보일러', 'fr': '냉장고', 'cl': '붙박이장'}; q = lambda c: '?' in c; uniq = lambda L: list(dict.fromkeys(L)); FT = lambda t: '싱크대' if any(k in t for k in ('싱크', '레인지', '인덕션', '조리', '가스')) else '붙박이장' if any(k in t for k in ('장', '선반', '수납')) and '신발' not in t and '냉장' not in t else t
    fx = [FT(r['t']) for r in it['rooms'] if r['k'] == 'fix']; dr = uniq(fx + [NM[c[0]] for c in R if c[0] in NM and not q(c)]); no = [n for n in uniq([NM[c[0]] for c in R if c[0] in NM and q(c)]) if n not in dr]
    m = lambda v: ('%.1f' % (v / 1000)).rstrip('0').rstrip('.'); K = [c[0] for c in R]; F = [n for k, n in (('bq', '2인 침대 1.5×2.0m'), ('bs', '1인 침대 1.1×2.0m')) if k in K]; so = [size(c)[2] for c in R if c[0] == 'so']; F += ['소파 폭 %sm' % m(so[0])] if so else []; dt = [size(c)[2] for c in R if c[0] == 'dt']; F += ['식탁'] if dt else []; F += [n for k, n in (('dk', '책상'), ('hn', '옷걸이'), ('lo', '서랍장'), ('bk', '책장')) if k in K]
    return dict(**({'nt': it['nt3']} if it.get('nt3') else {}), plan='방 크기, 창과 문' + (', ' + '·'.join(dr) + ' 자리' if dr else '') + ' — ' + (it.get('acc') or '도면에 치수가 없어 전용면적에 맞춰 잼(10%쯤 다를 수 있음)') + wide(it), made='벽·바닥·타일 색, 샤워기' + (', ' + '·'.join(no) + ' 자리(도면에 안 나옴)' if no else ''), furn=' · '.join(F) + ' — 들어가는지 보려고 실제 크기로', none=it['none3'] if 'none3' in it else '' if 'wa' in K or any('세탁' in x for x in fx) else '세탁기 자리는 도면에 없음')


def wide(it):   # 확장한 발코니까지 그린 집: 방을 다 더하면 전용면적보다 넓은 까닭
    u = it.get('use'); return '' if not u else ' · 확장한 발코니까지 그림' if u is True else f' · 확장한 발코니까지 약 {u:.0f}㎡({u / 3.3058:.0f}평)'


def sheet(key, it, src, out, scale=1.5):   # 왼쪽 쉬운 평면도 · 오른쪽 상상도, 같은 크기로 — 가로로 긴 집도 나란히(2026-12-30 '옆에 … 전체수정해')
    sl = slug(key); M = json.load(open(f'{src}/{sl}.json')); W, H = M['W'], M['H']; box = [M['x0'] * 1000, M['y0'] * 1000, (M['x0'] + M['w']) * 1000, (M['y0'] + M['h']) * 1000]; PWd = 1680; mg = 26; gap = 34; y0 = 172
    col = (PWd - 2 * mg - gap) / 2; pw = col; ph = pw * H / W
    if ph > 1800: pw, ph = 1800 * W / H, 1800
    px = [mg + (col - pw) / 2, mg + col + gap + (col - pw) / 2]; HH = round(y0 + ph + 78); k = pw / (box[2] - box[0]); w = words(it); m2 = round(it['m2'] + 1e-9, 2)
    with tempfile.TemporaryDirectory() as d:
        h = f'<div style="position:relative;width:{PWd}px;height:{HH}px"><div style="position:absolute;left:{mg}px;right:{mg}px;top:22px;font-size:44px;font-weight:800;white-space:nowrap"><span id="t">{it["name"]}{"" if it["ty"] == "-" else " " + it["ty"]} <span style="font-size:.77em;font-weight:600;color:#4A5563">전용 {m2}㎡({m2 / 3.3058:.1f}평){wide(it)}</span></span></div>'
        for x, (a, c) in zip(px, (('쉬운 평면도', '#1F2328'), ('상상도 · 실제 모습 아님', '#B3262B'))): h += f'<div style="position:absolute;left:{x:.0f}px;width:{pw:.0f}px;top:{y0 - 68}px;text-align:center;font-size:40px;font-weight:800;white-space:nowrap;color:{c}">{a}</div>'
        h += f'<div style="position:absolute;left:{px[0]:.0f}px;top:{y0}px">{plan(it, box, pw, ph)}</div><img src="file://{os.path.abspath(src)}/{sl}.png" style="position:absolute;left:{px[1]:.0f}px;top:{y0}px;width:{pw:.0f}px;height:{ph:.0f}px">'
        for a, x, y, fs in labels(it, k, 36 if k > .15 else 33 if k > .1 else 31): h += f'<div style="position:absolute;left:{px[1] + (x - box[0]) * k:.0f}px;top:{y0 + (y - box[1]) * k:.0f}px;transform:translate(-50%,-50%);background:rgba(255,255,255,.88);border-radius:8px;padding:1px 7px 3px;font-size:{fs}px;font-weight:800;line-height:1.2;white-space:nowrap">{a}</div>'
        h += f'<div style="position:absolute;left:0;right:0;top:{y0 + ph + 12:.0f}px;text-align:center;font-size:31px;font-weight:600;color:#4A5563;white-space:nowrap">같은 크기로 나란히 놓음 · 파란 줄은 창 · 가구는 넣어 본 것{" · 욕실 설비 자리는 어림" if "변기" in w["made"] else ""}</div></div>'
        open(d + '/a.html', 'w', encoding='utf-8').write("<!doctype html><meta charset=\"utf-8\"><style>*{box-sizing:border-box;margin:0}body{background:#fff;font-family:'Noto Sans KR','Noto Sans CJK KR','Apple SD Gothic Neo',sans-serif;color:#1F2328;word-break:keep-all}</style>" + h)
        js = f"const {{chromium}}=require('playwright');(async()=>{{const b=await chromium.launch({{args:['--allow-file-access-from-files']}});const p=await b.newPage({{viewport:{{width:{PWd},height:{HH}}},deviceScaleFactor:{scale}}});await p.goto('file://{d}/a.html');await p.waitForTimeout(300);await p.evaluate(()=>{{const t=document.getElementById('t'),b=t.parentNode;let f=44;while(t.offsetWidth>b.clientWidth&&f>26)b.style.fontSize=(--f)+'px'}});await p.screenshot({{path:'{d}/a.png'}});await b.close()}})().catch(e=>{{console.error(e);process.exit(1)}})"
        subprocess.run(['node', '-e', js], check=True); im = Image.open(d + '/a.png').convert('RGB'); im.save(out, 'JPEG', quality=82, optimize=True, progressive=True)
    return im, w


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if '=' not in x]; op = dict(x.split('=', 1) for x in sys.argv[1:] if '=' in x and not x.startswith(('mi:', 'jeon:', 'ya:'))); ck = a and a[0] == 'check'; a = a[1:] if ck else a; src = a[0]; I = G.load(ROOT, op.get('src')); keys = a[1:] or [k for k, v in I.items() if v.get('r3') and v.get('im') and (ck or os.path.exists(f'{src}/{slug(k)}.png'))]
    if ck: os.makedirs(src, exist_ok=True); [check(k, I[k], src) for k in keys]; print(len(keys), '곳'); sys.exit()
    out = op.get('out') or OUT; os.makedirs(out, exist_ok=True); R = json.load(open(RJ, encoding='utf-8')) if os.path.exists(RJ) else {'items': {}}
    for k in keys:
        im, w = sheet(k, I[k], src, f'{out}/{slug(k)}.jpg'); t = im.resize((1260, round(im.height * 1260 / im.width)), Image.LANCZOS); t.save(f'{out}/{slug(k)}_t.jpg', 'JPEG', quality=80, optimize=True, progressive=True); print(k, im.size, os.path.getsize(f'{out}/{slug(k)}.jpg') // 1024, 'KB')
        R['items'][k] = {'u': f'data/room3d/{slug(k)}.jpg', 'th': f'data/room3d/{slug(k)}_t.jpg', 'w': im.width, 'h': im.height, **w}
    if not op.get('out'): json.dump(R, open(RJ, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
