# -*- coding: utf-8 -*-
"""새 공고 알림 — update_notices.py 직후 실행.
data/notices.json(SH 게시판)·lh.json(LH 청약플러스 서울)·ya.json(서울시 청년안심 게시판)에서 처음 보는 모집공고만 골라
① 웹 푸시(사이트에서 구독한 기기 data/push/*.json, 서명 키는 저장소 비밀값 PUSH_SEED 에서 유도) ② ntfy(NTFY_TOPIC — 비밀값, 있으면)
③ data/alerts.json 기록(Claude 앱 예약 작업이 읽음). 비밀값이 없으면 기록만 함.

보내는 것 — 집을 빌려주는 서울 모집공고 전부(2026-12-25 사용자 "21일에 나온걸 왜 안말하냐고": 52차 장기전세·장기안심·일반 매입임대를 유형째 빼고 말도 안 해서 놓침 → 유형으로 고르지 않음)
빼는 것 — 아래뿐이고, 전부 이유(why·k)를 붙여 기록 → 공고 탭 맨 아래 '알리지 않은 공고'에 보이고, 매일 요약도 새로 뺀 것을 이유와 함께 말해야 함
- target: 신청 대상이 아님(신혼·고령자·수급자·대학생·창업자… sources.drop_reason — 공고문 신청자격으로 확인한 유형만, 모르면 빼지 않음)
- small : 청년안심 민간인데 청년 자격 형이 전부 전용 8평(26.45㎡) 미만(지도와 같은 규칙 — 사용자가 정한 8평 기준)
- ask   : 규칙으로 분류가 안 되는 글(처음 보는 종류) — 버리지 않고 올림, Claude 가 읽고 모집이면 알림
- gov   : 모집공고가 아니라 제도가 바뀌는 글(정책브리핑·국토부·LH 공지, data/etc.json watch) — 화면엔 안 나오고 Claude 가 매일 읽음(2027-01-01)
- late  : 접수가 끝난 뒤에 찾은 공고 · fix: 이미 알린 공고의 정정본 · dup: 같은 사회주택을 다시 올린 글(처음 것은 알림) · sh: 청년안심 공공은 SH 게시판 공고로 알림
첫 실행(alerts.json 없음)은 지금 있는 공고를 '본 것'으로만 기록하고 보내지 않음.
사용: python tools/notify_new.py [--dry-run] [--test]"""
import json, os, re, sys, glob, base64, datetime, urllib.request, urllib.error
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sources import drop_reason

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def D(f): return os.path.join(ROOT, 'data', f)
STATE = D('alerts.json')
KST = datetime.timezone(datetime.timedelta(hours=9))
NOW = datetime.datetime.now(KST)
SITE = 'https://kimsangdeok.github.io/gonggo-map/'
DRY = '--dry-run' in sys.argv
TOPIC = os.environ.get('NTFY_TOPIC', '').strip()

def load(f, default):
    try: return json.load(open(f, encoding='utf-8'))
    except Exception: return default

# ---------- 청년안심 판정: build_site.py 의 JS 와 같은 규칙(기준 = 8평 이상) ----------
def m2ofPy(v): return round(v * 3.3058 * 100) / 100           # 8평 26.45 · 9평 29.75 · 10평 33.06㎡
FLOOR = m2ofPy(8)
BOUNDS = [m2ofPy(k) for k in (8, 9, 10)]
def in_sel(v): return v >= FLOOR
def bnd_in(a, b): return any(a < m < b for m in BOUNDS)
def fit_range(a, b):                                           # 1 전부 기준 이상 · 0 전부 미만 · 2 경계가 그 ㎡대 안을 지남
    s1, s2 = in_sel(a), in_sel(b - 0.001)
    if not bnd_in(a, b): return 1 if s1 else 0
    return 1 if (s1 and s2) else (0 if (not s1 and not s2) else 2)
def ty_exact(ty):
    m = re.search(r'(\d{2,3}\.\d{1,2})', str(ty or '')); return float(m.group(1)) if m else None
def ty_num(ty):
    m = re.search(r'(\d{2})', str(ty or '')); return int(m.group(1)) if m else None
def fit_area(ty):
    e = ty_exact(ty)
    if e: return 1 if in_sel(e) else 0
    n = ty_num(ty)
    if not n: return None
    return fit_range(n, n + 1)
DUP = re.compile(r'복층|2층형|이층형|메자닌|듀플렉스|다락', re.I)
SHARE = re.compile(r'셰어|쉐어|공유')
def ya_split(c):
    ok, anyrow = [], False
    for g in ('special', 'general'):
        for r in ((c.get('rows') or {}).get(g) or []):
            anyrow = True
            if '청년' not in (r.get('who') or ''): continue
            t = (r.get('room') or '') + ' ' + (r.get('ty') or '')
            if DUP.search(t) or SHARE.search(t): continue
            f = fit_area(r.get('ty'))
            if f in (1, 2): ok.append((r, f))
    return ok, anyrow
