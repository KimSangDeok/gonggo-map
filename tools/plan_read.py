# -*- coding: utf-8 -*-
"""CAD 도면을 눈으로 읽어 쉬운 평면도 + 상상도 자료(data/plan_easy.json)를 만드는 두 걸음 — 2026-12-30 HUG 30곳을 이걸로 그림.
1) python tools/plan_read.py grid <작업 폴더> <HUG 번호>[@각도] …            → <작업 폴더>/grid_<번호>.png (바로 세우고 키워 파란 눈금을 얹은 것)
   HUG 가 아닌 집: <이름표>='그림 파일|건물 이름|층 호|전용㎡[|각도]'  (이름표는 아래 H 에 적을 짧은 글자)
2) 눈금(px)을 보고 아래 기호로 적은 글 파일을 만들어  python tools/plan_read.py put <작업 폴더> <글 파일> [이름표 …]
   → 방 넓이 합이 전용면적과 맞도록 비율을 정해 mm 로 바꾸고, 한 줄 요약·메모·글자 자리까지 채워 data/plan_easy.json 에 넣음
그다음 tools/plan_easy.py(그림 + index.html 의 PLAN_EASY) → tools/room3d_sheet.py check(도면 위에 겹쳐 확인) → 깃허브 room3d → tools/room3d_sheet.py(상상도).

기호(한 줄에 하나, 좌표는 벽 가운데 선):
 H 번호                                집 하나 시작            Y 열쇠            hug:<번호> 가 아닌 열쇠(mi:주소|호 · jeon:… · ya:…)
 R 이름 종류 x0 y0 x1 y1 [open=tl]      네모난 방               P 이름 종류 x,y x,y …   꺾인 방   (종류 live kit bed bath entry balc util out · 배관·벽·승강기는 util)
 K 이름 x0 y0 x1 y1 [보는 쪽]           붙박이(싱크대·냉장고·신발장·붙박이장·책상…)
 D x y 폭 문짝방향 열리는쪽             문(경첩 자리 · n e s w)     W/S/O/X x0 y0 x1 y1     창 / 미닫이 / 벽 없이 트임 / 더 그을 벽
 E x0 y0 x1 y1                          확장한 발코니(전용면적에 안 듦)   Z 10.0 [치수]     1px = 몇 mm(적으면 이 값, '치수' = 도면에 적힌 치수로 잰 것)
 F 가구 x y 보는쪽 [폭mm] [?]           상상도의 가구·설비(tools/room3d.py 의 r3 · '?' = 도면에 없는 자리)      M 메모(쉬운 평면도 아래 한 줄)"""
import json, math, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, 'tools'))
SRC = os.path.join(ROOT, 'data', 'plan_easy.json'); SOLID = ('배관', '벽', '승강기')
DIR = {'n': (0, -1), 's': (0, 1), 'e': (1, 0), 'w': (-1, 0)}


