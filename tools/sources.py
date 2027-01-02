# -*- coding: utf-8 -*-
"""공고·단지 데이터 수집기 (GitHub Actions에서 실행). 개인정보 없음.
소스: SH 인터넷청약 공고 게시판, LH 청약플러스 공고 목록, SH 주택정보(houseinfo), K-apt 공동주택관리정보시스템."""
import os, re, json, datetime, time
import requests
from bs4 import BeautifulSoup

UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36 gonggo-map/1.0',
      'Accept-Language': 'ko-KR,ko;q=0.9,en;q=0.5'}
S = requests.Session(); S.headers.update(UA)
LOG = []
SEEN = {'sh': [], 'lh': [], 'ya': [], 'hug': [], 'ah': []}   # 목록에서 본 글 번호(거르기 전) — update_notices.py 가 data/notices.json 'list_ids'로 남기고, check_new.py(5분마다)가 새 글인지 비교
def _seen(k, v):
    v = str(v or '')
    if v and v not in SEEN[k]: SEEN[k].append(v)
def log(*a):
    msg = ' '.join(str(x) for x in a); LOG.append(msg); print(msg, flush=True)

# ---------------- SH 공고 게시판 ----------------
SH_BASE = 'https://www.i-sh.co.kr/app/lay2/program/S1T294C295/www/brd/m_241/'
SH_LIST = SH_BASE + 'list.do'
SH_VIEW = SH_BASE + 'view.do?multi_itm_seqs=1%2C2%2C4%2C8%2C16%2C32%2C64%2C128%2C256&seq={seq}'
KEY = re.compile(r'(행복주택|국민임대|통합공공임대|장기전세|청년안심|매입임대|전세임대|재개발임대|영구임대)')
# ---------------- 모집공고 고르기 — 유형으로 골라내지 않음 ----------------
# 2026-12-25 사용자 "21일에 나온걸 왜 안말하냐고" · "또 니 멋대로 판단한거 다말해": 장기전세·장기안심·일반 매입임대·사회주택 등을 유형째 빼고 말도 안 해서 접수를 놓침
# → 집을 빌려주는 모집글이면 전부 잡고(is_recruit), 신청 대상이 아닌 공고만 drop_reason() 으로 이유를 붙여 '알리지 않은 공고'(data/alerts.json · 공고 탭 맨 아래)에 남김. 말없이 버리는 글은 없음
RECRUIT = re.compile(r'모집|특별\s*공급|우선\s*공급|(?:주택|임대)\s*공급\s*공고')
AFTER = re.compile(r'발표|결과|명단|경쟁률|접수증|접수\s*마감|재계약|안내문|입주\s*안내|계약\s*안내|종료\s*안내|연기\s*안내|서류\s*제출|추가\s*서류|일정\s*변경|주택정보\s*추가|동호\s*배정|설명회|사전\s*점검')   # 모집이 끝난 뒤의 글
NOT_HOME = re.compile(r'상가|채용|용지|돌보미|매력일자리|인턴|근생|근린생활|오피스|업무시설|매각|매입\s*공고|안전\s*점검|입찰|보상|감정평가|용역|참여자|대체인력|어린이집|임차인\s*모집|운영기관\s*모집|운영사업자|시공사|협력업체')   # 집이 아닌 모집
OFFICE = re.compile(r'준공인가|사용검사|사용승인|홈페이지|전산작업|시스템|청렴|컨설팅|휴무|사무실\s*이전|찾아오시는|생활\s*수칙|생활백서|당첨자\s*게시|주택공개|집들이|입퇴거|전세자금보증|대출|분양가격|수용재결|지적확정|관리비|처리기준|매도\s*관련|타당성|설계공모|보고서|정비사업|복지제도|현물보상')   # 기관 살림 글
def is_recruit(title):
    t = title or ''
    return bool(RECRUIT.search(t)) and not AFTER.search(t) and not NOT_HOME.search(t)
def unknown_post(title):
    """모집글도 아니고, 모집 뒤 글·집 아닌 글·기관 살림 글도 아닌 것 = 처음 보는 종류 → 버리지 않고 '모르는 글'(k=ask)로 올려 Claude 가 읽음. 2026-08-25~12-25 SH 글 340개에선 1건(신내4 이주대책 변경공고)"""
    t = title or ''
    return bool(t) and not is_recruit(t) and not any(rx.search(t) for rx in (AFTER, NOT_HOME, OFFICE))
# 신청 대상이 아닌 공고 — 이유는 공고문에서 확인한 신청자격(2026-12-25: 미리내집·희망하우징·신내의료안심·영구임대·도전숙·자립준비청년·신혼희망타운 공고문). (제목 무늬, 이유, '청년'이 제목에 같이 있어도 빼는지)
DROPS = [
    (r'분양주택|공공\s*분양|뉴\s*:?\s*홈', '분양(사는 집) — 빌리는 공고가 아님', True),
    (r'여성\s*전용|여성\s*안심', '여성 전용', True),
    (r'자립준비청년|보호종료', '자립준비청년(보호시설 퇴소) 대상', True),
    (r'장기전세주택\s*2|장기전세\s*2(?!\d)|미리\s*내\s*집', '신혼부부 대상(미리내집)', True),
    (r'도전숙|창업', '창업자·지정 업종 종사자 대상', True),
    (r'철거민|이주대책', '철거민 대상', True),
    (r'희망하우징|공공기숙사|대학생', '대학(원) 재학생 대상', False),
    (r'다자녀', '다자녀 가구 대상', False),
    (r'육아|신생아(?!.*청년)|신혼', '신혼부부·아이 있는 가구 대상', False),
    (r'의료안심', '의료 필요자·만 50~64세 대상', False),
    (r'고령자|어르신|노인|실버', '고령자 대상', False),
    (r'장애인', '장애인 대상', False),
    (r'영구임대', '수급자·장애인·국가유공자 등 대상(일반공급 1순위만 모집)', False),
    (r'한부모', '한부모 가족 대상', False),
    (r'지원주택|노숙|쪽방|주거취약|비주택|긴급', '주거취약계층·돌봄 필요자 대상', False),
    (r'국가유공자|보훈|북한이탈', '국가유공자 등 대상', False),
    (r'예술인|연극인', '예술인 대상', False),
    (r'종사자', '지정 업종 종사자 대상', False)]
DROPS = [(re.compile(a), b, c) for a, b, c in DROPS]
OPEN = re.compile(r'공실|빈집|미임대|(?:자격|기준|요건|조건|대상)\s*완화|완화\s*(?:모집|공급)|소득\s*[·ㆍ‧,/]?\s*자산[^)\]]{0,8}(?:무관|미적용|없이|안\s*보|배제|폐지)|누구나')   # 2027년 1월부터: 3개월 넘게 빈 공공임대는 소득·자산을 안 보고, 신혼부부·고령자용 빈집도 청년이 신청(국토부 2026.12.23) → 제목에 '신혼'이 있어도 안 뺌
def drop_reason(title):
    """신청 대상이 아니면 이유, 신청할 수 있거나 모르면 ''(모르면 빼지 않고 알림)"""
    t = title or ''; youth = '청년' in t or bool(OPEN.search(t))
    for rx, why, always in DROPS:
        if rx.search(t) and (always or not youth): return why
    return ''
CATS = [(r'장기전세', '장기전세'), (r'장기안심', '장기안심주택'), (r'행복주택', '행복주택'), (r'국민임대', '국민임대'), (r'통합공공임대', '통합공공임대'), (r'영구임대', '영구임대'), (r'재개발\s*임대', '재개발임대'),
        (r'청년안심', '청년안심'), (r'든든전세', '든든전세'), (r'전세임대', '전세임대'), (r'매입임대|미리\s*내\s*집', '매입임대'), (r'사회주택', '사회주택'), (r'협동조합주택|협동조합\s*주택', '협동조합주택'),
        (r'도시형생활주택|원룸|도시마을', '도시형생활주택'), (r'희망하우징|기숙사|의료안심|지원주택|도전숙|맞춤형', '맞춤형주택')]
def cat_of(title):
    return next((c for rx, c in CATS if re.search(rx, title or '')), '기타')

PREV_SH = set()   # 지난 전체 수집이 본 SH 글 번호(update_notices.py 가 넣음)
def sh_list(pages=3, most=12):
    rows = []
    for page in range(1, most + 1):
        if page > pages and (not PREV_SH or any(x['seq'] in PREV_SH for x in rows)): break   # 3쪽을 다 봤는데 지난번 글이 안 나오면(수집이 며칠 멈췄던 때) 나올 때까지 더 봄
        r = S.get(SH_LIST, params={'page': page}, timeout=40); r.raise_for_status()
        soup = BeautifulSoup(r.text, 'html.parser')
        got = 0
        for tr in soup.find_all('tr'):
            a = None
            for cand in tr.find_all('a'):
                oc = (cand.get('onclick') or '') + ' ' + (cand.get('href') or '')
                if 'getDetailView' in oc or 'seq=' in oc: a = cand; break
            if not a: continue
            oc = (a.get('onclick') or '') + ' ' + (a.get('href') or '')
            m = re.search(r"getDetailView\('?(\d+)'?\)", oc) or re.search(r'seq=(\d+)', oc)
            if not m: continue
            tds = [td.get_text(' ', strip=True) for td in tr.find_all('td')]
            date = next((x for x in tds if re.fullmatch(r'\d{4}[-.]\d{2}[-.]\d{2}', x)), None)
            title = ' '.join(a.get_text(' ', strip=True).split())
            title = re.sub(r'^\[?\s*NEW\s*\]?\s*', '', title, flags=re.I)
            rows.append({'seq': m.group(1), 'title': title, 'date': (date or '').replace('.', '-')}); got += 1; _seen('sh', m.group(1))
        log(f'SH list page {page}: {got} rows')
        if got == 0:
            first = soup.find('table'); log('SH list sample:', (first.prettify()[:1500] if first else r.text[:800]))
            break
    seen = set(); out = []
    for x in rows:
        if x['seq'] in seen: continue
        seen.add(x['seq']); out.append(x)
    return out

DATE = re.compile(r'(\d{4})\s*(?:[.\-/]|년)\s*(\d{1,2})\s*(?:[.\-/]|월)\s*(\d{1,2})')   # 2026. 12. 17 · 2026-12-17 · 2026년 12월 17일
PART = re.compile(r'(?<!\d)(\d{1,2})\s*[.\-/]\s*(\d{1,2})(?!\d)')
def _iso(y, m, d): return f'{int(y):04d}-{int(m):02d}-{int(d):02d}'

