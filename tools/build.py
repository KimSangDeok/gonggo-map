# -*- coding: utf-8 -*-
"""index.html 이나 손으로 적은 자료를 고친 뒤 올리기 전에: ① 손으로 적은 숫자를 원문과 대조(check_hand · check_truth) — 하나라도 안 맞으면 여기서 멈추고 판 번호를 안 바꿈
② 스크립트 문법(node --check) ③ 화면 판 번호(SITE_BUILD)와 version.json 을 새로 적음(열어 둔 화면은 version.json 을 보고 새 판을 알아챔).
올릴 때는 tools/hooks/pre-push 가 같은 검사를 한 번 더 함(git config core.hooksPath tools/hooks). 사용: python tools/build.py [--check]   (--check = 검사만, 판 번호는 맞는지만 봄)"""
import hashlib, json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); F = os.path.join(ROOT, 'index.html'); t = open(F, encoding='utf-8').read()
old = re.search(r"SITE_BUILD\s*=\s*'([0-9a-f]{12})'", t).group(1); z = t.replace(old, '__BUILD__'); new = hashlib.sha1(z.encode()).hexdigest()[:12]; only = '--check' in sys.argv
sys.path.insert(0, os.path.join(ROOT, 'tools')); import check_hand, check_truth
bad, cnt = check_hand.run(); out = []; check_truth.check(out); bad += [(o['k'], o['what'], o['why']) for o in out]
for k, a, b in bad: print(f'[{k}] {a} — {b}'[:400])
if bad: sys.exit(f'손으로 적은 값 {sum(cnt.values()):,}개 중 {len(bad)}개가 원문과 안 맞음 — 고치기 전엔 못 올림(원문이 맞게 읽힌 값이면 까닭과 함께 data/check_ok.json 에)')
print(f'손으로 적은 값 {sum(cnt.values()):,}개 대조 — 안 맞음 0')
js = max(re.findall(r'<script(?![^>]*src)[^>]*>(.*?)</script>', t, re.S), key=len)
with tempfile.NamedTemporaryFile('w', suffix='.js', encoding='utf-8', delete=False) as f: f.write(js)
r = subprocess.run(['node', '--check', f.name], capture_output=True, text=True); os.remove(f.name)
if r.returncode: sys.exit('문법 틀림 — 판 번호 안 바꿈\n' + r.stderr[:800])
if only:
    if old != new or json.load(open(os.path.join(ROOT, 'version.json'))).get('build') != new: sys.exit(f'판 번호가 옛것({old}) — python tools/build.py 를 돌리고 다시 커밋할 것')
    print('판 번호', new, '맞음'); sys.exit(0)
open(F, 'w', encoding='utf-8').write(z.replace('__BUILD__', new)); json.dump({'build': new}, open(os.path.join(ROOT, 'version.json'), 'w')); print(old, '→', new)
