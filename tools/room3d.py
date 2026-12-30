# 마곡사이언스파크뷰 11층 1101호(HUG 2024177195) 상상도 — 도면에서 잰 크기(data/plan_easy.json 과 같은 좌표, m)로 만든 입체. 도면 y(아래로 +) → 블렌더 -y
# 자리·크기 = 도면(data/hug_plans/2024177195_u.jpg, 1px = 15.75mm). 색·마감·가구·샤워기·거울·천장 높이는 지어낸 것 → 그림마다 '상상도 · 실제 모습 아님'
# 쓰는 법: pip install bpy → python tools/room3d.py -- view=living|room|deep|kitchen|enter|bath1|bath2|top|plan w=1200 h=900 spp=32 out=<파일>.png → python tools/room3d_sheet.py
import bpy, math, sys, random
from mathutils import Vector
A = dict(a.split('=') for a in sys.argv[sys.argv.index('--') + 1:]) if '--' in sys.argv else {}
W, H, SPP, OUT = int(A.get('w', 480)), int(A.get('h', 360)), int(A.get('spp', 24)), A.get('out', '/tmp/x.png')
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; col = sc.collection; CH = 2.30
VIEW = A.get('view', 'living'); TOP = VIEW in ('top', 'plan'); CUT = float(A.get('cut', 1.30)) if TOP else 9   # 위에서 볼 때는 1.3m 위를 잘라 냄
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
CAPS = []
def cap(x0, y0, x1, y1, m): CAPS.append((x0, y0, x1, y1, m.name))   # 잘린 자리는 나중에 덮개 색으로(벽 = 진한 색, 장 = 옅은 색)
def box(x0, y0, z0, x1, y1, z1, m, bev=0, sub=0, name='b'):
    x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); z0, z1 = sorted((z0, z1))
    if z0 >= CUT - .001: return None
    if z1 > CUT: z1 = CUT; cap(x0, y0, x1, y1, m)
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
# ----- 재질(색은 지어낸 것)
WALL = mat('wall', (.90, .89, .87), .9, bump=(260, .12, .0012)); CEIL = mat('ceil', (.9, .9, .89), .95); FLOOR = wood('floor', (.60, .44, .29), (.52, .37, .235)); BUILT = mat('built', (.80, .785, .75), .38); GAP = mat('gap', (.10, .10, .10), .8)
FR = mat('frame', (.80, .80, .79), .4); GLASS = mat('frost', (.97, .985, .98), .16, trans=.97); COUNTER = mat('counter', (.78, .77, .75), .22); STEEL = mat('steel', (.62, .63, .65), .28, 1); BLACK = mat('black', (.012, .012, .014), .08); HANDLE = mat('handle', (.35, .35, .36), .3, 1)
FAB = mat('sofa', (.42, .40, .37), .95, bump=(420, .45, .002)); FAB2 = mat('cushion', (.62, .47, .34), .95, bump=(420, .4, .002)); BED = mat('sheet', (.86, .86, .85), .92, bump=(300, .15, .001)); DUV = mat('duvet', (.47, .55, .64), .95, bump=(260, .2, .001)); OAK = wood('oak', (.62, .45, .30), (.58, .42, .27), (3, 1.2), .45); RUG = mat('rug', (.70, .68, .64), 1, bump=(500, .9, .004)); DARK = mat('dark', (.05, .05, .055), .5)
TIL = tile('splash', (.86, .86, .85), (.3, .15), .15, (.70, .70, .69), 'yz', .5); ENT = tile('entry', (.42, .42, .42), (.3, .3), .5, (.25, .25, .25)); STONE = mat('stone', (.70, .69, .67), .3)
TX = tile('bx', (.80, .79, .765), (.60, .30), .22, (.62, .61, .59), 'yz', coat=.3); TY = tile('by', (.80, .79, .765), (.60, .30), .22, (.62, .61, .59), 'xz', coat=.3); TF = tile('bf', (.27, .275, .28), (.20, .20), .45, (.16, .16, .165))
CER = mat('ceramic', (.93, .93, .925), .07, coat=.6); CHR = mat('chrome', (.80, .81, .82), .09, 1); MIR = mat('mirror', (.93, .94, .94), .01, 1); DOOR = mat('door', (.70, .665, .61), .45); EDOOR = mat('edoor', (.30, .305, .31), .42, .35); TOWEL = mat('towel', (.62, .70, .72), 1, bump=(500, .8, .003)); GREEN = mat('leaf', (.08, .20, .07), .55); POT = mat('pot', (.74, .73, .70), .6)
# ----- 바닥·천장·벽
box(-.1, -.1, -.06, 3.65, 6.10, 0, FLOOR, name='floor'); box(.95, 6.10, -.06, 3.65, 7.655, 0, FLOOR, name='floor2'); box(.95, 7.655, -.06, 1.859, 8.12, 0, FLOOR, name='floor3'); box(1.80, 7.70, -.12, 3.55, 8.7, -.06, ENT)
if not TOP: box(-.1, -.1, CH, 3.65, 8.75, CH + .06, CEIL)
box(-.12, -.12, -.1, .11, 8.75, CH, WALL); box(3.434, -.12, -.1, 3.66, 8.75, CH, WALL)
WS, WE, SILL, HEAD = .725, 2.819, .90, 2.12
box(.11, -.12, -.1, WS, .134, CH, WALL); box(WE, -.12, -.1, 3.434, .134, CH, WALL); box(WS, -.12, -.1, WE, .134, SILL, WALL); box(WS, -.12, HEAD, WE, .134, CH, WALL)
box(WS - .01, .02, SILL - .02, WE + .01, .165, SILL + .012, FR, .004)   # 창턱
wx = (WS, 1.307, 2.221, WE - .05)
for x in wx: box(x, -.03, SILL, x + .05, .05, HEAD, FR, .004)
for a, b in zip(wx, wx[1:]):   # 가로대는 세로대 사이에만(겹치면 까만 점이 생김)
    for z in (SILL + .012, HEAD - .05): box(a + .05, -.026, z, b, .046, z + .05, FR, .004)
