# 상상도(집 하나) — 쉬운 평면도 자료(data/plan_easy.json 의 방·벽·문·창 + r3: 가구·설비 자리)를 입체로 만들어 바로 위에서(원근 없이) 그림
# 자리·크기 = 도면. 색·마감·가구·샤워기는 지어낸 것 → 그림에 '상상도 · 실제 모습 아님'(tools/room3d_sheet.py)
# 쓰는 법: pip install bpy==5.3.1 → python tools/room3d.py -- slug=<열쇠의 파일 이름> out=<파일>.png [src=<자료.json>] [spp=48] [k=230]   (깃허브 room3d 로 여러 집을 한꺼번에)
# r3 한 줄 = [종류, 도면 x, y(mm) …, 방향] — 방향은 앞쪽이 보는 곳(n·e·s·w), x·y 는 벽에 붙는 뒤쪽 가운데
import bpy, json, math, os, random, sys
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import room3d_geo as G
A = dict(a.split('=', 1) for a in sys.argv[sys.argv.index('--') + 1:]) if '--' in sys.argv else {}
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.abspath(A['out'])
J = G.load(ROOT, A.get('src')); KEY = A.get('key') or next(k for k in J if G.slug(k) == A['slug']); IT = J[KEY]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; col = sc.collection; CUT = 1.30   # 1.3m 위는 잘라 냄
def mat(name, c, rough=.6, metal=0, trans=0, emit=None, es=0, bump=0, coat=0, sss=0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes.get('Principled BSDF') or m.node_tree.nodes.new('ShaderNodeBsdfPrincipled')
    b.inputs['Base Color'].default_value = (*c, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if trans: b.inputs['Transmission Weight'].default_value = trans
    if emit: b.inputs['Emission Color'].default_value = (*emit, 1); b.inputs['Emission Strength'].default_value = es
    if coat: b.inputs['Coat Weight'].default_value = coat
    if bump:
        nt = m.node_tree; n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = bump[0]; n.inputs['Detail'].default_value = 6; bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump[1]; bp.inputs['Distance'].default_value = bump[2] if len(bump) > 2 else .002
        tc = nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(tc.outputs['Object'], n.inputs['Vector']); nt.links.new(n.outputs[0], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m
def wood(name, c1, c2, plank=(.95, .12), rough=.38, along='y'):
    m = mat(name, c1, rough); nt = m.node_tree; b = nt.nodes['Principled BSDF']; L = nt.links.new
    tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping'); L(tc.outputs['Object'], mp.inputs['Vector'])
    if along == 'y': mp.inputs['Rotation'].default_value[2] = math.pi / 2
    br = nt.nodes.new('ShaderNodeTexBrick'); L(mp.outputs['Vector'], br.inputs['Vector']); br.inputs['Scale'].default_value = 1; br.inputs['Brick Width'].default_value = plank[0]; br.inputs['Row Height'].default_value = plank[1]; br.inputs['Mortar Size'].default_value = .0012; br.offset = .37
    br.inputs['Color1'].default_value = (*c1, 1); br.inputs['Color2'].default_value = (*c2, 1); br.inputs['Mortar'].default_value = (c2[0] * .45, c2[1] * .45, c2[2] * .45, 1)
    st = nt.nodes.new('ShaderNodeMapping'); st.inputs['Scale'].default_value = (2.2, 34, 1); L(mp.outputs['Vector'], st.inputs['Vector']); no = nt.nodes.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value = 1.6; no.inputs['Detail'].default_value = 9; L(st.outputs['Vector'], no.inputs['Vector'])
    ra = nt.nodes.new('ShaderNodeValToRGB'); ra.color_ramp.elements[0].position = .32; ra.color_ramp.elements[0].color = (.72, .72, .72, 1); ra.color_ramp.elements[1].position = .68; ra.color_ramp.elements[1].color = (1.12, 1.12, 1.12, 1); L(no.outputs[0], ra.inputs[0])
    mx = nt.nodes.new('ShaderNodeVectorMath'); mx.operation = 'MULTIPLY'; L(br.outputs['Color'], mx.inputs[0]); L(ra.outputs[0], mx.inputs[1]); L(mx.outputs[0], b.inputs['Base Color']); return m
def tile(name, c, size, rough=.25, mortar=(.6, .6, .6), ax='xy', off=0, coat=0):   # ax = 타일 가로·세로가 놓이는 축(바닥 xy · 동서벽 yz · 남북벽 xz)
    m = mat(name, c, rough, coat=coat); nt = m.node_tree; b = nt.nodes['Principled BSDF']; tc = nt.nodes.new('ShaderNodeTexCoord'); br = nt.nodes.new('ShaderNodeTexBrick'); se = nt.nodes.new('ShaderNodeSeparateXYZ'); co = nt.nodes.new('ShaderNodeCombineXYZ'); L = nt.links.new
    L(tc.outputs['Object'], se.inputs[0]); L(se.outputs['XYZ'.index(ax[0].upper())], co.inputs[0]); L(se.outputs['XYZ'.index(ax[1].upper())], co.inputs[1]); L(co.outputs[0], br.inputs['Vector']); br.inputs['Scale'].default_value = 1; br.inputs['Brick Width'].default_value = size[0]; br.inputs['Row Height'].default_value = size[1]; br.inputs['Mortar Size'].default_value = .0022; br.inputs['Mortar Smooth'].default_value = .2; br.offset = off
    br.inputs['Color1'].default_value = (*c, 1); br.inputs['Color2'].default_value = (c[0] * .965, c[1] * .965, c[2] * .965, 1); br.inputs['Mortar'].default_value = (*mortar, 1); L(br.outputs['Color'], b.inputs['Base Color'])
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .35; bp.inputs['Distance'].default_value = .002; bp.invert = True; L(br.outputs['Fac'], bp.inputs['Height']); L(bp.outputs['Normal'], b.inputs['Normal']); return m
def box(x0, y0, z0, x1, y1, z1, m, bev=0, sub=0, name='b'):
    x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); z0, z1 = sorted((z0, z1))
    if z0 >= CUT - .001: return None
    if z1 > CUT: z1 = CUT
    cx, cy, cz = (x0 + x1) / 2, -(y0 + y1) / 2, (z0 + z1) / 2; hx, hy, hz = (x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2
    v = [(sx * hx, sy * hy, sz * hz) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]; f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], f); me.update(); o = bpy.data.objects.new(name, me); o.location = (cx, cy, cz); col.objects.link(o); me.materials.append(m)
    if bev:
        b = o.modifiers.new('b', 'BEVEL'); b.width = bev; b.segments = 4 if bev > .008 else 2; b.limit_method = 'NONE'
        for p in me.polygons: p.use_smooth = bev > .008
    if sub:
        s = o.modifiers.new('s', 'SUBSURF'); s.levels = s.render_levels = sub
        for p in me.polygons: p.use_smooth = True
    return o
def rod(p, q, r, m, seg=40):
    a = Vector((p[0], -p[1], p[2])); b = Vector((q[0], -q[1], q[2])); bpy.ops.mesh.primitive_cylinder_add(vertices=seg, radius=r, depth=(b - a).length, location=(a + b) / 2); o = bpy.context.active_object; o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(b - a); o.data.materials.append(m)
    for f in o.data.polygons: f.use_smooth = len(f.vertices) == 4
    return o
def soft(x0, y0, z0, x1, y1, z1, m, amp=.012, scale=.35, bev=.05, name='s'):   # 이불·쿠션: 모서리 둥글고 살짝 울퉁불퉁
    o = box(x0, y0, z0, x1, y1, z1, m, name=name); b = o.modifiers.new('b', 'BEVEL'); b.width = bev; b.segments = 3; b.limit_method = 'NONE'; s = o.modifiers.new('s', 'SUBSURF'); s.subdivision_type = 'SIMPLE'; s.levels = s.render_levels = 4
    t = bpy.data.textures.new(name, 'CLOUDS'); t.noise_scale = scale; d = o.modifiers.new('d', 'DISPLACE'); d.texture = t; d.strength = amp * 2; d.mid_level = .5; s2 = o.modifiers.new('s2', 'SUBSURF'); s2.levels = s2.render_levels = 1
    for p in o.data.polygons: p.use_smooth = True
    return o
def cyl(x, y, z0, z1, r, m, seg=40, tilt=None):
    if z0 >= CUT: return None
    z1 = min(z1, CUT)
    bpy.ops.mesh.primitive_cylinder_add(vertices=seg, radius=r, depth=z1 - z0, location=(x, -y, (z0 + z1) / 2)); o = bpy.context.active_object; o.data.materials.append(m)
    for p in o.data.polygons: p.use_smooth = len(p.vertices) == 4
    if tilt: o.rotation_euler = tilt
    return o
# ----- 재질
WALL = mat('wall', (.90, .89, .87), .9); FLOOR = wood('floor', (.60, .44, .29), (.52, .37, .235)); BUILT = mat('built', (.80, .785, .75), .38); GAP = mat('gap', (.10, .10, .10), .8); FR = mat('frame', (.80, .80, .79), .4); GLASS = mat('frost', (.97, .985, .98), .16, trans=.97)
COUNTER = mat('counter', (.80, .79, .77), .22); STEEL = mat('steel', (.62, .63, .65), .28, 1); BLACK = mat('black', (.012, .012, .014), .08); RING = mat('ring', (.10, .10, .105), .35); HANDLE = mat('handle', (.35, .35, .36), .3, 1); FRI = mat('fridge', (.70, .71, .72), .32, .7); SINK = mat('sink', (.55, .56, .57), .32, 1)
FAB = mat('sofa', (.42, .40, .37), .95, bump=(420, .45, .002)); FAB2 = mat('cushion', (.62, .47, .34), .95, bump=(420, .4, .002)); BED = mat('sheet', (.86, .86, .85), .92, bump=(300, .15, .001)); DUV = mat('duvet', (.47, .55, .64), .95, bump=(260, .2, .001)); DUV2 = mat('duvet2', (.60, .57, .50), .95, bump=(260, .2, .001)); OAK = wood('oak', (.62, .45, .30), (.58, .42, .27), (3, 1.2), .45); RUG = mat('rug', (.70, .68, .64), 1, bump=(500, .9, .004)); DARK = mat('dark', (.05, .05, .055), .5)
ENT = tile('entry', (.42, .42, .42), (.3, .3), .5, (.25, .25, .25)); BALT = tile('balc', (.66, .66, .65), (.3, .3), .5, (.45, .45, .45)); TF = tile('bf', (.27, .275, .28), (.20, .20), .45, (.16, .16, .165)); STONE = mat('stone', (.70, .69, .67), .3)
CER = mat('ceramic', (.93, .93, .925), .07, coat=.6); CHR = mat('chrome', (.80, .81, .82), .09, 1); DOOR = mat('door', (.70, .665, .61), .45); EDOOR = mat('edoor', (.30, .305, .31), .42, .35); GREEN = mat('leaf', (.08, .20, .07), .55); POT = mat('pot', (.74, .73, .70), .6); BOOK = [mat('bk%d' % i, c, .7) for i, c in enumerate(((.45, .20, .16), (.18, .27, .36), (.75, .68, .52), (.30, .36, .28), (.82, .80, .76)))]; CLO = [mat('cl%d' % i, c, .95) for i, c in enumerate(((.22, .25, .32), (.70, .68, .64), (.42, .30, .24), (.55, .60, .62), (.16, .16, .17), (.80, .76, .70)))]
mm = lambda v: v / 1000
def prism(P, z0, z1, m, name='prism'):   # 아무 모양 바닥·벽 기둥(P = 도면 m)
    if z0 >= CUT - .001: return None
    if z1 > CUT: z1 = CUT
    a = sum(P[i][0] * P[(i + 1) % len(P)][1] - P[(i + 1) % len(P)][0] * P[i][1] for i in range(len(P))); P = P if a < 0 else P[::-1]; n = len(P)   # y 를 뒤집으므로 방향 맞춤
    V = [(x, -y, z0) for x, y in P] + [(x, -y, z1) for x, y in P]; F = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); me.update(); o = bpy.data.objects.new(name, me); col.objects.link(o); me.materials.append(m); return o
