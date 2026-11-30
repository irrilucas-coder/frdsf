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


def desvio(values, period):
    """Desvio padrão móvel."""
    n = len(values)
    out = [None] * n
    for i in range(period - 1, n):
        w = values[i - period + 1:i + 1]
        m = sum(w) / period
        out[i] = (sum((x - m) ** 2 for x in w) / period) ** 0.5
    return out


def atr(c, period=10):
    n = len(c)
    out = [None] * n
    tr = [c[0]["h"] - c[0]["l"]] + [max(c[i]["h"] - c[i]["l"], abs(c[i]["h"] - c[i - 1]["c"]),
                                        abs(c[i]["l"] - c[i - 1]["c"])) for i in range(1, n)]
    if n < period:
        return out
    a = sum(tr[:period]) / period
    out[period - 1] = a
    for i in range(period, n):
        a = (a * (period - 1) + tr[i]) / period
        out[i] = a
    return out


def supertrend(c, period=10, mult=3.0):
    """Supertrend clássico: devolve a direção (+1 alta, -1 baixa) em cada candle."""
    n = len(c)
    a = atr(c, period)
    dirc = [0] * n
    up = dn = None
    for i in range(n):
        if a[i] is None:
            continue
        mid = (c[i]["h"] + c[i]["l"]) / 2
        bu, bd = mid + mult * a[i], mid - mult * a[i]
        if up is None:
            up, dn, dirc[i] = bu, bd, 1
            continue
        up = bu if (bu < up or c[i - 1]["c"] > up) else up
        dn = bd if (bd > dn or c[i - 1]["c"] < dn) else dn
        d = dirc[i - 1] or 1
        if d == 1 and c[i]["c"] < dn:
            d = -1
        elif d == -1 and c[i]["c"] > up:
            d = 1
        dirc[i] = d
    return dirc


def macd(values, rapida=12, lenta=26, sinal=9):
    ef, es = ema(values, rapida), ema(values, lenta)
    linha = [f - s if f is not None and s is not None else None for f, s in zip(ef, es)]
    validos = [x for x in linha if x is not None]
    sig_v = ema(validos, sinal)
    sig = [None] * len(linha)
    k = len(linha) - len(validos)
    for i, v in enumerate(sig_v):
        sig[k + i] = v
    return linha, sig


def stoch_rsi(values, rsi_per=14, st_per=14, k_per=3, d_per=3):
    r = rsi(values, rsi_per)
    n = len(values)
    raw = [None] * n
    for i in range(n):
        w = [x for x in r[max(0, i - st_per + 1):i + 1] if x is not None]
        if len(w) == st_per:
            lo, hi = min(w), max(w)
            raw[i] = 0.0 if hi == lo else (r[i] - lo) / (hi - lo) * 100
    def media(serie, p):
        out = [None] * n
        for i in range(n):
            w = serie[max(0, i - p + 1):i + 1]
            if len(w) == p and None not in w:
                out[i] = sum(w) / p
        return out
    k = media(raw, k_per)
    return k, media(k, d_per)
