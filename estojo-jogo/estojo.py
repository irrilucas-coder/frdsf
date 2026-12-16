"""Estojo de jogo (formato caixa de Blu-ray/console) para impressão 3D — v1.

Gera em stl/:
  estojo_base.stl   metade de trás: encaixe do disco, compartimento do chaveiro, trava
  estojo_tampa.stl  metade da frente: presilhas da revista/manual, encaixe da trava
  estojo_inteiro.stl as duas metades abertas e unidas pela dobradiça (vista/impressão juntas)
  chaveiro.stl      miniatura do estojo com furo para argola
Unidades: milímetros. Sem logos nem marcas: a capa é impressa em papel/adesivo pelo cliente.

Dobradiça: pino de filamento 1,75 mm passando pelos nós (furo 1,95 mm).
"""
import math, os
import numpy as np
import trimesh
from manifold3d import Manifold, CrossSection, JoinType

# ---------------- medidas ----------------
L, A = 135.0, 171.0      # largura x altura de cada metade (caixa padrão de Blu-ray)
H = 7.0                  # profundidade de cada metade (fechado = 14 mm)
P = 1.6                  # parede e fundo
R = 3.0                  # raio dos cantos
G = 0.45                 # folga de cada metade até o eixo da dobradiça
RK = 3.0                 # raio dos nós da dobradiça
FK = 0.4                 # folga entre nós (axial e radial)
PINO = 1.95              # furo do pino (filamento 1,75)
CX, CY = G + L / 2, A / 2 + 3.0   # disco 3 mm acima do centro: sobra espaço para o chaveiro embaixo
SEG = 96

def caixa(x0, y0, z0, x1, y1, z1):
    return Manifold.cube((x1 - x0, y1 - y0, z1 - z0)).translate((x0, y0, z0))

