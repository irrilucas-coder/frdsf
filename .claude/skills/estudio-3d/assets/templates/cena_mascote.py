# cena.py - MASCOTE (estilo Pixar): personagem procedural com olhos vivos, presente que abre, mola e squash.
# Roteiro (8 s, 30 fps):
#  0.0-1.6  geral: mascote respira, olhos procuram; câmera desce (crane)
#  1.6-3.0  olhos acham o presente (4 quadros antes do corpo), corpo vira com overshoot, pisca na virada
#  3.0-4.6  antecipação, pulo até o presente, squash ao pousar
#  4.6-6.2  tampa salta girando, luz e faíscas escapam; mascote vira para a câmera e acena
#  6.2-8.0  push-in final, texto entra com mola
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
st.new_scene(fps=30, seconds=8, resolution=(1920, 1080), look='AgX - Punchy')
P = dict(fundo='#efe4d6', heroi='#ff8a5b', barriga='#ffd8b5', presente='#3a86ff', fita='#ffbe0b', texto='#2b2d42')

# ---- cenário
st.cyclorama(color=P['fundo'])

# ---- personagem. style: 'vinyl' (brinquedo), 'plush' (feltro), 'clay' (massinha), 'fur' (pelo real, render ~4x mais lento)
ch = st.mascot('bob', color=P['heroi'], height=1.0, style='vinyl', belly=P['barriga'], location=(-1.3, 0, 0))

# ---- presente: caixa + fita; a tampa (com laço) fica num pivô no topo para poder saltar
caixa_m = st.M.plastic(P['presente'], 0.35)
fita_m = st.M.plastic(P['fita'], 0.3, coat=1.0)
caixa = st.box((0.6, 0.6, 0.5), 0.03, material=caixa_m, location=(1.2, 0.2, 0), name='caixa')
st.box((0.12, 0.62, 0.51), 0.01, material=fita_m, location=(1.2, 0.2, 0), name='fita')
tampa_pivo = st.empty('tampa_pivo', (1.2, 0.2, 0.5))
tampa = st.box((0.68, 0.68, 0.12), 0.03, material=caixa_m, name='tampa')
tampa.parent = tampa_pivo                                      # parent direto: location vira local ao pivô
st.box((0.13, 0.7, 0.13), 0.01, material=fita_m, location=(0, 0, 0), name='tampa_fita').parent = tampa_pivo
laco = st.torus(0.09, 0.035, fita_m, location=(0, 0, 0.2), rotation=(90, 0, 0), name='laco')
laco.parent = tampa_pivo
brilho = st.sphere(0.09, st.M.emission('#fff1a8', 25), location=(1.2, 0.2, 0.45), name='brilho')
estrelas = [st.sphere(0.03, st.M.emission('#fff6cf', 40), location=(1.2, 0.2, 0.45), name=f'estrela{i}')
            for i in range(8)]

# ---- câmera e luz
cam = st.camera(lens=45, location=(0.2, -7.0, 2.9), target=(0.1, 0, 0.7), fstop=5.6, focus=ch.body)
st.light_preset('pixar', target=ch.shell)

# ---- animação (cada linha = uma linha do roteiro)
st.idle(ch)                                                   # respiração + balanço + piscadas naturais
st.shot.crane(cam, 1, S(2.0), up=-1.0)                        # câmera desce no início
st.look_at(ch, (-3, -2, 0.7), S(0.6))                         # olhos procuram...
st.look_at(ch, (-0.5, -4, 0.7), S(1.1))
st.eyes_then_body(ch, (1.2, 0.2, 0.4), S(1.6), delay=4)       # ...acham o presente; corpo segue 4 quadros depois
st.hop(ch.root, S(3.0), S(4.3), to=(0.3, -0.25, 0), height=0.45, anticipation=7)
st.blink(ch, S(4.35))
# a tampa salta (antecipação curta, arco, gira no ar, pousa com squash) e a luz escapa da caixa
st.hop(tampa_pivo, S(4.6), S(5.3), to=(2.05, 0.75, 0), height=0.9, anticipation=4, squash_amount=0.3)
st.tween(tampa_pivo, 'rotation_euler', 0.0, st.rot(-360)[0], S(4.6) + 4, S(5.3), 'out', index=1)
st.pop_in(brilho, S(4.7), 10)
st.move(brilho, (1.2, 0.2, 0.45), (1.2, 0.2, 0.8), S(4.7), S(5.6), 'out')
st.noise(brilho, 'location', 2, 0.03, 25, seed=3)
for i, e in enumerate(estrelas):                              # faíscas em cascata (stagger de 2 quadros)
    f = S(4.75) + i * 2
    ang = i * 2.39996                                         # ângulo áureo: espalha sem padrão visível
    fim = (1.2 + 0.55 * math.cos(ang), 0.2 + 0.35 * math.sin(ang), 1.3 + 0.12 * (i % 3))
    st.pop_in(e, f, 6)
    st.move(e, (1.2, 0.2, 0.45), fim, f, f + 30, 'out')
    st.pop_out(e, f + 26, 8)
st.eyes_then_body(ch, (0.2, -7.0, 1.6), S(5.4), delay=4)      # vira para a câmera
st.wave(ch, side=-1, frame=S(5.9), cycles=2)
st.shot.push_in(cam, S(6.0), S(8.0), 0.15)

# ---- texto final
titulo = st.text('SURPRESA!', size=0.5, depth=0.1, material=st.M.plastic(P['texto'], 0.3, coat=1.0),
                 location=(0.5, 1.0, 1.5), name='titulo')
st.pop_in(titulo, S(6.3), 12)

# ---- som
st.bed('room', gain=0.8)
st.music('pad', bpm=92, gain=0.7, chords=[['F3', 'A3', 'C4', 'E4'], ['D3', 'F3', 'A3', 'C4'], ['Bb2', 'D3', 'F3', 'A3'], ['C3', 'E3', 'G3', 'Bb3']])
st.cue(S(1.6), 'blip', f='A5', gain=0.5)                       # olhos acham
st.cue(S(3.0), 'jump', gain=0.6)
st.cue(S(4.3), 'thud')
st.cue(S(4.6), 'pop', f=520)
st.cue(S(4.75), 'sparkle', n=10)
st.cue(S(5.3), 'tock', gain=0.7)                              # tampa pousa
st.cue(S(6.3), 'success')

# ---- render final (prévia usa menos amostras)
st.cycles(samples=128, noise=0.01)
