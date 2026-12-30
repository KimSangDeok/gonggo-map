# -*- coding: utf-8 -*-
"""HUG 든든전세만 따로 새로 읽기 — 모집 기간에 집마다 신청자 수가 하루에도 여러 번 바뀌고, 접수 첫날엔 사이트가 503 이라 공고 수집(update-notices)이 못 읽음(2026-12-30 13차).
data/etc.json 의 HUG 칸만 바꿈: items(hug:*) · hug_houses · hug_total · hug_read · hug_at(읽은 시각) · ok.hug
사용: python tools/update_hug.py [--force]   (--force 없이 돌리면 모집 기간이 아닐 때 그냥 끝냄)"""
import json, os, sys, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sources as src
F = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'etc.json')
etc = json.load(open(F, encoding='utf-8')); kst = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
day = kst.strftime('%Y-%m-%d'); now = kst.strftime('%Y-%m-%d %H:%M KST')
if '--merge' in sys.argv:   # 공고 수집(update-notices)이 도는 사이 update-hug 가 더 읽어 올렸으면 그 HUG 칸을 씀(옛 자료로 덮어쓰지 않게)
    o = json.load(open(sys.argv[sys.argv.index('--merge') + 1], encoding='utf-8')); a, b = o.get('hug_houses') or [], etc.get('hug_houses') or []
    if len(a) > len(b) or (len(a) == len(b) and str(o.get('hug_at') or '') > str(etc.get('hug_at') or '')):
        etc.update({k: o[k] for k in ('hug_houses', 'hug_total', 'hug_read', 'hug_at') if k in o}); h = [x for x in o.get('items') or [] if str(x.get('key', '')).startswith('hug:')]
        if h: etc['items'] = h + [x for x in etc.get('items') or [] if not str(x.get('key', '')).startswith('hug:')]
        json.dump(etc, open(F, 'w', encoding='utf-8'), ensure_ascii=False, indent=1); print('HUG 칸은 더 최근 것으로', len(a))
    sys.exit(0)
def on(x):
    a = str(x.get('apply') or '').split('~'); return len(a) == 2 and a[0] <= day <= (datetime.date.fromisoformat(a[1]) + datetime.timedelta(days=1)).isoformat()   # 마지막 날 다음 날까지(최종 신청자 수)
if '--force' not in sys.argv and not any(on(x) for x in etc.get('items') or [] if str(x.get('key', '')).startswith('hug:')):
    print('HUG 모집 기간 아님 — 끝'); sys.exit(0)
try: items, houses = src.hug_notices(etc.get('items'), limit=int(os.environ.get('HUG_LIMIT') or 1200), had=etc.get('hug_houses'), had_total=etc.get('hug_total') or 0)
except Exception as e: print('HUG 못 읽음 — 지난 자료 그대로', repr(e)[:160]); sys.exit(0)
if not houses and etc.get('hug_houses') and any(on(x) for x in items): print('모집 기간인데 0건 — 지난 자료 그대로'); sys.exit(0)
etc['hug_houses'] = src.hug_keep(houses, etc.get('hug_houses') or [], src.HUG_TOTAL)
etc['items'] = items + [x for x in etc.get('items') or [] if not str(x.get('key', '')).startswith('hug:')]
etc['hug_total'] = src.HUG_TOTAL[0]; etc['hug_read'] = max(src.HUG_TOTAL[1] or 0, len(etc['hug_houses'])); etc['hug_at'] = now; etc.setdefault('ok', {})['hug'] = now
json.dump(etc, open(F, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('HUG 집', len(etc['hug_houses']), '전체', etc['hug_total'], '읽음', etc['hug_read'])
