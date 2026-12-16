# cena.py - PRESA, teaser de 7 s no estilo comercial de esporte a motor (noite, pista molhada, velocidade).
# Tudo modelado aqui em codigo: pista, carro (silhueta + farois), lata 473 mL com o rotulo de assets/.
#
# Roteiro (24 fps, 7 s = 168 quadros; musica a 120 bpm -> 1 batida = 0,5 s = 12 quadros)
#  PLANO 1  0,0-2,5 s  q1-60    Camera no chao, 28 mm, olhando a reta molhada. Um carro vem do fundo e
#                               passa rasgando a direita (1,4 s), farois riscam o asfalto. Camera treme na passagem.
#  PLANO 2  2,5-4,5 s  q61-108  Close baixo 85 mm f/2: a lata cai do alto e crava no asfalto molhado
#                               em 3,0 s (batida 6), gotas espirram. IMPACTO.
#  PLANO 3  4,5-7,0 s  q109-168 Plano herói 50 mm: lata de pé, contorno rosa e verde-limão, aproximação lenta.
#                               Um segundo carro cruza ao fundo (borrão de luz). Nome PRESA + EDIÇÃO PISTA entram
#                               em 5,0 s (batida 10).
# Sem logo desenhado: sem arquivo de logo, a marca aparece como texto (regra da skill).
try:
    import studio as st
except ImportError:
    import glob, os, sys
    for d in [os.environ.get('ESTUDIO_SCRIPTS', '')] + glob.glob(os.path.expanduser('~/.*/skills/estudio-3d/scripts')) \
            + glob.glob(os.path.expanduser('~/.config/*/skills/estudio-3d/scripts')):
        if d and os.path.isdir(os.path.join(d, 'studio')):
            sys.path.insert(0, d)
            break
    import studio as st
import math
import os
import random

import bpy

AQUI = os.path.dirname(os.path.abspath(globals().get('__file__', 'cena.py')))
S = st.sec
st.new_scene(fps=24, seconds=7, resolution=(1280, 720), view='Khronos PBR Neutral', exposure=-0.3)
ROSA, LIMA, BRANCO = '#ff1a8c', '#b6ff00', '#f6f4ef'
FONTE = '/usr/share/fonts/opentype/inter/Inter-BlackItalic.otf'
rnd = random.Random(7)


