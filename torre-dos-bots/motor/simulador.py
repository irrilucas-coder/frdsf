"""Simulação de operações sobre candles históricos (usada no backtest e na entrevista).

Mesmas regras do motor ao vivo:
- entrada no fechamento do candle do sinal;
- stop de lucro e stop loss fixos; se os dois forem tocados no mesmo candle, conta o stop loss;
- breakeven: quando o preço sobe `be`%, o stop loss passa para o preço de entrada mais as taxas
  (vale a partir do candle seguinte);
- saída por tempo depois de `hold` candles e saída antecipada da Reversão;
- `permitido` (opcional): só entra quando o clima do mercado deixava o departamento operar;
- descanso depois de cada operação (maior depois de uma perda);
- compra (long) ou venda (short, simulando Futuros 1x com taxa de 0,05% por lado e funding);
- 0,1% de taxa em cada lado na compra, derrapagem no stop loss e o custo do spread da moeda
  (compra pelo preço de venda e sai a mercado pelo preço de compra; o alvo é ordem limitada).
"""
import config
from estrategias import saidas_antecipadas, sinais

AQUECIMENTO = 210  # candles ignorados no começo, até as médias ficarem prontas


def preco_breakeven(entrada, lado="long"):
    if lado == "short":
        return entrada * (1 - 2 * config.SHORT_FEE - 0.0005)
    return entrada * (1 + 2 * config.FEE + 0.0005)


def resultado(lado, entrada, saida, valor, horas=0.0):
    """Resultado líquido em US$ de uma operação, com taxas (e funding na venda)."""
    if lado == "short":
        bruto = valor * (entrada - saida) / entrada
        taxas = valor * config.SHORT_FEE + valor * saida / entrada * config.SHORT_FEE
        return bruto - taxas - valor * config.FUNDING_8H * (horas / 8)
    qtd = valor / entrada
    return qtd * saida * (1 - config.FEE) - valor * (1 + config.FEE)


def simular(dept, dna, c, valor=8.0, permitido=None, spread=0.0, lado="long"):
    sig = sinais(dept, c, dna, lado)
    if permitido:
        sig = [a and b for a, b in zip(sig, permitido)]
    cedo = saidas_antecipadas(dept, c, dna, lado)
    trades = []
    n = len(c)
    meio = spread / 200  # metade do spread, em fração
    v = 1 if lado == "long" else -1  # direção: +1 compra, -1 venda
    tf_h = (c[1]["t"] - c[0]["t"]) / 3.6e6 if n > 1 else 0
    i = AQUECIMENTO
    while i < n - 1:
        if not sig[i]:
            i += 1
            continue
        entrada = c[i]["c"] * (1 + v * meio)
        tp = entrada * (1 + v * dna["alvo"] / 100)
        sl = entrada * (1 - v * dna["stop"] / 100)
        gatilho = entrada * (1 + v * dna["be"] / 100) if dna.get("be") else None
        saida, motivo, j = None, None, i + 1
        while j < n:
            k = c[j]
            pior, melhor = (k["l"], k["h"]) if lado == "long" else (k["h"], k["l"])
            if (pior - sl) * v <= 0:
                saida, motivo = sl * (1 - v * (config.SLIPPAGE + meio)), "stop loss"
            elif (melhor - tp) * v >= 0:
                saida, motivo = tp, "stop de lucro"
            elif j - i >= dna["hold"]:
                saida, motivo = k["c"] * (1 - v * (config.SLIPPAGE + meio)), "tempo"
            elif cedo[j]:
                saida, motivo = k["c"] * (1 - v * (config.SLIPPAGE + meio)), "sinal de saída"
            elif gatilho and (melhor - gatilho) * v >= 0:
                be = preco_breakeven(entrada, lado)
                sl = max(sl, be) if lado == "long" else min(sl, be)
            if saida:
                break
            j += 1
        if saida is None:
            break
        pnl = resultado(lado, entrada, saida, valor, (j - i) * tf_h)
        trades.append({"i": i, "t": c[i]["t"], "motivo": motivo, "pnl": pnl})
        i = j + 1 + (config.REST_CANDLES if pnl > 0 else config.REST_CANDLES_LOSS)  # descanso, como no motor
    return trades
