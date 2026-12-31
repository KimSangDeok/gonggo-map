# -*- coding: utf-8 -*-
"""상상도(room3d.py)와 겹쳐 보기(room3d_sheet.py check)가 같이 쓰는 벽 계산 — 쉬운 평면도 자료(data/plan_easy.json)의 방 테두리에서 벽을 만들고 문·창·트인 곳을 뺌.
벽 하나 = (x0, y0, x1, y1, 두께 mm, 종류 'full'|'win', 앞끝 늘림, 뒤끝 늘림, 바깥벽인가)"""
import hashlib, json, math, os
TOL = 70   # 같은 벽으로 볼 거리(mm)


def poly(r):
    if r.get('pts'): return [tuple(p) for p in r['pts']]
    x, y, w, h = r['x'], r['y'], r['w'], r['h']; return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def inside(p, P):
    c = False; n = len(P)
    for i in range(n):
        (x1, y1), (x2, y2) = P[i], P[(i + 1) % n]
        if (y1 > p[1]) != (y2 > p[1]) and p[0] < (x2 - x1) * (p[1] - y1) / (y2 - y1) + x1: c = not c
    return c


def solid(r): return r.get('t') in ('배관', '벽', 'PD', '승강기')


def body(it): return [r for r in it['rooms'] if r['k'] not in ('out', 'fix')]


def union(I):
    out = []
    for a, b in sorted(I):
        if out and a <= out[-1][1] + 5: out[-1][1] = max(out[-1][1], b)
        else: out.append([a, b])
    return out


def cut(I, C):
    for c, d in C:
        o = []
        for a, b in I:
            if d <= a or c >= b: o.append([a, b]); continue
            if c > a + 5: o.append([a, c])
            if d < b - 5: o.append([d, b])
        I = o
    return I


