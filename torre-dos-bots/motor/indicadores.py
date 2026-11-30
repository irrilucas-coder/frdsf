"""Indicadores técnicos em Python puro.

Todas as funções devolvem uma lista do mesmo tamanho da série de entrada,
com None nas posições em que ainda não há dados suficientes.
"""


def ema(values, period):
    n = len(values)
    out = [None] * n
    if n < period:
        return out
    k = 2 / (period + 1)
    e = sum(values[:period]) / period
    out[period - 1] = e
    for i in range(period, n):
        e = values[i] * k + e * (1 - k)
        out[i] = e
    return out


def rsi(values, period=14):
    """RSI de Wilder."""
    n = len(values)
    out = [None] * n
    if n <= period:
        return out
    g = l = 0.0
    for i in range(1, period + 1):
        d = values[i] - values[i - 1]
        g += max(d, 0)
        l += max(-d, 0)
    ag, al = g / period, l / period
    out[period] = 100 - 100 / (1 + ag / al) if al else 100.0
    for i in range(period + 1, n):
        d = values[i] - values[i - 1]
        ag = (ag * (period - 1) + max(d, 0)) / period
        al = (al * (period - 1) + max(-d, 0)) / period
        out[i] = 100 - 100 / (1 + ag / al) if al else 100.0
    return out


def sma(values, period):
    n = len(values)
    out = [None] * n
    s = 0.0
    for i, v in enumerate(values):
        s += v
        if i >= period:
            s -= values[i - period]
        if i >= period - 1:
            out[i] = s / period
    return out


def rolling_max(values, period):
    """Máxima dos `period` valores ANTERIORES a cada posição (não inclui a atual)."""
    from collections import deque
    n = len(values)
    out = [None] * n
    dq = deque()
    for i in range(n):
        if i >= period:
            out[i] = values[dq[0]]
        while dq and values[dq[-1]] <= values[i]:
            dq.pop()
        dq.append(i)
        while dq[0] <= i - period:
            dq.popleft()
    return out
