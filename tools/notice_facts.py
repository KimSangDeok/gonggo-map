# -*- coding: utf-8 -*-
"""공고문 사본(data/notice_docs)에서 '언제 발표·계약·입주하나, 어디서 신청하나'를 뽑아 data/sched.json 에 남김 — 단지 카드·공고 카드의 '일정'·'신청' 줄이 씀
왜: 접수일만 보여 주고 발표·계약·입주는 자료가 있는데도 카드에 안 나왔음(2026-12-28 전체 점검에서 찾음)
키: ya:NNN · sh:NNN · lh:NNN → {steps:[[이름, 시작, 끝|null, 글|null]…], apply, tel, hours, wait, src}
   날짜는 'YYYY-MM-DD' 또는 'YYYY-MM-DDTHH:MM'. 날짜가 없고 말로만 적힌 것은 [이름, null, null, '개별 연락']
손으로 고친 값: data/sched_fix.json (같은 모양) — 공고문 표가 글자로 안 풀리는 SH 공고의 계약·입주는 여기에. steps 는 이름이 같은 줄만 바꿔 끼움
사용: python tools/notice_facts.py"""
import json, os, re, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = os.path.join(ROOT, 'data'); DOC = os.path.join(D, 'notice_docs')
def load(p, d=None):
    try: return json.load(open(os.path.join(D, p), encoding='utf-8'))
    except Exception: return {} if d is None else d
RX = re.compile(r"(?:[‘'’`]?\s*(20\d{2}|\d{2})\s*\.\s*)?(\d{1,2})\s*\.\s*(\d{1,2})\s*\.?\s*(?:\(\s*[^)]{0,3}\s*\))?\s*,?\s*(?:(오전|오후)?\s*(\d{1,2})\s*(?::\s*(\d{2})|시))?")
def dates(s, base):
    """글 속 날짜들 — 연도가 빠지면 앞 날짜(없으면 공고일)의 연도, 공고일보다 60일 넘게 앞이면 연도를 잘못 적은 것으로 보고 +1"""
    out = []; y = base.year
    for m in RX.finditer(s):
        yy, mo, d = m.group(1), int(m.group(2)), int(m.group(3))
        if not (1 <= mo <= 12 and 1 <= d <= 31): continue
        if yy: y = int(yy) if len(yy) == 4 else 2000 + int(yy)
        try: dt = datetime.date(y, mo, d)
        except ValueError: continue
        if dt < base - datetime.timedelta(days=60):
            try: dt = datetime.date(y + 1, mo, d); y += 1
            except ValueError: continue
        h = m.group(5); t = ''
        if h: hh = int(h) + (12 if m.group(4) == '오후' and int(h) < 12 else 0); t = 'T%02d:%s' % (hh, m.group(6) or '00') if hh <= 24 else ''
        if t.startswith('T24'): t = 'T23:59'
        out.append((dt.isoformat() + t, m.start()))
    return out
def span(name, s, base):
    s = re.sub(r'\s+', ' ', s).strip(' :：-–')
    ds = [x[0] for x in dates(s, base)]
    if not ds:
        m = re.search(r'(추후|개별|별도|협의|상이|순차)', s); return [name, None, None, '개별 연락' if re.search(r'개별|추후|순차', s) else '집마다 다름(공고문)'] if m else None
    if re.match(r'^~', s): return [name, None, ds[0], None]   # '~ 12.31' = 그날까지
    if len(ds) == 1:
        m = re.search(r'~\s*(\d{1,2}):(\d{2})', s)
        if m and 'T' in ds[0]: return [name, ds[0], ds[0][:10] + 'T%02d:%s' % (int(m.group(1)) % 24 if int(m.group(1)) < 24 else 23, m.group(2) if int(m.group(1)) < 24 else '59'), None]
        return [name, ds[0], None, '부터(협의)' if re.search(r'~\s*협의', s) else None]
    a, b = ds[0], ds[1]
    if b[:10] < a[:10]:   # 끝 날짜의 연도를 잘못 적은 공고문('2026.12.18 ~ 2007.12.20')
        b2 = a[:4] + b[4:]; b = b2 if b2[:10] >= a[:10] else None
    return [name, a, b, None]
