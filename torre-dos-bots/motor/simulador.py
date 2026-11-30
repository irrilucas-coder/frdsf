"""Simulação de operações sobre candles históricos (usada no backtest e na entrevista).

Mesmas regras do motor ao vivo:
- entrada no fechamento do candle do sinal;
- stop de lucro e stop loss fixos; se os dois forem tocados no mesmo candle, conta o stop loss;
- breakeven: quando o preço sobe `be`%, o stop loss passa para o preço de entrada mais as taxas
  (vale a partir do candle seguinte);
- saída por tempo depois de `hold` candles e saída antecipada da Reversão;
- 0,1% de taxa em cada lado e derrapagem no stop loss.
"""
import config
from estrategias import saidas_antecipadas, sinais

AQUECIMENTO = 210  # candles ignorados no começo, até as médias ficarem prontas


def preco_breakeven(entrada):
    return entrada * (1 + 2 * config.FEE + 0.0005)


def simular(dept, dna, c, valor=8.0):
    sig = sinais(dept, c, dna)
    cedo = saidas_antecipadas(dept, c, dna)
    trades = []
    n = len(c)
    i = AQUECIMENTO
    while i < n - 1:
        if not sig[i]:
            i += 1
            continue
        entrada = c[i]["c"]
        tp = entrada * (1 + dna["alvo"] / 100)
        sl = entrada * (1 - dna["stop"] / 100)
        gatilho = entrada * (1 + dna["be"] / 100) if dna.get("be") else None
        saida, motivo, j = None, None, i + 1
        while j < n:
            k = c[j]
            if k["l"] <= sl:
                saida, motivo = sl * (1 - config.SLIPPAGE), "stop loss"
            elif k["h"] >= tp:
                saida, motivo = tp, "stop de lucro"
            elif j - i >= dna["hold"]:
                saida, motivo = k["c"] * (1 - config.SLIPPAGE), "tempo"
            elif cedo[j]:
                saida, motivo = k["c"] * (1 - config.SLIPPAGE), "sinal de saída"
            elif gatilho and k["h"] >= gatilho:
                sl = max(sl, preco_breakeven(entrada))
            if saida:
                break
            j += 1
        if saida is None:
            break
        qtd = valor / entrada
        trades.append({"i": i, "t": c[i]["t"], "motivo": motivo,
                       "pnl": qtd * saida * (1 - config.FEE) - valor * (1 + config.FEE)})
        i = j + 1
    return trades
