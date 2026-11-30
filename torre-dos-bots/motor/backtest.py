"""Backtest: testa as estratégias dos departamentos no histórico real da Binance.

Uso:
    python backtest.py                  # 7 dias, 6 moedas principais, 12 DNAs por departamento
    python backtest.py --dias 14 --dnas 20 --moedas BTCUSDT,ETHUSDT,SOLUSDT

Mesmas regras do motor: só compra, entrada no fechamento do candle do sinal,
stop de lucro e stop loss fixos, saída por tempo, 0,1% de taxa em cada lado.
Se o stop loss e o stop de lucro forem tocados no mesmo candle, conta o stop loss.
"""
import argparse
import os
import random
import sys
import time

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.getcwd())

import binance  # noqa: E402
import config  # noqa: E402
from empresa import DEPT_NAME, TF_SEC, make_dna, stats  # noqa: E402
from estrategias import SINAL, saida_antecipada  # noqa: E402

JANELA = 130  # candles que o motor usa para calcular os sinais


def historico(sym, tf, dias):
    fim = int(time.time() * 1000)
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


def simular(dept, dna, c, valor=8.0):
    trades = []
    i = JANELA
    while i < len(c) - 1:
        janela = c[i - JANELA + 1: i + 1]
        if not SINAL[dept](janela, dna):
            i += 1
            continue
        entrada = c[i]["c"]
        tp, sl = entrada * (1 + dna["alvo"] / 100), entrada * (1 - dna["stop"] / 100)
        saida, j = None, i + 1
        while j < len(c) and saida is None:
            k = c[j]
            if k["l"] <= sl:
                saida = sl * (1 - config.SLIPPAGE)
            elif k["h"] >= tp:
                saida = tp
            elif j - i >= config.MAX_HOLD_CANDLES:
                saida = k["c"] * (1 - config.SLIPPAGE)
            elif saida_antecipada(dept, c[j - JANELA + 1: j + 1], dna):
                saida = k["c"] * (1 - config.SLIPPAGE)
            j += 1
        if saida is None:
            break
        qtd = valor / entrada
        trades.append({"pnl": qtd * saida * (1 - config.FEE) - valor * (1 + config.FEE)})
        i = j
    return trades


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dias", type=int, default=7)
    ap.add_argument("--dnas", type=int, default=12)
    ap.add_argument("--moedas", default="BTCUSDT,ETHUSDT,SOLUSDT,XRPUSDT,BNBUSDT,DOGEUSDT")
    ap.add_argument("--semente", type=int, default=7)
    a = ap.parse_args()
    random.seed(a.semente)
    moedas = a.moedas.split(",")

    print(f"Baixando {a.dias} dias de candles reais de {len(moedas)} moedas…", flush=True)
    dados = {(s, tf): historico(s, tf, a.dias) for s in moedas for tf in ("5m", "15m")}

    print(f"\n{'Departamento':28} {'Op.':>5} {'Acerto':>7} {'PF':>5} {'Resultado':>10} {'Por op.':>8}  Melhor DNA")
    geral = []
    for dept in ("trend", "rev", "brk", "hunt"):
        todos, melhor = [], None
        for _ in range(a.dnas):
            dna = make_dna(dept)
            t = []
            for s in moedas:
                t += simular(dept, dna, dados[(s, dna["tf"])])
            todos += t
            if len(t) >= 5:
                r = sum(x["pnl"] for x in t)
                if not melhor or r > melhor[0]:
                    melhor = (r, len(t), dna)
        st = stats(todos)
        tot = sum(x["pnl"] for x in todos)
        geral += todos
        best = f"{melhor[0]:+.2f} em {melhor[1]} op. {melhor[2]}" if melhor else "–"
        print(f"{DEPT_NAME[dept]:28} {st['n']:>5} {st['wr']*100:>6.0f}% {st['pf']:>5.2f} {tot:>+10.2f} "
              f"{(tot/st['n'] if st['n'] else 0):>+8.3f}  {best}")
    st = stats(geral)
    tot = sum(x["pnl"] for x in geral)
    print(f"{'TODOS':28} {st['n']:>5} {st['wr']*100:>6.0f}% {st['pf']:>5.2f} {tot:>+10.2f}")
    print("\nValores em US$, com entradas de $8 e taxas de 0,1% em cada lado.")
    print("Lembre: resultado passado não garante o futuro. O backtest serve para descartar o que não funciona.")


if __name__ == "__main__":
    main()
