# -*- coding: utf-8 -*-
"""공고문 사본 — 알림 대상 공고(data/alerts.json log 의 send=true)의 게시글 본문과 첨부 공고문 PDF 글자를 data/notice_docs/ 에 남김.
왜: 매일 17:30 Claude 요약이 공고 사이트(SH·서울시 청년안심·LH)를 직접 열면 사용자가 매번 '웹사이트 허용'을 눌러야 함(2026-11-05).
    GitHub 러너가 받아 두면 Claude 는 저장소만 읽고 확인함 → 허용 창 없음. 공개 공고만 담음 — 개인정보 없음.
파일: data/notice_docs/<출처>-<번호>.txt (예: ya-6721.txt) — 머리말(제목·주소·게시·접수·받은 시각) → 게시글 본문 → 첨부 공고문(쪽마다 [p.N] = 공고문 N쪽)
      data/notice_docs/index.json — 공고마다 {file, title, url, fetched, pdfs:[{name, pages}], chars, err, one: '1세대 1주택만 신청' 규정이 적힌 쪽(0 본문 · null 못 찾음)}
첨부 고르기: 이름에 '공고문'이 든 PDF 먼저(없으면 첫 PDF), 최대 2개 · hwp/hwpx 는 글자를 못 꺼내 이름만 적음
      + 엑셀 '주택목록·주택내역'(LH 매입임대: 주택별 주소·전용면적·임대조건이 공고문 PDF엔 없고 이 엑셀에만 있음, 2026-12-14)은 표 글자로 붙임
사용: python tools/notice_docs.py [--days 45] [--force] [--key ya:6721 ...]"""
import os, re, io, sys, json, time, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sources import S, SH_VIEW, log
from bs4 import BeautifulSoup

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'notice_docs')
INDEX = os.path.join(OUT, 'index.json')
KST = datetime.timezone(datetime.timedelta(hours=9))
NOW = datetime.datetime.now(KST)
MAX_PDF = 25_000_000      # 첨부 하나 25MB 까지
MAX_CHARS = 150_000       # 사본 하나 15만 자까지(공고문 40쪽쯤)
KEEP_DAYS = 60            # 알림 기록이 이보다 오래된 사본은 지움
SH_DL = 'https://www.i-sh.co.kr/app/com/file/innoFD.do'
YA_HOST = 'https://soco.seoul.go.kr'
LH_HOST = 'https://apply.lh.or.kr'

def load(f, default):
    try: return json.load(open(f, encoding='utf-8'))
    except Exception: return default

def clean(t):
    t = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', t or '')        # PDF 에서 섞여 나오는 제어 문자(grep 이 이진 파일로 봄)
    return re.sub(r'[ \t\u00a0]+', ' ', re.sub(r'\n{3,}', '\n\n', t)).strip()

# 가구원수별 월평균소득 표(도시근로자 소득 기준)의 금액은 사본에서 가림 — 판단엔 '소득 120% 이하' 같은 비율만 쓰고,
# 사이트 규칙상 가구원수별 기준 금액은 공개 파일에 두지 않음. 임대조건 표(보증금 수천만 원·월세 수십만 원)는 그대로 둠
AMT = re.compile(r'\d{1,2},\d{3},\d{3}')
def _inc(a): v = int(a.replace(',', '')); return 3_000_000 <= v < 15_000_000
def mask_income(t):
    out = []
    for ln in t.split('\n'):
        a = [x for x in AMT.findall(ln) if _inc(x)]
        if a and (re.search(r'소득|가구|%|\(\d인\)', ln) or len(a) >= 2 and not re.search(r'재공급|신규공급|[가-힣]+구\s|㎡|형\s|층', ln)):   # 같은 줄의 1인 가구 금액(200만 원대)도 같이 가림 — 그 칸만 남아 있던 것(2026-12-28)
            ln = AMT.sub(lambda m: '○,○○○,○○○' if 1_500_000 <= int(m.group(0).replace(',', '')) < 15_000_000 else m.group(0), ln)
        out.append(ln)
    return '\n'.join(out)

def pick(files):
    """files = [(이름, 받는 함수)] → 공고문 PDF 먼저, 최대 2개. 나머지는 이름만"""
    pdf = [f for f in files if f[0].lower().endswith('.pdf')]
    main = [f for f in pdf if '공고문' in f[0] or '모집공고' in f[0]] or pdf[:1]
    rest = [f for f in pdf if f not in main]
    return (main + rest)[:2], [f[0] for f in files if f not in (main + rest)[:2]]