def walls(it):
    B = body(it); H, V, G = [], [], []   # 가로벽(y, x0, x1) · 세로벽(x, y0, y1) · 비스듬한 벽
    sub = []   # 벽이 없는 자리: 문·미닫이·트인 곳
    for r in B:
        if solid(r) or r.get('rail'): continue   # 기둥·배관은 그 자리 그대로 덩어리로 세우고, 난간만 있는 바깥 베란다는 벽을 안 세움(rails — room3d.py)
        P = poly(r); op = r.get('open') or ''
        for i in range(len(P)):
            a, b = P[i], P[(i + 1) % len(P)]
            if not r.get('pts') and op:
                s = 'TRBL'[i]
                if s in op or s.lower() in op: sub.append((a, b)); continue
            if abs(a[1] - b[1]) < 1: H.append((a[1], min(a[0], b[0]), max(a[0], b[0])))
            elif abs(a[0] - b[0]) < 1: V.append((a[0], min(a[1], b[1]), max(a[1], b[1])))
            else: G.append((a, b))
    for x0, y0, x1, y1 in it.get('walls') or []:
        if abs(y0 - y1) < 1: H.append((y0, min(x0, x1), max(x0, x1)))
        elif abs(x0 - x1) < 1: V.append((x0, min(y0, y1), max(y0, y1)))
        else: G.append(((x0, y0), (x1, y1)))
    keep = [((w[0], w[1]), (w[2], w[3])) for w in it.get('walls') or []]
    for d in it.get('doors') or []: sub.append(((d['x'], d['y']), (d['x'] + d['dx'], d['y'] + d['dy'])))
    for s in (it.get('slides') or []) + [o[:4] for o in it.get('opens') or []]: sub.append(((s[0], s[1]), (s[2], s[3])))
    win = [((w[0], w[1]), (w[2], w[3])) for w in it.get('wins') or []]
    out = []
    ext = lambda p: not any(inside(p, poly(r)) and not solid(r) and not r.get('rail') for r in B)
    def run(L, hor):
        L = sorted(L); grp = []
        for c, a, b in L:
            if grp and abs(grp[-1][0] - c) <= TOL: grp[-1][1].append((a, b)); grp[-1][2].append(c)
            else: grp.append([c, [(a, b)], [c]])
        for c0, I, cs in grp:
            c = sum(cs) / len(cs); I = union(I)
            on = lambda S: [tuple(sorted(((p[0], q[0]) if hor else (p[1], q[1])))) for p, q in S if abs((p[1] if hor else p[0]) - c) <= TOL * 1.6 and abs((q[1] if hor else q[0]) - c) <= TOL * 1.6]
            C = on(sub); J = cut([list(i) for i in I], C); J = union([tuple(j) for j in J] + [k for k in on(keep)]) if on(keep) else J
            Wn = on(win); ends = {round(v) for i in I for v in i}
            for a, b in J:
                parts = [[a, b, 'full']]
                for wa, wb in Wn:
                    o = []
                    for x, y, t in parts:
                        if t != 'full' or wb <= x or wa >= y: o.append([x, y, t]); continue
                        if wa > x + 5: o.append([x, wa, 'full'])
                        o.append([max(x, wa), min(y, wb), 'win'])
                        if wb < y - 5: o.append([wb, y, 'full'])
                    parts = o
                for x, y, t in parts:
                    m = (x + y) / 2; q1, q2 = ((m, c - 170), (m, c + 170)) if hor else ((c - 170, m), (c + 170, m)); e1, e2 = ext(q1), ext(q2); e = e1 or e2
                    th = 200 if e else 110; o1 = round(x) in ends; o2 = round(y) in ends
                    p = (x, c, y, c) if hor else (c, x, c, y); out.append((*p, th, t, o1, o2, (e1, e2)))
    run(H, True); run(V, False)
    for a, b in G:
        L = math.dist(a, b); n = (-(b[1] - a[1]) / L, (b[0] - a[0]) / L); m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2); e = ext((m[0] + n[0] * 170, m[1] + n[1] * 170)) or ext((m[0] - n[0] * 170, m[1] - n[1] * 170))
        W = [(max(0, min(t)), min(L, max(t))) for t in ([((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / L for p in w] for w in win if all(abs((p[0] - a[0]) * n[0] + (p[1] - a[1]) * n[1]) < 120 for p in w)) if max(t) > 0 and min(t) < L]
        parts = [[0, L, 'full']]
        for s in sub:   # 비스듬한 벽에 달린 문·미닫이·트인 곳
            if any(abs((p[0] - a[0]) * n[0] + (p[1] - a[1]) * n[1]) >= 120 for p in s): continue
            c, d = sorted(max(0, min(L, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / L)) for p in s)
            if d - c > 60: parts = [[u, v, 'full'] for u, v in cut([[u, v] for u, v, _ in parts], [(c, d)])]
        for wa, wb in W: parts = [q for x, y, t in parts for q in ([[x, wa, 'full'], [wa, wb, 'win'], [wb, y, 'full']] if t == 'full' and wa >= x and wb <= y else [[x, y, t]]) if q[1] - q[0] > 5]
        at = lambda t: (a[0] + (b[0] - a[0]) * t / L, a[1] + (b[1] - a[1]) * t / L)
        for x, y, t in parts: out.append((*at(x), *at(y), 200 if e else 110, t, x < 1, y > L - 1, (e, e)))
    return out


def is_entry(it, d):   # 바깥벽에 달린 문 = 현관문
    B = body(it); m = (d['x'] + d['dx'] / 2, d['y'] + d['dy'] / 2); L = math.hypot(d['dx'], d['dy']); n = (-d['dy'] / L * 260, d['dx'] / L * 260)
    f = lambda p: any(inside(p, poly(r)) and not solid(r) for r in B); return not (f((m[0] + n[0], m[1] + n[1])) and f((m[0] - n[0], m[1] - n[1])))


def dims(r, m=.75):   # 꺾인 방의 크기 글자 '3.7×2.5m' — 방 안에 드는 가장 큰 네모(방 넓이의 m 넘게 덮을 때 — 주방은 9/10: '4.3×2.2m 약 12.3㎡'처럼 둘이 안 맞아 보여서) 아니면 바깥 네모. 손으로 적은 sub3 은 둘 중 하나와 맞을 때만 씀(2026-12-30 비율을 고친 뒤 옛 크기가 그대로 남아 3곳이 틀렸음)
    P = poly(r); n = len(P)
    if n == 4 and all(abs(P[i][0] - P[i - 1][0]) > 1 and abs(P[i][1] - P[i - 1][1]) > 1 for i in range(4)):   # 비스듬히 돌아간 네모
        w, h = math.dist(P[0], P[1]), math.dist(P[1], P[2]); return r.get('sub3') if r.get('sub3') and any(abs(float(a) * 1000 + 130 - u) <= 250 for a in r['sub3'].rstrip('m').split('×') for u in (w, h)) else '%.1f×%.1fm' % ((max(w, h) - 130) / 1000, (min(w, h) - 130) / 1000)
    xs, ys = sorted({p[0] for p in P}), sorted({p[1] for p in P}); A = abs(sum(P[i][0] * P[(i + 1) % n][1] - P[(i + 1) % n][0] * P[i][1] for i in range(n))) / 2; W, H = xs[-1] - xs[0], ys[-1] - ys[0]; best = (0, 0, 0)
    for i, a in enumerate(xs):
        for b in xs[i + 1:]:
            for j, c in enumerate(ys):
                for d in ys[j + 1:]:
                    if (b - a) * (d - c) > best[0] and all(inside((a + (b - a) * (u + .5) / 12, c + (d - c) * (v + .5) / 12), P) for u in range(12) for v in range(12)): best = ((b - a) * (d - c), b - a, d - c)
    f = lambda w, h: '%.1f×%.1fm' % ((w - 130) / 1000, (h - 130) / 1000); ok = lambda w, h: abs(t[0] * 1000 + 130 - w) <= 170 and abs(t[1] * 1000 + 130 - h) <= 170
    if r.get('sub3'):
        t = [float(v) for v in r['sub3'].rstrip('m').split('×')]
        if ok(best[1], best[2]) or ok(W, H): return r['sub3']
        print('  ! 적힌 크기가 그림과 다름 →', r['t'], r['sub3'], '/ 그림', f(best[1], best[2]), f(W, H))
    return f(best[1], best[2]) if best[0] >= m * A else f(W, H) if A >= max(.8, m) * W * H else ''


def bbox(it):
    P = [p for r in body(it) for p in poly(r)]; return min(p[0] for p in P), min(p[1] for p in P), max(p[0] for p in P), max(p[1] for p in P)


slug = lambda k: k[4:] if k.startswith('hug:') else k.split(':')[0] + '_' + hashlib.sha1(k.encode()).hexdigest()[:8]   # 열쇠 → 파일 이름


def load(root, src=None):   # 집별 자료: 쉬운 평면도가 있는 집(data/plan_easy.json) + 원본 도면이 이미 쉬운 집(data/room3d_src.json)
    out = {}
    for f in ([src] if src else [os.path.join(root, 'data', n) for n in ('plan_easy.json', 'room3d_src.json')]):
        if os.path.exists(f): J = json.load(open(f, encoding='utf-8')); out.update(J.get('items') or J)
    return out
