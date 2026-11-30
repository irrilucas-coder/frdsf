"""Backtest com dados reais da Binance: mede o centro de treinamento de forma honesta.

Uso:
    python backtest.py                 # 4 sessões de estudo por bot, 7 dias de trabalho
    python backtest.py --sessoes 6 --dias 7

Como funciona:
1. Volta `--dias` dias no tempo. Com o histórico só até ali, os 20 bots estudam `--sessoes`
   sessões cada um, exatamente como no centro de treinamento do motor.
2. Os que se formaram trabalham nos dias seguintes, que nenhum deles viu, só nas moedas da sua
   especialidade e só no clima certo.
3. Mostra a curva de aprendizado média da turma e o resultado desse trabalho.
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
import treino  # noqa: E402
from dna import DEPT_NAME, make_dna, stats  # noqa: E402
from simulador import simular  # noqa: E402

LADO = {"long": "compra", "short": "venda"}
VAGAS = ([("trend", "long")] * 3 + [("rev", "long")] * 3 + [("brk", "long")] * 2 + [("hunt", "long")] * 2
         + [("meme", "long")] * 2 + [("trend", "short")] * 3 + [("rev", "short")] * 2 + [("brk", "short")] * 2
         + [("meme", "short")] * 1)


def linha(nome, trades):
    st = stats(trades)
    tot = sum(t["pnl"] for t in trades)
    print(f"{nome:36} {st['n']:>5} {st['wr']*100:>6.0f}% {st['pf']:>5.2f} {tot:>+9.2f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dias", type=int, default=7)
    ap.add_argument("--sessoes", type=int, default=4)
    ap.add_argument("--semente", type=int, default=7)
    a = ap.parse_args()
    random.seed(a.semente)

    majors, novas, memes, tabela = radar.atualizar({})
    spreads = {r["s"]: r["spr"] for r in tabela}
    n = config.TRAIN_COINS
    universo = {"trend": majors[:n], "rev": majors[:n], "brk": majors[:n],
                "hunt": novas[:n] if len(novas) >= 2 else majors[:n], "meme": memes[:n]}

    agora = int(time.time() * 1000)
    corte = agora - a.dias * 86400 * 1000
    passado = entrevista.Historico(fim_ms=corte)   # o que os bots podiam estudar
    tudo = entrevista.Historico()                   # tudo até agora, para o período de trabalho

    print(f"Principais: {', '.join(s[:-4] for s in universo['trend'])}")
    print(f"Memes: {', '.join(s[:-4] for s in universo['meme'])}")
    print(f"Estudando {a.sessoes} sessões por bot no histórico até {a.dias} dias atrás…", flush=True)

    bots, curvas = [], [[] for _ in range(a.sessoes)]
    for i, (dept, lado) in enumerate(VAGAS):
        b = {"name": f"Bot-{i+1:02d}", "dept": dept, "lado": lado, "dna": make_dna(dept), "sessoes": 0, "formado": False}
        for k in range(a.sessoes):
            dna, moedas, rel = treino.sessao(b, universo[dept], passado, spreads)
            b.update(dna=dna, sessoes=k + 1, moedas=moedas, rel=rel)
            curvas[k].append(rel["nota"])
            if rel["formado"]:
                b["formado"] = True
        r = b["rel"]
        status = "FORMADO" if b["formado"] else "em treino"
        print(f"  {b['name']} {DEPT_NAME[dept]:26} {LADO[lado]:6} {status:9} nota {r['nota']:+6.2f} · "
              f"prova {r['prova']['n']} op. PF {r['prova']['pf']:.2f} · especialidade {', '.join(r['moedas']) or '–'}", flush=True)
        bots.append(b)

    print("\nCurva de aprendizado média da turma (nota por sessão):")
    print("  " + "  ".join(f"S{k+1}: {sum(c)/len(c):+.2f}" for k, c in enumerate(curvas)))

    formados = [b for b in bots if b["formado"]]
    print(f"\nFormados: {len(formados)} de {len(bots)}")
    print(f"\nTrabalho real dos formados nos {a.dias} dias seguintes (dados que nenhum bot viu):\n")
    print(f"{'Bot':36} {'Op.':>5} {'Acerto':>7} {'PF':>5} {'Resultado':>9}")
    todos = []
    btc = entrevista.climas(tudo, "BTCUSDT")
    for b in formados:
        t_bot = []
        for s in b["moedas"]:
            c = tudo.get(s, b["dna"]["tf"])
            perm = regime.permitidos(b["dept"], c, entrevista.climas(tudo, s), btc, b["lado"])
            t_bot += [t for t in simular(b["dept"], b["dna"], c, permitido=perm, spread=spreads.get(s, 0), lado=b["lado"])
                      if t["t"] >= corte]
        linha(f"{b['name']} {DEPT_NAME[b['dept']][:14]} {LADO[b['lado']]}", t_bot)
        todos += t_bot
    if formados:
        linha("EMPRESA", todos)
    print("\nValores em US$, entradas de $8, com taxas, spread e funding. Resultado passado não garante o futuro.")


if __name__ == "__main__":
    main()