def pdf_text(data):
    try: return pdf_plumb(data)
    except Exception as e:   # pdfplumber 가 'Unexpected EOF' 로 못 여는 파일(2026-12-31 청년안심 9건 중 3건) → 다른 것으로 읽음. 가로로 긴 쪽은 왼쪽 반·오른쪽 반 순서로
        import fitz
        pages = []
        for i, pg in enumerate(fitz.open(stream=data, filetype='pdf'), 1):
            r = pg.rect; h = [fitz.Rect(r.x0, r.y0, r.x0 + r.width / 2, r.y1), fitz.Rect(r.x0 + r.width / 2, r.y0, r.x1, r.y1)] if r.width > r.height else [r]
            pages.append(f'[p.{i}]\n' + clean('\n'.join(pg.get_text('text', clip=c, sort=True) for c in h)))
        if not any(len(p) > 60 for p in pages): raise RuntimeError(f'글자 없는 PDF(그림) — {e!r}')
        return pages

def pdf_plumb(data):
    import pdfplumber
    pages = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for i, pg in enumerate(pdf.pages, 1):
            try: t = pg.extract_text() or ''
            except Exception as e: t = f'(이 쪽 글자 못 꺼냄: {type(e).__name__})'
            pages.append(f'[p.{i}]\n{clean(t)}')
    return pages

def get_raw(url, headers=None):
    r = S.get(url, timeout=150, headers=headers or {}); r.raise_for_status()
    if len(r.content) > MAX_PDF: raise RuntimeError(f'첨부가 너무 큼({len(r.content) // 1_000_000}MB)')
    return r.content

def is_list_xls(name): return name.lower().endswith(('.xlsx', '.xls')) and bool(re.search(r'주택목록|주택내역|공급주택|주택리스트', name))

def xls_text(data):   # 엑셀 → 시트마다 줄(칸은 ' | ')
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    out = []
    for ws in wb.worksheets:
        out.append(f'[시트 {ws.title}]')
        for row in ws.iter_rows(values_only=True):
            cells = ['' if v is None else str(v).strip() for v in row]
            while cells and not cells[-1]: cells.pop()
            if cells: out.append(' | '.join(cells))
    return clean('\n'.join(out))

def get_pdf(url, headers=None):
    r = S.get(url, timeout=150, headers=headers or {}); r.raise_for_status()
    if len(r.content) > MAX_PDF: raise RuntimeError(f'첨부가 너무 큼({len(r.content) // 1_000_000}MB)')
    if not r.content.startswith(b'%PDF'): raise RuntimeError(f'PDF 아님({len(r.content)}바이트)')
    return r.content

# ---------- 출처별: 게시글 본문 + 첨부 목록 ----------
def ya_page(url):          # 서울시 청년안심 모집공고 게시판(BMSR00015) 글
    r = S.get(url, timeout=60); r.raise_for_status()
    soup = BeautifulSoup(r.text, 'html.parser')
    box = soup.select_one('div.board_cont') or soup.select_one('#printArea') or soup.body
    body = box.get_text('\n', strip=True) if box else ''
    files = []
    for a in soup.select('span.file a[href*="fileDown.do"]'):
        name = a.get_text(' ', strip=True); href = a.get('href') or ''
        if not name or any(name == f[0] for f in files): continue
        u = href if href.startswith('http') else YA_HOST + href
        files.append((name, (lambda u=u: get_pdf(u, {'Referer': url}))))
    return body, files

def sh_page(seq, url):     # SH 인터넷청약 공고 게시판(m_241) 글 — 첨부는 view.do 의 downList → innoFD.do (update_rates.py 와 같은 방법)
    r = S.get(url or SH_VIEW.format(seq=seq), timeout=60); r.raise_for_status()
    html = r.text
    m = re.search(r'<td[^>]*class="[^"]*cont[^"]*"[^>]*>([\s\S]*?)</td>', html)
    body = BeautifulSoup(m.group(1), 'html.parser').get_text('\n', strip=True) if m else ''
    files = []
    d = re.search(r'downList\s*[:=]\s*(\[[\s\S]*?\])\s*[,;}]', html)
    try: lst = json.loads(d.group(1)) if d else []
    except Exception: lst = []
    for f in lst:
        name = f.get('oriFileNm') or ''
        if not name: continue
        p = {'brdId': f.get('brdId') or 'GS0401', 'seq': f.get('seq') or seq, 'fileTp': 'A', 'fileSeq': f.get('fileSeq') or '1'}
        files.append((name, (lambda p=p: get_pdf(SH_DL + '?' + '&'.join(f'{k}={v}' for k, v in p.items()), {'Referer': SH_VIEW.format(seq=seq)}))))
    return body, files

