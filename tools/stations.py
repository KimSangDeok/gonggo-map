# -*- coding: utf-8 -*-
"""수도권 지하철·전철역 이름·호선·좌표 → data/stations.json {updated, source, items:[[이름, 위도, 경도, [호선…]], …]}
왜: 역까지 거리가 SH 주택정보·서울시 단지정보에 있는 곳만 나오고 청년 매입임대·장기전세 일부·LH·사회주택은 비어 있었음(2026-12-28) → 좌표로 모든 단지에 같은 방식으로 셈
자료: 오픈스트리트맵(ODbL) — Overpass API. 역 = railway=station, 호선 = 그 역에 서는 노선 관계(route=subway/light_rail/train)의 이름
사용: python tools/stations.py  (.github/workflows/update-stations.yml — 달마다 한 번 · 손으로도)"""
import json, os, re, sys, datetime, time
import requests
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, 'data', 'stations.json')
BOX = '37.40,126.72,37.73,127.24'   # 서울 + 바로 옆
Q = '''[out:json][timeout:170];
(rel["type"="route"]["route"~"^(subway|light_rail|train|monorail)$"](%s);)->.r;
.r out body;
node(r.r)(%s)->.s; .s out body;
node["railway"="station"](%s); out body;''' % (BOX, BOX, BOX)
H = {'User-Agent': 'gonggo-map/1.0 (+https://github.com/KimSangDeok/gonggo-map)', 'Accept': 'application/json, */*'}
URLS = ['https://overpass-api.de/api/interpreter', 'https://overpass.private.coffee/api/interpreter', 'https://maps.mail.ru/osm/tools/overpass/api/interpreter']

def fetch():
    for i in range(3):
        for u in URLS:
            try:
                r = requests.post(u, data={'data': Q}, headers=H, timeout=200)
                print(u, r.status_code, len(r.content))
                if r.status_code == 200 and r.text.lstrip().startswith('{'): return r.json()
            except Exception as e: print(u, 'ERR', str(e)[:160])
        time.sleep(20)
    return None

LINES = [(r'GTX[- ]?A|수도권 광역급행철도 ?A|광역급행철도', 'GTX-A'), (r'신분당', '신분당선'), (r'수인|분당선', '수인분당선'), (r'경의|중앙선', '경의중앙선'), (r'경춘', '경춘선'), (r'공항철도|AREX', '공항철도'), (r'우이신설', '우이신설선'), (r'신림선', '신림선'),
         (r'김포\s*골드|김포\s*도시철도', '김포골드라인'), (r'서해선', '서해선'), (r'경강', '경강선'), (r'의정부\s*경전철', '의정부경전철'), (r'에버라인|용인\s*경전철', '용인에버라인'), (r'인천\s*(?:도시철도|지하철)?\s*1호선', '인천1호선'), (r'인천\s*(?:도시철도|지하철)?\s*2호선', '인천2호선'), (r'위례', '위례선'), (r'동북선', '동북선')]
def line(tags):
    n = ' '.join(str(tags.get(k, '')) for k in ('name', 'name:ko', 'official_name', 'network'))
    if re.search(r'KTX|ITX|SRT|무궁화|새마을|누리로|관광|화물|TEMU|고속철도|동해선|강릉선|경부선 ', n) and not re.search(r'광역급행철도|GTX', n): return ''
    for rx, v in LINES:
        if re.search(rx, n): return v
    m = re.search(r'(?<!\d)([1-9]) ?호선', n) or (re.match(r'^([1-9])$', str(tags.get('ref', ''))) if tags.get('route') == 'subway' else None)
    return m.group(1) + '호선' if m else ''
def nm(t): return re.sub(r'\s*\(.*?\)\s*', '', str(t.get('name:ko') or t.get('name') or '')).strip()
def key(s): return re.sub(r'역$', '', s) if len(s) > 2 else s   # '서울역' → '서울' 로 줄이면 안 되는 이름은 아래서 되돌림

def main():
    j = fetch()
    if not j: print('못 받음 — 지난 파일 그대로'); sys.exit(1 if not os.path.exists(OUT) else 0)
    el = j['elements']; nodes = {e['id']: e for e in el if e['type'] == 'node'}; rels = [e for e in el if e['type'] == 'relation']
    by = {}; skip = {}
    for r in rels:
        ln = line(r.get('tags', {}))
        if not ln: skip[r.get('tags', {}).get('name', '?')] = 1; continue
        for m in r.get('members', []):
            if m['type'] == 'node' and 'platform' not in m.get('role', '') and m['ref'] in nodes:
                n = nodes[m['ref']]; k = key(nm(n.get('tags', {})))
                if k: by.setdefault(k, []).append((ln, n['lat'], n['lon']))
    st = {}
    for e in nodes.values():
        t = e.get('tags', {})
        if t.get('railway') == 'station' and nm(t): st.setdefault(key(nm(t)), []).append((e['lat'], e['lon']))
    out = []
    for k, L in by.items():
        # 같은 이름이 멀리 떨어진 다른 역(예: 양평)이면 1.5km 묶음으로 나눔
        grp = []
        for ln, la, lo in L:
            g = next((g for g in grp if abs(g['la'] - la) < .013 and abs(g['lo'] - lo) < .016), None)
            if not g: g = {'la': la, 'lo': lo, 'L': []}; grp.append(g)
            g['L'].append((ln, la, lo))
        for g in grp:
            pts = [p for p in st.get(k, []) if abs(p[0] - g['la']) < .013 and abs(p[1] - g['lo']) < .016] or [(a, b) for _, a, b in g['L']]
            out.append([k, round(sum(p[0] for p in pts) / len(pts), 5), round(sum(p[1] for p in pts) / len(pts), 5), sorted({x[0] for x in g['L']})])
    out.sort(key=lambda x: (x[0], x[1]))
    if len(out) < 300: print('역이 너무 적음', len(out)); sys.exit(1)
    kst = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
    json.dump({'updated': kst.strftime('%Y-%m-%d'), 'source': '오픈스트리트맵(ODbL) Overpass — 역 위치·노선 관계', 'items': out}, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    cnt = {}
    for x in out:
        for l in x[3]: cnt[l] = cnt.get(l, 0) + 1
    names = sorted({(line(r.get('tags', {})), r.get('tags', {}).get('name', '?')) for r in rels if line(r.get('tags', {}))}); print('쓴 노선', names[:120])
    print(len(out), '역', cnt); print('안 쓴 노선', list(skip)[:40])
if __name__ == '__main__': main()
