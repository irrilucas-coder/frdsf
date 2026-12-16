# cena.py - PRODUTO (comercial premium): frasco de vidro com líquido, tampa metálica, varredura de luz, dois planos
# com corte, título e logo. Tudo modelado aqui (perfil torneado), nada baixado.
# Roteiro (8 s, 30 fps):
#  0.0-0.6  escuro; só a borda do frasco aparece (rim lights)
#  0.6-3.6  PLANO 1 close baixo 85 mm f/2.8: câmera orbita devagar, faixa de luz varre o vidro (whoosh)
#  3.6      CORTE seco no tempo da música
#  3.6-8.0  PLANO 2 aberto 50 mm: frasco gira devagar no pedestal, título sobe com mola, logo/nome entra (ding)
#
# LOGO: nunca desenhe o logo de uma marca. Peça o arquivo SVG ao usuário e salve em referencias/logo.svg;
# sem o arquivo, a cena usa o nome do produto em texto 3D.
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
import os

S = st.sec
st.new_scene(fps=30, seconds=8, resolution=(1920, 1080), look='AgX - Medium High Contrast')
P = dict(fundo='#16181d', liquido='#f2a65a', tampa='gold', rotulo='#f4efe6', texto='#f4efe6', acento='#f2a65a')
NOME = 'AURORA'                       # nome do produto (texto do briefing)
SUB = 'eau de parfum'

# ---- cenário escuro: o fundo some, só as luzes desenham o produto
st.cyclorama(color=P['fundo'], width=12, depth=10, height=6, radius=2)
pedestal = st.cylinder(0.2, 0.08, 0.01, st.M.principled('pedestal', '#2a2c31', rough=0.35, rough_var=0.1), name='pedestal')

# ---- frasco: perfil (raio, altura) em metros, girado em torno de Z
H = 0.08                                                     # topo do pedestal
perfil = [(0, 0), (0.07, 0), (0.078, 0.006), (0.08, 0.02), (0.08, 0.16), (0.074, 0.185), (0.045, 0.205),
          (0.022, 0.212), (0.022, 0.235), (0, 0.235)]
produto = st.empty('produto', (0, 0, H))                     # pivô: girar/animar o produto inteiro por aqui
vidro = st.lathe(perfil, material=st.M.glass('#ffffff', 0.0, 1.5), name='vidro')
st.solidify(vidro, 0.005, -1)                                 # parede de vidro (oco por dentro)
liquido = st.lathe([(0, 0.0055), (0.0755, 0.0055), (0.0755, 0.15), (0, 0.15)],  # 0,5 mm maior que a cavidade:
                   material=st.M.liquid(P['liquido']), name='liquido')          # sem bolha de ar na borda
tampa = st.cylinder(0.034, 0.075, 0.004, st.M.gold(0.15), location=(0, 0, 0.212), name='tampa')
rotulo = st.lathe([(0.0806, 0.065), (0.0806, 0.125)], material=st.M.matte(P['rotulo'], 0.6), name='rotulo', close=False)
for o in (vidro, liquido, tampa, rotulo):
    o.parent = produto

# ---- luzes: duas réguas atrás (desenham as bordas do vidro), uma de cima, e uma régua que VARRE o frasco
st.world_color('#0c0d10', 0.25)
st.area('regua_E', (-0.55, 0.45, 0.35), (0, 0, 0.2), 60, 0.12, 0.9, temperature=6500)
st.area('regua_D', (0.55, 0.45, 0.35), (0, 0, 0.2), 60, 0.12, 0.9, temperature=6500)
st.area('topo', (0, 0, 1.1), (0, 0, 0.2), 25, 0.5, temperature=5600, spread=35)   # spread: poça de luz no pedestal
eixo = st.empty('varredura_eixo', (0, 0, 0))
varredura = st.area('varredura', (0, -0.7, 0.25), (0, 0, 0.18), 45, 0.08, 1.0, temperature=5200)
varredura.parent = eixo                                       # gira o eixo: a régua orbita sempre mirando o frasco

# ---- câmeras: plano 1 (close baixo) e plano 2 (aberto), corte em 3,6 s
cam1 = st.camera('close', lens=85, location=(0.3, -1.15, 0.17), target=(0, 0, H + 0.15), fstop=2.8, focus=tampa)
cam2 = st.camera('aberto', lens=50, location=(0, -1.6, 0.42), target=(0, 0, H + 0.2), fstop=5.6, focus=rotulo,
                 active=False)
st.cut(1, cam1)
st.cut(S(3.6), cam2)

# ---- animação
st.shot.orbit(cam1, 1, S(3.6), degrees=28, ease='out')                    # órbita lenta no close
st.bake(eixo, 'rotation_euler', lambda u: st.rot(-75 + 150 * st.E['inout'](u))[0], S(0.6), S(3.0), index=2)
st.turntable(produto, S(3.6), S(8.0), degrees=35, ease='out')            # produto gira no plano aberto
st.shot.push_in(cam2, S(3.6), S(8.0), 0.12)
st.tween(eixo, 'rotation_euler', st.rot(75)[0], st.rot(30)[0], S(3.6), S(5.0), 'out', index=2)

# título e logo: o logo SÓ a partir do arquivo do usuário
titulo_m = st.M.metal('#e9e4da', 0.25)
titulo = st.text(NOME, size=0.09, depth=0.012, bevel_depth=0.002, font='serif', material=titulo_m,
                 location=(0, 0.25, 0.47), name='titulo', spacing=1.25)
sub = st.text(SUB, size=0.03, depth=0.003, bevel_depth=0.0005, font='regular',
              material=st.M.emission(P['acento'], 3), location=(0, 0.25, 0.42), name='subtitulo', spacing=1.2)
logo_svg = os.path.join(os.path.dirname(os.path.abspath(globals().get('__file__', 'cena.py'))), 'referencias', 'logo.svg')
if os.path.exists(logo_svg):
    logo = st.svg_logo(logo_svg, width=0.12, depth=0.006, material=st.M.gold(0.2), location=(0, 0.25, 0.545), name='logo')
    st.pop_in(logo, S(6.4), 12)
st.move(titulo, (0, 0.25, 0.43), (0, 0.25, 0.47), S(5.2), S(6.2), 'out')
st.pop_in(titulo, S(5.2), 14)
st.pop_in(sub, S(5.8), 10)

# ---- som (o corte cai no tempo da música: 3,6 s = 6 batidas a 100 bpm)
st.music('pulse', bpm=100, gain=0.6, chords=[['A2', 'E3', 'A3', 'C4'], ['F2', 'C3', 'F3', 'A3'], ['C3', 'G3', 'C4', 'E4'], ['G2', 'D3', 'G3', 'B3']])
st.cue(S(0.6), 'whoosh', dur=2.2, gain=0.7)
st.cue(S(3.0), 'riser', dur=0.6, gain=0.5)
st.cue(S(3.6), 'impact', gain=0.6)
st.cue(S(5.2), 'swish')
st.cue(S(6.2), 'ding', f='E6')

# ---- render: vidro pede mais saltos de transmissão e amostras
st.cycles(samples=192, noise=0.008, bounces='vidro')
