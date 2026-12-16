"""Previz cinza (Blender) para o prompt de expressões — 28 s, 9:16, 30 fps.

Cabeça base: MakeHuman base mesh (CC0) em assets/. Rig e expressões feitos aqui em código.
Rodar:  blender -b --python previz.py -- [--test]      (gera previz.blend; --test renderiza poses de teste)
"""
import bpy, math, sys, os
from mathutils import Vector, Matrix, Euler

AQUI = os.path.dirname(os.path.abspath(__file__))
FPS, DUR = 30, 28.0
ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []

def sm(x):                         # smoothstep 0..1
    x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)

def fall(d, r):                    # queda suave a partir do centro
    if d >= r: return 0.0
    t = 1 - (d / r) ** 2; return t * t

# ---------------------------------------------------------------- importar
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=os.path.join(AQUI, 'assets/makehuman_base_CC0.obj'), use_split_groups=True)
J = {}
for o in list(bpy.data.objects):
    if o.name.startswith('joint-'):
        vs = [o.matrix_world @ v.co for v in o.data.vertices]
        J[o.name[6:]] = sum(vs, Vector()) / len(vs)
    keep = o.name in ('body', 'helper-l-eye', 'helper-r-eye', 'helper-upper-teeth', 'helper-lower-teeth', 'helper-tongue')
    if not keep:
        bpy.data.objects.remove(o, do_unlink=True)
for o in bpy.data.objects:                       # aplicar a rotação do OBJ (Y-up) na malha
    o.data.transform(o.matrix_world); o.matrix_world = Matrix()
body = bpy.data.objects['body']; body.name = 'corpo'
olhoE, olhoD = bpy.data.objects['helper-l-eye'], bpy.data.objects['helper-r-eye']
dsup, dinf = bpy.data.objects['helper-upper-teeth'], bpy.data.objects['helper-lower-teeth']
lingua = bpy.data.objects['helper-tongue']

# cortar a parte de baixo do corpo (fora do quadro) para ficar leve
bm_del = [v.index for v in body.data.vertices if v.co.z < 3.2]
import bmesh
bm = bmesh.new(); bm.from_mesh(body.data)
bm.verts.ensure_lookup_table()
bmesh.ops.delete(bm, geom=[bm.verts[i] for i in bm_del], context='VERTS')
bm.to_mesh(body.data); bm.free()

# ---------------------------------------------------------------- marcos do rosto (x+ = esquerda DELA = direita do quadro)
EYE = {+1: J['l-eye'], -1: J['r-eye']}
SEAM_Z = 6.607                                   # linha entre os lábios (medida no corte da malha)
# lábio de cima x de baixo: distância geodésica (pela malha) até uma semente em cada lábio.
# Os lábios só se unem nos cantos, então o caminho de um para o outro dá a volta pelo canto.
import heapq
_bm = bmesh.new(); _bm.from_mesh(body.data); _bm.verts.ensure_lookup_table()
def _ok(v): return abs(v.co.x) < 0.75 and 6.10 < v.co.z < 7.0 and v.co.y < -0.9
def _semente(z0, z1):
    return min((v for v in _bm.verts if abs(v.co.x) < 0.02 and z0 < v.co.z < z1 and v.co.y < -1.4), key=lambda v: v.co.y)
def _dij(src):
    d = {src.index: 0.0}; h = [(0.0, src.index)]
    while h:
        dd, i = heapq.heappop(h)
        if dd > d.get(i, 1e9): continue
        v = _bm.verts[i]
        for e in v.link_edges:
            o = e.other_vert(v)
            if not _ok(o): continue
            nd = dd + e.calc_length()
            if nd < d.get(o.index, 1e9):
                d[o.index] = nd; heapq.heappush(h, (nd, o.index))
    return d
DL, DU = _dij(_semente(6.52, 6.59)), _dij(_semente(6.66, 6.73))
def lado_inf(i):                                  # 0 = lábio de cima/rosto, 1 = lábio de baixo/queixo
    if i not in DL or i not in DU: return None
    return sm(0.5 + (DU[i] - DL[i]) / 0.12)
LABIO_INF = {i for i in DL if lado_inf(i) > 0.5}
_bm.free()
CANTO = lambda s: Vector((0.235 * s, -1.45, 6.655))
PIV_MAND = Vector((0, -0.50, 6.90))              # articulação da mandíbula (aprox. ATM)

