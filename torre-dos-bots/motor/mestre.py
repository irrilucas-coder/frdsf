"""O Mestre: o robô mais experiente da empresa.

A cada poucos minutos ele:
1. lê o mercado (clima, volatilidade, moedas que mais se movem) e escreve um resumo;
2. avalia cada bot pelas últimas operações ao vivo e dá uma nota de A a E;
3. quando encontra um erro, ensina e corrige na hora:
   - stops rápidos demais         -> alarga o stop;
   - muitas saídas por tempo      -> aproxima o alvo e dá mais tempo;
   - um lado (long/short) perdendo e o outro ganhando -> opera só o lado bom por um tempo;
   - 4 perdas seguidas            -> tira o bot da mesa por 15 minutos e manda reestudar;
   - nota D ou E                  -> ensina com a experiência do melhor colega do departamento.
Cada bot recebe no máximo uma lição a cada 30 minutos, para dar tempo de ver o efeito.
"""
import time

import noticias
from dna import stats

LICAO_A_CADA = 30 * 60
LADO_POR = 2 * 3600


def nota(st):
    if st["n"] < 4:
        return "–"
    pf = st["pf"]
    if pf >= 1.5 and st["n"] >= 8:
        return "A"
    if pf >= 1.1:
        return "B"
    if pf >= 0.9:
        return "C"
    if pf >= 0.6:
        return "D"
    return "E"


def _genes_numericos(d):
    return {k: v for k, v in d.items() if isinstance(v, (int, float)) and not isinstance(v, bool) and k not in ("ema_t",)}


def avalia(emp):
    """Roda uma rodada do Mestre. Devolve a lista de lições dadas."""
    agora = time.time()
    s = emp.s
    licoes = []
    bots = [b for b in s["bots"] if not b.get("training")]

    # ---------- avaliação de cada formado
    aval = {}
    for b in bots:
        h = b.get("hist", [])[-20:]
        st = stats(h)
        aval[b["id"]] = (st, nota(st))
        b["mestre"] = {"ts": agora, "nota": nota(st), "n": st["n"], "pf": round(st["pf"], 2), "wr": round(st["wr"], 2),
                       "licao": (b.get("mestre") or {}).get("licao")}

    # melhor colega de cada departamento (para a mentoria)
    melhor = {}
    for b in bots:
        st, nt = aval[b["id"]]
        if nt in ("A", "B") and (b["dept"] not in melhor or st["pf"] > aval[melhor[b["dept"]]["id"]][0]["pf"]):
            melhor[b["dept"]] = b

    for b in bots:
        st, nt = aval[b["id"]]
        h = b.get("hist", [])[-20:]
        if len(h) < 4 or agora - b.get("mestre_lic_at", 0) < LICAO_A_CADA or b.get("pos"):
            continue
        d = b["dna"]
        texto = None
        ultimas = h[-4:]
        stops_rapidos = [t for t in h if t.get("why") == "stop loss" and t.get("dur", 999) < 180]
        por_tempo = [t for t in h if t.get("why") == "tempo"]
        lados = {}
        for t in h:
            x = lados.setdefault(t.get("lado", "long"), [0, 0.0])
            x[0] += 1; x[1] += t["pnl"]

        if len(ultimas) == 4 and all(t["pnl"] <= 0 for t in ultimas):
            b["rest_until"] = agora + 15 * 60
            b["review_at"] = agora
            texto = "teve 4 perdas seguidas: saiu da mesa por 15 minutos e foi reestudar"
        elif len(h) >= 6 and len(stops_rapidos) / len(h) >= 0.5:
            antes = d["stop"]
            d["stop"] = round(min(2.5, d["stop"] * 1.15), 3)
            texto = f"estava sendo estopado rápido demais: stop de {antes}% para {d['stop']}%"
        elif len(h) >= 6 and len(por_tempo) / len(h) >= 0.5:
            antes = d["alvo"]
            d["alvo"] = round(max(0.06, d["alvo"] * 0.85), 3)
            d["hold"] = min(40, d.get("hold", 10) + 2)
            texto = f"muitas saídas por tempo: alvo de {antes}% para {d['alvo']}% e mais {2} candles de prazo"
        elif b.get("lado") == "ambos" and len(lados) == 2:
            (l1, (n1, p1)), (l2, (n2, p2)) = sorted(lados.items(), key=lambda kv: kv[1][1])
            if n1 >= 4 and p1 < 0 <= p2:
                b["lado_mestre"] = {"lado": l2, "ate": agora + LADO_POR}
                texto = (f"perde no {l1.upper()} ({n1} op., {p1:+.2f}) e ganha no {l2.upper()}: "
                         f"vai operar só {l2.upper()} pelas próximas 2 horas")
        if texto is None and nt in ("D", "E") and b["dept"] in melhor and melhor[b["dept"]] is not b:
            mb = melhor[b["dept"]]
            for k, v in _genes_numericos(mb["dna"]).items():
                if k in d and isinstance(d[k], (int, float)) and not isinstance(d[k], bool):
                    nv = d[k] + (v - d[k]) * 0.3
                    d[k] = round(nv) if isinstance(d[k], int) else round(nv, 2)
            texto = f"nota {nt}: aprendeu com a experiência de {mb['name']} (nota {aval[mb['id']][1]}), estratégia ajustada na direção da dele"
        if texto:
            b["mestre_lic_at"] = agora
            b["mestre"]["licao"] = texto
            licoes.append({"ts": agora, "bot": b["name"], "id": b["id"], "texto": texto})

    # ---------- leitura do mercado
    rows = [r for r in s.get("radar", []) if r.get("ok")]
    clima = s.get("climas", {}).get("BTCUSDT", ["lateral", {}])[0]
    if rows:
        mov = sorted(rows, key=lambda r: -abs(r["chg"]))[:3]
        subindo = sum(1 for r in rows if r["chg"] > 0)
        resumo = (f"Mercado em {clima}: {subindo} de {len(rows)} moedas no positivo em 24h. "
                  f"Mais agitadas: {', '.join(f'{r['base']} {r['chg']:+.1f}%' for r in mov)}.")
    else:
        resumo = f"Mercado em {clima}."
    notas = {}
    for b in bots:
        notas[aval[b["id"]][1]] = notas.get(aval[b["id"]][1], 0) + 1
    m = s.setdefault("mestre", {"licoes": []})
    m["ts"], m["resumo"], m["notas"] = agora, resumo, notas
    m["avaliados"] = len(bots)
    m["licoes"] = (m.get("licoes", []) + licoes)[-40:]
    # notícias: o Mestre busca o tempo todo e repassa as novas para a equipe
    noticias.iniciar()
    ult = noticias.ultimas(8)
    novas = [n for n in ult if n["ts"] > m.get("noticias_ts", 0)]
    if ult:
        m["noticias"] = ult
        m["noticias_ts"] = max(n["ts"] for n in ult)
    for n in reversed(novas[:3]):
        try:
            emp.news(f"Mestre repassa ({n['fonte']}): {n['titulo']}")
        except Exception:
            pass
    return licoes