def ya_range(n):
    """청년안심 게시글 본문 '청약신청 : ‘26. 12. 28. (월) 09:00 ~ 12. 29. (화) 18:00' → '2026-12-28~2026-12-29'. 목록엔 첫날만 있어
    알림·검사가 하루짜리로 보던 것(이틀째부터 '접수 끝'으로 침) — 2026-12-27"""
    a = n.get('apply') or ''; m = re.search(r'청약 ?신청 ?[:：]([^■]{0,90})', re.sub(r'\s+', ' ', n.get('text') or ''))
    if not a or not m: return a
    out = []
    for y, mo, d in re.findall(r"(?:(\d{2})\. ?)?(\d{1,2})\. ?(\d{1,2})\.", m.group(1))[:2]:
        yr = 2000 + int(y) if y else (int(out[-1][:4]) + (int(mo) < int(out[-1][5:7])) if out else int(a[:4])); out.append(f'{yr:04d}-{int(mo):02d}-{int(d):02d}')
    return f'{a}~{out[1]}' if len(out) > 1 and out[1] > a else a

def apply_ya_fix(ya, fix=None):
    """data/ya_fix.json 의 types(형 이름 숫자 ≠ 전용면적인 단지 — 서울시 단지정보 평면도에서 사람이 읽은 전용면적)를 형 이름 뒤에 붙임.
    '30' → '30 25.35' 처럼 붙이면 ty_exact 가 전용면적으로 판정(지도 JS yaApplyFix 와 같은 규칙). 원본 파일은 안 바꿈(메모리에서만)"""
    if fix is None: fix = load(D('ya_fix.json'), {})
    types = (fix or {}).get('types') or {}
    for c in (ya or {}).get('complexes') or []:
        t = types.get(c.get('name'))
        if not t: continue
        for g in ('special', 'general'):
            for r in ((c.get('rows') or {}).get(g) or []):
                k = str(r.get('ty') or '').strip()
                if k in t and not ty_exact(k): r['ty'] = f"{k} {float(t[k]):.2f}"
    return ya
def ya_key(name): return re.sub(r'청년안심주택|청년주택', '', re.sub(r'\s+', '', name or ''))
def ya_fit(n, comps):
    """('8평 이상' | '경계' | '원룸뿐' | '판정 불가', 설명)"""
    t = re.sub(r'\s+', '', n.get('title') or '')
    cs = []
    for c in comps:
        key = ya_key(c.get('name')); k6 = key[:6]
        if k6 and (k6 in t or (len(key) >= 4 and key in t)): cs.append(c)
    okc, nac = [], 0
    for c in cs:
        ok, anyrow = ya_split(c)
        if ok: okc.append((c, ok))
        elif anyrow: nac += 1
    if okc:
        def area(r): return ty_exact(r.get('ty')) or ty_num(r.get('ty'))
        def py(v): return f'{float(v) / 3.3058:.1f}'                    # ㎡ → 평(1평 = 3.3058㎡)
        def span(xs, f): return (f(xs[0]) + ('~' + f(xs[-1]) if len(xs) > 1 else '')) if xs else ''
        full = sorted({area(r) for _, ok in okc for r, f in ok if f == 1} - {None})    # 전부 8평 이상인 형
        bord = sorted({area(r) for _, ok in okc for r, f in ok if f == 2} - {None})    # ㎡대 안을 8평 경계가 지나는 형
        border = all(f == 2 for _, ok in okc for _, f in ok)
        names = '·'.join(c.get('name', '') for c, _ in okc)
        parts = []
        if full: parts.append(f'청년형 전용 {span(full, str)}㎡({span(full, py)}평)')
        if bord: parts.append(f'경계 {span(bord, str)}㎡대(약 {span(bord, py)}평 — 8평 = 26.45㎡ 경계가 이 ㎡대 안을 지나 공고문 평면도로 확인)')
        if not parts: parts.append('청년형 면적 표기 없음 → 공고문 확인')
        return ('경계' if border else '8평 이상'), names + ' · ' + ' · '.join(parts)
    if cs and nac == len(cs): return '원룸뿐', '청년 자격 형이 전부 8평 미만'
    if cs: return '판정 불가', '서울시 단지정보에 형별 표가 없음 → 공고문 확인'
    return '판정 불가', '제목으로 단지 매칭 안 됨 → 공고문 확인'

# ---------- 판단 한 줄 — 공고 화면 카드의 '판단'과 같은 근거를 알림마다 바로(토큰 없이) ----------
# 내 순위 = 본인 소득·자산만 봄(부모를 보는 순위는 뺌) → 청년안심 공공·청년 매입임대는 3순위. 지난 결과 = SH 최종 경쟁률 PDF를 순위 순으로 나눠 봄
def _split(rows):   # 1순위 신청자 ≥ 호수면 그 형은 1순위에서 끝, 모자라면 2순위 → 3순위로 내려감
    n = f1 = f2 = f3 = 0
    for r in rows:
        x = r.get('rate') or {}; k = r.get('n') or 0; a = x.get('r1') or 0; b = x.get('r2') or 0; n += k
        if x.get('r1_fills') or a >= k: f1 += k
        elif a + b >= k: f1 += a; f2 += k - a
        else: f1 += a; f2 += b; f3 += k - a - b
    return n, f1, f2, f3
