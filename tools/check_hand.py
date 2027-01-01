# -*- coding: utf-8 -*-
"""Claude 가 손으로 적은 숫자를 전부 원문과 대조 — 2026-12-30 사용자 "도대체 왜계속 틀리는거지 뭐 어떻게 해야할까?"
그 전 검사는 지적받은 종류만 막았음: check_gap(빠졌나) · check_layout(잘렸나·빠졌나) · check_truth(행복주택·장기전세·청년안심 금액). HUG·매입임대·도면에서 읽은 값·확인 글은 아무도 안 봐서
상상도 방 크기 3곳이 틀린 채 올라감(비율을 고친 뒤 손으로 적은 옛 크기가 그대로 남음). → 손으로 적은 값은 여기를 다 지나야 올릴 수 있음(tools/build.py 와 tools/hooks/pre-push 가 돌림).
  note  : 공고문 확인 글(data/claude_notes.json)의 날짜·시각·금액·면적·세대수·비율이 공고문 사본(data/notice_docs)에, 적은 쪽 번호의 쪽에 있나
  date  : 손으로 옮긴 일정(data/sched_fix.json)의 날짜가 공고문에 있나
  unit  : 특화형 매입임대·사회주택(data/mi_special.json)의 보증금·월세·전용·날짜가 공고문에 있나
  plan  : 도면에서 읽은 집(data/plan_easy.json · room3d_src.json) — 전용면적이 목록과 같나 · 방/욕실 수 = 한 줄 요약 = 방 수 표(hug_rooms.json) · 방 넓이 합이 전용면적과 맞나(확장한 집은 use 와) · 크기 글자 = 그린 크기
  py    : 어디에 적었든 '㎡ 옆의 평'이 1평 = 3.3058㎡ 로 맞나(자료 파일 전부 + index.html)
  built : 손으로 적은 준공(BUILT_FIX)이 건축물대장 사용승인일과 같은 해인가
  room  : 방 구조(RM_PLAN·RM_LH)가 적은 방 이름과 맞나(침실이 둘이면 투룸 …) · 같은 평면도를 따로 읽은 기록(plan_marks)의 방 수와 맞나
  kook  : 국민임대 표(KOOK_ROWS)의 2026 칸 · steps : 공고 일정(NOTICES)이 공고문에 있나
  terms : 계약·거주기간·갱신 글(TERMS)의 기간·횟수·비율이 그 공고문에 있나 · spec : 특화형·사회주택 설명글(자격·자산·전환·주차)의 숫자
  conv  : 보증금↔월세 최대 전환 금액(happy_conv·kook_conv)이 공고문 표의 그 줄과 같고, 지도 단지(PLACES)의 금액이 그 표와 같나
  past  : 끝난 행복주택 회차의 공가·예비·보증금·월세
  pick  : 매입임대 사진·도면에 적은 호실이 주택목록에 있고 그 형이 맞나 · yafix : 청년안심 도면에서 읽은 전용면적이 그 근거 글과 맞나
  page  : 자격·순위·대출 설명 화면에 적은 금액·면적이 공고문에 있나
  old   : 화면에 붙박이로 적은 '예상·미발표·접수 끝' 글이 아직 맞나 — 하나하나 '언제까지 맞는 글인지'를 check_ok.json old 에 적고, 그날이 지나면 걸림(2차 공고가 떴는데 '2차는 12월 말 예상'이 남아 있던 것)
틀린 것이 있으면 한 줄씩 찍고 종료 코드 1. 원문이 정말 그렇게 적혀 있지 않은데 맞는 값(합계·계산한 값)은 OK 표에 까닭과 함께 넣음.
사용: python tools/check_hand.py [note date unit plan …]   (아무것도 안 적으면 전부)"""
import datetime, json, math, os, re, sys
TODAY = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).date().isoformat(); ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, 'tools')); PY = 3.3058
OKF = os.path.join(ROOT, 'data', 'check_ok.json')   # {열쇠: {값: 까닭}} — 원문에 그 글자로는 없지만 맞다고 직접 확인한 값


def load(f, d=None):
    p = os.path.join(ROOT, f); return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else d


# ── 공고문 글자에서 값 뽑기 ──
class Doc:
    def __init__(s, t, unit=None):   # unit = (천원 표가 있나, 만원 표가 있나) — 한 쪽만 잘라 볼 때는 공고문 전체의 것을 물려줌
        s.raw = t; q = re.search(r'게시 (20\d\d)-', t[:3000]) or re.search(r'(20\d\d)[.년]\s*\d{1,2}[.월]', t[:6000]); s.y = int(q.group(1)) if q and 2020 <= int(q.group(1)) <= int(TODAY[:4]) + 1 else int(TODAY[:4]); t = t.replace('\u00a0', ' ').replace('～', '~').replace('∼', '~').replace('：', ':').replace('．', '.').replace('’', "'").replace('‘', "'"); s.t = t; n = re.sub(r'(?<=\d),(?=\d{3}(?!\d))', '', t); s.n = n; n2 = re.sub(r'(?<=\d)\s*,\s*(?=\d{3}(?!\d))', '', t)
        s.num = {float(x) for x in re.findall(r'(?<![\d.])\d+(?:\.\d+)?', n + ' ' + n2)}; s.dec = {x for x in re.findall(r'\d+\.\d+', n)}
        s.md = {(int(a), int(b)) for a, b in re.findall(r"(?<!\d)(?=(\d{1,2})\s*(?:월|\.|/|-)\s*(\d{1,2})(?!\d))", n) if 1 <= int(a) <= 12 and 1 <= int(b) <= 31}
        s.md |= {(int(a), int(c)) for a, b, c in re.findall(r'(?=(?<!\d)(\d{1,2})\s*[.월]\s*(\d{1,2})\s*일?\.?\s*(?:\([가-힣]\))?\s*[~∼-]\s*(\d{1,2})(?![\d.월]))', n) if 1 <= int(a) <= 12 and 1 <= int(c) <= 31}
        s.ym = {(int(a) % 100, int(b)) for a, b in re.findall(r"(?=(?:20)?(\d{2})\s*(?:년|\.|-|/)\s*(\d{1,2})(?!\d))", n) if 1 <= int(b) <= 12}
        s.hm = set()
        for ap, h, c, m in re.findall(r'(오전|오후|낮|밤)?\s*(?<!\d)(\d{1,2})\s*(:|시)\s*(\d{2})?', n):
            h, m = int(h), int(m or 0)
            if h <= 24 and m < 60: s.hm |= {(h, m)} | ({(h + 12, m)} if ap in ('오후', '밤') and h < 12 else set())
        s.unit = unit or (bool(re.search(r'천\s*원', n)), bool(re.search(r'단위\s*[:：]?\s*만|\(\s*만\s*원?\s*\)|만\s*원\s*\)', n)))   # 면적 23.90㎡ 가 '23.9만' 으로 읽히지 않게 단위를 봄(2026-12-30)
        W = {x for x in s.num if x >= 1000} | ({x * 1000 for x in s.num if 10 <= x < 1e7} if s.unit[0] else set()) | ({x * 10000 for x in s.num if x < 1e6} if s.unit[1] else set()) | {float(a.replace(',', '')) * 10000 for a in re.findall(r'(?<![\d.])(\d[\d,]*(?:\.\d+)?)\s*만', n)}
        for a, b, c in re.findall(r'(\d+(?:\.\d+)?)\s*억\s*(?:(\d+)\s*(천)?\s*만?)?', n): W.add(float(a) * 1e8 + (float(b) * (1e7 if c else 1e4) if b else 0))
        for a in re.findall(r'(\d+(?:\.\d+)?)\s*천\s*만', n): W.add(float(a) * 1e7)
        s.won = sorted(W)

    def money(s, v, tol):
        import bisect; i = bisect.bisect_left(s.won, v - tol - .01); return i < len(s.won) and s.won[i] <= v + tol + .01

    def dec_(s, x):   # 33.95 → 원문 33.95 · 33.9500 · 33.946(반올림)
        d = len(x.split('.')[1]) if '.' in x else 0; v = float(x); return any(abs(q - v) <= .5 * 10 ** -d + 1e-9 for q in s.num)