# ============================================================================== materiais proprios
def asfalto_molhado():
    """Asfalto com agregado (relevo fino) e manchas de agua: onde esta molhado espelha, onde esta seco e fosco."""
    m = bpy.data.materials.new('asfalto')
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    b = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord')
    # manchas de agua (escala de metros)
    poca = N.new('ShaderNodeTexNoise')
    poca.inputs['Scale'].default_value = 0.22
    poca.inputs['Detail'].default_value = 6.0
    poca.inputs['Roughness'].default_value = 0.6
    L.new(tc.outputs['Object'], poca.inputs['Vector'])
    rampa = N.new('ShaderNodeValToRGB')
    rampa.color_ramp.elements[0].position = 0.42
    rampa.color_ramp.elements[1].position = 0.56
    geo = N.new('ShaderNodeNewGeometry')
    sep = N.new('ShaderNodeSeparateXYZ')
    L.new(geo.outputs['Position'], sep.inputs['Vector'])
    xy = N.new('ShaderNodeCombineXYZ')
    L.new(sep.outputs['X'], xy.inputs['X'])
    L.new(sep.outputs['Y'], xy.inputs['Y'])
    dist = N.new('ShaderNodeVectorMath')
    dist.operation = 'LENGTH'
    L.new(xy.outputs['Vector'], dist.inputs[0])
    perto = N.new('ShaderNodeMapRange')                  # 1 perto da lata -> 0 a partir de 1,6 m
    perto.inputs['From Min'].default_value = 0.6
    perto.inputs['From Max'].default_value = 1.6
    perto.inputs['To Min'].default_value = 0.0
    perto.inputs['To Max'].default_value = 1.0
    L.new(dist.outputs['Value'], perto.inputs['Value'])
    mistura = N.new('ShaderNodeMath')                    # poca = ruido limitado pela distancia (min = mais molhado)
    mistura.operation = 'MINIMUM'
    L.new(poca.outputs['Fac'], mistura.inputs[0])
    L.new(perto.outputs['Result'], mistura.inputs[1])
    L.new(mistura.outputs['Value'], rampa.inputs['Fac'])
    # rugosidade: molhado 0.03, seco 0.55
    rug = N.new('ShaderNodeMapRange')
    rug.inputs['To Min'].default_value = 0.03
    rug.inputs['To Max'].default_value = 0.55
    L.new(rampa.outputs['Color'], rug.inputs['Value'])
    L.new(rug.outputs['Result'], b.inputs['Roughness'])
    # cor: molhado mais escuro
    cor = N.new('ShaderNodeMix')
    cor.data_type = 'RGBA'
    cor.inputs['A'].default_value = (0.004, 0.004, 0.0045, 1)
    cor.inputs['B'].default_value = (0.045, 0.043, 0.042, 1)
    L.new(rampa.outputs['Color'], cor.inputs['Factor'])
    L.new(cor.outputs['Result'], b.inputs['Base Color'])
    # agregado: relevo fino, mais forte no seco
    grao = N.new('ShaderNodeTexNoise')
    grao.inputs['Scale'].default_value = 260.0
    grao.inputs['Detail'].default_value = 3.0
    L.new(tc.outputs['Object'], grao.inputs['Vector'])
    forca = N.new('ShaderNodeMapRange')
    forca.inputs['To Min'].default_value = 0.04
    forca.inputs['To Max'].default_value = 0.35
    L.new(rampa.outputs['Color'], forca.inputs['Value'])
    bump = N.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value = 0.002
    L.new(forca.outputs['Result'], bump.inputs['Strength'])
    L.new(grao.outputs['Fac'], bump.inputs['Height'])
    L.new(bump.outputs['Normal'], b.inputs['Normal'])
    return m


def lata_rotulo():
    """Rotulo envolvente (arte de assets/) com brilho de aluminio por baixo da tinta."""
    m = st.M.label(os.path.join(AQUI, 'assets', 'rotulo_presa.png'), 0.012, 0.150, seam=180, rough=0.25, coat=0.35)
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Metallic'].default_value = 0.3
    return m


# ============================================================================== pista
cen = 'Cenario'
pista = st.plane((18, 420), material=asfalto_molhado(), location=(0, 150, 0), name='pista', coll=cen)
grama = st.plane((300, 420), material=st.M.principled('grama_noite', '#030503', rough=0.9),
                 location=(0, 150, -0.02), name='entorno', coll=cen)
tinta = st.M.principled('faixa_branca', '#d8d8d2', rough=0.45)
for x in (-6.6, 6.6):                                                      # linhas de borda pintadas
    st.box((0.16, 420, 0.004), 0.0, material=tinta, location=(x, 150, 0), name='faixa', coll=cen)
zebra_rosa = st.M.principled('zebra_rosa', ROSA, rough=0.35)
zebra_branca = st.M.principled('zebra_branca', '#e9e7e2', rough=0.35)
for lado in (-1, 1):                                                       # zebras rosa/branco na borda
    for i in range(110):
        y = -30 + i * 1.2
        st.box((0.9, 1.18, 0.035), 0.01, material=zebra_rosa if i % 2 else zebra_branca,
               location=(lado * 7.25, y, 0), name='zebra', coll=cen)
metal_guard = st.M.metal('#9aa0a6', 0.35)
for lado in (-1, 1):                                                       # guard-rail continuo
    st.box((0.08, 420, 0.32), 0.01, material=metal_guard, location=(lado * 10.5, 150, 0.45), name='guardrail', coll=cen)
    for i in range(70):
        st.box((0.1, 0.1, 0.75), 0.005, material=metal_guard, location=(lado * 10.6, -30 + i * 6, 0), name='poste', coll=cen)

