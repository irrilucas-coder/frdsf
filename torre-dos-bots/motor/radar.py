"""Radar: escolhe quais moedas os bots podem operar, com dados reais da Binance."""
import time

import binance
import config

LEVERAGED = ("UPUSDT", "DOWNUSDT", "BULLUSDT", "BEARUSDT")


def atualizar(ages):
    """Devolve (majors, novas, tabela). `ages` é um cache {símbolo: ms da listagem}."""
    now_ms = time.time() * 1000
    tick = binance.tickers_24h()
    book = binance.book_tickers()
    rows = []
    for d in tick:
        s = d["symbol"]
        if not s.endswith(config.QUOTE) or s.endswith(LEVERAGED):
            continue
        base = s[: -len(config.QUOTE)]
        if base in config.EXCLUDE_BASES:
            continue
        qv, last, op = float(d["quoteVolume"]), float(d["lastPrice"]), float(d["openPrice"])
        if last <= 0 or qv <= 0:
            continue
        if 0.97 <= last <= 1.03 and op and abs(last / op - 1) < 0.005:
            continue  # parece stablecoin: não tem volatilidade para operar
        bid, ask = book.get(s, (0, 0))
        spread = (ask - bid) / ask * 100 if ask else 99
        rows.append({"s": s, "base": base, "p": last, "chg": (last / op - 1) * 100 if op else 0,
                     "vol": qv, "spr": spread})

    rows.sort(key=lambda r: -r["vol"])
    top = rows[:70]
    for r in top:
        if r["s"] not in ages:
            try:
                ages[r["s"]] = binance.first_candle_time(r["s"])
            except binance.BinanceError:
                ages[r["s"]] = None
        t0 = ages.get(r["s"])
        r["age_h"] = (now_ms - t0) / 3.6e6 if t0 else None
        r["nova"] = r["age_h"] is not None and r["age_h"] < config.NEW_COIN_DAYS * 24
        why = ""
        if r["vol"] < config.MIN_QUOTE_VOLUME:
            why = "volume baixo"
        elif r["spr"] > config.MAX_SPREAD_PCT:
            why = "spread alto"
        elif r["age_h"] is None or r["age_h"] < config.MIN_AGE_HOURS:
            why = "listada há menos de 24h"
        elif abs(r["chg"]) > config.MAX_ABS_CHANGE_24H:
            why = "movimento extremo"
        r["ok"], r["why"] = not why, why

    ok = [r for r in top if r["ok"]]
    majors = [r["s"] for r in ok if not r["nova"]][: config.N_MAJORS]
    novas = [r["s"] for r in sorted((r for r in ok if r["nova"]), key=lambda r: -r["vol"])][: config.N_NOVAS]
    usadas = set(majors) | set(novas)
    tabela = [r for r in top if r["s"] in usadas] + [r for r in top if not r["ok"]][:6]
    return majors, novas, tabela