def ret_arred(w, h, r):
    return CrossSection.square((w - 2 * r, h - 2 * r)).translate((r, r)).offset(r, JoinType.Round, 2, SEG // 4)

def cilindro(r, h, x, y, z):
    return Manifold.cylinder(h, r, r, SEG).translate((x, y, z))

def bandeja(x0):
    """Caixa aberta para cima, com cantos arredondados, começando em x0."""
    fora = ret_arred(L, A, R).extrude(H)
    dentro = ret_arred(L - 2 * P, A - 2 * P, R - P + 0.2).extrude(H).translate((P, P, P))
    return (fora - dentro).translate((x0, 0, 0))

def eixo_y(r, y0, y1):
    """Cilindro ao longo de Y no eixo da dobradiça (x=0, z=H)."""
    return Manifold.cylinder(y1 - y0, r, r, SEG).rotate((-90, 0, 0)).translate((0, y0, H))

# ---------------- dobradiça ----------------
N = 7
m0, m1 = 14.0, A - 14.0
passo = (m1 - m0) / N
nos = [(m0 + i * passo + (FK / 2 if i else 0), m0 + (i + 1) * passo - (FK / 2 if i < N - 1 else 0)) for i in range(N)]
nos_base = [n for i, n in enumerate(nos) if i % 2 == 0]
nos_tampa = [n for i, n in enumerate(nos) if i % 2 == 1]

def nos_de(lista, lado):
    m = Manifold()
    for y0, y1 in lista:
        m += eixo_y(RK, y0, y1)
        # ponte do nó até a parede da própria metade
        if lado > 0:
            m += caixa(0, y0 + 0.01, H - RK, G + P + 0.3, y1 - 0.01, H - 0.02)
        else:
            m += caixa(-(G + P + 0.3), y0 + 0.01, H - RK, 0, y1 - 0.01, H - 0.02)
    return m

def folga_de(lista):
    m = Manifold()
    for y0, y1 in lista:
        m += eixo_y(RK + FK, y0 - FK * 0.5, y1 + FK * 0.5)
    return m

# ---------------- trava (lingueta na base, rebaixo na tampa) ----------------
TRAVA_Y = [38.0, A - 38.0]
TW = 18.0
XW = G + L - P               # face interna da parede de abertura (fechado)
LX1 = XW - 0.25              # face externa da lingueta
LX0 = LX1 - 1.3
SOBE = 2.6                   # quanto a lingueta passa da borda
ZB = H + 1.5                 # altura do ressalto (fechado)

def trava_base():
    m = Manifold()
    for y in TRAVA_Y:
        m += caixa(LX0, y - TW / 2, P, LX1, y + TW / 2, H + SOBE)
        m += caixa(LX1, y - TW / 2, P, XW + 0.01, y + TW / 2, H)          # liga à parede abaixo da borda
        ress = Manifold.cylinder(TW - 4, 0.55, 0.55, 24).rotate((-90, 0, 0)).translate((LX1, y - TW / 2 + 2, ZB))
        m += ress
    return m

def rebaixo_tampa():
    """Covinha na face interna da parede da tampa, já em coordenadas da tampa aberta."""
    m = Manifold()
    for y in TRAVA_Y:
        c = Manifold.cylinder(TW - 3, 0.7, 0.7, 24).rotate((-90, 0, 0)).translate((-XW - 0.2, y - (TW - 3) / 2, 2 * H - ZB))
        m += c
    return m

# ---------------- base: disco e chaveiro ----------------
def encaixe_disco():
    ped = cilindro(20.0, 1.2, CX, CY, P - 0.01) - cilindro(16.0, 1.3, CX, CY, P - 0.05)
    z0 = P + 1.2                      # o disco apoia aqui (z0 .. z0+1.2)
    tubo = cilindro(7.35, 3.0, CX, CY, P - 0.01)
    labio = Manifold.cylinder(0.8, 7.85, 7.35, SEG).translate((CX, CY, z0 + 1.35))
    topo = Manifold.cylinder(0.6, 7.35, 6.6, SEG).translate((CX, CY, z0 + 2.15))
    hub = tubo + labio + topo
    hub -= cilindro(5.6, 10, CX, CY, P + 0.4)
    for k in range(6):                # 6 fendas para as "pétalas" flexionarem
        a = k * 60
        f = caixa(0, -0.5, 0, 9, 0.5, 10).rotate((0, 0, a)).translate((CX, CY, P + 1.4))
        hub -= f
    return ped + hub

CH = (CX - 24, 3.0, CX + 24, 27.0)   # compartimento do chaveiro (abaixo do disco)

def compartimento():
    x0, y0, x1, y1 = CH
    fora = caixa(x0, y0, P - 0.01, x1, y1 + 1.2, H - 0.4)
    dentro = caixa(x0 + 1.2, y0 - 1, P, x1 - 1.2, y1, H)
    dedo = cilindro(7, H, (x0 + x1) / 2, y1 + 1.2, P + 2.2)   # recorte para pegar o chaveiro
    return fora - dentro - dedo

# ---------------- tampa: presilhas da revista ----------------
def presilhas():
    m = Manifold()
    for xc in (-G - 30, -G - L + 30):
        for lado in (0, 1):
            tri = CrossSection([[(0, 0), (2.2, 0), (0, -2.2)]])         # cunha com 45° por baixo
            cunha = tri.extrude(14).rotate((90, 0, 90))                   # perfil no plano YZ, comprimento em X
            cunha = cunha.translate((xc - 7, 0, 0))
            if lado == 0:
                m += cunha.translate((0, P - 0.05, H - 1.2))
            else:
                m += cunha.mirror((0, 1, 0)).translate((0, A - P + 0.05, H - 1.2))
    return m

# ---------------- montagem ----------------
base = bandeja(G) + trava_base() + encaixe_disco() + compartimento() + nos_de(nos_base, +1)
base -= folga_de(nos_tampa)
tampa = bandeja(-G - L) + presilhas() + nos_de(nos_tampa, -1)
tampa -= folga_de(nos_base)
tampa -= rebaixo_tampa()
furo = eixo_y(PINO / 2, -1, A + 1)
base -= furo
tampa -= furo

# ---------------- chaveiro: miniatura ----------------
def chaveiro():
    w, h, e = 20.8, 26.3, 3.5
    corpo = ret_arred(w, h, 1.5).extrude(e)
    lomb = caixa(0, 0, 0, 1.6, h, e) - caixa(0.5, -1, 0.5, 1.1, h + 1, e - 0.5)
    capa = ret_arred(w - 3.5, h - 4, 1).extrude(0.4).translate((2.5, 2, e - 0.4))   # rebaixo p/ mini capa
    disco = cilindro(7, 0.4, w / 2 + 0.8, h / 2, -0.01)
    alca = (cilindro(3.6, e, w / 2, h + 1.6, 0) - cilindro(1.8, e + 1, w / 2, h + 1.6, -0.5))
    return corpo - capa - disco + alca

def salvar(m, nome):
    mesh = m.to_mesh()
    t = trimesh.Trimesh(vertices=np.array(mesh.vert_properties)[:, :3], faces=np.array(mesh.tri_verts), process=True)
    t.merge_vertices()
    os.makedirs('stl', exist_ok=True)
    t.export(f'stl/{nome}.stl')
    bb = t.bounds
    print(f'{nome:16s} {bb[1][0]-bb[0][0]:6.1f} x {bb[1][1]-bb[0][1]:6.1f} x {bb[1][2]-bb[0][2]:5.1f} mm  '
          f'estanque={t.is_watertight}  volume={t.volume/1000:.1f} cm3')
    return t

if __name__ == '__main__':
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    salvar(base, 'estojo_base')
    salvar(tampa, 'estojo_tampa')
    salvar(base + tampa, 'estojo_inteiro')
    salvar(chaveiro(), 'chaveiro')