CAPW = mat('capw', (.055, .065, .08), .8); CAPB = mat('capb', (.60, .59, .56), .8); CAPG = mat('capg', (.42, .58, .66), .8); CAPN = [0]
def capbox(P, m, z=None): CAPN[0] += 1; q = CAPN[0] * 5e-5; z = CUT if z is None else z; c = globals()['CUT']; globals()['CUT'] = 99; prism(P, z + .004 + q, z + .006 + q, m, 'cap'); globals()['CUT'] = c
def seg(x0, y0, x1, y1, th, z0, z1, m, e0=0, e1=0, name='seg'):   # 두 점 사이 벽(두께 th, 양끝을 e0·e1 만큼 늘림) — m 단위
    L = math.hypot(x1 - x0, y1 - y0); ux, uy = (x1 - x0) / L, (y1 - y0) / L; nx, ny = -uy * th / 2, ux * th / 2; a = (x0 - ux * e0, y0 - uy * e0); b = (x1 + ux * e1, y1 + uy * e1)
    P = [(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)]; return P, prism(P, z0, z1, m, name)
# ----- 바닥
for r in G.body(IT):
    P = [(mm(x), mm(y)) for x, y in G.poly(r)]
    if G.solid(r):   # 배관·기둥: 바깥을 보는 쪽은 바깥벽 두께 반만큼 내어 벽 사이에 틈이 안 생기게
        a, b, c1, d1 = min(q[0] for q in P), min(q[1] for q in P), max(q[0] for q in P), max(q[1] for q in P); o = lambda x, y: not any(G.inside((x * 1000, y * 1000), G.poly(q)) for q in G.body(IT)); mx, my = (a + c1) / 2, (b + d1) / 2
        if not r.get('pts'): P = [(a - .1 * o(a - .17, my), b - .1 * o(mx, b - .17)), (c1 + .1 * o(c1 + .17, my), b - .1 * o(mx, b - .17)), (c1 + .1 * o(c1 + .17, my), d1 + .1 * o(mx, d1 + .17)), (a - .1 * o(a - .17, my), d1 + .1 * o(mx, d1 + .17))]
        prism(P, 0, CUT, WALL, 'solid'); capbox(P, CAPW); continue
    k = r['k']; z = {'bath': -.03, 'entry': -.04, 'balc': -.03, 'util': -.02}.get(k, 0); c = (sum(p[0] for p in G.poly(r)) / len(P), sum(p[1] for p in G.poly(r)) / len(P)); z = .003 if z and any(q is not r and G.inside(c, G.poly(q)) for q in G.body(IT)) else z   # 거실 안에 겹쳐 적은 현관은 거실 바닥에 안 묻히게
    prism(P, z - .08, z, FLOOR if r.get('fl') == 'wood' else {'bath': TF, 'entry': ENT, 'balc': BALT, 'util': BALT}.get(k, FLOOR), 'floor')