# torres de iluminacao: lampada visivel (vira bokeh) + spot que faz a poca de luz no asfalto
lamp = st.M.emission('#ffe7c4', 40)
for i, y in enumerate(range(18, 330, 34)):
    for lado in (-1, 1):
        x = lado * 13
        st.box((0.35, 0.35, 14), 0.0, material=st.M.principled('torre', '#1a1a1c', rough=0.6),
               location=(x, y, 0), name='torre', coll=cen)
        st.sphere(0.45, material=lamp, location=(x - lado * 0.6, y, 14.2), name='lampada', coll=cen)
        st.spot(f'refletor_{i}_{lado}', (x - lado * 0.6, y, 14.0), (x * 0.2, y + 4, 0), power=40000, angle=70,
                blend=0.6, radius=0.4, temperature=4300)
# luzes de cidade/arquibancada no horizonte (pontos pequenos, viram bokeh)
for i in range(60):
    st.sphere(rnd.uniform(0.15, 0.4), material=st.M.emission(rnd.choice(['#ffd9a8', '#fff3e0', '#ffb36b']),
              rnd.uniform(15, 40)), location=(rnd.uniform(-90, 90), rnd.uniform(260, 360), rnd.uniform(2, 14)),
              name='cidade', coll=cen)
st.world_gradient(top='#05070d', horizon='#1b1a22', bottom='#030303', strength=0.35, camera_color='#04050a')


# ============================================================================== carros (silhueta + farois)
def carro(nome, frente):
    """frente = direcao em que anda ('-y' ou '+x'). Corpo escuro chanfrado, farois brancos, lanternas vermelhas."""
    raiz = st.empty(nome, (0, 0, 0))
    corpo_m = st.M.car_paint('#3a0a22')
    farol = st.M.emission('#f4f7ff', 60)
    lanterna = st.M.emission('#ff1430', 40)
    if frente == '-y':
        partes = [st.box((1.95, 4.6, 0.75), 0.18, material=corpo_m, location=(0, 0, 0.12), name=nome + '_corpo'),
                  st.box((1.45, 2.2, 0.45), 0.2, material=corpo_m, location=(0, 0.35, 0.85), name=nome + '_cabine')]
        luzes = [((s * 0.72, -2.28, 0.55), farol) for s in (-1, 1)] + [((s * 0.8, 2.28, 0.7), lanterna) for s in (-1, 1)]
    else:
        partes = [st.box((4.6, 1.95, 0.75), 0.18, material=corpo_m, location=(0, 0, 0.12), name=nome + '_corpo'),
                  st.box((2.2, 1.45, 0.45), 0.2, material=corpo_m, location=(-0.35, 0, 0.85), name=nome + '_cabine')]
        luzes = [((2.28, s * 0.72, 0.55), farol) for s in (-1, 1)] + [((-2.28, s * 0.8, 0.7), lanterna) for s in (-1, 1)]
    for loc, mat in luzes:
        partes.append(st.sphere(0.09, material=mat, location=loc, name=nome + '_luz'))
    frente_v = (0, -1, 0) if frente == '-y' else (1, 0, 0)
    for loc, mat in luzes[:2]:                              # feixe dos farois: ilumina o asfalto a frente
        alvo = (loc[0] + frente_v[0] * 25, loc[1] + frente_v[1] * 25, 0)
        feixe = st.spot(nome + '_feixe', loc, alvo, power=6000, angle=38, blend=0.5, radius=0.06, temperature=6200)
        partes += [feixe, feixe.constraints[0].target]     # o alvo do feixe anda junto com o carro
    for p in partes:
        p.parent = raiz
    return raiz


c1 = carro('carro1', '-y')            # plano 1: vem do fundo e passa a direita da camera (70 m/s ~ 250 km/h)
st.bake(c1, 'location', lambda u: (1.8, 70 - 110 * u, 0), 10, 48)
st.key(c1, 'location', 1, (1.8, 70, 0))
c2 = carro('carro2', '+x')            # plano 3: cruza ao fundo, atras da lata
st.bake(c2, 'location', lambda u: (-60 + 120 * u, 12, 0), 112, 150)