OS, OE, DH = .788, 2.756, 2.10   # 방·거실 사이 미닫이 자리
box(.1, 2.622, 0, OS, 2.811, CH, WALL); box(OE, 2.622, 0, 3.44, 2.811, CH, WALL); box(OS, 2.622, DH, OE, 2.811, CH, WALL)
for x in (OS, OE - .04): box(x, 2.612, 0, x + .04, 2.821, DH, FR, .003)
box(OS + .04, 2.614, DH - .04, OE - .04, 2.819, DH - .001, FR, .003); box(OS + .04, 2.64, 0, OE - .04, 2.79, .006, FR)
def door(x0, x1, y):   # 미닫이 문짝: 틀 + 뿌연 유리
    f = .055; box(x0, y - .017, .008, x0 + f, y + .017, DH - .045, FR, .003); box(x1 - f, y - .017, .008, x1, y + .017, DH - .045, FR, .003)
    for a, b in ((.008, .10), (DH - .115, DH - .045), (1.02, 1.055)): box(x0 + f, y - .015, a, x1 - f, y + .015, b, FR, .002)
    box(x0 + f, y - .003, .10, x1 - f, y + .003, DH - .115, GLASS)
w3 = (OE - OS - .08) / 3; door(OE - .04 - w3, OE - .04, 2.755); door(OE - .07 - w3, OE - .07, 2.715); door(OE - .10 - w3, OE - .10, 2.675)   # 세 짝을 오른쪽으로 밀어 열어 둠(침대가 보이게)
# 욕실·수납·배관 덩어리(도면 y 6.087~8.56)
BX0, BX1, BY0, BY1, D0, D1 = .118, .890, 6.213, 8.552, 6.735, 7.340   # 욕실 안쪽 0.77×2.34m, 문 자리
box(.1, 6.087, 0, 1.859, 6.213, CH, WALL); box(1.733, 6.213, 0, 1.859, 6.700, CH, WALL); box(1.733, 7.600, 0, 1.859, 8.56, CH, WALL); box(1.020, 8.094, 0, 1.733, 8.56, CH, WALL)
box(.898, 6.213, -.1, 1.020, D0, CH, WALL); box(.898, D1, -.1, 1.020, 8.56, CH, WALL); box(.898, D0, 2.02, 1.020, D1, CH, WALL)
box(2.819, 7.095, 0, 3.44, 7.70, CH, WALL)
box(.11, 8.56, -.12, 1.880, 8.75, CH, WALL); box(2.770, 8.56, -.12, 3.434, 8.75, CH, WALL); box(1.880, 8.56, 2.06, 2.770, 8.75, CH, WALL)
def skirt(x0, y0, x1, y1): box(x0, y0, 0, x1, y1, .06, FR, .002)
skirt(.11, .134, .118, 2.622); skirt(.11, 2.811, .118, 6.087); skirt(.118, 6.079, 1.859, 6.087); skirt(3.426, 2.811, 3.434, 3.914); skirt(1.859, 6.079, 1.867, 6.70); skirt(1.859, 7.60, 1.867, 7.655); skirt(.118, .134, WE, .142); skirt(.118, 2.811, OS, 2.819); skirt(OE, 2.811, 3.426, 2.819); skirt(2.811, 7.103, 2.819, 7.655)
# ----- 붙박이(자리는 도면대로)
def cab(y0, y1, z0, z1, n, x=2.819, m=BUILT, h='mid', x1=3.434):   # 앞면이 왼쪽(거실)을 보는 장
    box(x + .02, y0, z0, x1, y1, z1, GAP); d = (y1 - y0) / n
    for i in range(n):
        a, b = y0 + d * i + .0018, y0 + d * (i + 1) - .0018; box(x, a, z0 + .002, x + .02, b, z1 - .002, m, .0015); s = b - .035 if i % 2 == 0 else a + .035
        if h == 'mid': box(x - .018, s - .006, (z0 + z1) / 2 - .09, x, s + .006, (z0 + z1) / 2 + .09, HANDLE, .003)