def extract_steps(text):
    """공고 페이지 본문(텍스트)에서 일정 추출. 라벨 뒤 같은 항목(■/○ 글머리표 전까지) 안의 날짜를 읽는다."""
    labels = [('공고', [r'모집\s*공고\s*일', r'모집\s*공고\s*[(:：]', r'공고\s*일\s*[:：]']), ('접수', [r'인터넷\s*(?:접수|청약\s*신청)', r'접\s*수\s*기\s*간', r'신청\s*(?:접수\s*)?기간', r'모집\s*신청일', r'접수\s*일']),
              ('서류심사대상자 발표', [r'서류\s*심사\s*대상자\s*발표']), ('서류 제출', [r'서류\s*제출\s*기간', r'서류\s*제출']),
              ('당첨자 발표', [r'당첨자\s*발표']), ('계약', [r'계약\s*체결\s*기간', r'계약\s*기간', r'계약\s*체결']), ('입주', [r'입주\s*예정\s*(시기|일)', r'입주\s*(시기|일)'])]
    steps = []
    RANGE = re.compile(r'(\d{4})\s*\.\s*(\d{1,2})\s*\.\s*(\d{1,2})\.?\s*(?:\([^)]{1,3}\))?\s*(?:\d{1,2}:\d{2})?\s*[~∼]\s*(\d{4})\s*\.\s*(\d{1,2})\s*\.\s*(\d{1,2})')
    def internet_range():
        for m in RANGE.finditer(text):
            ctx = text[max(0, m.start() - 60): m.start()] + ' ' + text[m.end(): m.end() + 90]
            if '인터넷' in ctx and '방문' not in text[m.end(): m.end() + 40]:
                return [_iso(*m.groups()[:3]), _iso(*m.groups()[3:])]
        return None
    for name, pats in labels:
        got = None
        if name == '접수':
            ir = internet_range()
            if ir: got = ['접수'] + ir
        for pat in ([] if got else pats):
            for m in re.finditer(pat, text):
                seg = text[m.end(): m.end() + 160]
                seg = re.split(r'[■●◎○□▶※]|\n\s*\n', seg)[0]
                full = DATE.findall(seg)
                if not full: continue
                start = _iso(*full[0]); end = None
                parts = re.split(r'[~∼]', seg, 1)
                if len(parts) == 2:
                    f2 = DATE.search(parts[1]); p2 = PART.search(parts[1])
                    if p2 and (not f2 or p2.start() < f2.start()): end = _iso(full[0][0], *p2.groups())
                    elif f2: end = _iso(*f2.groups())
                got = [name, start] + ([end] if end and end != start else [])
                break
            if got: break
        if got: steps.append(got)
    return steps

def apply_times(text, steps):
    """'인터넷 접수: 2027. 1. 11.(월) 10:00 ~ 1. 13.(수) 17:00' → ['2027-01-11T10:00', '2027-01-13T17:00'] — 시각까지 적힌 때만.
    날짜만 쓰면 마지막 날 17시에 끝난 공고가 자정까지 '접수 중'으로 나옴(2026-12-27 전체 대조)"""
    ap = next((s for s in steps if s[0] == '접수'), None)
    if not ap: return None
    t = re.sub(r'\s*([.():~∼])\s*', r'\1', re.sub(r'\s+', ' ', text))
    a, b = ap[1], (ap[2] if len(ap) > 2 else ap[1]); C = r'(\d{1,2})(?::(\d{2})|시)'
    day = lambda s: rf'0?{int(s[5:7])}\.0?{int(s[8:10])}\.?(?:\([^)]*\))?\s*'
    m = re.search(day(a) + C + r'\s*[~∼]\s*' + (rf'(?:20\d\d\.)?{day(b)}' if b != a else rf'(?:(?:20\d\d\.)?{day(b)})?') + C, t)
    return [f'{a}T{int(m[1]):02d}:{m[2] or "00"}', f'{b}T{int(m[3]):02d}:{m[4] or "00"}'] if m else None

def sh_view(seq):
    r = S.get(SH_VIEW.format(seq=seq), timeout=40); r.raise_for_status()
    soup = BeautifulSoup(r.text, 'html.parser')
    for s in soup(['script', 'style']): s.decompose()
    cont = soup.select_one('td.cont') or soup.select_one('.bbs_view, .board_view, .view_cont') or soup.body
    text = cont.get_text('\n', strip=True)
    files = re.findall(r'"oriFileNm"\s*:\s*"([^"]+)"', r.text)
    steps = extract_steps(text)
    return {'steps': steps, 'apt': apply_times(text, steps), 'files': files, 'excerpt': text[:1200]}

def sh_notices(known_seqs):
    rows = sh_list()
    items = []
    for x in rows:
        is_notice = is_recruit(x['title']); ask = unknown_post(x['title'])
        if not is_notice and not ask and not KEY.search(x['title']): continue
        it = dict(x); it['kind'] = '공고' if is_notice else ('모름' if ask else '안내'); it['url'] = SH_VIEW.format(seq=x['seq'])
        if ask: it['cat'] = '기타'; items.append(it); continue
        it['cat'] = cat_of(x['title']) if is_notice else KEY.search(x['title']).group(1)
        why = drop_reason(x['title']) if is_notice else ''
        if why: it['drop'] = why   # 신청 대상이 아님 → 알리지 않은 공고 목록에 이유와 함께
        if is_notice or x['seq'] in known_seqs:
            try:
                v = sh_view(x['seq']); it.update(v); time.sleep(0.7)
            except Exception as e:
                log('SH view fail', x['seq'], e)
        items.append(it)
    # 기존 공고(지도에 반영된 것)는 목록에 안 보여도 일정 갱신
    for seq in known_seqs:
        if any(i['seq'] == seq for i in items): continue
        try:
            v = sh_view(seq); items.append({'seq': seq, 'title': '', 'date': '', 'kind': '공고', 'url': SH_VIEW.format(seq=seq), **v}); time.sleep(0.7)
        except Exception as e:
            log('SH known view fail', seq, e)
    return items

# ---------------- LH 청약플러스 ----------------
LH_LIST = 'https://apply.lh.or.kr/lhapply/apply/wt/wrtanc/selectWrtancList.do'
LH_INFO = 'https://apply.lh.or.kr/lhapply/apply/wt/wrtanc/selectWrtancInfo.do'
OTHER_REGION = re.compile(r'경기|인천|부산|대구|대전|광주|울산|세종|강원|충북|충남|충청|전북|전남|전라|경북|경남|경상|제주')
def lh_seoul(x):   # LH 는 서울 공고도 지역을 '전국'으로 올림(2026-11-24 [서울지역본부] 일반 매입임대 — 지역 '서울'만 읽어서 놓침)
    reg, ti = x.get('region') or '', x.get('title') or ''
    if '서울' in reg or '서울' in ti or '수도권' in reg or '수도권' in ti: return True   # '수도권' = 서울이 들어 있을 수 있음(2027-01-01 — LH 빈집 모집을 수도권으로 묶어 올릴 수 있어서)
    return reg in ('', '전국') and not OTHER_REGION.search(ti)
def lh_drop(x):   # 신청 대상이 아닌 LH 공고의 이유('' = 알림) — 2026-10-26 유형 셋만, 12-13 '청년'만 받던 것을 없앰(2026-12-25)
    ty, ti = x.get('type') or '', x.get('title') or ''
    if '신혼희망' in ty: return '신혼부부·한부모 가족 대상(신혼희망타운)'
    return drop_reason(ti + ' ' + ty)
def lh_home(x):   # 집을 빌려주는 공고인지(어린이집·운영기관 모집 등은 아님)
    return not NOT_HOME.search((x.get('title') or '') + ' ' + (x.get('type') or ''))
def lh_pics(html, comps):
    """LH 공고 상세 페이지에 든 단지 그림을 단지(comps)에 붙임 — 2026-12-28: 카드에 '평면도는 팸플릿 PDF 에만 있음'이라고 적어 뒀는데, 페이지에 형마다 평면도가 있었음(방 구조도 LH 가 글로 적어 둠).
    pl = 형마다 평면도 [{ty 주택형(표와 같은 글자), id 그림 번호, id3 투시도, d LH 가 적은 설명}] · im = 조감도·전경·배치도 [{k, id}] (지역 지도·교통망·동호배치도는 뺌)"""
    m = re.search(r"^\s*var wrtancFloorplan\s*=\s*JSON\.parse\('(.*)'\);", html, re.M); sn = {}
    if m:
        try: J = json.loads(m.group(1).replace("\\'", "'").replace('\\\\', '\\'), strict=False)
        except Exception as e: log('LH 평면도 목록 못 읽음', repr(e)); J = []
        for i, g in enumerate(J if len(J) == len(comps) else []):   # 단지 탭과 같은 순서
            pl = [{'ty': (x.get('htyNna') or '').strip(), 'id': str(x['cmnAhflSn']), 'id3': str(x['persCmnAhflSn']) if x.get('persCmnAhflSn') else '', 'd': re.sub(r'\s+', ' ', x.get('imgAhflDesc') or '').strip()} for x in g if x.get('cmnAhflSn')]
            if pl: comps[i]['pl'] = pl
            if g and g[0].get('sn') is not None: sn[str(g[0]['sn'])] = i
    im = {}
    for a, k, c, nm in re.findall(r'list\.push\("\{cmnAhflSn=(\d+), sbdLgoNo=\w*, sn=(\d+), lsSplInfUplFlDsCd=(\d+),.*?lsSplInfUplFlDsCdNm=([^,}]*)', html):
        L = im.setdefault(k, [])
        if c in ('05', '11', '06') and a not in [x['id'] for x in L]: L.append({'k': nm.strip(), 'id': a})
    ks = list(im)   # 평면도가 없는 단지는 나온 순서로
    for i, c in enumerate(comps):
        k = next((k for k, j in sn.items() if j == i and k in im), ks[i] if len(ks) == len(comps) else None)   # 평면도와 그림의 묶음 번호가 다른 단지도 있음(서울삼전)
        if k and im.get(k) and not any(im[k] is o.get('im') for o in comps): c['im'] = im[k]