# ── 1) 바로 세우고 눈금 얹기 ──
def grid(D, args):
    from PIL import Image, ImageDraw, ImageFont
    import numpy as np
    ft = lambda n: ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc', n); F, F2 = ft(17), ft(26)

    def score(g, a): m = np.asarray(g.rotate(a, Image.BICUBIC, expand=True, fillcolor=0)).astype(float); return m.sum(0).var() / m.shape[1] + m.sum(1).var() / m.shape[0]

    def deskew(im, a0):
        g = Image.fromarray(np.where(np.asarray(im.convert('L')) < 110, 255, 0).astype('uint8')); s = g.resize((max(1, g.width // 2), max(1, g.height // 2)))
        a0 = max((score(s, a), a) for a in np.arange(-45, 45.1, 1.5))[1] if a0 is None else a0; b = max((score(g, a), a) for a in np.arange(a0 - 2.5, a0 + 2.51, .5))[1]; return float(max((score(g, a), a) for a in np.arange(b - .5, b + .51, .1))[1])

    def colored(im):   # 분홍·보라·노랑으로 칠한 그 집 자리
        a = np.asarray(im).astype(int); r, g, b = a[..., 0], a[..., 1], a[..., 2]; m = ((r - g) > 28) & ((r + b) > 330) & (r > 170); ye = (r > 200) & (g > 190) & ((np.minimum(r, g) - b) > 45); m = m | (ye if ye.sum() > .004 * ye.size else False)
        if m.sum() < .03 * m.size: return None
        ys, xs = np.where(m); return [float(np.percentile(xs, .3)), float(np.percentile(ys, .3)), float(np.percentile(xs, 99.7)), float(np.percentile(ys, 99.7))]
    etc = json.load(open(os.path.join(ROOT, 'data/etc.json'), encoding='utf-8')); os.makedirs(D, exist_ok=True); pf = os.path.join(D, 'prep.json'); P = json.load(open(pf, encoding='utf-8')) if os.path.exists(pf) else {}
    hs = [h for v in etc.values() if isinstance(v, list) for h in v if isinstance(h, dict) and h.get('bname') is not None and 'no=' in str(h.get('url'))]
    for a in args:
        if '=' in a: no, v = a.split('=', 1); f, nm, ho, m2, *z = v.split('|'); ang = float(z[0]) if z else None
        else:
            no, _, z = a.partition('@'); ang = float(z) if z else None; h = next((h for h in hs if h['url'].endswith('no=' + no)), None)
            if not h: print(no, '— data/etc.json 에 없음'); continue
            f = next((q for q in (f'data/hug_plans/{no}_u.jpg', f'data/hug_plans/{no}.jpg') if os.path.exists(os.path.join(ROOT, q))), None); nm, ho, m2 = h['bname'] or h['base'].split(' ', 1)[-1], h['ho'], h['m2']
            if not f: print(no, '— 도면 그림이 없음'); continue
        im = Image.open(os.path.join(ROOT, f)).convert('RGB'); t = deskew(im, ang); t = 0.0 if abs(t) < .25 else t; r = im.rotate(t, Image.BICUBIC, expand=True, fillcolor=(255, 255, 255)) if t else im
        b = colored(r); pad = .09 * max(b[2] - b[0], b[3] - b[1]) if b else 0; b = b or [0, 0, r.width, r.height]; b = [max(0, b[0] - pad), max(0, b[1] - pad), min(r.width, b[2] + pad), min(r.height, b[3] + pad)]
        k = 1180 / max(b[2] - b[0], b[3] - b[1]); W, H = round((b[2] - b[0]) * k), round((b[3] - b[1]) * k); c = r.transform((W, H), Image.EXTENT, b, Image.BICUBIC); d = ImageDraw.Draw(c, 'RGBA')
        for x in range(0, W, 50): d.line([(x, 0), (x, H)], fill=(0, 110, 255, 120 if x % 100 == 0 else 55), width=1)
        for y in range(0, H, 50): d.line([(0, y), (W, y)], fill=(0, 110, 255, 120 if y % 100 == 0 else 55), width=1)
        for x in range(0, W, 100):
            for y in (2, H - 24): d.rectangle([x + 1, y, x + 36, y + 20], fill=(255, 255, 255, 215)); d.text((x + 2, y - 3), str(x), fill=(0, 60, 200), font=F)
        for y in range(100, H, 100):
            for x in (2, W - 38): d.rectangle([x, y - 10, x + 36, y + 10], fill=(255, 255, 255, 215)); d.text((x + 1, y - 14), str(y), fill=(0, 60, 200), font=F)
        d.rectangle([44, 2, 60 + 16 * len(nm + ho), 34], fill=(255, 255, 255, 230)); d.text((50, -2), f'{nm} {ho} {m2}㎡', fill=(200, 0, 0), font=F2); c.save(os.path.join(D, f'grid_{no}.png'))
        P[no] = dict(f=f, name=nm, ho=ho, m2=float(m2), ang=round(t, 2), b=[round(v, 2) for v in b], k=round(k, 4)); print(no, nm, ho, m2, '기울기', round(t, 1))
    json.dump(P, open(pf, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


# ── 2) 읽은 기호 → mm 자료 ──
def shoe(P): return abs(sum(P[i][0] * P[(i + 1) % len(P)][1] - P[(i + 1) % len(P)][0] * P[i][1] for i in range(len(P)))) / 2


def parse(txt):
    out = {}; c = None
    for ln in txt.split('\n'):
        ln = ln.split('#')[0].strip()
        if not ln: continue
        k, *a = ln.split()
        if k == 'H': c = dict(R=[], K=[], D=[], W=[], S=[], O=[], X=[], E=[], F=[], M=[], Z=None, dim=False, key='hug:' + a[0]); out[a[0]] = c
        elif k == 'Y': c['key'] = ' '.join(a)
        elif k in 'RP':
            r = dict(t=a[0].replace('_', ' '), k=a[1], **{n: v for n, v in (q.split('=', 1) for q in a[2:] if '=' in q)}); rest = [q for q in a[2:] if '=' not in q]
            r['P'] = [tuple(map(float, p.split(','))) for p in rest] if k == 'P' else [(float(rest[i]), float(rest[j])) for i, j in ((0, 1), (2, 1), (2, 3), (0, 3))]; r['box'] = k == 'R'; c['R'].append(r)
        elif k == 'K': c['K'].append((a[0].replace('_', ' '), *map(float, a[1:5]), *a[5:6]))
        elif k == 'D': c['D'].append((float(a[0]), float(a[1]), float(a[2]), a[3], a[4]))
        elif k in 'WSXE': c[k].append(tuple(map(float, a[:4])))
        elif k == 'O': c['O'].append((*map(float, a[:4]), *a[4:5]))
        elif k == 'Z': c['Z'] = float(a[0]); c['dim'] = '치수' in a
        elif k == 'F': c['F'].append(a)
        elif k == 'M': c['M'].append(' '.join(a))
    return out


def build(c, p):
    rs = c['R']; allp = [q for r in rs for q in r['P']]; x0, y0, x1, y1 = min(q[0] for q in allp), min(q[1] for q in allp), max(q[0] for q in allp), max(q[1] for q in allp); m2 = p['m2'] * 1e6
    A = sum(shoe(r['P']) for r in rs if r['k'] != 'balc' and r['t'] not in SOLID and not r.get('ex')) - sum(abs((e[2] - e[0]) * (e[3] - e[1])) for e in c['E']); per = 2 * (x1 - x0 + y1 - y0)
    auto = (100 * per + math.sqrt((100 * per) ** 2 + 4 * A * m2)) / (2 * A); s = c['Z'] or auto   # 벽 가운데 선 넓이 − 바깥벽 안쪽 반(100mm) = 전용면적
    X, Y = lambda v: round((v - x0) * s), lambda v: round((v - y0) * s); it = dict(name=p['name'], ty=p['ho'], m2=p['m2'], sum='', grid='', rooms=[], doors=[], wins=[], slides=[], opens=[], walls=[])
    for r in rs:
        q = dict(t=r['t'], k=r['k']); P = r['P']
        if r['box']: q.update(x=X(P[0][0]), y=Y(P[0][1]), w=X(P[2][0]) - X(P[0][0]), h=Y(P[2][1]) - Y(P[0][1])); q['sz'] = [max(0, q['w'] - 130), max(0, q['h'] - 130)]
        else: q['pts'] = [[X(a), Y(b)] for a, b in P]
        if 'open' in r: q['open'] = r['open']
        if 'l3' in r: q['l3'] = [round(float(v) * s) for v in r['l3'].split(':')]
        for n in ('fl', 'sub3', 'fd'):
            if n in r: q[n] = r[n].replace('_', ' ')
        it['rooms'].append(q)
    for n, a, b, e, d, *z in c['K']: it['rooms'].append(dict(t=n, k='fix', x=X(a), y=Y(b), w=X(e) - X(a), h=Y(d) - Y(b), **dict(zip(('fd',), z))))
    for x, y, l, d, o in c['D']: v, w = DIR[d], DIR[o]; it['doors'].append(dict(x=X(x), y=Y(y), dx=round(v[0] * l * s), dy=round(v[1] * l * s), sx=w[0], sy=w[1]))
    for k, n in (('W', 'wins'), ('S', 'slides'), ('X', 'walls'), ('O', 'opens')): it[n] = [[X(o[0]), Y(o[1]), X(o[2]), Y(o[3]), *o[4:]] for o in c[k]]
    it['r3'] = []
    for n, *rest in c['F']:
        nu = [float(q) for q in rest if re.match(r'^-?[\d.]+$', q)]; dr = [q for q in rest if not re.match(r'^-?[\d.]+$', q)]
        it['r3'].append([n, *([X(nu[0]), Y(nu[1]), X(nu[2]), Y(nu[3])] if len(nu) >= 4 else [X(nu[0]), Y(nu[1])]), *dr, *([nu[2]] if len(nu) == 3 else [])])
    if c['E']: Q = [r for r in rs if r['k'] != 'balc' and r['t'] not in SOLID]; z = [q for r in Q for q in r['P']]; it['use'] = round((sum(shoe(r['P']) for r in Q) * s * s - 200 * s * (max(q[0] for q in z) - min(q[0] for q in z) + max(q[1] for q in z) - min(q[1] for q in z))) / 1e6, 1)   # 확장한 발코니까지 넣은 안쪽 넓이
    it['im'] = [p['f'], p['ang'], round(s * p['k'], 3), round(p['b'][0] + x0 / p['k'], 2), round(p['b'][1] + y0 / p['k'], 2)]; return it, s, auto


def poly(r): return [tuple(q) for q in r['pts']] if r.get('pts') else [(r['x'], r['y']), (r['x'] + r['w'], r['y']), (r['x'] + r['w'], r['y'] + r['h']), (r['x'], r['y'] + r['h'])]


def place(it):   # 방 이름 글자가 벽·싱크대·문 여는 자리와 안 겹치는 곳(dx·dy), 좁으면 작은 글자(sm)
    import plan_easy as PE
    def inside(x, y, P):
        c = False
        for i in range(len(P)):
            (a, b), (e, d) = P[i], P[(i + 1) % len(P)]
            if (b > y) != (d > y) and x < (e - a) * (y - b) / (d - b) + a: c = not c
        return c
    def segd(x, y, a, b): u, v = b[0] - a[0], b[1] - a[1]; t = max(0, min(1, ((x - a[0]) * u + (y - a[1]) * v) / ((u * u + v * v) or 1))); return math.hypot(x - a[0] - t * u, y - a[1] - t * v)
    def boxd(b, c): u, v = max(c[0] - b[2], b[0] - c[2]), max(c[1] - b[3], b[1] - c[3]); return max(u, v) if u < 0 or v < 0 else math.hypot(u, v)
    def size(r, sm):
        L = [(r['t'], 230 if sm else 330)] + ([(r['sub'], 165 if sm else 190)] if r.get('sub') else [])
        if r.get('sz') and not r.get('nosz'): L += [(f"{PE.m(r['sz'][0])}×{PE.m(r['sz'][1])}m", 170 if sm else 205)] + ([] if sm else [(PE.area(*r['sz']), 190)])
        return max(sum(PE.cw(c, f) for c in t) for t, f in L), sum(f * 1.22 for _, f in L)
    bb = lambda P: (min(a for a, _ in P), min(b for _, b in P), max(a for a, _ in P), max(b for _, b in P)); arcs = []
    for d in it['doors']: l = math.hypot(d['dx'], d['dy']); arcs.append(bb([(d['x'], d['y']), (d['x'] + d['dx'], d['y'] + d['dy']), (d['x'] + d['sx'] * l, d['y'] + d['sy'] * l)]))
    for r in it['rooms']:
        if r['k'] == 'fix' or r['t'] == '벽': continue
        P = poly(r); x0, y0, x1, y1 = bb(P); w, h = x1 - x0, y1 - y0; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; ob = [bb(poly(q)) for q in it['rooms'] if q is not r and (q['k'] == 'fix' or shoe(poly(q)) < shoe(P))]; best = None
        for sm in ((False, True) if min(w, h) >= 1300 and not (r['k'] in ('bath', 'balc', 'util') and w * h < 4.6e6) else (True,)):
            bw, bh = size(r, sm)
            for i in range(1, 24):
                for j in range(1, 24):
                    x, y = x0 + w * i / 24, y0 + h * j / 24; b = (x - bw / 2, y - bh / 2, x + bw / 2, y + bh / 2); cs = [(b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3]), (x, b[1]), (x, b[3]), (b[0], y), (b[2], y)]
                    e = min(segd(*c, P[k], P[(k + 1) % len(P)]) for c in cs for k in range(len(P)))
                    if not all(inside(*c, P) for c in cs): e = -e if e else -1
                    o = min([boxd(b, q) for q in ob] + [9e9]); a = min([boxd(b, q) for q in arcs] + [9e9])
                    sc = min(e - 60, 250) * 2 + min(o - 40, 250) * 2 + min(a, 150) - .12 * math.hypot(x - cx, y - cy) - (2000 + 3 * (60 - e) if e < 60 else 0) - (1200 + 3 * (30 - o) if o < 30 else 0) - (950 - a * .6 if a < 0 else 0)
                    if best is None or sc > best[0] + (1 if sm == best[3] else 600): best = (sc, x, y, sm)
        _, x, y, sm = best
        for q, v in (('dx', x - cx), ('dy', y - cy)):
            r.pop(q, None)
            if abs(v) > 30: r[q] = round(v)
        r.pop('sm', None)
        if sm and min(w, h) >= 1300: r['sm'] = True


def words(it, c, p, no):   # 한 줄 요약·잰 방법·메모·출처
    R = it['rooms']; n = lambda k: sum(r['k'] == k for r in R); ex = [r['t'] for r in R if r['k'] in ('balc', 'util', 'out') and r['t'] not in SOLID]; hug = c['key'].startswith('hug:')
    for r in R:
        if r['k'] == 'entry' or r['t'] in SOLID: r['nosz'] = True   # 현관·배관은 꺾여 있어도 이름만(넓이까지 적으면 벽을 넘어감)
        elif r.get('pts'): P = poly(r); a = (shoe(P) - 65 * sum(math.dist(P[i], P[(i + 1) % len(P)]) for i in range(len(P)))) / 1e6; r['nosz'] = True; r['sub'] = f'약 {a:.1f}㎡·{a / 3.3058:.1f}평'
    it['sum'] = f"전용 {round(it['m2'] + 1e-9, 2):g}㎡({it['m2'] / 3.3058:.1f}평) · 방 {n('bed')} · " + ('거실·주방' if n('live') else '주방(거실 없음)') + f" · 욕실 {n('bath')}" + ''.join(' · ' + t + (f' {ex.count(t)}' if ex.count(t) > 1 else '') for t in dict.fromkeys(ex))
    if c['dim']: it['grid'] = '도면에 적힌 치수로 비율을 재고 벽 가운데 선을 그림 좌표로 읽음'; it['acc'] = '도면에 적힌 치수로 잼(5%쯤 다를 수 있음)'; ms = '방 크기는 도면에 적힌 치수로 비율을 재서 읽은 값(5%쯤 다를 수 있음)'
    else: it['grid'] = '도면에 치수가 없어 벽 가운데 선 넓이를 전용면적에 맞추고 비율로 잼(확장한 발코니는 전용에서 뺌)'; ms = '도면에 치수가 없어 방 크기는 전용면적과 그림 비율로 어림한 값(±10%)'
    if it.get('use'): c['M'].append(f"확장한 발코니까지 그려서 전용면적보다 넓음 — 다 합쳐 약 {it['use']:.0f}㎡({it['use'] / 3.3058:.0f}평)")
    it['notes'] = c['M'] + [ms] + (['원본: HUG 집 상세 「호별배치도 및 내부구조도」' + ('(기울어진 그림을 바로 세움)' if abs(p['ang']) > 2 else '')] if hug else []); it['src'] = 'HUG 든든전세 집 상세 ' + no if hug else p['f']


def put(D, f, only, out=SRC):
    P = json.load(open(os.path.join(D, 'prep.json'), encoding='utf-8')); raw = open(out, encoding='utf-8').read(); J = json.loads(raw)
    for no, c in parse(open(f, encoding='utf-8').read()).items():
        if only and no not in only: continue
        it, s, auto = build(c, P[no]); words(it, c, P[no], no); place(it); J['items'][c['key']] = it; print(c['key'], it['name'], it['ty'], '| 1px', round(s, 2), 'mm(넓이로는', round(auto, 2), ') |', it['sum'])
        for r in it['rooms']:
            if r['k'] == 'bed' and r.get('sz'): print('    ', r['t'], '%.1f×%.1fm' % (r['sz'][0] / 1000, r['sz'][1] / 1000))
    open(out, 'w', encoding='utf-8').write(json.dumps(J, ensure_ascii=False, indent=1) + ('\n' if raw.endswith('\n') else ''))


if __name__ == '__main__':
    if len(sys.argv) < 4 or sys.argv[1] not in ('grid', 'put'): sys.exit(__doc__)
    grid(sys.argv[2], sys.argv[3:]) if sys.argv[1] == 'grid' else put(sys.argv[2], sys.argv[3], [a for a in sys.argv[4:] if not a.startswith('out=')], next((a[4:] for a in sys.argv[4:] if a.startswith('out=')), SRC))
