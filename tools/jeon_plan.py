# -*- coding: utf-8 -*-
"""SH 장기전세 단지(data/jeon.json)의 형별 방 수·세대수·평면도 그림을 SH 주택정보(houseinfo)에서 받음 — 2026-12-25 52차 때 평면도 없는 단지가 6곳이라 만듦.
- 단지 코드: jeon.json 의 hi(SH 주택정보 코드) → 없으면 이름으로 검색해 같은 구에서 하나뿐일 때만 씀
- 결과: data/jeon_info.json {코드: {nm, gu, types: [{sp 형, cl 세부형, ar 전용, hh 세대, rooms 방 수, imgs: [원본 주소], files: [data/jeon/…jpg]}]}}
- 그림은 jeon.json 에서 평면도(plan)가 아직 빈 형(면적 ±0.6㎡)만 저장(가로 1400px까지 + 썸네일 360px). 새 회차로 jeon.json 이 바뀌면 워크플로(update-jeon)가 저절로 돎
방 구조(1.5룸·투룸)는 방 수만으로 정하지 않음 — 평면도를 눈으로 보고 jeon.json 의 rk·room·plan 에 적음(SH 방 수는 거실을 방으로 센 곳이 있음)"""
import datetime, io, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sources as src
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = os.path.join(ROOT, 'data'); OUT = os.path.join(D, 'jeon')


def find(x):
    if x.get('hi'): return str(x['hi'])
    nm = re.sub(r'\([^)]*\)', '', x['name']); got = {}
    for k in (nm, nm.split(' ')[0]):
        for r in src.hi_search(k):
            if str(r.get('addr') or '').startswith(x.get('gu') or '-') and str(r.get('hsSe')) == '10': got[r['cd']] = r['nm']
        time.sleep(0.4)
        if len(got) == 1: return list(got)[0]
    src.log('SH 주택정보에서 못 찾음(또는 여럿)', x['name'], got); return ''


def save(path, name):
    r = src.S.get(src.HI + path, timeout=60, headers={'Referer': src.HI + '/main/mainPage.do'}); r.raise_for_status()
    im = Image.open(io.BytesIO(r.content)).convert('RGB'); w = im.width
    if w > 1400: im = im.resize((1400, round(im.height * 1400 / w)), Image.LANCZOS)
    os.makedirs(OUT, exist_ok=True); im.save(os.path.join(OUT, name + '.jpg'), quality=86, optimize=True)
    im.resize((360, round(im.height * 360 / im.width)), Image.LANCZOS).save(os.path.join(OUT, name + '_t.jpg'), quality=80, optimize=True)
    return f'data/jeon/{name}.jpg', w


def main():
    J = json.load(open(os.path.join(D, 'jeon.json'), encoding='utf-8')); f = os.path.join(D, 'jeon_info.json')
    src.hi_init(); out = {}
    for x in J['items']:
        try: cd = find(x)
        except Exception as e: src.log('검색 fail', x['name'], repr(e)); continue
        if not cd: continue
        want = [u['m2'] for u in x['units'] if not u.get('plan')]; o = out[cd] = {'nm': x['name'], 'gu': x.get('gu'), 'types': []}
        for sp in [t['splyTy'] for t in (src.hi_post('/map/selectSplyTyInfo.do', {'biznsCd': cd}).get('result') or [])]:
            tl = src.hi_post('/map/selectHouseHsTyTagInfo.do', {'biznsCd': cd, 'splyTy': sp}).get('result') or []; time.sleep(0.3)
            for t in tl or [{}]:
                if t: d = src.hi_post('/map/selectHouseHsTyDetailInfo.do', {'biznsCd': cd, 'hsCl': t['hsCl'], 'splyTy': sp}); r = d.get('result') or {}; il = d.get('imgList') or []
                else: r = {}; il = src.hi_post('/map/selectSplyTyImgInfo.do', {'biznsCd': cd, 'splyTy': sp}).get('result') or []
                time.sleep(0.3)
                ar = float(r.get('privuseAr') or 0); y = {'sp': sp, 'cl': r.get('hsClNm') or '', 'ar': ar, 'hh': r.get('hshdCnt'), 'rooms': r.get('roomNo'), 'imgs': [i['imgPath'] + i['imgNewFileNm'] for i in il], 'files': []}
                o['types'].append(y)
                near = any(abs(ar - w) <= 0.6 for w in want) if ar else any(int(w) == int(re.sub(r'\D', '', sp) or 0) for w in want)
                if near:
                    for i, p in enumerate(y['imgs'][:3]):
                        try: g, w0 = save(p, re.sub(r'[^0-9A-Za-z]+', '', f'{cd}_{sp}').replace(cd, cd + '_', 1) + (re.sub(r'[^0-9A-Za-z]+', '', str(t.get('hsCl') or ''))) + (f'_{i}' if i else '')); y['files'].append(g); y['w'] = w0
                        except Exception as e: src.log('그림 fail', x['name'], sp, repr(e)[:120])
        src.log(x['name'], cd, [(t['sp'], t['cl'], t['ar'], t['hh'], t['rooms'], len(t['imgs']), t['files']) for t in o['types']])
    json.dump({'updated': (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).strftime('%Y-%m-%d %H:%M KST'), 'source': src.HI + '/main/mainPage.do', 'items': out}, open(f, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    src.log('단지', len(out), '/', len(J['items']))


if __name__ == '__main__':
    main()
