#!/usr/bin/env python3
"""상상도(tools/room3d.py 로 그린 PNG)에 이름표를 얹어 사이트용 그림으로 — python tools/room3d_sheet.py <PNG 폴더> [모음 그림.jpg]
그림마다 '상상도 · 실제 모습 아님'과 '어디 서서 어느 쪽을 본 것인지'(작은 평면도)를 그림 안에 적음(그림만 따로 저장돼도 실제 사진으로 오해하지 않게).
내는 것: data/room3d/<번호>_*.jpg(큰 것)·_t.jpg(작은 것) · data/room3d.json(사이트가 읽음 — index.html jeonHtml)"""
import json, math, os, re, subprocess, sys, tempfile
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SRC = os.path.abspath(sys.argv[1]); OUT = os.path.join(ROOT, 'data', 'room3d'); os.makedirs(OUT, exist_ok=True)
NO, NAME = '2024177195', '마곡사이언스파크뷰 11층 1101호'
FONT = "'Noto Sans KR','Noto Sans CJK KR','Apple SD Gothic Neo',sans-serif"
# 서 있는 자리(도면 m)·보는 쪽(0 = 창 쪽, 시계 반대로) — tools/room3d.py CAM 과 같아야 함
V = [('enter', '현관에서 들어오면서', 2.30, 7.95, 5, 35.8), ('living', '주방 앞에서 창 쪽', 2.46, 6.62, 12.6, 35.8), ('kitchen', '거실에서 주방·현관 쪽', 1.70, 3.42, 196, 35.8), ('room', '방 — 문 앞에서 창 쪽', 1.56, 2.74, 1, 35.8), ('deep', '방 창가에서 현관 쪽', 1.62, .36, 184, 35.8), ('bath', '욕실 — 왼쪽은 변기 쪽, 오른쪽은 세면대 쪽', .505, 7.42, 0, 0)]
svg = open(os.path.join(ROOT, json.load(open(os.path.join(ROOT, 'data', 'plan_easy.json'), encoding='utf-8'))['files']['hug:' + NO] if 'files' in json.load(open(os.path.join(ROOT, 'data', 'plan_easy.json'), encoding='utf-8')) else re.search(r'"hug:' + NO + r'":"([^"]+)"', open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()).group(1)), encoding='utf-8').read()
body = re.sub(r'<text.*?</text>', '', svg[svg.index('>') + 1:svg.rindex('</svg>')], flags=re.S); body = re.sub(r'<rect [^>]*fill="#FFFFFF"/>', '', body, count=1)


def mini(cx, cy, yaw, half, w=112):
    cx, cy = cx * 1000, cy * 1000; P = lambda a, r: (cx - math.sin(math.radians(a)) * r, cy - math.cos(math.radians(a)) * r)
    if half:
        a, b = P(yaw + half, 2900), P(yaw - half, 2900); m = f'<path d="M{cx:.0f} {cy:.0f}L{a[0]:.0f} {a[1]:.0f}A2900 2900 0 0 1 {b[0]:.0f} {b[1]:.0f}Z" fill="#E5484D" fill-opacity=".30"/><circle cx="{cx:.0f}" cy="{cy:.0f}" r="270" fill="#E5484D" stroke="#fff" stroke-width="70"/>'
    else: m = '<rect x="60" y="6200" width="880" height="2380" fill="#E5484D" fill-opacity=".34" stroke="#E5484D" stroke-width="90"/>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-130 -160 3804 8960" width="{w}" height="{w * 8960 / 3804:.0f}"><clipPath id="u"><rect x="0" y="0" width="3544" height="8623"/></clipPath>{body}<g clip-path="url(#u)">{m}</g></svg>'


CSS = f'''*{{box-sizing:border-box;margin:0}}body{{background:#fff;font-family:{FONT};color:#1F2328;word-break:keep-all}}.p{{position:relative;width:1200px;height:900px;overflow:hidden}}.p>img{{display:block;position:absolute;top:0}}
.t{{position:absolute;left:24px;top:22px;background:rgba(20,23,28,.80);color:#fff;font-weight:800;font-size:29px;line-height:1.3;padding:9px 20px;border-radius:12px}}.c{{position:absolute;left:24px;bottom:22px;background:rgba(20,23,28,.80);color:#fff;font-weight:700;font-size:31px;line-height:1.35;padding:9px 20px 10px 12px;border-radius:12px;display:flex;align-items:center;gap:12px}}
.n{{display:inline-flex;align-items:center;justify-content:center;width:42px;height:42px;border-radius:50%;background:#E5484D;color:#fff;font-weight:800;font-size:28px;line-height:1;flex:none}}.m{{position:absolute;right:20px;bottom:20px;background:rgba(255,255,255,.93);border-radius:12px;padding:10px 10px 8px;box-shadow:0 1px 6px rgba(0,0,0,.25)}}.m.u{{top:20px;bottom:auto}}.m svg{{display:block}}'''


