#!/usr/bin/env python3
"""상상도 한 장: 왼쪽 = HUG 원본 도면(선만 또렷하게), 오른쪽 = 같은 크기로 바로 위에서 본 입체(tools/room3d.py view=plan) — python tools/room3d_sheet.py <plan.png 이 있는 폴더> [크게 뽑을 파일.jpg]
방마다 그린 그림(현관·거실·방·욕실에 서서 본 것)은 2026-12-30 '방마다 상세까지는 필요 없겠다'로 뺌. 그림 안에 '상상도 · 실제 모습 아님'을 적음(그림만 따로 저장돼도 실제 사진으로 오해하지 않게).
내는 것: data/room3d/<번호>.jpg(큰 것)·_t.jpg(상세에 보이는 것) · data/room3d.json(사이트가 읽음 — index.html jeonHtml)"""
import json, os, subprocess, sys, tempfile
from PIL import Image, ImageFilter
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SRC = os.path.abspath(sys.argv[1]); OUT = os.path.join(ROOT, 'data', 'room3d'); os.makedirs(OUT, exist_ok=True)
NO, NAME, SUB = '2024177195', '마곡사이언스파크뷰 11층 1101호', '전용 30.56㎡(9.2평)'
MM, OX, OY = 15.75, 157, 137.5   # 도면 그림 1px = 15.75mm, 왼쪽 위 벽 중심선 자리(px) — data/plan_easy.json grid 와 같음
# 이름표: [글, 덧글, 도면 x, y(m), 글자 크기]
L = [('방', '2.7×2.5m', 2.05, 1.62, 38), ('거실 겸 주방', '약 2.7×3.3m', 1.42, 5.22, 38), ('욕실', '폭 0.8m', .49, 7.42, 31), ('현관', '', 2.33, 8.36, 31), ('붙박이장', '', 3.12, 1.05, 29), ('수납장', '', 3.12, 4.35, 29), ('냉장고', '', 3.12, 5.08, 29), ('수납', '', 1.38, 6.42, 29), ('수납', '', 1.38, 7.90, 29), ('신발장', '', 3.12, 8.15, 29)]
PW, PH, PM, PX, PY = 1000, 2260, 4.10, 1.77, 4.315   # view=plan 의 가로·세로(px)·담는 폭(m)·가운데


def cad():   # 원본 도면을 입체와 같은 자리·크기로 — 선만 또렷하게, 옆집·복도 선은 흐리게
    im = Image.open(os.path.join(ROOT, 'data', 'hug_plans', NO + '_u.jpg')).convert('L'); pad = Image.new('L', (im.width + 40, im.height + 40), 255); pad.paste(im, (20, 20)); hm = PM * PH / PW
    b = [20 + OX + (PX - PM / 2) * 1000 / MM, 20 + OY + (PY - hm / 2) * 1000 / MM, 20 + OX + (PX + PM / 2) * 1000 / MM, 20 + OY + (PY + hm / 2) * 1000 / MM]
    a = np.asarray(pad.transform((PW * 2, PH * 2), Image.EXTENT, b, Image.BICUBIC).filter(ImageFilter.GaussianBlur(3.2))).astype(float); v = np.clip((a - 118) / 96, 0, 1); v = 28 + v * v * (3 - 2 * v) * 227
    k = PW * 2 / PM; m = np.ones_like(v) * .22; X = lambda x: int((x - PX) * k + PW); Y = lambda y: int((y - PY) * k + PH); m[max(0, Y(-.16)):Y(8.80), X(-.10):X(3.62)] = 1
    return Image.fromarray((255 - (255 - v) * m).astype('uint8')).resize((PW, PH), Image.LANCZOS).convert('RGB')


