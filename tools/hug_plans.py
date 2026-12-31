# -*- coding: utf-8 -*-
"""HUG 든든전세 집마다 '호별배치도 및 내부구조도' 그림 받기 → data/hug_plans/<집 번호>.jpg(+ _t.jpg) · data/hug_plans.json
HUG 집 상세에만 있고 '신청종료 이후 확인 불가'라 모집 기간에 받아 둠. 지도에 올리는 집(8평↑·3억 이하)만, 큰 집부터, 이미 받은 것은 안 받음.
방 수는 원본 그림(<번호>.jpg)을 눈으로 보고 data/hug_rooms.json 에 적음(HUG 목록·상세에 방 수가 글자로 없음) — 2026-12-30 13차. 자른 그림(_u.jpg)만 보고 세지 말 것: 잘린 채 두 번 읽어 방 2개를 1개로 적었음(이지크라운 802호).
사용: python tools/hug_plans.py [--limit 초]"""
import json, os, re, sys, time, io
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sources import S, log
from bs4 import BeautifulSoup
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = lambda *a: os.path.join(ROOT, 'data', *a)
L = 'https://www.khug.or.kr/jeonse/web/s07/'
def load(f, d):
    try: return json.load(open(D(f), encoding='utf-8'))
    except Exception: return d
def blobs(on, W, H, r):
    """켜진 점들을 r 칸까지 이어서 묶은 덩어리들 → [(점 수, x0, y0, x1, y1)]"""
    fat = [[any(on[j][i] for j in range(max(0, y - r), min(H, y + r + 1)) for i in range(max(0, x - r), min(W, x + r + 1))) for x in range(W)] for y in range(H)]
    seen = [[False] * W for _ in range(H)]; out = []
    for y0 in range(H):
        for x0 in range(W):
            if not fat[y0][x0] or seen[y0][x0]: continue
            st = [(x0, y0)]; seen[y0][x0] = True; xs, ys = [], []
            while st:
                x, y = st.pop()
                if on[y][x]: xs.append(x); ys.append(y)
                for i, j in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if 0 <= i < W and 0 <= j < H and fat[j][i] and not seen[j][i]: seen[j][i] = True; st.append((i, j))
            if xs: out.append((len(xs), min(xs), min(ys), max(xs) + 1, max(ys) + 1))
    return sorted(out, reverse=True)
