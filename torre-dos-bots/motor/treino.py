"""Centro de treinamento: os bots são permanentes e se aperfeiçoam estudando o histórico real.

Cada SESSÃO DE ESTUDO é uma análise completa:
1. O bot roda a própria estratégia e várias variações dela (e, enquanto está em formação,
   algumas ideias novas) no histórico real de TODAS as moedas do seu departamento, respeitando o
   clima do mercado hora a hora, as taxas, o spread e o descanso entre operações.
2. Para cada versão, descobre em quais moedas ela funciona (especialização). A escolha das moedas
   usa só a parte de TREINO do histórico (os primeiros 70%).
3. A versão escolhida ainda passa pela PROVA FINAL (os últimos 30%, que não entram em nenhuma
   escolha). O bot só troca de versão se a nova for melhor no treino e não pior na prova.
4. O relatório guarda o resultado por moeda e por clima (alta, lateral, queda, agitado) e a nota da
   sessão, que forma a curva de aprendizado do bot.

O bot se FORMA (e pode operar) quando a versão escolhida cumpre as exigências no treino e fica
positiva na prova final. Se um bot formado piorar, ele volta ao treinamento. Ninguém é demitido.
"""
import time

import config
import regime
from dna import make_dna, mutate
from entrevista import _resumo, climas
from simulador import simular

CLIMAS = ("alta", "lateral", "queda", "agitado")


def clima_por_candle(c, serie):
    out, j = [], -1
    for k in c:
        while j + 1 < len(serie) and serie[j + 1][0] <= k["T"]:
            j += 1
        out.append(serie[j][1] if j >= 0 else "lateral")
    return out


def analise_completa(dept, dna, universo, hist, spreads, lado):
    """Resultado da estratégia em cada moeda: {moeda: (operações do treino, operações da prova)}.
    Com lado "ambos", junta as operações de long e de short."""
    if lado == "ambos":
        pm = {}
        for ld in ("long", "short"):
            for s, (a, b) in _analise(dept, dna, universo, hist, spreads, ld).items():
                x = pm.setdefault(s, ([], []))
                x[0].extend(a); x[1].extend(b)
        return pm
    return _analise(dept, dna, universo, hist, spreads, lado)


def _analise(dept, dna, universo, hist, spreads, lado):
    btc = climas(hist, "BTCUSDT")
    por_moeda = {}
    for s in universo:
        c = hist.get(s, dna["tf"])
        if len(c) < 260:
            continue
        corte = int(len(c) * config.INTERVIEW_SPLIT)
        serie = climas(hist, s)
        perm = regime.permitidos(dept, c, serie, btc, lado)
        cl = clima_por_candle(c, serie)
        tr, pv = [], []
        for t in simular(dept, dna, c, permitido=perm, spread=(spreads or {}).get(s, 0.0), lado=lado):
            t["clima"] = cl[t["i"]]
            t["lado"] = lado
            (tr if t["i"] < corte else pv).append(t)
        por_moeda[s] = (tr, pv)
    return por_moeda


def escolher_moedas(por_moeda):
    """Especialização: as moedas em que a estratégia deu lucro no TREINO (até MAX_ESPEC)."""
    boas = [(sum(t["pnl"] for t in tr), s) for s, (tr, _) in por_moeda.items() if len(tr) >= 2]
    boas = sorted((x for x in boas if x[0] > 0), reverse=True)[: config.MAX_ESPEC]
    if not boas and por_moeda:  # nenhuma deu lucro: fica com a menos ruim, para continuar estudando
        boas = [max((sum(t["pnl"] for t in tr), s) for s, (tr, _) in por_moeda.items())]
    return [s for _, s in boas]


def nota(por_moeda, moedas):
    tr = [t for s in moedas for t in por_moeda[s][0]]
    pv = [t for s in moedas for t in por_moeda[s][1]]
    pc = {}
    for cl in CLIMAS:
        ts = [t for t in tr + pv if t["clima"] == cl]
        if ts:
            pc[cl] = _resumo(ts)
    rt, rp = _resumo(tr), _resumo(pv)
    pontos = rt["pnl"] + 2 * min(rp["pnl"], 0)  # prova negativa pesa em dobro
    return pontos, rt, rp, pc


def aprovado(tr, pv):
    return (tr["n"] >= config.INTERVIEW_MIN_TRADES and tr["pf"] >= config.INTERVIEW_PF and tr["pnl"] > 0
            and pv["n"] >= config.INTERVIEW_TEST_MIN and pv["pnl"] > 0 and pv["pf"] >= 1.0)


def sessao(bot, universo, hist, spreads=None):
    """Uma sessão de estudo. Devolve (dna, moedas da especialidade, relatório)."""
    dept, lado, dna = bot["dept"], bot.get("lado", "long"), bot["dna"]
    cands = [dna] + [mutate(dna) for _ in range(config.TRAIN_MUTATIONS)]
    if not bot.get("formado"):
        cands += [make_dna(dept) for _ in range(config.TRAIN_FRESH)]
    atual = melhor = None
    por_moeda_atual = None
    for k, d in enumerate(cands):
        pm = analise_completa(dept, d, universo, hist, spreads, lado)
        moedas = escolher_moedas(pm)
        pontos, tr, pv, pc = nota(pm, moedas)
        rec = (pontos, d, moedas, tr, pv, pc, pm)
        if k == 0:
            atual, por_moeda_atual = rec, pm
        if melhor is None or pontos > melhor[0]:
            melhor = rec
    escolhido = atual
    if melhor is not atual and melhor[0] > atual[0] + 0.05 and melhor[4]["pnl"] >= min(atual[4]["pnl"], 0):
        escolhido = melhor
    pontos, d, moedas, tr, pv, pc, pm = escolhido
    rel = {
        "ts": time.time(), "sessao": bot.get("sessoes", 0) + 1, "nota": round(pontos, 3),
        "treino": tr, "prova": pv, "por_clima": pc, "candidatos": len(cands),
        "moedas": [s[:-4] for s in moedas],
        "por_moeda": {s[:-4]: round(sum(t["pnl"] for t in a + b), 3) for s, (a, b) in pm.items()},
        "mudou": {k: (dna.get(k), d[k]) for k in d if d[k] != dna.get(k)},
        "amostra": sorted([{"s": s[:-4], "t": t["t"], "pnl": round(t["pnl"], 3), "motivo": t["motivo"], "clima": t["clima"],
                            "lado": t.get("lado")} for s in moedas for t in pm[s][1]], key=lambda a: a["t"])[-12:],
        "formado": aprovado(tr, pv),
    }
    return d, moedas, rel
