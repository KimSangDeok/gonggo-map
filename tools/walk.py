# -*- coding: utf-8 -*-
"""집에서 지하철역 출구까지 실제로 걷는 길 → data/walk.json {updated, source, items:{'위도,경도(다섯 자리)': [[역, m, 출구, [호선…]], …]}}
왜(2027-01-02 사용자 "걸어서15분은 무슨근거?"): 화면의 '걸어 14분'이 직선거리(SH 주택정보 920m)를 1분 67m 로 나눈 값이었음 — 수명산롯데캐슬은 실제 1.6km · 24분(네이버 지도 도보)
방법: 오픈스트리트맵 길 자료(Geofabrik 한국)를 OSRM 걷기 길찾기에 넣어, 가까운 역들의 출구까지 가장 빠른 길의 길이를 잼. 분 = 길이 ÷ 67m(시속 4km — 네이버 도보 1.6km=24분과 같은 빠르기)
  산길(path·track)·계단은 느리게 셈 → 네이버 '추천'처럼 꼭 짧을 때만 지나감. 집 좌표에서 길까지 떨어진 거리도 더함
사용: python tools/walk.py need pos.json  → 아직 안 잰 집 수(GITHUB_OUTPUT need=)   ·   python tools/walk.py run pos.json [--all]   ·   python tools/walk.py lua <foot.lua 원본> <나올 파일>
  .github/workflows/update-walk.yml — 날마다 새 집만, 달마다 길 자료를 새로 받아 전부"""
import json, math, os, re, sys, datetime, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, 'data', 'walk.json'); API = os.environ.get('OSRM', 'http://127.0.0.1:5000'); ENT = os.environ.get('ENT', 'osm/ent.geojson')
SPEED = 67.0   # m/분

def dist(a, b, c, d): r = math.pi / 180; x = (d - b) * r * math.cos((a + c) / 2 * r); y = (c - a) * r; return math.hypot(x, y) * 6371000
def load():
    try: return json.load(open(OUT, encoding='utf-8'))
    except Exception: return {'items': {}}

def lua(src, dst, svc=.5, foot=.7, path=.5, steps=.7):
    s = open(src, encoding='utf-8').read(); n = 0
    for k, f in (('path', path), ('track', path), ('steps', steps)):
        s, c = re.subn(r'(\n\s*%s\s*=\s*)walking_speed(\s*,)' % k, r'\g<1>walking_speed*%s\2' % f, s); n += c
    m = re.search(r'\n(\s*)WayHandlers\.run\(profile, way, result, data, handlers\)\n', s)
    if n < 3 or not m: sys.exit('foot.lua 모양이 바뀜 — 못 고침')
    add = '\n  local hw, fw, k = way:get_value_by_key("highway"), way:get_value_by_key("footway"), 1\n  if hw == "service" then k = %s elseif hw == "footway" and fw ~= "sidewalk" and fw ~= "crossing" and fw ~= "traffic_island" then k = %s end\n  if k ~= 1 then\n    if result.forward_speed and result.forward_speed > 0 then result.forward_speed = result.forward_speed * k end\n    if result.backward_speed and result.backward_speed > 0 then result.backward_speed = result.backward_speed * k end\n  end\n' % (svc, foot)
    s = s[:m.end()] + add + s[m.end():]
    open(dst, 'w', encoding='utf-8').write(s)