# ----- 벽·창
for x0, y0, x1, y1, th, t, o0, o1, ex in G.walls(IT):
    q = [mm(v) for v in (x0, y0, x1, y1)]; e = mm(th) / 2 * .98 * (.42 if abs(x0 - x1) > 1 and abs(y0 - y1) > 1 else 1)   # 비스듬한 벽은 45도 이음만큼만 늘림(모서리가 튀어나오지 않게)
    if t == 'full': P, _ = seg(*q, mm(th), 0, CUT, WALL, e if o0 else 0, e if o1 else 0); capbox(P, CAPW)
    else:
        P, _ = seg(*q, mm(th), 0, .90, WALL); seg(*q, mm(th) * 1.02, .90, .915, FR); L = math.hypot(q[2] - q[0], q[3] - q[1]); n = max(2, round(L / .75)); ux, uy = (q[2] - q[0]) / L, (q[3] - q[1]) / L
        seg(*q, .055, .915, .965, FR); seg(*q, .012, .965, CUT, GLASS)
        for i in range(n + 1): c = min(max(i * L / n, .025), L - .025); seg(q[0] + ux * (c - .025), q[1] + uy * (c - .025), q[0] + ux * (c + .025), q[1] + uy * (c + .025), .07, .915, CUT - .001, FR)
for q in IT.get('rails') or []:   # 바깥 베란다 난간(벽이 아니라 1.1m)
    x0, y0, x1, y1 = [mm(v) for v in q]; seg(x0, y0, x1, y1, .10, -.06, .12, WALL); seg(x0, y0, x1, y1, .045, 1.05, 1.09, HANDLE); L = math.hypot(x1 - x0, y1 - y0); n = max(2, round(L / .13)); ux, uy = (x1 - x0) / L, (y1 - y0) / L
    for i in range(n + 1): a = min(L - .01, max(.01, i * L / n)); seg(x0 + ux * (a - .008), y0 + uy * (a - .008), x0 + ux * (a + .008), y0 + uy * (a + .008), .016, .12, 1.05, HANDLE)
