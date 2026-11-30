"""Backtest com dados reais da Binance.

Uso:
    python backtest.py                 # teste completo da entrevista (padrão)
    python backtest.py --dias 7        # quantos dias de "trabalho" depois das contratações
    python backtest.py --aleatorio     # testa DNAs aleatórios, sem entrevista (para comparar)

Teste completo da entrevista:
1. Volta no tempo `--dias` dias. Com o histórico só até ali, contrata a empresa
   inteira pela entrevista de emprego.
2. Os contratados "trabalham" nos dias seguintes, que nenhum deles viu.
3. Mostra o resultado desse trabalho. É o mais perto de "e se eu tivesse ligado
   o sistema semana passada".
"""
import argparse
import os
import random
import sys
import time

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.getcwd())

import config  # noqa: E402
import entrevista  # noqa: E402
import radar  # noqa: E402
import regime  # noqa: E402
from dna import DEPT_NAME, make_dna, stats  # noqa: E402
from simulador import simular  # noqa: E402

MAJORS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT", "TRXUSDT"]
# (departamento, lado): 12 vagas de compra e 8 de venda
DEPTS = ([("trend", "long")] * 3 + [("rev", "long")] * 3 + [("brk", "long")] * 2 + [("hunt", "long")] * 2
         + [("meme", "long")] * 2 + [("trend", "short")] * 3 + [("rev", "short")] * 2 + [("brk", "short")] * 2
         + [("meme", "short")] * 1)
LADO = {"long": "compra", "short": "venda"}


def linha(nome, trades, extra=""):
    st = stats(trades)
    tot = sum(t["pnl"] for t in trades)
    print(f"{nome:30} {st['n']:>5} {st['wr']*100:>6.0f}% {st['pf']:>5.2f} {tot:>+9.2f}  {extra}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dias", type=int, default=7)
    ap.add_argument("--aleatorio", action="store_true")
    ap.add_argument("--semente", type=int, default=7)
    a = ap.parse_args()
    random.seed(a.semente)

    try:
        _, novas, memes, tabela = radar.atualizar({})
    except Exception:
        novas, memes, tabela = [], [], []
    spreads = {r["s"]: r["spr"] for r in tabela}
    novas = novas[: config.N_INTERVIEW_COINS] or MAJORS
    memes = memes[: config.N_INTERVIEW_COINS] or ["DOGEUSDT"]
    universo = {d: (novas if d == "hunt" else memes if d == "meme" else MAJORS) for d in DEPT_NAME}

    agora = int(time.time() * 1000)
    corte = agora - a.dias * 86400 * 1000
    hist_passado = entrevista.Historico(fim_ms=corte)   # o que a empresa sabia na contratação
    hist_total = entrevista.Historico()                  # tudo até agora, para o período de trabalho

    print(f"Moedas principais: {', '.join(s[:-4] for s in MAJORS)}")
    print(f"Moedas novas (Caçadores): {', '.join(s[:-4] for s in universo['hunt'])}")
    print(f"Meme coins: {', '.join(f'{s[:-4]} (spread {spreads.get(s, 0):.2f}%)' for s in universo['meme'])}")
    print("Baixando histórico real da Binance…", flush=True)

    contratados, vagas = [], 0
    for i, (dept, lado) in enumerate(DEPTS):
        nome = f"{DEPT_NAME[dept]} · {LADO[lado]}"
        if a.aleatorio:
            dna, rel = make_dna(dept), None
        else:
            dna, rel = entrevista.entrevistar(dept, universo[dept], hist_passado, spreads=spreads, lado=lado)
        if dna is None:
            vagas += 1
            print(f"  vaga {i+1:2} ({nome}): ninguém passou ({rel['passaram_treino']} de {rel['candidatos']} passaram no treino)", flush=True)
            continue
        if rel:
            print(f"  vaga {i+1:2} ({nome}): contratado · treino PF {rel['treino']['pf']} em {rel['treino']['n']} op. · "
                  f"prova final PF {rel['prova']['pf']} em {rel['prova']['n']} op.", flush=True)
        contratados.append((dept, lado, dna))

    print(f"\nContratados: {len(contratados)} · vagas sem aprovado: {vagas}")
    print(f"\nTrabalho real nos {a.dias} dias seguintes (dados que nenhum bot viu na entrevista):\n")
    print(f"{'Departamento':30} {'Op.':>5} {'Acerto':>7} {'PF':>5} {'Resultado':>9}")
    por_dept, todos, por_bot = {}, [], []
    for dept, lado, dna in contratados:
        t_bot = []
        for s in universo[dept]:
            c = hist_total.get(s, dna["tf"])
            perm = regime.permitidos(dept, c, entrevista.climas(hist_total, s), entrevista.climas(hist_total, "BTCUSDT"), lado)
            t_bot += [t for t in simular(dept, dna, c, permitido=perm, spread=spreads.get(s, 0), lado=lado) if t["t"] >= corte]
        por_dept.setdefault(f"{DEPT_NAME[dept]} · {LADO[lado]}", []).extend(t_bot)
        todos += t_bot
        por_bot.append(sum(t["pnl"] for t in t_bot))
    for nome, trades in por_dept.items():
        linha(nome, trades)
    linha("EMPRESA", todos)
    if por_bot:
        pos = sum(1 for x in por_bot if x > 0)
        print(f"\nBots no positivo: {pos} de {len(por_bot)} · resultado médio por bot: {sum(por_bot)/len(por_bot):+.2f} "
              f"em {a.dias} dias ({sum(por_bot)/len(por_bot)/a.dias:+.3f} por dia)")
    print("\nValores em US$, entradas de $8, taxa de 0,1% em cada lado. Resultado passado não garante o futuro.")


if __name__ == "__main__":
    main()
