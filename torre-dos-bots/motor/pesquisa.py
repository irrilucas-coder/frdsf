"""Pesquisa de mercado do Master Chef: só dados reais e úteis para operar as moedas da empresa.

Para cada moeda: preço e variação (1 h e 24 h), tendência em 15 min / 1 h / 4 h, volatilidade
(ATR) comparada com o normal, volume da última hora comparado com a média, suporte e resistência
relevantes (gráfico de 1 h) com a distância em %, funding (MEXC) e correlação com o BTC.
Junta com o que a nossa base de dados mostra das últimas 6 h (o que está dando lucro) e tira um
viés objetivo (compra, venda ou neutro). Nada inventado: sem dado, o campo fica vazio."""
import time

import db
from comite import niveis
from indicadores import atr, ema

PALAVRAS_MERCADO = ("fed", "juros", "taxa de juros", "inflação", "cpi", "pce", "payroll", "etf", "sec ", "powell",
                    "fomc", "recess", "tarifa", "liquidaç", "halving", "regulament")


def _tend(c, r, l):
    cl = [k["c"] for k in c]
    if len(cl) < l + 5:
        return None
    a, b = ema(cl, r)[-1], ema(cl, l)[-1]
    return "alta" if cl[-1] > a > b else "queda" if cl[-1] < a < b else "lateral"


def _var(c, n):
    return (c[-1]["c"] / c[-1 - n]["c"] - 1) * 100 if len(c) > n else None


def _correl(a, b):
    n = min(len(a), len(b))
    if n < 20:
        return None
    ra = [a[i]["c"] / a[i - 1]["c"] - 1 for i in range(len(a) - n + 1, len(a))]
    rb = [b[i]["c"] / b[i - 1]["c"] - 1 for i in range(len(b) - n + 1, len(b))]
    ma, mb = sum(ra) / len(ra), sum(rb) / len(rb)
    cov = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    va = sum((x - ma) ** 2 for x in ra) ** 0.5
    vb = sum((y - mb) ** 2 for y in rb) ** 0.5
    return cov / (va * vb) if va and vb else None


def relevante(titulo, moedas):
    """Manchete útil: cita uma das nossas moedas ou um assunto que mexe com o mercado inteiro."""
    t = " " + titulo.lower() + " "
    nomes = {"BTC": ("bitcoin", " btc"), "DOGE": ("dogecoin", " doge"), "WIF": ("dogwifhat", " wif "),
             "TRUMP": ("$trump", "memecoin trump", "trump coin", "official trump"), "ETH": ("ethereum", " eth "),
             "SOL": ("solana", " sol "), "PEPE": (" pepe",)}
    for m in moedas:
        if any(k in t for k in nomes.get(m, (" " + m.lower() + " ",))):
            return True
    return any(k in t for k in PALAVRAS_MERCADO)


def estudo(emp):
    agora = time.time()
    moedas = emp.moedas()
    fi = emp.funding.info() if hasattr(emp, "funding") else {}
    taxas = {x["moeda"]: x for x in (fi.get("lista") or [])}
    try:
        btc1h = emp.candles("BTCUSDT", "1h")
    except Exception:
        btc1h = []
    # o que está dando lucro nas últimas 6 h (base de dados)
    t6 = db.consulta("SELECT moeda, lado, dept, pnl FROM trades WHERE ts_fecha >= ?", (agora - 6 * 3600,))
    out = []
    for s in moedas:
        try:
            c15, c60, c4h = emp.candles(s, "15m"), emp.candles(s, "1h"), emp.candles(s, "4h")
        except Exception:
            continue
        if len(c60) < 30:
            continue
        preco = c60[-1]["c"]
        a = atr(c60, 14)
        base_atr = sorted(x for x in a[-120:] if x)
        normal = base_atr[len(base_atr) // 2] if base_atr else None
        vol_x = (a[-1] / normal) if a[-1] and normal else None
        vm = sum(k["v"] for k in c60[-25:-1]) / 24 if len(c60) > 25 else None
        sup, res, _, _ = niveis(c60, preco)
        tends = {"15m": _tend(c15, 20, 50), "1h": _tend(c60, 20, 50), "4h": _tend(c4h, 20, 50)}
        altas = sum(1 for v in tends.values() if v == "alta")
        quedas = sum(1 for v in tends.values() if v == "queda")
        vies = "compra" if altas >= 2 and quedas == 0 else "venda" if quedas >= 2 and altas == 0 else "neutro"
        base = s.replace("1000", "")[:-4]
        f = taxas.get(base)
        tr = [t for t in t6 if t["moeda"] == s]
        lados = {}
        for t in tr:
            x = lados.setdefault(t["lado"], [0, 0.0])
            x[0] += 1; x[1] += t["pnl"]
        out.append({
            "moeda": base, "preco": preco, "var1h": _var(c60, 1), "var24h": _var(c60, 24),
            "tendencia": tends, "vies": vies,
            "volatilidade_x": round(vol_x, 2) if vol_x else None, "atr_pct": round(a[-1] / preco * 100, 3) if a[-1] else None,
            "volume_x": round(c60[-1]["v"] / vm, 2) if vm else None,
            "suporte": sup, "dist_sup": round((preco - sup) / preco * 100, 2) if sup else None,
            "resistencia": res, "dist_res": round((res - preco) / preco * 100, 2) if res else None,
            "funding": f["rate"] if f else None, "funding_anual": f["anual"] if f else None,
            "correl_btc": round(_correl(c60[-49:], btc1h[-49:]), 2) if s != "BTCUSDT" and btc1h else None,
            "nossos_6h": {"n": len(tr), "pnl": round(sum(t["pnl"] for t in tr), 2),
                          "por_lado": {k: {"n": v[0], "pnl": round(v[1], 2)} for k, v in lados.items()}},
        })
    # conclusões objetivas para a equipe
    conc = []
    for p in out:
        tt = p["tendencia"]
        txt = f"{p['moeda']}: {'sem viés' if p['vies'] == 'neutro' else 'viés de ' + p['vies']} (15m {tt['15m'] or '?'}, 1h {tt['1h'] or '?'}, 4h {tt['4h'] or '?'})"
        if p["volatilidade_x"] is not None:
            txt += f", volatilidade {p['volatilidade_x']}x o normal"
        if p["dist_res"] is not None and p["dist_res"] < 0.8:
            txt += f", resistência a {p['dist_res']}%"
        if p["dist_sup"] is not None and p["dist_sup"] < 0.8:
            txt += f", suporte a {p['dist_sup']}%"
        if p["funding_anual"] is not None and abs(p["funding_anual"]) > 30:
            txt += f", funding {p['funding_anual']:+.0f}% ao ano"
        n6 = p["nossos_6h"]
        if n6["n"] >= 3:
            txt += f" · nós: {n6['n']} op. em 6 h, {n6['pnl']:+.2f}"
        conc.append(txt)
    return {"ts": agora, "moedas": out, "conclusoes": conc}