LH_DROPPED = []   # 신청 대상이 아니라 뺀 서울 공고(이유 포함) — update_notices.py 가 data/lh.json 'dropped' 로 남김
def lh_detail(url):
    """LH 공고 상세 페이지: 단지별 소재지·좌표(var lat_N/lng_N)·세대수·주택형 표·공급일정."""
    r = S.get(url, timeout=60, headers={'Referer': LH_LIST + '?mi=1026'}); r.raise_for_status()
    html = r.text
    lat = dict(re.findall(r'var\s+lat_(\d+)\s*=\s*"([\d.]+)"', html)); lng = dict(re.findall(r'var\s+lng_(\d+)\s*=\s*"([\d.]+)"', html))
    soup = BeautifulSoup(html, 'html.parser')
    comps = []
    for div in soup.select('div[id^=wrtancSbdTab]'):
        idx = div.get('id', '').replace('wrtancSbdTab', '')
        h4 = div.select_one('h4.tit2'); name = h4.get_text(' ', strip=True) if h4 else ''
        info = {}
        for li in div.select('ul.list_st1 li'):
            txt = li.get_text(' ', strip=True)
            if ':' in txt:
                k, v = txt.split(':', 1); info[k.strip()] = v.strip()
        rows = []
        tbl = div.select_one('table')
        if tbl:
            for tr in tbl.select('tbody tr'):
                th = tr.find('th'); tds = tr.find_all('td')
                def cell(td):
                    d = td.find('div'); return (d.get_text(' ', strip=True) if d else td.get_text(' ', strip=True))
                vals = [cell(td) for td in tds]
                if th and len(vals) >= 5:
                    rows.append({'ty': th.get_text(' ', strip=True), 'm2': vals[0], 'n': vals[1], 'dep': vals[2], 'rent': vals[3], 'net': vals[4]})
        comps.append({'name': name, 'addr': info.get('소재지', ''), 'm2': info.get('전용면적(㎡)', ''), 'hh': info.get('총 세대수', ''), 'heat': info.get('난방방식', ''),
                      'movein': info.get('입주예정월', ''), 'lat': float(lat[idx]) if idx in lat else None, 'lng': float(lng[idx]) if idx in lng else None, 'rows': rows})
    try: lh_pics(html, comps)
    except Exception as e: log('LH 단지 그림 fail', url, repr(e))
    text = soup.get_text('\n', strip=True)
    sched = {}
    # '(?<!서류)': 매입임대 페이지엔 '접수기간' 없이 '서류접수기간'만 있어 그걸 접수로 잡던 것 막음(2026-12-14)
    for key, pat in [('접수', r'(?<!서류)접수기간\s*:\s*(\d{4}\.\d{2}\.\d{2})\s*~\s*(\d{4}\.\d{2}\.\d{2})'), ('서류대상자 발표', r'서류제출대상자\s*발표일\s*:\s*(\d{4}\.\d{2}\.\d{2})'),
                     ('서류 접수', r'서류접수기간\s*:\s*(\d{4}\.\d{2}\.\d{2})\s*~\s*(\d{4}\.\d{2}\.\d{2})'), ('당첨자 발표', r'당첨자발표일\s*:\s*(\d{4}\.\d{2}\.\d{2})')]:
        m = re.search(pat, text)
        if m: sched[key] = [g.replace('.', '-') for g in m.groups()]
    if '접수' not in sched:   # 매입임대 등: '청약신청기간'·'신청기간' 표기
        m = re.search(r'(?:청약)?신청기간\s*:\s*(\d{4}\.\d{2}\.\d{2})[^~\n]{0,12}~\s*(\d{4}\.\d{2}\.\d{2})', text)
        if m: sched['접수'] = [g.replace('.', '-') for g in m.groups()]
    out = {'complexes': comps, 'sched': sched}
    if not comps:   # 매입임대: 단지 표·좌표가 페이지에 없고 첨부 엑셀 '공급주택목록'에만 집마다 주소·전용·방수·임대조건이 있음(2026-12-14 "필터 통과라면서 누르면 안 나와")
        for a in soup.select('a[href*="fileDownLoad"]'):
            m = re.search(r"fileDownLoad\('(\d+)'\)", a.get('href') or ''); nm = a.get_text(' ', strip=True)
            if not m or not nm.lower().endswith('.xlsx') or not re.search(r'주택목록|주택내역|공급주택|주택리스트', nm): continue
            try:
                rr = S.get(LH_FILE + m.group(1), timeout=120, headers={'Referer': url}); rr.raise_for_status()
                out['houses'] = lh_houses_xlsx(rr.content); out['houses_src'] = nm
            except Exception as e:
                log('LH 주택목록 fail', nm, repr(e))
            break
        if out.get('houses'):   # 2026-12-14 "공고에 홍보물 있는데 왜 사진 안 해놨어" — 모집단위마다 좌표·홍보물(호실사진·평면도 PDF)·신청건수
            units = lh_units(html, url); out['units'] = units
            # 주소 뒤에 붙는 꼬리(건물명·지번·'B동')가 목록과 모집단위 쪽이 서로 달라서 '(' 앞 도로명+건물번호로 맞춤 (2026-12-14: 193호 중 70호가 안 맞았음)
            norm = lambda a: re.sub(r'\s+', '', (a or '').split('(')[0])
            pt, fl = {}, {}
            for u in units:
                for x in u['pts']: pt.setdefault(norm(x['adr']), (x, u['code']))
                for f in u['files']:
                    k = norm(f['adr'])
                    if f['sn'] not in fl.setdefault(k, []): fl[k].append(f['sn'])
            for h in out['houses']:
                k = norm(h['addr'])
                if k in pt: h['lat'], h['lng'], h['unit'] = pt[k][0]['lat'], pt[k][0]['lng'], pt[k][1]
                if k in fl: h['promo'] = fl[k]
            # 집주인임대(2026-12-30 처음): 건물 사진·위치도가 모집단위가 아니라 공고 첨부로 붙음 — '2.서대문구홍은동_주택사진및위치도.pdf' 처럼 파일 이름의 구·동으로 그 동 집에
            for a in soup.select('a[href*="fileDownLoad"]'):
                m = re.search(r"fileDownLoad\('(\d+)'\)", a.get('href') or ''); nm = a.get_text(' ', strip=True); q = re.search(r'([가-힣]+구)\s*([가-힣0-9]+동)[^가-힣]*주택\s*사진', nm)
                if not m or not q or not nm.lower().endswith('.pdf') or any(f['sn'] == m.group(1) for f in out.get('files') or []): continue
                out.setdefault('files', []).append({'sn': m.group(1), 'kind': '공고 첨부', 'name': nm})
                for h in out['houses']:
                    if h['gu'] == q.group(1) and re.search(r'\(' + re.escape(q.group(2)) + r'\)', h['addr']): h.setdefault('promo', []).append(m.group(1))
            try:   # 페이지에 좌표가 없는 집은 네이버 주소 검색으로 구해 둔 좌표(data/hug_geo.json — tools/hug_geo.js)
                geo = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'hug_geo.json'), encoding='utf-8')).get('items') or {}
                for h in out['houses']:
                    g = geo.get(re.sub(r'\s*\(.*$', '', h['addr']).strip())
                    if g and not h.get('lat'): h['lat'], h['lng'] = g
            except Exception as e: log('LH 집 좌표 fail', repr(e))
    return out

LH_W = 'https://apply.lh.or.kr/lhapply/apply/wt/wrtanc/'
def lh_units(html, url):
    """매입임대 공고 '공급정보' 표 → 모집단위(주택군)마다 {name, code(aptBrndCd), sgg, recruit 모집인원, applied 신청건수(수집 시각 기준),
    pts 동호별 좌표(selectListLatLtd.do — 페이지의 '지도'), files 홍보물(selectListAptBrndAhfInf.do — 페이지의 '홍보물': 평면도·호실사진 PDF)}"""
    rows = re.findall(r"<td>(매입[^<]*)</td>.*?ahflPop\('([^']*)','([^']*)','[^']*','([^']*)'\).*?data-th-code=\"4\">(\d*)</td>\s*<td data-th-code=\"5\">([\d,]*)</td>", html, re.S)
    hdr = {'X-Requested-With': 'XMLHttpRequest', 'Referer': url}
    out = []
    for name, cnt, sgg, code, rec, app in rows:
        u = {'name': name, 'code': code, 'sgg': sgg, 'recruit': int(rec or 0), 'applied': int((app or '0').replace(',', '') or 0), 'pts': [], 'files': []}
        try:
            r = S.post(LH_W + 'selectListLatLtd.do', data={'aptBrndCd': code, 'sbdLgoNo': sgg}, timeout=40, headers=hdr); r.raise_for_status()
            for x in (json.loads(r.content.decode('utf-8', 'replace')) or []):   # 응답이 charset 없는 text/plain 이라 r.json() 은 글자가 깨짐(2026-12-14)
                if x.get('coaCodtXxs') and x.get('coaCodtYxs'): u['pts'].append({'adr': x.get('dngHsAdr') or '', 'lat': float(x['coaCodtXxs']), 'lng': float(x['coaCodtYxs'])})
        except Exception as e: log('LH 단지 좌표 fail', code, repr(e))
        if cnt and cnt != '0':
            try:
                r = S.post(LH_W + 'selectListAptBrndAhfInf.do', data={'aptBrndCd': code, 'sbdLgoNo': sgg}, timeout=40, headers=hdr); r.raise_for_status()
                for x in ((json.loads(r.content.decode('utf-8', 'replace')) or {}).get('list') or []):
                    u['files'].append({'sn': str(x.get('cmnAhflSn') or ''), 'kind': x.get('lsSplInfUplFlDsCdNm') or '', 'name': x.get('cmnAhflNm') or '', 'adr': x.get('dngHsAdr') or ''})
            except Exception as e: log('LH 홍보물 fail', code, repr(e))
        out.append(u); time.sleep(0.25)
    return out

