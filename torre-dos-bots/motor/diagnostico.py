"""Diagnóstico: por que estamos errando, quem está no vermelho e por quê, e o que os do verde
fazem diferente. Usa a base de dados (operações fechadas) + as operações abertas agora
(com o resultado em aberto), porque no modo "só fecha no lucro" o prejuízo fica nas abertas.

Também cria REGRAS APRENDIDAS: uma combinação (estratégia + lado + tendência de 5 min) que
comprovadamente dá prejuízo fica bloqueada por algumas horas."""
import time

import config
import db
from simulador import resultado

MIN_AMOSTRA = 12          # operações mínimas para uma regra valer
BLOQUEIO_HORAS = 6


def _abertas(emp):
    out = []
    for b in emp.s["bots"]:
        for p in emp.posicoes(b):
            lado = p.get("lado", "long")
            bid, ask = emp.book.get(p["s"], (0, 0))
            px = (bid if lado == "long" else ask) or p["entry"]
            ctx = p.get("ctx") or {}
            out.append({"bot": b["name"], "bot_id": b["id"], "dept": b["dept"], "lado": lado, "aberta": True,
                        "pnl": resultado(lado, p["entry"], px, p["amount"], (time.time() - p["ts"]) / 3600),
                        "nota": ctx.get("nota"), "tend_5m": ctx.get("tend_5m"), "ts_abre": p["ts"],
                        "dur": time.time() - p["ts"], "mae": p.get("mae", 0)})
    return out


def _resumo(lista):
    n = len(lista)
    if not n:
        return {"n": 0, "wr": 0, "pnl": 0, "media": 0}
    w = sum(1 for t in lista if t["pnl"] > 0)
    pnl = sum(t["pnl"] for t in lista)
    return {"n": n, "wr": round(w / n, 3), "pnl": round(pnl, 2), "media": round(pnl / n, 3)}


def _a_favor(t):
    tend = t.get("tend_5m")
    if not tend:
        return "sem dado"
    if tend == "neutra":
        return "neutra"
    return "a favor" if (tend == "alta") == (t["lado"] == "long") else "contra"


def _faixa_nota(nt):
    if nt is None:
        return "sem análise"
    return "< 56" if nt < 56 else "56–62" if nt < 62 else "62–70" if nt < 70 else "70+"


def calcula(emp, horas=24):
    desde = time.time() - horas * 3600
    fechadas = db.consulta("SELECT * FROM trades WHERE ts_fecha >= ?", (desde,))
    abertas = _abertas(emp)
    todas = fechadas + abertas

    def grupo(chave):
        g = {}
        for t in todas:
            g.setdefault(chave(t), []).append(t)
        return sorted(({"grupo": k, **_resumo(v)} for k, v in g.items()), key=lambda x: x["pnl"])

    d = {"ts": time.time(), "horas": horas,
         "fechadas": _resumo(fechadas), "abertas": _resumo(abertas), "total": _resumo(todas),
         "liquidacoes": sum(1 for t in fechadas if t.get("motivo") == "liquidação"),
         "por_estrategia": grupo(lambda t: config_nome(t["dept"])),
         "por_lado": grupo(lambda t: "compra" if t["lado"] == "long" else "venda"),
         "por_tendencia": grupo(_a_favor),
         "por_nota": grupo(lambda t: _faixa_nota(t.get("nota"))),
         "por_hora": grupo(lambda t: time.strftime("%Hh", time.localtime(t.get("ts_abre") or 0)))}
    d["bots"] = diagnostico_bots(emp, todas)
    d["licoes"] = conclusoes(d)
    return d


def config_nome(dept):
    from dna import DEPT_NAME
    return DEPT_NAME.get(dept, dept)