def pages(t):   # {쪽: 글자}
    out = {}; cur = 0; buf = []
    for ln in t.split('\n'):
        m = re.match(r'\s*\[p\.(\d+)\]', ln)
        if m: out[cur] = out.get(cur, '') + '\n'.join(buf) + '\n'; cur = int(m.group(1)); buf = [ln[m.end():]]
        else: buf.append(ln)
    out[cur] = out.get(cur, '') + '\n'.join(buf) + '\n'; return out


TOK = re.compile(r"(?P<ymd>(?<![\d.])20\d\d\.\d{1,2}\.\d{1,2}(?!\d))|(?P<ym>(?<![\d.])20\d\d\.\d{1,2}(?![\d.]))|(?P<won>(?<![\d.,])\d+억(?:\s*[\d,]{3,}만?)?|(?<![\d.,])[\d,]+(?:\.\d+)?만(?!\s*\d*㎡)|(?<![\d.,])[\d,]{5,}원)|(?P<sq>(?<![\d.])\d+(?:\.\d+)?㎡)|(?P<py>(?<![\d.])\d+(?:\.\d+)?평)|(?P<pc>(?<![\d.])\d+(?:\.\d+)?%(?!p))|(?P<hm>(?<!\d)\d{1,2}:\d{2}(?!\d))|(?P<cnt>(?<![\d.,])[\d,]+(?:세대|호실|호|가구|명|동(?!\d)|점|개월|년(?=\s|[,·)씩]|$)))|(?P<md>(?<![\d.:/])\d{1,2}\.\d{1,2}(?!(?:[·~]\d+(?:\.\d+)?)+\s?(?:평|㎡|만|%|점|배))(?=\(|~|\s|,|·|\]|부터|까지|$|\)|쯤|에|\s))")


def won(s):
    s = s.replace(',', '').replace(' ', ''); m = re.match(r'(?:(\d+)억)?(?:(\d+(?:\.\d+)?)만?)?$', s)
    if s.endswith('원'): return float(s[:-1]), 0
    a, b = m.groups(); d = len(b.split('.')[1]) if b and '.' in b else 0; return float(a or 0) * 1e8 + float(b or 0) * 1e4, .5 * 10 ** (4 - d)


def hit(k, v, D):
    if k == 'ymd': y, m, d = map(int, v.split('.')); return (m, d) in D.md and (not D.y or D.y - 2 <= y <= D.y + 4 or y < D.y and (y % 100, m) in D.ym)   # 연도를 잘못 적은 것(2072)도
    if k == 'ym': y, m = map(int, v.split('.')); return (y % 100, m) in D.ym
    if k == 'md': m, d = map(int, v.split('.')); return (m, d) in D.md if 1 <= m <= 12 and 1 <= d <= 31 else v in D.dec or (m, d) in D.ym   # 27.3 = 2027년 3월 · 13.06 처럼 날짜가 될 수 없는 수는 그 숫자 그대로 공고문에 있어야 함
    if k == 'hm': h, m = map(int, v.split(':')); return (h, m) in D.hm
    if k == 'won': return D.money(*won(v))
    if k == 'sq': return D.dec_(v[:-1])
    if k == 'pc': return bool(re.search(r'(?<![\d.])' + re.escape(v[:-1]) + r'(?:\.0+)?\s*(?:%|％|퍼센트|프로)', D.n)) or '.' in v and D.dec_(v[:-1])
    if k == 'cnt':   # 1,000 이 넘는 수는 숫자만, 작은 수는 단위까지 붙어 있어야 함('최장 9년' 의 9 는 어디에나 있음)
        a, u = re.match(r'([\d,]+)\s*(.*)$', v).groups(); x = a.replace(',', '')
        if float(x) not in D.num: return False
        if float(x) >= 1000 or u == '점' and x == '100' or u == '호' and 101 <= float(x) <= 999 and re.search(r'(?<![\d.,])' + x + r'\s*호?\s+\d', D.n): return True   # 201호 = 호수 칸
        U = next((g for g in (('세대', '호실', '호', '가구', '실', '채', '개'), ('명', '인', '배수'), ('회차', '회', '번', '차'), ('개월', '달', '월'), ('년', '회계연도', '세')) if u in g), (u,))
        return bool(re.search(r'(?<![\d.,])0?' + x + r'\s*(?:여\s*)?(?:' + '|'.join(map(re.escape, U)) + ')', D.n))
    return True


def pair(m, d, hm, D):
    h, mi = map(int, hm.split(':')); H = [rf'0?{h}\s*:\s*{mi:02d}'] + ([rf'(?<!후 )(?<!후)0?{h}\s*시(?!\s*\d)'] if not mi else [rf'0?{h}\s*시\s*{mi}']) + ([rf'(?:오후|밤|PM)\s*0?{h - 12}\s*(?::\s*{mi:02d}|시)'] if h > 12 else []) + ([r'24\s*:\s*00', r'자정'] if (h, mi) in ((0, 0), (24, 0)) else [])
    D8 = list(re.finditer(rf'(?<!\d)0?{m}\s*[.월/-]\s*0?{d}(?!\d)', D.n)); return not D8 or any(re.search('|'.join(H), D.n[q.end():q.end() + 110]) for q in D8)


def beside(v, seg, D):   # '18세대' 가 표에서 온 수면 그 평형(㎡) 바로 뒤 60자 안에 숫자로 있음
    x = re.match(r'[\d,]+', v).group().replace(',', '')
    return float(x) >= 100 and bool(re.search(r'(?:계|총|합\s*계)\s*' + x + r'(?![\d.,])', D.n)) or any(re.search(r'(?<![\d.,])' + x + r'(?![\d.,])', D.n[m.end():m.end() + 60]) for a in re.findall(r'(\d+\.\d+)㎡', seg) for m in re.finditer(r'(?<![\d.])' + re.escape(a), D.n))


SK = re.compile(r'지난|작년|이전 회차|사이트|지도에|다시 올림|\d차\(20|\d차 공고문 기준|예상|월부담|평면도|도면|공고문 사본|사본 없음|누리집|부동산|검색|LH 공고 페이지')   # 다른 회차·지도·도면 이야기, 계산한 값(월부담)은 이 공고문에 없는 게 맞음
CUT = re.compile(r' · |, | — | → |[()]')
def aside(s, i):   # 그 수가 든 토막(가운뎃점·쉼표·줄표·괄호 사이)이나 그 괄호가 딸린 앞말이 SK 이야기인가 — 토막 하나 때문에 긴 문장 전체를 건너뛰던 것을 고침(2026-12-30)
    B = [(m.start(), m.end()) for m in CUT.finditer(s)]; a = max([e for _, e in B if e <= i] or [0]); b = min([x for x, _ in B if x >= i] or [len(s)])
    if SK.search(s[a:b]): return True
    o = s.rfind('(', 0, i); c = s.rfind(')', 0, i)
    if o > c: z = s.find(')', i); f = max([e for _, e in B if e <= o] or [0]); return bool(SK.search(s[o:z if z > 0 else len(s)]) or SK.search(s[f:o]))
    return False