# ---------------------------------------------------------------- shape keys
body.shape_key_add(name='Basis')
BASE = [v.co.copy() for v in body.data.vertices]

i_atual = [0]
def key(nome, fn):
    k = body.shape_key_add(name=nome, from_mix=False)
    for i, p in enumerate(BASE):
        i_atual[0] = i
        d = fn(p)
        if d is not None and d.length_squared > 0:
            k.data[i].co = p + d
    return k

def blob(p, c, r, disp, esc=(1, 1, 1)):
    q = p - c; q = Vector((q.x / esc[0], q.y / esc[1], q.z / esc[2]))
    return Vector(disp) * fall(q.length, r)

def frente(p, y0=-1.0):                          # só a face da frente
    return sm((y0 - p.y) / 0.25)

for s, lado in ((+1, 'E'), (-1, 'D')):           # E = esquerda dela (direita do quadro)
    c = CANTO(s)
    key(f'sorriso_{lado}', lambda p, c=c, s=s: (blob(p, c, 0.30, (0.05 * s, 0.05, 0.085))
        + blob(p, c + Vector((0.12 * s, 0.05, 0.16)), 0.25, (0.01 * s, 0.0, 0.045))) * frente(p))
    key(f'boca_baixo_{lado}', lambda p, c=c, s=s: (blob(p, c, 0.26, (0.025 * s, 0.0, -0.075))
        + blob(p, c + Vector((0.03 * s, 0.03, -0.12)), 0.2, (0, -0.01, -0.03))) * frente(p))
    def sneer(p, s=s):
        li = lado_inf(i_atual[0])
        if li is not None and li > 0.5: return None
        lab = blob(p, Vector((0.11 * s, -1.58, 6.71)), 0.20, (0.01 * s, 0.02, 0.085), esc=(1.2, 1, 0.8))
        asa = blob(p, Vector((0.14 * s, -1.50, 6.93)), 0.16, (0.0, 0.0, 0.045))
        return (lab + asa) * frente(p)
    key(f'labio_sobe_{lado}', sneer)
    key(f'nariz_franze_{lado}', lambda p, s=s: (blob(p, Vector((0.12 * s, -1.55, 6.95)), 0.18, (0.01 * s, 0.01, 0.055))
        + blob(p, Vector((0.05 * s, -1.66, 7.12)), 0.16, (0.0, 0.025, -0.02))
        + blob(p, Vector((0.32 * s, -1.42, 7.05)), 0.18, (0.0, 0.0, 0.03))) * frente(p))
    e = EYE[s]
    key(f'sobrancelha_sobe_{lado}', lambda p, s=s: (blob(p, Vector((0.40 * s, -1.42, 7.50)), 0.26, (0, 0, 0.08), esc=(1.3, 1, 0.8))
        + blob(p, Vector((0.20 * s, -1.55, 7.50)), 0.22, (0, 0, 0.03))) * frente(p, -0.9) * sm((p.z - 7.30) / 0.08))
    key(f'sobrancelha_desce_{lado}', lambda p, s=s: (blob(p, Vector((0.17 * s, -1.60, 7.47)), 0.24, (-0.03 * s, -0.01, -0.075), esc=(1.3, 1, 0.9))
        + blob(p, Vector((0.40 * s, -1.45, 7.47)), 0.22, (0, 0, -0.035))) * frente(p, -0.9) * sm((p.z - 7.30) / 0.08))

    def palpebra(p, ang, e=e, s=s, sup=True):
        q = p - e
        if q.y > -0.04 or q.length > 0.36 or abs(q.x) > 0.24: return None
        if sup and q.z < 0.02: return None
        if not sup and q.z > 0.0: return None
        # peso: máximo na borda da pálpebra, some em direção à sobrancelha/bochecha
        borda = 0.055 if sup else -0.07
        w = fall(abs(q.z - borda), 0.17 if sup else 0.12) * fall(abs(q.x), 0.24) * sm((0.34 - q.length) / 0.08)
        R = Matrix.Rotation(math.radians(ang) * w, 3, 'X')
        return (R @ q) - q
    key(f'pisca_{lado}', lambda p, f=palpebra: f(p, 40))
    key(f'arregala_{lado}', lambda p, f=palpebra: f(p, -14))
    key(f'arregala_inf_{lado}', lambda p, f=palpebra: f(p, 9, sup=False))