def stations():
    st = [{'n': x[0], 'la': x[1], 'lo': x[2], 'l': x[3], 'e': []} for x in json.load(open(os.path.join(ROOT, 'data', 'stations.json'), encoding='utf-8'))['items']]
    far = 0
    for f in json.load(open(ENT, encoding='utf-8'))['features']:
        if f['geometry']['type'] != 'Point': continue
        lo, la = f['geometry']['coordinates']; t = f['properties']; name = str(t.get('name') or '')
        near = sorted(((dist(la, lo, s['la'], s['lo']), i) for i, s in enumerate(st) if abs(s['la'] - la) < .008 and abs(s['lo'] - lo) < .01))[:4]
        hit = next((i for d, i in near if d < 700 and st[i]['n'] and re.search(re.escape(st[i]['n']) + r'(역|$|\s|\d|\()', name)), None)   # 출구 이름에 역 이름이 있으면 그 역
        if hit is None and near and near[0][0] < 450: hit = near[0][1]
        if hit is None: far += 1; continue
        m = re.search(r'\d+(-\d+)?', str(t.get('ref') or '') or name); st[hit]['e'].append((la, lo, m.group(0) if m else ''))
    print('역', len(st), '· 출구 있는 역', sum(1 for s in st if s['e']), '· 출구', sum(len(s['e']) for s in st), '· 역을 못 찾은 출구', far); return st

def stations_q():
    import io, contextlib
    with contextlib.redirect_stdout(io.StringIO()): return stations()

def get(u): return json.load(urllib.request.urlopen(API + u, timeout=60))
def starts(la, lo):   # 집에서 나서는 자리 = 집 좌표 둘레의 길들(가장 가까운 길 + 30m 안, 많아야 60m) — 좌표는 건물 한가운데라 어느 쪽으로 나오는지 모름: 가장 가까운 길이 뒷골목이면 큰길로 나오는 사람도 돌아가는 것으로 나왔음(역 앞 건물이 200~400m)
    W = [(w['distance'], w['location'][1], w['location'][0]) for w in get('/nearest/v1/foot/%.6f,%.6f?number=40' % (lo, la))['waypoints']]; lim = max(W[0][0], min(W[0][0] + 30, 60)) + .01; out = []
    for d, y, x in W:
        if d <= lim and all(dist(y, x, q[1], q[2]) > 6 for q in out): out.append((d, y, x))
    return out[:10]

def table(la, lo, pts, one=False):   # 출구마다 (m, 나선 자리에서 길까지) — 여러 자리 가운데 걸리는 시간이 가장 짧은 것(산길·단지 안 길은 느리게 셈)
    S = starts(la, lo); S = S[:1] if one else S; n = len(S); c = ';'.join('%.6f,%.6f' % (x, y) for y, x in [q[1:] for q in S] + [p[:2] for p in pts])
    j = get('/table/v1/foot/' + c + '?sources=' + ';'.join(map(str, range(n))) + '&destinations=' + ';'.join(str(n + i) for i in range(len(pts))) + '&annotations=distance,duration'); out = []
    for k in range(len(pts)):
        sn = min(j['destinations'][k]['distance'], 60); q = [(j['durations'][i][k] + (S[i][0] + sn) / .7, S[i][0] + sn + j['distances'][i][k], i) for i in range(n) if j['distances'][i][k] is not None]
        out.append(min(q) + (S[min(q)[2]],) if q else None)
    return out   # [(무게, m, 자리 번호, 자리)]

def near(la, lo, st, one=False):
    c = sorted((dist(la, lo, s['la'], s['lo']), i) for i, s in enumerate(st)); c = [x for x in c if x[0] < max(2500, c[0][0] * 2.2)][:9]; pts = []; who = []
    for d, i in c:
        for e in (st[i]['e'] or [(st[i]['la'], st[i]['lo'], '')]): pts.append(e[:2]); who.append((i, e[2], e))
    best = {}
    for (i, ex, e), r in zip(who, table(la, lo, pts, one)):
        if r and (i not in best or r[0] < best[i][0]): best[i] = (r[0], r[1], ex, r[3], e)
    return sorted((m, i, ex, a, e) for i, (w, m, ex, a, e) in best.items())   # [(m, 역, 출구, 나선 자리, 출구 자리)]