def row(v, s, q, D, C):   # 금액은 같은 문장에 적은 평형(㎡)의 줄 가까이(앞뒤 420자)에 있어야 함 — 다른 단지의 금액과 우연히 같은 것을 거름. 평형이 없거나 공고문에 없으면 None
    A = [(m.start(), m.group(1)) for m in re.finditer(r'(\d+(?:\.\d+)?)㎡', s)]; a = next((x for p, x in reversed(A) if p < q.start()), None) or next((x for p, x in A if p > q.start()), None)
    if not a: return None
    if a not in C: C[a] = [Doc(D.n[max(0, m.start() - 420):m.end() + 420], D.unit) for m in re.finditer(r'(?<![\d.])' + re.escape(a) + (r'\d*' if '.' in a else r'(?:\.\d+)?') + r'(?![\d.])', D.n)]
    return any(w.money(*won(v)) for w in C[a]) if C[a] else None


def note(bad, OK):
    N = load('data/claude_notes.json', {}).get('items') or {}; tot = 0
    for key, it in N.items():
        f = os.path.join(ROOT, 'data', 'notice_docs', key.replace(':', '-') + '.txt')
        if not os.path.exists(f): continue
        t = open(f, encoding='utf-8').read(); P = pages(t); A = Doc(t); C = {}; NR = {}; ok = OK.get(key) or {}
        for fld in ('chk', 'verdict'):
            seg0 = 0; txt = it.get(fld) or ''
            for seg in re.split(r' · (?![^\[\]()]*\))', txt):
                if re.match(r'\s*(?:지난|작년)', seg) or re.search(r'\[LH 공고 페이지\]|\d차 공고문 기준', seg): continue   # 문장이 통째로 지난 회차·다른 화면 이야기
                parts = re.split(r'(\[(?:p\.)?[\d·~,\s]+쪽?\])', seg); L = []
                for i in range(0, len(parts), 2): L.append((parts[i], parts[i + 1] if i + 1 < len(parts) else ''))
                toks = []
                for body, br in L:
                    pg = set()
                    for q in re.split(r'[·,]', br):
                        r = [int(x) for x in re.findall(r'\d+', q)]
                        if r: pg |= set(range(r[0], r[-1] + 1))
                    body = re.sub(r'(\d+)억 ([\d,]+)~([\d,]+)만', r'\1억 \2만~\1억 \3만', re.sub(r'\[[^\]]*\]', ' ', body)); toks += [(q, pg, br) for q in TOK.finditer(body)]
                for q, pg, br in toks:
                    k = q.lastgroup; v = q.group()
                    if k == 'py' or aside(q.string, q.start()) or SK.search(br): continue   # 평은 py() 가 봄
                    tot += 1
                    if v in ok: continue
                    if k == 'hm':   # 시각은 바로 앞 날짜와 짝으로: '1.27(수) 17:00' → 공고문에서 1.27 뒤 110자 안에(표라 글자가 끼어듦) 17:00(17시·오후 5시)
                        z = re.search(r'(\d{1,2})\.(\d{1,2})(?:\([가-힣]\))?\s*(?:\d{1,2}:\d{2}~)?$', q.string[max(0, q.start() - 24):q.start()])
                        if z and not pair(int(z.group(1)), int(z.group(2)), v, A): bad.append(('note', key + ' ' + (it.get('title') or '')[:34], f'{fld}: {z.group(0).strip()} {v} — 공고문에서 그 날짜의 시각이 아님  «{seg.strip()[:90]}»')); continue
                    if k == 'cnt' and not hit(k, v, A) and beside(v, seg, A): continue
                    if not hit(k, v, A): bad.append(('note', key + ' ' + (it.get('title') or '')[:34], f'{fld}: {v} — 공고문에 없음  «{seg.strip()[:90]}»')); continue
                    if k == 'won' and not re.search(r'관리비|보증료|주차|커뮤니티|총자산|자산|자동차|차 ', q.string[max(0, q.start() - 22):q.start()]) and row(v, q.string, q, A, NR) is False: bad.append(('row', key + ' ' + (it.get('title') or '')[:34], f'{fld}: {v} — 공고문에 있긴 한데 그 평형 줄 가까이가 아님(다른 집 금액일 수 있음)  «{seg.strip()[:110]}»')); continue
                    if k not in ('cnt', 'hm') and pg and any(p in P for p in pg):   # 세대수·시각은 다른 쪽(게시글)에 흔히 또 있어 쪽은 안 봄
                        kk = tuple(sorted(pg))
                        if kk not in C: C[kk] = Doc('\n'.join(P.get(p, '') for p in pg), A.unit); C[kk].y = A.y
                        if not hit(k, v, C[kk]): bad.append(('page', key + ' ' + (it.get('title') or '')[:34], f'{v} — {br} 엔 없음(다른 쪽엔 있음)  «{seg.strip()[:90]}»'))
    return tot


LAB = (('서류대상', r'서류\s*(?:심사|제출)?\s*대상'), ('서류', '서류'), ('접수', '접수|신청'), ('신청', '접수|신청'), ('당첨', '당첨|선정|발표|순번'), ('발표', '당첨|선정|발표|순번'), ('계약', '계약'), ('열람', '열람|개방'), ('입주', '입주'), ('공고', '공고|게시'))
def close(name, m, d, D):   # 날짜 m.d 앞뒤 400자 안에 이름표가 있나(표에서 뽑은 글자라 머리글이 좀 떨어져 있음)
    rx = next((r for k, r in LAB if k in name), None)
    return not rx or any(re.search(rx, D.n[max(0, q.start() - 400):q.end() + 60]) for q in re.finditer(rf'(?<!\d)0?{m}\s*[.월/-]\s*0?{d}(?!\d)', D.n))


def iso(v): return re.match(r'(20\d\d)-(\d\d)-(\d\d)(?:[T ](\d\d):(\d\d))?', str(v or ''))


def date(bad, OK):
    tot = 0; NT = {k: v.get('chk') or '' for k, v in (load('data/claude_notes.json', {}).get('items') or {}).items()}
    for key, it in (load('data/sched_fix.json', {}).get('items') or {}).items():
        f = os.path.join(ROOT, 'data', 'notice_docs', key.replace(':', '-') + '.txt')
        if not os.path.exists(f):
            if max([str(v)[:10] for st in it.get('steps') or [] for v in st[1:3] if iso(v)] or ['']) >= TODAY: bad.append(('date', key, '공고문 사본이 없어 대조 못 함'))   # 사본은 60일 뒤 지워짐 — 다 끝난 공고는 넘어감
            continue
        D = Doc(open(f, encoding='utf-8').read()); ok = OK.get(key) or {}
        for st in it.get('steps') or []:
            for v in st[1:3]:
                m = iso(v)
                if not m: continue
                tot += 1
                if v in ok: continue
                if (int(m.group(2)), int(m.group(3))) not in D.md: bad.append(('date', key, f'{st[0]} {v} — 공고문에 그 날짜가 없음'))
                elif not close(st[0], int(m.group(2)), int(m.group(3)), D): bad.append(('date', key, f"{st[0]} {v} — 그 날짜 가까이에 '{st[0]}' 이라는 말이 없음(다른 일정의 날짜일 수 있음)"))
                elif m.group(4) and (int(m.group(4)), int(m.group(5))) not in D.hm: bad.append(('date', key, f'{st[0]} {v} — 공고문에 그 시각이 없음'))
            w = next((x for x in (('계약', r'계약(?: 기간)?'), ('당첨', r'당첨(?: 발표)?'), ('서류대상', r'서류대상(?: 발표)?'), ('서류 제출', r'서류(?: 제출)?')) if x[0] in st[0]), None); m = iso(st[1]); z = re.findall(w[1] + r' (?:20\d\d\.)?(\d{1,2})\.(\d{1,2})(?!\d)', NT.get(key) or '') if w and m else []
            if z and st[1] not in ok:   # 확인 글에 따로 적은 같은 일정과도 같아야 함(두 번 읽은 셈)
                tot += 1
                if (int(m.group(2)), int(m.group(3))) not in {(int(a), int(b)) for a, b in z}: bad.append(('date', key, f"{st[0]} {st[1]} — 확인 글에는 {' · '.join(a + '.' + b for a, b in z)}"))
    return tot


