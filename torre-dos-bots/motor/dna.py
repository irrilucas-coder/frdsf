"""Genes (DNA) das estratégias e estatísticas comuns."""
import random

import config

TF_SEC = {"10s": 10, "1m": 60, "3m": 180, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400}
DEPT_NAME = {"trend": "Tendência", "rev": "Reversão", "brk": "Rompimento", "hunt": "Caçadores de moedas novas", "meme": "Memes",
             "super": "Supertrend", "bbrsi": "Bollinger + RSI", "macd": "MACD", "stoch": "Estocástico",
             "leitura": "Leitura de mercado", "vwap": "VWAP", "donch": "Donchian", "pull": "Pullback nas médias"}


def stats(hist):
    sw = sl = w = 0.0
    for t in hist:
        if t["pnl"] > 0:
            sw += t["pnl"]; w += 1
        else:
            sl += -t["pnl"]
    n = len(hist)
    return {"n": n, "wr": w / n if n else 0.0, "pf": (sw / sl) if sl > 0 else (9.99 if sw > 0 else 0.0)}


def make_dna(dept):
    d = _make_dna(dept)
    if getattr(config, "TF_FIXO", None):
        d["tf"] = config.TF_FIXO
        if config.TF_FIXO == "10s":
            ajusta_10s(d)
    return d


def desfaz_10s(d):
    """Volta de velas de 10 s para 1 minuto: alvo e stop de volta ao tamanho normal."""
    for k in ("alvo", "stop", "be"):
        if d.get(k):
            d[k] = round(min(3.0, d[k] / 0.3), 3)
    d["hold"] = int(max(3, d.get("hold", 10) // 2))


def ajusta_10s(d):
    """Velas de 10 s mexem bem menos: alvo e stop menores, mais velas de prazo."""
    for k in ("alvo", "stop", "be"):
        if d.get(k):
            d[k] = round(max(0.06, d[k] * 0.3), 3)
    d["hold"] = int(min(60, d.get("hold", 10) * 2))


def _make_dna(dept):
    r, ri = random.uniform, random.randint
    if dept == "leitura":
        # análise de candles de 1 minuto: entradas e saídas rápidas
        d = {"tf": "1m", "hold": ri(3, 10), "ema_t": 50, "alvo": round(r(0.35, 1.0), 2), "stop": round(r(0.25, 0.7), 2),
             "janela": ri(6, 14), "limiar": ri(35, 65), "volx": round(r(1.0, 1.8), 1)}
        d["be"] = round(r(0.4, 0.7) * d["alvo"], 2)
        return d
    if dept in ("vwap", "donch", "pull"):
        d = {"tf": "1m", "hold": ri(5, 25), "ema_t": ri(50, 200), "alvo": round(r(0.5, 1.8), 2), "stop": round(r(0.4, 1.2), 2)}
        d["be"] = 0 if random.random() < 0.4 else round(r(0.35, 0.7) * d["alvo"], 2)
        if dept == "vwap":
            d.update(vw_per=ri(30, 120), vw_dev=round(r(1.0, 2.5), 2))
        elif dept == "donch":
            d.update(canal=ri(20, 60), volx=round(r(1.0, 2.0), 2))
        else:
            d.update(ef=ri(8, 13), em=ri(18, 26), el=ri(40, 60), rsi_min=ri(40, 52))
        return d
    if dept in ("super", "bbrsi", "macd", "stoch"):
        d = {"tf": random.choice(["1m", "3m", "3m", "5m", "5m", "15m"]), "hold": ri(4, 24), "ema_t": ri(50, 200),
             "alvo": round(r(0.6, 2.2), 2), "stop": round(r(0.4, 1.4), 2)}
        d["be"] = 0 if random.random() < 0.4 else round(r(0.35, 0.7) * d["alvo"], 2)
        if dept == "super":
            d.update(st_per=ri(7, 14), st_mult=round(r(1.8, 4.0), 1))
        elif dept == "bbrsi":
            d.update(bb_per=ri(15, 30), bb_dev=round(r(1.8, 2.6), 1), rsi_buy=ri(25, 40))
        elif dept == "macd":
            d.update(rapida=ri(8, 14), lenta=ri(20, 30), sinal=ri(7, 11))
        else:
            d.update(st_len=ri(10, 20), nivel=ri(10, 25))
        return d
    if dept == "meme":
        # entradas e saídas rápidas: gráfico curto, alvo e stop proporcionais à volatilidade das memes
        d = {"tf": random.choice(["1m", "3m", "3m", "5m", "5m", "15m"]), "hold": ri(3, 12), "ema_t": ri(30, 100),
             "alvo": round(r(1.5, 4.5), 2), "stop": round(r(1.0, 2.5), 2),
             "canal": ri(10, 30), "volx": round(r(2, 5), 1), "rsi_min": ri(55, 70)}
        d["be"] = 0 if random.random() < 0.3 else round(r(0.35, 0.7) * d["alvo"], 2)
        return d
    d = {"tf": random.choice(["1m", "3m", "3m", "5m", "5m", "15m", "15m", "1h"]),
         "hold": ri(8, 40), "ema_t": ri(50, 200)}
    if dept == "hunt":
        d.update(alvo=round(r(1.2, 4.0), 2), stop=round(r(0.6, 2.0), 2), volx=round(r(1.5, 4), 1), idade=ri(24, 72))
    else:
        d.update(alvo=round(r(0.8, 3.0), 2), stop=round(r(0.5, 1.8), 2))
    d["be"] = 0 if random.random() < 0.4 else round(r(0.35, 0.8) * d["alvo"], 2)
    if dept == "trend":
        d.update(emaR=ri(7, 15), emaL=ri(20, 60))
    elif dept == "rev":
        d.update(rsi=ri(7, 21), compra=ri(25, 40), venda=ri(60, 78))
    elif dept == "brk":
        d.update(canal=ri(20, 60), vol=round(r(1.3, 3), 1))
    return d


def mutate(dna):
    d = dict(dna)
    for k, v in d.items():
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v == 0:
            continue
        nv = v * (1 + random.gauss(0, 0.12))
        d[k] = max(2, round(nv)) if isinstance(v, int) else round(nv, 3)
    if "ef" in d:  # médias do pullback sempre em ordem: rápida < meio < lenta
        d["em"] = max(d["em"], d["ef"] + 3); d["el"] = max(d["el"], d["em"] + 8)
    if "emaR" in d and d["emaR"] >= d["emaL"]:
        d["emaL"] = d["emaR"] + 10
    d["ema_t"] = min(200, max(30, d["ema_t"]))
    if d.get("be") and d["be"] >= d["alvo"]:
        d["be"] = round(d["alvo"] * 0.6, 2)
    if getattr(config, "TF_FIXO", None):
        d["tf"] = config.TF_FIXO
    elif random.random() < 0.1:
        d["tf"] = random.choice(["1m", "3m", "5m", "15m", "1h"])
    return d
