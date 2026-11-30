"""Cliente mínimo da API pública da Binance (só leitura de mercado).

Usa apenas a biblioteca padrão do Python, para rodar no Termux sem instalar nada.
"""
import gzip
import json
import time
import urllib.error
import urllib.parse
import urllib.request

import config


class BinanceError(Exception):
    pass


_last_good = 0  # índice da base que funcionou por último


def get(path, params=None, timeout=15):
    """GET em /api/v3/...; tenta cada base de config.BASES até uma responder."""
    global _last_good
    qs = ("?" + urllib.parse.urlencode(params)) if params else ""
    order = list(range(_last_good, len(config.BASES))) + list(range(0, _last_good))
    last_err = None
    for i in order:
        url = config.BASES[i] + path + qs
        try:
            # pede a resposta comprimida: gasta bem menos internet (importante no 4G)
            req = urllib.request.Request(url, headers={"User-Agent": "walker-jhol/1.0", "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
                data = json.loads(raw.decode())
            _last_good = i
            return data
        except urllib.error.HTTPError as e:
            last_err = f"{url} -> HTTP {e.code}"
            if e.code == 429 or e.code == 418:  # limite de requisições: espera
                time.sleep(10)
        except Exception as e:  # rede, timeout, JSON
            last_err = f"{url} -> {e}"
    raise BinanceError(last_err)


def klines(symbol, interval, limit=100, start=None):
    p = {"symbol": symbol, "interval": interval, "limit": limit}
    if start is not None:
        p["startTime"] = int(start)
    rows = get("/api/v3/klines", p)
    return [
        {"t": r[0], "o": float(r[1]), "h": float(r[2]), "l": float(r[3]),
         "c": float(r[4]), "v": float(r[5]), "qv": float(r[7]), "T": r[6]}
        for r in rows
    ]


def tickers_24h():
    """Resumo de 24h de todos os pares (versão MINI, mais leve)."""
    return get("/api/v3/ticker/24hr", {"type": "MINI"}, timeout=30)


def book_tickers(symbols=None):
    """Melhor compra/venda. Sem `symbols`, de todos os pares; com a lista, só desses (bem mais leve)."""
    params = {"symbols": json.dumps(sorted(symbols), separators=(",", ":"))} if symbols else None
    return {d["symbol"]: (float(d["bidPrice"]), float(d["askPrice"]))
            for d in get("/api/v3/ticker/bookTicker", params, timeout=30)}


def first_candle_time(symbol):
    """Horário (ms) do primeiro candle diário, usado como data de listagem."""
    rows = get("/api/v3/klines", {"symbol": symbol, "interval": "1d", "limit": 1, "startTime": 0})
    return rows[0][0] if rows else None