# ----- 문
for d in IT.get('doors') or []:
    x, y, dx, dy, sx, sy = (d[k] for k in ('x', 'y', 'dx', 'dy', 'sx', 'sy')); x, y, dx, dy = mm(x), mm(y), mm(dx), mm(dy); L = math.hypot(dx, dy); ux, uy = dx / L, dy / L
    if G.is_entry(IT, d): seg(x, y, x + dx, y + dy, .20, -.04, .012, STONE); seg(x + ux * .03, y + uy * .03, x + dx - ux * .03, y + dy - uy * .03, .05, .0, CUT, EDOOR); [seg(x + ux * a, y + uy * a, x + ux * (a + .035), y + uy * (a + .035), .22, 0, CUT, HANDLE) for a in (0, L - .035)]; continue
    seg(x, y, x + dx, y + dy, .115, -.05, .006, FR); [seg(x + ux * a, y + uy * a, x + ux * (a + .03), y + uy * (a + .03), .135, 0, CUT - .001, FR) for a in (0, L - .03)]
    hx, hy = x + ux * .045 + sx * .055, y + uy * .045 + sy * .055; seg(hx, hy, hx + sx * (L - .09), hy + sy * (L - .09), .036, .012, CUT - .002, DOOR); hh = L - .16; seg(hx + ux * .03 + sx * hh, hy + uy * .03 + sy * hh, hx + ux * .03 + sx * (hh + .10), hy + uy * .03 + sy * (hh + .10), .016, .98, 1.0, CHR)
for s in IT.get('slides') or []:   # 미닫이: 두 짝을 한쪽으로 반쯤 밀어 둠
    x0, y0, x1, y1 = [mm(v) for v in s[:4]]; L = math.hypot(x1 - x0, y1 - y0); ux, uy = (x1 - x0) / L, (y1 - y0) / L; seg(x0, y0, x1, y1, .13, -.05, .008, FR); [seg(x0 + ux * a, y0 + uy * a, x0 + ux * (a + .035), y0 + uy * (a + .035), .15, 0, CUT - .001, FR) for a in (0, L - .035)]
    w = (L - .07) / 2; nx, ny = -uy, ux
    for i, a in enumerate((L - .035 - w, L - .035 - w - (.03 if L > 1.2 else w * .9))):
        ox, oy = nx * (.028 - .056 * i), ny * (.028 - .056 * i); p = lambda t: (x0 + ux * t + ox, y0 + uy * t + oy); P, _ = seg(*p(a), *p(a + w), .016, .08, CUT, GLASS); capbox(P, CAPG); [seg(*p(b), *p(b + .05), .034, .01, CUT - .001, FR) for b in (a, a + w - .05)]; seg(*p(a), *p(a + w), .034, .01, .09, FR)
# ----- 가구·설비: B(u, v) = 벽에 붙은 가운데에서 옆으로 u, 앞으로 v
class Fr:
    def __init__(s, x, y, d): s.x, s.y = x, y; s.d = 's' if d.isdigit() else d; s.a = math.radians(int(d) - 90) if d.isdigit() else 0   # 숫자 = 비스듬한 방: 앞이 보는 각도(0 동 · 90 남 · 135 남서 · 225 북서 · 315 북동)
    def b(s, u, v): return {'s': (s.x + u, s.y + v), 'n': (s.x - u, s.y - v), 'e': (s.x + v, s.y - u), 'w': (s.x - v, s.y + u)}[s.d]
    def r(s, q): x, y, c, n = q[0] - s.x, q[1] - s.y, math.cos(s.a), math.sin(s.a); return (s.x + x * c - y * n, s.y + x * n + y * c)
    def p(s, u, v): return s.r(s.b(u, v))
    def t(s, o):   # 바로 놓고 만든 것을 그 자리에서 돌림
        if o and s.a: q = s.r((o.location.x, -o.location.y)); o.location.x, o.location.y = q[0], -q[1]; o.rotation_euler.z -= s.a
        return o
    def box(s, u0, v0, z0, u1, v1, z1, m, bev=0, **k): a, b = s.b(u0, v0), s.b(u1, v1); return s.t(box(a[0], a[1], z0, b[0], b[1], z1, m, bev, **k))
    def soft(s, u0, v0, z0, u1, v1, z1, m, *a, **k): p, q = s.b(u0, v0), s.b(u1, v1); return s.t(soft(p[0], p[1], z0, q[0], q[1], z1, m, *a, **k))
    def cyl(s, u, v, z0, z1, r, m, seg=40): a = s.p(u, v); return cyl(a[0], a[1], z0, z1, r, m, seg)
    def ell(s, R, m, name): return loft([(z, *s.p(u, v), rx if s.d in 'ns' else ry, ry if s.d in 'ns' else rx) for z, u, v, rx, ry in R], m, name)
def loft(R, m, name='loft', seg=56, p=2.35):
    V, F = [], []
    for z, cx, cy, rx, ry in R:
        for i in range(seg): a = 2 * math.pi * i / seg; c, s = math.cos(a), math.sin(a); V.append((cx + rx * abs(c) ** (2 / p) * (1 if c >= 0 else -1), -(cy + ry * abs(s) ** (2 / p) * (1 if s >= 0 else -1)), z))
    n = len(R)
    for k in range(n - 1):
        for i in range(seg): j = (i + 1) % seg; F.append((k * seg + i, k * seg + j, (k + 1) * seg + j, (k + 1) * seg + i))
    F.append(tuple(range(seg))[::-1]); F.append(tuple((n - 1) * seg + i for i in range(seg))); me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); me.update(); o = bpy.data.objects.new(name, me); col.objects.link(o); me.materials.append(m)
    for q in me.polygons: q.use_smooth = len(q.vertices) == 4
    e = o.modifiers.new('e', 'EDGE_SPLIT'); e.split_angle = math.radians(38); return o
