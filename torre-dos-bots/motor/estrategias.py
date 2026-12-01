"""Sinais de compra de cada departamento (só compra, operação Spot).

`sinais(dept, candles, dna)` devolve uma lista de True/False, uma posição por
candle FECHADO: True quando há sinal de entrada no fechamento daquele candle.
O motor olha só a última posição; o backtest e a entrevista usam a lista toda.

Todos os departamentos só compram a favor da tendência: o preço precisa estar
acima da média longa (gene ema_t), para não comprar faca caindo.
"""
from indicadores import desvio, ema, macd, rolling_max, rsi, sma, stoch_rsi, supertrend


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


def super_trend(c, dna):
    """Supertrend + RSI + MACD (combinação popular na comunidade Freqtrade): entra quando o Supertrend
    vira para alta com RSI acima de 50 e MACD acima da linha de sinal."""
    closes = [k["c"] for k in c]
    st = supertrend(c, dna["st_per"], dna["st_mult"])
    r = rsi(closes, 14)
    ml, ms = macd(closes)
    out = [False] * len(c)
    for i in range(1, len(c)):
        if None in (r[i], ml[i], ms[i]):
            continue
        out[i] = st[i - 1] == -1 and st[i] == 1 and r[i] > 50 and ml[i] > ms[i]
    return out


def bollinger_rsi(c, dna):
    """Bollinger + RSI: o preço fecha abaixo da banda inferior com RSI baixo e o candle seguinte volta
    para dentro da banda (reversão à média)."""
    closes = [k["c"] for k in c]
    m, dv = sma(closes, dna["bb_per"]), desvio(closes, dna["bb_per"])
    r = rsi(closes, 14)
    out = [False] * len(c)
    for i in range(1, len(c)):
        if m[i - 1] is None or dv[i - 1] is None or r[i - 1] is None:
            continue
        baixo_ant = m[i - 1] - dna["bb_dev"] * dv[i - 1]
        baixo = m[i] - dna["bb_dev"] * dv[i]
        out[i] = closes[i - 1] < baixo_ant and r[i - 1] < dna["rsi_buy"] and closes[i] > baixo and closes[i] > c[i]["o"]
    return out


def macd_cruz(c, dna):
    """Cruzamento do MACD para cima da linha de sinal, a favor da tendência e com RSI saudável."""
    closes = [k["c"] for k in c]
    ml, ms = macd(closes, dna["rapida"], dna["lenta"], dna["sinal"])
    trend = ema(closes, dna["ema_t"])
    r = rsi(closes, 14)
    out = [False] * len(c)
    for i in range(1, len(c)):
        if None in (ml[i - 1], ms[i - 1], trend[i], r[i]):
            continue
        out[i] = ml[i - 1] <= ms[i - 1] and ml[i] > ms[i] and closes[i] > trend[i] and 40 < r[i] < 70
    return out


def estocastico(c, dna):
    """Stochastic RSI: a linha K cruza a D para cima saindo da zona de sobrevenda."""
    closes = [k["c"] for k in c]
    k, d = stoch_rsi(closes, 14, dna["st_len"], 3, 3)
    out = [False] * len(c)
    for i in range(1, len(c)):
        if None in (k[i - 1], d[i - 1], k[i], d[i]):
            continue
        out[i] = k[i - 1] <= d[i - 1] and k[i] > d[i] and k[i - 1] < dna["nivel"]
    return out


def nota_leitura(c, i, janela):
    """Nota de -100 a +100 para o candle i, como um trader lendo o gráfico:
    candles de alta x baixa, compradores x vendedores (volume a mercado) e força do movimento."""
    if i < max(janela, 20):
        return 0.0, {}
    w = c[i - janela + 1:i + 1]
    alta = sum(1 for k in w if k["c"] > k["o"]) / janela
    vol = sum(k["v"] for k in w) or 1
    comp = sum(k.get("tb", k["v"] / 2) for k in w) / vol
    var = (c[i]["c"] / c[i - janela]["c"] - 1) * 100
    rng = sum((k["h"] - k["l"]) / k["c"] * 100 for k in c[i - 19:i + 1]) / 20 or 0.01
    forca = max(-1.0, min(1.0, var / (rng * 2)))
    vm = sum(k["v"] for k in c[i - 20:i]) / 20 or 1
    nota = 35 * (2 * alta - 1) + 35 * max(-1.0, min(1.0, (comp - 0.5) * 5)) + 30 * forca
    return nota, {"alta": round(alta * janela), "janela": janela, "comp": comp, "var": var, "volx": c[i]["v"] / vm}


def leitura(c, dna):
    """Leitura de mercado: entra quando a nota passa do limiar, com volume acima do normal e o
    último candle confirmando a direção."""
    out = [False] * len(c)
    for i in range(25, len(c)):
        nota, d = nota_leitura(c, i, dna["janela"])
        out[i] = nota >= dna["limiar"] and d.get("volx", 0) >= dna["volx"] and c[i]["c"] > c[i]["o"]
    return out