def diagnostico_bots(emp, todas):
    """Por que cada bot está no vermelho ou no verde."""
    por = {}
    for t in todas:
        por.setdefault(t["bot_id"], []).append(t)
    out = []
    for b in emp.s["bots"]:
        ts = por.get(b["id"], [])
        r = _resumo(ts)
        motivos = []
        if ts:
            ruins = [t for t in ts if t["pnl"] < 0]
            if ruins:
                contra = sum(1 for t in ruins if _a_favor(t) == "contra")
                baixas = sum(1 for t in ruins if (t.get("nota") or 100) < 56)
                presas = [t for t in ruins if t.get("aberta")]
                liq = sum(1 for t in ruins if t.get("motivo") == "liquidação")
                if contra >= max(1, len(ruins) * 0.5):
                    motivos.append(f"{contra} de {len(ruins)} perdas entraram contra a tendência de 5 min")
                if baixas:
                    motivos.append(f"{baixas} perdas com análise fraca (nota < 56)")
                if presas:
                    pior = min(presas, key=lambda t: t["pnl"])
                    motivos.append(f"{len(presas)} operação(ões) presa(s) no vermelho; a pior está em {pior['pnl']:+.2f} há "
                                   f"{int(pior['dur'] // 60)} min ({'venda' if pior['lado'] == 'short' else 'compra'})")
                if liq:
                    motivos.append(f"{liq} liquidação(ões): perdeu a margem inteira")
            if r["pnl"] > 0:
                fav = sum(1 for t in ts if _a_favor(t) == "a favor")
                motivos.append(f"no verde: {fav} de {len(ts)} entradas a favor da tendência, acerto {r['wr'] * 100:.0f}%")
        out.append({"id": b["id"], "bot": b["name"], "dept": b["dept"], **r, "motivos": motivos})
    return sorted(out, key=lambda x: x["pnl"])


def conclusoes(d):
    """Frases objetivas tiradas dos números (só quando há amostra suficiente)."""
    out = []
    for nome, chave in (("tendência de 5 min", "por_tendencia"), ("nota da análise", "por_nota"), ("lado", "por_lado"),
                        ("estratégia", "por_estrategia")):
        g = [x for x in d[chave] if x["n"] >= 8]
        if len(g) >= 2:
            pior, melhor = g[0], g[-1]
            if pior["pnl"] < 0 <= melhor["pnl"] or pior["media"] < melhor["media"] - 0.1:
                out.append(f"Por {nome}: '{melhor['grupo']}' rende {melhor['media']:+.2f} por operação "
                           f"({melhor['n']} op.) e '{pior['grupo']}' rende {pior['media']:+.2f} ({pior['n']} op.)")
    return out


def regras(emp, horas=48):
    """Bloqueia combinações (estratégia + lado + tendência de 5 min) que comprovadamente perdem."""
    desde = time.time() - horas * 3600
    todas = db.consulta("SELECT dept, lado, tend_5m, pnl FROM trades WHERE ts_fecha >= ?", (desde,)) + _abertas(emp)
    g = {}
    for t in todas:
        g.setdefault((t["dept"], t["lado"], t.get("tend_5m") or "neutra"), []).append(t["pnl"])
    agora = time.time()
    bloq = {k: v for k, v in (emp.s.get("bloqueios") or {}).items() if v["ate"] > agora}
    novas = []
    for (dept, lado, tend), pnls in g.items():
        if len(pnls) < MIN_AMOSTRA:
            continue
        wr = sum(1 for x in pnls if x > 0) / len(pnls)
        tot = sum(pnls)
        chave = f"{dept}|{lado}|{tend}"
        if tot < 0 and wr < 0.5 and chave not in bloq:
            bloq[chave] = {"ate": agora + BLOQUEIO_HORAS * 3600, "n": len(pnls), "pnl": round(tot, 2), "wr": round(wr, 2)}
            novas.append(f"{config_nome(dept)} · {'compra' if lado == 'long' else 'venda'} com 5 min em {tend}: "
                         f"{len(pnls)} op., {tot:+.2f}, acerto {wr * 100:.0f}% → bloqueado por {BLOQUEIO_HORAS} h")
    emp.s["bloqueios"] = bloq
    return novas


def bloqueado(emp, dept, lado, tend):
    v = (emp.s.get("bloqueios") or {}).get(f"{dept}|{lado}|{tend}")
    return bool(v and v["ate"] > time.time())
