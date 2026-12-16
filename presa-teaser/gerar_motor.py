"""Som dos carros passando (audio/motor.wav), sintetizado com fisica de verdade.

Cada carro e um motor de 6 cilindros (frequencia de ignicao = rpm/60 * 3) com harmonicos, ronco do escapamento
e ruido de pneu/vento. O microfone fica na posicao da camera de cada plano:
- atraso de propagacao (som a 343 m/s) -> efeito Doppler de verdade, sem formula aproximada;
- volume cai com 1/distancia; agudos caem com a distancia (ar);
- panoramica pela posicao lateral do carro em relacao a camera.
As trajetorias sao as MESMAS do cena.py (mesmos quadros), entao o som passa exatamente quando o carro passa.
"""
import os
import wave

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
SR = 48000
FPS = 24
DUR = 7.0
C = 343.0
rng = np.random.default_rng(7)


def t_quadro(q):
    return (q - 1) / FPS


def lowpass(x, alpha):
    """Filtro de 1 polo com coeficiente variavel no tempo (alpha 0..1, maior = mais agudo)."""
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc += alpha[i] * (x[i] - acc)
        y[i] = acc
    return y


def motor_fonte(te, rpm):
    """Sinal do motor no tempo de emissao te (s), rotacao rpm(te)."""
    f0 = rpm / 60.0 * 3.0                                   # ignicao de um 6 cilindros
    fase = 2 * np.pi * np.cumsum(f0) / SR
    s = np.zeros_like(te)
    for h, a in [(0.5, 0.35), (1, 1.0), (2, 0.55), (3, 0.38), (4, 0.22), (6, 0.12), (8, 0.06)]:
        s += a * np.sin(h * fase + rng.uniform(0, 6.28))
    # aspereza do escapamento: modulacao em amplitude no ritmo das explosoes
    s *= 0.75 + 0.25 * np.sign(np.sin(fase))
    ruido = rng.standard_normal(len(te))
    return s + 0.25 * ruido


def passagem(pos, q0, q1, cam, rpm0, rpm1, ganho=1.0):
    """pos(u) -> (x, y, z) com u 0..1 entre os quadros q0 e q1 (movimento linear). Devolve estereo (N, 2)."""
    n = int(DUR * SR)
    t = np.arange(n) / SR
    t0, t1 = t_quadro(q0), t_quadro(q1)
    # tempo de emissao: resolve t = te + r(te)/c por iteracao
    te = t.copy()
    for _ in range(6):
        u = np.clip((te - t0) / (t1 - t0), -0.6, 1.6)          # o carro continua andando antes/depois
        p = np.stack(pos(u), axis=1)
        r = np.linalg.norm(p - np.array(cam), axis=1)
        te = t - r / C
    u = (te - t0) / (t1 - t0)
    rpm = rpm0 + (rpm1 - rpm0) * np.clip(u, 0, 1)
    src = motor_fonte(te, rpm)
    amp = ganho * 6.0 / np.maximum(r, 1.5)
    amp *= np.clip((u + 0.6) / 0.3, 0, 1) * np.clip((1.6 - u) / 0.3, 0, 1)   # entra e sai sem estalo
    alpha = np.clip(0.9 * 8.0 / np.maximum(r, 8.0), 0.08, 0.9)               # longe = abafado
    sinal = lowpass(src, alpha) * amp
    lateral = (p[:, 0] - cam[0]) / np.maximum(r, 1e-3)
    pan = np.clip(lateral, -1, 1)
    esq = sinal * np.sqrt((1 - pan) / 2)
    dir_ = sinal * np.sqrt((1 + pan) / 2)
    return np.stack([esq, dir_], axis=1)


# Plano 1: camera baixa no asfalto em (0, -2.5, 0.12); carro vem do fundo (+Y) e passa a direita (x = 1.8)
p1 = passagem(lambda u: (np.full_like(u, 1.8), 70 - 110 * u, np.full_like(u, 0.5)),
              10, 48, (0.0, -2.5, 0.12), 7800, 9200, ganho=1.0)
# Plano 3: camera em (0, -0.62, 0.1); carro cruza atras da lata em y = 12, da esquerda para a direita
p3 = passagem(lambda u: (-60 + 120 * u, np.full_like(u, 12.0), np.full_like(u, 0.5)),
              112, 150, (0.0, -0.62, 0.1), 8400, 9000, ganho=0.8)

# respiro antes do impacto da lata (3,0 s): o primeiro carro some entre 2,3 e 2,7 s
tt = np.arange(len(p1)) / SR
p1 *= np.clip((2.7 - tt) / 0.4, 0, 1)[:, None]
mix = p1 + p3
mix /= np.max(np.abs(mix)) / 0.89
os.makedirs(os.path.join(AQUI, 'audio'), exist_ok=True)
saida = os.path.join(AQUI, 'audio', 'motor.wav')
with wave.open(saida, 'wb') as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((mix * 32767).astype('<i2').tobytes())
print(saida)