def past_yapub():   # SH 청년안심 공공: 공고문 단지표 + 최종 경쟁률이 있는 가장 최근 회차(data/ya_notice.json)
    for rd in reversed((load(D('ya_notice.json'), {}) or {}).get('rounds') or []):
        rt = [r for r in (rd.get('ok') or []) if r.get('rate') and in_sel(float(r.get('m2') or 0))]
        if rt: return (rd.get('label') or '',) + _split(rt)
    return None
def past_mi():      # SH 청년 매입임대 2026 1차: 주택형 안 호실이 전부 8평 이상인 형만(지도와 같은 규칙, data/mi_notice.json)
    j = load(D('mi_notice.json'), {}) or {}
    rt = [g for g in (j.get('groups') or []) if g.get('rate') and all(in_sel(float(m)) for m in (g.get('m2s') or [g.get('m2_min') or 0])) and not DUP.search(g.get('struct') or '') and '여성' not in (g.get('sex') or '')]   # 2026-12-15 '여성전용은 아예 빼'
    return ('2026 1차',) + _split(rt) if rt else None
def past_txt(p, what):
    lab, n, f1, f2, f3 = p
    if not f2 and not f3: return f'지난번({lab}) 8평↑ {what}{n}호 전부 1순위 마감 → 3순위 0호'
    return f'지난번({lab}) 8평↑ {what}{n}호: 1순위 {f1} · 2순위 {f2} · 3순위 {f3}호'
def judge3(p, what, one):   # 3순위로 넣는 공고
    if not p: return f'내 순위 3순위(1순위 = {one}) · 지난 결과 자료 없음'
    return ('기대 낮음 — ' if not p[4] else '') + past_txt(p, what) + f' · 내 순위 3순위(1순위 = {one})'
PRI_UNTIL = '2027-01-31'   # 행복주택 우선공급 1순위 지역: 집 강서 + 직장(소득근거지) 동대문은 이날 공고분까지
def judge_sh(cat, title, posted):
    if cat == '청년안심': return judge3(past_yapub(), '청년형 ', '수급자·한부모·차상위')
    if cat == '매입임대':
        if '특화형' in title: return '순위 없음 — 운영기관이 자체 심사로 뽑음 · 은행 전세대출 되는지는 공고문 확인'
        if '청년' in title: return judge3(past_mi(), '', '수급자·차상위·한부모')
        if '일반' in title: return '1순위(수급자 등)에서 다 차면 2순위(소득 50% 이하)는 안 받음(2026.11 LH 서울 공고) — 순위는 공고문 확인'
        return '대상 계층·순위는 공고문 확인'
    if cat == '행복주택':
        pri = '강서·동대문' if (posted or '9999') <= PRI_UNTIL else '강서'
        return f'우선 1순위 = {pri} 단지(공고일 기준) · 그 외 서울 단지 = 일반공급 추첨(배점 없음) — 어느 단지인지는 공고문 단지표'
    if cat == '장기전세': return '월세 없음 · 건설형 60㎡↓은 소득 70%↓ + 청약 24회↑ 1순위, 매입형 50㎡↓은 단지 구 거주 1순위 · 보증금 3억 이하 단지만 청년 버팀목 가능'
    if cat == '국민임대': return '39·49형 = 해당구·연접구 거주 1순위(소득 50%, 1인 70% 안에서) · 59형 = 청약 24회↑ 1순위지만 배점에 밀림'
    if cat == '장기안심주택': return '집은 직접 구하고 SH가 보증금 일부를 무이자로 대 줌(2026 2차: 40%·최대 7,000만, 보증금 1.5억 이하 집은 50%·최대 6,000만 · 전용 85㎡·보증금 4.9억 이하 · 최장 10년) · 청년 특별공급 있음 · 2026 1차 특별공급은 적격자 전원 당첨'
    if cat == '사회주택': return '민간이 운영, 서류·면접으로 뽑음 — 소득 기준·면적·월세·주차는 공고문 확인'
    if cat == '든든전세': return '월세 없는 전세 — 자격·순위는 공고문 확인'
    return '이 유형은 지도 자료 없음 — 대상·순위는 공고문 확인'
def judge_lh(it):
    rows = [r for c in (it.get('complexes') or []) for r in (c.get('rows') or [])]
    def m2(r):
        try: return float(re.sub(r'[^\d.]', '', str(r.get('m2') or '')) or 0)
        except ValueError: return 0
    ok = sorted({m2(r) for r in rows if m2(r) >= FLOOR})
    size = (f'8평↑ 형 {len(ok)}개(전용 {ok[0]:g}' + (f'~{ok[-1]:g}' if len(ok) > 1 else '') + f'㎡ = {ok[0] / 3.3058:.1f}' + (f'~{ok[-1] / 3.3058:.1f}' if len(ok) > 1 else '') + '평)') if ok else ('8평↑ 형 없음 → 내 조건 밖' if rows else '형별 표 없음')
    if '일반' in (it.get('title') or '') and '매입' in (it.get('type') or ''): return size + ' · 1순위(수급자 등)에서 다 차면 2순위(소득 50% 이하)는 안 받음(2026.11 공고)'
    return size + ' · 순위는 LH 공고문 확인(LH 페이지에 순위 자료 없음)'