cab(.134, 1.561, .06, 2.20, 3); cab(1.565, 2.575, .06, 2.20, 2); box(2.819, .134, 2.20, 3.434, 2.58, CH, WALL); box(2.85, .134, 0, 3.434, 2.58, .06, BUILT); box(2.819, 2.575, 0, 3.434, 2.622, CH, WALL)
cab(3.914, 4.780, .06, 2.20, 2); box(2.85, 3.914, 0, 3.434, 5.394, .06, BUILT); box(2.819, 3.914, 2.20, 3.434, 7.095, CH, WALL)
FRI = mat('fridge', (.70, .71, .72), .32, .7); box(2.836, 4.785, .06, 3.434, 5.384, 2.198, GAP); box(2.808, 4.79, .07, 2.835, 5.384, 1.36, FRI, .004); box(2.808, 4.79, 1.37, 2.835, 5.384, 2.19, FRI, .004); box(2.785, 4.83, .95, 2.808, 4.85, 1.34, HANDLE, .004); box(2.785, 4.83, 1.40, 2.808, 4.85, 1.75, HANDLE, .004)
box(2.812, 5.386, .0, 3.434, 5.394, 2.20, BUILT)
# 주방: 개수대 5.48~6.08 · 레인지 6.43~7.02(도면 기호 자리)
cab(5.395, 7.093, .10, .80, 4, h='none'); box(2.835, 5.395, .80, 3.434, 7.093, .835, GAP); box(2.87, 5.395, 0, 3.434, 7.093, .10, GAP); box(3.426, 5.395, .87, 3.434, 7.093, 1.45, TIL); cab(5.395, 7.093, 1.45, 2.20, 4, x=3.10, h='none')
for a in ((2.80, 5.390, 2.905, 7.094), (2.905, 5.390, 3.315, 5.560), (2.905, 6.070, 3.315, 7.094), (3.315, 5.390, 3.434, 7.094)): box(a[0], a[1], .835, a[2], a[3], .87, COUNTER)   # 상판(개수대 자리는 비움)
SINK = mat('sink', (.55, .56, .57), .32, 1)
box(2.905, 5.560, .655, 3.315, 6.070, .665, SINK); [box(*q, SINK) for q in ((2.900, 5.555, .655, 2.905, 6.075, .872), (3.315, 5.555, .655, 3.320, 6.075, .872), (2.905, 5.555, .655, 3.315, 5.560, .872), (2.905, 6.070, .655, 3.315, 6.075, .872))]; cyl(3.11, 5.815, .665, .668, .045, CHR); cyl(3.11, 5.815, .668, .669, .028, DARK)
cyl(3.365, 5.815, .87, 1.115, .013, CHR); box(3.135, 5.804, 1.098, 3.378, 5.826, 1.118, CHR, .008); cyl(3.146, 5.815, 1.075, 1.10, .010, CHR); box(3.35, 5.826, .955, 3.38, 5.880, .967, CHR, .004)
box(2.850, 6.430, .8705, 3.345, 7.012, .877, BLACK, .002)
RING = mat('ring', (.10, .10, .105), .35)
for x, y, r in ((3.00, 6.57, .085), (3.00, 6.86, .095), (3.21, 6.72, .075)): cyl(x, y, .877, .8776, r, RING, 48); cyl(x, y, .8776, .8779, r - .006, BLACK, 48)
box(3.10, 6.42, 1.405, 3.434, 7.02, 1.449, STEEL, .003)   # 레인지 위 후드
if not TOP: cyl(3.33, 5.47, .87, 1.03, .030, CER); cyl(3.33, 5.47, 1.03, 1.055, .012, CHR); cyl(3.37, 6.22, .87, .98, .040, CER)
# ----- 수납(욕실 앞 양쪽)
def cabN(x0, x1, y, y1, s):   # 앞면이 남쪽(s=1) 또는 북쪽(s=-1)을 보는 장. y = 앞면
    box(x0, y - .02 * s, .06, x1, y1, 2.18, GAP); box(x0, y - .03 * s, 0, x1, y1, .06, BUILT); d = (x1 - x0) / 2
    for k in range(2):
        a, b = x0 + d * k + .0018, x0 + d * (k + 1) - .0018; box(a, y - .02 * s, .062, b, y, 2.178, BUILT, .0015); q = b - .035 if k == 0 else a + .035; box(q - .006, y, 1.03, q + .006, y + .018 * s, 1.21, HANDLE, .003)
    box(x0, y, 2.18, x1, y1, CH, WALL)
