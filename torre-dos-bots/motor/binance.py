"""Cliente mínimo das APIs públicas de mercado (só leitura).

Fonte principal: MEXC (config.FONTE = "mexc"), pela API Spot v3 da MEXC. Se a MEXC falhar,
usa a Binance só como reserva, para os robôs não ficarem sem preço (o painel mostra a fonte).
Usa apenas a biblioteca padrão do Python.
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
FONTE = getattr(config, "FONTE", "binance")
MEXC = "https://api.mexc.com"
FONTE_ATUAL = "MEXC" if FONTE == "mexc" else "Binance"
MEXC_INTERVALO = {"1m": "1m", "5m": "5m", "15m": "15m", "30m": "30m", "1h": "60m", "4h": "4h", "1d": "1d"}


def _url(url, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": "walker-jhol/1.0", "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
        return json.loads(raw.decode())


def mexc(path, params=None, timeout=15):
    """GET na API Spot v3 da MEXC."""
    global FONTE_ATUAL
    qs = ("?" + urllib.parse.urlencode(params)) if params else ""
    try:
        d = _url(MEXC + path + qs, timeout)
    except urllib.error.HTTPError as e:
        raise BinanceError(f"MEXC {path} -> HTTP {e.code}")
    except Exception as e:
        raise BinanceError(f"MEXC {path} -> {e}")
    if isinstance(d, dict) and d.get("code") not in (None, 0, 200) and "msg" in d:
        raise BinanceError(f"MEXC {path} -> {d.get('msg')}")
    FONTE_ATUAL = "MEXC"
    return d


_mexc_pausa = 0.0  # se a MEXC falhar, espera 1 minuto antes de tentar de novo (não trava os robôs)


def _com_reserva(f_mexc, f_binance):
    """Tenta a MEXC; se falhar, usa a Binance como reserva (e marca a fonte)."""
    global FONTE_ATUAL, _mexc_pausa
    if FONTE == "mexc" and time.time() >= _mexc_pausa:
        try:
            return f_mexc()
        except BinanceError:
            _mexc_pausa = time.time() + 60
            FONTE_ATUAL = "Binance (reserva: MEXC falhou)"
    return f_binance()
FUT_BASES = ["https://fapi.binance.com"]
MERCADO = "spot"  # vira "futuros" se os dados de Futuros estiverem liberados na região do servidor


def usar_futuros():
    """Tenta os dados de Futuros (perpétuos USDⓈ-M). Se a região bloquear, fica no Spot."""
    global MERCADO
    if FONTE == "mexc":  # dados do Spot da MEXC; as operações são simuladas como futuros
        MERCADO = "spot"
        return MERCADO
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


def _linhas(rows):
    return [
        {"t": int(r[0]), "o": float(r[1]), "h": float(r[2]), "l": float(r[3]),
         "c": float(r[4]), "v": float(r[5]), "qv": float(r[7]) if len(r) > 7 else float(r[5]) * float(r[4]), "T": int(r[6]),
         "tb": float(r[9]) if len(r) > 9 else float(r[5]) / 2}  # a MEXC não informa o volume agressor: fica neutro (50%)
        for r in rows
    ]


def klines(symbol, interval, limit=100, start=None):
    if interval == "10s":
        return klines_10s(symbol, limit, start)

    def _m():
        p = {"symbol": symbol, "interval": MEXC_INTERVALO.get(interval, interval), "limit": min(limit, 1000)}
        if start is not None:
            p["startTime"] = int(start)
        return _linhas(mexc("/api/v3/klines", p))
    return _com_reserva(_m, lambda: _klines_binance(symbol, interval, limit, start))


def _klines_binance(symbol, interval, limit=100, start=None):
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
    """Resumo de 24h de todos os pares."""
    def _m():
        out = []
        for d in mexc("/api/v3/ticker/24hr", timeout=30):
            pc = float(d.get("priceChangePercent") or 0)
            if abs(pc) < 1 and d.get("priceChange") and d.get("openPrice") and float(d["openPrice"]):
                pc = float(d["priceChange"]) / float(d["openPrice"]) * 100  # a MEXC pode mandar em fração
            out.append({**d, "priceChangePercent": pc, "openPrice": d.get("openPrice"), "lastPrice": d.get("lastPrice"),
                        "quoteVolume": d.get("quoteVolume")})
        return out
    return _com_reserva(_m, _tickers_binance)


def _tickers_binance():
    if MERCADO == "futuros":
        return [d for d in get("/fapi/v1/ticker/24hr", timeout=30) if "_" not in d["symbol"]]
    return get("/api/v3/ticker/24hr", {"type": "MINI"}, timeout=30)


def book_ticker(symbol):
    """Melhor compra/venda de UMA moeda (bem leve, dá para pedir a cada segundo)."""
    def _m():
        d = mexc("/api/v3/ticker/bookTicker", {"symbol": symbol}, timeout=5)
        return float(d["bidPrice"]), float(d["askPrice"])
    return _com_reserva(_m, lambda: _book_ticker_binance(symbol))


def _book_ticker_binance(symbol):
    d = get("/fapi/v1/ticker/bookTicker" if MERCADO == "futuros" else "/api/v3/ticker/bookTicker", {"symbol": symbol}, timeout=5)
    return float(d["bidPrice"]), float(d["askPrice"])


def book_tickers(symbols=None):
    """Melhor compra/venda. Sem `symbols`, de todos os pares; com a lista, só desses (bem mais leve)."""
    if FONTE == "mexc" and time.time() >= _mexc_pausa:
        try:
            if not symbols:
                return {d["symbol"]: (float(d["bidPrice"]), float(d["askPrice"])) for d in mexc("/api/v3/ticker/bookTicker", timeout=30)}
            todos = {d["symbol"]: (float(d["bidPrice"]), float(d["askPrice"]))
                     for d in mexc("/api/v3/ticker/bookTicker", timeout=30) if d.get("symbol") in symbols}
            falta = [s for s in symbols if s not in todos]
            if falta:  # ex.: USDTBRL (só para mostrar o saldo em reais) vem da reserva
                try:
                    todos.update(_book_tickers_binance(falta))
                except BinanceError:
                    pass
            return todos
        except BinanceError:
            global FONTE_ATUAL
            FONTE_ATUAL = "Binance (reserva: MEXC falhou)"
    return _book_tickers_binance(symbols)


def _book_tickers_binance(symbols=None):
    if MERCADO == "futuros":
        todos = {d["symbol"]: (float(d["bidPrice"]), float(d["askPrice"])) for d in get("/fapi/v1/ticker/bookTicker", timeout=30)}
        return {s: todos[s] for s in symbols if s in todos} if symbols else todos
    params = {"symbols": json.dumps(sorted(symbols), separators=(",", ":"))} if symbols else None
    try:
        return {d["symbol"]: (float(d["bidPrice"]), float(d["askPrice"]))
                for d in get("/api/v3/ticker/bookTicker", params, timeout=30)}
    except BinanceError:
        if not symbols:
            raise
        # alguma moeda da lista não existe mais: busca todas e filtra (não trava o motor)
        todos = {d["symbol"]: (float(d["bidPrice"]), float(d["askPrice"])) for d in get("/api/v3/ticker/bookTicker", timeout=30)}
        return {x: todos[x] for x in symbols if x in todos}


def first_candle_time(symbol):
    """Horário (ms) do primeiro candle diário, usado como data de listagem."""
    if FONTE == "mexc":
        try:
            rows = mexc("/api/v3/klines", {"symbol": symbol, "interval": "1d", "limit": 1, "startTime": 1500000000000})
            if rows:
                return int(rows[0][0])
        except BinanceError:
            pass
    rows = get("/fapi/v1/klines" if MERCADO == "futuros" else "/api/v3/klines",
               {"symbol": symbol, "interval": "1d", "limit": 1, "startTime": 0})
    return rows[0][0] if rows else None


def livro(symbol, limite=20):
    """Livro de ofertas: devolve (valor em ordens de compra, valor em ordens de venda) nos primeiros níveis."""
    path = "/fapi/v1/depth" if MERCADO == "futuros" else "/api/v3/depth"
    d = _com_reserva(lambda: mexc("/api/v3/depth", {"symbol": symbol, "limit": limite}, timeout=10),
                     lambda: get(path, {"symbol": symbol, "limit": limite}, timeout=10))
    compra = sum(float(p) * float(q) for p, q in d.get("bids", []))
    venda = sum(float(p) * float(q) for p, q in d.get("asks", []))
    return compra, venda