RND = random.Random(7)
def wc(f): f.ell([(-.03, 0, .32, .115, .215), (.06, 0, .32, .108, .205), (.16, 0, .34, .118, .215), (.24, 0, .375, .150, .245), (.345, 0, .40, .186, .270), (.365, 0, .40, .184, .268)], CER, 'bowl'); f.ell([(.366, 0, .43, .186, .236), (.384, 0, .43, .188, .238), (.388, 0, .43, .184, .234)], CER, 'seat'); f.ell([(.390, 0, .43, .184, .234), (.404, 0, .43, .186, .236), (.412, 0, .43, .172, .222)], CER, 'lid'); f.box(-.185, .01, .36, .185, .19, .735, CER, .028); f.box(-.195, .005, .737, .195, .20, .775, CER, .012); f.cyl(0, .10, .775, .782, .020, CHR)
def basin(f, w=.50, dp=.40):
    b = f.box(-w / 2, .01, .66, w / 2, dp, .815, CER, .035); c = f.p(0, dp * .56); bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1, location=(c[0], -c[1], .845)); s = bpy.context.active_object; rx, ry = w * .40, dp * .32; s.scale = (rx, ry, .15) if f.d in 'ns' else (ry, rx, .15); s.data.materials.append(CER); m = b.modifiers.new('bo', 'BOOLEAN'); m.operation = 'DIFFERENCE'; m.object = s; m.solver = 'EXACT'; s.hide_render = True
    f.ell([(.355, 0, .12, .060, .075), (.50, 0, .13, .088, .10), (.672, 0, .14, .108, .112)], CER, 'ped'); f.cyl(0, dp * .56, .696, .700, .020, CHR); f.cyl(0, .06, .812, .925, .020, CHR); f.box(-.013, .06, .895, .013, .185, .917, CHR, .006)
def shower(f): f.box(-.085, 0, .985, .085, .055, 1.03, CHR, .01); f.cyl(0, .045, 1.05, 1.29, .010, CHR); f.cyl(0, .115, 1.24, 1.262, .055, CHR, 48); f.cyl(0, .115, 1.262, 1.264, .047, CER, 48)
def bed(f, w, two): f.soft(-w / 2, .0, .06, w / 2, 2.02, .30, OAK, 0.0, bev=.01, name='bb'); f.soft(-w / 2 + .01, .01, .30, w / 2 - .01, 2.01, .50, BED, .003, bev=.05, name='mt'); f.soft(-w / 2 - .04, .44, .47, w / 2 + .04, 2.05, .56, DUV if two else DUV2, .016, .28, .045, 'dv'); [f.soft(u - .30, .07, .50, u + .30, .40, .62, BED, .02, .22, .06, 'pl%d' % i) for i, u in enumerate((-w / 4, w / 4) if two else (0,))]
def sofa(f, w): f.soft(-w / 2 + .06, .02, .12, w / 2 - .06, .80, .40, FAB, .003, bev=.04, name='sb'); f.soft(-w / 2 + .06, .02, .38, w / 2 - .06, .25, .80, FAB, .006, .3, .06, 'sk'); [f.soft(a, .02, .12, b, .80, .58, FAB, .004, bev=.045, name='sa') for a, b in ((-w / 2, -w / 2 + .14), (w / 2 - .14, w / 2))]; n = 3 if w > 1.8 else 2; c = (w - .28) / n; [f.soft(-w / 2 + .14 + c * i + .004, .23, .39, -w / 2 + .14 + c * (i + 1) - .004, .81, .52, FAB, .008, .25, .05, 'sc') for i in range(n)]; f.soft(-w / 2 + .18, .22, .52, -w / 2 + .56, .40, .86, FAB2, .01, .2, .07, 'pc'); [f.cyl(u, v, 0, .13, .018, DARK) for u in (-w / 2 + .08, w / 2 - .08) for v in (.08, .74)]
def chair(f, v): f.soft(-.21, v, .43, .21, v + .42, .48, FAB, .003, bev=.02, name='st'); f.soft(-.20, v + .41, .52, .20, v + .46, .84, FAB, .003, bev=.02, name='bk'); [f.cyl(u, q, 0, .44, .012, DARK) for u in (-.18, .18) for q in (v + .03, v + .39)]
def desk(f, w, ch=True): f.box(-w / 2, .01, .715, w / 2, .58, .74, OAK, .003); [f.box(a, b, 0, a + .03, b + .03, .716, DARK) for a in (-w / 2 + .02, w / 2 - .05) for b in (.03, .53)]; f.box(-.16, .20, .7405, .16, .42, .755, STEEL, .003); f.box(-.16, .19, .75, .16, .198, .97, DARK, .002); ch and chair(f, .50)
def low(f, w): f.box(-w / 2, .01, .10, w / 2, .35, .70, OAK, .004); n = max(2, round(w / .4)); [f.box(-w / 2 + .005 + w * i / n, .348, .112 + .295 * j, -w / 2 - .003 + w * (i + 1) / n, .366, .40 + .295 * j, BUILT, .002) for i in range(n) for j in range(2)]; f.cyl(w / 2 - .14, .17, .70, .83, .062, POT); leaf(*f.p(w / 2 - .14, .17), .83)
def leaf(x, y, z, k=1.0, n=26):
    for _ in range(n):
        a = RND.random() * 6.28; e = RND.uniform(.55, 1.35); L = RND.uniform(.10, .20) * k; q = (x + math.cos(a) * math.cos(e) * L, y + math.sin(a) * math.cos(e) * L, min(z + math.sin(e) * L, CUT - .01)); nx, ny = -math.sin(a) * .022 * k, math.cos(a) * .022 * k; mx, my, mz = (x + q[0]) / 2, (y + q[1]) / 2, min((z + q[2]) / 2 + .015, CUT - .01)
        me = bpy.data.meshes.new('lf'); me.from_pydata([(x, -y, z), (mx + nx, -(my + ny), mz), (q[0], -q[1], q[2]), (mx - nx, -(my - ny), mz)], [], [(0, 1, 2, 3)]); o = bpy.data.objects.new('lf', me); col.objects.link(o); me.materials.append(GREEN)