def run(pos, every):
    old = load(); items = {} if every else dict(old.get('items') or {}); st = stations(); dbg = []; miss = []
    for k, la, lo, nm in pos:
        if k in items: continue
        try: L = near(la, lo, st)
        except Exception as e: miss.append((nm, str(e)[:80])); continue
        if not L: miss.append((nm, '길 없음')); continue
        A = [L[0]]; B = next((x for x in L[1:] if x[0] < max(2000, L[0][0] * 1.35) and set(st[x[1]]['l']) - set(st[L[0][1]]['l'])), None)   # 둘째 역 = 다른 호선
        if B: A.append(B)
        items[k] = [[st[x[1]]['n'], int(round(x[0] / 10.0) * 10), x[2], st[x[1]]['l']] for x in A]
        s0 = st[L[0][1]]; dbg.append([nm, k, s0['n'], int(L[0][0]), int(dist(la, lo, s0['la'], s0['lo'])), L[0][2]])
    keep = {p[0] for p in pos}; kst = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
    if len(items) < .9 * len(keep): sys.exit('잰 집이 너무 적음 %d/%d %s' % (len(items), len(keep), miss[:5]))
    out = {'updated': kst.strftime('%Y-%m-%d'), 'osm': os.environ.get('OSM_DAY') or old.get('osm') or '', 'source': '오픈스트리트맵(ODbL) 길 자료 · OSRM 걷기 길찾기 — 역 출구까지', 'items': {k: items[k] for k in sorted(items) if k in keep}}
    json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':')); print('잰 집', len(dbg), '· 모두', len(out['items']), '· 못 잰 집', miss[:20])
    if os.environ.get('DBG'): json.dump(dbg, open(os.environ['DBG'], 'w', encoding='utf-8'), ensure_ascii=False)
    r = sorted((d[3] / max(d[4], 1), d) for d in dbg if d[4] > 200)
    if r: print('걷는 길 ÷ 직선 — 가운데 %.2f · 작은 쪽 %s · 큰 쪽 %s' % (r[len(r) // 2][0], [(round(a, 2), d[0], d[2], d[3]) for a, d in r[:6]], [(round(a, 2), d[0], d[2], d[3]) for a, d in r[-10:]]))

def main():
    a = sys.argv[1:]
    if a[0] == 'lua': return lua(a[1], a[2], *[float(x) for x in a[3:7]])
    if a[0] == 'probe':   # 시험: 집마다 가까운 역 넷 — 자리 하나로 잰 것과 여럿으로 잰 것, 출구까지 직선, 길 모양(길이가 직선의 1.9배를 넘을 때)
        st = stations_q(); out = []
        for k, la, lo, nm in json.load(open(a[1], encoding='utf-8')):
            A, B = near(la, lo, st), near(la, lo, st, True); o = lambda L: [[st[x[1]]['n'], x[2], round(x[0]), round(dist(la, lo, x[4][0], x[4][1])), round(x[3][0])] for x in L[:4]]; r = {'nm': nm, 'k': k, 'many': o(A), 'one': o(B)}; x = A[0]; d = dist(la, lo, x[4][0], x[4][1])
            if (x[0] > 1.8 * d and x[0] - d > 200) or nm in a[2:]:
                r['line'] = [get('/route/v1/foot/%.6f,%.6f;%.6f,%.6f?overview=full&geometries=geojson' % (y[3][2], y[3][1], y[4][1], y[4][0]))['routes'][0]['geometry']['coordinates'] for y in A[:2]]
            out.append(r)
        return print(json.dumps(out, ensure_ascii=False))
    pos = json.load(open(a[1], encoding='utf-8'))
    if a[0] == 'need':
        o = load(); n = sum(1 for p in pos if p[0] not in (o.get('items') or {})); now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime('%Y-%m')
        every = o.get('osm', '')[:7] != now; print('안 잰 집', n, '· 길 자료', o.get('osm'), '· 전부 다시', every)
        if os.environ.get('GITHUB_OUTPUT'): open(os.environ['GITHUB_OUTPUT'], 'a').write('need=%d\nall=%s\nmonth=%s\n' % (len(pos) if every else n, '--all' if every else '', now))
        return
    run(pos, '--all' in a)
if __name__ == '__main__': main()