# ---------------------------------------------------------------- esqueleto
arm_d = bpy.data.armatures.new('rig'); rig = bpy.data.objects.new('rig', arm_d)
bpy.context.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT')
def osso(n, a, b, pai=None, conn=False):
    e = arm_d.edit_bones.new(n); e.head, e.tail = Vector(a), Vector(b)
    if pai: e.parent = arm_d.edit_bones[pai]; e.use_connect = conn
    return e
osso('peito', J['spine-1'], J['neck'])
osso('pescoco', J['neck'], J['head'], 'peito', True)
osso('cabeca', J['head'], J['head-2'], 'pescoco', True)
osso('mandibula', PIV_MAND, J['jaw'], 'cabeca')
for s, l in ((+1, 'E'), (-1, 'D')):
    osso(f'ombro_{l}', J[f'{"l" if s > 0 else "r"}-clavicle'], J[f'{"l" if s > 0 else "r"}-shoulder'], 'peito')
    osso(f'olho_{l}', EYE[s], EYE[s] + Vector((0, -0.3, 0)), 'cabeca')
t = [J['tongue-1'], J['tongue-2'], J['tongue-3'], J['tongue-4'], J['tongue-4'] + Vector((0, -0.07, -0.01))]
for i in range(4):
    osso(f'lingua{i+1}', t[i], t[i + 1], 'mandibula' if i == 0 else f'lingua{i}', i > 0)
bpy.ops.object.mode_set(mode='OBJECT')
for pb in rig.pose.bones: pb.rotation_mode = 'XYZ'

# ---------------------------------------------------------------- pesos
def grupos(ob, nomes):
    return {n: ob.vertex_groups.new(name=n) for n in nomes}
G = grupos(body, ['peito', 'pescoco', 'cabeca', 'mandibula', 'ombro_E', 'ombro_D'])
for v in body.data.vertices:
    p = BASE[v.index]
    w = {}
    hc = sm((p.z - 6.05) / 0.55)                          # cabeça x pescoço
    nk = sm((p.z - 5.25) / 0.6) * (1 - hc)
    jaw = 0.0
    if p.y < -0.55:
        li = lado_inf(v.index)
        pos = sm((6.50 - p.z) / 0.25)                 # fora da área medida: abaixo da boca vai com o queixo
        below = pos if li is None else li
        below *= 1 - sm((abs(p.x) - 0.45) / 0.25)
        jaw = below * sm((-p.y - 0.55) / 0.45) * sm((p.z - 5.95) / 0.30) * (1 - sm((abs(p.x) - 0.55) / 0.15))
    w['mandibula'] = hc * jaw
    w['cabeca'] = hc * (1 - jaw)
    w['pescoco'] = nk
    resto = max(0.0, 1 - hc - nk)
    ob = sm((abs(p.x) - 0.35) / 0.7) * sm((p.z - 4.4) / 0.5)
    w['ombro_E' if p.x > 0 else 'ombro_D'] = resto * ob
    w['peito'] = resto * (1 - ob)
    for n, val in w.items():
        if val > 0.001: G[n].add([v.index], val, 'REPLACE')

def preso(ob, bone):
    ob.vertex_groups.new(name=bone).add([v.index for v in ob.data.vertices], 1.0, 'REPLACE')
preso(dsup, 'cabeca'); preso(dinf, 'mandibula')
preso(olhoE, 'olho_E'); preso(olhoD, 'olho_D')
LG = grupos(lingua, ['lingua1', 'lingua2', 'lingua3', 'lingua4'])
for v in lingua.data.vertices:
    y = v.co.y                                             # da raiz (-0.68) até a ponta (-1.39)
    pos = [(-0.683, 'lingua1'), (-0.973, 'lingua2'), (-1.179, 'lingua3'), (-1.352, 'lingua4')]
    ws = []
    for i, (yc, n) in enumerate(pos):
        ws.append((n, max(0.0, 1 - abs(y - (yc - 0.1)) / 0.24)))
    tot = sum(x for _, x in ws) or 1
    for n, x in ws:
        if x > 0: LG[n].add([v.index], x / tot, 'REPLACE')

for ob in (body, dsup, dinf, olhoE, olhoD, lingua):
    m = ob.modifiers.new('rig', 'ARMATURE'); m.object = rig
    ob.parent = rig
body.modifiers.new('suave', 'SUBSURF').levels = 1

