# -*- coding: utf-8 -*-
"""index.html 을 고친 뒤 올리기 전에: 화면 판 번호(SITE_BUILD)와 version.json 을 새로 적고, 스크립트 문법을 봄(node --check). 열어 둔 화면은 version.json 을 보고 새 판을 알아챔."""
import hashlib, json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); F = os.path.join(ROOT, 'index.html'); t = open(F, encoding='utf-8').read()
old = re.search(r"SITE_BUILD\s*=\s*'([0-9a-f]{12})'", t).group(1); z = t.replace(old, '__BUILD__'); new = hashlib.sha1(z.encode()).hexdigest()[:12]
js = max(re.findall(r'<script(?![^>]*src)[^>]*>(.*?)</script>', t, re.S), key=len)
with tempfile.NamedTemporaryFile('w', suffix='.js', encoding='utf-8', delete=False) as f: f.write(js)
r = subprocess.run(['node', '--check', f.name], capture_output=True, text=True); os.remove(f.name)
if r.returncode: sys.exit('문법 틀림 — 판 번호 안 바꿈\n' + r.stderr[:800])
open(F, 'w', encoding='utf-8').write(z.replace('__BUILD__', new)); json.dump({'build': new}, open(os.path.join(ROOT, 'version.json'), 'w')); print(old, '→', new)