def leitura_rapida(c, lado, janela=10):
    """Nota da leitura do último candle a favor do lado (0 se o último candle não confirma)."""
    cc = c if lado == "long" else espelho(c)
    nota, d = nota_leitura(cc, len(cc) - 1, janela)
    if not d or cc[-1]["c"] <= cc[-1]["o"]:
        return 0.0
    return nota


def descreve(c, lado, janela=10):
    """Texto com a análise do momento da entrada (para o painel)."""
    cc = c if lado == "long" else espelho(c)
    nota, d = nota_leitura(cc, len(cc) - 1, janela)
    if not d:
        return ""
    alta = d["alta"] if lado == "long" else d["alta"]
    comp = d["comp"] * 100
    return (f"{alta} de {janela} candles a favor · {'compradores' if lado == 'long' else 'vendedores'} {comp:.0f}% do volume · "
            f"volume {d['volx']:.1f}× a média · nota {nota:+.0f}")


def vwap_volta(c, dna):
    """VWAP: o preço se afasta demais para baixo da média ponderada pelo volume (VWAP móvel) e
    o candle seguinte volta com força (volta à média, muito usada por mesas de day trade)."""
    n, per, dev = len(c), dna["vw_per"], dna["vw_dev"]
    out = [False] * n
    pv = [k["c"] * k["v"] for k in c]
    sp = sv = 0.0
    vw = [None] * n
    for i in range(n):
        sp += pv[i]; sv += c[i]["v"]
        if i >= per:
            sp -= pv[i - per]; sv -= c[i - per]["v"]
        if i >= per - 1 and sv > 0:
            vw[i] = sp / sv
    for i in range(per + 1, n):
        if vw[i - 1] is None:
            continue
        dif = [c[j]["c"] - vw[j] for j in range(i - per, i) if vw[j] is not None]
        if len(dif) < 10:
            continue
        m = sum(dif) / len(dif)
        sd = (sum((x - m) ** 2 for x in dif) / len(dif)) ** 0.5
        out[i] = (c[i - 1]["c"] < vw[i - 1] - dev * sd and c[i]["c"] > c[i - 1]["h"] and c[i]["c"] > c[i]["o"])
    return out


def donchian(c, dna):
    """Canal de Donchian (Tartarugas): rompe a máxima dos últimos N candles, acima da média de
    tendência e com volume acima do normal."""
    highs = [k["h"] for k in c]
    closes = [k["c"] for k in c]
    mx = rolling_max(highs, dna["canal"])
    tr = ema(closes, dna["ema_t"])
    out = [False] * len(c)
    for i in range(21, len(c)):
        if mx[i] is None or tr[i] is None:
            continue
        vm = sum(k["v"] for k in c[i - 20:i]) / 20 or 1
        out[i] = closes[i] > mx[i] and closes[i] > tr[i] and c[i]["v"] >= dna["volx"] * vm and closes[i] > c[i]["o"]
    return out


def pullback_ema(c, dna):
    """Pullback nas médias: tendência organizada (média rápida > média > lenta), o preço recua até a
    média do meio e volta a fechar acima da rápida com candle de força (entrar na correção, não no topo)."""
    closes = [k["c"] for k in c]
    ef, em, el = ema(closes, dna["ef"]), ema(closes, dna["em"]), ema(closes, dna["el"])
    r = rsi(closes, 14)
    out = [False] * len(c)
    for i in range(1, len(c)):
        if None in (ef[i], em[i], el[i], r[i]):
            continue
        out[i] = (ef[i] > em[i] > el[i] and min(c[i]["l"], c[i - 1]["l"]) <= em[i] and closes[i] > ef[i]
                  and closes[i] > c[i]["o"] and r[i] > dna["rsi_min"])
    return out


SINAL = {"leitura": leitura, "trend": tendencia, "rev": reversao, "brk": rompimento, "hunt": cacador, "meme": meme,
         "super": super_trend, "bbrsi": bollinger_rsi, "macd": macd_cruz, "stoch": estocastico,
         "vwap": vwap_volta, "donch": donchian, "pull": pullback_ema}


def espelho(c):
    """Gráfico de cabeça para baixo (preço 1/p). Um sinal de compra no espelho é um sinal de venda
    no gráfico real: rompimento de topo vira rompimento de fundo, RSI sobrevendido vira sobrecomprado,
    tendência de alta vira tendência de queda."""
    return [{"t": k["t"], "T": k["T"], "o": 1 / k["o"], "h": 1 / k["l"], "l": 1 / k["h"],
             "c": 1 / k["c"], "v": k["v"], "tb": k["v"] - k.get("tb", k["v"] / 2)} for k in c]  # compradores viram vendedores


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