def judge_hug(it, houses):   # HUG 든든전세(12차 공고문 1~5쪽): 무주택만 봄 · 무작위 추첨 · 1세대 1채 · 월세 없음 · 최장 8년
    base = '월세 없는 전세(시세 90% 이하, 최장 8년) · 무주택이면 됨 — 소득·자산 안 봄 · 무작위 추첨 · 1세대 1채만 신청 · 서류 대상자가 서류를 안 내면 다음 회차 신청 못 함'
    if it['key'].startswith('hug:h'):
        hs = [h for h in houses if re.sub(r'\D', '', h.get('date') or '') == it['key'][5:]]; ok = [h for h in hs if (h.get('m2') or 0) >= FLOOR]
        gu = {}
        for h in ok: gu[h['gu']] = gu.get(h['gu'], 0) + 1
        return f"서울 {len(hs)}호 중 8평↑ {len(ok)}호(" + ' · '.join(f'{g} {n}' for g, n in sorted(gu.items(), key=lambda x: -x[1])[:8]) + ') · ' + base
    return (it.get('units') or '') + ' · 집 주소·크기·보증금은 접수 시작일에 공개 · ' + base
YA_PRIV = '민간 특별공급 자격 됨(소득 120%·자산 2억 5,100만·차 4,542만 이하 — 본인 세대 기준) · 지난 경쟁률 자료 없음'

# ---------- 대상 고르기 ----------
TODAY = NOW.strftime('%Y-%m-%d')
def step(it, name):
    for s in it.get('steps') or []:
        if s and s[0] == name: return s[1] + ('~' + s[2] if len(s) > 2 and s[2] else '')
    return ''
def norm_title(t):   # 정정본·다시 올린 글 알아보기: 머리말·공고 날짜·빈칸을 뺀 제목(회차 숫자는 남김)
    t = re.sub(r'\(\s*(?:20)?\d{2}\s*\.[^)]*\)', '', t or ''); t = re.sub(r'정정|수정|재공고|재게시|공고문|공고|모집', '', t)
    return re.sub(r'[^0-9A-Za-z가-힣]', '', t)
def md(d): return (d or '')[5:].replace('-', '.')
def late(end): return ('late', f'접수가 끝난 뒤에 찾음(~{md(end)})') if end and end < TODAY else ('', '')