def unit(bad, OK):
    tot = 0
    for n in load('data/mi_special.json', {}).get('notices') or []:
        key = 'sh:' + str(n.get('seq')); f = os.path.join(ROOT, 'data', 'notice_docs', key.replace(':', '-') + '.txt'); ok = OK.get(key) or {}
        if not os.path.exists(f):
            if str((n.get('apply') or ['', ''])[-1])[:10] >= TODAY: bad.append(('unit', key, '공고문 사본이 없어 대조 못 함'))
            continue
        D = Doc(open(f, encoding='utf-8').read())
        for u in n.get('units') or []:
            for q in ('dep', 'rent', 'dep_max', 'rent_min'):
                if u.get(q):
                    tot += 1
                    if str(u[q]) not in ok and not D.money(u[q], 0): bad.append(('unit', key + ' ' + u['name'] + ' ' + str(u.get('ho')), f'{q} {u[q]:,}원 — 공고문에 없음'))
            if u.get('m2'):
                tot += 1
                if str(u['m2']) not in ok and not D.dec_(str(u['m2'])): bad.append(('unit', key + ' ' + u['name'] + ' ' + str(u.get('ho')), f"전용 {u['m2']}㎡ — 공고문에 없음"))
        for v in list(n.get('apply') or []) + [x for st in n.get('steps') or [] for x in st[1:3]]:
            m = iso(v)
            if m:
                tot += 1
                if v not in ok and (int(m.group(2)), int(m.group(3))) not in D.md: bad.append(('unit', key, f'날짜 {v} — 공고문에 없음'))
    return tot


# ── 도면에서 읽은 값 ──
def plan(bad, OK):
    import room3d_geo as G
    area = lambda P: abs(sum(P[i][0] * P[(i + 1) % len(P)][1] - P[(i + 1) % len(P)][0] * P[i][1] for i in range(len(P)))) / 2e6
    mid = lambda r: tuple(sum(p[i] for p in G.poly(r)) / len(G.poly(r)) for i in (0, 1))
    I = G.load(ROOT); HR = load('data/hug_rooms.json', {}).get('items') or {}; tot = 0; H = {}
    for v in load('data/etc.json', {}).values():
        for h in v if isinstance(v, list) else []:
            if isinstance(h, dict) and 'no=' in str(h.get('url')): H[h['url'].rsplit('no=', 1)[1]] = h
    for k, it in I.items():
        nm = it['name'] + ' ' + it['ty']; R = it['rooms']; ok = OK.get(k) or {}; B = lambda w: ('plan', nm, w); m2 = it.get('m2')
        say = lambda key, w: None if key in ok else bad.append(B(w)); real = [r for r in R if r['k'] not in ('fix', 'out') and not G.solid(r)]
        n = {q: sum(r['k'] == q for r in R) for q in ('bed', 'bath')}; s = it.get('sum') or ''; tot += 1
        if k.startswith('hug:'):
            no = k[4:]; h = H.get(no); hr = HR.get(no)
            if h:
                if abs(h['m2'] - m2) > .005: say('m2', f"전용 {m2}㎡ ≠ HUG 목록 {h['m2']}㎡")
                if h['ho'].replace(' ', '') != it['ty'].replace(' ', ''): say('ho', f"호 {it['ty']} ≠ HUG 목록 {h['ho']}")
            if hr:
                if hr[0] != n['bed']: say('bed', f"그린 방 {n['bed']}개 ≠ 방 수 표 {hr[0]}개")
                m = re.search(r'욕실 (\d)', hr[1] or '')
                if (int(m.group(1)) if m else 1) != n['bath']: say('bath', f"그린 욕실 {n['bath']}개 ≠ 방 수 표 {hr[1]}")
                for w in ('발코니', '다용도실', '보일러실', '드레스룸', '테라스'):
                    if w in (hr[1] or '') and not any(w in r['t'] for r in R): say(w, f'방 수 표엔 {w}이(가) 있는데 그림엔 없음')
            else: say('hr', '방 수 표(hug_rooms.json)에 없음')
        m = re.search(r'방 (\d)', s)
        if m and int(m.group(1)) != n['bed']: say('sumbed', f"한 줄 요약 '방 {m.group(1)}' ≠ 그린 방 {n['bed']}개")
        m = re.search(r'욕실 (\d)', s)
        if m and int(m.group(1)) != n['bath']: say('sumbath', f"한 줄 요약 '욕실 {m.group(1)}' ≠ 그린 욕실 {n['bath']}개")
        m = re.search(r'전용 ([\d.]+)㎡', s)
        if m and m2 and abs(float(m.group(1)) - m2) > (.006 if '.' in m.group(1) else .5): say('summ2', f"한 줄 요약 전용 {m.group(1)}㎡ ≠ {m2}㎡")
        # 방 넓이 합(벽 가운데 선 − 바깥벽 안쪽 반) ↔ 전용면적
        L = [r for r in real if r['k'] != 'balc' and not (r['k'] == 'entry' and any(q['k'] in ('live', 'kit') and q is not r and G.inside(mid(r), G.poly(q)) for q in real))]
        if L and m2 and it.get('r3'):
            pt = [p for r in L for p in G.poly(r)]; W, Hh = max(p[0] for p in pt) - min(p[0] for p in pt), max(p[1] for p in pt) - min(p[1] for p in pt); net = sum(area(G.poly(r)) for r in L) - 2 * (W + Hh) * .1 / 1000; u = it.get('use'); ref = u if isinstance(u, (int, float)) and u is not True else m2
            if u is not True and not (.86 <= net / ref <= 1.13): say('area', f'그린 넓이 {net:.1f}㎡ 가 {"확장까지" if u else "전용"} {ref}㎡ 와 {net / ref * 100 - 100:+.0f}% 다름')
        for r in real:
            z = r.get('sz')
            if z and 'w' in r and not r.get('pts') and max(r['w'] - z[0], r['h'] - z[1]) > 420 or z and 'w' in r and not r.get('pts') and min(r['w'] - z[0], r['h'] - z[1]) < -40: say('sz:' + r['t'], f"{r['t']} 크기 글자 {z[0] / 1000:.1f}×{z[1] / 1000:.1f}m ≠ 그린 크기 {(r['w'] - 130) / 1000:.1f}×{(r['h'] - 130) / 1000:.1f}m")
            for a, b in re.findall(r'(\d+\.\d)×(\d+\.\d)m', (r.get('sub3') or '') + ' ' + (r.get('sub') or '')):
                P = G.poly(r); w, h = max(p[0] for p in P) - min(p[0] for p in P), max(p[1] for p in P) - min(p[1] for p in P)
                if float(a) * 1000 > w - 20 or float(b) * 1000 > h - 20: say('sub:' + r['t'], f"{r['t']} 크기 글자 {a}×{b}m 가 그린 방 {w / 1000:.1f}×{h / 1000:.1f}m 보다 큼")
                g = dict(r); g.pop('sub3', None); d = G.dims(dict(g, sub3=f'{a}×{b}m')) if r.get('sub3') else None
                if d and d != f'{a}×{b}m': say('sub3:' + r['t'], f"{r['t']} 크기 글자 {a}×{b}m ≠ 그림에서 잰 {d}")
            m = re.search(r'([\d.]+)㎡', r.get('sub') or '')
            if m and r.get('pts'):
                P = G.poly(r); g = area(P) - sum(math.dist(P[i], P[(i + 1) % len(P)]) for i in range(len(P))) * 65 / 1e6
                if not .7 <= float(m.group(1)) / g <= 1.15: say('suba:' + r['t'], f"{r['t']} 넓이 글자 {m.group(1)}㎡ ≠ 그린 넓이 {g:.1f}㎡")
    for no, n2 in ((load('data/hug_rooms.json', {}).get('second') or {}).get('items') or {}).items():   # 안 보고 한 번 더 읽은 방 수와 같은가
        tot += 1
        if no in HR and HR[no][0] != n2: bad.append(('plan', 'HUG ' + no, f'방 수 표 {HR[no][0]}개 ≠ 두 번째로 읽은 값 {n2}개'))
    return tot