LH_FILE = 'https://apply.lh.or.kr/lhapply/lhFile.do?fileid='
def lh_houses_xlsx(data):
    """LH 매입임대 '공급주택목록' 엑셀 → 집마다 {grp 주택군, addr, gu, dong, ho, kind 공급형, sex, m2 전용, rooms 방수, floor, lift, bld 주택유형,
    dep·rent 기본 보증금·월세, dep_max·rent_min 월세→보증금 최대 전환} — 순위별 금액이 있으면 2·3순위(본인 소득만 보는 3순위가 내 순위)"""
    import io, openpyxl
    ws = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True).worksheets[0]
    rows = [['' if v is None else str(v).strip() for v in r] for r in ws.iter_rows(values_only=True)]
    hi = next((i for i, r in enumerate(rows) if '주소' in r and '주택유형' in r), None)
    if hi is None: return []
    H = [re.sub(r'\s+', '', h) for h in rows[hi]]
    def col(name): return next((i for i, h in enumerate(H) if h.startswith(name)), None)
    c = {k: col(k) for k in ('주택군', '주소', '동', '호', '공급형', '성별', '전용', '방수', '층수', '승강기', '주택유형')}
    if c['주소'] is None or c['전용'] is None: return []
    end = next((i for i, h in enumerate(rows[hi - 1]) if hi and '종료일' in h), None)   # 집주인임대: LH 가 그 집을 빌린 기간이 끝나는 날 = 최장 거주(2026-12-30)
    money = [i for i, h in enumerate(H) if c['주택유형'] is not None and i > c['주택유형'] and ('보증금' in h or '임대료' in h)]
    if len(money) >= 8: money = money[-4:]
    def num(v):
        v = re.sub(r'[^\d.]', '', str(v or ''))
        try: return float(v) if '.' in v else int(v)
        except ValueError: return None
    res = []
    for r in rows[hi + 1:]:
        if not r or not re.fullmatch(r'\d+(?:\.0)?', r[0] or ''): continue
        g = lambda k: (r[c[k]] if c.get(k) is not None and c[k] < len(r) else '')
        addr, m2 = g('주소'), num(g('전용'))
        if not addr or not m2: continue
        mv = [num(r[i]) if i < len(r) else None for i in money[:4]] + [None] * 4
        gu = re.search(r'서울특별시\s+(\S+구)', addr)
        res.append({'grp': g('주택군'), 'addr': addr, 'gu': gu.group(1) if gu else '', 'dong': g('동'), 'ho': g('호'), 'kind': g('공급형'), 'sex': g('성별'),
                    'm2': m2, 'rooms': num(g('방수')), 'floor': g('층수'), 'lift': g('승강기'), 'bld': g('주택유형'),
                    'dep': mv[0], 'rent': mv[1], 'dep_max': mv[2], 'rent_min': mv[3]})
        if end is not None and end < len(r) and re.match(r'20\d\d-\d\d-\d\d', r[end]): res[-1]['end'] = r[end][:10]
    return res

# ---------------- 기관 공급계획(공고 예고) — 아직 공고 전인 단지를 기관이 미리 밝힌 것 ----------------
# SH: 인터넷청약 '청약 공급계획 보기'(행복주택·국민임대·청년안심주택 표) · LH: 청약플러스 부동산맵 > 공급계획 > 임대주택(지역 서울)
SH_PLAN = {'happy': ('행복주택', 'https://www.i-sh.co.kr/main/lay2/S1T243C1045/contents.do'),
           'kook': ('국민임대', 'https://www.i-sh.co.kr/main/lay2/S1T243C1044/contents.do'),
           'yapub': ('청년안심주택(공공임대)', 'https://www.i-sh.co.kr/main/lay2/S1T243C2811/contents.do')}
LH_PLAN = 'https://apply.lh.or.kr/lhapply/apply/noti/sp/list.do'
def _plan_table(soup):
    for t in soup.find_all('table'):
        cap = t.find('caption')
        if cap and '공급계획' in cap.get_text(): return t
    return None
def _grid(tbl):   # rowspan 을 풀어 tbody 를 칸 목록으로
    rows, carry = [], {}
    for tr in tbl.select('tbody tr'):
        cells, ci, tds = [], 0, tr.find_all(['td', 'th'])
        k = 0
        while k < len(tds) or ci in carry:
            if ci in carry:
                txt, left = carry[ci]; cells.append(txt)
                if left <= 1: del carry[ci]
                else: carry[ci] = (txt, left - 1)
                ci += 1; continue
            td = tds[k]; k += 1
            txt = ' '.join(td.get_text(' ', strip=True).split())
            rs = int(td.get('rowspan') or 1)
            if rs > 1: carry[ci] = (txt, rs - 1)
            cells.append(txt); ci += int(td.get('colspan') or 1)
        rows.append(cells)
    return rows
def sh_plans():
    out = []
    for prog, (label, url) in SH_PLAN.items():
        try:
            r = S.get(url, timeout=60); r.raise_for_status()
            soup = BeautifulSoup(r.text, 'html.parser'); tbl = _plan_table(soup)
            if not tbl: log('SH plan', label, 'no table'); continue
            m = re.search(r'\d{4}\s*년\s*\d{1,2}\s*월\s*(?:현재|기준)|\d{4}\.\s*\d{1,2}\.\s*(?:현재|기준)', soup.get_text(' '))
            basis = ' '.join(m.group(0).split()) if m else ''
            head = []   # 첫 머리줄을 colspan 만큼 펼쳐 칸 번호를 맞춤(공급예정물량 칸이 면적별로 여러 칸)
            for th in tbl.select('thead tr')[0].find_all('th'): head += [' '.join(th.get_text(' ', strip=True).split())] * int(th.get('colspan') or 1)
            col = lambda *names: next((i for i, h in enumerate(head) if any(n in h for n in names)), None)
            iw, iname, isum, igu, ity = col('공급월', '공급예정월'), col('단지명'), col('계', '합계'), col('소재지'), col('유형')
            for c in _grid(tbl):
                get = lambda i: (c[i] if i is not None and i < len(c) else '')
                name = get(iname)
                if not name or '합계' in name: continue
                out.append({'src': 'SH', 'prog': prog, 'type': label, 'name': name, 'gu': get(igu), 'hh': get(isum), 'when': get(iw), 'kind': get(ity), 'basis': basis, 'url': url})
            log('SH plan', label, sum(1 for x in out if x['prog'] == prog), 'rows', basis)
        except Exception as e:
            log('SH plan failed', label, repr(e))
    return out
def lh_plans(regions=(('11', '서울특별시'),)):
    out = []
    for code, rname in regions:
        try:
            data = {'mi': '1042', 'sUppAisTpCd': '06', 'sAisTpCd': '', 'srchCnpCd': code, 'srchY': 'Y', 'listCo': '100', 'prevListCo': '100', 'currPage': '1', 'hyCd': '99'}
            r = S.post(LH_PLAN, data=data, timeout=60, headers={'Referer': LH_PLAN + '?sUppAisTpCd=06&mi=1042'}); r.raise_for_status()
            soup = BeautifulSoup(r.text, 'html.parser')
            year = (re.search(r'(20\d{2})\s*년\s*공급계획', soup.get_text(' ')) or [None, ''])[1]
            for tr in soup.select('table tbody tr'):
                c = [' '.join(td.get_text(' ', strip=True).split()) for td in tr.find_all('td')]
                if len(c) < 7 or rname[:2] not in c[0]: continue
                out.append({'src': 'LH', 'prog': 'lh', 'type': c[1], 'name': c[2], 'm2': c[3], 'hh': c[4], 'when': c[5], 'movein': c[6], 'org': c[7] if len(c) > 7 else '', 'note': c[8] if len(c) > 8 else '',
                            'basis': (year + '년 공급계획') if year else '공급계획', 'url': LH_PLAN + '?sUppAisTpCd=06&mi=1042'})
            log('LH plan', rname, sum(1 for x in out if x['src'] == 'LH'), 'rows')
        except Exception as e:
            log('LH plan failed', rname, repr(e))
    return out

def lh_rows(regions=(('11', '서울특별시', 150), ('', '전국', 45))):   # LH 공고 목록만(상세는 안 읽음) — 서울만 (경기 제외 — 2026-10-27). 두 번째 = 지역을 '전국'으로 올린 서울 공고(2026-12-25)
    today = datetime.date.today()
    out = []
    for code, rname, days in regions:
        start = today - datetime.timedelta(days=days)
        data = {'mi': '1026', 'currPage': '1', 'listCo': '300', 'prevListCo': '300', 'srchUppAisTpCd': '061339', 'uppAisTpCd': '06', 'aisTpCd': '', 'srchAisTpCd': '',
                'cnpCd': code, 'panSs': '', 'mvinQf': '', 'schTy': '0', 'startDt': start.isoformat(), 'endDt': today.isoformat(),
                'panStDt': start.strftime('%Y%m%d'), 'panEdDt': today.strftime('%Y%m%d'), 'srchY': 'Y', 'srchFilter': 'N', 'indVal': 'N', 'viewType': '', 'xssChk': 'N', 'csCd': 'CNP_CD', 'minSn': '0', 'maxSn': '300'}
        r = S.post(LH_LIST, data=data, timeout=60, headers={'Referer': LH_LIST + '?mi=1026'}); r.raise_for_status()
        soup = BeautifulSoup(r.text, 'html.parser')
        n = 0; have = {x['panId'] for x in out}
        for tr in soup.select('table tbody tr'):
            a = tr.select_one('a.wrtancInfoBtn')
            if not a: continue
            tds = tr.find_all('td')
            cells = [td.get_text(' ', strip=True) for td in tds]
            ty = cells[1] if len(cells) > 1 else ''
            em = a.find('em'); 
            if em: em.decompose()
            title = ' '.join(a.get_text(' ', strip=True).split())
            dates = [c for c in cells if re.fullmatch(r'\d{4}\.\d{2}\.\d{2}', c)]
            status = next((c for c in cells if c in ('공고중', '접수중', '접수마감', '정정공고중')), '')
            region = cells[3] if len(cells) > 3 else rname
            ids = {k: a.get('data-id' + str(i)) for i, k in ((1, 'panId'), (2, 'ccrCnntSysDsCd'), (3, 'uppAisTpCd'), (4, 'aisTpCd'))}
            url = LH_INFO + '?mi=1026&' + '&'.join(f'{k}={v or ""}' for k, v in ids.items())
            n += 1
            x = {'src': 'LH', 'type': ty, 'title': title, 'region': region, 'posted': dates[0].replace('.', '-') if dates else '', 'deadline': dates[1].replace('.', '-') if len(dates) > 1 else '', 'status': status, 'url': url, 'panId': ids['panId']}
            if not code and (ids['panId'] in have or not lh_seoul(x)): continue   # 전국 목록에선 서울 것만, 위에서 읽은 것은 빼고
            out.append(x); _seen('lh', ids['panId'])
        log(f'LH {rname}: {n} rows (all types), 서울 {len(out) - len(have)}')
        if n == 0: log('LH sample:', r.text[:600])
        time.sleep(1)
    return out

def lh_notices():   # 목록 + 공고마다 상세(단지 좌표·주택형 표·일정)
    out = lh_rows()
    seen = set(); res = []; LH_DROPPED.clear()
    for x in out:
        k = x['panId'] + x['title']
        if k in seen: continue
        seen.add(k)
        if not lh_home(x): continue
        why = lh_drop(x)
        if why: LH_DROPPED.append(dict(x, drop=why))
        else: res.append(x)
    nc = 0
    for x in res:
        try:
            d = lh_detail(x['url']); x['complexes'] = d['complexes']; x['sched'] = d['sched']; nc += len(d['complexes'])
            if d.get('houses'): x['houses'] = d['houses']; x['houses_src'] = d.get('houses_src', '')
            if d.get('units'): x['units'] = d['units']
            if d.get('files'): x['files'] = d['files']   # 집주인임대: 공고에 바로 붙은 건물 사진·평면도(tools/lh_promo.py)
        except Exception as e:
            log('LH detail fail', x['panId'], repr(e))
        time.sleep(0.7)
    log(f'LH details: {len(res)} notices, {nc} complexes')
    return res

