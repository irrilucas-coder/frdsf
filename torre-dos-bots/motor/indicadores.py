"""Indicadores técnicos em Python puro."""


def ema(values, period):
    if len(values) < period:
        return []
    k = 2 / (period + 1)
    out = [sum(values[:period]) / period]
    for v in values[period:]:
        out.append(v * k + out[-1] * (1 - k))
    # alinha com o fim da série: out[-1] corresponde a values[-1]
    return out


def rsi(values, period=14):
    """RSI de Wilder. Retorna lista alinhada com o fim da série."""
    if len(values) <= period:
        return []
    gains, losses = 0.0, 0.0
    for i in range(1, period + 1):
        d = values[i] - values[i - 1]
        gains += max(d, 0)
        losses += max(-d, 0)
    ag, al = gains / period, losses / period
    out = [100 - 100 / (1 + ag / al) if al else 100.0]
    for i in range(period + 1, len(values)):
        d = values[i] - values[i - 1]
        ag = (ag * (period - 1) + max(d, 0)) / period
        al = (al * (period - 1) + max(-d, 0)) / period
        out.append(100 - 100 / (1 + ag / al) if al else 100.0)
    return out


def sma(values, period):
    if len(values) < period:
        return None
    return sum(values[-period:]) / period
