"""Clima do mercado: lê o gráfico de 1 hora e diz se a moeda está em alta, queda,
lateral ou agitada demais.

- alta:    preço acima da média de 200, média de 50 acima da de 200 e subindo
- queda:   preço abaixo da média de 200, média de 50 abaixo da de 200 e caindo
- agitado: a volatilidade (ATR) está bem acima do normal dela -> perigoso operar
- lateral: o resto (mercado sem direção clara)
"""
from indicadores import ema

NOMES = {"alta": "Alta", "queda": "Queda", "lateral": "Lateral", "agitado": "Agitado"}

# Em que clima cada departamento pode trabalhar, em cada lado. Fora dele, o bot estuda.
# Compra (long): ganha quando o preço sobe.  Venda (short): ganha quando o preço cai.
PERMITIDO_VENDA = {
    "trend": {"queda"},
    "rev": {"queda", "lateral"},
    "brk": {"queda", "lateral"},
    "hunt": set(),          # moeda nova pode disparar sem aviso: Caçadores só compram
    "meme": {"queda"},      # meme pode dar arrancadas violentas: só vende em queda clara
    "super": {"queda", "lateral"},
    "leitura": {"queda", "lateral", "alta"},
    "bbrsi": {"queda", "lateral"},
    "macd": {"queda", "lateral"},
    "stoch": {"queda", "lateral"},
    "vwap": {"queda", "lateral"},
    "donch": {"queda", "lateral"},
    "pull": {"queda", "lateral"},
}
BTC_BLOQUEIA = {"long": {"queda", "agitado"}, "short": {"alta", "agitado"}}

PERMITIDO = {
    "trend": {"alta"},
    "rev": {"alta", "lateral"},
    "brk": {"alta", "lateral"},
    "hunt": {"alta"},
    "meme": {"alta", "lateral"},
    "super": {"alta", "lateral"},
    "leitura": {"alta", "lateral", "queda"},
    "bbrsi": {"alta", "lateral"},
    "macd": {"alta", "lateral"},
    "stoch": {"alta", "lateral"},
    "vwap": {"alta", "lateral"},
    "donch": {"alta", "lateral"},
    "pull": {"alta", "lateral"},
}


def atr_pct(c, period=14):
    trs = []
    for i in range(1, len(c)):
        h, l, pc = c[i]["h"], c[i]["l"], c[i - 1]["c"]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)) / c[i]["c"] * 100)
    if len(trs) < period:
        return []
    out, s = [], sum(trs[:period])
    out.append(s / period)
    for v in trs[period:]:
        s += v - trs[len(out) - 1]
        out.append(s / period)
    return out


def clima(c1h):
    """Recebe candles de 1h fechados (pelo menos ~220) e devolve (clima, detalhes)."""
    if len(c1h) < 210:
        return "lateral", {"motivo": "histórico curto"}
    closes = [k["c"] for k in c1h]
    e50, e200 = ema(closes, 50), ema(closes, 200)
    atr = atr_pct(c1h)
    preco, m50, m200 = closes[-1], e50[-1], e200[-1]
    incl = (e50[-1] / e50[-11] - 1) * 100  # inclinação da média de 50 nas últimas 10 horas
    atr_agora = atr[-1]
    atr_normal = sorted(atr[-100:])[len(atr[-100:]) // 2]
    det = {"preco": preco, "m50": m50, "m200": m200, "incl": round(incl, 2),
           "atr": round(atr_agora, 2), "atr_normal": round(atr_normal, 2)}
    if atr_normal and atr_agora > 2.0 * atr_normal:
        return "agitado", det
    if preco > m200 and m50 > m200 and incl > 0:
        return "alta", det
    if preco < m200 and m50 < m200 and incl < 0:
        return "queda", det
    return "lateral", det


def serie(c1h):
    """Clima hora a hora: lista de (horário de fechamento do candle de 1h, clima)."""
    n = len(c1h)
    closes = [k["c"] for k in c1h]
    e50, e200 = ema(closes, 50), ema(closes, 200)
    tr = [0.0] + [max(c1h[i]["h"] - c1h[i]["l"], abs(c1h[i]["h"] - c1h[i - 1]["c"]),
                      abs(c1h[i]["l"] - c1h[i - 1]["c"])) / c1h[i]["c"] * 100 for i in range(1, n)]
    atr = [None] * n
    s = 0.0
    for i in range(1, n):
        s += tr[i]
        if i > 14:
            s -= tr[i - 14]
        if i >= 14:
            atr[i] = s / 14
    out = []
    for i in range(n):
        if i < 210 or e200[i] is None or atr[i] is None:
            out.append((c1h[i]["T"], "lateral"))
            continue
        janela = sorted(x for x in atr[i - 99:i + 1] if x is not None)
        normal = janela[len(janela) // 2]
        incl = e50[i] / e50[i - 10] - 1
        if normal and atr[i] > 2.0 * normal:
            cl = "agitado"
        elif closes[i] > e200[i] and e50[i] > e200[i] and incl > 0:
            cl = "alta"
        elif closes[i] < e200[i] and e50[i] < e200[i] and incl < 0:
            cl = "queda"
        else:
            cl = "lateral"
        out.append((c1h[i]["T"], cl))
    return out


def pode(dept, lado, clima_moeda, clima_btc):
    ok = (PERMITIDO if lado == "long" else PERMITIDO_VENDA)[dept]
    return clima_moeda in ok and clima_btc not in BTC_BLOQUEIA[lado]


def permitidos(dept, c, serie_moeda, serie_btc, lado="long"):
    """Para cada candle de `c`, True se o clima (da moeda e do BTC) deixava o departamento operar."""
    out = [False] * len(c)
    jm = jb = -1
    for i, k in enumerate(c):
        while jm + 1 < len(serie_moeda) and serie_moeda[jm + 1][0] <= k["T"]:
            jm += 1
        while jb + 1 < len(serie_btc) and serie_btc[jb + 1][0] <= k["T"]:
            jb += 1
        if jm < 0 or jb < 0:
            continue
        out[i] = pode(dept, lado, serie_moeda[jm][1], serie_btc[jb][1])
    return out