def collect():
    out = []
    for it in (load(D('notices.json'), {}).get('items') or []):
        if not it.get('seq') or it.get('kind') not in ('공고', '모름'): continue
        title = it.get('title') or ''
        if not title: continue
        if it['kind'] == '모름':   # 처음 보는 종류의 글 — 버리지 않고 올려 Claude 가 읽고 판단
            out.append({'key': 'sh:' + str(it['seq']), 'src': 'SH 분류 안 됨', 'title': title, 'url': it.get('url'), 'cat': '기타', 'posted': it.get('date') or '', 'apply': '', 'fit': '', 'k': 'ask', 'why': '처음 보는 종류의 글 — 읽고 판단해야 함', 'send': False, 'prio': 3, 'judge': ''}); continue
        ap = step(it, '접수'); posted = it.get('date') or step(it, '공고'); cat = it.get('cat') or '기타'
        why = it.get('drop') or drop_reason(title); k = 'target' if why else ''
        if not why: k, why = late(ap.split('~')[-1][:10])
        out.append({'key': 'sh:' + str(it['seq']), 'src': 'SH ' + cat, 'title': title, 'url': it.get('url'), 'cat': cat,
                    'posted': posted, 'apply': ap, 'fit': '', 'k': k, 'why': why, 'send': not why, 'prio': 4, 'judge': '' if why else judge_sh(cat, title, posted)})
    lh = load(D('lh.json'), {})
    for it in (lh.get('items') or []) + (lh.get('dropped') or []):
        title = it.get('title') or ''
        if not it.get('panId'): continue
        why = it.get('drop') or ''; k = 'target' if why else ''
        if not why: k, why = late(it.get('deadline') or '')
        out.append({'key': 'lh:' + str(it['panId']), 'src': 'LH 서울 ' + (it.get('type') or ''), 'title': title, 'url': it.get('url') or 'https://apply.lh.or.kr/lhapply/apply/wt/wrtanc/selectWrtancList.do?mi=1026', 'cat': it.get('type') or '',
                    'posted': it.get('posted') or '', 'apply': ('~' + it['deadline']) if it.get('deadline') else '', 'fit': '', 'k': k, 'why': why, 'send': not why, 'prio': 4, 'judge': '' if why else judge_lh(it)})
    etc = load(D('etc.json'), {})   # HUG 든든전세 · 청약홈 서울 민간임대(2026-12-25)
    for it in etc.get('items') or []:
        title = it.get('title') or ''
        if not it.get('key') or not title: continue
        why = drop_reason(title); k = 'target' if why else ''
        if not why: k, why = late((it.get('apply') or '').split('~')[-1][:10])
        if not why and it.get('kind') == '예고' and any(o.get('kind') == '공고' and (o.get('apply') or 'x')[:10] == (it.get('apply') or '')[:10] for o in etc['items'] if o['key'].startswith('hug:h')): continue   # 모집이 시작돼 집 목록이 뜨면 사전안내 글은 새로 알리지 않음(같은 회차)
        out.append({'key': it['key'], 'src': it.get('src') or '', 'title': title, 'url': it.get('url'), 'cat': it.get('cat') or '', 'posted': it.get('posted') or '', 'apply': it.get('apply') or '', 'fit': '',
                    'k': k, 'why': why, 'send': not why, 'prio': 4, 'judge': '' if why else (judge_hug(it, etc.get('hug_houses') or []) if it['key'].startswith('hug:') else '서울 민간임대(청약홈) — 자격·금액은 사업자 공고문 확인')})
    for w in etc.get('watch') or []:   # 제도가 바뀌는 글 — 알림도 화면도 아니고 Claude 가 매일 읽을 목록(안 읽으면 check_gap.py 'gov')
        if w.get('key') and w.get('title'): out.append({'key': w['key'], 'src': w.get('src') or '', 'title': w['title'], 'url': w.get('url'), 'cat': '제도', 'posted': w.get('posted') or '', 'apply': '', 'fit': '', 'k': 'gov', 'why': '제도 글 — 읽고 바뀌는 것이 있으면 요약에', 'send': False, 'prio': 3, 'judge': ''})
    ya = apply_ya_fix(load(D('ya.json'), {}))   # 형 이름 ≠ 전용면적인 단지는 평면도의 전용면적으로
    comps = ya.get('complexes') or []
    for n in ya.get('notices') or []:
        if not n.get('id'): continue
        if n.get('kind') == '공공임대':
            fit, why, send, k = '', 'SH 게시판 공고로 따로 알림', False, 'sh'
        else:
            fit, why = ya_fit(n, comps); send = fit != '원룸뿐'; k = '' if send else 'small'
        out.append({'key': 'ya:' + str(n['id']), 'src': '청년안심 ' + (n.get('kind') or ''), 'title': n.get('title') or '', 'url': n.get('url'),
                    'posted': n.get('posted') or '', 'apply': ya_range(n), 'fit': fit, 'k': k, 'why': why, 'send': send, 'prio': 3, 'judge': YA_PRIV if n.get('kind') != '공공임대' else ''})
    return out

def mark_repeat(new, log_):
    """이미 알린 공고의 정정본(fix)·같은 사회주택을 다시 올린 글(dup)은 다시 알리지 않되 이유를 남김. 처음 공고를 알린 적이 없으면 그대로 알림"""
    past = [e for e in log_ if e.get('key') and e.get('send') and e.get('title')]
    for it in sorted(new, key=lambda x: x.get('posted') or ''):
        if not it['send']: continue
        fix = bool(re.search(r'정정|\(수정\)|\[수정\]', it['title'])); soc = it.get('cat') == '사회주택'
        if fix or soc:
            days, nt, sp = (120 if fix else 60), norm_title(it['title']), it['key'].split(':')[0]
            cut = (NOW - datetime.timedelta(days=days)).strftime('%Y-%m-%d')
            old = next((e for e in past if e['key'] != it['key'] and e['key'].split(':')[0] == sp and (e.get('at') or '') >= cut and norm_title(e['title']) == nt), None)
            if old: it['send'] = False; it['k'] = 'fix' if fix else 'dup'; it['judge'] = ''; it['why'] = (f"정정 공고 — 처음 공고는 {md((old.get('at') or '')[:10])}에 알림(바뀐 곳은 공고문 확인)" if fix else f"같은 집을 다시 올린 글 — {md((old.get('at') or '')[:10])}에 알림")
        if it['send']: past.append(dict(it, at=TODAY))

def ntfy(title, msg, url, prio=3, tags=('house',)):
    body = {'topic': TOPIC, 'title': title[:120], 'message': msg[:1000], 'priority': prio, 'tags': list(tags),   # ntfy 메시지 한도 4,096바이트(한글 3바이트) 안으로
            'actions': [{'action': 'view', 'label': '공고 열기', 'url': url}, {'action': 'view', 'label': '내 지도', 'url': SITE}]}
    if url: body['click'] = url
    req = urllib.request.Request('https://ntfy.sh/', data=json.dumps(body, ensure_ascii=False).encode('utf-8'), headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=25) as r: r.read()