def ya(t, base):
    a = t.find('== 게시글 본문'); b = t.find('== 첨부', a); body = re.sub(r'\s+', ' ', t[a:b if b > 0 else None]); pdf = t[b:] if b > 0 else ''
    kv = [(re.sub(r'\s', '', k), v.strip()) for k, v in re.findall(r'■\s*([^:：■\[\]]{2,40}?)\s*[:：]\s*(.*?)(?=■|\[|$)', body)]
    st = []; o = {}
    for k, v in kv:
        if k == '청약신청': x = span('접수', v, base)
        elif re.match(r'서류심사(대상자)?발표|서류심사대상자', k): x = span('당첨(서류대상) 발표', v, base)
        elif k.startswith('당첨자발표'): x = span('당첨 발표', v, base)
        elif re.match(r'서류(사본)?제출', k): x = span('서류 제출', v, base)
        elif k.startswith('계약'): x = span('계약', v, base)
        elif k.startswith('청약신청페이지'):
            m = re.search(r'https?://[^\s<>"]+', v); x = None
            if m: o['apply'] = m.group(0).rstrip('.,)')
        elif k.startswith('문의전화'): m = re.search(r'0\d{1,2}[-)\s]?\d{3,4}-?\d{4}|1\d{3}-\d{4}', v); x = None; o['tel'] = m.group(0) if m else ''
        elif k.startswith('운영시간'): o['hours'] = re.sub(r'\s+', ' ', v)[:60]; x = None
        else: x = None
        if x: st.append(x)
    m = re.search(r'입주\s*지정\s*기간\s*[:：]\s*([^\n]{4,110})', pdf) or re.search(r'입주\s*(?:예정일|가능일|시작일|개시일)\s*[:：]\s*([^\n]{4,90})', pdf)
    if m:
        x = span('입주', m.group(1), base)
        if x: st.append([x[0], x[1] and x[1][:10], x[2] and x[2][:10], x[3]])
    st = [s if s[0] == '접수' or '발표' in s[0] else [s[0], s[1] and s[1][:10], (s[2] and s[2][:10]) if (s[2] or '')[:10] != (s[1] or '')[:10] else None, s[3]] for s in st]
    P = re.sub(r'\s+', ' ', pdf); m = re.search(r'보증보험 ?가입 ?기간 ?: ?\d{4}\. ?\d{2}\. ?\d{2}\.? ?~ ?(\d{4})\. ?(\d{2})\. ?(\d{2})', P)
    if re.search(r'일부 ?보증', P): o['guar'] = '집마다 다름 — 일부만 보증하는 집이 있어 공고문 표 확인'
    elif re.search(r'전부 ?보증', P): o['guar'] = '가입됨(보증금 전부 보증)' + (' · %s.%s.%s까지, 그 전에 갱신' % m.groups() if m else '')
    m = re.search(r'예비자의\s*유효기간은\s*(\d+)\s*개월', re.sub(r'\s+', ' ', pdf)); 
    if m: o['wait'] = '예비 순번은 ' + m.group(1) + '개월까지'
    o['steps'] = st; return o
