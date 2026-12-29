# -*- coding: utf-8 -*-
"""SH 가 글을 지우고 같은 공고를 새 번호로 다시 올린 것 → 옛 번호에 적어 둔 것을 새 번호로 옮김.
2026-12-29 17:05 3차 청년안심 공고가 315688 → 315784 로 바뀌자(단지 이름 한 곳만 고침) 새 번호엔 Claude 확인 글이 없어서
이 공고로 지도에 올라와 있던 단지가 한꺼번에 빠지고, 옛 번호 카드는 하나 더 남아 있었음.

판정 — 넷 다 맞을 때만: 제목이 같음(정정·재공고 같은 말은 떼고) · 게시일 차이 14일 안 · 옛 글이 게시판 목록(notices.json list_ids, 최근 30건 안팎)에 없음
       · 옛 글의 게시일이 그 목록이 닿는 날짜 안(목록 밖으로 밀려났을 뿐인 옛 글을 '지웠다'고 보지 않게)
옮기는 것 — 손으로 적은 자료(FILES)의 글 번호 · claude_notes.json 확인 글(새 번호에 이미 쓴 글이 있으면 옛것만 지움) · notices.json known(단지표가 들어간 공고)
          · alerts.json: 옛 기록은 send 를 끄고 rep = 새 번호, 새 기록엔 rep = 옛 번호 → 매일 요약이 '새 공고'로 세지 않고 두 사본(data/notice_docs)을 비교해 바뀐 곳만 말함
사용: python tools/repost.py [--dry-run]   (update-notices 가 update_notices.py 뒤·notify_new.py 앞에서 돌림)"""
import datetime, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = ('jeon.json', 'mi_special.json', 'sched_fix.json', 'mi_pick.json', 'mi_photos.json', 'plan_easy.json', 'plan_easy/index.json', 'happy_conv.json', 'kook_conv.json')
DAYS = 14


def path(f): return os.path.join(ROOT, 'data', f)
def load(f, d=None):
    try: return json.load(open(path(f), encoding='utf-8'))
    except FileNotFoundError: return d
def dump(f, j): json.dump(j, open(path(f), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
def norm(t): return re.sub(r'정정|수정|재공고|재게시|[\s()\[\]<>「」『』·.,~\-_/:]', '', t or '')


def pairs(n, log_):
    """(옛 번호, 새 번호) 목록"""
    on = set(map(str, (n.get('list_ids') or {}).get('sh') or []))
    rows = [x for x in n.get('items') or [] if str(x.get('seq')) in on and x.get('date')]
    if not rows: return []
    low = min(x['date'] for x in rows); done = {e.get('key') for e in log_ if e.get('k') == 'rep'}; out = []
    for x in sorted((x for x in rows if x.get('kind') == '공고'), key=lambda x: int(x['seq'])):
        for e in log_:
            k = str(e.get('key') or ''); o, p = k[3:], str(e.get('posted') or '')
            if not k.startswith('sh:') or not o.isdigit() or k in done or o in on or int(o) >= int(x['seq']): continue
            if norm(e.get('title')) != norm(x['title']) or not p > low: continue
            if abs((datetime.date.fromisoformat(x['date']) - datetime.date.fromisoformat(p[:10])).days) > DAYS: continue
            out.append((o, str(x['seq']))); done.add(k)
    return out


def move(o, q, day):
    """옛 번호 o → 새 번호 q. 바뀐 파일 이름을 돌려줌"""
    ch = []; rx = re.compile(r'(sh:|"S|seq=|"seq": ?"?)' + o + r'(?!\d)')
    for f in FILES:
        if not os.path.exists(path(f)): continue
        t = open(path(f), encoding='utf-8').read(); u = rx.sub(lambda m: m.group(1) + q, t)
        if u != t: json.loads(u); open(path(f), 'w', encoding='utf-8').write(u); ch.append(f)
    c = load('claude_notes.json', {}) or {}; it = c.get('items') or {}
    if 'sh:' + o in it:
        if 'sh:' + q in it: del it['sh:' + o]
        else:   # 자리를 그대로 두고 이름만 바꿈(맨 위에 새로 넣으면 같은 때 올린 Claude 글과 부딪힘)
            x = it['sh:' + o]; x['url'] = str(x.get('url') or '').replace('seq=' + o, 'seq=' + q)
            x['chk'] = (x.get('chk') or '') + f' · {day} SH가 같은 공고를 새 번호로 다시 올림 — 이 줄은 처음 글을 본 것, 바뀐 곳은 아직 확인 전'
            c['items'] = {('sh:' + q if k == 'sh:' + o else k): v for k, v in it.items()}
        dump('claude_notes.json', c); ch.append('claude_notes.json')
    return ch


def main():
    n, al = load('notices.json', {}), load('alerts.json', {}); log_ = al.get('log') or []; P = pairs(n, log_)
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))); day = f'{now.month}.{now.day}'
    if '--dry-run' in sys.argv: print('다시 올린 공고', P); return P
    for o, q in P:
        ch = move(o, q, day)
        if o in (n.get('known') or {}): n['known'][q] = n['known'][o]; dump('notices.json', n); ch.append('notices.json known')
        for e in log_:
            if e.get('key') == 'sh:' + o: e.update(send=False, k='rep', rep='sh:' + q); e.pop('judge', None)
            elif e.get('key') == 'sh:' + q: e['rep'] = 'sh:' + o
        dump('alerts.json', al); print('다시 올린 공고', o, '→', q, '· 옮긴 곳', ch)
    if not P: print('다시 올린 공고 없음')
    return P


if __name__ == '__main__':
    main()