def lh_page(url):          # LH 청약플러스 공고 상세 — '공고문' 칸의 fileDownLoad('번호') → /lhapply/lhFile.do?fileid=번호
    r = S.get(url, timeout=90, headers={'Referer': LH_HOST + '/lhapply/apply/wt/wrtanc/selectWrtancList.do?mi=1026'}); r.raise_for_status()
    soup = BeautifulSoup(r.text, 'html.parser')
    for s in soup(['script', 'style']): s.decompose()
    box = soup.select_one('div.bbsV_cont') or soup.select_one('#sub_container') or soup.body
    body = box.get_text('\n', strip=True) if box else ''
    files = []
    for dl in soup.select('div.bbsV_atchmnfl dl'):
        dt = dl.find('dt'); lab = dt.get_text(strip=True) if dt else ''
        for a in dl.select('a[href*="fileDownLoad"]'):
            m = re.search(r"fileDownLoad\('(\d+)'\)", a.get('href') or ''); name = a.get_text(' ', strip=True)
            if not m or not name: continue
            if lab == '공고문' and '공고문' not in name: name = '공고문 ' + name
            u = LH_HOST + '/lhapply/lhFile.do?fileid=' + m.group(1)
            files.append((name, (lambda u=u, x=is_list_xls(name): (get_raw if x else get_pdf)(u, {'Referer': url}))))
    return body, files

def hug_page(url):         # HUG 든든전세 공지 글 — 첨부는 /khugcms/board/skin_jeonse/download.jsp
    r = S.get(url, timeout=60, headers={'Referer': 'https://www.khug.or.kr/jeonse/index.jsp'}); r.raise_for_status()
    soup = BeautifulSoup(r.content.decode('cp949', 'ignore'), 'html.parser')
    for s in soup(['script', 'style']): s.decompose()
    t = soup.get_text('\n', strip=True); i = t.find('든든전세주택 제'); j = t.find('이전글', i if i > 0 else 0)
    files = []
    for a in soup.select('a[href*="download.jsp"]'):
        name = a.get_text(' ', strip=True); u = a.get('href') or ''
        if name and not any(name == f[0] for f in files): files.append((name, (lambda u='https://www.khug.or.kr' + u if u.startswith('/') else u: get_pdf(u, {'Referer': url}))))
    for a in soup.select('a[href*="jeonse_notice_"][href$=".pdf"]')[:1]:   # 집 목록 화면(모집 기간)의 '입주자 모집공고문' — 회차마다 jeonse_notice_YYMMDD.pdf
        u = a.get('href'); u = 'https://www.khug.or.kr' + u if u.startswith('/') else u; files.append(('HUG 든든전세 입주자 모집공고문 ' + u.rsplit('/', 1)[-1], (lambda u=u: get_pdf(u, {'Referer': url}))))
    return t[i if i > 0 else 0: j if j > 0 else len(t)], files