# ---------------- 그 밖의 곳(2026-12-25부터) — HUG 든든전세 · 청약홈 민간임대 · 서울주거포털(빠뜨린 것 대조용) ----------------
# 2026-12-25 사용자 "앞으로 새로운 유형들 생기면 어쩔래? 또 놓치고 배쨀거야?" — 그전엔 SH·LH·서울시 청년안심 세 곳만 봤음. 마이홈(myhome.go.kr)은 러너에서 접속이 막혀 못 읽음
HUG = 'https://www.khug.or.kr'
HUG_BBS = HUG + '/jeonse/web/s07/s070301.jsp'     # 든든전세주택 공지사항(회차마다 '입주자모집공고 사전안내' → 모집 → 경쟁률)
HUG_LIST = HUG + '/jeonse/web/s07/s070102.jsp'    # 모집 중인 집 목록(모집 기간에만 줄이 있음): 번호·공고일자·청약 접수기간·시도·시군구·주소·주택유형·매입유형·전용면적·임대보증금액·신청자수
HUG_TOTAL = [None, None]   # [화면의 '총 n건', 실제로 읽은 줄 수]
def _hug(url, _post=None, **params):
    h = {'Referer': HUG + '/jeonse/index.jsp'}
    r = S.post(url, data=_post, timeout=60, headers=h) if _post else S.get(url, params=params or None, timeout=60, headers=h); r.raise_for_status()
    return BeautifulSoup(r.content.decode('cp949', 'ignore'), 'html.parser')
# 집 목록 화면의 '조회' 단추가 보내는 값 — 그냥 열어서 0건이면 이걸로 한 번 더(view_Count=N 이면 안 보여 줄 수도 있음)
# 2026-12-30 13차 첫날: 그냥 열면 0건, 조회 값을 보내야 줄이 나옴. 서울(CMB_SIDO=01)만 받음 — 전국 90쪽 → 서울 45쪽(첫날 10시엔 사이트가 느려 60초에도 안 열리는 쪽이 있음)
HUG_FORM = {'view_Count': 'Y', 'CMB_SIDO': '01', 'sbGugun': 'ALL', 'BJAMT': 'ALL', 'BJAREA': 'ALL', 'BJORDER': 'ALL'}
HUG_LIMIT = [float('inf')]   # 이 시각(time.time)을 넘기면 더 기다리지 않음 — 공고 수집(update-notices)이 HUG 하나 때문에 늦지 않게
def _hug_retry(fn, tries=5):
    for i in range(tries):
        try: return fn()
        except Exception as e:
            log('HUG 다시', i + 1, repr(e)[:90])
            if i == tries - 1 or time.time() > HUG_LIMIT[0]: raise
            time.sleep(6 * (i + 1))
def _hug_rows(soup):
    """집 목록 표 → [(칸 이름→값, 줄의 a 태그)] — 칸 이름으로 읽음(순서가 바뀌어도)"""
    t = soup.select_one('table.d_list') or soup.find('table'); out = []
    heads = [re.sub(r'\s+', '', th.get_text(' ', strip=True)) for th in t.select('thead th')] if t else []
    for tr in (t.select('tbody tr') if t else []):
        c = [' '.join(td.get_text(' ', strip=True).split()) for td in tr.find_all('td')]
        if 8 <= len(c) <= len(heads) + 1: out.append((dict(zip(heads, c)), tr.find('a'), tr))
    return out
def _hug_pagers(first, form):
    """2쪽부터 여는 방법 후보 — 화면의 쪽 링크 그대로 → 흔한 쪽 이름(주소 뒤에) → 조회 값과 함께 보내기. 집 목록에 줄이 있을 때(모집 기간)만 실제 모양을 알 수 있어 차례로 해 봄"""
    out = []
    for a in first.select('.paging a'):
        u = a.get('href') or ''
        if re.search(r'[?&]\w*[pP]age\w*=2(?!\d)', u):
            f = re.sub(r'([?&]\w*[pP]age\w*=)2(?!\d)', r'\1{n}', u.replace('{', '').replace('}', '')); f = HUG_LIST + f if f.startswith('?') else HUG + f if f.startswith('/') else HUG_LIST.rsplit('/', 1)[0] + '/' + f if not f.startswith('http') else f
            out.append(lambda n, f=f: _hug(f.replace('{n}', str(n)))); break
    for k in ('currentPage', 'page', 'pageNo', 'pageIndex', 'curPage', 'nowPage', 'cpage'):
        out.append(lambda n, k=k: _hug(HUG_LIST, **{**({'view_Count': 'Y'} if form else {}), k: n})); out.append(lambda n, k=k: _hug(HUG_LIST, {**HUG_FORM, k: n}))
    return out
YMD = re.compile(r"(?:['‘’`]?\s*(\d{2}|20\d{2})\s*\.\s*)?(\d{1,2})\s*\.\s*(\d{1,2})\s*\.?\s*\(")
def hug_range(text, posted):
    """공고일정 : '26.12.30(수) ~ '27.1.8(금) · 9.30(수) ~ 10.12(월) → '2026-12-30~2027-01-08' (해가 없으면 게시일의 해)"""
    m = re.search(r'공고\s*일정\s*[:：]\s*([^\n]{6,60})', text)
    ds = YMD.findall(m.group(1)) if m else []
    if not ds: return ''
    y = int((posted or str(datetime.date.today()))[:4]); out = []
    for yy, mm, dd in ds[:2]:
        if yy: y = int(yy) if len(yy) == 4 else 2000 + int(yy)
        out.append(_iso(y, mm, dd))
    return '~'.join(out)
def hug_addr(a):
    """'서울특별시 광진구 구의동 236-25외 1필지 솔렌시아2 제2층 제205호' → ('서울특별시 광진구 구의동 236-25', '솔렌시아2', '2층 205호')"""
    a = re.sub(r'\s+', ' ', a or '').strip(); a = re.sub(r'^서울(?:특별시|시)?(?=\s)', '서울특별시', a)
    m = re.match(r'(서울특별시 \S+구 \S+\s*(?:산\s*)?\d+(?:-\d+)?)(?:번지)?\s*(?:외\s*\d+\s*필지)?\s*,?\s*(.*)$', a)
    if not m: return a, '', ''
    rest = re.sub(r'^\([^)]*\)\s*', '', m.group(2)); h = re.search(r'(?:제?\s*([0-9A-Za-z가-힣]+)\s*동\s*)?제?\s*(지하)?\s*(\d+)\s*층\s*,?\s*제?\s*([0-9A-Za-z가-힣-]+)\s*호', rest) or re.search(r'()()()제?\s*([0-9A-Za-z-]+)\s*호', rest)
    if not h: return m.group(1), rest.strip(' ,'), ''
    d, b, f, n = h.groups(); d = re.sub(r'^제', '', d or '')
    return m.group(1), rest[:h.start()].strip(' ,'), ' '.join(x for x in ((d + '동') if d else '', (b or '') + f + '층' if f else '', n + '호') if x)
def hug_keep(now_, old, tot):   # 이번에 덜 읽었으면(사이트가 느려 몇 쪽을 못 받음) 같은 회차에서 전에 읽어 둔 집은 남김 — 지도에서 있다 없다 하지 않게
    if not now_ or not tot[0] or (tot[1] or 0) >= tot[0]: return now_
    k = lambda h: (h.get('date'), h.get('addr'), h.get('m2')); have = {k(h) for h in now_}; days = {h.get('date') for h in now_}
    return now_ + [h for h in old if h.get('date') in days and k(h) not in have]
def hug_board():
    """HUG 든든전세 공지사항의 모집 글(사전안내 포함)"""
    out = []
    soup = _hug_retry(lambda: _hug(HUG_BBS)); rows = []
    for a in soup.select('a[href*="articleId="]'):
        m = re.search(r'articleId=(\d+)', a.get('href') or ''); ti = ' '.join(a.get_text(' ', strip=True).split())
        if not m or not ti or any(r[0] == m.group(1) for r in rows): continue
        d = a.find_next(string=re.compile(r'\d{4}-\d{2}-\d{2}')); rows.append((m.group(1), ti, re.search(r'\d{4}-\d{2}-\d{2}', d).group(0) if d else '')); _seen('hug', m.group(1))
    log('HUG 든든전세 공지:', len(rows))
    if not rows: raise RuntimeError('HUG 공지 목록 0건 — 화면 구조가 바뀌었는지 확인')
    for aid, ti, posted in rows:
        if not is_recruit(ti): continue
        it = {'key': 'hug:b' + aid, 'src': 'HUG 든든전세', 'cat': '든든전세', 'title': ti, 'posted': posted, 'url': HUG_BBS + '?mode=S&currentPage=1&articleId=' + aid, 'apply': '', 'kind': '예고' if '사전' in ti else '공고'}
        try:
            pg = _hug(HUG_BBS, mode='S', currentPage=1, articleId=aid)
            for z in pg(['script', 'style']): z.decompose()
            t = pg.get_text('\n', strip=True); i = t.find('공고호수'); it['apply'] = hug_range(t, posted)
            m = re.search(r'공고\s*호수\s*[:：]\s*([^\n]{3,80})', t); it['units'] = m.group(1).strip() if m else ''
        except Exception as e: log('HUG 글 fail', aid, repr(e))
        out.append(it); time.sleep(0.4)
    return out
