# -*- coding: utf-8 -*-
"""LH 공고 페이지의 단지 그림(형마다 평면도·투시도, 조감도·전경·배치도) → data/lh_plans/<번호>.jpg(크게) · _t.jpg(작은 그림) · data/lh_plans.json {단지 이름: {url, posted, pl:[{ty, id, id3, d, rm}], im:[{k, id}]}}.
2026-12-28: LH 카드에 '평면도는 공고에 붙은 팸플릿 PDF 에만 있음'이라고 적혀 있었는데 틀린 말 — 공고 페이지에 형마다 평면도가 있고, 방 구조를 글로도 적어 둠('좌측에는 침실 두 개').
- 대상: data/lh.json 의 공고에 나온 단지(sources.lh_pics 가 pl·im 을 붙임). 같은 단지가 여러 공고에 나오면 가장 늦은 공고 것
- 방 구조 rm: LH 설명글에 침실 수가 있을 때만(거실 겸 침실뿐이면 원룸). 글이 없으면 비워 둠 → 그림을 보고 index.html RM_LH 에 적을 것(check-layout 이 '방 구조 모름'으로 알려 줌)
- 이미 받은 그림은 건너뜀 · 더는 안 쓰는 그림은 지움 · 개인정보 없음(LH 공개 자료)"""
import os, sys, re, io, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sources import S, log, LH_FILE
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT, IDX = os.path.join(ROOT, 'data', 'lh_plans'), os.path.join(ROOT, 'data', 'lh_plans.json')
FULLW, THW = 1200, 360
OUTSIDE = {'68584504'}   # LH 가 '투시도' 칸에 집 안이 아니라 건물 겉모습을 올린 것(강서염창 59A) → 건물 그림으로
NUM = {'한': 1, '하나': 1, '두': 2, '둘': 2, '세': 3, '셋': 3, '네': 4}

def rooms(d):
    """LH 가 적은 평면도 설명글 → ['one'|'half'|'two'] 또는 None(글에 방 수가 없음)"""
    t = re.sub(r'\s+', ' ', d or ''); b = re.sub(r'거실\s*(?:겸|/|·)\s*침실|침실\s*(?:겸|/|·)\s*거실', '거침', t)
    n = 0
    for m in re.finditer(r'침실\s*(?:이|은|는)?\s*(\d|한|하나|두|둘|세|셋|네)\s*(?:개|곳|칸)?', b): n = max(n, int(m.group(1)) if m.group(1).isdigit() else NUM[m.group(1)])
    if n: return ['half' if n == 1 else 'two']
    k = len(re.findall('침실', b))
    if k: return ['half' if k == 1 else 'two'] if '거실' in b or '거침' in b else None
    return ['one'] if '거침' in b else None

def grab(i):
    f, t = os.path.join(OUT, i + '.jpg'), os.path.join(OUT, i + '_t.jpg')
    if os.path.exists(f) and os.path.exists(t): return True
    from PIL import Image
    try:
        r = S.get(LH_FILE + i, timeout=90, headers={'Referer': 'https://apply.lh.or.kr/lhapply/apply/wt/wrtanc/selectWrtancList.do?mi=1026'}); r.raise_for_status()
        im = Image.open(io.BytesIO(r.content))
        if im.mode in ('RGBA', 'LA', 'P'): im = im.convert('RGBA'); bg = Image.new('RGB', im.size, 'white'); bg.paste(im, mask=im.split()[-1]); im = bg
        im = im.convert('RGB')
    except Exception as e: log('LH 그림 fail', i, repr(e)); return False
    for p, w, q in ((f, FULLW, 84), (t, THW, 80)):
        x = im if im.width <= w else im.resize((w, max(1, round(im.height * w / im.width))), Image.LANCZOS); x.save(p, 'JPEG', quality=q, optimize=True)
    time.sleep(0.3); return True

def main():
    os.makedirs(OUT, exist_ok=True); lh = json.load(open(os.path.join(ROOT, 'data', 'lh.json'), encoding='utf-8')); prev = json.load(open(IDX, encoding='utf-8')).get('items', {}) if os.path.exists(IDX) else {}
    items = {}
    for it in sorted(lh.get('items', []), key=lambda x: x.get('posted') or ''):   # 늦은 공고가 덮어씀
        for c in it.get('complexes') or []:
            if c.get('name') and (c.get('pl') or c.get('im')): items[c['name']] = {'url': it['url'], 'posted': it.get('posted', ''), 'pl': c.get('pl') or [], 'im': c.get('im') or []}
            elif c.get('name') in prev and c.get('name') not in items: items[c['name']] = prev[c['name']]   # 이번에 페이지를 못 읽었으면 지난 것
    keep = set()
    for nm, o in items.items():
        for x in o['pl']:
            x['d'] = re.sub(r'(?:\\r|\\n|\s)+', ' ', x.get('d') or '').strip()
            if x.get('id3') and not grab(x['id3']): x['id3'] = ''
            if x.get('id3') in OUTSIDE: o['im'].insert(0, {'k': '건물 투시도', 'id': x['id3']}); x['id3'] = ''
            x['rm'] = rooms(x.get('d'))
        o['pl'] = [x for x in o['pl'] if grab(x['id'])]; o['im'] = [x for x in o['im'] if grab(x['id'])]
        keep |= {x['id'] for x in o['pl'] + o['im']} | {x['id3'] for x in o['pl'] if x.get('id3')}
    items = {k: v for k, v in items.items() if v['pl'] or v['im']}
    for f in os.listdir(OUT):
        if re.sub(r'(_t)?\.jpg$', '', f) not in keep: os.remove(os.path.join(OUT, f))
    json.dump({'source': 'LH청약플러스 공고 페이지(단지 정보의 평면도·투시도·조감도·배치도) — tools/lh_plans.py', 'items': items}, open(IDX, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('LH 단지', len(items), '· 평면도', sum(len(v['pl']) for v in items.values()), '· 그 밖', sum(len(v['im']) for v in items.values()), '· 그림', len(keep))
    for k, v in items.items(): print(' ', k, [(x['ty'], x['rm']) for x in v['pl']])

if __name__ == '__main__':
    if '--test' in sys.argv:
        for a, b in (('입구에는 현관이 있고 가운데에는 욕실이 있으며 좌측에는 침실 두 개가 나란히 배치되어 있습니다. 주방 앞쪽으로는 거실이 있고', ['two']), ('안으로 들어오면 주방이 이어지고, 그 앞쪽에 거실 겸 침실이 있습니다.', ['one']), ('평면도입니다. 거실, 침실3, 욕실2로 구성', ['two']), ('36B 평면도입니다.', None), ('', None),
                     ('거실과 침실이 있고 주방이 있습니다', ['half']), ('침실1, 침실2, 거실', ['two']), ('거실 겸 침실과 침실 1개', ['half'])): assert rooms(a) == b, (a, rooms(a), b)
        print('test ok'); sys.exit()
    main()