def fetch(e):
    key = e['key']; src, _, num = key.partition(':'); url = e.get('url') or ''
    if src == 'ya': body, files = ya_page(url)
    elif src == 'hug': body, files = hug_page(url)
    elif src == 'ah': body, files = f"{e.get('title') or ''}\n(청약홈 목록에서 잡은 공고 — 공고문은 청약홈 상세·사업자 홈페이지에 있음)", []
    elif src == 'sh': body, files = sh_page(num, url)
    elif src == 'lh': body, files = lh_page(url)
    else: raise RuntimeError('모르는 출처 ' + src)
    xls = [f for f in files if is_list_xls(f[0])][:1]
    use, other = pick(files)
    other = [n for n in other if not any(n == f[0] for f in xls)]
    parts, pdfs, errs, free = [], [], [], 0
    for name, get in use:
        try:
            pages = pdf_text(get()); time.sleep(0.6)
            t = '\n'.join(pages); lst = bool(re.search(r'주택\s*목록', name))   # 주택목록 = 집마다 보증금·월세 — 소득 표가 아니니 가리지도 자르지도 않음(2026-12-28 매입임대 2차: 보증금이 ○로 가려지고 뒤쪽 45호가 잘렸음)
            if lst: free += len(t)
            parts.append(f'== 첨부 공고문: {name} ({len(pages)}쪽 — [p.N] = 이 파일 N쪽) ==\n' + (t if lst else mask_income(t))); pdfs.append({'name': name, 'pages': len(pages)})
        except Exception as ex:
            errs.append(f'{name}: {ex}'[:200])
    for name, get in xls:
        try:
            t = xls_text(get()); time.sleep(0.6)
            parts.append(f'== 첨부 주택목록(엑셀): {name} — 칸은 " | "로 나눔 ==\n' + t); pdfs.append({'name': name, 'pages': 0, 'xls': True})
        except Exception as ex:
            errs.append(f'{name}: {ex}'[:200])
    head = '\n'.join([f'공고 key: {key}', f"제목: {e.get('title') or ''}", f'주소: {url}', f"출처: {e.get('src') or ''} · 게시 {e.get('posted') or '?'}" + (f" · 접수 {e['apply']}" if e.get('apply') else ''),
                      f"받은 시각: {NOW.strftime('%Y-%m-%d %H:%M KST')} (GitHub 러너가 공고 사이트에서 받음 — tools/notice_docs.py)",
                      ('받지 않은 첨부(이름만): ' + ' / '.join(other)) if other else '', ('받기 실패: ' + ' / '.join(errs)) if errs else ''])
    if key.startswith('sh:') and re.search('행복주택|국민임대', e.get('title') or '') and re.search('입주자 ?모집', e.get('title') or ''):   # 2026-12-23 3차 때 빠뜨림 → 공고문을 읽는 Claude 가 바로 보게
        head += '\n[할 일] 이 회차의 청년 8평↑ 단지를 지도 단지표(index.html PLACES·NOTICES, update_notices.py KNOWN)에 넣고 → update-facts·update-bld·update-pamphlets·update-thumbs 를 돌린 뒤 → python tools/check_gap.py 가 0건이 될 때까지(CAD 도면뿐이면 data/plan_easy.json 에 쉬운 평면도를 그림) — 사용자 2026-12-23 "재발 안하게 해라"'
    elif key.startswith('sh:') and '장기전세' in (e.get('title') or '') and '모집' in e['title']:   # 2026-12-25 52차 때 지도에 없던 것
        head += '\n[할 일] 전세금 3억 이하(청년 버팀목 대상) · 8평↑ 단지를 data/jeon.json 에 새 회차로 바꿔 넣고(칸은 지금 파일 그대로: 단지·주소·순위·형·전용·전세금·모집·쪽 + SH 직전 회차 커트라인 PDF + 전자팸플릿 평면도) → update-bld 로 주차·건물 → python tools/check_gap.py 0건까지. 내 배점과 지난 커트라인을 꼭 견줘 보고 말할 것(52차 때 안 보고 추천했다가 틀림)'
    elif key.startswith('sh:') and re.search(r'차\s*청년\s*매입임대주택\s*입주자\s*모집공고', e.get('title') or '') and '여성' not in e['title']:   # 2026-12-28 2차부터 자동
        head += '\n[할 일] 집은 tools/mi_round.py --auto 가 자동으로 지도에 넣음(data/mi_round.json) — 확인 글(claude_notes)에 접수·물량(8평↑·10평↑)·금액 기준·1인 1주택을 적고, data/sched_fix.json 에 발표·계약·입주 날짜, 그다음 gh workflow run update-bld.yml -f mode=run(준공·주차) · update-miphotos.yml(사진·평면도)을 돌릴 것. 새 주소 좌표는 data/mi_geo.json 에(없으면 화면이 그때그때 찾음)'
    elif key.startswith('sh:') and '모집' in (e.get('title') or '') and '특화형' not in e['title']:
        head += '\n[할 일] 지도에 자동으로 안 올라가는 종류 — 조건에 맞는 집이 있으면 단지를 지도에 넣고 python tools/check_gap.py 가 0건이 될 때까지. 안 맞으면 어느 칸이 왜 안 맞는지 공고문 확인 글에 적고 형님께 말할 것(말 없이 빼지 않음 — 사용자 2026-12-25)'
    elif key.startswith('ya:'):   # 2026-12-27 '공고 예상 체크해제했는데 이건 뭐지?' — 건물 표엔 10평대가 있는데 이번 공고엔 5.9평 1세대뿐이었음
        head += '\n[할 일] data/claude_notes.json 의 이 공고에 u 칸(공급표를 옮긴 것 — 청년이 넣을 수 있는 집만)을 꼭 적음: "u": [{"k": "일반" 또는 "특별", "ty": 형, "m2": 전용㎡, "ho": 호수(적혀 있으면), "n": 세대(예비자면 뺌), "pg": 공고문 쪽, "p": [[보증금 만원, 월세 만원], …전환 비율마다]}] — 지도가 이 칸으로 이번에 나온 집의 평형·월부담을 셈(없으면 건물 전체 표로 셈)'
    txt = clean(head) + '\n(가구원수별 월평균소득 표의 금액은 ○,○○○,○○○ 로 가림 — 공고문 원문 참고)\n\n== 게시글 본문 ==\n' + clean(body)[:20000]
    txt = mask_income(txt) + ('\n\n' + '\n\n'.join(parts) if parts else '\n\n(첨부 공고문 PDF 없음 — 본문만)')
    if len(txt) > MAX_CHARS + free: txt = txt[:MAX_CHARS + free] + '\n\n(… 15만 자에서 자름)'
    return txt, pdfs, errs

