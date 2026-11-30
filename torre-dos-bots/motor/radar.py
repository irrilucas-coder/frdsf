"""Radar: escolhe quais moedas os bots podem operar, com dados reais da Binance.

Três grupos:
- principais: moedas grandes e antigas, com muito volume;
- novas: listadas há menos de um ano (Caçadores de moedas novas);
- memes: meme coins conhecidas da Binance (departamento Memes), com regras próprias:
  volume mínimo menor, spread máximo um pouco maior e pelo menos 7 dias de listagem.
"""
import time

import binance
import config

LEVERAGED = ("UPUSDT", "DOWNUSDT", "BULLUSDT", "BEARUSDT")


def atualizar(ages):
    """Devolve (principais, novas, memes, tabela). `ages` é um cache {símbolo: ms da listagem}."""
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
        nome = base
        for pre in ("1000000", "1000", "1M"):
            if nome.startswith(pre) and len(nome) > len(pre) + 1:
                nome = nome[len(pre):]
                break
        rows.append({"s": s, "base": base, "p": last, "chg": (last / op - 1) * 100 if op else 0,
                     "vol": qv, "spr": spread, "meme": base in config.MEME_BASES or nome in config.MEME_BASES})

    rows.sort(key=lambda r: -r["vol"])
    top = rows[:160] + [r for r in rows[160:] if (r["meme"] and r["vol"] >= config.MEME_MIN_VOLUME / 3)]
    for r in top:
        if r["s"] not in ages:
            try:
                ages[r["s"]] = binance.first_candle_time(r["s"])
            except binance.BinanceError:
                ages[r["s"]] = None
        t0 = ages.get(r["s"])
        r["age_h"] = (now_ms - t0) / 3.6e6 if t0 else None
        r["nova"] = not r["meme"] and r["age_h"] is not None and r["age_h"] < config.NEW_COIN_DAYS * 24
        min_vol = config.MEME_MIN_VOLUME if r["meme"] else config.MIN_QUOTE_VOLUME
        max_spr = config.MEME_MAX_SPREAD if r["meme"] else config.MAX_SPREAD_PCT
        min_age = config.MEME_MIN_AGE_DAYS * 24 if r["meme"] else config.MIN_AGE_HOURS
        why = ""
        if r["vol"] < min_vol:
            why = "volume baixo"
        elif r["spr"] > max_spr:
            why = "spread alto"
        elif r["age_h"] is None or r["age_h"] < min_age:
            why = "listada há pouco tempo"
        elif abs(r["chg"]) > config.MAX_ABS_CHANGE_24H:
            why = "movimento extremo"
        r["ok"], r["why"] = not why, why

    ok = [r for r in top if r["ok"]]
    majors = [r["s"] for r in ok if not r["nova"] and not r["meme"]][: config.N_MAJORS]
    novas = [r["s"] for r in sorted((r for r in ok if r["nova"]), key=lambda r: -r["vol"])][: config.N_NOVAS]
    memes = [r["s"] for r in ok if r["meme"]][: config.N_MEMES]
    usadas = set(majors) | set(novas) | set(memes)
    bloqueadas = [r for r in top if not r["ok"] and (r["meme"] or r["vol"] >= config.MIN_QUOTE_VOLUME / 2)][:8]
    tabela = [r for r in top if r["s"] in usadas] + bloqueadas
    return majors, novas, memes, tabela
