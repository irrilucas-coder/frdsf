"""Sinais de compra de cada departamento (só compra, operação Spot).

Cada função recebe apenas candles FECHADOS e o DNA do bot, e devolve True
quando há sinal de entrada no último candle fechado.
"""
from indicadores import ema, rsi, sma


def tendencia(c, dna):
    closes = [k["c"] for k in c]
    ef, es, e100 = ema(closes, dna["emaR"]), ema(closes, dna["emaL"]), ema(closes, 100)
    r = rsi(closes, 14)
    if len(ef) < 2 or len(es) < 2 or not e100 or not r:
        return False
    cruzou = ef[-2] <= es[-2] and ef[-1] > es[-1]
    return cruzou and closes[-1] > e100[-1] and r[-1] < 70


def reversao(c, dna):
    closes = [k["c"] for k in c]
    r = rsi(closes, dna["rsi"])
    if len(r) < 2:
        return False
    voltou = r[-2] < dna["compra"] <= r[-1]
    return voltou and c[-1]["c"] > c[-1]["o"]


def rompimento(c, dna):
    n = dna["canal"]
    if len(c) < n + 21:
        return False
    topo = max(k["h"] for k in c[-n - 1:-1])
    vol_med = sma([k["v"] for k in c[-21:-1]], 20)
    ultimo = c[-1]
    return ultimo["c"] > topo and vol_med and ultimo["v"] > dna["vol"] * vol_med


def cacador(c, dna):
    if len(c) < 41:
        return False
    topo = max(k["h"] for k in c[-21:-1])
    vol_med = sma([k["v"] for k in c[-21:-1]], 20)
    u = c[-1]
    corpo = (u["c"] - u["o"]) / u["o"] * 100
    return (u["c"] > topo and vol_med and u["v"] > dna["volx"] * vol_med
            and 0 < corpo < dna["alvo"] * 2)  # evita entrar depois de uma vela gigante


SINAL = {"trend": tendencia, "rev": reversao, "brk": rompimento, "hunt": cacador}


def saida_antecipada(dept, c, dna):
    """Reversão sai antes do alvo se o RSI já chegou na zona de venda."""
    if dept == "rev":
        r = rsi([k["c"] for k in c], dna["rsi"])
        return bool(r) and r[-1] >= dna["venda"]
    return False
