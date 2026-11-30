"""Genes (DNA) das estratégias e estatísticas comuns."""
import random

TF_SEC = {"5m": 300, "15m": 900, "1h": 3600}
DEPT_NAME = {"trend": "Tendência", "rev": "Reversão", "brk": "Rompimento", "hunt": "Caçadores de moedas novas"}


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
    r, ri = random.uniform, random.randint
    d = {"tf": random.choice(["5m", "15m", "15m", "1h", "1h"]),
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
        d[k] = max(2, round(nv)) if isinstance(v, int) else round(nv, 2)
    if "emaR" in d and d["emaR"] >= d["emaL"]:
        d["emaL"] = d["emaR"] + 10
    d["ema_t"] = min(200, max(30, d["ema_t"]))
    if d.get("be") and d["be"] >= d["alvo"]:
        d["be"] = round(d["alvo"] * 0.6, 2)
    if random.random() < 0.1:
        d["tf"] = random.choice(["5m", "15m", "1h"])
    return d