# ---------- 웹 푸시(직접 발송): 사이트 '이 기기로 알림 받기'로 만든 구독(data/push/*.json)에 VAPID 서명으로 보냄 ----------
# 브라우저 회사 푸시 서버(구글 FCM·애플·모질라)로 바로 감. 본문은 RFC 8291 로 암호화돼 그 서버도 못 읽음
# 서명 키: 저장소 비밀값 PUSH_SEED(사용자가 정한 긴 무작위 문자열)에서 매번 같은 키를 유도 — 개인키를 사람이 옮길 일이 없음.
# PBKDF2(60만 회)라 공개키로부터 씨앗을 거꾸로 맞히기도 느림. 공개키는 data/push/vapid_public.txt 에 써서 사이트 구독 버튼이 읽음
PUSH_SEED = os.environ.get('PUSH_SEED', '').strip()
PUB_FILE = D(os.path.join('push', 'vapid_public.txt'))
def _b64u(b): return base64.urlsafe_b64encode(b).rstrip(b'=').decode()
def vapid_from_seed(seed):
    import hashlib
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives import serialization
    n = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551   # P-256 차수
    okm = hashlib.pbkdf2_hmac('sha256', seed.encode('utf-8'), b'gonggo-map/vapid/v1', 600000, dklen=48)
    d = int.from_bytes(okm, 'big') % (n - 1) + 1
    pub = ec.derive_private_key(d, ec.SECP256R1()).public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return _b64u(d.to_bytes(32, 'big')), _b64u(pub)
VAPID_PRIVATE, VAPID_PUBLIC = vapid_from_seed(PUSH_SEED) if PUSH_SEED else ('', '')
def write_public():
    if not VAPID_PUBLIC: return False
    cur = open(PUB_FILE, encoding='utf-8').read().strip() if os.path.exists(PUB_FILE) else ''
    if cur == VAPID_PUBLIC: return False
    os.makedirs(os.path.dirname(PUB_FILE), exist_ok=True); open(PUB_FILE, 'w', encoding='utf-8').write(VAPID_PUBLIC + '\n'); return True
DEAD = []
def push_subs():
    out = []
    for f in sorted(glob.glob(D(os.path.join('push', '*.json')))):
        sub = load(f, None)
        if sub and sub.get('endpoint') and (sub.get('keys') or {}).get('p256dh') and (sub.get('keys') or {}).get('auth'): out.append((f, sub))
    return out
PUSH_RES = []   # 기기(구독 파일)별 푸시 서버 응답 — 201=접수. alerts.json 기록(push_res)·Actions 로그로 확인(2026-11-19 '로그 전부 추가')
def webpush_all(title, msg, url, urgent=False, key=''):
    if not VAPID_PRIVATE: return 0
    from pywebpush import webpush, WebPushException
    n = 0
    for f, sub in push_subs():
        if f in DEAD: continue
        try:
            r = webpush(subscription_info={'endpoint': sub['endpoint'], 'keys': sub['keys']},
                    data=json.dumps({'title': title[:120], 'body': msg[:1000], 'url': url or SITE, 'key': key}, ensure_ascii=False),   # key: 알림 누르면 사이트 목록에서 확인 처리
                    vapid_private_key=VAPID_PRIVATE, vapid_claims={'sub': 'https://kimsangdeok.github.io'}, ttl=3 * 86400, headers={'Urgency': 'high' if urgent else 'normal'})
            n += 1; PUSH_RES.append(os.path.basename(f) + ':' + str(getattr(r, 'status_code', '?')))
        except WebPushException as e:
            code = getattr(getattr(e, 'response', None), 'status_code', None)
            PUSH_RES.append(os.path.basename(f) + ':' + str(code))
            if code in (404, 410): DEAD.append(f)          # 구독 만료(앱 지움·브라우저 데이터 삭제 등) → 파일 지우고 기록
            else: raise
    return n

def notify(title, msg, url, prio=3, key=''):
    """두 경로로 보냄. 돌려주는 값: 보낸 경로 목록"""
    done, errs = [], []
    if TOPIC:
        try: ntfy(title, msg, url, prio); done.append('ntfy')
        except Exception as e: errs.append('ntfy ' + repr(e)[:120])
    if VAPID_PRIVATE:
        try:
            k = webpush_all(title, msg, url, prio >= 4, key)
            if k: done.append('webpush×' + str(k))
        except Exception as e: errs.append('webpush ' + repr(e)[:120])
    return done, errs

