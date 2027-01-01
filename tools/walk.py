# -*- coding: utf-8 -*-
"""집에서 지하철역 출구까지 실제로 걷는 길 → data/walk.json {updated, osm, source, items:{'위도,경도(다섯 자리)': [[역, m, 출구, [호선…]], …]}}
왜(2027-01-02 사용자 "걸어서15분은 무슨근거?"): 화면의 '걸어 14분'이 직선거리(SH 주택정보 920m)를 1분 67m 로 나눈 값이었음 — 수명산롯데캐슬 → 우장산역은 실제 1.6km · 24분(네이버 지도 도보, 3번 출구)
방법: 오픈스트리트맵 길 자료(Geofabrik 한국)를 OSRM 걷기 길찾기에 넣어, 가까운 역들의 출구까지 가장 빠른 길의 길이를 잼. 분 = 길이 ÷ 67m(시속 4km — 네이버 도보 1.6km=24분과 같은 빠르기)
  산(지도의 wood·forest) 안 길은 두 배로 느리게, 공원길·계단·오솔길·주차장 길도 조금 느리게 셈(lua) → 네이버 '추천'처럼 산을 안 넘고 큰길로 감. 이 값으로 수명산롯데캐슬 → 우장산역이 네이버와 똑같이 3번 출구 1.6km 로 나옴(느리게 안 세면 수명산을 넘어 1번 출구 1.3km)
  나서는 자리: 좌표는 건물 한가운데라 어느 쪽으로 나오는지 모름 → 작은 건물은 바로 옆 길(가장 가까운 길 + 12m 안), 100세대가 넘는 단지는 사방의 바깥 길까지(R — 단지 안 길이 지도에서 끊겨 있으면 몇백 m 를 돌았음. 철길·물길 너머는 뺌)
사용: python tools/walk.py need pos.json  → 아직 안 잰 집 수(GITHUB_OUTPUT need=)   ·   python tools/walk.py run pos.json [--all]   ·   python tools/walk.py lua <foot.lua 원본> <나올 파일>   ·   python tools/walk.py streets <s.osm.pbf> <나올 파일>
      python tools/walk.py probe pos.json [이름…]  → 길이 직선보다 너무 긴 집의 길 모양까지(눈으로 볼 때)
  .github/workflows/update-walk.yml — 날마다 새 집만, 달마다 길 자료를 새로 받아 전부"""
import gzip, json, math, os, re, sys, datetime, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, 'data', 'walk.json'); API = os.environ.get('OSRM', 'http://127.0.0.1:5000'); ENT = os.environ.get('ENT', 'osm/ent.geojson'); STR = os.environ.get('STR', 'osm/streets.json.gz')
SPEED, V = 67.0, 5 / 3.6   # m/분(화면) · m/초(foot.lua walking_speed 5km/h — 길 고를 때 무게)
def R(hh): return 200 if hh >= 1000 else 120 if hh >= 300 else 60 if hh >= 100 else 0   # 단지 크기 → 바깥 길을 찾는 거리(m)

def dist(a, b, c, d): r = math.pi / 180; x = (d - b) * r * math.cos((a + c) / 2 * r); y = (c - a) * r; return math.hypot(x, y) * 6371000
def load():
    try: return json.load(open(OUT, encoding='utf-8'))
    except Exception: return {'items': {}}
def get(u): return json.load(urllib.request.urlopen(API + u, timeout=60))

def lua(src, dst, svc=.7, path=.6, steps=.6):   # hill.lua = streets() 가 적은 '산·공원 안 길 번호 → 빠르기'
    s = open(src, encoding='utf-8').read(); n = 0
    for k, f in (('path', path), ('track', path), ('steps', steps)):
        s, c = re.subn(r'(\n\s*%s\s*=\s*)walking_speed(\s*,)' % k, r'\g<1>walking_speed*%s\2' % f, s); n += c
    m = re.search(r'\n(\s*)WayHandlers\.run\(profile, way, result, data, handlers\)\n', s)
    if n < 3 or not m: sys.exit('foot.lua 모양이 바뀜 — 못 고침')
    add = '\n  local k = HILL[way:id()] or (way:get_value_by_key("highway") == "service" and %s) or 1\n  if k ~= 1 then\n    if result.forward_speed and result.forward_speed > 0 then result.forward_speed = result.forward_speed * k end\n    if result.backward_speed and result.backward_speed > 0 then result.backward_speed = result.backward_speed * k end\n  end\n' % svc
    s = 'local HILL = dofile("/data/hill.lua")\n' + s[:m.end()] + add + s[m.end():]
    open(dst, 'w', encoding='utf-8').write(s)

