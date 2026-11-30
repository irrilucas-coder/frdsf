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
FUT_BASES = ["https://fapi.binance.com"]
MERCADO = "spot"  # vira "futuros" se os dados de Futuros estiverem liberados na região do servidor


def usar_futuros():
    """Tenta os dados de Futuros (perpétuos USDⓈ-M). Se a região bloquear, fica no Spot."""
    global MERCADO
    try:
        get("/fapi/v1/ping", timeout=10)
        MERCADO = "futuros"
    except BinanceError:
        MERCADO = "spot"
    return MERCADO


def get(path, params=None, timeout=15):
    """GET na API pública; /fapi/... vai para Futuros, o resto para o Spot."""
    global _last_good
    qs = ("?" + urllib.parse.urlencode(params)) if params else ""
    bases = FUT_BASES if path.startswith("/fapi") else config.BASES
    order = [0] if path.startswith("/fapi") else list(range(_last_good, len(bases))) + list(range(0, _last_good))
    last_err = None
    for i in order:
        url = bases[i] + path + qs
        try:
            # pede a resposta comprimida: gasta bem menos internet (importante no 4G)
            req = urllib.request.Request(url, headers={"User-Agent": "walker-jhol/1.0", "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
                data = json.loads(raw.decode())
            if not path.startswith("/fapi"):
                _last_good = i
            return data
        except urllib.error.HTTPError as e:
            last_err = f"{url} -> HTTP {e.code}"
            if e.code == 429 or e.code == 418:  # limite de requisições: espera
                time.sleep(10)
        except Exception as e:  # rede, timeout, JSON
            last_err = f"{url} -> {e}"
    raise BinanceError(last_err)


def _klines_1s(symbol, start, fim):
    out = []
    while start < fim:
        rows = get("/api/v3/klines", {"symbol": symbol, "interval": "1s", "limit": 1000, "startTime": int(start)})
        if not rows:
            break
        out += rows
        start = rows[-1][0] + 1000
        if len(rows) < 1000:
            break
    return out


def klines_10s(symbol, limit=100, start=None):
    """Velas de 10 segundos: a Binance não tem esse tempo gráfico, então junta 10 velas de 1 s (Spot)."""
    agora = int(time.time() * 1000)
    ini = (int(start) if start is not None else agora - (limit + 1) * 10000) // 10000 * 10000
    fim = min(agora, ini + (limit + 1) * 10000)
    velas = {}
    for r in _klines_1s(symbol, ini, fim):
        b = r[0] // 10000 * 10000
        k = velas.get(b)
        o, h, l, c, v, qv, tb = float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[5]), float(r[7]), float(r[9])
        if k is None:
            velas[b] = {"t": b, "o": o, "h": h, "l": l, "c": c, "v": v, "qv": qv, "T": b + 9999, "tb": tb}
        else:
            k["h"] = max(k["h"], h); k["l"] = min(k["l"], l); k["c"] = c
            k["v"] += v; k["qv"] += qv; k["tb"] += tb
    return [velas[b] for b in sorted(velas)][:limit]


def klines(symbol, interval, limit=100, start=None):
    if interval == "10s":
        return klines_10s(symbol, limit, start)
    p = {"symbol": symbol, "interval": interval, "limit": limit}
    if start is not None:
        p["startTime"] = int(start)
    rows = get("/fapi/v1/klines" if MERCADO == "futuros" else "/api/v3/klines", p)
    return [
        {"t": r[0], "o": float(r[1]), "h": float(r[2]), "l": float(r[3]),
         "c": float(r[4]), "v": float(r[5]), "qv": float(r[7]), "T": r[6],
         "tb": float(r[9]) if len(r) > 9 else float(r[5]) / 2}  # tb = volume de quem comprou a mercado
        for r in rows
    ]


def tickers_24h():
    """Resumo de 24h de todos os pares (versão MINI, mais leve)."""
    if MERCADO == "futuros":
        return [d for d in get("/fapi/v1/ticker/24hr", timeout=30) if "_" not in d["symbol"]]
    return get("/api/v3/ticker/24hr", {"type": "MINI"}, timeout=30)


def book_ticker(symbol):
    """Melhor compra/venda de UMA moeda (bem leve, dá para pedir a cada segundo)."""
    d = get("/fapi/v1/ticker/bookTicker" if MERCADO == "futuros" else "/api/v3/ticker/bookTicker", {"symbol": symbol}, timeout=5)
    return float(d["bidPrice"]), float(d["askPrice"])


def book_tickers(symbols=None):
    """Melhor compra/venda. Sem `symbols`, de todos os pares; com a lista, só desses (bem mais leve)."""
    if MERCADO == "futuros":
        todos = {d["symbol"]: (float(d["bidPrice"]), float(d["askPrice"])) for d in get("/fapi/v1/ticker/bookTicker", timeout=30)}
        return {s: todos[s] for s in symbols if s in todos} if symbols else todos
    params = {"symbols": json.dumps(sorted(symbols), separators=(",", ":"))} if symbols else None
    return {d["symbol"]: (float(d["bidPrice"]), float(d["askPrice"]))
            for d in get("/api/v3/ticker/bookTicker", params, timeout=30)}


def first_candle_time(symbol):
    """Horário (ms) do primeiro candle diário, usado como data de listagem."""
    rows = get("/fapi/v1/klines" if MERCADO == "futuros" else "/api/v3/klines",
               {"symbol": symbol, "interval": "1d", "limit": 1, "startTime": 0})
    return rows[0][0] if rows else None


def livro(symbol, limite=20):
    """Livro de ofertas: devolve (valor em ordens de compra, valor em ordens de venda) nos primeiros níveis."""
    path = "/fapi/v1/depth" if MERCADO == "futuros" else "/api/v3/depth"
    d = get(path, {"symbol": symbol, "limit": limite}, timeout=10)
    compra = sum(float(p) * float(q) for p, q in d.get("bids", []))
    venda = sum(float(p) * float(q) for p, q in d.get("asks", []))
    return compra, venda