SQPY = re.compile(r'(?:(\d+(?:\.\d+)?)\s*~\s*)?(\d+(?:\.\d+)?)\s*㎡(?:·|\s?\(|/|\s?=\s?|\s?≈\s?|\s?<[^>]{0,40}>)?\s?(?:약\s*)?(\d+(?:\.\d+)?)(?:평?\s*~\s*(\d+(?:\.\d+)?))?\s*평(?![가균수형])')


def py(bad, OK):
    tot = 0; fs = [f for f in sorted(os.listdir(os.path.join(ROOT, 'data'))) if f.endswith('.json') and f not in ('layout.json', 'gaps.json', 'raw.json', 'check_ok.json')] + ['../index.html']; ok = OK.get('py') or {}
    for f in fs:
        t = open(os.path.join(ROOT, 'data', f), encoding='utf-8').read()
        for m in SQPY.finditer(t):
            lo, hi, p1, p2 = m.groups(); tot += 1
            for a, b in ([(hi, p1)] if not p2 else [(lo, p1), (hi, p2)] if lo else [(hi, p1)]):
                nd = lambda q: len(q.split('.')[1]) if '.' in q else 0; x = float(a) / PY; tol = .5 * 10 ** -nd(b) + .5 * 10 ** -nd(a) / PY + 1e-6
                if abs(x - float(b)) > tol and m.group() not in ok: bad.append(('py', f, f'{m.group()} — {a}㎡ 는 {x:.2f}평  «{t[max(0, m.start() - 40):m.end() + 20]}»'.replace('\n', ' ')))
    return tot


def js(name):   # index.html 의 손으로 적은 표(자바스크립트 객체)를 node 로 읽음 — 짝이 맞는 괄호까지
    import subprocess
    h = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read(); i = h.index('var ' + name + ' = ') + len('var ' + name + ' = '); j = i; dep = 0; q = ''
    while True:
        c = h[j]
        if q:
            if c == '\\': j += 1
            elif c == q: q = ''
        elif c in '"\'`': q = c
        elif h.startswith('//', j): j = h.index('\n', j)
        elif h.startswith('/*', j): j = h.index('*/', j) + 1
        elif c in '{[(': dep += 1
        elif c in '}])':
            dep -= 1
            if not dep: break
        j += 1
    r = subprocess.run(['node', '-e', 'process.stdout.write(JSON.stringify((' + h[i:j + 1] + ')))'], capture_output=True, text=True); return json.loads(r.stdout)


def built(bad, OK):
    P = load('data/parking.json', {}).get('items') or {}; ok = OK.get('built') or {}; tot = 0
    for n, v in js('BUILT_FIX').items():
        if n in ok:   # 대장에 없는 집: 웹에서 읽은 값이라 원문 대조를 못 함 → 두 번 적은 값이 같은지만
            tot += 1
            if not ok[n].startswith(v['d']): bad.append(('built', n, f"손으로 적은 준공 {v['d']} ≠ 확인해 둔 값 {ok[n][:40]}"))
            continue
        for k, p in P.items():
            if p.get('appr') and (k.split(':', 1)[-1].replace(' ', '').startswith(n.replace(' ', '')) or (p.get('nm') or '') == n):
                tot += 1; y = p['appr'][:4]
                if y != v['d'][:4]: bad.append(('built', n, f"손으로 적은 준공 {v['d']} ≠ 건축물대장 사용승인 {p['appr']}"))
    return tot


def room(bad, OK):
    ok = OK.get('room') or {}; tot = 0
    def ck(k, t, w):
        nonlocal tot; tot += 1; b = {re.sub(r'\D', '', x) or x for x in re.findall(r'(?:침실|방|안방|bedroom)[-\s]?\d*', w)}; two = len(re.findall(r'(?<![/&겸\s])(?:침실|방|안방)[-\s]?\d*(?!\s*(?:과|와|/|&|겸))', w))
        sep = [x for x in re.split(r'\s·\s', w) if re.search(r'침실|방(?!이)|안방', x) and not re.search(r'거실|주방|욕실|드레스|트인|미닫이|벽', x)]
        if k in ok: return
        if t == 'two' and len(sep) < 2 and '투룸' not in w and not re.search(r'침실\s?2|방 2|방 둘|방 3|방2', w): bad.append(('room', k, f'투룸으로 적었는데 방 이름이 둘이 아님: {w}'))
        if t == 'half' and len(sep) >= 2: bad.append(('room', k, f'1.5룸으로 적었는데 따로 있는 방이 {len(sep)}개: {w}'))
        if t == 'one' and sep and not re.search(r'트인|원룸|스튜디오|한 칸|없음', w): bad.append(('room', k, f'원룸으로 적었는데 따로 있는 방이 있음: {w}'))
    PM = (load('data/plan_marks.json', {}) or {}).get('items') or {}
    for k, v in js('RM_PLAN').items():
        ck(k, v[0], v[1]); it = PM.get(v[2])
        if it and k not in ok:   # 같은 평면도를 창·문 때문에 따로 읽은 기록의 방 이름 수
            tot += 1; N = {re.sub(r'[\s-]', '', x) for m in it.get('m') or [] if not re.search(r'거실\s?[&/겸·↔]|[&/겸·]\s?거실', m.get('t') or '') for x in re.findall(r'(침실\s?-?\d|침실|안방|작은\s?방|큰\s?방|방\s?\d|방)(?=\s?문|→|$|\s|\()', m.get('t') or '')}
            N -= ({'침실'} if any(re.match(r'침실\d', x) for x in N) else set()) | ({'방'} if len(N) > 1 else set())
            if not {'two': len(N) >= 2, 'half': len(N) == 1, 'one': not N}.get(v[0], True): bad.append(('room', k, f'방 구조 {v[0]} 인데 평면도 표시에서 읽은 방은 {sorted(N) or "없음"} — {v[1]}'))
    for k, v in js('RM_LH').items():
        for m, q in v.items():
            if m != 'src': ck(k + '|' + m, q[0], q[1])
    return tot


