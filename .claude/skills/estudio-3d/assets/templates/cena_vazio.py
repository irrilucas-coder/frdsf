# cena.py - esqueleto. Tudo é construído aqui, em código (nada baixado da internet).
# Rodar: python <skill>/scripts/estudio.py stills cena.py --count 6   (depois preview, depois render)
try:
    import studio as st
except ImportError:  # dentro de uma sessão do Blender com interface/MCP: aponte para a pasta scripts da skill
    import glob, os, sys
    for d in [os.environ.get('ESTUDIO_SCRIPTS', '')] + glob.glob(os.path.expanduser('~/.*/skills/estudio-3d/scripts')) \
            + glob.glob(os.path.expanduser('~/.config/*/skills/estudio-3d/scripts')):
        if d and os.path.isdir(os.path.join(d, 'studio')):
            sys.path.insert(0, d)
            break
    import studio as st

S = st.sec                                # S(1.5) -> quadro de 1,5 s
st.new_scene(fps=30, seconds=6, resolution=(1920, 1080))

# ---- 1. cenário
st.cyclorama(color='#ece6dc')

# ---- 2. herói (personagem, produto, objeto)
heroi = st.box((1, 1, 1), radius=0.08, material=st.M.plastic('#ff6b4a', coat=1.0), name='heroi')

# ---- 3. câmera e luz
cam = st.camera(lens=50, location=(0, -6.5, 1.8), target=(0, 0, 0.55), fstop=4.0, focus=heroi)
st.light_preset('pixar', target=heroi)

# ---- 4. animação (roteiro.md, linha a linha)
st.drop(heroi, S(0.5), from_z=2.5)                       # gravidade real + quiques + squash no contato
POUSO = S(0.5) + round((2 * 2.5 / 9.81) ** 0.5 * st.fps())   # quadro em que toca o chão
# (spring_to serve para chegar num ponto no AR; para o chão use drop/hop, senão a mola atravessa o piso)
st.shot.push_in(cam, 1, S(6), 0.1)

# ---- 5. som (deixas no quadro exato da imagem)
st.bed('room')
st.cue(POUSO, 'thud')

# ---- 6. render (a prévia sobrescreve amostras e resolução)
st.cycles(samples=128)
