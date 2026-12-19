"""VSL de venda 9:16 — MODELO GENÉRICO (Blender, Eevee). 30 s, 1080x1920, 30 fps = 900 quadros.

Troque os textos, preços e cores no bloco CONFIG e renderize de novo. Nada mais precisa mudar.
  Teste de 1 quadro:   blender -b --python scripts/cena_vsl.py -f 450
  Vídeo inteiro:       blender -b --python scripts/cena_vsl.py -a
  Montar MP4:          ffmpeg -framerate 30 -i frames/frame_%04d.png -c:v libx264 -pix_fmt yuv420p output/vsl-30s.mp4
  Com narração:        ... -i assets/narracao.mp3 -c:a aac -shortest output/vsl-30s.mp4
"""
import bpy, math, os, random
from mathutils import Vector

# =============================== CONFIG (edite aqui) ===============================
CONFIG = {
    'fonte': '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
    'fonte_fina': '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
    'cor_fundo': (0.010, 0.020, 0.060),      # azul-marinho
    'cor_texto': (1.0, 1.0, 1.0),
    'cor_destaque': (0.10, 0.85, 1.0),       # ciano
    'cor_problema': (1.0, 0.30, 0.28),       # vermelho suave
    'cor_ok': (0.20, 0.95, 0.45),            # verde do check
    # Cena 1 — gancho (0–3 s): a última linha fica em destaque
    'gancho': ['Você ainda perde', 'tempo e dinheiro', 'com ISSO?'],
    # Cena 2 — problema (3–9 s): três frases, uma por vez
    'problemas': ['Preço alto', 'Entrega demorada', 'Suporte que some'],
    # Cena 3 — solução (9–18 s)
    'solucao': 'Compre em reais',
    'solucao_sub': 'pagamento simples • entrega rápida',
    # Cena 4 — oferta (18–25 s): dois cartões
    'ofertas': [
        {'nome': 'Plano Básico', 'desc': 'tudo para começar', 'preco': 'R$ 19,90', 'letra_pequena': 'válido por 30 dias'},
        {'nome': 'Plano Pro', 'desc': 'tudo do Básico e mais', 'preco': 'R$ 49,90', 'letra_pequena': 'válido por 30 dias'},
    ],
    # Cena 5 — CTA (25–30 s)
    'site': 'sualoja.com.br',
    'cta_sub': 'Entrega imediata • Garantia de 7 dias',
    'rodape': 'suporte: (00) 00000-0000',
}
# ===================================================================================

FPS, DUR = 30, 30.0
AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
C = CONFIG
random.seed(7)

def sm(x):
    x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)

def F(t): return int(round(t * FPS)) + 1

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'BLENDER_EEVEE'
sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
sc.render.resolution_percentage = 80   # render aqui sem GPU: 864x1536, ampliado para 1080x1920 na montagem
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, int(DUR * FPS)
sc.render.filepath = os.path.join(AQUI, 'frames', 'frame_')
sc.render.image_settings.file_format = 'PNG'
sc.view_settings.view_transform = 'Standard'
sc.eevee.taa_render_samples = 6
w = bpy.data.worlds.new('fundo'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs['Color'].default_value = (*C['cor_fundo'], 1)
FONTE = bpy.data.fonts.load(C['fonte']); FONTE_FINA = bpy.data.fonts.load(C['fonte_fina'])

# ---------------------------------------------------------------- materiais com fade
ALFAS = []   # (node Value, lista de (t, alfa))
def material(cor, emissao=1.0, alfa_base=1.0, metal=None):
    m = bpy.data.materials.new('m'); m.use_nodes = True
    m.surface_render_method = 'BLENDED'
    nt = m.node_tree; ns = nt.nodes; ns.clear()
    out = ns.new('ShaderNodeOutputMaterial')
    if metal is None:
        sh = ns.new('ShaderNodeEmission'); sh.inputs['Color'].default_value = (*cor, 1); sh.inputs['Strength'].default_value = emissao
    else:
        sh = ns.new('ShaderNodeBsdfPrincipled'); sh.inputs['Base Color'].default_value = (*cor, 1)
        sh.inputs['Metallic'].default_value = metal[0]; sh.inputs['Roughness'].default_value = metal[1]
        sh.inputs['Emission Color'].default_value = (*cor, 1); sh.inputs['Emission Strength'].default_value = emissao
    tr = ns.new('ShaderNodeBsdfTransparent'); mix = ns.new('ShaderNodeMixShader')
    val = ns.new('ShaderNodeValue'); val.outputs[0].default_value = 1.0
    mul = ns.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = alfa_base
    nt.links.new(val.outputs[0], mul.inputs[0]); nt.links.new(mul.outputs[0], mix.inputs['Fac'])
    nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(sh.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])
    return m, val

