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
VETO_MIN_AMOSTRA = 30     # reprovações conferidas antes de decidir se um analista mantém o veto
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


def auditar(emp, max_por_vez=40):
    """Auditoria dos agentes: confere no gráfico real o que teria acontecido com as oportunidades
    REJEITADAS (ou em AGUARDAR) depois de até 3 horas, e mede quem acerta ao aprovar ou reprovar."""
    import json as _json
    import binance
    agora = time.time()
    pend = db.consulta("SELECT id, ts, moeda, lado, stop, alvo FROM avaliacoes WHERE decisao != 'APROVADA' AND resolvido = 0 "
                       "AND ts < ? ORDER BY ts LIMIT ?", (agora - config.HOLD_MAX, max_por_vez))
    for a in pend:
        try:
            k = binance.klines(a["moeda"], "1m", int(config.HOLD_MAX // 60), start=a["ts"] * 1000)
        except Exception:
            continue
        res = "neutro"
        for x in k:
            if a["lado"] == "long":
                if x["l"] <= a["stop"]:
                    res = "teria perdido"; break
                if x["h"] >= a["alvo"]:
                    res = "teria ganhado"; break
            else:
                if x["h"] >= a["stop"]:
                    res = "teria perdido"; break
                if x["l"] <= a["alvo"]:
                    res = "teria ganhado"; break
        db.atualiza_avaliacao(a["id"], res, None)
    linhas = db.consulta("SELECT decisao, votos, resultado FROM avaliacoes WHERE resolvido = 1 AND ts > ?", (agora - 7 * 86400,))
    bom = lambda r: r in ("lucro", "teria ganhado")
    ruim = lambda r: r in ("prejuízo", "teria perdido")
    papeis = {}
    for l in linhas:
        if l["resultado"] == "neutro":
            continue
        votos = _json.loads(l["votos"] or "{}")
        for papel, v in votos.items():
            st = papeis.setdefault(papel, {"aprovou": 0, "aprovou_certo": 0, "reprovou": 0, "reprovou_certo": 0})
            if v == "APROVA":
                st["aprovou"] += 1; st["aprovou_certo"] += bom(l["resultado"])
            else:
                st["reprovou"] += 1; st["reprovou_certo"] += ruim(l["resultado"])
    ap = [l for l in linhas if l["decisao"] == "APROVADA"]
    rj = [l for l in linhas if l["decisao"] != "APROVADA" and l["resultado"] != "neutro"]
    emp.s["auditoria"] = {
        "ts": agora, "papeis": papeis,
        "aprovadas": {"n": len(ap), "lucro": sum(1 for l in ap if bom(l["resultado"]))},
        "rejeitadas": {"n": len(rj), "teriam_perdido": sum(1 for l in rj if ruim(l["resultado"]))},
        "nota": "Amostra pequena não prova capacidade: uma sequência de acertos pode ser sorte.",
    }
    # ---- quem tem direito a veto: as reprovações precisam ser melhores que o acaso
    validas = [l for l in linhas if l["resultado"] != "neutro"]
    base = (sum(1 for l in validas if ruim(l["resultado"])) / len(validas)) if validas else 0.5  # taxa de perda em geral
    vetos = {}
    for papel in ("contra", "risco"):
        st = papeis.get(papel, {"reprovou": 0, "reprovou_certo": 0})
        n = st["reprovou"]
        prec = st["reprovou_certo"] / n if n else None
        if n < VETO_MIN_AMOSTRA:
            veto, txt = True, f"com veto (amostra pequena: {n} de {VETO_MIN_AMOSTRA} reprovações conferidas)"
        elif prec <= base + 0.03:
            veto, txt = False, f"PERDEU o veto: das que barrou, {prec * 100:.0f}% teriam perdido, igual ou pior que o acaso ({base * 100:.0f}%)"
        else:
            veto, txt = True, f"mantém o veto: das que barrou, {prec * 100:.0f}% teriam perdido (acaso: {base * 100:.0f}%)"
        vetos[papel] = {"veto": veto, "n": n, "precisao": prec, "base": round(base, 3), "texto": txt}
    emp.s["auditoria"]["vetos"] = vetos
    # ---- e o comitê como um todo: as aprovadas rendem mais que as rejeitadas?
    ap_ok = sum(1 for l in ap if bom(l["resultado"])) / len(ap) if ap else None
    rj_ok = sum(1 for l in rj if bom(l["resultado"])) / len(rj) if rj else None
    emp.s["auditoria"]["valor"] = {"aprovadas_acerto": ap_ok, "rejeitadas_teriam_acertado": rj_ok,
                                   "texto": ("ainda sem amostra" if ap_ok is None or rj_ok is None or len(ap) < 20 or len(rj) < 20 else
                                             f"aprovadas acertam {ap_ok * 100:.0f}% · rejeitadas teriam acertado {rj_ok * 100:.0f}% → "
                                             + ("o comitê está ajudando" if ap_ok > rj_ok + 0.05 else
                                                "o comitê NÃO está ajudando" if ap_ok < rj_ok - 0.05 else "empate: ainda não faz diferença"))}