def shelf(f, w): f.box(-w / 2, .01, 0, w / 2, .30, 1.10, OAK, .003); u = -w / 2 + .04
def rack(f, w):   # 옷걸이
    f.box(-w / 2, .27, 1.26, w / 2, .30, 1.285, DARK); [f.box(u, .10, 0, u + .025, .50, .03, DARK) for u in (-w / 2, w / 2 - .025)]; [f.cyl(u, .285, 0, 1.27, .012, DARK) for u in (-w / 2 + .012, w / 2 - .012)]; u = -w / 2 + .08; i = 0
    while u < w / 2 - .10: t = RND.uniform(.035, .06); f.soft(u, .06, .35, u + t, .51, 1.22, CLO[i % 6], .004, .2, .012, 'cl'); u += t + .022; i += 1
def closet(x0, y0, x1, y1, d):   # 키 큰 장(1.3m 에서 잘림): 문 앞면이 d 쪽
    x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); hor = d in 'ns'; w = (x1 - x0) if hor else (y1 - y0); dp = (y1 - y0) if hor else (x1 - x0); f = Fr((x0 + x1) / 2 if hor else (x0 if d == 'e' else x1), (y0 + y1) / 2 if not hor else (y0 if d == 's' else y1), d); f.box(-w / 2, 0, 0, w / 2, dp - .02, CUT + 1, BUILT); a, b = f.p(-w / 2, 0), f.p(w / 2, dp); capbox([(a[0], a[1]), (b[0], a[1]), (b[0], b[1]), (a[0], b[1])], CAPB); n = max(1, round(w / .5))
    for i in range(n): u0, u1 = -w / 2 + w * i / n, -w / 2 + w * (i + 1) / n; f.box(u0 + .002, dp - .02, .05, u1 - .002, dp, CUT + 1, BUILT); f.box((u1 - .05) if i % 2 == 0 else u0 + .038, dp, .95, (u1 - .038) if i % 2 == 0 else u0 + .05, dp + .018, 1.13, HANDLE, .003)
    for i in range(1, n): q, q2 = f.p(-w / 2 + w * i / n - .003, 0), f.p(-w / 2 + w * i / n + .003, dp); capbox([(q[0], q[1]), (q2[0], q[1]), (q2[0], q2[1]), (q[0], q2[1])], GAP, CUT + .003)
def counter(x0, y0, x1, y1, holes=()):   # 조리대: 상판에 개수대 자리를 비움
    box(x0 + .03, y0 + .03, 0, x1 - .03, y1 - .03, .80, BUILT); xs = sorted({x0, x1, *[v for h in holes for v in (h[0], h[2]) if x0 < v < x1]}); ys = sorted({y0, y1, *[v for h in holes for v in (h[1], h[3]) if y0 < v < y1]})
    for a, b in zip(xs, xs[1:]):
        for c, d in zip(ys, ys[1:]):
            if not any(h[0] - .001 <= a and b <= h[2] + .001 and h[1] - .001 <= c and d <= h[3] + .001 for h in holes): box(a, c, .835, b, d, .87, COUNTER)
    box(x0 + .015, y0 + .015, .80, x1 - .015, y1 - .015, .834, GAP) if not holes else None
def sink(x0, y0, x1, y1, d):   # d = 사람이 서는 쪽
    box(x0, y0, .655, x1, y1, .665, SINK); [box(*q, SINK) for q in ((x0 - .005, y0 - .005, .655, x0, y1 + .005, .872), (x1, y0 - .005, .655, x1 + .005, y1 + .005, .872), (x0, y0 - .005, .655, x1, y0, .872), (x0, y1, .655, x1, y1 + .005, .872))]; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; cyl(cx, cy, .665, .668, .045, CHR); cyl(cx, cy, .668, .669, .028, DARK)
    hor = d in 'ns'; dp = (y1 - y0) if hor else (x1 - x0); f = Fr(cx if hor else (x0 if d == 'e' else x1), cy if not hor else (y0 if d == 's' else y1), d); f.cyl(0, -.045, .87, 1.115, .013, CHR); f.box(-.011, -.055, 1.098, .011, min(.19, dp * .5), 1.118, CHR, .008)
def hob(x0, y0, x1, y1, n=3):
    box(x0, y0, .8705, x1, y1, .877, BLACK, .002); w, h = x1 - x0, y1 - y0; v = h > w; L = max(w, h); s = min(w, h); r = min(.095, s * .23, L * .19)
    pts = [(.27, .5), (.73, .5)] if n == 2 else [(.25, .30), (.75, .30), (.50, .72)] if n == 3 else [(.27, .28), (.73, .28), (.27, .72), (.73, .72)]
    for i, (a, b) in enumerate(pts): x, y = (x0 + b * w, y0 + a * h) if v else (x0 + a * w, y0 + b * h); q = r * (1 if i != 2 else .8); cyl(x, y, .877, .8776, q, RING, 48); cyl(x, y, .8776, .8779, q - .006, BLACK, 48)