cabN(1.022, 1.733, 6.690, 6.214, 1); cabN(1.022, 1.733, 7.652, 8.093, -1)
# ----- 현관
box(1.859, 7.655, -.06, 2.840, 7.743, .004, STONE, .003); cab(7.735, 8.555, .12, 2.20, 2, x=2.846); box(2.90, 7.735, -.06, 3.434, 8.555, .12, GAP); box(2.846, 7.705, 2.20, 3.434, 8.56, CH, WALL); box(2.842, 7.700, -.06, 3.434, 7.733, 2.20, BUILT)
EX0, EX1 = 1.905, 2.745
box(1.880, 8.545, -.06, 1.905, 8.70, 2.06, HANDLE); box(2.745, 8.545, -.06, 2.770, 8.70, 2.06, HANDLE); box(1.905, 8.545, 2.035, 2.745, 8.70, 2.06, HANDLE)
box(EX0 + .003, 8.560, -.052, EX1 - .003, 8.605, 2.032, EDOOR, .002); box(1.955, 8.535, .93, 2.020, 8.560, 1.22, BLACK, .006); box(1.975, 8.505, .985, 1.995, 8.536, 1.005, CHR, .004); box(1.972, 8.497, .985, 2.110, 8.509, 1.005, CHR, .005); cyl(2.325, 8.555, 1.45, 1.451, .001, CHR); box(2.312, 8.553, 1.437, 2.338, 8.561, 1.463, CHR, .008)
box(2.812, 7.50, 1.14, 2.819, 7.57, 1.26, CER, .002)   # 스위치(있을 만한 것 — 지어냄)
box(1.95, 7.80, -.06, 2.72, 8.22, -.052, mat('mat', (.16, .165, .17), 1, bump=(400, .8, .003)), .002)
# ----- 욕실
FZ = -.05
box(BX0 - .02, BY0 - .01, FZ - .05, .905, BY1 + .02, FZ, TF); box(.10, 6.205, FZ, BX0, 8.56, 2.18, TX); box(BX0, 6.205, FZ, BX1 + .008, BY0 + .004, 2.18, TY); box(BX0, BY1, FZ, BX1 + .008, 8.562, 2.18, TY); box(BX1, BY0 + .004, FZ, .899, D0, 2.18, TX); box(BX1, D1, FZ, .899, BY1, 2.18, TX); box(BX1, D0, 2.02, .899, D1, 2.18, TX)
if not TOP: box(.10, 6.20, 2.18, .905, 8.565, 2.22, CEIL)
box(.886, D0, FZ, 1.024, D0 + .028, 2.02, FR, .002); box(.886, D1 - .028, FZ, 1.024, D1, 2.02, FR, .002); box(.886, D0 + .028, 1.992, 1.024, D1 - .028, 2.02, FR, .002); box(.886, D0 + .028, FZ, 1.024, D1 - .028, .012, STONE, .003)
if VIEW == 'enter': box(.975, D0 + .030, .014, 1.012, D1 - .030, 1.990, DOOR, .002); box(1.030, D1 - .16, .985, 1.042, D1 - .045, 1.001, CHR, .004); box(1.010, D1 - .065, .985, 1.040, D1 - .047, 1.001, CHR, .004)
else: box(1.030, D0 - .014, .012, 1.605, D0 + .022, 1.985, DOOR, .002); box(1.527, D0 + .020, .985, 1.545, D0 + .052, 1.001, CHR, .004); box(1.44, D0 + .040, .985, 1.555, D0 + .052, 1.001, CHR, .004)   # 문짝은 밖으로 열어 둠(도면대로)
def loft(R, m, name='loft', seg=56, p=2.35):   # 타원(살짝 네모진)을 쌓아 만든 도기
    V, F = [], []
    for z, cx, cy, rx, ry in R:
        for i in range(seg):
            a = 2 * math.pi * i / seg; c, s = math.cos(a), math.sin(a); V.append((cx + rx * abs(c) ** (2 / p) * (1 if c >= 0 else -1), -(cy + ry * abs(s) ** (2 / p) * (1 if s >= 0 else -1)), z))
    n = len(R)
    for k in range(n - 1):
        for i in range(seg): j = (i + 1) % seg; F.append((k * seg + i, k * seg + j, (k + 1) * seg + j, (k + 1) * seg + i))
    F.append(tuple(range(seg))[::-1]); F.append(tuple((n - 1) * seg + i for i in range(seg)))
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); me.update(); o = bpy.data.objects.new(name, me); col.objects.link(o); me.materials.append(m)
    for q in me.polygons: q.use_smooth = len(q.vertices) == 4
    e = o.modifiers.new('e', 'EDGE_SPLIT'); e.split_angle = math.radians(38); return o