NO_SIDE = {'2024307952'}   # 옆에 따로 그린 것이 이 집 도면이 아니라 기계식 주차장인 그림 — 색칠한 칸을 그대로 자름
def unit_box(im, side=True):
    """배치도에서 이 집만 잘라 낼 자리(없으면 None = 그림 그대로).
    누런 종이에 그린 것 = 층 전체(색칠만, 글자 없음) 옆이나 아래에 이 집만 따로 그린 도면이 있음 → 그 도면. 흰 종이 = 분홍으로 칠한 칸."""
    k = 260 / max(im.size); W, H = max(1, round(im.width * k)), max(1, round(im.height * k)); px = im.resize((W, H), Image.BOX).load()
    col = [[max(px[x, y]) - min(px[x, y]) > 30 and max(px[x, y]) > 120 and not (px[x, y][0] < 110) for x in range(W)] for y in range(H)]   # 나침반(청록)은 빨강이 낮아 빠짐
    cs = [c for c in blobs(col, W, H, 2) if c[0] >= W * H * 0.004]; best = cs[0] if cs else None
    c = [px[i, j] for i in range(0, W, 2) for j in range(0, H, 2) if min(px[i, j]) > 215 and max(px[i, j]) - min(px[i, j]) < 30]; cream = sum(q[0] - q[2] for q in c) / max(1, len(c)) > 2
    pad = lambda b, m: (max(0, int((b[1] - m) / k)), max(0, int((b[2] - m) / k)), min(im.width, int((b[3] + m) / k)), min(im.height, int((b[4] + m) / k)))
    if side and (cream or not best or min(best[3] - best[1], best[4] - best[2]) / k < 150):   # 따로 그린 도면 찾기: 칠한 칸이 든 덩어리(층 전체)를 뺀 가장 큰 덩어리
        T = 665 if cream else 600; dark = [[sum(px[x, y]) < T for x in range(W)] for y in range(H)]; hit = lambda a, b: a[1] < b[3] and a[3] > b[1] and a[2] < b[4] and a[4] > b[2]
        bs = blobs(dark, W, H, 3); ds = [b for b in bs if min(b[3] - b[1], b[4] - b[2]) >= 40]
        if best and ds:
            fl = max((b for b in ds if hit(b, best)), key=lambda b: b[0], default=None)   # 층 전체
            rest = [b for b in bs if b != fl and not hit(b, best) and b[2] > H * 0.12 and b[0] >= 25 and max(b[3] - b[1], b[4] - b[2]) >= 14] if fl else []   # 제목·나침반(맨 위)과 글자 조각은 뺌
            if rest and max(min(b[3] - b[1], b[4] - b[2]) for b in rest) >= 24:
                big = max(rest, key=lambda b: (b[3] - b[1]) * (b[4] - b[2])); g = list(big)   # 선이 흐려 여러 조각으로 갈라진 도면은 가까운 조각까지 합침
                for _ in range(4):
                    for b in rest:
                        if b[1] < g[3] + 14 and b[3] > g[1] - 14 and b[2] < g[4] + 14 and b[4] > g[2] - 14: g = [0, min(g[1], b[1]), min(g[2], b[2]), max(g[3], b[3]), max(g[4], b[4])]
                z = [[sum(px[x, y]) < T + 65 for x in range(W)] for y in range(H)]   # 선이 옅은 쪽이 떨어져 나간 도면(2023407011 이지크라운 802호 — 방 하나와 다용도실이 잘려 방 1개로 적혔음, 2026-12-31): 더 옅은 선까지 보아 이어진 덩어리로 넓힘
                for b in blobs(z, W, H, 3):
                    if hit(b, g) and not hit(b, best) and b[2] > H * 0.12 and (b[3] - b[1]) * (b[4] - b[2]) <= 3 * (g[3] - g[1]) * (g[4] - g[2]): g = [0, min(g[1], b[1]), min(g[2], b[2]), max(g[3], b[3]), max(g[4], b[4])]
                if min(g[3] - g[1], g[4] - g[2]) >= 40: return pad(g, 4)
        if not best: return pad(max(ds, key=lambda b: b[1] + b[2]), 4) if len(ds) == 2 else None   # 색이 없으면 두 도면 중 오른쪽·아래 것
    n, x0, y0, x1, y1 = best
    if n < W * H * 0.012: return None
    m = max(x1 - x0, y1 - y0) * 0.07 + 1; q = max(0, (230 * k - min(x1 - x0, y1 - y0)) / 2) if min(x1 - x0, y1 - y0) / k < 150 else 0   # 좁고 긴 집은 둘레까지 넉넉히
    box = pad(best, max(m, q))
    return box if min(box[2] - box[0], box[3] - box[1]) >= 150 and (box[2] - box[0]) * (box[3] - box[1]) < im.width * im.height * 0.8 else None
def cut_off(im, b):
    """자른 네모가 이 집을 잘라 먹었나: 칠한 칸이 네모 밖으로 나가 있거나, 따로 그린 도면의 (옅은 것까지) 선이 네모 밖으로 이어지면 True → 눈으로 볼 것"""
    k = 260 / max(im.size); W, H = max(1, round(im.width * k)), max(1, round(im.height * k)); px = im.resize((W, H), Image.BOX).load(); x0, y0, x1, y1 = [v * k for v in b]; w, h = x1 - x0, y1 - y0
    over = lambda q: x0 - q[1] > w * .08 or q[3] - x1 > w * .08 or y0 - q[2] > h * .08 or q[4] - y1 > h * .08
    cs = [c for c in blobs([[max(px[x, y]) - min(px[x, y]) > 30 and max(px[x, y]) > 120 and not px[x, y][0] < 110 for x in range(W)] for y in range(H)], W, H, 2) if c[0] >= W * H * .004]; best = cs[0] if cs else None
    if best and x0 <= (best[1] + best[3]) / 2 < x1 and y0 <= (best[2] + best[4]) / 2 < y1: return over(best)   # 칠한 칸을 자른 것
    for q in blobs([[sum(px[x, y]) < 720 for x in range(W)] for y in range(H)], W, H, 2):
        if q[0] < 25 or q[2] <= H * .12 or best and q[1] < best[3] and q[3] > best[1] and q[2] < best[4] and q[4] > best[2]: continue
        if min(q[3], x1) - max(q[1], x0) > w * .2 and min(q[4], y1) - max(q[2], y0) > h * .2 and over(q): return True
    return False