def texto(txt, tam, cor, pos, fonte=None, emissao=1.0, alinh='CENTER', alfa=1.0):
    cu = bpy.data.curves.new('t', 'FONT'); cu.body = txt; cu.font = fonte or FONTE
    cu.size = tam; cu.align_x = alinh; cu.align_y = 'CENTER'; cu.extrude = 0.0
    o = bpy.data.objects.new('txt', cu); bpy.context.collection.objects.link(o)
    o.location = pos; o.rotation_euler = (math.radians(90), 0, 0)
    m, v = material(cor, emissao, alfa); cu.materials.append(m)
    return o, v

def caixa(tam, pos, cor, bevel=0.1, emissao=0.0, metal=(0.0, 0.4), alfa=1.0, segs=6):
    bpy.ops.mesh.primitive_cube_add(location=pos); o = bpy.context.object
    o.scale = (tam[0] / 2, tam[1] / 2, tam[2] / 2); bpy.ops.object.transform_apply(scale=True)
    b = o.modifiers.new('b', 'BEVEL'); b.width = bevel; b.segments = segs
    m, v = material(cor, emissao, alfa, metal=metal); o.data.materials.append(m)
    return o, v

# animação de entrada/saída de cada elemento: (objeto, node alfa, t_entra, t_sai, subida)
ELEM = []
def anima(o, v, t_in, t_out, subida=0.25):
    ELEM.append((o, v, t_in, t_out, subida, o.location.copy()))
    return o

ENTRA, SAI = 0.35, 0.35
def aplica(t):
    for o, v, t_in, t_out, sub, base in ELEM:
        a = sm((t - t_in) / ENTRA) * (1 - sm((t - (t_out - SAI)) / SAI))
        v.outputs[0].default_value = a
        o.location = base + Vector((0, 0, -sub * (1 - sm((t - t_in) / (ENTRA * 1.6)))))
        o.hide_render = a <= 0.001

# ---------------------------------------------------------------- fundo: linhas de código caindo
FRAG = ['{ }', '=>', '</>', 'fn()', '0101', '[ ]', '++', '&&', 'if', '//', '::', 'let', '== ', '#']
CODIGO = []
for i in range(46):
    o, v = texto(random.choice(FRAG), random.uniform(0.22, 0.38), C['cor_destaque'],
                 (random.uniform(-4.4, 4.4), 3.0, random.uniform(-8, 8)), fonte=FONTE_FINA, emissao=1.0, alfa=random.uniform(0.06, 0.14))
    v.outputs[0].default_value = 1.0
    CODIGO.append((o, random.uniform(0.25, 0.6), o.location.z))
# brilho difuso atrás de tudo (dá profundidade ao azul)
bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 6, 0), rotation=(math.radians(90), 0, 0))
halo = bpy.context.object
mh = bpy.data.materials.new('halo'); mh.use_nodes = True; nt = mh.node_tree; ns = nt.nodes; ns.clear()
o_ = ns.new('ShaderNodeOutputMaterial'); em = ns.new('ShaderNodeEmission'); gr = ns.new('ShaderNodeTexGradient'); gr.gradient_type = 'SPHERICAL'
tc = ns.new('ShaderNodeTexCoord'); mp = ns.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (2.0, 2.0, 2.0)
cr = ns.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].color = (*C['cor_fundo'], 1); cr.color_ramp.elements[1].color = (0.016, 0.045, 0.11, 1)
nt.links.new(tc.outputs['Generated'], mp.inputs[0]); mp.inputs['Location'].default_value = (-1.0, -1.0, 0)
nt.links.new(mp.outputs[0], gr.inputs[0]); nt.links.new(gr.outputs['Fac'], cr.inputs[0]); nt.links.new(cr.outputs[0], em.inputs[0])
nt.links.new(em.outputs[0], o_.inputs[0]); halo.data.materials.append(mh)

# ---------------------------------------------------------------- luz (para os objetos 3D)
for loc, en in (((-4, -8, 6), 1400), ((5, -6, 2), 700), ((0, 4, 6), 900)):
    bpy.ops.object.light_add(type='AREA', location=loc); l = bpy.context.object
    l.data.energy = en; l.data.size = 6
    l.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()

# ---------------------------------------------------------------- CENA 1 — gancho (0–3 s)
g = C['gancho']
anima(*texto(g[0], 0.78, C['cor_texto'], (0, 0, 1.6)), 0.15, 3.15)
anima(*texto(g[1], 0.78, C['cor_texto'], (0, 0, 0.55)), 0.45, 3.15)
anima(*texto(g[2], 1.15, C['cor_destaque'], (0, 0, -0.85), emissao=1.6), 0.85, 3.15, subida=0.4)

