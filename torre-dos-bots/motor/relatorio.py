"""Relatório no celular: de hora em hora o servidor manda um resumo pelo app gratuito ntfy
(https://ntfy.sh). O tópico é um nome secreto sorteado no primeiro uso e guardado na pasta de dados;
quem souber o nome recebe os avisos, então não compartilhe."""
import json
import os
import secrets
import time
import urllib.request

import config
from dna import stats

A_CADA = getattr(config, "RELATORIO_A_CADA", 3600)
SERVIDOR = "https://ntfy.sh"


def topico(data_dir):
    fn = os.path.join(data_dir, "ntfy_topico.txt")
    try:
        with open(fn) as f:
            t = f.read().strip()
            if t:
                return t
    except OSError:
        pass
    t = "walkerjhol-" + secrets.token_hex(8)
    with open(fn, "w") as f:
        f.write(t + "\n")
    return t


def enviar(top, titulo, texto, tags="robot", prioridade=3):
    req = urllib.request.Request(f"{SERVIDOR}/{top}", data=texto.encode("utf-8"), method="POST",
                                 headers={"Title": titulo, "Tags": tags, "Priority": str(prioridade),
                                          "User-Agent": "walker-jhol/1.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.status == 200


def money(v):
    return ("+" if v >= 0 else "-") + f"${abs(v):.2f}"


def resumo(emp):
    """Relatório profissional da última hora, só com números reais da base de dados."""
    import db
    from simulador import resultado
    agora = time.time()
    h1 = agora - A_CADA                      # período do relatório (30 min)
    per = f"{int(A_CADA // 60)} min"
    cart = emp.carteira()
    # posição atual (operações abertas)
    abertas = []
    for b in emp.s["bots"]:
        for p in emp.posicoes(b):
            lado = p.get("lado", "long")
            bid, ask = emp.book.get(p["s"], (0, 0))
            px = (bid if lado == "long" else ask) or p["entry"]
            abertas.append((b["name"], lado, resultado(lado, p["entry"], px, p["amount"], (agora - p["ts"]) / 3600), agora - p["ts"]))
    aberto = sum(x[2] for x in abertas)
    vivo = cart["saldo"] + aberto
    # patrimônio de 1 hora atrás (foto gravada a cada minuto) = o resultado REAL da hora
    ant = db.consulta("SELECT vivo FROM equity WHERE ts <= ? ORDER BY ts DESC LIMIT 1", (h1,))
    delta = vivo - ant[0]["vivo"] if ant else None
    fech = db.consulta("SELECT pnl, motivo, lado, bot FROM trades WHERE ts_fecha >= ?", (h1,))
    n = len(fech)
    wins = sum(1 for t in fech if t["pnl"] > 0)
    realizado = sum(t["pnl"] for t in fech)
    liq = [t for t in fech if t["motivo"] == "liquidação"]
    abriram = sum(1 for x in abertas if x[3] < A_CADA) + len(db.consulta("SELECT id FROM trades WHERE ts_abre >= ?", (h1,)))
    n_long = sum(1 for x in abertas if x[1] == "long")
    n_short = len(abertas) - n_long
    presas = sorted([x for x in abertas if x[2] < 0], key=lambda x: x[2])
    hora = time.strftime("%H:%M", time.localtime(agora))

    linhas = [f"PATRIMÔNIO (saldo + abertas): ${vivo:.2f}  |  desde o início: {money(vivo - cart['inicial'])}"]
    linhas.append(f"Resultado REAL dos últimos {per}: {money(delta)}" if delta is not None
                  else f"Resultado dos últimos {per}: ainda sem histórico gravado suficiente")
    linhas.append(f"Fechadas nos últimos {per}: {n} ({wins} lucro / {n - wins} prejuízo) = {money(realizado)} realizado")
    if liq:
        linhas.append(f"⚠ Liquidações nos últimos {per}: {len(liq)} ({money(sum(t['pnl'] for t in liq))})")
    linhas.append(f"Entradas nos últimos {per}: {abriram}")
    linhas.append(f"Abertas agora: {len(abertas)} ({n_long} compra / {n_short} venda) = {money(aberto)} em aberto")
    if presas:
        p = presas[0]
        linhas.append(f"Pior aberta: {p[0]} {'venda' if p[1] == 'short' else 'compra'} {money(p[2])} há {int(p[3] // 60)} min"
                      + (f" · {len(presas)} no vermelho" if len(presas) > 1 else ""))
    linhas.append(f"Saldo livre: ${cart['livre']:.2f} · realizado total: ${cart['saldo']:.2f}")
    d = emp.s.get("diag") or {}
    for c in (d.get("licoes") or [])[:2]:
        linhas.append("• " + c)
    regras = [r for r in emp.s.get("regras_log", []) if r["ts"] >= h1]
    if regras:
        linhas.append(f"Regras novas aprendidas nos últimos {per}: {len(regras)}")
    if cart.get("rodada", 1) > 1:
        linhas.append(f"Banca já reiniciou: rodada {cart['rodada']}")
    av = db.consulta("SELECT decisao, COUNT(*) n FROM avaliacoes WHERE ts >= ? GROUP BY decisao", (h1,))
    if av:
        cont = {x["decisao"]: x["n"] for x in av}
        linhas.append(f"Comitê Master Chef nos últimos {per}: {cont.get('APROVADA', 0)} aprovadas, {cont.get('REJEITADA', 0)} rejeitadas, "
                      f"{cont.get('AGUARDAR', 0)} em 2ª rodada")
        mot = db.consulta("SELECT motivo FROM avaliacoes WHERE ts >= ? AND decisao = 'REJEITADA'", (h1,))
        if mot:
            tipos = {}
            for m in mot:
                k = m["motivo"].split(":")[0]
                tipos[k] = tipos.get(k, 0) + 1
            linhas.append("Rejeições por: " + ", ".join(f"{k} {v}" for k, v in sorted(tipos.items(), key=lambda kv: -kv[1])[:3]))
    pq = ((emp.s.get("mestre") or {}).get("pesquisa") or {}).get("conclusoes") or []
    for c in pq[:4]:
        linhas.append("🔎 " + c)
    au = emp.s.get("auditoria") or {}
    if au.get("valor"):
        linhas.append(f"Comitê está valendo? {au['valor']['texto']}")
    for papel, v in (au.get("vetos") or {}).items():
        if not v["veto"]:
            linhas.append(f"⚠ {papel.capitalize()} perdeu o veto (reprovações não melhores que o acaso)")
    fu = getattr(emp, "funding", None)
    if fu:
        fi = fu.info()
        pos = fi.get("pos")
        linhas.append(f"Funding (demo ${fi['capital']:.0f}): {money(fi['resultado'])} · recebido {money(fi['recebido'])} · taxas -${fi['taxas_pagas']:.2f}"
                      + (f" · em {pos['moeda']}" if pos else " · fora (nenhum funding compensa)"))
    titulo = (f"Base 1 {hora} · {money(delta)} em {per} · patrimônio ${vivo:.2f}" if delta is not None
              else f"Base 1 {hora} · patrimônio ${vivo:.2f}")
    return titulo, "\n".join(linhas), (delta if delta is not None else realizado)


class Relatorio:
    def __init__(self, emp):
        self.emp = emp
        self.top = topico(emp.data_dir)
        # lembra quando mandou o último (para não mandar de novo a cada reinício do motor)
        self.ultimo = emp.s.get("relatorio_ultimo") or (time.time() - A_CADA + 300)
        self.erro = None

    def talvez_enviar(self, forcar=False):
        if not getattr(config, "RELATORIO_LIGADO", True):
            return
        if not forcar and time.time() - self.ultimo < A_CADA:
            return
        self.ultimo = time.time()
        self.emp.s["relatorio_ultimo"] = self.ultimo
        try:
            titulo, texto, delta = resumo(self.emp)
            enviar(self.top, titulo, texto, tags="chart_with_upwards_trend" if delta >= 0 else "chart_with_downwards_trend")
            self.erro = None
        except Exception as e:  # sem internet ou ntfy fora do ar: tenta na próxima hora
            self.erro = str(e)[:120]

    def aviso(self, titulo, texto, prioridade=4):
        try:
            enviar(self.top, titulo, texto, tags="bell", prioridade=prioridade)
        except Exception:
            pass

    def info(self):
        return {"topico": self.top, "ultimo": self.ultimo, "erro": self.erro, "a_cada": A_CADA}
