# -*- coding: utf-8 -*-
"""SH 청년 매입임대 새 회차 — photo-audit 갈래의 후보(tools/mi_photos.py --cand)에서 사이트에 올릴 것 고르기 → data/mi_photos/*.webp + data/mi_photos.json
사용: python tools/mi_pick.py <후보 폴더(index.json 이 있는 mi)> [--sheet <보기판 폴더>]
차례: 쉬운 평면도(data/plan_easy.json 의 mi 칸) → 원본 도면(이번에 나온 층) → 이번에 나온 호실 사진(주택형마다 두 호실까지) → 건물 겉모습·둘레
사람이(Claude) 본 것은 data/mi_pick.json 에: fl {집 번호: {도면 PDF 쪽: [층] 또는 ['h205', …](호실마다 그린 쪽)}} · no ['집 번호/파일'] 쓰지 않을 그림(번호판·사람·딴 건물) · cap {'집 번호/파일': 설명}
  crop {집 번호: [{f 파일, b [왼,위,오,아래 0~1], h 호, c 설명}]} 사진대장(한 쪽에 여러 장)·사람이나 번호판을 잘라 낼 것 — 이 칸이 있는 파일은 잘라 낸 것만 씀
호수가 안 적힌 사진은 설명에 '호실 표시 없음' — 어느 집 사진인지 모르는 것을 아는 척하지 않기(2026-12 사용자 "사진 내 순위에 해당하는 사진 맞아?")"""
import io, json, os, re, sys, collections
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'mi_photos')
ROOM = ['거실', '주방', '부엌', '침실', '안방', '작은방', '방', '욕실', '화장실', '현관', '다용도실', '보일러실', '세탁', '발코니', '베란다', '테라스', '드레스룸', '팬트리', '붙박이장', '내부', '커뮤니티', '창']
EXT = re.compile(r'전경|외관|외부|정면|배면|본건|건물'); INN = re.compile('내부|' + '|'.join(k for k in ROOM if k not in ('방', '창', '커뮤니티', '현관')) + r'|방\b|방\)|방\.')
SKIP = re.compile(r'주위|주변|도로|환경|접면|옥탑|옥상|입구|출입|현관|주차|계단|복도|기계|창고|커뮤니티|엘리|승강|소방|전기|우편')   # 집을 고르는 데 안 쓰는 것(둘레 거리는 카드의 거리뷰로 봄 — 지나가는 사람·차 번호판도 안 올리게)


def sort_of(n):   # 사진 이름 → 'in' 실내 · 'ext' 겉모습 · 'ver' 베란다 · '' 안 씀 · '?' 이름만으로 모름
    n = os.path.basename(n or '')
    if re.search('베란다|테라스|발코니', n): return 'ver'
    if INN.search(n): return 'in'
    if SKIP.search(n): return ''
    return 'ext' if EXT.search(n) else '?'
load = lambda f: json.load(open(os.path.join(ROOT, 'data', f), encoding='utf-8'))


def rng(f):   # [2,3] → '2~3층'
    f = sorted(f); return '%d층' % f[0] if len(f) == 1 else '%d~%d층' % (f[0], f[-1]) if f[-1] - f[0] == len(f) - 1 else '·'.join(map(str, f)) + '층'


def cap_of(x):   # 사진 이름 → '402호 거실' / '38.44㎡(11.6평) 집 거실' / '건물 겉모습' / '201호(이번에 안 나온 집) 내부' / '내부(호실 표시 없음)'
    n = re.sub(r'\.\w+$', '', os.path.basename(x.get('n') or '')); r = next((k for k in ROOM if k in n), '') or '내부'; h = x.get('ho')
    if isinstance(h, float): return '%s㎡(%.1f평) 집%s' % (('%.2f' % h).rstrip('0').rstrip('.'), h / 3.3058, '' if r == '내부' else ' ' + r)
    if h: return '%d호 %s' % (h, r)
    if sort_of(n) == 'ext': return '건물 겉모습'
    o = re.search(r'(?<!\d)(\d{3,4})\s*호?(?!\d)', n); return ('%d호(이번에 안 나온 집) %s' % (int(o.group(1)), r)) if o else r + '(호실 표시 없음)'