# ---------------------------------------------------------------- CENA 2 — problema (3–9 s)
cartao, cv = caixa((2.9, 0.06, 1.85), (-1.9, 0, 3.2), (0.025, 0.05, 0.12), bevel=0.14, metal=(0.3, 0.45))
chip, chv = caixa((0.42, 0.08, 0.32), (-2.75, -0.03, 3.45), (0.85, 0.68, 0.30), bevel=0.04, metal=(1.0, 0.25))
faixa, fv = caixa((2.3, 0.07, 0.10), (-1.9, -0.03, 2.75), (0.30, 0.45, 0.65), bevel=0.03, metal=(0.3, 0.5))
for o, v in ((cartao, cv), (chip, chv), (faixa, fv)):
    anima(o, v, 3.1, 9.1, subida=0.3)
    o.parent = None
alerta, av = texto('!', 2.2, C['cor_problema'], (1.9, 0, 3.2), emissao=1.4)
anima(alerta, av, 3.3, 9.1, subida=0.3)
for i, txt in enumerate(C['problemas']):
    anima(*texto(txt, 0.72, C['cor_texto'], (0, 0, 0.4 - i * 1.15)), 3.6 + i * 1.7, 9.15)
PROB_OBJ = [cartao, chip, faixa]

# ---------------------------------------------------------------- CENA 3 — solução (9–18 s)
cel, celv = caixa((2.6, 0.32, 5.2), (0, 0.4, 1.7), (0.05, 0.06, 0.09), bevel=0.32, metal=(0.4, 0.3), segs=8)
tela, tv = caixa((2.3, 0.05, 4.75), (0, 0.22, 1.7), (0.012, 0.03, 0.08), bevel=0.22, emissao=0.6, metal=(0.0, 0.9), segs=8)
rs, rsv = texto('R$', 1.25, C['cor_texto'], (0, 0.1, 2.5), emissao=1.2)
ok, okv = texto('✓', 1.3, C['cor_ok'], (0, 0.1, 0.9), emissao=1.5)
barra, bv = caixa((1.6, 0.04, 0.32), (0, 0.15, -0.15), C['cor_destaque'], bevel=0.14, emissao=1.0, metal=(0.0, 0.3))
for o, v, t0 in ((cel, celv, 9.1), (tela, tv, 9.2), (rs, rsv, 9.6), (barra, bv, 10.2), (ok, okv, 11.0)):
    anima(o, v, t0, 18.1, subida=0.3)
anima(*texto(C['solucao'], 0.86, C['cor_texto'], (0, -0.4, -2.05)), 12.0, 18.15)
anima(*texto(C['solucao_sub'], 0.42, C['cor_destaque'], (0, -0.4, -3.0), fonte=FONTE_FINA, emissao=1.3), 12.6, 18.15)
CEL_OBJ = [cel, tela, rs, ok, barra]

# ---------------------------------------------------------------- CENA 4 — oferta (18–25 s)
for i, of in enumerate(C['ofertas']):
    zc = 2.05 - i * 4.0; t0 = 18.2 + i * 0.9
    borda, bv2 = caixa((6.2, 0.04, 3.55), (0, 0.12, zc), C['cor_destaque'], bevel=0.3, emissao=1.6, metal=(0.0, 0.3), segs=8)
    painel, pv = caixa((6.0, 0.08, 3.35), (0, 0.05, zc), (0.015, 0.035, 0.09), bevel=0.26, emissao=0.5, metal=(0.0, 0.9), segs=8)
    anima(borda, bv2, t0, 25.1, 0.3); anima(painel, pv, t0, 25.1, 0.3)
    anima(*texto(of['nome'], 0.58, C['cor_texto'], (0, -0.1, zc + 1.15)), t0 + 0.1, 25.15)
    anima(*texto(of['desc'], 0.36, C['cor_destaque'], (0, -0.1, zc + 0.55), fonte=FONTE_FINA, emissao=1.2), t0 + 0.2, 25.15)
    anima(*texto(of['preco'], 1.05, C['cor_texto'], (0, -0.1, zc - 0.35), emissao=1.2), t0 + 0.3, 25.15)
    anima(*texto(of['letra_pequena'], 0.28, (0.75, 0.80, 0.90), (0, -0.1, zc - 1.25), fonte=FONTE_FINA), t0 + 0.4, 25.15)