PUB = set('residential living_street unclassified tertiary tertiary_link secondary secondary_link primary primary_link trunk pedestrian road'.split())
def streets(pbf, dst):   # 바깥 길(차도·골목·보도)과 못 건너는 것(땅 위 철길·물길·고속도로)의 선 조각 + 산·공원 안 길(hill.lua)
    import osmium; pub, bar, A, G, hill = [], [], [], {}, {}
    class Ar(osmium.SimpleHandler):
        def area(s, a):
            t = a.tags; k = .5 if t.get('natural') in ('wood', 'scrub') or t.get('landuse') == 'forest' else .8 if t.get('leisure') in ('park', 'nature_reserve') else None
            if not k: return
            for r in a.outer_rings():
                p = [(n.lat, n.lon) for n in r]; kx = math.cos(p[0][0] * math.pi / 180) * 111320; z = abs(sum((b[1] - p[0][1]) * (c[0] - p[0][0]) - (c[1] - p[0][1]) * (b[0] - p[0][0]) for b, c in zip(p, p[1:]))) / 2 * kx * 110950
                if z < 10000: continue   # 1만㎡(동네 놀이터·화단)보다 작으면 안 봄
                n = len(A); A.append((k, p)); la, lo = [q[0] for q in p], [q[1] for q in p]
                for i in range(int(min(la) / .004), int(max(la) / .004) + 1):
                    for j in range(int(min(lo) / .004), int(max(lo) / .004) + 1): G.setdefault((i, j), []).append(n)
    Ar().apply_file(pbf, locations=True)
    def slow(y, x):
        best = 1
        for n in G.get((int(y / .004), int(x / .004)), ()):
            k, p = A[n]
            if k >= best: continue
            c = False
            for (a, b), (d, e) in zip(p, p[1:]):
                if (a > y) != (d > y) and x < (e - b) * (y - a) / (d - a) + b: c = not c
            if c: best = k
        return best
    class H(osmium.SimpleHandler):
        def way(s, w):
            hw = w.tags.get('highway')
            if hw in ('footway', 'path', 'track', 'steps', 'pedestrian', 'cycleway', 'service', 'bridleway') and w.tags.get('footway') not in ('sidewalk', 'crossing') and w.tags.get('tunnel', 'no') == 'no':
                q = sorted(slow(n.lat, n.lon) for n in w.nodes if n.location.valid())
                if q and q[len(q) // 2] < 1: hill[w.id] = q[len(q) // 2]   # 가운데값 = 절반 넘게 산·공원 안
            t = w.tags; hw = t.get('highway'); up = t.get('tunnel', 'no') != 'no' or t.get('bridge', 'no') != 'no' or t.get('covered') == 'yes' or t.get('layer', '0').startswith('-')
            if up: return
            L = pub if hw in PUB or (hw == 'footway' and t.get('footway') == 'sidewalk') else bar if t.get('railway') in ('rail', 'light_rail', 'subway') or t.get('waterway') in ('river', 'stream', 'canal') or hw in ('motorway', 'motorway_link') else None
            if L is None or (L is pub and (t.get('access') in ('private', 'no') or t.get('foot') in ('no', 'private')) ): return
            p = [(round(n.lat, 6), round(n.lon, 6)) for n in w.nodes if n.location.valid()]
            L.extend([a[0], a[1], b[0], b[1]] for a, b in zip(p, p[1:]))
    H().apply_file(pbf, locations=True); open(os.path.join(os.path.dirname(os.path.abspath(dst)), 'hill.lua'), 'w').write('return {' + ','.join('[%d]=%s' % q for q in sorted(hill.items())) + '}\n'); print('산·공원', len(A), '· 그 안 길', len(hill)); json.dump({'pub': pub, 'bar': bar}, gzip.open(dst, 'wt'), separators=(',', ':')); print('바깥 길 조각', len(pub), '· 못 건너는 것', len(bar))

class Sides:   # 8방향마다 가장 가까운 바깥 길
    C = .002
    def __init__(s, f):
        d = json.load(gzip.open(f, 'rt')); s.g = ({}, {}); C = s.C
        for k, L in ((0, d['pub']), (1, d['bar'])):
            for q in L:
                for i in range(int(min(q[0], q[2]) / C), int(max(q[0], q[2]) / C) + 1):
                    for j in range(int(min(q[1], q[3]) / C), int(max(q[1], q[3]) / C) + 1): s.g[k].setdefault((i, j), []).append(q)
    def at(s, k, la, lo, r):
        n = int(r / 170) + 1; i0, j0 = int(la / s.C), int(lo / s.C); kx, ky = math.cos(la * math.pi / 180) * 111320, 110950
        for i in range(i0 - n, i0 + n + 1):
            for j in range(j0 - n, j0 + n + 1):
                for q in s.g[k].get((i, j), ()): yield (q[1] - lo) * kx, (q[0] - la) * ky, (q[3] - lo) * kx, (q[2] - la) * ky
    def find(s, la, lo, r):
        best = {}; kx, ky = math.cos(la * math.pi / 180) * 111320, 110950
        for ax, ay, bx, by in s.at(0, la, lo, r):
            dx, dy = bx - ax, by - ay; t = max(0, min(1, -(ax * dx + ay * dy) / ((dx * dx + dy * dy) or 1))); x, y = ax + t * dx, ay + t * dy; d = math.hypot(x, y); k = int((math.atan2(y, x) + math.pi) / (math.pi / 4)) % 8
            if d <= r and (k not in best or d < best[k][0]): best[k] = (d, x, y)
        bar = list(s.at(1, la, lo, r)); o = lambda ax, ay, bx, by, cx, cy: (bx - ax) * (cy - ay) - (by - ay) * (cx - ax); out = []
        for d, x, y in best.values():
            if any(o(0, 0, x, y, a, b) * o(0, 0, x, y, c, e) < 0 and o(a, b, c, e, 0, 0) * o(a, b, c, e, x, y) < 0 for a, b, c, e in bar): continue
            out.append((d * 1.2, la + y / ky, lo + x / kx))   # 단지 안은 곧게 못 가므로 1.2배
        return out

SPLIT = {'신촌': [(['2호선'], 37.55513, 126.93689), (['경의중앙선'], 37.55977, 126.94231)]}   # 이름은 같아도 따로 떨어진 역(700m, 안 이어짐)
def stations():
    st = []; far = 0; cut = 0
    for n, la, lo, l in json.load(open(os.path.join(ROOT, 'data', 'stations.json'), encoding='utf-8'))['items']: st += [{'n': n, 'la': a, 'lo': b, 'l': q, 'e': []} for q, a, b in SPLIT.get(n, [(l, la, lo)])]
    for f in json.load(open(ENT, encoding='utf-8'))['features']:
        if f['geometry']['type'] != 'Point': continue
        lo, la = f['geometry']['coordinates']; t = f['properties']; x = (str(t.get('name') or '') + ' ' + str(t.get('description') or '')).strip()   # 오픈스트리트맵엔 '신촌역 6번출구'가 설명(description) 칸에 적혀 있음
        if re.search(r'지하쇼핑|시티스타몰|지하상가|지하도상가', x): cut += 1; continue   # 지하상가 출입구 — 번호가 역 출구 번호와 겹침
        near = sorted(((dist(la, lo, s['la'], s['lo']), i) for i, s in enumerate(st) if abs(s['la'] - la) < .009 and abs(s['lo'] - lo) < .011))[:6]
        hit = next((i for w, d, i in sorted((-len(st[i]['n']), d, i) for d, i in near if d < 900 and re.search('(^|[^가-힣])' + re.escape(re.sub('역$', '', st[i]['n'])) + r'(역|\(|\s|\d)', x))), None)   # 적힌 역 이름(긴 것 먼저: 동대문역사문화공원 > 동대문)
        if hit is None and near and near[0][0] < 450: hit = near[0][1]
        if hit is None: far += 1; continue
        m = re.search(r'(\d+(?:-\d+)?)\s*번', x) or re.search(r'(\d+(?:-\d+)?)', str(t.get('ref') or '')); st[hit]['e'].append((la, lo, m.group(1) if m else '', t.get('railway') == 'train_station_entrance'))
    for s in st:
        sub = [e for e in s['e'] if not e[3]]; s['e'] = sub if len(sub) > 1 else s['e']   # 서울역처럼 기차역 출입구가 따로 있으면 지하철 출구만
        if len(s['l']) < 3:   # 같은 번호가 두 곳에 찍힌 출구는 역 가운데에서 가까운 것만(구산역 4번: 55m·241m — 서울시 글의 '4번출구 258m'는 가까운 쪽). 청량리·서울역처럼 노선마다 번호가 따로인 큰 역은 그대로
            c = {}
            for e in sorted(s['e'], key=lambda e: dist(e[0], e[1], s['la'], s['lo'])): c.setdefault(e[2] or len(c), []).append(e)
            s['e'] = [e for k, v in c.items() for e in v if e is v[0] or dist(e[0], e[1], v[0][0], v[0][1]) < 120]
    print('역', len(st), '· 출구 있는 역', sum(1 for s in st if s['e']), '· 출구', sum(len(s['e']) for s in st), '· 지하상가라 뺀 것', cut, '· 역을 못 찾은 출구', far, file=sys.stderr); return st

def snaps(la, lo, more, top, n):   # 가장 가까운 길 + more m 안(많아야 top)의 길 위 자리 [(m, 위도, 경도)]
    W = [(w['distance'], w['location'][1], w['location'][0]) for w in get('/nearest/v1/foot/%.6f,%.6f?number=30' % (lo, la))['waypoints']]; lim = max(W[0][0], min(W[0][0] + more, top)) + .01; out = []
    for d, y, x in W:
        if d <= lim and all(dist(y, x, q[1], q[2]) > 5 for q in out): out.append((d, y, x))
    return out[:n]
def ends(s):   # 역의 출구 자리마다 길 위 자리 셋까지 — 고가도로 밑 출구가 고가에만 붙어 돌아가던 것(독산역 2번)
    if 'x' not in s: s['x'] = [(q, e) for e in (s['e'] or [(s['la'], s['lo'], '', False)]) for q in snaps(e[0], e[1], 15, 40, 3)]
    return s['x']

def near(la, lo, hh, st, sides):   # [(m, 역 번호, 출구, 나선 자리, 출구 자리)] 가까운 순
    S = snaps(la, lo, 12, 60, 4); S += [q for q in (sides.find(la, lo, R(hh)) if R(hh) else []) if all(dist(q[1], q[2], p[1], p[2]) > 5 for p in S)]
    c = sorted((dist(la, lo, s['la'], s['lo']), i) for i, s in enumerate(st)); c = [x for x in c if x[0] < max(2500, c[0][0] * 2.2)][:9]; D = [(i, q, e) for d, i in c for q, e in ends(st[i])]; n = len(S); best = {}
    j = get('/table/v1/foot/' + ';'.join('%.6f,%.6f' % (q[2], q[1]) for q in S + [x[1] for x in D]) + '?sources=' + ';'.join(map(str, range(n))) + '&destinations=' + ';'.join(str(n + k) for k in range(len(D))) + '&annotations=distance,duration')
    for a in range(n):
        for b, (i, q, e) in enumerate(D):
            m, t = j['distances'][a][b], j['durations'][a][b]
            if m is None: continue
            x = S[a][0] + min(q[0], 60); w = t + x / V   # 길은 걸리는 시간으로 고르고(공원길·계단은 느림), 화면엔 그 길의 길이
            if i not in best or w < best[i][0]: best[i] = (w, max(m + x, dist(la, lo, e[0], e[1])), e[2], S[a], q)
    return sorted((m, i, ex, a, q) for i, (w, m, ex, a, q) in best.items())

def run(pos, every):
    old = load(); items = {} if every else dict(old.get('items') or {}); st = stations(); sides = Sides(STR); dbg = []; miss = []
    for k, la, lo, nm, hh in pos:
        if k in items: continue
        try: L = near(la, lo, hh, st, sides)
        except Exception as e: miss.append((nm, str(e)[:80])); continue
        if not L: miss.append((nm, '길 없음')); continue
        A = [L[0]]; B = next((x for x in L[1:] if x[0] < max(2000, L[0][0] * 1.35) and set(st[x[1]]['l']) - set(st[L[0][1]]['l'])), None)   # 둘째 역 = 다른 호선
        if B: A.append(B)
        items[k] = [[st[x[1]]['n'], int(round(x[0] / 10.0) * 10), x[2], st[x[1]]['l']] for x in A]; q = L[0][4]; dbg.append((round(L[0][0] / max(dist(la, lo, q[1], q[2]), 1), 2), nm, st[L[0][1]]['n'], int(L[0][0])))
    keep = {p[0] for p in pos}; kst = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
    if len(set(items) & keep) < .9 * len(keep): sys.exit('잰 집이 너무 적음 %d/%d %s' % (len(items), len(keep), miss[:5]))
    c = items.get(next((p[0] for p in pos if p[3] == '수명산롯데캐슬'), ''))   # 네이버와 맞춰 본 집(우장산역 1.6km) — 길 설정이 바뀌어 다시 산을 넘으면 첫 역이 우장산 1.3km 로 나옴
    if every and c and c[0][0] == '우장산' and c[0][1] < 1500: sys.exit('수명산롯데캐슬 → 우장산역이 %dm — 네이버 도보 1.6km 와 다름(산길로 감). 올리지 않음' % c[0][1])
    out = {'updated': kst.strftime('%Y-%m-%d'), 'osm': os.environ.get('OSM_DAY') or old.get('osm') or '', 'source': '오픈스트리트맵(ODbL) 길 자료 · OSRM 걷기 길찾기 — 역 출구까지', 'items': {k: items[k] for k in sorted(items) if k in keep}}
    json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':')); print('잰 집', len(dbg), '· 모두', len(out['items']), '· 못 잰 집', miss[:20])
    r = sorted(d for d in dbg if d[3] > 200)
    if r: print('걷는 길 ÷ 직선 — 가운데 %.2f · 큰 쪽 %s' % (r[len(r) // 2][0], r[-10:]))

def probe(pos, names):   # 시험: 집마다 가까운 역 셋, 길이 직선의 1.8배를 넘거나 이름을 준 집은 길 모양까지
    st = stations(); sides = Sides(STR); out = []
    for k, la, lo, nm, hh in pos:
        L = near(la, lo, hh, st, sides); q = L[0][4]; d = dist(la, lo, q[1], q[2]); r = {'nm': nm, 'k': k, 'hh': hh, 'many': [[st[x[1]]['n'], x[2], round(x[0]), round(dist(la, lo, x[4][1], x[4][2])), round(x[3][0])] for x in L[:4]]}
        if (L[0][0] > 1.8 * d and L[0][0] - d > 200) or nm in names: r['line'] = [[[lo, la]] + get('/route/v1/foot/%.6f,%.6f;%.6f,%.6f?overview=full&geometries=geojson' % (y[3][2], y[3][1], y[4][2], y[4][1]))['routes'][0]['geometry']['coordinates'] for y in L[:2]]
        out.append(r)
    print(json.dumps(out, ensure_ascii=False))

def main():
    a = sys.argv[1:]
    if a[0] == 'lua': return lua(a[1], a[2], *[float(x) for x in a[3:6]])
    if a[0] == 'streets': return streets(a[1], a[2])
    pos = json.load(open(a[1], encoding='utf-8'))
    if a[0] == 'probe': return probe(pos, a[2:])
    if a[0] == 'need':
        o = load(); n = sum(1 for p in pos if p[0] not in (o.get('items') or {})); now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime('%Y-%m')
        every = o.get('updated', '')[:7] != now or os.environ.get('EVERY') == '1'; print('안 잰 집', n, '· 길 자료', o.get('osm'), '· 전부 다시', every)
        if os.environ.get('GITHUB_OUTPUT'): open(os.environ['GITHUB_OUTPUT'], 'a').write('need=%d\nall=%s\nmonth=%s\n' % (len(pos) if every else n, '--all' if every else '', now))
        return
    run(pos, '--all' in a)
if __name__ == '__main__': main()