def hug_notices(prev=None, limit=240, had=None, had_total=0):
    """HUG 든든전세주택: 공지 글 + 모집 중이면 서울 집 목록 → (공고 목록, 서울 집 목록). prev = 지난 공고 목록(공지 화면이 안 열리면 그대로 씀 — 2026-12-30 13차 첫날 10시에 503), limit = 기다릴 시간(초), had·had_total = 전에 읽어 둔 집과 그때의 총 건수(못 읽은 쪽부터 읽음)"""
    HUG_LIMIT[0] = time.time() + limit; houses = []; old = [x for x in (prev or []) if str(x.get('key', '')).startswith('hug:b')]
    try:
        out = hug_board(); o = {x['key']: x for x in old}
        for x in out:   # 글 하나가 안 열려 접수일을 못 읽었으면 지난 값
            if not x.get('apply') and o.get(x['key']): x.update({k: o[x['key']][k] for k in ('apply', 'units') if o[x['key']].get(k)})
    except Exception as e:
        if not old: raise
        log('HUG 공지 못 읽음 — 지난 것 그대로', repr(e)[:90]); out = [dict(x) for x in old]
    first = _hug_retry(lambda: _hug(HUG_LIST, HUG_FORM)); form = True
    if not _hug_rows(first): first = _hug_retry(lambda: _hug(HUG_LIST, {**HUG_FORM, 'CMB_SIDO': 'ALL'}))   # 시도 번호가 바뀌었을 때
    if not _hug_rows(first): first = _hug_retry(lambda: _hug(HUG_LIST)); form = False
    tot = first.select_one('.total'); total = int(re.sub(r'\D', '', tot.get_text()) or 0) if tot else 0; HUG_TOTAL[0] = total; seen = set()
    def take(soup):
        n0 = len(seen)
        for d, a, tr in _hug_rows(soup):
            g = lambda k: next((v for h, v in d.items() if h.startswith(k)), '')
            k = g('공고일자') + '|' + g('주소') + '|' + g('전용면적')
            if k in seen: continue
            seen.add(k)
            if '서울' not in g('시도') and '서울' not in g('주소'): continue
            num = lambda v: float(re.sub(r'[^\d.]', '', v) or 0)
            u = (a.get('href') or '') if a else ''
            if not re.match(r'(https?:|/|\?|s0)', u):   # javascript:…('20261230','2023321244') 처럼 단추로 여는 모양이면 집 상세 주소를 만들어 줌
                m = re.search(r"(20\d{6})\D+(\d{6,})", u + ' ' + str(tr)); u = f'/jeonse/web/s07/s070103.jsp?dt={m.group(1)}&no={m.group(2)}' if m else ''
            u = HUG + u if u.startswith('/') else HUG_LIST.rsplit('/', 1)[0] + '/' + u if u.startswith('s0') else HUG_LIST + u if u.startswith('?') else u or HUG_LIST
            base, bname, ho = hug_addr(g('주소') if '서울' in g('주소') else g('시도') + ' ' + g('시군구') + ' ' + g('주소'))
            houses.append({'no': int(num(g('번호'))), 'base': base, 'bname': bname, 'ho': ho, 'date': re.sub(r'^(20\d\d)[.\-]?(\d\d)[.\-]?(\d\d)\.?$', r'\1-\2-\3', g('공고일자').strip()), 'apply': g('청약'), 'gu': re.sub(r'^서울\S*\s+', '', g('시군구')), 'addr': g('주소'), 'kind': g('주택유형'), 'buy': g('매입유형'), 'm2': num(g('전용면적')), 'dep': int(num(g('임대보증금'))), 'n': int(num(g('신청자수'))), 'url': u})
        return len(seen) > n0
    take(first); per = max(1, len(seen)); last = -(-total // per) if seen else 0; go = None; bad = 0
    # 못 읽은 쪽부터 → 그다음 이미 읽은 쪽(신청자 수 새로). 쪽은 화면의 '번호'(총 n건에서 거꾸로)로 셈 — 접수 첫날엔 20분에 5쪽밖에 안 열려서 매번 1쪽부터면 끝까지 못 감(2026-12-30)
    day0 = houses[0]['date'] if houses else ''; got = {h.get('no') for h in (had or []) if h.get('no') and h.get('date') == day0} if had_total == total else set()
    lack = lambda pg: any(q > 0 and q not in got for q in range(total - pg * per + 1, total - (pg - 1) * per + 1))
    if last > 1:
        c = _hug_pagers(first, form); link = first.select_one('.paging a[href*="age=2"]')
        if link: go = c[0]                 # 화면의 쪽 링크 그대로
        else:
            for f in c:                    # 링크가 없으면 2쪽이 열리는 방법을 찾음
                try:
                    if take(f(2)): go = f; break
                except Exception as e: log('HUG 쪽 넘김 fail', repr(e)[:80])
                time.sleep(0.4)
    for pg in (sorted(range(2, last + 1), key=lambda n: (not lack(n), n)) if go else []):
        if len(seen) >= total or time.time() > HUG_LIMIT[0] or bad >= 5: break
        time.sleep(1)
        try: take(_hug_retry(lambda: go(pg), 3)); bad = 0
        except Exception as e: bad += 1; log('HUG 못 받은 쪽', pg, repr(e)[:70])
    HUG_TOTAL[1] = len(seen); log(f'HUG 든든전세 집: 전체 {total} · 읽음 {len(seen)} · 서울 {len(houses)}')
    for day in sorted({h['date'] for h in houses if h['date']}):
        hs = [h for h in houses if h['date'] == day]; _seen('hug', 'h' + re.sub(r'\D', '', day)); ds = [x.replace('.', '-') for x in re.findall(r'\d{4}[.\-]\d{1,2}[.\-]\d{1,2}', hs[0]['apply'])]
        ds = [_iso(*x.split('-')) for x in ds]
        cnt = max(len(hs), total) if len(houses) == len(seen) and len({h['date'] for h in houses}) == 1 else len(hs)   # 서울만 조회했으면 화면의 '총 n건' — 몇 쪽을 못 읽었어도 호수는 맞게
        pre = next((x for x in out if x['key'].startswith('hug:b') and ds and (x.get('apply') or '').startswith(ds[0])), None); rd = re.search(r'제\s*\d+\s*차', pre['title']) if pre else None   # 사전안내 글의 '제13차'
        out.append({'key': 'hug:h' + re.sub(r'\D', '', day), 'src': 'HUG 든든전세', 'cat': '든든전세', 'title': f"HUG 든든전세주택 {rd.group(0) + ' ' if rd else ''}입주자 모집공고({day}) — 서울 {cnt}호", 'posted': day, 'url': HUG_LIST, 'apply': (ds[0] + '~' + ds[-1]) if ds else '', 'kind': '공고', 'units': f'서울 {cnt}호'})
    return out, houses

AH = 'https://www.applyhome.co.kr/ai/aia/selectOtherLttotPblancListView.do'   # 청약홈 '오피스텔/도시형/(공공지원)민간임대' 분양정보
def ah_notices(months=3, pages=3):
    """청약홈: 서울의 민간임대(0203)·공공지원민간임대(0303) — 청년안심 밖의 서울 민간임대(2026년엔 8월 성동스페이스 1건)"""
    out = []; t = datetime.date.today(); b = t - datetime.timedelta(days=30 * months); e = t + datetime.timedelta(days=31)
    for sec in ('0303', '0203'):
        for page in range(1, pages + 1):
            r = S.post(AH, data={'beginPd': b.strftime('%Y%m'), 'endPd': e.strftime('%Y%m'), 'searchHouseSecd': sec, 'suplyAreaCode': '', 'houseNm': '', 'pageIndex': str(page)}, timeout=60, headers={'Referer': AH}); r.raise_for_status()
            soup = BeautifulSoup(r.text, 'html.parser'); rows = [tr for tr in soup.select('table tbody tr') if tr.get('data-pbno')]
            for tr in rows:
                c = [' '.join(td.get_text(' ', strip=True).split()) for td in tr.find_all('td')]; no = tr.get('data-pbno')
                if len(c) < 7 or '서울' not in c[0]: continue
                _seen('ah', no); ds = re.findall(r'\d{4}-\d{2}-\d{2}', c[6])
                out.append({'key': 'ah:' + no, 'src': '청약홈 ' + c[1], 'cat': c[1], 'title': c[2] + ' 입주자 모집(' + c[1] + ')', 'posted': c[5], 'url': AH, 'apply': (ds[0] + '~' + ds[-1]) if ds else '', 'kind': '공고', 'org': c[3]})
            if len(rows) < 10: break
            time.sleep(0.4)
    log('청약홈 서울 민간임대:', len(out)); return out

PORTAL = 'https://housing.seoul.go.kr/site/main/sh/publicLease/list'   # 서울주거포털 SH 공공임대 목록(서울시가 따로 정리 — 모집상태 '모집중')
def portal_open(pages=2):
    """서울주거포털이 '모집중'이라고 하는 SH 공고 — 우리 기록에 없으면 빠뜨린 것(check_gap.py 'miss')"""
    out = []
    for page in range(1, pages + 1):
        r = S.get(PORTAL, params={'cp': page, 'supplyType': 'publicLease'}, timeout=60); r.raise_for_status()
        for tr in BeautifulSoup(r.text, 'html.parser').select('table tbody tr'):
            c = [' '.join(td.get_text(' ', strip=True).split()) for td in tr.find_all('td')]; a = tr.find('a', href=re.compile(r'seq=\d+'))
            if len(c) < 6 or not a: continue
            out.append({'seq': re.search(r'seq=(\d+)', a['href']).group(1), 'type': c[1], 'title': c[2], 'date': c[3], 'status': c[5]})
        time.sleep(0.4)
    if not out: raise RuntimeError('서울주거포털 목록 0건 — 화면 구조가 바뀌었는지 확인')
    log('서울주거포털:', len(out), '모집중', sum(1 for x in out if x['status'] == '모집중')); return out

# ---------------- SH 주택정보 (houseinfo) ----------------
HI = 'https://www.i-sh.co.kr/houseinfo'
def hi_post(path, params):
    r = S.post(HI + path, data=params, timeout=40, headers={'X-Requested-With': 'XMLHttpRequest', 'Referer': HI + '/main/mainPage.do'})
    try: return r.json()
    except Exception: return {}
def hi_init():
    S.get(HI + '/main/mainPage.do', timeout=40)
def hi_search(keyword):
    """주택정보 검색(아파트 등 · 지역 · 지하철 · 학교 · 모집공고) → 단지(gb 1) 결과 [{biznsCd, nm, etc1(주소), hsSe}]"""
    r = hi_post('/main/selectSearchList.do', {'keyword': re.sub(r'\s', '', keyword)})
    out = []
    for k in ('result1', 'result2', 'result5'):   # gb 5 = 단지(아파트 등)
        for x in (r.get(k) or []):
            if x.get('biznsCd') and x.get('biznsCd') != 'null': out.append({'cd': str(x['biznsCd']), 'nm': x.get('nm') or '', 'addr': x.get('etc1') or '', 'hsSe': x.get('hsSe')})
    return out
def hi_fetch(cd):
    o = {'cd': cd, 'types': [], 'plans': {}}
    sply = hi_post('/map/selectSplyTyInfo.do', {'biznsCd': cd})
    for sp in [x['splyTy'] for x in (sply.get('result') or [])]:
        tag = hi_post('/map/selectHouseHsTyTagInfo.do', {'biznsCd': cd, 'splyTy': sp})
        tl = tag.get('result') or []
        for t in tl:
            d = hi_post('/map/selectHouseHsTyDetailInfo.do', {'biznsCd': cd, 'hsCl': t['hsCl'], 'splyTy': sp})
            r = d.get('result')
            if r: o['types'].append([sp, r.get('hsClNm'), r.get('privuseAr'), r.get('hshdCnt'), r.get('roomNo'), r.get('empthSplyPsblCnt'), r.get('rsrvCount'), r.get('oneyrLaveCnt'), r.get('infoLeasGrtm'), r.get('infoLeasRent'), r.get('stdsYm')])
            il = d.get('imgList') or []
            if il and sp not in o['plans']: o['plans'][sp] = il[0]['imgPath'] + il[0]['imgNewFileNm']
        if not tl:
            d = hi_post('/map/selectSplyTyImgInfo.do', {'biznsCd': cd, 'splyTy': sp}); il = d.get('result') or []
            if il: o['plans'][sp] = il[0]['imgPath'] + il[0]['imgNewFileNm']
    cost = hi_post('/map/selectManaCostInfo.do', {'biznsCd': cd}); cl = cost if isinstance(cost, list) else (cost.get('result') or [])
    if cl: o['kapt'] = cl[0].get('kaptCode'); o['costYm'] = cl[0].get('searchDate'); o['cost'] = [[c.get('prvuseAr'), c.get('manageCost')] for c in cl]
    # 사진 유형 목록(공통코드 SH0175: 01 전경·02 정문·03 배치도·04 단지·05 주차장·06 편의시설·07 실내 각 방·08 기타) — 단지별로 등록된 유형만 돌아옴
    codes = hi_post('/map/selectCmmCdList.do', {'biznsCd': cd, 'cateId': 'SH0175'}); cl2 = codes.get('result') or []
    o['phototypes'] = [c.get('cdNm') for c in cl2 if c.get('cdNm')]
    have = {c.get('cd') for c in cl2}
    o['imgs'] = []
    for ty in ('01', '04', '02'):   # 전경 → 단지 → 정문 순으로 바깥 사진
        if ty not in have and have: continue
        img = hi_post('/map/selectImgList.do', {'biznsCd': cd, 'imgTy': ty}); o['imgs'] = [i['imgPath'] + i['imgNewFileNm'] for i in (img.get('result') or [])[:3]]
        if o['imgs']: break
    if any(c.get('cd') == '07' for c in cl2):
        rm = hi_post('/map/selectImgList.do', {'biznsCd': cd, 'imgTy': '07'})
        o['rooms'] = [[(i.get('imgNm') or '').strip(), i['imgPath'] + i['imgNewFileNm']] for i in (rm.get('result') or [])[:40]]
    mh = hi_post('/map/selectCyberMhInfo.do', {'biznsCd': cd, 'hsCl': ''}); ml = mh.get('result') or []
    if ml: o['cyber'] = [[m.get('splyTy'), m.get('cyberModelhouseUrl')] for m in ml if m.get('cyberModelhouseUrl')]
    f = hi_post('/map/selectHouseFcltDetail.do', {'biznsCd': cd}); o['subway'] = [x['ctgrNm'] + ' ' + x['distance'] for x in (f.get('result') or []) if x.get('ctgrCd') == '1'][:2]
    return o

# ---------------- K-apt ----------------
KAPT = 'https://www.k-apt.go.kr'
_kapt_tok = None
KAPT_FULL = {}   # {kaptCode: None → 받은 뒤 resultMap_kapt 전체}
def kapt_init():
    global _kapt_tok
    r = S.get(KAPT + '/web/main/index.do', timeout=40)
    m = re.search(r'name="_csrf"\s+value="([^"]+)"', r.text) or re.search(r'_csrf["\']?\s*[:=]\s*["\']([0-9a-f-]{20,})', r.text)
    _kapt_tok = m.group(1) if m else ''
    log('K-apt token', 'ok' if _kapt_tok else 'MISSING', 'status', r.status_code)
def kapt_fetch(code):
    r = S.post(KAPT + '/kaptinfo/getKaptInfo_detail.do', data={'kaptCode': code, '_csrf': _kapt_tok}, timeout=40,
               headers={'X-Requested-With': 'XMLHttpRequest', 'Referer': KAPT + '/web/main/index.do'})
    d = r.json(); k = d.get('resultMap_kapt') or {}; car = d.get('getKaptdfCarInfo') or {}
    if code in KAPT_FULL: KAPT_FULL[code] = k   # 주소가 동 단위뿐인 단지: 상세 전체(도로명주소·좌표 칸 이름 확인용)
    return {'addr': k.get('doroJuso') or '', 'jibun': k.get('kaptAddr') or '', 'nm': k.get('kaptName'), 'use': k.get('kaptUsedate'), 'dong': k.get('kaptDongCnt'), 'hh': k.get('kaptdaTCnt'), 'heat': k.get('codeHeat'), 'hall': k.get('codeHall'), 'str': k.get('codeStr'),
            'pg': k.get('kaptdPcnt'), 'pu': k.get('kaptdPcntu'), 'cars': car.get('carTot'), 'ev': car.get('carTotEl'), 'elev': k.get('kaptdEcntTotal'), 'cctv': k.get('kaptdCccnt'), 'sale': k.get('codeSale'), 'apt': k.get('codeApt'), 'ctl': k.get('codeCtl')}

# ---------------- 서울시 청년안심주택 (soco.seoul.go.kr/youth) ----------------
# 목록·지도·게시판이 전부 AJAX JSON. 단지 상세(view.do)는 서버 렌더 HTML(규모·입주일·입주현황 표).
YA = 'https://soco.seoul.go.kr/youth'
YA_GUS = ['강남구','강동구','강북구','강서구','관악구','광진구','구로구','금천구','노원구','도봉구','동대문구','동작구','마포구','서대문구','서초구','성동구','성북구','송파구','양천구','영등포구','용산구','은평구','종로구','중구','중랑구']
def ya_post(path, data):
    r = S.post(YA + '/pgm/home/yohome' + path, data=data, timeout=60, headers={'X-Requested-With': 'XMLHttpRequest', 'Referer': YA + '/pgm/home/yohome/list.do?menuNo=400002'})
    r.raise_for_status(); return r.json()
def _txt(html):
    t = re.sub(r'<br\s*/?>', ' ', html or ''); t = re.sub(r'<[^>]+>', ' ', t); t = re.sub(r'&nbsp;|&#160;', ' ', t)
    return ' '.join(t.split())
def ya_notices(pages=3):
    """모집공고 게시판(BMSR00015): [공공임대]/[민간임대] 공고. optn1 게시일, optn4 청약신청일, optn3 담당부서/사업자, optn2 1공공 2민간, optn5 1최초 2추가"""
    out = []
    for p in range(1, pages + 1):
        j = ya_post('/bbsListJson.json', {'bbsId': 'BMSR00015', 'pageIndex': p, 'searchAdresGu': '', 'searchCondition': '', 'searchKeyword': '', 'optn2': '', 'optn5': ''})
        rows = j.get('resultList') or []
        for r in rows:
            _seen('ya', r.get('boardId'))
            out.append({'id': str(r.get('boardId')), 'title': ' '.join((r.get('nttSj') or '').split()), 'kind': '공공임대' if str(r.get('optn2')) == '1' else '민간임대',
                        'stage': '최초' if str(r.get('optn5')) == '1' else '추가', 'posted': r.get('optn1') or '', 'apply': r.get('optn4') or '', 'org': r.get('optn3') or '',
                        'url': f"{YA}/bbs/BMSR00015/view.do?boardId={r.get('boardId')}&menuNo=400008", 'text': _txt(r.get('content'))[:500]})
        if len(rows) < 10: break
        time.sleep(0.4)
    log('청년안심 공고:', len(out))
    return out
def _won(s):
    s = re.sub(r'[^\d]', '', str(s or ''))
    return int(s) if s else None
def ya_detail(code):
    r = S.get(YA + f'/pgm/home/yohome/view.do?menuNo=400002&homeCode={code}', timeout=60); r.raise_for_status()
    soup = BeautifulSoup(r.text, 'html.parser')
    info = {}
    for p in soup.select('ul.detail-list p'):
        st = p.find('strong')
        if not st: continue
        k = st.get_text(' ', strip=True).rstrip(':').strip(); v = p.get_text(' ', strip=True)
        v = v[len(st.get_text(' ', strip=True)):].strip() if v.startswith(st.get_text(' ', strip=True)) else v
        info[k] = v
    m = re.search(r'총\s*([\d,]+)\s*세대\s*\(공공임대\s*([\d,\-]+)\s*세대,\s*공공지원민간임대\s*([\d,\-]+)\s*세대\)', info.get('규모', ''))
    scale = {'total': _won(m.group(1)), 'pub': _won(m.group(2)), 'priv': _won(m.group(3))} if m else {}
    status = ''
    hs = soup.select_one('.homeStatus p')
    if hs: status = hs.get_text(' ', strip=True)
    rows = {'special': [], 'general': []}
    art = soup.select_one('#detail3')
    if art:
        cur = None
        for el in art.find_all(['div', 'table']):
            if el.name == 'div' and re.match(r'(특별공급|일반공급)', el.get_text(' ', strip=True)):
                cur = 'special' if '특별' in el.get_text() else 'general'; continue
            if el.name == 'table' and cur:
                for tr in el.select('tbody tr'):
                    td = [x.get_text(' ', strip=True) for x in tr.find_all('td')]
                    if len(td) >= 6 and td[1]:
                        dep, rent = _won(td[4]), _won(td[5])
                        # 몇 단지(역삼역 더원역삼·화곡역 보눔하우스)는 표에 만원 단위로 적혀 있음(6500 = 6,500만원, 37 = 37만원) → 원으로 통일
                        if dep is not None and 0 < dep < 100000: dep *= 10000
                        if rent is not None and 0 < rent < 10000: rent *= 10000
                        rows[cur].append({'room': td[0], 'ty': td[1], 'who': td[2], 'n': _won(td[3]), 'dep': dep, 'rent': rent, 'mc': _won(td[6]) if len(td) > 6 else None, 'unit_fixed': bool((dep or 0) and _won(td[4]) != dep)})
    # 사진: 상세 페이지 이미지(같은 atchFileId 의 fileSn 1..N) — 상세소개(대표)·평면도(#detail4)·투시도. 평면도가 형별 도면이라 가장 쓸모 있음
    photos, seen = [], set()
    for im in soup.find_all('img'):
        src = im.get('src') or ''
        if 'fileDown.do' not in src or 'atchFileId' not in src: continue
        u = src if src.startswith('http') else 'https://soco.seoul.go.kr' + src
        if u in seen: continue
        seen.add(u)
        alt = (im.get('alt') or '').strip(); sec = im.find_parent('article'); sid = sec.get('id') if sec else ''
        kind = 'plan' if ('평면도' in alt or sid == 'detail4') else ('persp' if re.search(r'투시도|조감도', alt) else 'main')
        photos.append({'u': u, 't': alt, 'k': kind})
    homepage = ''
    hp = soup.find('strong', string=re.compile(r'홈페이지'))
    if hp and hp.find('a'): homepage = hp.find('a').get('href', '')
    elif info.get('홈페이지'): homepage = info['홈페이지']
    return {'addr': info.get('주소', ''), 'station': info.get('지하철역', ''), 'scale': scale, 'builder': info.get('시행사', ''), 'first_notice': info.get('최초모집공고일', ''),
            'movein': info.get('입주(예정)일', ''), 'phone': info.get('대표전화', ''), 'homepage': homepage, 'status': status, 'rows': rows, 'photos': photos}
def ya_complexes(details=True):
    """단지 목록(99곳 안팎) + 구별 지도목록으로 좌표 + 상세 페이지(규모·입주현황 표)"""
    j = ya_post('/yoHomeListJson.json', {'pageNum': 1, 'rowCount': 500, 'searchPresale': '', 'searchTheme': '', 'searchMovinHoman': '', 'searchHouseType': '', 'searchHouseForm': '', 'searchAdresGu': '', 'searchSil': '', 'searchWrd': ''})
    comps = {}
    for r in j.get('resultList') or []:
        code = str(r.get('homeCode'))
        comps[code] = {'code': code, 'name': r.get('homeName') or '', 'gu': r.get('adresGu') or '', 'addr': r.get('adres') or '', 'subway': r.get('optionSubway') or '',
                       'dep_lo': r.get('moneyDepositLow'), 'dep_hi_txt': r.get('fnMoneyDepositHigh'), 'dep_lo_txt': r.get('fnMoneyDepositLow'), 'rent_lo': r.get('moneyRentalLow'), 'rent_hi_txt': r.get('fnMoneyRentalHigh'), 'rent_lo_txt': r.get('fnMoneyRentalLow'),
                       'mc': [r.get('mcLow'), r.get('mcHigh')], 'room': r.get('roomTotArea'), 'vacant': r.get('silYn'), 'img': (f"https://soco.seoul.go.kr/coHouse/cmmn/file/fileDown.do?atchFileId={r.get('fileId')}&fileSn={r.get('fileSn')}" if r.get('fileId') else '')}
    log('청년안심 단지 목록:', len(comps))
    for gu in YA_GUS:
        try:
            m = ya_post('/maplist.json', {'searchWrd': gu, 'xpos': '', 'ypos': ''})
            for r in m.get('mapResultList') or []:
                code = str(r.get('homeCode'))
                c = comps.setdefault(code, {'code': code, 'name': r.get('homeName') or '', 'gu': r.get('adresGu') or '', 'addr': r.get('adres') or '', 'subway': r.get('optionSubway') or ''})
                try: c['lat'] = float(r.get('ypos')); c['lng'] = float(r.get('xpos'))
                except Exception: pass
                c['scale_tot'] = _won(r.get('scaleTot')); c['phone'] = r.get('managerPhone') or ''; c['homepage'] = r.get('homepage') or ''
        except Exception as e:
            log('청년안심 지도목록 실패', gu, repr(e))
        time.sleep(0.3)
    if details:
        for code, c in comps.items():
            try:
                d = ya_detail(code); c.update({k: v for k, v in d.items() if v not in ('', None, {}, [])})
            except Exception as e:
                log('청년안심 상세 실패', code, repr(e))
            time.sleep(0.4)
    log('청년안심 단지(좌표 있음):', sum(1 for c in comps.values() if c.get('lat')))
    return list(comps.values())

# ---------------- 제도가 바뀌는 글 지켜보기(2027-01-01) ----------------
# 2026-12-22~23 국토부 발표(빈 공공임대를 소득·자산 안 보고 모집 · 버팀목 대상 집 4억 · 보편형 임대)를 열흘 늦게 앎 — 공고 게시판만 봤기 때문.
# 모집공고가 아니라 '읽을 글'로만 올림: data/etc.json 'watch' → alerts.json k='gov'(알림·화면에는 안 나옴) → 매일 요약 때 Claude 가 읽고 data/claude_notes.json 'read' 에 넣음(안 읽으면 check_gap.py 가 잡음)
GOV_LIST = 'https://www.korea.kr/briefing/pressReleaseList.do'
GOV_WORDS = ('전세임대', '공공임대', '공적임대', '임대주택', '든든전세', '버팀목', '주거 안심', '민생 프로젝트', '경제정책방향')   # 뒤 셋: 12.22 발표는 제목·요약에 '임대'가 없어 앞의 낱말로는 안 걸렸음
GOV_BY = re.compile(r'국토교통부|금융위원회|재정경제부|국무조정실|기획예산처')
GOV_T = re.compile(r'임대|전세|월세|버팀목|행복주택|주거|주택 ?공급|청년.{0,14}(?:지원|정책|예산)|민생 ?프로젝트|경제정책방향|달라지')
LAW_LIST = (('https://www.molit.go.kr/USR/I0204/m_45/lst.jsp', 'https://www.molit.go.kr/USR/I0204/m_45/', '국토부 행정규칙'), ('https://www.molit.go.kr/USR/law/m_46/lst.jsp', 'https://www.molit.go.kr/USR/law/m_46/', '국토부 입법·행정예고'))
LAW_T = re.compile(r'공공주택|임대주택|전세임대|매입임대|주택도시기금|주거급여|민간임대')
LH_NOTI = 'https://apply.lh.or.kr/lhapply/apply/noti/an/list.do?slBbsKdCd=03&mi=1079'
LH_NOTI_T = re.compile(r'공실|빈집|예정\s*단지|모집\s*(?:예정|계획)|(?:자격|기준|요건)\s*완화|소득.{0,4}자산|보편형')
def gov_parse(html):   # 정책브리핑 보도자료 검색 결과
    out = []
    for a in BeautifulSoup(html, 'html.parser').select('a[href*="pressReleaseView.do"]'):
        m = re.search(r'newsId=(\d+)', a.get('href') or ''); s = a.find('strong'); sp = [x.get_text(' ', strip=True) for x in a.select('.source span')]
        if m and s and len(sp) >= 2: out.append({'key': 'gov:' + m.group(1), 'src': sp[1], 'title': ' '.join(s.get_text('', strip=False).split()), 'url': 'https://www.korea.kr/briefing/pressReleaseView.do?newsId=' + m.group(1), 'posted': sp[0][:10]})
    return out
def law_parse(html, base, src):   # 국토부 행정규칙 / 입법·행정예고 목록
    out = []
    for tr in BeautifulSoup(html, 'html.parser').select('table tbody tr'):
        a = tr.find('a', href=True); m = a and re.search(r'[?&](idx|r_id)=(\d+)', a['href']); d = re.search(r'20\d\d-\d\d-\d\d', tr.get_text(' '))
        if m: out.append({'key': 'law:' + ('r' if m.group(1) == 'r_id' else '') + m.group(2), 'src': src, 'title': ' '.join(a.get_text(' ', strip=True).split()), 'url': f'{base}dtl.jsp?{m.group(1)}={m.group(2)}', 'posted': d.group(0) if d else ''})
    return out
def lhnoti_parse(html):   # LH 청약플러스 공지사항(예정단지 공개 등)
    out = []
    for tr in BeautifulSoup(html, 'html.parser').select('table tbody tr'):
        a = tr.select_one('a[data-id1]'); d = re.search(r'20\d\d\.\d\d\.\d\d', tr.get_text(' ')); tds = [td.get_text(' ', strip=True) for td in tr.find_all('td')]
        if a: out.append({'key': 'lhn:' + a['data-id1'], 'src': 'LH 공지 ' + (tds[4] if len(tds) > 4 else ''), 'title': ' '.join(a.get_text(' ', strip=True).split()), 'url': LH_NOTI, 'posted': d.group(0).replace('.', '-') if d else ''})
    return out
GOV_KEY = {'gov:': 'gov', 'law:': 'law', 'lhn:': 'lhn'}   # 글 번호 앞머리 → 읽은 곳(정책브리핑 · 국토부 행정규칙·예고 · LH 공지)
def gov_watch(prev=(), days=21):
    """→ (글 목록, 다 읽은 곳 {'gov','law','lhn'}). 못 읽은 곳은 지난 목록(prev)을 그대로 두고 '읽음'에 안 넣음 — 2027-01-02 깃허브 기계가 korea.kr·molit.go.kr 에 못 붙어 40초씩 11번을 버린 뒤,
    LH 공지 한 곳만 읽고도 '다 읽음'으로 적으면서 목록을 비웠음(check_gap 도 '빠진 것 0')"""
    cut = (datetime.date.today() - datetime.timedelta(days=days)).isoformat(); got, done, seen = [], set(), set()
    def page(url, params=None): r = S.get(url, params=params, timeout=(12, 40)); r.raise_for_status(); return r.text
    jobs = {'gov': [(w, lambda w=w: [x for x in must(gov_parse(page(GOV_LIST, {'srchWord': w})), None) if GOV_BY.search(x['src']) and GOV_T.search(x['title'])]) for w in GOV_WORDS],
            'law': [(src, lambda u=url, b=base, s=src: [x for x in must(law_parse(page(u), b, s), s) if LAW_T.search(x['title'])]) for url, base, src in LAW_LIST],
            'lhn': [('LH 공지', lambda: [x for x in must(lhnoti_parse(page(LH_NOTI)), 'LH 공지') if LH_NOTI_T.search(x['title']) and not OTHER_REGION.search(x['title'] + x['src'])])]}
    n = {}
    def must(L, name):   # 표가 늘 있는 목록(국토부·LH)이 비면 못 읽은 것. 정책브리핑 낱말 검색은 0건일 수 있어 낱말을 다 합쳐 봄
        n['row'] = n.get('row', 0) + len(L)
        if name and not L: raise RuntimeError('목록이 비어 있음')
        return L
    for k, J in jobs.items():
        bad = 0; row = n.get('row', 0)
        for name, f in J:
            try: got += f(); time.sleep(0.6)
            except Exception as e:
                bad += 1; log('제도 글', k, name, repr(e)[:120])
                if bad >= 2: break   # 두 번 안 열리면 그 사이트는 이번엔 그만
        if not bad and n.get('row', 0) > row: done.add(k)
    got += [x for x in prev if GOV_KEY.get(x['key'][:4]) not in done]
    out = []
    for x in sorted(got, key=lambda x: x['posted'], reverse=True):
        nt = re.sub(r'[^0-9A-Za-z가-힣]', '', x['title'])
        if x['posted'] and x['posted'] < cut or nt in seen: continue
        seen.add(nt); out.append(x)
    log('제도 글:', len(out), '· 다 읽은 곳', sorted(done)); return out, done