def kook(bad, OK):   # KOOK_ROWS 둘째 칸 = 2025 공고(292541) · 셋째 칸 = 2026 공고(308340)
    tot = 0; ok = OK.get('kook') or {}
    for col, yr, f in ((1, 2025, 'base/sh-292541.txt'), (2, 2026, 'sh-308340.txt')):
        f = os.path.join(ROOT, 'data/notice_docs', f)
        if not os.path.exists(f): f = os.path.join(ROOT, 'data/notice_docs/base', os.path.basename(f))
        if not os.path.exists(f): continue
        D = Doc(open(f, encoding='utf-8').read())
        for n, rows in js('KOOK_ROWS').items():
            for r in rows:
                if len(r) <= col or '㎡' not in str(r[0]) or re.match(r'\s*(일반 )?없음', re.sub(r'<[^>]+>', ' ', str(r[col]))): continue
                t = re.sub(r'([\d,.]+)~([\d,.]+)만', r'\1만~\2만', re.sub(r'<[^>]+>', ' ', r[0] + ' ' + str(r[col]))); a = re.match(r'[\d.]+', r[0]).group(); W = [Doc(D.n[max(0, m.start() - 280):m.end() + 180], D.unit) for m in re.finditer(re.escape(a), D.n)]
                for q in TOK.finditer(t):
                    if q.lastgroup == 'py' or f'{n}|{q.group()}' in ok: continue
                    tot += 1
                    if q.lastgroup == 'cnt':   # 호수는 그 평형 줄의 '일반 40 …' 칸
                        x = q.group()[:-1].replace(',', '')
                        if any(re.search(r'일반(?: \d+)* ' + x + r'(?!\d)', D.n[max(0, m.start() - 130):m.start()]) for m in re.finditer(re.escape(a), D.n)): continue
                    if not (any(hit('won', q.group(), w) for w in W) if q.lastgroup == 'won' else hit(q.lastgroup, q.group(), D)): bad.append(('kook', n, f'{r[0]}: {q.group()} — {yr} 국민임대 공고문에 없음'))
    K = js('KOOK_ROWS'); fix = lambda s: re.sub(r'([\d,.]+)~([\d,.]+)만', r'\1만~\2만', re.sub(r'<[^>]+>', ' ', s))
    for p in js('PLACES'):   # 단지 카드의 한 줄(info·rank)은 그 단지 표(KOOK_ROWS)를 줄여 적은 것 → 숫자가 표에 다 있어야 함
        if p['kind'] != '국민임대' or p['name'] not in K: continue
        T = fix(' '.join(str(c) for r in K[p['name']] for c in r)); have = {q.group() for q in TOK.finditer(T)} | set(re.findall(r'(?:공가|예비|대기) \d+', T))
        for q in TOK.finditer(fix((p.get('info') or '') + ' ' + (p.get('rank') or ''))):
            if q.lastgroup not in ('won', 'cnt') and not (q.lastgroup == 'sq' and '.' in q.group()): continue
            tot += 1
            if q.group() not in have and f"{p['name']}|{q.group()}" not in ok: bad.append(('kook', p['name'], f"카드 글의 {q.group()} — 그 단지 표에 없음  «{(p.get('info') or '')[:90]}»"))
    return tot


def steps(bad, OK):   # 화면에 적어 둔 공고 일정(NOTICES)
    tot = 0
    for k, v in js('NOTICES').items():
        d0 = docof(v.get('url') or ''); ok = OK.get(k) or {}
        if not d0: continue
        D = Doc(d0)
        for st in v.get('steps') or []:
            for d in st[1:3]:
                q = iso(d)
                if not q or d in ok or st[0] == '입주' and (int(q.group(1)) % 100, int(q.group(2))) in D.ym: continue
                tot += 1
                if (int(q.group(2)), int(q.group(3))) not in D.md: bad.append(('steps', k + ' ' + v['name'], f'{st[0]} {d} — 공고문에 그 날짜가 없음'))
                elif not close(st[0], int(q.group(2)), int(q.group(3)), D): bad.append(('steps', k + ' ' + v['name'], f"{st[0]} {d} — 그 날짜 가까이에 '{st[0]}' 이라는 말이 없음"))
    return tot


def docof(url):   # 근거 주소 → 공고문 사본 글자(없으면 None)
    m = re.search(r'[?&]seq=(\d+)', url); n = re.search(r'panId=(\d+)', url); d = os.path.join(ROOT, 'data/notice_docs'); hug = sorted(f for f in os.listdir(d) if f.startswith('hug-h')) if 'khug.or.kr' in url else []
    B = os.path.join(d, 'base', f'sh-{m.group(1)}.txt') if m else ''; f = B if B and not os.path.exists(os.path.join(d, f'sh-{m.group(1)}.txt')) else os.path.join(d, f'sh-{m.group(1)}.txt' if m else f'lh-{n.group(1)}.txt' if n else hug[-1] if hug else '-'); return open(f, encoding='utf-8').read() if os.path.exists(f) else None


def words(bad, kind, who, txt, D, ok):   # 글 속 숫자(금액·면적·비율·기간·날짜·횟수)가 공고문에 있나
    n = 0; txt = re.sub(r'(\d+)~(\d+)%', r'\1%~\2%', re.sub(r'<[^>]+>', ' ', txt))
    for q in list(TOK.finditer(txt)) + list(re.finditer(r'(?P<cnt>(?<![\d.])\d+(?:회차|회|쪽(?!)|점|대|순위|주|시간))', txt)):
        k, v = q.lastgroup, q.group()
        if k == 'py': continue
        n += 1
        if v not in ok and not hit(k, v, D): bad.append((kind, who, f'{v} — 공고문에 없음  «{txt[max(0, q.start() - 45):q.end() + 25].strip()}»'))
    return n


def terms(bad, OK):
    tot = 0
    for k, v in js('TERMS').items():
        T = [x for x in (docof(u) for _, u in v.get('src') or []) if x]
        if T:
            D = Doc('\n'.join(T)); ok = (OK.get('terms') or {}).get(k) or {}
            for fld in ('term', 'max', 'renew'): tot += words(bad, 'terms', k + ' ' + fld, v.get(fld) or '', D, ok)
    return tot


def spec(bad, OK):
    tot = 0
    for n in load('data/mi_special.json', {}).get('notices') or []:
        t = docof(n['url']); key = 'sh:' + str(n['seq']); ok = OK.get(key) or {}
        if not t: continue
        D = Doc(t); T = n.get('terms') or {}
        rows = [(f, n.get(f)) for f in ('who', 'income', 'asset', 'select', 'term', 'conv', 'loan', 'op_note', 'apply_how', 'guar', 'bt_note')] + [('terms.' + f, T.get(f)) for f in ('term', 'max', 'renew')]
        for u in n.get('units') or []: rows += [(f"{u['name']} {u.get('ho')} {f}", u.get(f)) for f in ('movein', 'fac', 'mc', 'subway')]
        for f, x in rows:
            for seg in re.split(r'(?<=[)다음])\.\s| · (?![^()]*\))|(?<=\)) — ', x if isinstance(x, str) else ''):
                if not re.search(r'누리집|게시글|공고문에 없음|[○]', seg): tot += words(bad, 'spec', key + ' ' + f, re.sub(r'\(?[\d·,\s]+쪽\)?', ' ', seg), D, ok)
    return tot


