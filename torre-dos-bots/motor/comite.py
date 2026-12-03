"""Comitê do Master Chef: nenhuma entrada passa sem sobreviver à contradição.

Para cada oportunidade (já com o sinal da estratégia do bot e a nota da análise):
  1. TESE       — o bot da estratégia apresenta a compra/venda (sinal + nota da análise)
  2. CONTRA     — advogado do diabo: procura evidências de que a entrada está errada
  3. DADOS      — confere a qualidade dos dados (candles recentes, sem buracos, spread, liquidez)
  4. RISCO      — auditor: stop técnico, alvo, risco/retorno, exposição, drawdown, volatilidade
  5. MASTER CHEF— decide APROVADA, REJEITADA ou AGUARDAR (divergência = segunda rodada)

Tudo calculado com dados reais do momento. Onde não há dado confiável (macroeconomia,
manipulação), o relatório diz isso em vez de inventar."""
import time

from indicadores import atr, ema, rsi

RR_MIN = 1.2            # risco/retorno mínimo (já com as taxas)
RR_MIN_APRENDIZADO = 1.2  # no modo aprendizado (demo), aceita a partir de 1,2
STOP_MIN_PCT = 0.4      # stop nunca mais perto que 0,4% (ruído + taxas)
STOP_MAX_PCT = 2.5      # nem mais longe que 2,5%
SPREAD_MAX = {"BTCUSDT": 0.0006}  # 0,06% no BTC; memes até 0,2%
SPREAD_MEME = 0.0015    # memes: spread até 0,15%
VOL_ANORMAL = 2.8       # ATR atual mais de 2,8x o normal = volatilidade anormal
FEE = 0.0005


def pivos(c, lado=3):
    """Topos e fundos (fractais): máximas/mínimas que são as maiores/menores de lado a lado."""
    topos, fundos = [], []
    for i in range(lado, len(c) - lado):
        h, l = c[i]["h"], c[i]["l"]
        if all(h >= c[j]["h"] for j in range(i - lado, i + lado + 1)):
            topos.append((i, h))
        if all(l <= c[j]["l"] for j in range(i - lado, i + lado + 1)):
            fundos.append((i, l))
    return topos, fundos


def niveis(c15, preco):
    topos, fundos = pivos(c15[-200:])
    res = sorted([p for _, p in topos if p > preco])
    sup = sorted([p for _, p in fundos if p < preco], reverse=True)
    return (sup[0] if sup else None), (res[0] if res else None), topos, fundos


def estrutura(topos, fundos):
    """Alta = topos e fundos mais altos; queda = mais baixos; senão lateral."""
    if len(topos) < 2 or len(fundos) < 2:
        return "indefinida"
    t1, t2 = topos[-2][1], topos[-1][1]
    f1, f2 = fundos[-2][1], fundos[-1][1]
    if t2 > t1 and f2 > f1:
        return "alta"
    if t2 < t1 and f2 < f1:
        return "queda"
    return "lateral"


def _inv(x):
    return {"alta": "queda", "queda": "alta"}.get(x, x)


