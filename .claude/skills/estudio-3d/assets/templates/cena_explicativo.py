# cena.py - EXPLICATIVO em 3 passos (estilo massinha): pedestais caem com peso, ícones feitos de formas simples
# brotam com mola, a câmera "anda" de um passo ao outro e abre no final com o título.
# Roteiro (10,5 s, 30 fps) - cada passo fica ~1 s PARADO depois de pronto, para ser lido:
#  0.2-2.4  passo 1 cai (thud), quica, ícone brota (pop), raios acendem (sparkle)
#  2.4-3.4  câmera anda para o passo 2; trilha de pontos aparece em cascata (ticks); passo 2 já vem caindo
#  2.9-5.0  passo 2 pousa, formas brotam uma a uma
#  5.0-6.0  câmera anda para o passo 3
#  5.5-7.4  passo 3 pousa, tela + play brotam
#  7.4-8.6  câmera recua e mostra os três; 8.6 título entra (success); segura até o fim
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

S = st.sec
STOP_MOTION = False          # True = "em dois" (cada pose dura 2 quadros): cara de stop-motion de massinha
st.new_scene(fps=30, seconds=10.5, resolution=(1920, 1080), look='AgX - Punchy')
P = dict(fundo='#f6efe4', c1='#ffd166', c2='#ef476f', c3='#118ab2', verde='#06d6a0', texto='#2b2d42', cinza='#8d99ae')
PASSOS = [('1. IDEIA', P['c1']), ('2. MODELO 3D', P['c2']), ('3. VÍDEO', P['c3'])]
X = [-2.4, 0.0, 2.4]
T = [S(0.2), S(2.9), S(5.5)]                                   # quando cada passo cai
QUEDA = 2.4                                                    # altura de onde caem (m)
POUSO = round(math.sqrt(2 * QUEDA / 9.81) * st.fps())         # quadros até tocar o chão (gravidade real)
ASSENTA = POUSO + 12                                           # + o quique: o ícone só brota com o pedestal parado

st.cyclorama(color=P['fundo'])
mat = {k: st.M.clay(v) for k, v in P.items()}

# ---- pedestais com rótulo na frente (o rótulo é filho: cai junto)
pedestais = []
for (rotulo, cor), x, t in zip(PASSOS, X, T):
    ped = st.box((1.4, 1.4, 0.36), 0.09, material=st.M.clay(cor), location=(x, 0, QUEDA), name='pedestal_' + rotulo[0])
    txt = st.text(rotulo, size=0.17, depth=0.03, bevel_depth=0.006, font='rounded', material=mat['texto'],
                  location=(0, -0.71, 0.18), name='rotulo_' + rotulo[0])
    txt.parent = ped
    st.drop(ped, t, QUEDA, 0.0, bounces=1, restitution=0.25, squash_amount=0.22)   # pesado: quica pouco
    pedestais.append(ped)

def grupo(nome, x):
    """Pivô no topo do pedestal: tudo do ícone é filho dele, e o pop_in dele faz o ícone inteiro brotar."""
    return st.empty('icone_' + nome, (x, 0, 0.36))

def filho(ob, pai):
    ob.parent = pai
    return ob

# ---- ícone 1: lâmpada (bulbo + rosca + raios)
g1 = grupo('ideia', X[0])
filho(st.sphere(0.3, st.M.plastic(P['c1'], 0.25, coat=1.0), location=(0, 0, 0.62), name='bulbo'), g1)
filho(st.cylinder(0.14, 0.2, 0.02, st.M.metal('#b8bcc2', 0.3), location=(0, 0, 0.18), name='rosca'), g1)
raios = []
for i in range(5):
    a = math.radians(-60 + i * 30)
    r = st.capsule(0.035, 0.2, mat['c1'], location=(0.48 * math.sin(a), 0, 0.62 + 0.48 * math.cos(a)),
                   rotation=(0, math.degrees(a), 0), name=f'raio{i}', on_floor=False)
    raios.append(filho(r, g1))

# ---- ícone 2: formas (cubo, esfera, cone)
g2 = grupo('modelo', X[1])
formas = [filho(st.box((0.36, 0.36, 0.36), 0.04, material=mat['c2'], location=(-0.3, 0, 0), name='cubo'), g2),
          filho(st.sphere(0.2, mat['verde'], location=(0.28, 0.1, 0.2), name='bola'), g2),
          filho(st.cone(0.2, 0.42, 0.0, mat['c3'], location=(0.02, 0.25, 0), name='cone'), g2)]