# ---------- 알림 직후 Claude 요약 바로 시작: Claude 예약 작업 '공공임대 새 공고 알림'의 API 트리거(/fire) ----------
# 공식 문서(code.claude.com/docs/en/routines 'Add an API trigger'): 작업마다 전용 주소에 Bearer 토큰으로 POST 하면 새 세션이 바로 시작,
# 본문 text 는 <routine-fire-payload> 로 감싸져 '데이터'로만 전달됨. 토큰은 저장소 비밀값 CLAUDE_FIRE_TOKEN(사용자가 직접 등록) — 없으면 이 단계는 건너뜀
FIRE_URL = 'https://api.anthropic.com/v1/claude_code/routines/trig_015Pjcf9bwsggsXtVZamWjG7/fire'
FIRE_TOKEN = os.environ.get('CLAUDE_FIRE_TOKEN', '').strip()
# 2026-11-05 사용자: "니가 정리 안 한 거는 어디에도 안 뜨게 해. 나한테 알림도 안 보내도 돼" → 새 공고를 잡자마자 보내던 알림(웹 푸시·ntfy)은 끔.
# 기록(data/alerts.json log)은 그대로 남겨 매일 17:30 Claude 요약이 이걸 보고 공고문을 확인·정리 → 그 요약(Claude 앱 알림)과 사이트 'Claude 확인'만 보임.
# 다시 켜려면 저장소 변수/환경변수 PUSH_RAW=1
PUSH_RAW = os.environ.get('PUSH_RAW', '') == '1'
def fire_text(items):
    lines = ['GitHub 알림 ' + NOW.strftime('%Y-%m-%d %H:%M KST') + ' — 새 공고 ' + str(len(items)) + '건']
    for i, it in enumerate(items, 1):
        lines.append(f"{i}. [{it['src']}] {it['title']}")
        lines.append('   ' + (it.get('url') or ''))
        lines.append('   게시 ' + (it.get('posted') or '?') + (' · 접수 ' + it['apply'] if it.get('apply') else ''))
        if it.get('fit'): lines.append('   내 조건(청년·8평↑): ' + it['fit'] + (' — ' + it['why'] if it.get('why') else ''))
        if it.get('judge'): lines.append('   규칙 판단: ' + it['judge'])
    return '\n'.join(lines)[:15000]   # 본문 한도(64 KiB) 안으로 — 한글 3바이트