def crops(it):
    """받아 둔 그림마다 이 집만 크게 자른 것(_u.jpg) — 한 번만"""
    n = 0
    for v in it.values():
        for f in v.get('f') or []:
            if len(f) > 3: continue
            p = D('hug_plans', f[0] + '.jpg')
            if not os.path.exists(p): continue
            im = Image.open(p).convert('RGB'); b = unit_box(im, f[0].split('_')[0] not in NO_SIDE)
            if b and cut_off(im, b): log('잘릴 것 같아 안 자르고 그대로 둠', f[0]); b = None
            if b:
                c = im.crop(b); q = min(2.0, 760 / max(c.size)); c = c.resize((round(c.width * q), round(c.height * q)), Image.LANCZOS) if q > 1 else c; c.save(D('hug_plans', f[0] + '_u.jpg'), 'JPEG', quality=80, optimize=True); n += 1
            f.append(1 if b else 0)
    return n
def main():
    end = time.time() + (int(sys.argv[sys.argv.index('--limit') + 1]) if '--limit' in sys.argv else 600)
    H = load('etc.json', {}).get('hug_houses') or []; P = load('hug_plans.json', {}); it = P.setdefault('items', {}); os.makedirs(D('hug_plans'), exist_ok=True)
    no = lambda h: re.sub(r'.*no=', '', h.get('url') or '')
    todo = [h for h in sorted(H, key=lambda h: -(h.get('m2') or 0)) if (h.get('m2') or 0) >= 26.44 and 0 < (h.get('dep') or 0) <= 300_000_000 and re.fullmatch(r'\d{6,}', no(h)) and no(h) not in it]
    ok = bad = 0
    for h in todo:
        if time.time() > end or bad >= 6: break
        n = no(h)
        try:
            r = S.get(L + 's070103.jsp', params={'dt': re.sub(r'\D', '', h.get('date') or ''), 'no': n}, timeout=45, headers={'Referer': L + 's070102.jsp'}); r.raise_for_status()
            us = [x.get('src') for x in BeautifulSoup(r.content.decode('cp949', 'ignore'), 'html.parser').select('img[id^=imgSor]') if x.get('src')]
            fs = []
            for i, u in enumerate(us[:3]):
                u = re.sub(r'^http:', 'https:', u if u.startswith('http') else 'https://www.khug.or.kr' + u); q = S.get(u, timeout=45, headers={'Referer': L + 's070103.jsp'}); q.raise_for_status()
                im = Image.open(io.BytesIO(q.content)).convert('RGB'); im.thumbnail((1100, 1100)); f = n + ('' if not i else '_%d' % (i + 1)); im.save(D('hug_plans', f + '.jpg'), 'JPEG', quality=80, optimize=True)
                t = im.copy(); t.thumbnail((360, 360)); t.save(D('hug_plans', f + '_t.jpg'), 'JPEG', quality=72, optimize=True); fs.append([f, im.width, im.height])
            it[n] = {'f': fs, 'd': h.get('date'), 'a': h.get('base'), 'ho': h.get('ho'), 'm2': h.get('m2')}; ok += 1; bad = 0   # 그림이 없는 집도 적어 둠(f = [])
        except Exception as e: bad += 1; log('HUG 그림 fail', n, repr(e)[:80]); time.sleep(4 * bad)
        time.sleep(0.6)
    # 지난 회차 그림 정리: 지금 목록의 공고일과 다른 회차는 지움(목록이 비었으면 그대로)
    days = {h.get('date') for h in H if h.get('date')}
    for n in [k for k, v in it.items() if days and v.get('d') not in days]:
        for f in it[n].get('f') or []:
            for s in ('', '_t', '_u'):
                p = D('hug_plans', f[0] + s + '.jpg')
                if os.path.exists(p): os.remove(p)
        del it[n]
    print('이 집만 자른 그림', crops(it))
    P['about'] = "HUG 든든전세 집 번호 → 호별배치도 그림(data/hug_plans/<f>.jpg · 작은 것 _t · 넷째 값이 1이면 이 집만 자른 것 _u) — tools/hug_plans.py · 방 수는 hug_rooms.json(원본 그림을 보고 셀 것)"
    json.dump(P, open(D('hug_plans.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print('HUG 그림: 받음', ok, '· 남음', len(todo) - ok, '· 모두', len(it))
if __name__ == '__main__': main()