def avaliar(ctx):
    """ctx: lado, preco, c1, c5, c15 (gráficos REAIS, não espelhados), nota, pontos, bid, ask, moeda,
    btc_tend5 (tendência de 5 min do BTC), funding (taxa ou None), notional, margem, banca, pico,
    exposicao (margem em uso), mesmo_lado (abertas no mesmo lado), aguardando (bool: já está na 2ª rodada).
    Devolve o relatório completo com a decisão."""
    lado, preco = ctx["lado"], ctx["preco"]
    long = lado == "long"
    c1, c5, c15 = ctx["c1"], ctx["c5"], ctx["c15"]
    v = 1 if long else -1
    agora = time.time()
    rel = {"ativo": ctx["moeda"], "direcao": "COMPRA" if long else "VENDA", "preco": preco, "timeframe": "1m (contexto 5m/15m)"}

    # ---------------- 3. DADOS
    prob_dados = []
    if len(c1) < 220 or len(c5) < 60 or len(c15) < 60:
        prob_dados.append("histórico insuficiente")
    if c1 and agora - c1[-1]["T"] / 1000 > 150:
        prob_dados.append("candle de 1 min atrasado")
    if c1:
        gaps = sum(1 for a, b in zip(c1[-120:], c1[-119:]) if b["t"] - a["t"] > 61000)
        if gaps:
            prob_dados.append(f"{gaps} buraco(s) no gráfico")
    bid, ask = ctx.get("bid") or 0, ctx.get("ask") or 0
    spread = (ask - bid) / ((ask + bid) / 2) if bid and ask else None
    lim_spread = SPREAD_MAX.get(ctx["moeda"], SPREAD_MEME)
    if spread is None:
        prob_dados.append("sem preço de compra/venda")
    elif spread > lim_spread:
        prob_dados.append(f"spread alto ({spread * 100:.3f}%)")
    qv20 = sum(k.get("qv", k["v"] * k["c"]) for k in c1[-20:]) if c1 else 0
    if qv20 < 5_000:
        prob_dados.append(f"liquidez baixa (US$ {qv20 / 1000:.0f} mil em 20 min)")
    dados_ok = not prob_dados

    # ---------------- leitura técnica (gráficos reais)
    a5 = (atr(c5, 14)[-1] if len(c5) > 20 else None) or preco * 0.003
    a1 = atr(c1, 14)
    a1_atual = a1[-1] or a5 / 3
    base_atr = sorted(x for x in a1[-240:] if x)[len([x for x in a1[-240:] if x]) // 2] if any(a1[-240:]) else a1_atual
    vol_ratio = a1_atual / base_atr if base_atr else 1.0
    # estrutura (topos/fundos) no 15 min; suportes e resistências RELEVANTES no gráfico de 1 hora
    _, _, topos, fundos = niveis(c15, preco) if len(c15) > 20 else (None, None, [], [])
    est = estrutura(topos, fundos)
    c60 = ctx.get("c60") or []
    if len(c60) > 20:
        sup, res, _, _ = niveis(c60, preco)
    else:
        sup = res = None
    cl15 = [k["c"] for k in c15]
    t15 = "alta" if len(cl15) > 50 and ema(cl15, 20)[-1] > ema(cl15, 50)[-1] else "queda" if len(cl15) > 50 else "indefinida"
    r1 = rsi([k["c"] for k in c1], 14)[-1] or 50

    # ---------------- 1. TESE
    tese = {"nota": round(ctx["nota"], 1), "texto": ctx.get("tese", "")}
    favor = []
    p = ctx.get("pontos") or {}
    nomes = {"1m": "tendência 1 min", "5m": "tendência 5 min", "15m": "tendência 15 min", "fluxo": "fluxo agressor",
             "livro": "livro de ofertas", "volume": "volume", "rsi": "RSI saudável", "preco": "preço perto da média"}
    for k, n in nomes.items():
        if p.get(k, 0) >= 0.67:
            favor.append(n)
    if est == ("alta" if long else "queda"):
        favor.append(f"estrutura de {est} (topos e fundos)")

    # ---------------- 2. CONTRA (advogado do diabo)
    contra, peso = [], 0.0
    if t15 == ("queda" if long else "alta"):
        contra.append(f"tendência de 15 min é de {t15}"); peso += 0.25
    if est == ("queda" if long else "alta"):
        contra.append(f"estrutura de {est} contra a operação"); peso += 0.25
    nivel_perto = res if long else sup
    if nivel_perto and abs(nivel_perto - preco) < a5 * 0.8:
        contra.append(f"{'resistência' if long else 'suporte'} muito perto ({nivel_perto:.6g})"); peso += 0.3
    ult = c1[-1] if c1 else None
    if ult:
        corpo = abs(ult["c"] - ult["o"]) or 1e-12
        pavio_contra = (ult["h"] - max(ult["c"], ult["o"])) if long else (min(ult["c"], ult["o"]) - ult["l"])
        if pavio_contra > 2 * corpo and pavio_contra > a1_atual * 0.6:
            contra.append("pavio longo contra (possível armadilha/rejeição)"); peso += 0.2
        # rompimento falso: passou da máxima/mínima recente e fechou de volta
        janela = c1[-21:-1]
        if janela:
            hi, lo = max(k["h"] for k in janela), min(k["l"] for k in janela)
            if long and ult["h"] > hi and ult["c"] < hi:
                contra.append("rompimento falso da máxima (caça-liquidez)"); peso += 0.25
            if not long and ult["l"] < lo and ult["c"] > lo:
                contra.append("rompimento falso da mínima (caça-liquidez)"); peso += 0.25
    if (long and r1 > 75) or (not long and r1 < 25):
        contra.append(f"RSI esticado ({r1:.0f})"); peso += 0.15
    if ctx["moeda"] != "BTCUSDT" and ctx.get("btc_tend5") == ("queda" if long else "alta"):
        contra.append(f"BTC em {ctx['btc_tend5']} no 5 min (memes acompanham o BTC)"); peso += 0.2
    f = ctx.get("funding")
    if f is not None and ((long and f > 0.0005) or (not long and f < -0.0005)):
        contra.append(f"funding contra ({f * 100:.3f}% por período)"); peso += 0.1
    peso = min(1.0, peso)
    contra_verdito = "REPROVA" if peso >= 0.6 else "DÚVIDA" if peso >= 0.35 else "APROVA"

    # ---------------- 4. RISCO (stop técnico + alvo + R/R)
    if long:
        stop = preco - 1.2 * a5
        if sup and preco - sup < 2.5 * a5:
            stop = min(stop, sup - 0.25 * a5)
    else:
        stop = preco + 1.2 * a5
        if res and res - preco < 2.5 * a5:
            stop = max(stop, res + 0.25 * a5)
    dist = abs(preco - stop) / preco * 100
    dist = max(STOP_MIN_PCT, min(STOP_MAX_PCT, dist))
    stop = preco * (1 - v * dist / 100)
    alvo_rr = preco * (1 + v * dist / 100 * 1.6)              # alvo padrão: 1,6x o risco (fecha dentro de 30 min)
    alvo = alvo_rr
    if long and res and res < alvo_rr:
        alvo = res - 0.1 * a5                                   # realiza antes da resistência
    if not long and sup and sup > alvo_rr:
        alvo = sup + 0.1 * a5
    notional, margem = ctx["notional"], ctx["margem"]
    ganho = notional * abs(alvo / preco - 1) - notional * FEE * 2
    perda = notional * abs(1 - stop / preco) + notional * FEE * 2
    rr = ganho / perda if perda > 0 else 0
    risco_op = perda
    prob_risco = []
    if rr < RR_MIN:
        prob_risco.append(f"risco/retorno {rr:.2f} abaixo de {RR_MIN}")
    banca = ctx["banca"]
    livre = ctx.get("livre")  # demo livre: o agente pode arriscar (e estourar a banca) para aprender
    if not livre and risco_op > banca * 0.02:
        prob_risco.append(f"risco da operação US$ {risco_op:.2f} acima de 2% da banca")
    if not livre and ctx["exposicao"] + margem > banca * 0.7:
        prob_risco.append("exposição total acima de 70% da banca")
    if vol_ratio > VOL_ANORMAL:
        prob_risco.append(f"volatilidade anormal ({vol_ratio:.1f}x o normal)")
    dd = (ctx["pico"] - banca) / ctx["pico"] * 100 if ctx["pico"] else 0
    if not livre and dd > 15 and ctx["nota"] < 75:
        prob_risco.append(f"drawdown de {dd:.0f}%: só entra com nota 75+")
    if ctx["mesmo_lado"] >= 20:
        prob_risco.append(f"{ctx['mesmo_lado']} operações já abertas no mesmo lado (criptos andam juntas)")
    liq = margem / notional * 100 if notional else 100
    if dist > liq * 0.6:
        prob_risco.append("stop perto demais da liquidação")
    risco_ok = not prob_risco

    # ---------------- 7. qualidade (0-100): não é probabilidade de lucro
    q = 0.45 * ctx["nota"] + 20 * (1 - peso) + (10 if est == ("alta" if long else "queda") else 4 if est == "lateral" else 0) \
        + 10 * min(1.0, rr / 3) + (10 if dados_ok else 0) + (5 if risco_ok else 0)
    qualidade = round(max(0, min(100, q)), 1)

    # ---------------- 5. MASTER CHEF
    # travas de segurança nunca perdem o veto; o resto só veta se a auditoria provar que acerta ao reprovar
    vetos = ctx.get("vetos") or {}
    c60x = ctx.get("c60") or []
    cl60 = [k["c"] for k in c60x]
    t60 = ("alta" if ema(cl60, 20)[-1] > ema(cl60, 50)[-1] else "queda") if len(cl60) > 55 else "indefinida"
    if t60 == ("queda" if long else "alta"):
        prob_risco.append(f"contra a tendência de 1 h ({t60})")
    if a5 / preco * 100 < 0.12:
        prob_risco.append(f"mercado parado (ATR 5 min {a5 / preco * 100:.2f}%): alvo não sai em 30 min")
    risco_ok = not prob_risco
    duras = [x for x in prob_risco if x.startswith(("exposição", "stop perto", "contra a tendência de 1 h", "mercado parado"))] + \
            [f"risco/retorno {rr:.2f} abaixo de 1,0" for _ in [0] if rr < 1.0]
    leves = [x for x in prob_risco if x not in duras]
    veto_risco = vetos.get("risco", True)
    veto_contra = vetos.get("contra", True)
    consultivo = []
    if leves and not veto_risco:
        consultivo.append("Risco (sem veto: " + "; ".join(leves) + ")")
    if contra_verdito == "REPROVA" and not veto_contra:
        consultivo.append("Contra (sem veto)")
    if not dados_ok:
        decisao, motivo = "REJEITADA", "dados: " + "; ".join(prob_dados)
    elif duras:
        decisao, motivo = "REJEITADA", "risco: " + "; ".join(duras)
    elif leves and veto_risco:
        decisao, motivo = "REJEITADA", "risco: " + "; ".join(leves)
    elif contra_verdito == "REPROVA" and veto_contra:
        decisao, motivo = "REJEITADA", "a tese não sobreviveu às evidências contrárias"
    elif contra_verdito == "DÚVIDA" and veto_contra:
        if ctx.get("aguardando"):
            decisao, motivo = "APROVADA", "segunda rodada confirmou a tese"
        else:
            decisao, motivo = "AGUARDAR", "divergência: reavaliar no próximo candle"
    elif consultivo:
        decisao, motivo = "APROVADA", "aprovada: quem reprovou perdeu o veto na auditoria — " + "; ".join(consultivo)
    else:
        decisao, motivo = "APROVADA", "tese confirmada, dados íntegros e risco dentro dos limites"

    # modo aprendizado (só demo): entra mesmo com Contra/Risco contra, para aprender com o resultado REAL.
    # Continuam valendo as travas duras: dados quebrados, exposição, liquidação e R/R mínimo de aprendizado.
    aprendizado = False
    if ctx.get("aprendizado") and decisao != "APROVADA" and dados_ok:
        duras = [x for x in prob_risco if x.startswith(("exposição", "stop perto"))]
        rr_livre = (notional * abs(alvo_rr / preco - 1) - notional * FEE * 2) / perda if perda > 0 else 0
        if rr < RR_MIN_APRENDIZADO and rr_livre >= RR_MIN_APRENDIZADO:
            # alvo cortado por um nível muito perto: no aprendizado testa o alvo cheio para ver se o nível segura
            alvo, rr = alvo_rr, rr_livre
            ganho = notional * abs(alvo / preco - 1) - notional * FEE * 2
            contra.append("alvo cheio testado mesmo com nível perto (aprendizado)")
        if not duras and rr >= RR_MIN_APRENDIZADO:
            aprendizado = True
            quem = [n for n, ok in (("Contra", contra_verdito == "APROVA"), ("Risco", risco_ok)) if not ok]
            motivo = f"modo aprendizado: entra para aprender ({', '.join(quem) or 'divergência'} contra — antes seria {decisao})"
            decisao = "APROVADA"

    rel.update({
        "contexto": f"15 min em {t15}, estrutura {est}, volatilidade {vol_ratio:.1f}x o normal"
                    + (f", BTC 5 min em {ctx['btc_tend5']}" if ctx["moeda"] != "BTCUSDT" else ""),
        "tese": tese["texto"], "favoraveis": favor, "contrarias": contra,
        "nota_analise": tese["nota"], "qualidade": qualidade,
        "entrada": preco, "stop": stop, "alvo": alvo, "rr": round(rr, 2), "risco_usd": round(risco_op, 2),
        "ganho_usd": round(ganho, 2), "stop_pct": round(dist, 3),
        "suporte": sup, "resistencia": res,
        "votos": {"tese": "APROVA", "contra": contra_verdito, "dados": "APROVA" if dados_ok else "REPROVA",
                  "risco": "APROVA" if risco_ok else "REPROVA"},
        "problemas_dados": prob_dados, "problemas_risco": prob_risco,
        "auditoria": "aprovada" if dados_ok and risco_ok else "reprovada",
        "decisao": decisao, "motivo": motivo, "aprendizado": aprendizado, "alav": round(notional / margem) if margem else None,
        "limites": "Sem dado confiável de macroeconomia e de manipulação: avaliados só por aproximação (pavios, rompimentos falsos, funding).",
    })
    return rel