def shot(html, out, w, h, scale=1):
    with tempfile.TemporaryDirectory() as d:
        open(d + '/a.html', 'w', encoding='utf-8').write('<!doctype html><meta charset="utf-8"><style>' + CSS + '</style>' + html)
        js = f"const {{chromium}}=require('playwright');(async()=>{{const b=await chromium.launch({{args:['--allow-file-access-from-files']}});const p=await b.newPage({{viewport:{{width:{w},height:{h}}},deviceScaleFactor:{scale}}});await p.goto('file://{d}/a.html');await p.waitForTimeout(400);await p.screenshot({{path:'{d}/a.png'}});await b.close()}})().catch(e=>{{console.error(e);process.exit(1)}})"
        subprocess.run(['node', '-e', js], check=True); Image.open(d + '/a.png').convert('RGB').save(out, 'JPEG', quality=84, optimize=True, progressive=True)


items = []
def raw(n): im = Image.open(f'{SRC}/{n}.png').convert('RGBA'); bg = Image.new('RGB', im.size, 'white'); bg.paste(im, mask=im.split()[3]); return bg
def done(k, t, f):   # 작은 그림(4:3)은 이름표를 얹기 전 것으로 — 작게 보면 글자가 겹쳐 지저분함
    im = Image.open(f); tf = f[:-4] + '_t.jpg'
    if k == 'bath': a, b = raw('bath1'), raw('bath2'); th = Image.new('RGB', (a.width + b.width + 8, a.height), 'white'); th.paste(a, (0, 0)); th.paste(b, (a.width + 8, 0)); th = th.crop((0, 0, th.width, round(th.width * .75)))
    else: th = raw(k)
    if k == 'top': y = round(th.height * .262); th = th.crop((0, y, th.width, y + round(th.width * .75)))
    th.resize((416, 312), Image.LANCZOS).save(tf, 'JPEG', quality=78, optimize=True); items.append({'k': k, 't': t, 'u': os.path.relpath(f, ROOT), 'th': os.path.relpath(tf, ROOT), 'w': im.width, 'h': im.height}); print(k, im.size, os.path.getsize(f) // 1024, 'KB')


# ----- 위에서 본 전체: 방 이름과 그림 번호(서 있는 자리)
TW, TH, WD, CZ, TX, TY = 900, 2044, 4.45, 13.0, 1.77, 4.31; X0, Y0 = 150, 210
def at(x, y, z=0): k = TW / WD * CZ / (CZ - z); return X0 + TW / 2 + (x - TX) * k, Y0 + TH / 2 + (y - TY) * k
L = [('방', '2.7×2.5m', 2.05, 1.62, 0, 40), ('거실 겸 주방', '약 2.7×3.3m', 1.42, 5.22, 0, 40), ('욕실', '폭 0.8m', .49, 7.42, 0, 32), ('현관', '', 2.33, 8.36, 0, 32), ('붙박이장', '', 3.12, 1.05, 1.3, 30), ('수납장', '', 3.12, 4.35, 1.3, 30), ('냉장고', '', 3.12, 5.08, 1.3, 30), ('개수대', '', 3.09, 5.50, .9, 0), ('수납', '', 1.38, 6.42, 1.3, 30), ('수납', '', 1.38, 7.90, 1.3, 30), ('신발장', '', 3.12, 8.15, 1.3, 30)]
h = f'<div style="position:relative;width:1200px;height:2330px"><div style="position:absolute;left:60px;top:34px;font-size:46px;font-weight:800;line-height:1.3">{NAME}</div><div style="position:absolute;left:60px;top:100px;font-size:31px;font-weight:600;color:#4A5563;line-height:1.45">전용 30.56㎡(9.2평) · 위에서 내려다본 모습<br><span style="color:#B3262B;font-weight:800">상상도 · 실제 모습 아님</span></div><img src="file://{SRC}/top.png" style="position:absolute;left:{X0}px;top:{Y0}px;width:{TW}px;height:{TH}px">'
for a, b, x, y, z, fs in L:
    if not fs: continue
    px, py = at(x, y, z); h += f'<div style="position:absolute;left:{px:.0f}px;top:{py:.0f}px;transform:translate(-50%,-50%);background:rgba(255,255,255,.86);border-radius:10px;padding:{"5px 14px 7px" if fs > 30 else "2px 9px 4px"};font-size:{fs}px;font-weight:800;line-height:1.25;text-align:center;white-space:nowrap">{a}{"<br><span style=font-weight:600;font-size:" + str(fs - 7) + "px>" + b + "</span>" if b else ""}</div>'
wx, wy = at(1.77, -.02, 1.3); h += f'<div style="position:absolute;left:{wx:.0f}px;top:{wy - 40:.0f}px;transform:translateX(-50%);font-size:30px;font-weight:700;color:#1D6FB8">창 (북쪽)</div>'
dx, dy = at(2.33, 8.72, 1.3); h += f'<div style="position:absolute;left:{dx:.0f}px;top:{dy + 6:.0f}px;transform:translateX(-50%);font-size:30px;font-weight:700;color:#4A5563">현관문</div>'
for i, (k, t, x, y, yaw, half) in enumerate(V, 1):
    if k == 'bath': x, y = .49, 6.98
    px, py = at(x, y, 0); r = 27
    if half: a = math.radians(yaw); tip = (px - math.sin(a) * 56, py - math.cos(a) * 56); s1 = (px - math.sin(a + 1.05) * 25, py - math.cos(a + 1.05) * 25); s2 = (px - math.sin(a - 1.05) * 25, py - math.cos(a - 1.05) * 25); h += f'<svg style="position:absolute;left:0;top:0" width="1200" height="2330"><path d="M{tip[0]:.0f} {tip[1]:.0f}L{s1[0]:.0f} {s1[1]:.0f}L{s2[0]:.0f} {s2[1]:.0f}Z" fill="#E5484D" stroke="#fff" stroke-width="4" stroke-linejoin="round"/></svg>'
    h += f'<div class="n" style="position:absolute;left:{px - r:.0f}px;top:{py - r:.0f}px;width:{2 * r}px;height:{2 * r}px;font-size:32px;border:4px solid #fff">{i}</div>'
f = f'{OUT}/{NO}_0.jpg'; shot(h + '</div>', f, 1200, 2330); done('top', '위에서 본 전체', f)
# ----- 시점마다
for i, (k, t, x, y, yaw, half) in enumerate(V, 1):
    im = f'<img src="file://{SRC}/{k}.png" style="left:0;width:1200px;height:900px">' if k != 'bath' else f'<img src="file://{SRC}/bath1.png" style="left:0;width:597px;height:900px;object-fit:cover"><img src="file://{SRC}/bath2.png" style="left:603px;width:597px;height:900px;object-fit:cover">'
    h = f'<div class="p" style="background:#fff">{im}<div class="t">상상도 · 실제 모습 아님</div><div class="c"><span class="n">{i}</span>{t}</div><div class="m{' u' if k == 'enter' else ''}">{mini(x, y, yaw, half)}</div></div>'
    f = f'{OUT}/{NO}_{i}.jpg'; shot(h, f, 1200, 900); done(k, t, f)
J = {'_': '사진 없는 집을 도면 비율대로 그린 상상도(tools/room3d.py → room3d_sheet.py). 자리·크기만 도면, 나머지는 지어낸 것 — 사이트에서 실제 사진과 섞지 말 것',
     'items': {'hug:' + NO: {'pics': items, 'plan': '방·거실·욕실 크기, 창과 문, 붙박이장·수납장·신발장·냉장고·개수대·레인지·변기·세면대 자리(도면에 치수 숫자가 없어 전용면적에 맞춰 잰 값 — 5%쯤 다를 수 있음)', 'made': '벽지·바닥·타일·문 색과 모양, 천장 높이(2.3m)와 창 높이, 조명, 거울, 샤워기, 낡은 정도, 창밖', 'furn': '침대 1.1×2.0m, 2인 소파 폭 1.6m, 책상 폭 1.05m, 서랍장 폭 1.2m — 들어가는지 보려고 실제 크기로 넣음', 'none': '세탁기와 에어컨 자리는 도면에 안 나와 안 그림'}}}
json.dump(J, open(os.path.join(ROOT, 'data', 'room3d.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
if len(sys.argv) > 2:   # 한 장에 모은 것(채팅으로 보낼 때)
    g = [Image.open(f'{OUT}/{NO}_{i}.jpg') for i in range(1, 7)]; top = Image.open(f'{OUT}/{NO}_0.jpg'); w = 1000; hh = 750; G = 24; tw = round(top.width * (3 * hh + 2 * G) / top.height); S = Image.new('RGB', (tw + G + 2 * w + G, 3 * hh + 2 * G), 'white'); S.paste(top.resize((tw, 3 * hh + 2 * G), Image.LANCZOS), (0, 0))
    for q, im in enumerate(g): S.paste(im.resize((w, hh), Image.LANCZOS), (tw + G + (q % 2) * (w + G), (q // 2) * (hh + G)))
    S.save(sys.argv[2], quality=88); print('모음', S.size)
