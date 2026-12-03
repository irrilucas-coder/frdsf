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
import pesquisa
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


TROCA_A_CADA = 30 * 60   # quem está pouco no vermelho: uma aula a cada 30 minutos
TROCA_URGENTE = 10 * 60  # quem está muito no vermelho (perda de US$ 1 ou mais): aula a cada 10 minutos
PESO_AULA = 0.3          # quanto da estratégia do colega ele absorve numa aula normal
PESO_MAX = 0.5           # no vermelho forte absorve até 50%


def resultado_bot(emp, b):
    """Resultado recente do bot: as últimas 20 operações fechadas (oficiais + estágio)
    mais o resultado em aberto das operações que ainda estão rodando."""
    fechadas = sorted(b.get("hist", [])[-20:] + b.get("estagio", [])[-20:], key=lambda t: t.get("ts", 0))[-20:]
    feito = sum(t["pnl"] for t in fechadas)
    aberto = 0.0
    try:
        from simulador import resultado
        for p in emp.posicoes(b):
            lado = p.get("lado", "long")
            bid, ask = emp.book.get(p["s"], (0, 0))
            px = (bid if lado == "long" else ask) or p["entry"]
            aberto += resultado(lado, p["entry"], px, p["amount"], (time.time() - p["ts"]) / 3600)
    except Exception:
        pass
    return feito + aberto, len(fechadas), feito, aberto


def troca_experiencia(emp, agora):
    licoes = []
    por_depto = {}
    for b in emp.s["bots"]:
        tot, n, feito, aberto = resultado_bot(emp, b)
        b["placar"] = {"total": round(tot, 2), "n": n, "feito": round(feito, 2), "aberto": round(aberto, 2)}
        por_depto.setdefault(b["dept"], []).append((tot, n, b))
    for dept, lista in por_depto.items():
        lista.sort(key=lambda x: -x[0])
        professores = [x for x in lista if x[0] > 0 and x[1] >= 3]
        if not professores:
            continue
        alunos = [x for x in lista if x[0] < 0 and (x[1] >= 3 or x[0] <= -1)]
        for k, (tot, n, b) in enumerate(reversed(alunos)):  # o mais vermelho primeiro, com o melhor professor
            espera = TROCA_URGENTE if tot <= -1 else TROCA_A_CADA
            if agora - b.get("aula_at", 0) < espera:
                continue
            ptot, pn, prof = professores[k % len(professores)]
            peso = min(PESO_MAX, PESO_AULA + 0.05 * max(0.0, -tot))  # quanto mais vermelho, mais ele absorve
            if prof is b:
                continue
            d = b["dna"]
            for g, v in _genes_numericos(prof["dna"]).items():
                if g in d and isinstance(d[g], (int, float)) and not isinstance(d[g], bool):
                    nv = d[g] + (v - d[g]) * peso
                    d[g] = round(nv) if isinstance(d[g], int) else round(nv, 3)
            b["aula_at"] = agora
            texto = (f"aula com {prof['name']} ({ptot:+.2f} nas últimas operações): estava em {tot:+.2f} "
                     f"e ajustou {int(peso * 100)}% da estratégia na direção da dele")
            b.setdefault("mestre", {})["licao"] = texto
            b.setdefault("aulas", []).append({"ts": agora, "com": prof["name"], "antes": round(tot, 2)})
            b["aulas"] = b["aulas"][-10:]
            licoes.append({"ts": agora, "bot": b["name"], "id": b["id"], "texto": texto})
    return licoes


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

    # ---------- troca de experiência: em cada setor, os melhores ensinam os piores (formados e estagiários)
    licoes += troca_experiencia(emp, agora)
    # sobe/desce de andar também pelas operações em aberto (não só quando fecha uma)
    for b in list(s["bots"]):
        try:
            if b.get("training"):
                emp.forma_pelo_estagio(b)
            else:
                emp.evaluate(b)
        except Exception:
            pass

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
    # pesquisa de mercado (dados reais das nossas moedas)
    try:
        m["pesquisa"] = pesquisa.estudo(emp)
        if m["pesquisa"]["conclusoes"]:
            m["resumo"] = " | ".join(m["pesquisa"]["conclusoes"])
    except Exception as e:
        m["pesquisa_erro"] = str(e)[:120]
    # notícias: só as que importam para as nossas moedas ou para o mercado inteiro
    noticias.iniciar()
    bases = [x.replace("1000", "")[:-4] for x in emp.moedas()]
    ult = [n for n in noticias.ultimas(30) if pesquisa.relevante(n["titulo"], bases)][:8]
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