TC = .493   # 변기: 뒷벽에서 0.66m
loft([(FZ, TC, 6.545, .115, .215), (.06, TC, 6.545, .108, .205), (.16, TC, 6.565, .118, .215), (.24, TC, 6.600, .150, .245), (.30, TC, 6.620, .175, .262), (.345, TC, 6.627, .186, .270), (.365, TC, 6.627, .184, .268)], CER, 'bowl')
loft([(.366, TC, 6.655, .186, .236), (.384, TC, 6.655, .188, .238), (.388, TC, 6.655, .184, .234)], CER, 'seat'); loft([(.390, TC, 6.655, .184, .234), (.404, TC, 6.655, .186, .236), (.412, TC, 6.655, .172, .222)], CER, 'lid')
box(TC - .185, 6.222, .36, TC + .185, 6.415, .735, CER, .028); box(TC - .195, 6.219, .737, TC + .195, 6.425, .775, CER, .012); cyl(TC, 6.32, .775, .782, .020, CHR)
# 세면대·거울장(남쪽 끝)
SC = .495; bs = box(SC - .250, 8.165, .66, SC + .250, 8.548, .815, CER, .035, name='basin')
bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1, location=(SC, -8.335, .845)); sp = bpy.context.active_object; sp.scale = (.205, .125, .150); sp.data.materials.append(CER); bo = bs.modifiers.new('bo', 'BOOLEAN'); bo.operation = 'DIFFERENCE'; bo.object = sp; bo.solver = 'EXACT'; sp.hide_render = True
loft([(.355, SC, 8.462, .060, .075), (.375, SC, 8.458, .072, .088), (.50, SC, 8.448, .088, .100), (.672, SC, 8.436, .108, .112)], CER, 'ped'); cyl(SC, 8.335, .696, .700, .022, CHR)
cyl(SC, 8.495, .812, .925, .020, CHR); box(SC - .013, 8.375, .895, SC + .013, 8.500, .917, CHR, .006); box(SC - .010, 8.44, .925, SC + .010, 8.520, .937, CHR, .004)
box(BX0 + .004, 8.440, .985, BX1 - .004, 8.551, 1.010, STONE, .002)   # 선반(도면 남쪽 끝의 두꺼운 줄)
if not TOP: box(BX0 + .02, 8.425, 1.09, BX1 - .02, 8.551, 1.95, BUILT, .002); box(BX0 + .024, 8.421, 1.094, .5035, 8.426, 1.946, MIR); box(.5065, 8.421, 1.094, BX1 - .024, 8.426, 1.946, MIR); cyl(.22, 8.50, 1.01, 1.115 if False else 1.075, .028, POT)
# 샤워기(자리는 지어냄) — 서쪽 벽
SY = 7.78; box(BX0, SY - .085, .985, BX0 + .055, SY + .085, 1.030, CHR, .010); cyl(BX0 + .045, SY, 1.09, 1.86, .010, CHR); [box(BX0, SY - .012, z, BX0 + .05, SY + .012, z + .024, CHR, .004) for z in (1.09, 1.84)]; box(BX0 + .03, SY - .016, 1.70, BX0 + .085, SY + .016, 1.745, CHR, .006)
if not TOP:
    rod((BX0 + .068, SY, 1.655), (BX0 + .128, SY, 1.845), .0115, CHR); hx, hz = BX0 + .134, 1.862; rod((hx - .016, SY, hz + .018), (hx + .006, SY, hz - .007), .050, CHR, 56); rod((hx + .006, SY, hz - .007), (hx + .0075, SY, hz - .0087), .044, CER, 56)
    pts = [(BX0 + .075, 1.665), (BX0 + .085, 1.45), (BX0 + .10, 1.10), (BX0 + .105, .82), (BX0 + .085, .66), (BX0 + .055, .72), (BX0 + .03, .985)]; cu = bpy.data.curves.new('hose', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = .0065; cu.bevel_resolution = 4; spn = cu.splines.new('NURBS'); spn.points.add(len(pts) - 1); spn.order_u = 4; spn.use_endpoint_u = True
    for q, (x, z) in zip(spn.points, pts): q.co = (x, -(SY + .035 * math.sin((1.7 - z) * 2.2)), z, 1)
    ho = bpy.data.objects.new('hose', cu); cu.materials.append(CHR); col.objects.link(ho)
box(.44, 7.62, FZ, .54, 7.72, FZ + .002, CHR)   # 배수구
box(BX1 - .055, 7.535, 1.255, BX1 - .043, 8.005, 1.267, CHR, .003); [box(BX1 - .056, y, 1.250, BX1, y + .014, 1.272, CHR, .003) for y in (7.52, 8.006)]
if not TOP: soft(BX1 - .066, 7.62, .86, BX1 - .032, 7.92, 1.275, TOWEL, .003, .12, .012, 'towel')
box(BX0, 6.86, .60, BX0 + .05, 7.00, .615, CHR, .003); 
if not TOP: rl = cyl(BX0 + .055, 6.93, .50, .60, .048, BED)
# ----- 가구(크기 재 보려고 넣은 것)
soft(.17, .20, .06, 1.27, 2.22, .30, OAK, 0.0, bev=.01, name='bedbase'); soft(.18, .21, .30, 1.26, 2.21, .50, BED, .003, bev=.05, name='matt'); soft(.13, .62, .47, 1.31, 2.25, .56, DUV, .016, .28, .045, 'duvet'); soft(.30, .27, .50, .92, .60, .62, BED, .02, .22, .06, 'pil')
soft(.13, 2.98, .12, .90, 4.48, .40, FAB, .003, bev=.04, name='sbase'); soft(.13, 2.98, .38, .36, 4.48, .80, FAB, .006, .3, .06, 'sback'); soft(.13, 2.92, .12, .90, 3.06, .58, FAB, .004, bev=.045, name='arm1'); soft(.13, 4.40, .12, .90, 4.54, .58, FAB, .004, bev=.045, name='arm2'); soft(.34, 3.07, .39, .91, 3.73, .52, FAB, .008, .25, .05, 'c1'); soft(.34, 3.735, .39, .91, 4.39, .52, FAB, .008, .25, .05, 'c2'); c = soft(.33, 3.12, .52, .50, 3.52, .86, FAB2, .01, .2, .07, 'pc')
for x, y in ((.2, 3.0), (.84, 3.0), (.2, 4.46), (.84, 4.46)): cyl(x, y, 0, .13, .018, DARK)
box(.95, 3.05, 0, 2.45, 4.75, .012, RUG, .005); cyl(1.45, 3.80, .40, .425, .27, OAK, 64); [cyl(1.45 + .17 * math.cos(a), 3.80 + .17 * math.sin(a), .012, .41, .011, DARK) for a in (0, 2.09, 4.19)]
box(2.85, 2.84, .715, 3.42, 3.89, .74, OAK, .003); [box(x, y, 0, x + .03, y + .03, .716, DARK) for x, y in ((2.87, 2.86), (3.37, 2.86), (2.87, 3.84), (3.37, 3.84))]; box(3.14, 3.22, .7405, 3.36, 3.54, .755, STEEL, .003); lid = box(3.355, 3.22, .75, 3.363, 3.54, .97, DARK, .002)
soft(2.50, 3.16, .43, 2.93, 3.58, .48, FAB, .003, bev=.02, name='seat'); soft(2.47, 3.17, .52, 2.52, 3.57, .84, FAB, .003, bev=.02, name='bk'); [cyl(x, y, 0, .44, .012, DARK) for x, y in ((2.53, 3.19), (2.90, 3.19), (2.53, 3.55), (2.90, 3.55))]
# 거실 남쪽 벽의 낮은 서랍장(1.2×0.35m)·액자·화분
box(.20, 5.735, .10, 1.40, 6.078, .70, OAK, .004); [box(.205 + .4 * k, 5.720, .112 + .295 * j, .597 + .4 * k, 5.736, .400 + .295 * j, BUILT, .002) for k in range(3) for j in range(2)]; [cyl(x, y, 0, .10, .014, DARK) for x, y in ((.25, 5.78), (1.35, 5.78), (.25, 6.04), (1.35, 6.04))]
if not TOP: box(.48, 6.060, 1.12, 1.12, 6.086, 1.62, DARK, .003); box(.495, 6.056, 1.135, 1.105, 6.062, 1.605, mat('art', (.80, .77, .70), .9)); cyl(.80, 6.055, 1.30, 1.301, .001, DARK); box(.62, 6.053, 1.24, .80, 6.057, 1.47, mat('art1', (.55, .33, .22), .9)); box(.76, 6.051, 1.30, .98, 6.055, 1.40, mat('art2', (.24, .33, .36), .9))
cyl(1.26, 5.91, .70, .83, .062, POT)
random.seed(4)
for k in range(26):
    a = random.random() * 6.28; e = random.uniform(.55, 1.35); L0 = random.uniform(.10, .20); x, y, z = 1.26, 5.91, .83; px, py, pz = x + math.cos(a) * math.cos(e) * L0, y + math.sin(a) * math.cos(e) * L0, z + math.sin(e) * L0; nx, ny = -math.sin(a) * .022, math.cos(a) * .022; mx_, my_, mz = (x + px) / 2, (y + py) / 2, (z + pz) / 2 + .015
    if pz < CUT: me = bpy.data.meshes.new('lf'); me.from_pydata([(x, -y, z), (mx_ + nx, -(my_ + ny), mz), (px, -py, pz), (mx_ - nx, -(my_ - ny), mz)], [], [(0, 1, 2, 3)]); o = bpy.data.objects.new('lf', me); col.objects.link(o); me.materials.append(GREEN)
# 커튼(양쪽으로 걷음)
def curtain(x0, x1, y, m):
    n = 90; V = []; F = []
    for i in range(n + 1):
        t = i / n; x = x0 + (x1 - x0) * t; yy = y + .035 * math.sin(t * math.pi * 2 * 6) + .008 * math.sin(t * 23)
        V += [(x, -yy, .05), (x, -yy, min(2.24, CUT))]
        if i: F.append((2 * i - 2, 2 * i, 2 * i + 1, 2 * i - 1))
    me = bpy.data.meshes.new('cur'); me.from_pydata(V, [], F); o = bpy.data.objects.new('cur', me); col.objects.link(o); me.materials.append(m); [setattr(p, 'use_smooth', True) for p in me.polygons]
CUR = mat('curtain', (.88, .87, .84), .95); curtain(.42, .86, .22, CUR); curtain(2.46, 2.80, .22, CUR); box(.40, .19, 2.235, 2.81, .25, 2.27, FR, .003)
# ----- 빛: 북향이라 해가 바로 안 들고 하늘빛만 + 천장 등
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; bg = w.node_tree.nodes.get('Background') or w.node_tree.nodes.new('ShaderNodeBackground'); bg.inputs[0].default_value = (1, 1, 1, 1) if TOP else (.74, .86, 1, 1); bg.inputs[1].default_value = float(A.get('sky', .9 if TOP else 3.6))
def area(x, y, z, sx, sy, pw, c, rot, portal=False):
    l = bpy.data.lights.new('a', 'AREA'); l.shape = 'RECTANGLE'; l.size = sx; l.size_y = sy; l.energy = pw; l.color = c; o = bpy.data.objects.new('a', l); o.location = (x, -y, z); o.rotation_euler = rot; col.objects.link(o)
    if portal: l.cycles.is_portal = True
    return o
if TOP:
    C1 = mat('capw', (.055, .065, .08), .8); C2 = mat('capb', (.60, .59, .56), .8)
    for q, (x0, y0, x1, y1, nm) in enumerate(CAPS):   # 덮개 높이를 0.05mm 씩 달리함 — 모서리에서 두 벽이 겹치면 까맣게 나오던 것
        o = CUT; CUT = 99
        if nm in ('wall', 'bx', 'by', 'frame', 'handle', 'door', 'edoor'): k = nm == 'wall'; box(x0, y0, o + (.004 if k else .016) + q * 5e-5, x1, y1, o + (.006 if k else .018) + q * 5e-5, C1 if nm in ('wall', 'bx', 'by') else mat('capf', (.30, .32, .35), .8))
        elif nm in ('gap', 'built', 'fridge', 'steel'): box(x0, y0, o + .001, x1, y1, o + .003, C2)
        CUT = o
    sl = bpy.data.lights.new('sun', 'SUN'); sl.energy = float(A.get('sun', 2.2)); sl.angle = math.radians(9); so = bpy.data.objects.new('sun', sl); so.rotation_euler = (math.radians(24), math.radians(-22), 0); col.objects.link(so)
else:
    area((WS + WE) / 2, -.13, (SILL + HEAD) / 2, WE - WS, HEAD - SILL, 1, (1, 1, 1), (math.pi / 2, 0, math.pi), True)
    LED = mat('led', (1, 1, 1), .5, emit=(1, .955, .88), es=float(A.get('led', 8))); LEDB = mat('ledb', (.9, .9, .9), .5)
    for x, y, s in ((1.45, 4.35, .30), (1.40, 1.35, .24)): box(x - s, y - s, CH - .055, x + s, y + s, CH, LEDB, .01); box(x - s + .02, y - s + .02, CH - .062, x + s - .02, y + s - .02, CH - .05, LED, .004)
    LED2 = mat('led2', (1, 1, 1), .5, emit=(1, .955, .88), es=float(A.get('led2', 26)))
    for x, y in ((2.33, 6.55), (2.33, 7.3), (1.40, 7.16)): cyl(x, y, CH - .012, CH - .002, .055, LED2)
    cyl(2.33, 8.15, CH - .03, CH, .11, LEDB); cyl(2.33, 8.15, CH - .036, CH - .028, .095, LED2 if False else mat('led3', (1, 1, 1), .5, emit=(1, .955, .88), es=14)); box(3.11, 5.5, 1.440, 3.14, 6.40, 1.449, LED)
    box(.36, 7.22, 2.165, .64, 7.50, 2.18, LEDB, .004); box(.375, 7.235, 2.160, .625, 7.485, 2.168, mat('led4', (1, 1, 1), .5, emit=(1, .965, .91), es=float(A.get('ledb', 16))), .003)
# ----- 카메라: 서 있는 자리(도면 좌표)·보는 쪽(0 = 창 쪽, 180 = 현관 쪽)·눈높이 1.5m — 아이폰 기본 카메라(24mm, 대각 84도)와 같은 화각
CAM = {'living': dict(cx=2.46, cy=6.62, yaw=12.6, sh=-.085, ev=1.2), 'enter': dict(cx=2.30, cy=7.95, yaw=5, sh=-.085, ev=1.25), 'room': dict(cx=1.56, cy=2.74, yaw=1, sh=-.115, ev=.55), 'deep': dict(cx=1.62, cy=.36, yaw=184, sh=-.085, ev=1.15),
       'kitchen': dict(cx=1.70, cy=3.42, yaw=196, sh=-.085, ev=1.35), 'bath1': dict(cx=.52, cy=8.22, cz=1.58, yaw=0, pit=17, ev=1.5), 'bath2': dict(cx=.50, cy=6.62, cz=1.58, yaw=180, pit=13, ev=1.5), 'top': dict(cx=1.77, cy=4.31, cz=13.0, ev=.1), 'plan': dict(cx=1.77, cy=4.315, cz=13.0, ev=.1)}[VIEW]   # plan = 원근 없이 바로 위 — 도면과 나란히 놓으면 벽·가구 자리가 그대로 맞음
for k in CAM: CAM[k] = float(A.get(k, CAM[k]))
cz = CAM.get('cz', float(A.get('cz', 1.5))); cam = bpy.data.cameras.new('c'); o = bpy.data.objects.new('c', cam); col.objects.link(o); sc.camera = o; o.location = (CAM['cx'], -CAM['cy'], cz); cam.clip_start = .02; cam.sensor_fit = 'HORIZONTAL'; cam.sensor_width = 36
if TOP:
    o.rotation_euler = (0, 0, 0); cam.angle_x = 2 * math.atan(float(A.get('wd', 4.45)) / 2 / cz)   # wd = 바닥 높이에서 그림 가로가 담는 길이(m)
    if VIEW == 'plan': cam.type = 'ORTHO'; cam.ortho_scale = float(A.get('wd', 4.10))
else: o.rotation_euler = (math.radians(90 - CAM.get('pit', 0)), 0, math.radians(CAM['yaw'])); d = math.hypot(W, H); cam.angle_x = 2 * math.atan(math.tan(math.radians(float(A.get('fov', 84)) / 2)) * W / d); cam.shift_y = CAM.get('sh', 0)
r = sc.render; r.engine = 'CYCLES'; r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, 100; r.image_settings.file_format = 'PNG'; r.filepath = OUT; r.film_transparent = TOP; c = sc.cycles; c.device = 'CPU'; c.samples = SPP; c.use_adaptive_sampling = True; c.adaptive_threshold = .02; c.use_denoising = True
try: c.denoiser = 'OPENIMAGEDENOISE'
except Exception as e: print('denoise', e)
c.max_bounces = 18; c.diffuse_bounces = 6; c.glossy_bounces = 6; c.transmission_bounces = 16; c.transparent_max_bounces = 16; c.caustics_reflective = False; c.caustics_refractive = False; c.sample_clamp_indirect = 6
vs = sc.view_settings; vs.view_transform = A.get('vt', 'AgX'); vs.exposure = CAM['ev']
try: vs.look = 'AgX - Medium High Contrast'
except Exception as e: print('look', e)
bpy.ops.render.render(write_still=True); print('OK', OUT)