# ---- ícone 3: tela com play
g3 = grupo('video', X[2])
filho(st.box((0.9, 0.08, 0.6), 0.05, material=mat['texto'], location=(0, 0, 0.12), name='tela'), g3)
filho(st.box((0.08, 0.08, 0.14), 0.02, material=mat['cinza'], location=(0, 0, 0), name='pe'), g3)
play = filho(st.cone(0.17, 0.05, 0.17, st.M.emission('#ffffff', 4), location=(0.03, -0.06, 0.42),
                     rotation=(90, 0, 0), name='play', segments=3, bevel_radius=0.008), g3)

# ---- trilha de pontos entre os passos
pontos = []
for a, b in ((X[0], X[1]), (X[1], X[2])):
    pontos.append([st.sphere(0.05, mat['cinza'], location=(a + 0.95 + i * 0.25, -0.2, 0.0), on_floor=True,
                             name=f'ponto_{a}_{i}') for i in range(3)])

# ---- câmera
CAM_Y, CAM_Z, ALVO_Z = -5.0, 1.7, 0.6
cam = st.camera(lens=50, location=(X[0], CAM_Y, CAM_Z), target=(X[0], 0, ALVO_Z), fstop=4.0, focus=pedestais[0])
st.light_preset('pixar', target=(0, 0, 0.5), distance=6.5, softness=2.5)

# ---- animação
for i, (g, t) in enumerate(zip((g1, g2, g3), T)):
    st.pop_in(g, t + ASSENTA, 12)
st.stagger(raios, lambda o, f: st.pop_in(o, f, 8), T[0] + ASSENTA + 10, 2)
st.stagger(formas, lambda o, f: st.pop_in(o, f, 8), T[1] + ASSENTA + 4, 4)
st.pop_in(play, T[2] + ASSENTA + 12, 10)
for (a, b), trilha, f in zip(((0, 1), (1, 2)), pontos, (S(2.4), S(5.0))):
    st.shot.dolly(cam, (X[b], CAM_Y, CAM_Z), f, f + 30, 'inout')
    st.shot.look(cam, (X[b], 0, ALVO_Z), f, f + 30, 'inout')
    st.stagger(trilha, lambda o, fr: st.pop_in(o, fr, 6), f + 4, 5)
    st.cue(f + 4, 'tick'); st.cue(f + 9, 'tick'); st.cue(f + 14, 'tick')
st.shot.dolly(cam, (0, -9.6, 3.0), S(7.4), S(8.6), 'inout')
st.shot.look(cam, (0, 0, 0.85), S(7.4), S(8.6), 'inout')
st.noise(g1, 'rotation_euler', 2, math.radians(4), 40, seed=2)      # nada parado: ícones balançam de leve
st.noise(g2, 'rotation_euler', 2, math.radians(4), 40, seed=5)
st.noise(g3, 'rotation_euler', 2, math.radians(3), 40, seed=8)

titulo = st.text('3 PASSOS', size=0.62, depth=0.14, bevel_depth=0.02, font='rounded', material=mat['texto'],
                 location=(0, 1.4, 2.1), name='titulo')
st.pop_in(titulo, S(8.6), 12)

if STOP_MOTION:
    st.on_twos(step=2)                                        # tudo menos a câmera

# ---- som
st.bed('room', gain=0.7)
st.music('chip' if STOP_MOTION else 'pad', bpm=96, gain=0.55)
for t in T:
    st.cue(t + POUSO, 'thud')
st.cue(T[0] + ASSENTA, 'pop', f=700)
st.cue(T[0] + ASSENTA + 10, 'sparkle', n=5)
for i in range(3):
    st.cue(T[1] + ASSENTA + 4 + i * 4, 'pop', f=500 + i * 120)
st.cue(T[2] + ASSENTA, 'pop', f=600)
st.cue(T[2] + ASSENTA + 12, 'blip', f='C6')
st.cue(S(7.4), 'whoosh', dur=1.0)
st.cue(S(8.6), 'success')

st.cycles(samples=96)
