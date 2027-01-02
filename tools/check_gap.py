# -*- coding: utf-8 -*-
"""빠뜨린 것 검사 — 2026-12-23 사용자 "재발 안하게 해라"(3차 행복주택 단지가 지도에 없었고, 해링턴 CAD 도면을 쉬운 평면도로 안 그렸음).
결과: data/gaps.json {items: [{k 종류, what, why}]} + 화면 출력. 남은 것이 있으면 종료 코드 1.
  map  = 접수가 안 끝난 SH 모집공고(알림 대상)인데 단지가 지도에 없음 — 행복주택·국민임대는 단지표(update_notices.KNOWN) · 장기전세는 data/jeon.json ·
         매입임대는 mi_round/mi_notice/mi_special.json 에 있어야 함. 그 밖의 처음 보는 종류도 걸림(특화형 매입임대는 집이 몇 채뿐이라 공고문 확인 글로 대신)
  plan = 단지 평면도가 흑백 CAD 도면인데 쉬운 평면도(PLAN_EASY)가 없음(색 있는 평면도는 그대로 읽히므로 뺌). 눈으로 보고 괜찮으면 PLAN_OK 에 넣음
  room = 접수 안 끝난 행복주택 단지인데 방 구조(RM_PLAN)를 평면도로 안 봄(평면도가 있는 곳만)
  2026-12-25 사용자 "앞으로 새로운 유형들 생기면 어쩔래? 또 놓치고 배쨀거야?" →
  miss = 서울주거포털(서울시가 따로 정리한 목록)이 '모집중'이라는 SH 공고가 우리 기록(data/alerts.json — 알림 또는 이유와 함께 뺀 것)에 없음
  note = 알림 대상으로 잡았는데 하루 넘게 공고문 확인(data/claude_notes.json)을 안 씀 → 형님한테 말이 안 간 공고
  ask  = 규칙으로 분류가 안 된 글(처음 보는 종류)을 아직 안 읽음 — 읽고 모집이 아니면 data/claude_notes.json 'read' 목록에 key 를 넣음
  gov  = 제도가 바뀌는 글(정책브리핑 국토부·금융위 보도자료, 국토부 행정규칙·행정예고, LH 공지)을 하루 넘게 안 읽음 — 2026-12-22 발표(LH 빈집 모집·버팀목 4억)를 열흘 늦게 안 뒤로 넣음
  unit = 접수 안 끝난 청년안심 공고인데 공고문 확인 글에 u 칸(이번에 나온 집의 평형·금액)이 없음 → 지도가 건물 전체 표로 셈(2026-12-27 노량진역 더써밋타워)
  diff = 지도에 적은 금액·평형·모집 수가 공고문과 다르거나 공고문 단지표의 청년·8평↑ 줄이 지도에 없음(check_truth.py)
  hand = 손으로 적은 숫자가 원문과 다르거나, 붙박이로 적은 '예상·미발표' 글의 날짜가 지남(check_hand.py)
  src  = 공고를 가져오는 곳(SH·LH·청년안심·HUG·청약홈·서울주거포털)을 하루 넘게 못 읽음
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


def notices(out, now):
    today = now.date().isoformat(); al = load('data/alerts.json'); log = [e for e in al.get('log') or [] if e.get('key')]; keys = {e['key'] for e in log} | set(al.get('seen') or {})
    cn = load('data/claude_notes.json'); notes = cn.get('items') or {}; read = set(cn.get('read') or [])
    try: etc = load('data/etc.json')
    except Exception: etc = {}
    for x in etc.get('portal') or []:
        if x.get('status') == '모집중' and 'sh:' + str(x.get('seq')) not in keys: out.append({'k': 'miss', 'what': x.get('title') or '', 'why': 'sh:' + str(x.get('seq')) + ' 서울주거포털엔 모집중인데 우리 기록에 없음(' + (x.get('date') or '') + ')'})
    at = lambda e: datetime.datetime.strptime((e.get('at') or '2000-01-01 00:00')[:16], '%Y-%m-%d %H:%M')
    for e in log:
        try: age = (now - at(e)).total_seconds() / 3600
        except ValueError: continue
        if not 26 < age < 24 * 30: continue
        end = (e.get('apply') or '').split('~')[-1][:10]
        if e.get('send') and e['key'] not in notes and (not end or end >= today): out.append({'k': 'note', 'what': e.get('title') or '', 'why': e['key'] + ' 알림 대상인데 공고문 확인을 안 씀(접수 ~' + (end or '?') + ')'})
        if e['key'].startswith('ya:') and e['key'] in notes and not notes[e['key']].get('u') and end and end >= today and '확인 필요' not in str(notes[e['key']].get('verdict')): out.append({'k': 'unit', 'what': e.get('title') or '', 'why': e['key'] + ' 이번에 나온 집(u 칸: 평형·보증금·월세)을 안 적음(접수 ~' + end + ')'})
        if e.get('k') == 'gov' and e['key'] not in read: out.append({'k': 'gov', 'what': e.get('title') or '', 'why': e['key'] + ' ' + (e.get('src') or '') + ' ' + (e.get('posted') or '') + ' 제도 글 — 아직 안 읽음(읽고 data/claude_notes.json read 에) ' + (e.get('url') or '')})
        if e.get('k') == 'ask' and e['key'] not in notes and e['key'] not in read: out.append({'k': 'ask', 'what': e.get('title') or '', 'why': e['key'] + ' 처음 보는 종류의 글 — 아직 안 읽음'})
    name = {'sh': 'SH 게시판', 'lh': 'LH 청약플러스', 'ya': '서울시 청년안심 게시판', 'hug': 'HUG 든든전세', 'ah': '청약홈 민간임대', 'portal': '서울주거포털', 'gov': '제도 글 — 정책브리핑', 'law': '제도 글 — 국토부 행정규칙·예고', 'lhn': '제도 글 — LH 공지'}
    for k, n in name.items():
        t = (etc.get('ok') or {}).get(k)
        if etc and (not t or (now - datetime.datetime.strptime(t[:16], '%Y-%m-%d %H:%M')).total_seconds() > 86400): out.append({'k': 'src', 'what': n, 'why': '하루 넘게 못 읽음 — 마지막 ' + (t or '없음')})
    if etc.get('hug_total') and etc.get('hug_read') is not None and etc['hug_read'] < etc['hug_total']: out.append({'k': 'src', 'what': 'HUG 든든전세 집 목록', 'why': f"{etc['hug_total']}채 중 {etc['hug_read']}채만 읽음 — 쪽 넘김 확인"})


def main():
    html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).date().isoformat()
    known = json.loads(re.search(r'KNOWN = (\{.*?\})', open(os.path.join(ROOT, 'tools/update_notices.py'), encoding='utf-8').read()).group(1).replace("'", '"'))
    onmap = {'sh:' + k for k in list(known) + list(load('data/notices.json').get('known') or {})}   # 단지가 지도에 있는 공고(SH 가 다시 올려 번호가 바뀐 것까지 — tools/repost.py)
    for f, get in (('data/jeon.json', lambda j: [x.get('key') for x in j['items']]), ('data/mi_special.json', lambda j: ['sh:' + str(x.get('seq')) for x in j['notices']]),
                   ('data/mi_notice.json', lambda j: ['sh:' + x for x in re.findall(r'seq=(\d+)$', j.get('notice_url') or '')]), ('data/mi_round.json', lambda j: ['sh:' + str(j.get('seq'))]), ('data/ya_round.json', lambda j: ['sh:' + str(j.get('seq'))])):
        try: onmap |= set(get(load(f)))
        except Exception as ex: print('못 읽음', f, ex)
    out, seen = [], set()
    try:   # SH 청년안심(공공임대) 새 회차(tools/ya_round.py): 8평 이상 청년형이 나왔는데 지도에 못 붙인 단지 · 방 구조를 모르는 형
        yr = load('data/ya_round.json')
        if (yr.get('apply') or ['', ''])[1][:10] >= today:
            for r in yr['rows']:
                if r['w'] != '청년' or r['m2'] < 26.44 or r.get('c') and r.get('rm'): continue
                out.append({'k': 'yr', 'what': f"{r['d']} {r['ty']}형 {r['m2']}㎡", 'why': ('방 구조 모름 — 도면을 보고 tools/ya_round.py ROOM 에' if r.get('c') else '서울시 단지 목록에서 못 찾음 — tools/ya_round.py SAME 에 이름을 적거나 좌표를 넣을 것') + f" (SH {yr['label']} 청년안심 공공임대)"})
    except Exception as ex: print('못 읽음 ya_round', ex)
    try:   # 청년안심: 서울시 형 이름의 숫자와 도면의 전용면적이 다른 단지(해링턴 용산 35형 = 전용 29.51㎡) — 평형 필터가 틀리게 됨 → 도면을 보고 data/ya_fix.json types·plans
        FX, OC = load('data/ya_fix.json'), load('data/ya_plans.json')['items']
        for c in load('data/ya.json')['complexes']:
            fx = FX['types'].get(c['name']) or {}; R = [q for g in ('special', 'general') for q in (c.get('rows') or {}).get(g) or []]; bad = []
            ar = [(fx.get(t) or next(iter(map(float, re.findall(r'\d{2,3}\.\d{1,2}', t))), None), int((re.findall(r'\d{2}', t) or ['0'])[0])) for t in {(q.get('ty') or '').strip() for q in R}]
            for x in c.get('photos') or []:
                if x['k'] != 'plan' or not ar: continue
                o = FX['plans'].get(x['u']); y = OC.get(x['u']) or {}
                for m in (o['m2'] if o else y.get('m2') if y.get('how') in ('type', '전용') else []) or []:
                    if not any((e and abs(e - m) < 0.6) or (not e and n - 0.5 <= m < n + 1) for e, n in ar): bad.append(m)
            if bad: out.append({'k': 'ya', 'what': c['name'], 'why': '도면의 전용면적 ' + '·'.join(f'{m}㎡' for m in dict.fromkeys(bad)) + '이 서울시 형 이름(' + '·'.join(sorted({(q.get('ty') or '').strip() for q in R})[:8]) + ')과 안 맞음 — data/ya_fix.json types 에 진짜 전용면적을 적을 것'})
    except Exception as ex: print('못 읽음 ya 형 면적', ex)
    cn = load('data/claude_notes.json').get('items') or {}
    notices(out, (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).replace(tzinfo=None))
    for e in load('data/alerts.json')['log']:
        k = e.get('key') or ''
        if k in seen or not k.startswith('sh:') or k in onmap: continue
        if str((cn.get(k) or {}).get('verdict') or '').startswith('조건 밖'): continue   # 공고문을 읽고 어느 칸이 안 맞는지 적어 둔 것(공고 화면에 그대로 나옴) — 지도에 안 넣어도 빠뜨린 게 아님
        if not e.get('send') or '모집' not in (e.get('title') or '') or '특화형' in e['title']: continue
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
    try:   # 팸플릿은 받았는데 평면도 쪽이 하나도 없음 = 글자가 그림이라 쪽을 못 고른 것(2026-12-27 — 단지 10곳이 '평면도 없음'으로 틀리게 나오고 있었음)
        pam = load('data/pamphlets.json').get('items') or {}
        for n in sorted({p['name'] for p in places}):
            if pam.get(n) and not any(g.get('kind') == 'plan' or any(h.get('kind') == 'plan' for h in g.get('halves') or []) for e in pam[n] for g in e['pages']):
                out.append({'k': 'plan', 'what': n, 'why': 'SH 팸플릿이 있는데 평면도 쪽을 못 찾음 → PDF 쪽을 열어 보고 tools/update_pamphlets.py PAGE_FIX pick 에 적기'})
    except Exception as ex: out.append({'k': 'src', 'what': '전자팸플릿', 'why': f'검사가 멈춤: {ex}'[:200]})
    try:   # 지도에 적은 값 ↔ 공고문 글자(보증금·월세·평형·모집 수·빠진 단지) — 2026-12-27 사용자 "왜 해도해도 계속 틀렸다고만 하는거지"
        sys.path.insert(0, os.path.join(ROOT, 'tools')); import check_truth; check_truth.check(out)
    except Exception as ex: out.append({'k': 'src', 'what': '공고문 대조', 'why': f'검사가 멈춤: {ex}'[:200]})
    try:   # 손으로 적은 숫자 전부 ↔ 원문(확인 글·일정·도면 크기·평·계약 조건 …) + 날짜가 지난 붙박이 글 — 2026-12-30 "도대체 왜계속 틀리는거지"
        import check_hand; out += [{'k': 'hand', 'what': f'[{k}] {a}', 'why': b[:300]} for k, a, b in check_hand.run()[0]]
    except Exception as ex: out.append({'k': 'src', 'what': '손으로 적은 값 대조', 'why': f'검사가 멈춤: {ex}'[:200]})
    try:   # 아이폰(사파리)·PC 에서 글자가 잘리거나 겹치는 곳 — tools/check_layout.js 가 하루 한 번 + index.html 을 올릴 때마다 적음(2026-12-28 "잘리잖아")
        out += load('data/layout.json').get('items') or []
    except FileNotFoundError: pass
    except Exception as ex: out.append({'k': 'src', 'what': '화면 잘림 검사', 'why': f'결과를 못 읽음: {ex}'[:200]})
    json.dump({'day': today, 'items': out}, open(os.path.join(ROOT, 'data/gaps.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for o in out: print(o['k'], '|', o['what'], '|', o['why'])
    print('빠진 것', len(out), '건'); return 1 if out else 0


if __name__ == '__main__':
    sys.exit(main())