def fire_claude(text):
    """돌려주는 값: (성공 여부, 오류 요약). 토큰은 출력·기록하지 않음"""
    if not FIRE_TOKEN: return False, ''
    req = urllib.request.Request(FIRE_URL, data=json.dumps({'text': text}, ensure_ascii=False).encode('utf-8'), method='POST',
                                 headers={'Authorization': 'Bearer ' + FIRE_TOKEN, 'anthropic-beta': 'experimental-cc-routine-2026-04-01',
                                          'anthropic-version': '2023-06-01', 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            ok = json.loads(r.read().decode('utf-8') or '{}').get('type') == 'routine_fire'
        return ok, '' if ok else '응답 형식 다름'
    except urllib.error.HTTPError as e:
        return False, 'HTTP ' + str(e.code)
    except Exception as e:
        return False, type(e).__name__

def main():
    if '--fire-test' in sys.argv:   # API 트리거 연결 시험: 예시 공고 1건으로 Claude 요약을 한 번 시작(토큰은 이 1번만)
        if not FIRE_TOKEN: print('CLAUDE_FIRE_TOKEN 없음 — 저장소 비밀값 등록 필요'); return
        ok, err = fire_claude('연결 시험(실제 새 공고 아님) — 이 블록을 받았으면 "연결 시험 성공, 새 공고 0건" 한 줄만 쓰고 끝낼 것.')
        print('fire-test', 'OK' if ok else 'FAIL ' + err); return
    if '--preview' in sys.argv:   # 지금 목록 전부의 알림 문구 미리보기(보내지도 기록하지도 않음)
        for it in collect():
            if not it['send']: continue
            print('-', it['src'], '|', it['title'][:50]); print('   판단:', it.get('judge') or '(없음)')
        return
    if '--test' in sys.argv:
        if not (TOPIC or VAPID_PRIVATE): print('NTFY_TOPIC·PUSH_SEED 둘 다 없음'); return
        cur = open(PUB_FILE, encoding='utf-8').read().strip() if os.path.exists(PUB_FILE) else ''
        if VAPID_PUBLIC and cur != VAPID_PUBLIC: print('주의: data/push/vapid_public.txt 가 지금 비밀값의 공개키와 다름 → update-notices 한 번 돌려 갱신하고 다시 구독해야 함')
        done, errs = notify('공공임대 공고 알림 테스트', '이 알림이 보이면 연결 끝. 새 모집공고가 잡히면(5분마다 게시판 확인) 이렇게 옵니다.', SITE + '#calendar', 3)
        print('test', done, errs, 'subs', len(push_subs()), 'dead', [os.path.basename(f) for f in DEAD], 'push_res', PUSH_RES); return
    if not DRY and write_public(): print('vapid public key written')
    st = load(STATE, None)
    items = collect()
    today = NOW.strftime('%Y-%m-%d')
    if st is None:   # 첫 실행: 지금 있는 것은 본 것으로만
        st = {'seen': {it['key']: today for it in items}, 'log': [{'at': NOW.strftime('%Y-%m-%d %H:%M KST'), 'init': len(items)}]}
        new = []
    else:
        seen = st.setdefault('seen', {})
        new = [it for it in items if it['key'] not in seen]
        mark_repeat(new, st.get('log') or [])
        old = {e.get('rep'): e['key'] for e in st.get('log') or [] if e.get('k') == 'rep' and e.get('rep')}   # SH 가 지우고 새 번호로 다시 올린 공고(tools/repost.py 가 옛 기록에 적어 둠) — 새 공고로 알리지 않음
        for it in new:
            if it['key'] in old: it['rep'] = old[it['key']]
        for it in new: seen[it['key']] = today
    sent = 0
    for it in new:
        it['at'] = NOW.strftime('%Y-%m-%d %H:%M KST')
        if it['send'] and not it.get('rep') and PUSH_RAW and (TOPIC or VAPID_PRIVATE) and not DRY and sent < 8:
            msg = it['src'] + ' · 게시 ' + (it['posted'] or '?') + (' · 접수 ' + it['apply'] if it['apply'] else '')
            if it['fit']: msg += '\n' + ('내 조건(청년·8평↑): ' + it['fit']) + (' — ' + it['why'] if it['why'] else '')
            if it.get('judge'): msg += '\n판단: ' + it['judge']
            done, errs = notify(it['title'] or it['src'], msg, it['url'], it['prio'], it['key'])
            it['pushed'] = ', '.join(done) if done else False
            if errs: it['err'] = ' / '.join(errs)[:240]
            if PUSH_RES: it['push_res'] = ' '.join(PUSH_RES)[:240]; print('  push', it['key'], PUSH_RES); PUSH_RES.clear()
            if done: sent += 1
        rec = {k: it.get(k) for k in ('at', 'key', 'src', 'title', 'url', 'posted', 'apply', 'fit', 'k', 'why', 'judge', 'send', 'rep', 'pushed', 'err', 'push_res') if it.get(k) not in (None, '')}
        st['log'].append(rec); it['_rec'] = rec
    # 보낸 새 공고를 Claude 요약으로 바로 넘김(한 번에 묶어 1세션) — 저녁 정기 요약은 claude='fired' 인 것은 다시 안 함
    fired = [it for it in new if it['send'] and not it.get('rep')][:8]
    if fired and FIRE_TOKEN and not DRY:
        ok, err = fire_claude(fire_text(fired))
        for it in fired: it['_rec']['claude'] = 'fired' if ok else ('fire 실패: ' + err)
    if PUSH_RAW and len([it for it in new if it['send']]) > 8 and (TOPIC or VAPID_PRIVATE) and not DRY:
        try: notify('새 공고가 더 있음', '한 번에 ' + str(len(new)) + '건이 새로 잡혀 8건만 따로 보냈습니다. 나머지는 사이트 공고 일정 탭에서 확인.', SITE + '#calendar', 3)
        except Exception: pass
    if DEAD and not DRY:
        for f in DEAD:
            try: os.remove(f)
            except Exception: pass
        st['log'].append({'at': NOW.strftime('%Y-%m-%d %H:%M KST'), 'dead_subs': [os.path.basename(f) for f in DEAD], 'why': '푸시 서버가 404/410(구독 만료) — 사이트에서 다시 구독·등록 필요'})
    # 정리: 지금 목록에 없고 400일 지난 키는 지움, 기록은 최근 300건만
    keys = {it['key'] for it in items}; cut = (NOW - datetime.timedelta(days=400)).strftime('%Y-%m-%d')
    st['seen'] = {k: v for k, v in st['seen'].items() if k in keys or v >= cut}
    st['log'] = st['log'][-300:]
    st['updated'] = NOW.strftime('%Y-%m-%d %H:%M KST')
    st['about'] = ('새 모집공고 기록(tools/notify_new.py) — 집을 빌려주는 서울 모집공고 전부. send=true: 매일 17:30 Claude 가 공고문을 확인해 정리·알림(2026-11-05부터 바로 알림은 끔). '
                   'rep: SH가 같은 공고를 지우고 새 번호로 다시 올린 것(값 = 옛 번호) → 새 공고로 세지 말고 두 사본(data/notice_docs)을 비교해 바뀐 곳만 말할 것. '
                   'send=false: 뺀 공고, 까닭은 why, 종류는 k(target 신청 대상 아님 · small 8평 미만뿐 · late 접수 끝난 뒤 찾음 · fix 정정본 · dup 다시 올린 글 · sh SH 쪽으로 알림 · rep 새 번호로 바뀐 옛 글 · ask 처음 보는 종류의 글 → 글을 읽고 모집공고면 알릴 것). '
                   '[매일 요약 규칙] 새로 생긴 send=false 도 "뺀 공고 n건: 제목(이유)"로 반드시 말하고, 하나라도 있으면 "새 공고 없음"이라고만 쓰지 말 것 — 2026-12-25 사용자 "21일에 나온걸 왜 안말하냐고". 유형째 빼는 규칙을 새로 만들지 말 것')
    if not DRY: json.dump(st, open(STATE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('items', len(items), 'new', len(new), 'to-send', sum(1 for it in new if it['send']), 'pushed', sent, 'subs', len(push_subs()), '(dry-run)' if DRY else '')
    for it in new: print(' ', 'SEND' if it['send'] else 'skip', it['key'], it['src'], '|', it['title'][:60], '|', it['fit'], it['why'][:60])

if __name__ == '__main__':
    main()