def conv(bad, OK):
    tot = 0; ok = OK.get('conv') or {}; H = (load('data/happy_conv.json', {}) or {}).get('notices') or {}; P = js('PLACES'); man = lambda s: round(sum(float(a.replace(',', '')) * b for a, b in [((re.match(r'(\d+)억', s) or [0, '0'])[1], 1e8), ((re.search(r'([\d,.]+)만', s) or [0, '0'])[1], 1e4)]))
    for nk, v in H.items():
        d = docof(v['url']); D = Doc(d) if d else None
        for r in v['rows']:
            L = {float(x) for x in re.findall(r'\d+(?:\.\d+)?', r['line'].replace(',', ''))}
            for x in r['base'] + r['up'] + r['down']:
                tot += 1
                if x not in L and r['line'] not in ok: bad.append(('conv', f"행복 {nk} {r['page']}쪽", f"{x:,} — 그 줄에 없음 «{r['line'][:80]}»"))
            if D and r['line'] not in ok:   # 그 줄이 공고문에 그대로 있나(지난 공고 사본 base/)
                tot += 1
                if not re.search(r'\s+'.join(re.escape(z) for z in re.findall(r'[\d,]{4,}', r['line'])[-8:]), d): bad.append(('conv', f"행복 {nk} {r['page']}쪽", f"공고문에 그 줄이 없음 «{r['line'][:80]}»"))
        for p in P:
            if p['kind'] != '행복주택' or p.get('notice') != nk or not p.get('conv'): continue
            tot += 1; c = p['conv']; hit_ = [r for r in v['rows'] if r['up'] == c['up'] and r['down'] == c['down'] and r['page'] == c.get('pg')]
            if not any(abs(r['base'][0] * 1000 - man(p['dep'])) < 1e4 and abs(r['base'][1] - man(p['rent'])) < 1000 for r in hit_) and p['name'] not in ok: bad.append(('conv', f"{p['name']} {p['m2']}㎡", f"보증금 {p['dep']} · 월세 {p['rent']} · 전환 {c['up']}/{c['down']} 이(가) {nk} 공고문 표에 없음"))
    K = load('data/kook_conv.json', {}) or {}; d = docof(K.get('url') or ''); J = js('KOOK_CONV').get('items') or {}
    if d:
        D = Doc(d)
        for n, z in (K.get('items') or {}).items():
            for ty, v in z.items():
                for q in ('base', 'plus', 'minus'):
                    for x in (v.get(q) or {}).get('dep', []) + (v.get(q) or {}).get('rent', []):
                        tot += 1
                        if not D.money(x, 0): bad.append(('conv', f'국민임대 {n} {ty}형', f'{q} {x:,}원 — 공고문에 없음'))
                    if ((J.get(n) or {}).get(ty) or {}).get(q) not in (None, v.get(q)): bad.append(('conv', f'국민임대 {n} {ty}형', f'{q} 값이 화면(KOOK_CONV)과 data/kook_conv.json 이 다름'))
    return tot


def past(bad, OK):   # 끝난 회차의 행복주택 단지(PLACES)도 공고문 단지표와: 공가·예비·보증금·월세·전환 — 접수 중인 회차는 check_truth 가 봄
    import check_truth as T
    tot = 0; ok = OK.get('past') or {}; P = T.places()
    for r, n in (('2026 1차', '304864'), ('2026 2차', '309337')):
        f = os.path.join(ROOT, 'data/notice_docs/base', f'sh-{n}.txt')
        if not os.path.exists(f): continue
        out = []; tot += T.happy(out, open(f, encoding='utf-8').read(), r, P)[1] * 5
        bad += [('past', o['what'], o['why']) for o in out if o['what'] not in ok]
    return tot


def pick(bad, OK):   # 사진·도면 설명의 'n·m호' 가 그 건물의 그 형 호실인가
    R = {}; tot = 0; ok = OK.get('pick') or {}
    for g in (load('data/mi_round.json', {}) or {}).get('groups') or []: R.setdefault(g['addr'], {}).setdefault(g['ty'], set()).update(re.sub(r'\D', '', x).lstrip('0') for x in g['hos'])
    for a, v in ((load('data/mi_photos.json', {}) or {}).get('items') or {}).items():
        T = R.get(a)
        if not T: continue
        for x in v.get('t') or []:
            hs = [h for z in re.findall(r'((?:\d{3,4}[·,]\s?)*\d{3,4})호', x.get('c') or '') for h in re.findall(r'\d{3,4}', z)]; ty = [q for q in x.get('ty') or [] if q in T]
            if not ty: continue
            tot += len(hs) or 1; own = set().union(*(T[q] for q in ty))
            if hs and not any(h in own for h in hs) and x['u'] not in ok: bad.append(('pick', a, f"{x.get('c')} 을(를) {'·'.join(ty)}형으로 적었는데 주택목록의 그 형은 {'·'.join(sorted(own)[:12])}호"))
    return tot


def yafix(bad, OK):   # 도면에서 읽은 전용면적 ↔ 두 번째 근거(같이 적은 근거 글의 숫자 · 서울시 형 이름의 숫자 · 글자 판독) — 근거가 하나도 없으면 한 번만 읽은 값이라 걸림
    Y = load('data/ya_fix.json', {}) or {}; O = (load('data/ya_plans.json', {}) or {}).get('items') or {}; C = {c['name']: c for c in (load('data/ya.json', {}) or {}).get('complexes') or []}; tot = 0; ok = OK.get('yafix') or {}; by = {}; fl = lambda s: [round(float(x), 2) for x in re.findall(r'(?<![\d.])\d{2,3}\.\d{1,4}', s or '')]
    tyn = lambda n: [x for g in ('special', 'general') for q in ((C.get(n) or {}).get('rows') or {}).get(g) or [] for x in fl(q.get('ty'))]
    for u, v in (Y.get('plans') or {}).items():
        w = v.get('why') or ''; N = fl(w); T = tyn(v['name']); o = [round(x, 2) for x in (O.get(u) or {}).get('m2') or []]; by.setdefault(v['name'], set()).update(N + T + o + list(v.get('m2') or []))
        if v.get('how') != '확인': continue
        rg = [(float(a), float(b)) for a, b in re.findall(r'(\d{2,3}\.\d+)~(\d{2,3}\.\d+)', w)]; q = re.search(r'공급\s?(\d+\.\d+)\s?[−-]\s?공용\s?(\d+\.\d+)', w)
        for m in v.get('m2') or []:
            tot += 1
            if f"{v['name']}|{v.get('label')}" in ok or any(abs(x - m) < (.051 if round(x, 1) == x else .011) for x in N) or any(abs(x - m) < .011 for x in T + o) or any(a - .001 <= m <= b + .001 for a, b in rg): continue
            bad.append(('yafix', f"{v['name']} {v.get('label') or ''}", f'전용 {m}㎡ 로 적었는데 ' + (f'근거 글엔 {N}' if N else '두 번째 근거가 없음(한 번만 읽은 값) — 원본 그림을 다시 읽고 그 숫자를 why 에 적을 것') + f' «{w[:90]}»'))
        if q and len(v['m2']) == 1 and abs(float(q.group(1)) - float(q.group(2)) - v['m2'][0]) > .02 and f"{v['name']}|{v.get('label')}" not in ok: bad.append(('yafix', f"{v['name']} {v.get('label') or ''}", f"공급 {q.group(1)} − 공용 {q.group(2)} ≠ 전용 {v['m2'][0]}㎡"))
    for n, T in (Y.get('types') or {}).items():
        for p in (C.get(n) or {}).get('photos') or []: by.setdefault(n, set()).update(round(x, 2) for x in (O.get(p.get('u')) or {}).get('m2') or [])
        for ty, m in T.items():
            tot += 1
            if n in by and not any(abs(m - x) < .06 for x in by[n]) and f'{n}|{ty}' not in ok: bad.append(('yafix', f'{n} {ty}', f'형 면적 {m}㎡ 가 도면에서 읽은 값({sorted(by[n])[:14]})에 없음'))
    return tot


