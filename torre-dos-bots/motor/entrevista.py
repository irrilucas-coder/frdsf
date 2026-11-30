"""Entrevista de emprego: só contrata bot que provou resultado no histórico real.

Como funciona, para cada vaga:
1. Gera vários candidatos (DNAs). Se a vaga for de reposição, metade são "filhos"
   de um dos melhores bots da empresa, com pequenas mutações.
2. Cada candidato opera no histórico real da Binance das moedas do seu departamento.
3. O histórico é dividido em duas partes:
   - TREINO (os primeiros 70%): o candidato precisa de operações suficientes,
     profit factor mínimo e resultado positivo;
   - PROVA FINAL (os últimos 30%, que não entram na escolha): o escolhido também
     precisa ficar positivo aqui. Isso evita contratar quem só "decorou" o passado.
4. Se ninguém passar, a vaga continua aberta e a empresa tenta de novo mais tarde.
"""
import time

import binance
import config
from dna import TF_SEC, make_dna, mutate, stats
import regime
from simulador import simular


def baixar(sym, tf, dias, fim_ms=None):
    fim = fim_ms or int(time.time() * 1000)
    ini = fim - dias * 86400 * 1000
    out = []
    while ini < fim:
        rows = binance.klines(sym, tf, 1000, start=ini)
        if not rows:
            break
        out += rows
        ini = rows[-1]["t"] + TF_SEC[tf] * 1000
        if len(rows) < 1000:
            break
    return [k for k in out if k["T"] < fim]


class Historico:
    """Guarda o histórico baixado para não repetir downloads a cada entrevista."""

    def __init__(self, fim_ms=None):
        self.c = {}
        self.fim_ms = fim_ms  # para testes: histórico só até essa data

    def get(self, sym, tf):
        e = self.c.get((sym, tf))
        if not e or (self.fim_ms is None and time.time() - e[0] > config.HIST_REFRESH):
            e = (time.time(), baixar(sym, tf, config.HIST_DAYS[tf], self.fim_ms))
            self.c[(sym, tf)] = e
        return e[1]


def _resumo(trades):
    st = stats(trades)
    return {"n": st["n"], "wr": round(st["wr"], 3), "pf": round(st["pf"], 2),
            "pnl": round(sum(t["pnl"] for t in trades), 3)}


def climas(hist, sym):
    """Série de clima hora a hora, guardada junto com o histórico."""
    key = ("clima", sym)
    c1h = hist.get(sym, "1h")
    e = hist.c.get(key)
    if not e or e[0] != len(c1h) or e[1] != (c1h[-1]["T"] if c1h else 0):
        e = (len(c1h), c1h[-1]["T"] if c1h else 0, regime.serie(c1h))
        hist.c[key] = e
    return e[2]


def lados(lado):
    return ["long", "short"] if lado == "ambos" else [lado]


def avaliar(dept, dna, universo, hist, spreads=None, lado="long"):
    if lado == "ambos":
        tr, pv = [], []
        for ld in lados(lado):
            a, b = _avaliar_trades(dept, dna, universo, hist, spreads, ld)
            tr += a; pv += b
        return _resumo(tr), _resumo(pv)
    a, b = _avaliar_trades(dept, dna, universo, hist, spreads, lado)
    return _resumo(a), _resumo(b)


def _avaliar_trades(dept, dna, universo, hist, spreads, lado):
    treino, prova = [], []
    btc = climas(hist, "BTCUSDT")
    for s in universo:
        c = hist.get(s, dna["tf"])
        if len(c) < 260:
            continue
        corte = int(len(c) * config.INTERVIEW_SPLIT)
        perm = regime.permitidos(dept, c, climas(hist, s), btc, lado)
        spr = (spreads or {}).get(s, 0.0)
        for t in simular(dept, dna, c, permitido=perm, spread=spr, lado=lado):
            (treino if t["i"] < corte else prova).append(t)
    return treino, prova


def entrevistar(dept, universo, hist, parent=None, n=None, spreads=None, lado="long"):
    """Devolve (dna, relatório) do contratado, ou (None, relatório) se ninguém passar."""
    n = n or config.INTERVIEW_CANDIDATES
    cands = [mutate(parent["dna"]) if parent and k < n // 2 else make_dna(dept) for k in range(n)]
    avaliados = []
    for dna in cands:
        tr, pv = avaliar(dept, dna, universo, hist, spreads, lado)
        avaliados.append((dna, tr, pv))
    passou_treino = [a for a in avaliados if a[1]["n"] >= config.INTERVIEW_MIN_TRADES
                     and a[1]["pf"] >= config.INTERVIEW_PF and a[1]["pnl"] > 0]
    passou_treino.sort(key=lambda a: -a[1]["pnl"])
    rel = {"candidatos": n, "passaram_treino": len(passou_treino), "moedas": [s[:-4] for s in universo],
           "ts": time.time()}
    for dna, tr, pv in passou_treino[:5]:
        if pv["n"] >= config.INTERVIEW_TEST_MIN and pv["pnl"] > 0 and pv["pf"] >= 1.0:
            rel.update(treino=tr, prova=pv)
            return dna, rel
    if avaliados:
        melhor = max(avaliados, key=lambda a: a[1]["pnl"])
        rel.update(treino=melhor[1], prova=melhor[2])
    return None, rel


def curso(dept, dna, universo, hist, spreads=None, atual=None, lado="long"):
    """Curso de atualização: testa pequenas variações do DNA do bot no histórico recente.
    Devolve (novo_dna, relatório) se alguma variação for claramente melhor, ou (None, None).

    Só aceita a variação se ela ganhar pelo menos LEARN_GAIN vezes mais no treino, não for pior
    na prova final e cumprir as mesmas exigências da entrevista. Assim o bot aprende aos poucos,
    sem trocar de estratégia por causa de sorte."""
    tr0, pv0 = atual or avaliar(dept, dna, universo, hist, spreads, lado)
    melhor = None
    for _ in range(config.LEARN_TRIES):
        cand = mutate(dna)
        tr, pv = avaliar(dept, cand, universo, hist, spreads, lado)
        if (tr["n"] >= config.INTERVIEW_MIN_TRADES and tr["pf"] >= config.INTERVIEW_PF and tr["pnl"] > 0
                and tr["pnl"] >= max(tr0["pnl"] * config.LEARN_GAIN, tr0["pnl"] + 0.05)
                and pv["pnl"] >= pv0["pnl"] and pv["n"] >= config.INTERVIEW_TEST_MIN):
            if not melhor or tr["pnl"] > melhor[1]["pnl"]:
                melhor = (cand, tr, pv)
    if not melhor:
        return None, None
    cand, tr, pv = melhor
    mudou = {k: (dna[k], cand[k]) for k in cand if cand[k] != dna.get(k)}
    return cand, {"ts": time.time(), "mudou": mudou, "antes": {"treino": tr0, "prova": pv0},
                  "depois": {"treino": tr, "prova": pv}}