def spread(L, k):   # 골고루 k 장: 방 이름이 겹치지 않는 것 먼저
    if len(L) <= k: return L
    out, seen = [], set()
    for x in L:
        r = next((q for q in ROOM if q in (x.get('n') or '')), '')
        if r and r not in seen and r not in ('내부', '창'): seen.add(r); out.append(x)
    rest = [x for x in L if x not in out]
    while len(out) < k and rest: out.append(rest.pop(0) if len(out) % 2 else rest.pop(len(rest) // 2))
    return sorted(out[:k], key=L.index)


def photo_like(p):   # 흰 바탕 도면·글이 아니라 사진인지
    px = list(Image.open(p).convert('RGB').resize((60, 60)).getdata()); return sum(1 for q in px if min(q) > 235) < 0.35 * len(px)


def put(src, name, w, q, box=None):
    im = Image.open(src).convert('RGB')
    if box: im = im.crop((int(box[0] * im.width), int(box[1] * im.height), int(box[2] * im.width), int(box[3] * im.height)))
    im.thumbnail((w, w), Image.LANCZOS); im.save(os.path.join(OUT, name + '.webp'), 'WEBP', quality=q, method=6)
    im.thumbnail((320, 320), Image.LANCZOS); im.save(os.path.join(OUT, name + 't.webp'), 'WEBP', quality=60, method=6)
    return 'data/mi_photos/' + name + '.webp', 'data/mi_photos/' + name + 't.webp'


def main(src, sheet=None):
    T = json.load(open(os.path.join(src, 'index.json'), encoding='utf-8'))['targets']; R = load('mi_round.json'); P = load('mi_pick.json'); FL, NO, CAP, CROP = P.get('fl') or {}, set(P.get('no') or []), P.get('cap') or {}, P.get('crop') or {}
    E = collections.defaultdict(list); EI = load('plan_easy/index.json')['items']
    for k, it in load('plan_easy.json')['items'].items():
        if it.get('mi'): E[it['mi']['addr']].append((it, EI[k]))
    G, M2 = collections.defaultdict(list), {}
    for g in R['groups']:
        if g['sex'] != '여성': G[g['addr']].append((g['ty'], [int(re.sub(r'\D', '', h)) for h in g['hos']])); M2[g['addr'], g['ty']] = sorted(set(g['m2s']))
    os.makedirs(OUT, exist_ok=True); [os.remove(os.path.join(OUT, f)) for f in os.listdir(OUT)]
    items, warn = {}, []
    for t in T:
        tys = [x for x in G[t['addr']]]; its = [x for x in t.get('items') or [] if t['id'] + '/' + x['f'] not in NO]; o = []; used = 0
        path = lambda x: os.path.join(src, t['id'], x['f']); cap = lambda x: CAP.get(t['id'] + '/' + x['f']) or cap_of(x)
        for it, f in E.get(t['addr'], []): o.append({'u': f, 'th': f, 'c': '쉬운 평면도 · ' + it['mi']['c'], 'pl': 1, 'ty': it['ty']})
        fl = dict(FL.get(t['id']) or {}); got = set()
        if not fl:   # 신규 집: 전자팸플릿 '층별 도면안내 [ 지상 2~3층 ]' 쪽(호마다 전용면적표가 같이 있음)
            for x in its:
                m = x['k'] == '전자팸플릿' and x.get('n') is None and re.search(r'\[\s*지상\s*(\d+)\s*(?:[~,·]\s*(\d+))?\s*층', x.get('txt') or '')
                if m: fl['P%d' % x['pg']] = list(range(int(m.group(1)), int(m.group(2) or m.group(1)) + 1))
        for x in its:   # 원본 도면: 이번에 나온 층
            if x['k'] not in ('도면', '도면 및 사진', '전자팸플릿') or not x.get('pg') or x.get('n') is not None: continue
            f = fl.get(('P' if x['k'] == '전자팸플릿' else '') + str(x['pg'])) or []; hh = {int(q[1:]) for q in f if isinstance(q, str)}   # ['h205', …] = 호실마다 그린 단위세대 평면도
            mine = sorted(h for _, hs in tys for h in hs if (h in hh if hh else h // 100 in f)); hit = [ty for ty, hs in tys if set(hs) & set(mine)]
            if not hit: continue
            if hh: f = sorted({h // 100 for h in mine})
            u, th = put(path(x), '%s-%s' % (t['id'], x['f'][:-4]), 1700, 45, (.05, .14, .95, .95) if x['k'] == '전자팸플릿' else None); got |= set(f); o.append({'u': u, 'th': th, 'c': '원본 도면 · ' + (CAP[t['id'] + '/' + x['f']] + ' ' if t['id'] + '/' + x['f'] in CAP else '') + ('·'.join(map(str, mine)) + '호' if hh else rng(f)), 'pl': 1, 'ty': sorted(set(hit))})
        miss = {h // 100 for _, hs in tys for h in hs} - got
        if miss: warn.append('%s %s 도면 없는 층 %s' % (t['id'], t['name'], sorted(miss)))
        cr = CROP.get(t['id']) or []; cf = {c['f'] for c in cr}; pam = lambda x: '팸플릿' in x['src'] or x['src'].endswith('_청년 매입임대.pdf'); n0 = len(o)
        ph = [x for x in its if x['k'] in ('사진', '도면 및 사진') and x['f'] not in cf and not pam(x) and (x.get('n') is not None or t['id'] + '/' + x['f'] in CAP)]   # 전자팸플릿 사진은 같은 것이 [사진] 묶음에 더 크게 있음 · 한 쪽에 사진 한 장인 PDF 는 사람이 보고 cap 을 적은 것만
        for i, c in enumerate(cr):
            ty = next((ty for ty, hs in tys if c.get('h') in hs), None); u, th = put(os.path.join(src, t['id'], c['f']), '%s-%sc%d' % (t['id'], c['f'][:-4], i), 640 if not c.get('h') and EXT.search(c['c']) else 1000, 62, c['b']); o.append(dict({'u': u, 'th': th, 'c': c['c']}, **({'ty': ty} if ty else {})))
        for ty, hs in tys:
            hv = [h for h in dict.fromkeys(hs) if any(x.get('ho') == h for x in ph)][:2] or [a for a in M2[t['addr'], ty] if any(x.get('ho') == a for x in ph)][:3]
            for h in hv:
                hx = [x for x in ph if x.get('ho') == h]; hx = [x for x in hx if sort_of(x['n']) != ''] or hx
                for x in spread(hx, 6 if len(hv) == 1 else 4): u, th = put(path(x), '%s-%s' % (t['id'], x['f'][:-4]), 1000, 62); o.append({'u': u, 'th': th, 'c': cap(x), 'ty': ty})
        oth = [x for x in ph if not x.get('ho')]; so = {id(x): 'in' if t['id'] + '/' + x['f'] in CAP else sort_of(x['n']) for x in oth}; ex = [] if any(c['c'] == '건물 겉모습' for c in cr) else [x for x in oth if so[id(x)] == 'ext'][:2 if E.get(t['addr']) else 1]; ex = ex or ([] if any(c['c'] == '건물 겉모습' for c in cr) else [x for x in its if pam(x) and x['k'] == '사진' and sort_of(x.get('n')) == 'ext' and len(x['n']) < 20][:1]); ins = [x for x in oth if so[id(x)] in ('in', '?')]; ins = [x for x in ins if not re.search(r'\d{3,4}\s*호', x.get('n') or '')] or ins
        inn = lambda: any(not x.get('pl') and x['c'] != '건물 겉모습' for x in o)
        for x in (spread(ins, 5) if not inn() else []) + ex: u, th = put(path(x), '%s-%s' % (t['id'], x['f'][:-4]), 640 if x in ex else 1000, 62); o.append({'u': u, 'th': th, 'c': cap(x)})   # 겉모습은 작게(차 번호판이 안 읽히게)
        o.sort(key=lambda x: 0 if x.get('pl') else 2 if x['c'] == '건물 겉모습' else 1)   # 평면도 → 집 안 → 겉모습
        if not inn(): warn.append('%s %s 실내 사진 없음%s' % (t['id'], t['name'], '' if len(o) > n0 else ' · 겉모습도 없음'))
        if o: items[t['addr']] = {**({} if inn() else {'np': 1}), 'src': 'SH 공고 첨부 자료(웹하드 도면·사진%s)' % (' · 전자팸플릿' if any(x['k'] == '전자팸플릿' for x in its) else ''), 't': o}
    json.dump({'updated': R.get('updated'), 'id': R['id'], 'items': items}, open(os.path.join(ROOT, 'data', 'mi_photos.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    n = sum(len(v['t']) for v in items.values()); b = sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT)); print('집', len(items), '· 그림', n, '· %.1fMB' % (b / 1e6)); print('\n'.join(warn))
    if sheet: sheets(items, T, sheet)


def sheets(items, T, d):   # 눈으로 볼 보기판: 사진만 모아 한 장에 60칸
    from PIL import ImageDraw, ImageFont
    os.makedirs(d, exist_ok=True); L = [(t['id'], x) for t in T for x in (items.get(t['addr']) or {}).get('t', []) if not x.get('pl')]; fn = ImageFont.load_default(16)
    for p in range(0, len(L), 70):
        o = Image.new('RGB', (10 * 164, 7 * 150), 'white'); dr = ImageDraw.Draw(o)
        for i, (id, x) in enumerate(L[p:p + 70]):
            im = Image.open(os.path.join(ROOT, x['u'])); im.thumbnail((160, 128)); X, Y = i % 10 * 164, i // 10 * 150; o.paste(im, (X, Y + 18)); dr.text((X + 1, Y), id + '/' + os.path.basename(x['u'])[4:-5] + (' ' + re.match(r'\d+', x['c']).group(0) if re.match(r'\d+', x['c']) else ''), fill='red', font=fn)
        o.save(os.path.join(d, 'p%02d.png' % (p // 70)))
    print('보기판', (len(L) + 69) // 70, '장 · 사진', len(L))


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]; main(a[0], a[1] if '--sheet' in sys.argv else None)