def sh(t, n, base):
    o = {'steps': [[x[0].replace('서류심사대상자 발표', '서류대상 발표').replace('당첨자 발표', '당첨 발표'), x[1], x[2] if len(x) > 2 else None, None] for x in (n.get('steps') or []) if x[0] != '공고']}
    ap = n.get('apt')
    if ap: 
        for s in o['steps']:
            if s[0] == '접수': s[1], s[2] = ap[0], ap[1]
    T = re.sub(r'\s+', ' ', t)
    m = re.search(r'재\s?공급\s?단지의\s?입주\(예정\)일은\s?(\d{4})년\s?(\d{1,2})월\s?이후', T)
    if m: o['steps'].append(['입주', None, None, '%s년 %s월 이후' % (m.group(1), m.group(2))])
    # 청년안심주택(공공임대) 공고문: '■ 입주예정 : A ~ B' · '10 계약 및 입주' 다음 첫 날짜 두 개 (2026-12-28 3차)
    have = lambda k: any(x[0] == k for x in o['steps'])
    m = re.search(r'■ ?입주예정 ?: ?([^■]{10,60}?\d{4}\. ?\d{1,2}\. ?\d{1,2}\.[^■]{0,6})', T)
    if m and not have('입주'):
        x = span('입주', m.group(1), base)
        if x: o['steps'].append(x)
    i = T.rfind('10 계약 및 입주'); m = i > 0 and re.search(r'일 ?시 ?(\d{4}\. ?\d{1,2}\. ?\d{1,2}\.[^~]{0,14}~ ?\d{4}\. ?\d{1,2}\. ?\d{1,2}\.)', T[i:i + 900])
    if m and not have('계약'):
        x = span('계약', m.group(1), base)
        if x: o['steps'].append([x[0], x[1] and x[1][:10], x[2] and x[2][:10], x[3]])
    if re.search(r'1 ?세대 ?1 ?주택\(실\)만 ?신청 ?가능하며, ?중복 ?신청할 ?경우 ?전부 ?무효', T): o['how'] = '인터넷·모바일로만 · 1세대 1주택만(두 곳 넣으면 전부 무효)'
    m = re.search(r'예비입주자\s?유효기간은\s?당첨자\s?발표일로부터\s?(\d+)개월\((\d{4})\.(\d{2})\.(\d{2})\.?까지\)', T)
    if m: o['wait'] = '빈집이 나면 예비 순번대로 · 순번은 %s.%s.%s까지' % (m.group(2), m.group(3), m.group(4))
    return o
def lh(it):
    sc = it.get('sched') or {}; o = {'steps': []}
    for a, b in (('접수', '접수'), ('서류대상자 발표', '서류대상 발표'), ('서류 접수', '서류 제출'), ('당첨자 발표', '당첨 발표')):
        v = sc.get(a) or ([None, it.get('deadline')] if a == '접수' and it.get('deadline') else None)
        if v and not str(v[0] or '').startswith('9999'): o['steps'].append([b, v[0], v[1] if len(v) > 1 else None, None])
    if re.search(r'예비', it.get('title') or ''): o['wait'] = '예비입주자 모집 — 빈집이 나면 순번대로'
    return o
def main():
    idx = load('notice_docs/index.json'); idx = idx.get('items', idx); nt = {x['seq']: x for x in load('notices.json').get('items', [])}; fix = load('sched_fix.json').get('items', {}); LH = {str(x.get('panId')): x for x in load('lh.json').get('items', [])}; out = {}
    keys = set(k for k in idx if re.match(r'^(ya|sh|lh):', k)) | set('sh:' + s for s in nt) | set('lh:' + s for s in LH) | set(fix)
    for k in sorted(keys):
        src, no = k.split(':', 1); p = os.path.join(DOC, '%s-%s.txt' % (src, no)); t = open(p, encoding='utf-8').read() if os.path.exists(p) else ''
        m = re.search(r'게시\s*(\d{4}-\d{2}-\d{2})', t[:900]); base = datetime.date.fromisoformat(m.group(1)) if m else datetime.date.today()
        if src == 'ya' and t: o = ya(t, base)
        elif src == 'sh' and (t or no in nt): o = sh(t, nt.get(no, {}), base)
        elif src == 'lh' and no in LH: o = lh(LH[no])
        else: o = {'steps': []}
        f = fix.get(k)
        if f:
            for s in f.get('steps', []):
                i = next((i for i, x in enumerate(o['steps']) if x[0] == s[0]), None)
                if i is None: o['steps'].append(s)
                else: o['steps'][i] = s
            o.update({a: b for a, b in f.items() if a != 'steps'})
        if o['steps'] or o.get('apply'): out[k] = {a: b for a, b in o.items() if b}
    ORD = ['접수', '서류대상 발표', '당첨(서류대상) 발표', '서류 제출', '당첨 발표', '대상자 발표', '주택 열람', '계약', '입주']
    for o in out.values(): (o.get('steps') or []).sort(key=lambda s: ORD.index(s[0]) if s[0] in ORD else 50)
    kst = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
    old = load('sched.json')
    if old.get('items') == out: print('바뀐 것 없음', len(out)); return
    json.dump({'updated': kst.strftime('%Y-%m-%d %H:%M KST'), 'items': out}, open(os.path.join(D, 'sched.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1); print('일정', len(out), '공고')
if __name__ == '__main__': main()