OLD = re.compile(r'예상|예정|미발표|아직|접수 끝|대비(?=\.|<|$)|만료 전|개정 때|발표 전|이르면|예고 중')
def old(bad, OK):
    h = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read(); i = h.index('<body'); b = h[i:h.index('var PLACES = ')]; b = re.sub(r'<script\b.*?</script>|<style\b.*?</style>|<!--.*?-->', ' ', b + '</script>', flags=re.S)
    b = re.sub(r'<(small|span)[^>]*data-next[^>]*>.*?</\1>', ' ', b, flags=re.S); b = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', b)); ok = OK.get('old') or {}; tot = 0
    today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).date().isoformat(); UI = ('접수 끝난 곳', '공고 예정(기관 발표)', '공고 예상(추정)', '공고 예정 등 금액')
    for m in OLD.finditer(b):
        s = b[max(0, m.start() - 60):m.end() + 12]; w = b[max(0, m.start() - 4):m.end() + 9]; tot += 1
        if any(x in w for x in UI): continue
        k = next((x for x in ok if x in s), None)
        if not k: bad.append(('old', '화면 글', f"'{m.group()}' — 언제까지 맞는 글인지 check_ok.json old 에 없음  «{s}»"))
        elif ok[k][:10] < today: bad.append(('old', '화면 글', f"날짜가 지난 글({ok[k][:10]}까지였음) — 지금 상태로 고칠 것  «{s}»"))
    import calendar
    for y, body in re.findall(r'<h3>(20\d\d)년 (?:월별 \(추정\)|실행 순서)</h3>(.*?)</(?:table|ol)>', h, re.S):   # 달마다 적은 줄 = 날짜가 지나면 저절로 빠지게 data-until 이 있어야 함
        for un, ph in re.findall(r'<(?:tr|li)(?: data-until="([\d-]*)")?>\s*(?:<td>|<b>)([^<]*?\d{1,2}월[^<]*)<', body):
            mo, da = re.findall(r'(\d{1,2})월(?:\s?(초|말)|\s?(?:\d{1,2}~)?(\d{1,2})일)?', ph)[-1][0], re.findall(r'(\d{1,2})월(?:\s?(초|말)|\s?(?:\d{1,2}~)?(\d{1,2})일)?', ph)[-1]; end = datetime.date(int(y), int(mo), int(da[2]) if da[2] else 5 if da[1] == '초' else calendar.monthrange(int(y), int(mo))[1]); tot += 1
            if not un: bad.append(('old', '달마다 적은 줄', f"'{ph.strip()}' 에 data-until(언제까지 보일지)이 없음"))
            elif not end <= datetime.date.fromisoformat(un) <= end + datetime.timedelta(days=20): bad.append(('old', '달마다 적은 줄', f"'{ph.strip()}' 의 data-until {un} 이 적은 날짜({end})와 안 맞음"))
    return tot


def fixed(h):   # 화면에 붙박이로 적은 글(스크립트·꾸밈 빼고)의 금액·면적
    b = re.sub(r'<script\b.*?</script>|<style\b.*?</style>|<!--.*?-->', ' ', h[h.index('<body'):h.index('var PLACES = ')] + '</script>', flags=re.S); b = re.sub(r'([\d,.]+)~([\d,.]+)만', r'\1만~\2만', re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', b)))
    return [(q.group(), q.lastgroup, b[max(0, q.start() - 50):q.end() + 25]) for q in TOK.finditer(b) if q.lastgroup in ('won', 'sq')]


def page(bad, OK):   # 설명 화면(자격·순위, 보증금·대출)에 적은 금액·면적 — 2026-12-30 에 220개를 공고문과 맞춰 보고 그 값을 check_ok.json page 에 적어 둠 → 그 뒤에 새로 적거나 바뀐 값은 공고문 사본 어딘가에 있어야 함
    F = fixed(open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()); ok = set((OK.get('page') or {}).get('v') or []); D = None
    for v, k, s in F:
        if v in ok: continue
        if D is None: d = os.path.join(ROOT, 'data/notice_docs'); D = [Doc(open(os.path.join(r, f), encoding='utf-8').read()) for r in (d, os.path.join(d, 'base')) if os.path.isdir(r) for f in sorted(os.listdir(r)) if f.endswith('.txt')]
        if not any(hit(k, v, x) for x in D): bad.append(('page', '설명 화면', f'{v} — 공고문 사본 어디에도 없음  «{s.strip()}»'))
    return len(F)


def loan(bad, OK):   # '내 돈까지 빌리면'의 금리·한도(index.html OWN_R·OWN_CAP·OWN_SRC) ↔ 금융감독원 보도자료 사본
    h = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read(); t = open(os.path.join(ROOT, 'data/notice_docs/base/fss-215974.txt'), encoding='utf-8').read()
    m = re.search(r"var OWN_R = ([\d.]+), OWN_CAP = (\d+), OWN_SRC = '새희망홀씨 (20\d\d)년 신규 평균 금리 · 한도 최대 ([\d,]+)만\(한 건 평균 ([\d,]+)만\)", h)
    if not m: bad.append(('loan', 'OWN_R', 'index.html 에서 금리·한도 줄을 못 찾음')); return 0
    n = lambda x: float(x.replace(',', '')); r = re.search(r"평균 금리\(%\)[^\n]*\('" + m[3][2:] + r"\) ([\d.]+)", t); c = re.search(r'최대 (\d+)천(\d)백만원 이내', t); a = re.search(r'건당 ([\d.]+)백만원', t); cap = (int(c[1]) * 1000 + int(c[2]) * 100) if c else 0
    for what, mine, src in (('금리', n(m[1]), float(r[1]) if r else None), ('한도', int(m[2]) / 1e4, cap), ('글 속 한도', n(m[4]), cap), ('한 건 평균', n(m[5]), float(a[1]) * 100 if a else None)):
        if src is None or abs(mine - src) > 1e-6: bad.append(('loan', '내 돈까지 빌리면 — ' + what, f'화면 {mine:g} · 금융감독원 {src}'))
    return 4


ALL = dict(loan=loan, page=page, kook=kook, steps=steps, terms=terms, spec=spec, conv=conv, past=past, pick=pick, yafix=yafix, old=old, note=note, date=date, unit=unit, plan=plan, py=py, built=built, room=room)


def run(which=None):
    OK = load('data/check_ok.json', {}); bad = []; cnt = {}
    for n in which or ALL: cnt[n] = ALL[n](bad, OK)
    return bad, cnt


if __name__ == '__main__':
    w = [a for a in sys.argv[1:] if a in ALL]; bad, cnt = run(w)
    for k, a, b in bad: print(f'[{k}] {a} — {b}')
    print('대조한 값', sum(cnt.values()), cnt, '| 안 맞음', len(bad)); sys.exit(1 if bad else 0)