def fridge(x0, y0, x1, y1, d): x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); hor = d in 'ns'; w = (x1 - x0) if hor else (y1 - y0); dp = (y1 - y0) if hor else (x1 - x0); f = Fr((x0 + x1) / 2 if hor else (x0 if d == 'e' else x1), (y0 + y1) / 2 if not hor else (y0 if d == 's' else y1), d); f.box(-w / 2 + .01, .02, .02, w / 2 - .01, dp - .03, CUT + 1, FRI); f.box(-w / 2 + .01, dp - .03, .04, w / 2 - .01, dp, CUT + 1, FRI, .004); a, b = f.p(-w / 2 + .01, .02), f.p(w / 2 - .01, dp); capbox([(a[0], a[1]), (b[0], a[1]), (b[0], b[1]), (a[0], b[1])], CAPB); f.box(-w / 2 + .05, dp, .75, -w / 2 + .07, dp + .025, 1.28, HANDLE, .004)
def washer(f): f.box(-.30, .02, 0, .30, .62, .85, CER, .012); f.box(-.29, .55, .74, .29, .625, .84, mat('wp', (.55, .56, .57), .3), .003); f.cyl(-.20, .60, .852, .858, .03, CHR)
def boiler(f): f.box(-.22, .01, .55, .22, .30, 1.28, CER, .015); [f.cyl(u, .15, .1, .55, .012, CHR) for u in (-.12, -.04, .04, .12)]
def tub(x0, y0, x1, y1): b = box(x0, y0, -.02, x1, y1, .52, CER, .03); s = box(x0 + .07, y0 + .07, .12, x1 - .07, y1 - .07, .80, CER, .10); s.hide_render = True; m = b.modifiers.new('bo', 'BOOLEAN'); m.operation = 'DIFFERENCE'; m.object = s; m.solver = 'EXACT'
def table(x, y, r=.27): cyl(x, y, .40, .425, r, OAK, 64); [cyl(x + r * .63 * math.cos(a), y + r * .63 * math.sin(a), .012, .41, .011, DARK) for a in (0, 2.09, 4.19)]
def dining(x, y, d, w=.75, n=2): f = Fr(x, y, d); f.box(-w / 2, -.35, .71, w / 2, .35, .735, OAK, .004); [f.box(a, b, 0, a + .04, b + .04, .71, DARK) for a in (-w / 2 + .03, w / 2 - .07) for b in (-.31, .27)]; o = {'n': 's', 's': 'n', 'e': 'w', 'w': 'e'}[d]; [chair(Fr(*f.p(u, 0), q), .22) for u in ((-w / 4, w / 4) if w > 1.05 else (0,)) for q in (d, o)]
R3 = IT.get('r3') or []; holes = [[mm(v) for v in q[1:5]] for q in R3 if q[0] == 'si']
def FRONT(x0, y0, x1, y1):   # 붙박이가 보는 쪽 = 같은 방 안에서 앞이 비어 있고 폭이 넓은 쪽(벽 너머 옆방을 보지 않게)
    c = ((x0 + x1) / 2, (y0 + y1) / 2); C = (('n', (c[0], y0 - 260), abs(x1 - x0)), ('s', (c[0], y1 + 260), abs(x1 - x0)), ('w', (x0 - 260, c[1]), abs(y1 - y0)), ('e', (x1 + 260, c[1]), abs(y1 - y0)))
    R = [r for r in G.body(IT) if not G.solid(r)]; fx = [r for r in IT['rooms'] if r['k'] == 'fix']
    for rs in ([r for r in R if G.inside(c, G.poly(r))], R):
        ok = [(d, L) for d, p, L in C if any(G.inside(p, G.poly(r)) for r in rs) and not any(G.inside(p, G.poly(r)) for r in fx)]
        if ok: return max(ok, key=lambda t: t[1])[0]
    return 's'

WL = G.walls(IT)
def snap(a, b, c, d):   # 붙박이 네모(mm)의 벽 쪽 변을 벽 안쪽 면에 딱 맞춤 — 벽 위로 올라타거나 벽과의 사이에 검은 틈이 생기지 않게(2026-12-31)
    E = [a, b, c, d]
    for x0, y0, x1, y1, th, *_ in WL:
        v = abs(x0 - x1) < 1
        if not v and abs(y0 - y1) >= 1: continue
        w = x0 if v else y0; lo, hi = sorted((y0, y1) if v else (x0, x1)); p, q = (b, d) if v else (a, c)
        if min(hi, q) - max(lo, p) < .4 * (q - p): continue
        i = (0 if w < (a + c) / 2 else 2) if v else (1 if w < (b + d) / 2 else 3); f = w + th / 2 if i < 2 else w - th / 2
        if abs(E[i] - f) <= 140: E[i] = f
    for i in (0, 1):   # 벽 사이에 낀 얕은 칸(신발장)은 그대로 — 맞추면 없어짐
        if E[i + 2] - E[i] < .55 * ([a, b, c, d][i + 2] - [a, b, c, d][i]): E[i], E[i + 2] = [a, b, c, d][i], [a, b, c, d][i + 2]
    return E