# ============================================================================== lata 473 mL (66 x 168 mm)
lata = st.empty('lata', (0, 0, 0))
corpo = st.lathe([(0.0, 0.004), (0.024, 0.0), (0.030, 0.002), (0.0332, 0.010), (0.0332, 0.152), (0.0305, 0.160),
                  (0.0278, 0.1655), (0.0281, 0.1675), (0.0272, 0.168), (0.0262, 0.1662), (0.0258, 0.164), (0.0, 0.164)],
                 material=st.M.metal('#d9dcdf', 0.18), name='lata_corpo')
rotulo = st.lathe([(0.0334, 0.012), (0.0334, 0.150)], material=lata_rotulo(), name='lata_rotulo', close=False)
anel = st.box((0.018, 0.026, 0.0012), 0.003, material=st.M.metal('#cfd3d6', 0.25), location=(0, -0.006, 0.1642),
              name='lata_anel')
for p in (corpo, rotulo, anel):
    p.parent = lata
lata.rotation_euler = (0, 0, math.radians(-38))       # rotulo levemente virado: o nome vertical encara a camera
lata_partes = [lata, corpo, rotulo, anel]


# ============================================================================== luzes da lata (planos 2 e 3)
luzes_lata = [st.area('contorno_rosa', (-0.5, 0.45, 0.22), (0, 0, 0.1), 45, 0.4, 0.06, color=ROSA, spread=30),
              st.area('contorno_lima', (0.5, 0.42, 0.2), (0, 0, 0.1), 35, 0.4, 0.06, color=LIMA, spread=30),
              st.area('principal', (-0.45, -0.7, 0.5), (0.05, 0, 0.09), 16, 0.6, temperature=5600, spread=45)]
for luz in luzes_lata:                                   # so acendem nos planos da lata
    luz.hide_render = True
    luz.keyframe_insert('hide_render', frame=1)
    luz.hide_render = False
    luz.keyframe_insert('hide_render', frame=61)


# ============================================================================== cameras e cortes
cam1 = st.camera('chao', lens=28, location=(0, -2.5, 0.22), target=(0.7, 30, 0.75), fstop=4, focus=12.0)
cam2 = st.camera('close', lens=85, location=(0.22, -0.78, 0.045), target=(0, 0, 0.085), fstop=2.0, focus=None,
                 active=False)
cam3 = st.camera('heroi', lens=50, location=(0.0, -0.62, 0.1), target=(0.075, 0, 0.088), fstop=2.8, focus=None,
                 active=False)
st.shot.dof(cam2, corpo, 2.0)                            # foco acompanha a lata enquanto a camera anda
st.shot.dof(cam3, corpo, 2.8)
st.cut(1, cam1)
st.cut(S(2.5), cam2)
st.cut(S(4.5), cam3)

# plano 1: camera no chao, tremor quando o carro passa (vento/vibracao), quase parada antes
st.shot.handheld(cam1, strength=0.35)
st.bake(cam1, 'location', lambda q: (0, -2.5, 0.22 + 0.006 * math.sin(q * 2.7) * math.exp(-((q - 35) / 6.0) ** 2)),
        1, 60, by_frame=True)

# plano 2: queda da lata, impacto em 3,0 s (quadro 73), gotas
for p in lata_partes:
    p.hide_render = True
    p.keyframe_insert('hide_render', frame=1)
    p.hide_render = False
    p.keyframe_insert('hide_render', frame=S(2.5))
st.key(lata, 'location', 1, (0, 0, 1.2))
st.drop(lata, S(3.0) - 12, 1.2, 0.0, bounces=1, restitution=0.12, squash_amount=0.03)
st.shot.push_in(cam2, S(2.5), S(4.5), 0.12, ease='out')

