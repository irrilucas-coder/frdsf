"""Sinais de compra de cada departamento (só compra, operação Spot).

`sinais(dept, candles, dna)` devolve uma lista de True/False, uma posição por
candle FECHADO: True quando há sinal de entrada no fechamento daquele candle.
O motor olha só a última posição; o backtest e a entrevista usam a lista toda.

Todos os departamentos só compram a favor da tendência: o preço precisa estar
acima da média longa (gene ema_t), para não comprar faca caindo.
"""
from indicadores import ema, rolling_max, rsi, sma


def _base(c, dna):
    closes = [k["c"] for k in c]
    trend = ema(closes, dna["ema_t"])
    return closes, trend


def tendencia(c, dna):
    closes, trend = _base(c, dna)
    ef, es = ema(closes, dna["emaR"]), ema(closes, dna["emaL"])
    r = rsi(closes, 14)
    out = [False] * len(c)
    for i in range(4, len(c)):
        if None in (ef[i - 1], es[i - 3], trend[i], r[i]):
            continue
        cruzou = ef[i - 1] <= es[i - 1] and ef[i] > es[i]
        subindo = es[i] > es[i - 3]
        out[i] = cruzou and subindo and closes[i] > trend[i] and r[i] < 70
    return out


def reversao(c, dna):
    closes, trend = _base(c, dna)
    r = rsi(closes, dna["rsi"])
    out = [False] * len(c)
    for i in range(1, len(c)):
        if r[i - 1] is None or trend[i] is None:
            continue
        voltou = r[i - 1] < dna["compra"] <= r[i]
        out[i] = voltou and closes[i] > trend[i] and c[i]["c"] > c[i]["o"]
    return out


def _rompe(c, dna, canal, volx):
    closes, trend = _base(c, dna)
    topo = rolling_max([k["h"] for k in c], canal)
    vols = [k["v"] for k in c]
    vm = sma(vols, 20)
    out = [False] * len(c)
    for i in range(1, len(c)):
        if topo[i] is None or vm[i - 1] is None or trend[i] is None:
            continue
        corpo = (c[i]["c"] - c[i]["o"]) / c[i]["o"] * 100
        out[i] = (closes[i] > topo[i] and vols[i] > volx * vm[i - 1] and closes[i] > trend[i]
                  and 0 < corpo < dna["alvo"] * 1.5)  # não persegue vela gigante
    return out


def rompimento(c, dna):
    return _rompe(c, dna, dna["canal"], dna["vol"])


def cacador(c, dna):
    return _rompe(c, dna, 20, dna["volx"])


def meme(c, dna):
    """Memes: pega o começo de uma arrancada (rompe a máxima curta com volume forte e força
    compradora no RSI rápido), para sair rápido no alvo."""
    closes, trend = _base(c, dna)
    topo = rolling_max([k["h"] for k in c], dna["canal"])
    vols = [k["v"] for k in c]
    vm = sma(vols, 20)
    r = rsi(closes, 7)
    out = [False] * len(c)
    for i in range(1, len(c)):
        if topo[i] is None or vm[i - 1] is None or trend[i] is None or r[i] is None:
            continue
        corpo = (c[i]["c"] - c[i]["o"]) / c[i]["o"] * 100
        out[i] = (closes[i] > topo[i] and vols[i] > dna["volx"] * vm[i - 1] and closes[i] > trend[i]
                  and dna["rsi_min"] <= r[i] <= 85 and 0 < corpo < dna["alvo"] * 1.2)
    return out


SINAL = {"trend": tendencia, "rev": reversao, "brk": rompimento, "hunt": cacador, "meme": meme}


def espelho(c):
    """Gráfico de cabeça para baixo (preço 1/p). Um sinal de compra no espelho é um sinal de venda
    no gráfico real: rompimento de topo vira rompimento de fundo, RSI sobrevendido vira sobrecomprado,
    tendência de alta vira tendência de queda."""
    return [{"t": k["t"], "T": k["T"], "o": 1 / k["o"], "h": 1 / k["l"], "l": 1 / k["h"],
             "c": 1 / k["c"], "v": k["v"]} for k in c]


def sinais(dept, c, dna, lado="long"):
    return SINAL[dept](espelho(c) if lado == "short" else c, dna)


def saidas_antecipadas(dept, c, dna, lado="long"):
    """Reversão sai antes do alvo se o RSI chega na zona oposta."""
    if dept != "rev":
        return [False] * len(c)
    if lado == "short":
        c = espelho(c)
    r = rsi([k["c"] for k in c], dna["rsi"])
    return [x is not None and x >= dna["venda"] for x in r]