# camisa simples (casca do tronco) para o previz não ficar com o peito nu
camisa = body.copy(); camisa.data = body.data.copy(); camisa.name = 'camisa'
bpy.context.collection.objects.link(camisa)
camisa.shape_key_clear()
bm = bmesh.new(); bm.from_mesh(camisa.data); bm.verts.ensure_lookup_table()
for co, no in (((0, -0.55, 5.50), (0, -0.30, 1)), ((0.42, 0, 5.62), (0.28, 0, 1)), ((-0.42, 0, 5.62), (-0.28, 0, 1))):
    geo = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=geo, plane_co=co, plane_no=Vector(no).normalized(), clear_outer=True)
bm.to_mesh(camisa.data); bm.free()
camisa.modifiers.clear()
so = camisa.modifiers.new('esp', 'SOLIDIFY'); so.thickness = 0.12; so.offset = 0.0
m = camisa.modifiers.new('rig', 'ARMATURE'); m.object = rig
camisa.modifiers.move(1, 0)
camisa.modifiers.new('suave', 'SUBSURF').levels = 1

# ---------------------------------------------------------------- materiais (cinza de previz)
def mat(n, cor):
    m = bpy.data.materials.new(n); m.diffuse_color = (*cor, 1); return m
argila = mat('argila', (0.55, 0.55, 0.55))
body.data.materials.append(argila)
camisa.data.materials.clear(); camisa.data.materials.append(mat('camisa', (0.30, 0.30, 0.31)))
for d in (dsup, dinf): d.data.materials.append(mat('dente', (0.85, 0.85, 0.82)))
lingua.data.materials.append(mat('lingua', (0.62, 0.45, 0.45)))
for o, s in ((olhoE, 1), (olhoD, -1)):          # íris escura para mostrar a direção do olhar
    br, ir = mat('olho_branco', (0.82, 0.82, 0.8)), mat('iris', (0.12, 0.12, 0.12))
    o.data.materials.append(br); o.data.materials.append(ir)
    c = EYE[s]
    for poly in o.data.polygons:
        q = (o.data.vertices[poly.vertices[0]].co - c).normalized()
        if q.y < -0.80: poly.material_index = 1