IMPACTO = S(3.0)
gota_m = st.M.glass('#ffffff', 0.0, 1.33)
g = 9.81
for i in range(26):
    ang = rnd.uniform(0, 2 * math.pi)
    vr, vz = rnd.uniform(0.5, 1.7), rnd.uniform(0.7, 2.1)
    r0 = 0.034
    gota = st.sphere(rnd.uniform(0.001, 0.0028), material=gota_m, location=(0, 0, -1), name='gota')
    gota.scale = (1, 1, rnd.uniform(1.0, 1.6))

    def pos(q, ang=ang, vr=vr, vz=vz):
        t = max(0.0, (q - IMPACTO) / 24.0)
        t_chao = 2 * vz / g
        t = min(t, t_chao)
        d = r0 + vr * t
        return (math.cos(ang) * d, math.sin(ang) * d, max(0.0, vz * t - 0.5 * g * t * t) + 0.002)
    st.bake(gota, 'location', pos, IMPACTO, IMPACTO + 14, by_frame=True)
    gota.hide_render = True
    gota.keyframe_insert('hide_render', frame=IMPACTO - 1)
    gota.hide_render = False
    gota.keyframe_insert('hide_render', frame=IMPACTO)
    gota.hide_render = True
    gota.keyframe_insert('hide_render', frame=S(4.5))

# plano 3: heroi, aproximacao lenta + leve arco
st.shot.push_in(cam3, S(4.5), S(7.0), 0.16, ease='out')
st.shot.handheld(cam3, strength=0.15, f0=S(4.5), f1=S(7.0))

titulo_m = st.M.principled('titulo', BRANCO, rough=0.25)
_b = next(n for n in titulo_m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
_b.inputs['Emission Color'].default_value = (1, 1, 1, 1)
_b.inputs['Emission Strength'].default_value = 0.9
nome = st.text('PRESA', size=0.058, depth=0.006, bevel_depth=0.0008, font=FONTE,
               material=titulo_m, location=(0.16, 0.03, 0.095), name='titulo')
sub = st.text('EDIÇÃO PISTA', size=0.017, depth=0.002, bevel_depth=0.0003, font=FONTE,
              material=st.M.emission(LIMA, 6), location=(0.16, 0.03, 0.075), name='subtitulo')
for t in (nome, sub):
    t.hide_render = True
    t.keyframe_insert('hide_render', frame=1)
st.move(nome, (0.16, 0.03, 0.08), (0.16, 0.03, 0.095), S(5.0), S(5.6), 'expo_out')
st.pop_in(nome, S(5.0), 10)
st.pop_in(sub, S(5.5), 8)
for t, q in ((nome, S(5.0)), (sub, S(5.5))):
    t.hide_render = False
    t.keyframe_insert('hide_render', frame=q)


# ============================================================================== som
st.audio(os.path.join(AQUI, 'audio', 'motor.wav'), 1, role='sfx', label='motor')
st.music('pulse', f0=1, f1=S(7.0), bpm=120, gain=0.55,
         chords=[['E2', 'B2', 'E3', 'G3'], ['C2', 'G2', 'C3', 'E3'], ['D2', 'A2', 'D3', 'F#3'], ['B1', 'F#2', 'B2', 'D3']])
st.cue(S(2.3), 'whoosh', dur=0.35, gain=0.7)            # entra no corte do plano 2
st.cue(IMPACTO, 'impact', gain=1.0)                      # a lata crava
st.cue(IMPACTO, 'thud', f=55, gain=0.9)
st.cue(IMPACTO + 1, 'slap', gain=0.35)                   # agua
st.cue(S(4.0), 'riser', dur=0.5, gain=0.5)
st.cue(S(4.5), 'impact', gain=0.6)                       # corte para o heroi
st.cue(S(5.0), 'stamp', gain=0.7)                        # nome entra
st.cue(S(5.5), 'swish', gain=0.4)

# ============================================================================== render
st.cycles(samples=64, noise=0.02, bounces='rapido', shutter=0.5)
