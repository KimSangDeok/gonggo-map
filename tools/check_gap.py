# -*- coding: utf-8 -*-
"""빠뜨린 것 검사 — 2026-12-23 사용자 "재발 안하게 해라"(3차 행복주택 단지가 지도에 없었고, 해링턴 CAD 도면을 쉬운 평면도로 안 그렸음).
결과: data/gaps.json {items: [{k 종류, what, why}]} + 화면 출력. 남은 것이 있으면 종료 코드 1.
  map  = 접수가 안 끝난 SH 행복주택·국민임대 회차인데 지도 단지표(update_notices.KNOWN)에 없음
  plan = 단지 평면도가 흑백 CAD 도면인데 쉬운 평면도(PLAN_EASY)가 없음(색 있는 평면도는 그대로 읽히므로 뺌). 눈으로 보고 괜찮으면 PLAN_OK 에 넣음
  room = 접수 안 끝난 행복주택 단지인데 방 구조(RM_PLAN)를 평면도로 안 봄(평면도가 있는 곳만)
사용: python tools/check_gap.py   (공고 단지를 넣은 뒤 · 매일 공고 확인 뒤 · update-notices 워크플로)"""
import datetime, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAN_OK = set()   # 흑백이지만 눈으로 봐서 폰에서도 읽히는 평면도(단지|면적)


def load(f):
    return json.load(open(os.path.join(ROOT, f), encoding='utf-8'))


def var(html, name):
    i = html.index('var ' + name + ' = ') + len(name) + 7
    return json.JSONDecoder().raw_decode(html[i:])[0]


def gray(path):   # 색 있는 점의 비율이 0.5% 미만이면 흑백 도면
    from PIL import Image
    im = Image.open(path).convert('RGB').resize((200, 200)).convert('HSV')
    return sum(1 for _, s, v in im.getdata() if s > 40 and v > 60) / 40000 < 0.005


def main():
    html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).date().isoformat()
    known = json.loads(re.search(r'KNOWN = (\{.*?\})', open(os.path.join(ROOT, 'tools/update_notices.py'), encoding='utf-8').read()).group(1).replace("'", '"'))
    out, seen = [], set()
    for e in load('data/alerts.json')['log']:
        k = e.get('key') or ''
        if k in seen or not k.startswith('sh:') or k[3:] in known: continue
        if not e.get('send') or not re.search('행복주택|국민임대', e.get('title') or '') or not re.search('입주자 ?모집', e['title']): continue
        end = (e.get('apply') or '').split('~')[-1][:10]
        if end and end >= today: seen.add(k); out.append({'k': 'map', 'what': e['title'], 'why': k + ' 단지가 지도에 없음 (접수 ~' + end + ')'})
    places, easy, fact = var(html, 'PLACES'), var(html, 'PLAN_EASY'), load('data/fact.json')
    fact = fact.get('fact', fact); th = load('data/thumbs.json'); th = th.get('items', th)
    live = {n for n, s in re.findall(r"'(H\d\d-\d)': \{.*?\n\s*steps: .*?'접수','[\d-]+','([\d-]+)'", html) if s >= today}
    rm = set(re.findall(r"^\s*'([^'|]+\|[\d.]+)': \['", html, re.M))
    for p in places:
        key = p['name'] + '|' + ('%g' % p['m2'] if p.get('m2') else '')
        plan = (fact.get(key) or {}).get('plan')
        if not plan: continue
        t = th.get(plan) or {}; f = os.path.join(ROOT, t.get('d') or t.get('t') or '-')
        if plan not in easy and key not in PLAN_OK:
            if not os.path.exists(f): out.append({'k': 'plan', 'what': key, 'why': '평면도 사본이 아직 없음 → update-thumbs 뒤 다시 검사'})
            elif gray(f): out.append({'k': 'plan', 'what': key, 'why': 'CAD 도면뿐 — 쉬운 평면도 없음 ' + os.path.relpath(f, ROOT)})
        m = re.search(r'(\d)차', p.get('notice') or '')
        if p['kind'] == '행복주택' and m and 'H26-' + m.group(1) in live and key not in rm: out.append({'k': 'room', 'what': key, 'why': '방 구조를 평면도로 안 봄'})
    json.dump({'day': today, 'items': out}, open(os.path.join(ROOT, 'data/gaps.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for o in out: print(o['k'], '|', o['what'], '|', o['why'])
    print('빠진 것', len(out), '건'); return 1 if out else 0


if __name__ == '__main__':
    sys.exit(main())