# ---------------------------------------------------------------- cena, câmera, luz
sc = bpy.context.scene
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, int(DUR * FPS)
sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
sc.render.engine = 'BLENDER_WORKBENCH'
sh = sc.display.shading
sh.light = 'STUDIO'; sh.color_type = 'MATERIAL'; sh.show_cavity = True; sh.cavity_type = 'BOTH'
sh.show_specular_highlight = False
sc.world = bpy.data.worlds.new('w'); sc.world.color = (0.09, 0.09, 0.095)
sc.display.render_aa = '8'
cam_d = bpy.data.cameras.new('cam'); cam_d.lens = 35; cam_d.sensor_width = 24.89
cam = bpy.data.objects.new('cam', cam_d); bpy.context.collection.objects.link(cam)
cam.location = (0.0, -8.4, 6.75)
cam.rotation_euler = (Vector((0, 0, 6.45)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
if '--close' in ARGS:
    cam_d.lens = 85; cam.location = (0.0, -7.0, 6.75); cam.rotation_euler = (Vector((0, -1.3, 6.75)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
sc.camera = cam

# ---------------------------------------------------------------- animação
SK = body.data.shape_keys.key_blocks
LF = float(next((a.split('=')[1] for a in ARGS if a.startswith('--lf=')), '0.40'))
LR = float(next((a.split('=')[1] for a in ARGS if a.startswith('--lr=')), '8'))
MAND_SINAL = float(next((a.split('=')[1] for a in ARGS if a.startswith('--mand=')), '1'))
def chave_sk(n, t, v):
    SK[n].value = v; SK[n].keyframe_insert('value', frame=1 + t * FPS)
def chave_osso(b, t, rot=None, loc=None, esc=None):
    pb = rig.pose.bones[b]
    if rot is not None:
        pb.rotation_euler = Euler([math.radians(a) for a in rot]); pb.keyframe_insert('rotation_euler', frame=1 + t * FPS)
    if loc is not None:
        pb.location = loc; pb.keyframe_insert('location', frame=1 + t * FPS)
    if esc is not None:
        pb.scale = esc; pb.keyframe_insert('scale', frame=1 + t * FPS)

# canais: lista de (tempo, valor) por canal, interpolação suave entre eles
CAN = {}
def c(nome, *pts): CAN.setdefault(nome, []).extend(pts)

# --- linha do tempo (segundos) — segue a tabela do prompt ---
# cabeça: (inclina p/ frente +, gira, tomba) graus; gira negativo = para a esquerda do quadro
c('cab_x', (0, 8), (1.7, 8), (2.4, 5), (5.6, 5), (6.9, -10), (12.6, -10), (13.2, 0), (24.7, 0), (25.3, -14), (28, -14))
c('cab_z', (0, 0), (1.7, 0), (2.4, -12), (5.6, -12), (6.9, 10), (12.6, 10), (13.2, -8), (16.3, -8), (17.0, 14), (24.7, 14), (25.3, 0), (28, 0))
c('cab_y', (0, 0), (1.7, 0), (2.4, 7), (5.6, 7), (6.9, -4), (12.6, -4), (13.2, 0), (16.3, 0), (17.0, -7), (24.7, -7), (25.3, 0), (28, 0))
c('peito_z', (0, 0), (15.5, 0), (16.1, -14), (20.8, -14), (22.4, 0), (28, 0))
c('ombro_D', (0, 0), (13.3, 0), (13.9, 1), (20.8, 1), (21.6, 0), (28, 0))   # direito dela = esquerda do quadro
c('ombro_E', (0, 0), (13.9, 0), (14.5, 1), (21.6, 1), (22.4, 0), (28, 0))
c('olhos_x', (0, 9), (1.7, 9), (2.4, 4), (28, 4))                       # olhar para cima no início
c('olhos_z', (0, 0), (28, 0))
c('mandibula', (0, 0), (5.6, 0), (6.9, 8), (7.4, 8), (9.2, 3), (14.7, 3), (15.3, 17), (28, 17))
c('sorriso_E', (0, 0), (0.3, 0), (0.9, 0.7), (3.7, 0.7), (4.3, 0.9), (7.4, 0.9), (8.3, 0), (28, 0))
c('sorriso_D', (0, 0), (3.7, 0), (4.3, 0.9), (8.3, 0.9), (9.2, 0), (28, 0))
c('sobrancelha_sobe_E', (0, 0), (0.9, 0), (1.5, 1.0), (7.4, 1.0), (9.2, 0), (28, 0))
c('sobrancelha_desce_E', (0, 0.6), (0.9, 0.6), (1.5, 0), (9.4, 0), (10.5, 0.4), (10.6, 0.4), (12.4, 1.0), (22.5, 1.0), (24.6, 0.45), (28, 0.45))
c('sobrancelha_desce_D', (0, 0.6), (1.5, 0.6), (3.7, 0.2), (9.4, 0.2), (10.5, 0.6), (22.5, 0.6), (24.6, 0.45), (28, 0.45))
c('pisca_E', (0, 0), (2.6, 0), (3.05, 1), (3.15, 1), (3.5, 0), (22.5, 0), (24.6, 0.3), (28, 0.3))
c('pisca_D', (0, 0), (22.5, 0), (24.6, 0.3), (28, 0.3))
c('labio_sobe_E', (0, 0), (4.4, 0), (4.9, 1), (9.4, 1), (10.0, 1), (28, 1))
c('labio_sobe_D', (0, 0), (4.9, 0), (5.4, 1), (28, 1))
c('boca_baixo_E', (0, 0), (7.4, 0), (8.3, 0.9), (28, 0.9))
c('boca_baixo_D', (0, 0), (8.3, 0), (9.2, 0.9), (28, 0.9))
c('nariz_franze_D', (0, 0), (9.4, 0), (9.95, 1), (22.5, 1), (24.6, 0), (28, 0))
c('nariz_franze_E', (0, 0), (9.95, 0), (10.5, 1), (22.5, 1), (24.6, 0), (28, 0))
c('arregala_D', (0, 0), (10.6, 0), (11.2, 1), (22.5, 1), (24.6, 0), (28, 0))
c('arregala_E', (0, 0), (11.2, 0), (11.8, 1), (22.5, 1), (24.6, 0), (28, 0))
c('arregala_inf_D', (0, 0), (10.6, 0), (11.2, 0.6), (22.5, 0.6), (24.6, 0), (28, 0))
c('arregala_inf_E', (0, 0), (11.2, 0), (11.8, 0.6), (22.5, 0.6), (24.6, 0), (28, 0))
# língua: para fora (cm além do lábio), lado (+ = direita do quadro), meio sobe, torção (graus)
c('lingua_fora', (0, 0), (17.2, 0), (18.3, 1), (19.7, 1), (20.7, 0), (28, 0))
c('lingua_lado', (0, 0), (18.5, 0), (19.0, 1), (19.5, -1), (19.7, -1), (20.7, 0), (28, 0))
c('lingua_meio', (0, 0), (25.4, 0), (25.8, 1), (28, 1))
c('lingua_torce', (0, 0), (26.0, 0), (27.2, 360), (28, 360))

def avaliar(pts, t):
    pts = sorted(pts)
    if t <= pts[0][0]: return pts[0][1]
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        if t0 <= t <= t1:
            return v0 + (v1 - v0) * sm((t - t0) / (t1 - t0) if t1 > t0 else 1)
    return pts[-1][1]

def aplicar(t):
    v = lambda n: avaliar(CAN[n], t)
    pesc = rig.pose.bones['pescoco']; cab = rig.pose.bones['cabeca']
    cx, cz, cy = v('cab_x'), v('cab_z'), v('cab_y')
    pesc.rotation_euler = Euler((math.radians(cx * 0.4), math.radians(cy * 0.4), math.radians(cz * 0.4)))
    cab.rotation_euler = Euler((math.radians(cx * 0.6), math.radians(cy * 0.6), math.radians(cz * 0.6)))
    rig.pose.bones['peito'].rotation_euler = Euler((0, 0, math.radians(v('peito_z'))))
    for l, s in (('E', 1), ('D', -1)):
        rig.pose.bones[f'ombro_{l}'].rotation_euler = Euler((0, 0, 0))
        rig.pose.bones[f'ombro_{l}'].location = (0, 0, 0)
        # o osso do ombro aponta para fora: subir = girar em torno do eixo Y local (à frente)
        rig.pose.bones[f'ombro_{l}'].rotation_euler = Euler((0, math.radians(0), math.radians(0)))
        rig.pose.bones[f'ombro_{l}'].rotation_euler[2] = 0
        rig.pose.bones[f'ombro_{l}'].rotation_euler[1] = 0
        rig.pose.bones[f'ombro_{l}'].rotation_euler[0] = math.radians(-22 * v(f'ombro_{l}'))
        eye = rig.pose.bones[f'olho_{l}']
        eye.rotation_euler = Euler((math.radians(v('olhos_x')), 0, math.radians(v('olhos_z'))))
    rig.pose.bones['mandibula'].rotation_euler = Euler((math.radians(v('mandibula') * MAND_SINAL), 0, 0))
    for n in SK.keys():
        if n != 'Basis': SK[n].value = v(n) if n in CAN else 0.0
    fora, lado, meio, torce = v('lingua_fora'), v('lingua_lado'), v('lingua_meio'), v('lingua_torce')
    L1 = rig.pose.bones['lingua1']
    L1.location = (0, LF * fora, 0)                       # desliza para a frente ao longo do osso
    L1.rotation_euler = Euler((math.radians(LR * fora + 10 * meio), 0, math.radians(-12 * lado)))
    for i, n in enumerate(['lingua2', 'lingua3', 'lingua4']):
        b = rig.pose.bones[n]
        curva = (-20 * fora if i == 2 else 0) + (25 * meio if i == 0 else -12 * meio if i == 2 else 0)
        b.rotation_euler = Euler((math.radians(curva), math.radians(torce / 3), 0))

for f in range(sc.frame_start, sc.frame_end + 1):
    t = (f - 1) / FPS
    aplicar(t)
    for pb in rig.pose.bones:
        pb.keyframe_insert('rotation_euler', frame=f); pb.keyframe_insert('location', frame=f)
    for n in SK.keys():
        if n != 'Basis': SK[n].keyframe_insert('value', frame=f)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(AQUI, 'previz.blend'))

if '--test' in ARGS:
    os.makedirs(os.path.join(AQUI, 'testes'), exist_ok=True)
    sc.render.resolution_percentage = 40
    TT = [float(x) for x in next((a.split('=')[1] for a in ARGS if a.startswith('--t=')), '0.2,1.5,3.05,5.4,6.9,9.2,10.5,12.4,14.5,15.5,17.0,18.3,19.0,25.8,26.6,27.5').split(',')]
    for t in TT:
        sc.frame_set(int(1 + t * FPS))
        sc.render.filepath = os.path.join(AQUI, 'testes', f't{t:05.2f}.png')
        bpy.ops.render.render(write_still=True)