# ---------------------------------------------------------------- CENA 5 — CTA (25–30 s)
bpy.ops.mesh.primitive_plane_add(size=7.5, location=(0, 0.3, 0.4), rotation=(math.radians(90), 0, 0))
brilho = bpy.context.object
mb, mbv = material(C['cor_destaque'], 1.0, 1.0)
nt = mb.node_tree; ns = nt.nodes
grd = ns.new('ShaderNodeTexGradient'); grd.gradient_type = 'SPHERICAL'
tc2 = ns.new('ShaderNodeTexCoord'); mp2 = ns.new('ShaderNodeMapping')
mp2.inputs['Location'].default_value = (-1.0, -1.0, 0); mp2.inputs['Scale'].default_value = (2.0, 2.0, 1.0)
pulso = ns.new('ShaderNodeValue'); pulso.outputs[0].default_value = 0.5
mm = ns.new('ShaderNodeMath'); mm.operation = 'MULTIPLY'
mul_alfa = [n for n in ns if n.bl_idname == 'ShaderNodeMath'][0]
nt.links.new(tc2.outputs['Generated'], mp2.inputs[0]); nt.links.new(mp2.outputs[0], grd.inputs[0])
nt.links.new(grd.outputs['Fac'], mm.inputs[0]); nt.links.new(pulso.outputs[0], mm.inputs[1])
nt.links.new(mm.outputs[0], mul_alfa.inputs[1])
brilho.data.materials.append(mb)
anima(brilho, mbv, 25.1, 30.6, subida=0.0)
anima(*texto(C['site'], 1.05, C['cor_texto'], (0, -0.2, 0.7), emissao=1.3), 25.3, 30.6, subida=0.35)
anima(*texto(C['cta_sub'], 0.40, C['cor_destaque'], (0, -0.2, -0.45), fonte=FONTE_FINA, emissao=1.3), 25.8, 30.6)
anima(*texto(C['rodape'], 0.27, (0.70, 0.75, 0.85), (0, -0.2, -6.2), fonte=FONTE_FINA), 26.2, 30.6)

# ---------------------------------------------------------------- câmera
cd = bpy.data.cameras.new('cam'); cd.lens = 50
cam = bpy.data.objects.new('cam', cd); bpy.context.collection.objects.link(cam); sc.camera = cam

def camera_em(t):
    """Posição da câmera e ponto de mira por cena, com transição suave entre cenas."""
    def pose(t):
        if t < 3.0:   u = t / 3.0;          return Vector((0, -20 + 1.6 * sm(u), 0.3)), Vector((0, 0, 0.3))
        if t < 9.0:   u = (t - 3) / 6.0;    return Vector((-0.7 + 1.4 * u, -19.5, 0.2)), Vector((-0.35 + 0.7 * u, 0, 0.2))
        if t < 18.0:
            u = (t - 9) / 9.0; a = math.radians(-14 + 28 * u)
            return Vector((19.0 * math.sin(a), -19.0 * math.cos(a), 0.3)), Vector((0, 0, 0.3))
        if t < 25.0:  u = (t - 18) / 7.0;   return Vector((0, -19.6 + 1.2 * sm(u), 0.0)), Vector((0, 0, 0.0))
        u = (t - 25) / 5.0;                 return Vector((0, -20 + 2.4 * sm(u), 0.0)), Vector((0, 0, 0.0))
    for b in (3.0, 9.0, 18.0, 25.0):                     # suaviza 0,5 s em torno de cada troca de cena
        if abs(t - b) < 0.5:
            k = sm((t - (b - 0.5)) / 1.0)
            p0, a0 = pose(b - 0.5); p1, a1 = pose(b + 0.5)
            return p0.lerp(p1, k), a0.lerp(a1, k)
    return pose(t)

# ---------------------------------------------------------------- chaves por quadro
for f in range(sc.frame_start, sc.frame_end + 1):
    t = (f - 1) / FPS
    aplica(t)
    for o, vel, z0 in CODIGO:                           # código caindo devagar, em loop
        o.location.z = ((z0 - vel * t + 8) % 16) - 8
        o.keyframe_insert('location', frame=f)
    for o in PROB_OBJ:                                   # cartão girando devagar
        o.rotation_euler = (0, 0, math.radians(18 * math.sin(t * 0.9)))
        o.keyframe_insert('rotation_euler', frame=f)
    pulso.outputs[0].default_value = 0.30 + 0.14 * math.sin((t - 25) * 3.2)
    pulso.outputs[0].keyframe_insert('default_value', frame=f)
    for o, v, *_ in ELEM:
        v.outputs[0].keyframe_insert('default_value', frame=f)
        o.keyframe_insert('location', frame=f); o.keyframe_insert('hide_render', frame=f)
    p, alvo = camera_em(t)
    cam.location = p; cam.rotation_euler = (alvo - p).to_track_quat('-Z', 'Y').to_euler()
    cam.keyframe_insert('location', frame=f); cam.keyframe_insert('rotation_euler', frame=f)

for a in bpy.data.actions:                               # interpolação linear (já há chave em todo quadro)
    for fc in getattr(a, 'fcurves', []):
        for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'

os.makedirs(os.path.join(AQUI, 'frames'), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(AQUI, 'scripts', 'vsl_modelo.blend'))
