"""Gera a arte planificada do rotulo da lata PRESA (473 mL) -> assets/rotulo_presa.png

A arte cobre 360 graus da lata (esquerda->direita = uma volta). Proporcao real:
circunferencia 2*pi*33.2 mm = 208.6 mm  x  altura do rotulo 138 mm  ->  2400 x 1588 px.
O centro horizontal (x = 50%) e a frente da lata. So texto, sem logo desenhado.
"""
import os
from PIL import Image, ImageDraw, ImageFont

AQUI = os.path.dirname(os.path.abspath(__file__))
W, H = 2400, 1588
ROSA = (255, 26, 140)
ROSA_ESC = (120, 4, 62)
LIMA = (182, 255, 0)
BRANCO = (250, 250, 248)
PRETO = (14, 10, 14)
INTER = '/usr/share/fonts/opentype/inter/'

def fonte(nome, tam):
    return ImageFont.truetype(INTER + nome, tam)

img = Image.new('RGB', (W, H), ROSA)
d = ImageDraw.Draw(img)

# degrade vertical: rosa vivo no meio, mais escuro nas bordas de cima e de baixo (volume no metal)
for y in range(H):
    t = abs(y - H * 0.5) / (H * 0.5)
    k = t ** 2.2 * 0.55
    c = tuple(int(ROSA[i] * (1 - k) + ROSA_ESC[i] * k) for i in range(3))
    d.line([(0, y), (W, y)], fill=c)

# faixa diagonal verde-limao atravessando a frente (velocidade)
cx = W // 2
d.polygon([(cx - 760, H), (cx - 520, H), (cx + 140, 0), (cx - 100, 0)], fill=LIMA)
d.polygon([(cx - 470, H), (cx - 430, H), (cx + 230, 0), (cx + 190, 0)], fill=LIMA)

# xadrez de corrida na base (volta inteira)
q = 44
for linha in range(2):
    for i in range(W // q + 1):
        cor = PRETO if (i + linha) % 2 == 0 else BRANCO
        y0 = H - 2 * q - 40 + linha * q
        d.rectangle([i * q, y0, i * q + q - 1, y0 + q - 1], fill=cor)

# PRESA vertical, gigante, na frente da lata (le de baixo para cima)
nome = Image.new('RGBA', (H, 460), (0, 0, 0, 0))
dn = ImageDraw.Draw(nome)
f = fonte('Inter-BlackItalic.otf', 360)
bb = dn.textbbox((0, 0), 'PRESA', font=f)
tw, th = bb[2] - bb[0], bb[3] - bb[1]
ox, oy = (H - tw) // 2 - bb[0], (460 - th) // 2 - bb[1]
dn.text((ox + 14, oy + 14), 'PRESA', font=f, fill=PRETO + (200,))   # sombra dura
dn.text((ox, oy), 'PRESA', font=f, fill=BRANCO + (255,))
nome = nome.rotate(90, expand=True)
img.paste(nome, (cx - 120 - nome.width // 2, (H - nome.height) // 2 - 70), nome)

# textos do rotulo (so os do briefing)
def texto(t, fnt, tam, x, y, cor, ancora='mm'):
    d.text((x, y), t, font=fonte(fnt, tam), fill=cor, anchor=ancora)

texto('ENERGÉTICO', 'Inter-ExtraBold.otf', 64, cx + 400, 210, BRANCO)
texto('EDIÇÃO PISTA', 'Inter-BlackItalic.otf', 92, cx + 400, 330, LIMA)
texto('PITAYA', 'Inter-Black.otf', 84, cx + 400, H - 420, BRANCO)
texto('COM LIMÃO', 'Inter-Black.otf', 84, cx + 400, H - 330, BRANCO)
texto('473 mL', 'Inter-ExtraBold.otf', 60, cx + 400, H - 205, BRANCO)

# verso da lata (lado oposto): a marca menor centrada na emenda (metade em cada borda = uma so na lata)
for x in (0, W):
    texto('PRESA', 'Inter-BlackItalic.otf', 150, x, H * 0.42, BRANCO)
    texto('EDIÇÃO PISTA', 'Inter-BlackItalic.otf', 58, x, H * 0.42 + 120, LIMA)

os.makedirs(os.path.join(AQUI, 'assets'), exist_ok=True)
saida = os.path.join(AQUI, 'assets', 'rotulo_presa.png')
img.save(saida)
print(saida)