done = {q[0] for q in R3}
for r in IT['rooms']:   # 붙박이 칸: 이름으로 무엇인지
    if r['k'] != 'fix': continue
    b = [r['x'], r['y'], r['x'] + r['w'], r['y'] + r['h']]; q = [mm(v) for v in snap(*b)]; t = r['t']
    if '냉장고' in t: fridge(*q, r.get('fd') or FRONT(*b))
    elif '책상' in t: d = r.get('fd') or FRONT(*b); desk(Fr((q[0] + q[2]) / 2 if d in 'ns' else (q[0] if d == 'e' else q[2]), (q[1] + q[3]) / 2 if d in 'ew' else (q[1] if d == 's' else q[3]), d), max(q[2] - q[0], q[3] - q[1]) - .02 if d in 'ns' and q[2] - q[0] >= q[3] - q[1] or d in 'ew' and q[3] - q[1] >= q[2] - q[0] else min(q[2] - q[0], q[3] - q[1]), r.get('ch', True))   # ch: false = 침대를 놓으면 의자 놓을 자리가 없는 붙박이 책상
    elif any(k in t for k in ('싱크', '개수', '조리', '레인지', '인덕션', '주방', '가스')): counter(*q, holes=[h for h in holes if h[0] < q[2] and h[2] > q[0] and h[1] < q[3] and h[3] > q[1]])
    elif '세탁' in t: d = r.get('fd') or FRONT(*b); washer(Fr((q[0] + q[2]) / 2 if d in 'ns' else (q[0] if d == 'e' else q[2]), (q[1] + q[3]) / 2 if d in 'ew' else (q[1] if d == 's' else q[3]), d))
    elif '보일러' in t: d = r.get('fd') or FRONT(*b); boiler(Fr((q[0] + q[2]) / 2 if d in 'ns' else (q[0] if d == 'e' else q[2]), (q[1] + q[3]) / 2 if d in 'ew' else (q[1] if d == 's' else q[3]), d))
    elif '욕조' in t: tub(*q)
    else: closet(*q, r.get('fd') or FRONT(*b))
for q in R3:
    n = q[0]; N = [v for v in q[1:] if not isinstance(v, str)]; N = snap(*N[:4]) + N[4:] if n in ('cl', 'fr', 'ct') else N; d = next((v for v in q[1:] if isinstance(v, str)), 's'); M = [mm(v) for v in N]; f = Fr(M[0], M[1], d)
    if n == 'wc': wc(f)
    elif n == 'ba': basin(f, *([M[2]] if len(M) > 2 else []))
    elif n == 'sh': shower(f)
    elif n == 'tub': tub(*M)
    elif n == 'si': sink(*M, d)
    elif n == 'ho': hob(*M[:4], int(d) if d.isdigit() else 3)
    elif n == 'ho2': hob(*M[:4], 2)
    elif n == 'bq': bed(f, 1.5, True)
    elif n == 'bs': bed(f, 1.1, False)
    elif n == 'so': sofa(f, M[2] if len(M) > 2 else 1.6)
    elif n == 'dk': desk(f, M[2] if len(M) > 2 else 1.1)
    elif n == 'lo': low(f, M[2] if len(M) > 2 else 1.2)
    elif n == 'bk': shelf(f, M[2] if len(M) > 2 else .8)
    elif n == 'hn': rack(f, M[2] if len(M) > 2 else 1.0)
    elif n == 'wa': washer(f)
    elif n == 'bo': boiler(f)
    elif n == 'rt': table(M[0], M[1])
    elif n == 'dt': dining(M[0], M[1], d, M[2] if len(M) > 2 else .75)
    elif n == 'rg': box(M[0], M[1], 0, M[2], M[3], .012, RUG, .005)
    elif n == 'gl': P, _ = seg(*M[:4], .014, 0, CUT, GLASS); capbox(P, CAPG)   # 샤워 유리 칸막이
    elif n == 'pl': cyl(M[0], M[1], 0, .32, .13, POT); leaf(M[0], M[1], .32, 2.4, 40)
    elif n == 'cl': closet(*M, d)
    elif n == 'fr': fridge(*M, d)
    elif n == 'ct': counter(*M, holes=[h for h in holes if h[0] < M[2] and h[2] > M[0] and h[1] < M[3] and h[3] > M[1]])
    else: print('모르는 것', q)
# ----- 빛·카메라
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; bg = w.node_tree.nodes.get('Background') or w.node_tree.nodes.new('ShaderNodeBackground'); bg.inputs[0].default_value = (1, 1, 1, 1); bg.inputs[1].default_value = .9
sl = bpy.data.lights.new('sun', 'SUN'); sl.energy = 2.2; sl.angle = math.radians(9); so = bpy.data.objects.new('sun', sl); so.rotation_euler = (math.radians(24), math.radians(-22), 0); col.objects.link(so)
X0, Y0, X1, Y1 = [mm(v) for v in G.bbox(IT)]; pad = .28; X0 -= pad; Y0 -= pad; X1 += pad; Y1 += pad; W3, H3 = X1 - X0, Y1 - Y0; K = min(float(A.get('k', 230)), float(A.get('max', 1900)) / max(W3, H3)); W, H = round(W3 * K), round(H3 * K)
cam = bpy.data.cameras.new('c'); o = bpy.data.objects.new('c', cam); col.objects.link(o); sc.camera = o; o.location = ((X0 + X1) / 2, -(Y0 + Y1) / 2, 13); cam.type = 'ORTHO'; cam.sensor_fit = 'HORIZONTAL'; cam.ortho_scale = W3
r = sc.render; r.engine = 'CYCLES'; r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, 100; r.image_settings.file_format = 'PNG'; r.filepath = OUT; r.film_transparent = True; c = sc.cycles; c.device = 'CPU'; c.samples = int(A.get('spp', 48)); c.use_adaptive_sampling = True; c.adaptive_threshold = .02; c.use_denoising = True
try: c.denoiser = 'OPENIMAGEDENOISE'
except Exception as e: print('denoise', e)
c.max_bounces = 10; c.transparent_max_bounces = 12; c.caustics_reflective = False; c.caustics_refractive = False; c.sample_clamp_indirect = 6; vs = sc.view_settings; vs.view_transform = 'AgX'; vs.exposure = float(A.get('ev', .1))
try: vs.look = 'AgX - Medium High Contrast'
except Exception as e: print('look', e)
json.dump(dict(key=KEY, x0=X0, y0=Y0, w=W3, h=H3, k=K, W=W, H=H), open(OUT[:-4] + '.json', 'w')); bpy.ops.render.render(write_still=True); print('OK', OUT)