# 한 공고에서 몇 곳까지 신청할 수 있는지 — '1세대(1인) 1주택 … 신청 … 중복이면 무효·탈락'이 적힌 쪽(0 = 게시글 본문). 지도 목록 '공고별' 묶음 제목의 '이 중 1곳만 신청'(2026-12-27)
ONE = re.compile(r'\[p\.(\d+)\]|1\s*(?:세대|인|가구)\s*(?:\([^)\n]{0,40}\))?\s*(?:당\s*)?1\s*(?:주택형|주택|호|채)(?:\([^)\n]{0,12}\))?[^.\n]{0,40}?(?:신청|청약)')
def one_rule(t):
    pg = 0
    for m in ONE.finditer(t):
        if m.group(1): pg = int(m.group(1)); continue
        if re.search(r'무효|탈락|불가|만\s*(?:신청|청약)', t[max(0, m.start() - 60):m.end() + 140]): return pg
    return None

def main():
    days = 45; force = '--force' in sys.argv; keys = []
    a = sys.argv[1:]
    for i, x in enumerate(a):
        if x == '--days' and i + 1 < len(a): days = int(a[i + 1])
        if x == '--key' and i + 1 < len(a): keys += [k for k in a[i + 1].split(',') if k]
    os.makedirs(OUT, exist_ok=True)
    base = [k[5:] for k in keys if re.fullmatch(r'base:\d+', k)]; keys = [k for k in keys if not k.startswith('base:')]   # base:번호 = 지난 SH 공고문(대조용) — data/notice_docs/base/ 에 두고 목록·일정·화면에는 안 씀(tools/check_hand.py 가 읽음, 2026-12-30)
    for n in base:
        try:
            txt, pdfs, errs = fetch({'key': 'sh:' + n, 'url': SH_VIEW.format(seq=n), 'title': '', 'src': 'SH(지난 공고 — 대조용)', 'posted': ''}); os.makedirs(os.path.join(OUT, 'base'), exist_ok=True)
            open(os.path.join(OUT, 'base', f'sh-{n}.txt'), 'w', encoding='utf-8').write(txt + '\n'); log('base doc', n, len(txt), [q['name'] for q in pdfs], errs or '')
        except Exception as ex: log('base doc fail', n, repr(ex)[:200])
        time.sleep(0.8)
    if base and not keys: return
    idx = (load(INDEX, {}) or {}).get('items') or {}
    log_ = (load(os.path.join(ROOT, 'data', 'alerts.json'), {}) or {}).get('log') or []
    cut = (NOW - datetime.timedelta(days=days)).strftime('%Y-%m-%d')
    want = {}
    for e in log_:
        if not e.get('key') or not e.get('url'): continue
        if keys:
            if e['key'] in keys: want[e['key']] = e
        elif (e.get('send') or e.get('k') in ('ask', 'fix')) and (e.get('at') or '') >= cut: want[e['key']] = e   # ask = 처음 보는 종류의 글, fix = 정정본 — Claude 가 읽어야 하므로 사본을 받음
    if any(k not in want for k in keys):   # 직접 지정한 key 는 알림 대상이 아니어도(장기전세 등) 게시판 목록에서 찾아 받음
        for x in (load(os.path.join(ROOT, 'data', 'notices.json'), {}) or {}).get('items') or []:
            k = 'sh:' + str(x.get('seq') or '')
            if k in keys and k not in want and x.get('url'): want[k] = {'key': k, 'url': x['url'], 'title': x.get('title') or '', 'src': 'SH ' + (x.get('cat') or ''), 'posted': x.get('date') or ''}
        for k in keys:   # 청년안심 옛 글(알림 기록 전)도 번호만으로 받음 — '올해 이 단지가 투룸을 몇 번 모집했나'처럼 지난 공고를 세어 볼 때(2026-12-30)
            if k not in want and re.fullmatch(r'ya:\d+', k): want[k] = {'key': k, 'url': YA_HOST + '/youth/bbs/BMSR00015/view.do?boardId=' + k[3:] + '&menuNo=400008', 'title': '', 'src': '청년안심(지난 글)', 'posted': ''}
    done = 0
    for key, e in want.items():
        fn = re.sub(r'[^a-z0-9]+', '-', key.lower()).strip('-') + '.txt'; path = os.path.join(OUT, fn)
        old = idx.get(key) or {}
        if not force and os.path.exists(path) and old.get('pdfs'): continue            # 공고문까지 받은 것은 다시 안 받음
        if not force and old.get('tries', 0) >= 6 and os.path.exists(path): continue    # 첨부가 끝내 안 받아지는 글은 6번까지만
        try:
            txt, pdfs, errs = fetch(e)
            open(path, 'w', encoding='utf-8').write(txt + '\n')
            idx[key] = {'file': 'data/notice_docs/' + fn, 'title': e.get('title') or '', 'url': e.get('url'), 'fetched': NOW.strftime('%Y-%m-%d %H:%M KST'), 'pdfs': pdfs, 'chars': len(txt), 'tries': old.get('tries', 0) + 1, 'err': ' / '.join(errs)[:300]}
            done += 1; log('notice doc', key, len(txt), 'chars', [p['name'] for p in pdfs], errs or '')
        except Exception as ex:
            idx[key] = dict(old, tries=old.get('tries', 0) + 1, err=('받기 실패: ' + repr(ex))[:300], title=e.get('title') or '', url=e.get('url'))
            log('notice doc fail', key, repr(ex)[:200])
        time.sleep(0.8)
    # 정리: 알림 기록이 KEEP_DAYS 넘게 지난 사본은 지움
    recent = {e['key'] for e in log_ if e.get('key') and (e.get('at') or '') >= (NOW - datetime.timedelta(days=KEEP_DAYS)).strftime('%Y-%m-%d')}
    for key in list(idx):
        if key in recent or key in keys or (idx[key].get('fetched') or '') >= (NOW - datetime.timedelta(days=KEEP_DAYS)).strftime('%Y-%m-%d'): continue
        f = os.path.join(ROOT, idx[key].get('file') or '')
        if idx[key].get('file') and os.path.exists(f): os.remove(f)
        del idx[key]
    for key, v in idx.items():   # 1곳만 신청 규정의 쪽수(못 찾으면 null)
        if 'one' in v or not v.get('file'): continue
        try: v['one'] = one_rule(open(os.path.join(ROOT, v['file']), encoding='utf-8').read())
        except OSError: pass
    idx = dict(sorted(idx.items()))
    json.dump({'about': '알림 대상 공고의 공고문 사본(tools/notice_docs.py, GitHub 러너가 받음) — 매일 Claude 요약이 웹사이트를 열지 않고 이걸로 확인. [p.N] = 첨부 공고문 N쪽',
               'updated': NOW.strftime('%Y-%m-%d %H:%M KST'), 'items': idx}, open(INDEX, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('notice docs: want', len(want), 'fetched', done)

if __name__ == '__main__':
    main()
