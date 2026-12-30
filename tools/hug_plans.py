# -*- coding: utf-8 -*-
"""HUG 든든전세 집마다 '호별배치도 및 내부구조도' 그림 받기 → data/hug_plans/<집 번호>.jpg(+ _t.jpg) · data/hug_plans.json
HUG 집 상세에만 있고 '신청종료 이후 확인 불가'라 모집 기간에 받아 둠. 지도에 올리는 집(8평↑·3억 이하)만, 큰 집부터, 이미 받은 것은 안 받음.
방 수는 이 그림을 눈으로 보고 data/hug_rooms.json 에 적음(HUG 목록·상세에 방 수가 글자로 없음) — 2026-12-30 13차.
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
            for s in ('', '_t'):
                p = D('hug_plans', f[0] + s + '.jpg')
                if os.path.exists(p): os.remove(p)
        del it[n]
    P['about'] = "HUG 든든전세 집 번호 → 호별배치도 그림(data/hug_plans/<f>.jpg · 작은 것 _t) — tools/hug_plans.py · 방 수는 hug_rooms.json"
    json.dump(P, open(D('hug_plans.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print('HUG 그림: 받음', ok, '· 남음', len(todo) - ok, '· 모두', len(it))
if __name__ == '__main__': main()
