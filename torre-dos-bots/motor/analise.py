"""Análise minuciosa de cada entrada, como um trader profissional antes de clicar.

Depois que a estratégia do bot dá o sinal, a entrada passa por um checklist com 9 pontos.
Cada ponto vale de 0 (contra) a 1 (a favor):

  1m      tendência do gráfico de 1 minuto (preço acima da média de 21 e média subindo)
  5m      tendência do gráfico de 5 minutos (médias de 21 e 55)
  15m     tendência do gráfico de 15 minutos (médias de 20 e 50)
  fluxo   quem está agredindo: compradores x vendedores a mercado nos últimos 10 minutos
  livro   livro de ofertas: dinheiro esperando para comprar x para vender
  volume  volume do último candle comparado com a média
  rsi     força (RSI): nem fraco demais, nem esticado demais
  preco   se o preço não está longe demais da média (não entra "no topo")
  memoria como esse bot foi nas últimas operações desse mesmo lado

A nota final (0 a 100) é a média ponderada desses pontos. Os pesos são APRENDIDOS:
a cada operação fechada, os pontos que estavam a favor ganham peso se a operação deu lucro
e perdem peso se deu prejuízo. Assim a empresa aprende quais sinais acertam mais.
"""
from indicadores import atr, ema, rsi

FATORES = ["1m", "5m", "15m", "fluxo", "livro", "volume", "rsi", "preco", "memoria"]
NOMES = {"1m": "1 min", "5m": "5 min", "15m": "15 min", "fluxo": "fluxo", "livro": "livro", "volume": "volume",
         "rsi": "RSI", "preco": "preço", "memoria": "histórico do bot"}


def _lim(x):
    return max(0.0, min(1.0, x))


def _tend(c, rap, len_):
    cl = [k["c"] for k in c]
    if len(cl) < len_ + 5:
        return 0.5
    er, el = ema(cl, rap), ema(cl, len_)
    p = 0.0
    p += 0.4 if cl[-1] > er[-1] else 0.0
    p += 0.4 if er[-1] > el[-1] else 0.0
    p += 0.2 if er[-1] > er[-4] else 0.0
    return p


def pontos(c1, c5, c15, livro_razao, hist_lado):
    """Pontos do checklist para uma COMPRA (para venda, chame com os gráficos espelhados)."""
    p = {}
    p["1m"] = _tend(c1, 21, 50)
    p["5m"] = _tend(c5, 21, 55) if c5 else 0.5
    p["15m"] = _tend(c15, 20, 50) if c15 else 0.5
    w = c1[-10:]
    vol = sum(k["v"] for k in w) or 1
    comp = sum(k.get("tb", k["v"] / 2) for k in w) / vol
    p["fluxo"] = _lim((comp - 0.4) / 0.2)            # 40% compradores = 0 · 60% = 1
    p["livro"] = _lim((livro_razao - 0.7) / 0.8) if livro_razao else 0.5   # 0,7x = 0 · 1,5x = 1
    vm = sum(k["v"] for k in c1[-21:-1]) / 20 or 1
    p["volume"] = _lim((c1[-1]["v"] / vm - 0.6) / 1.0)
    cl = [k["c"] for k in c1]
    r = rsi(cl, 14)[-1] or 50
    p["rsi"] = 1.0 if 48 <= r <= 66 else 0.6 if 42 <= r <= 72 else 0.2 if r <= 78 else 0.0
    e21 = ema(cl, 21)[-1]
    a = atr(c1, 14)[-1] or (cl[-1] * 0.001)
    dist = (cl[-1] - e21) / a
    p["preco"] = 1.0 if -0.5 <= dist <= 1.2 else 0.5 if dist <= 2.0 else 0.0
    if hist_lado:
        ult = hist_lado[-8:]
        p["memoria"] = _lim(sum(1 for t in ult if t["pnl"] > 0) / len(ult))
    else:
        p["memoria"] = 0.5
    return p


def nota(p, pesos):
    tw = sum(pesos.get(f, 1.0) for f in FATORES)
    return 100 * sum(pesos.get(f, 1.0) * p[f] for f in FATORES) / tw


def texto(p, n):
    marca = lambda v: "✓" if v >= 0.67 else "~" if v >= 0.34 else "✗"
    return f"análise {n:.0f}/100: " + " ".join(f"{NOMES[f]}{marca(p[f])}" for f in FATORES)


def aprende(pesos, fatores, lucro):
    """Ajusta os pesos: o que estava a favor numa operação boa ganha peso; numa ruim, perde."""
    for f, v in (fatores or {}).items():
        if f not in FATORES:
            continue
        w = pesos.get(f, 1.0)
        if v >= 0.67:
            w *= 1.04 if lucro else 0.96
        elif v <= 0.33:
            w *= 0.98 if lucro else 1.02  # estava contra e mesmo assim deu lucro: esse ponto importa menos
        pesos[f] = round(max(0.3, min(3.0, w)), 4)
    return pesos