def page(d):
    cad().save(d + '/cad.png'); s = .76; w, hh = PW * s, PH * s; x1, x2, y0 = 50, 50 + w + 60, 176; k = PW / PM * s; H = round(y0 + hh + 84)
    at = lambda c, x, y: ((x1, x2)[c] + w / 2 + (x - PX) * k, y0 + hh / 2 + (y - PY) * k)
    h = f'<div style="position:relative;width:1680px;height:{H}px"><div style="position:absolute;left:50px;top:26px;font-size:46px;font-weight:800">{NAME} <span style="font-size:36px;font-weight:600;color:#4A5563">{SUB}</span></div>'
    for x, a, c in ((x1, 'HUG 원본 도면', '#1F2328'), (x2, '상상도 · 실제 모습 아님', '#B3262B')): h += f'<div style="position:absolute;left:{x:.0f}px;width:{w:.0f}px;top:104px;text-align:center;font-size:40px;font-weight:800;color:{c}">{a}</div>'
    h += f'<img src="file://{d}/cad.png" style="position:absolute;left:{x1}px;top:{y0}px;width:{w}px"><img src="file://{SRC}/plan.png" style="position:absolute;left:{x2}px;top:{y0}px;width:{w}px"><svg style="position:absolute;left:0;top:0" width="1680" height="{H}">'
    for y in (0, 2.717, 6.150, 8.655): a, b = at(0, 3.66, y), at(1, -.12, y); h += f'<path d="M{a[0] + 6:.0f} {a[1]:.0f}H{b[0] - 6:.0f}" stroke="#8A94A3" stroke-width="4" stroke-dasharray="10 9"/>'
    h += '</svg>'
    for a, b, x, y, fs in L: px, py = at(1, x, y); h += f'<div style="position:absolute;left:{px:.0f}px;top:{py:.0f}px;transform:translate(-50%,-50%);background:rgba(255,255,255,.88);border-radius:9px;padding:2px 9px 4px;font-size:{fs}px;font-weight:800;line-height:1.22;text-align:center;white-space:nowrap">{a}{"<br><span style=font-weight:600;font-size:" + str(fs - 6) + "px>" + b + "</span>" if b else ""}</div>'
    return h + f'<div style="position:absolute;left:50px;right:50px;top:{y0 + hh + 14:.0f}px;text-align:center;font-size:33px;font-weight:600;color:#4A5563">같은 크기로 나란히 놓음 · 도면은 선만 또렷하게 함 · 가구는 넣어 본 것</div></div>', H


def shot(out, scale):
    with tempfile.TemporaryDirectory() as d:
        h, H = page(d); open(d + '/a.html', 'w', encoding='utf-8').write("<!doctype html><meta charset=\"utf-8\"><style>*{box-sizing:border-box;margin:0}body{background:#fff;font-family:'Noto Sans KR','Noto Sans CJK KR','Apple SD Gothic Neo',sans-serif;color:#1F2328;word-break:keep-all}</style>" + h)
        js = f"const {{chromium}}=require('playwright');(async()=>{{const b=await chromium.launch({{args:['--allow-file-access-from-files']}});const p=await b.newPage({{viewport:{{width:1680,height:{H}}},deviceScaleFactor:{scale}}});await p.goto('file://{d}/a.html');await p.waitForTimeout(400);await p.screenshot({{path:'{d}/a.png'}});await b.close()}})().catch(e=>{{console.error(e);process.exit(1)}})"
        subprocess.run(['node', '-e', js], check=True); im = Image.open(d + '/a.png').convert('RGB'); im.save(out, 'JPEG', quality=85, optimize=True, progressive=True); print(os.path.basename(out), im.size, os.path.getsize(out) // 1024, 'KB'); return im


im = shot(f'{OUT}/{NO}.jpg', 1); im.resize((840, round(im.height * 840 / im.width)), Image.LANCZOS).save(f'{OUT}/{NO}_t.jpg', 'JPEG', quality=80, optimize=True)
J = {'_': '사진 없는 집을 도면 비율대로 그린 상상도 한 장(tools/room3d.py view=plan → room3d_sheet.py). 자리·크기만 도면, 나머지는 지어낸 것 — 사이트에서 실제 사진과 섞지 말 것',
     'items': {'hug:' + NO: {'u': f'data/room3d/{NO}.jpg', 'th': f'data/room3d/{NO}_t.jpg', 'w': im.width, 'h': im.height, 'plan': '방·거실·욕실 크기, 창과 문, 붙박이장·수납장·신발장·냉장고·개수대·레인지·변기·세면대 자리(도면에 치수 숫자가 없어 전용면적에 맞춰 잰 값 — 5%쯤 다를 수 있음)',
                                'made': '벽·바닥·타일 색과 모양, 샤워기와 수건걸이', 'furn': '침대 1.1×2.0m, 2인 소파 폭 1.6m, 책상 폭 1.05m, 서랍장 폭 1.2m — 들어가는지 보려고 실제 크기로 넣음', 'none': '세탁기와 에어컨 자리는 도면에 안 나와 안 그림'}}}
json.dump(J, open(os.path.join(ROOT, 'data', 'room3d.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
if len(sys.argv) > 2: shot(sys.argv[2], 2)
