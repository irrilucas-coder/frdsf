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
    s = emp.s
    cart = emp.carteira()
    aberto = 0.0
    from simulador import resultado
    for b in s["bots"]:
        for p in emp.posicoes(b):
            lado = p.get("lado", "long")
            bid, ask = emp.book.get(p["s"], (0, 0))
            px = (bid if lado == "long" else ask) or p["entry"]
            aberto += resultado(lado, p["entry"], px, p["amount"], (time.time() - p["ts"]) / 3600)
    agora = time.time()
    hora = [t for t in s.get("trades", []) if agora - t["ts"] < 3600]
    ganhos = sum(t["pnl"] for t in hora)
    wins = sum(1 for t in hora if t["pnl"] > 0)
    bots = s["bots"]
    formados = sum(1 for b in bots if not b.get("training"))
    ops = sum(len(emp.posicoes(b)) for b in bots)
    rank = sorted(bots, key=lambda b: -((b.get("placar") or {}).get("total", 0)))
    melhor = ", ".join(f"{b['name']} {money((b.get('placar') or {}).get('total', 0))}" for b in rank[:3])
    pior = ", ".join(f"{b['name']} {money((b.get('placar') or {}).get('total', 0))}" for b in rank[-2:])
    lic = [l for l in (s.get("mestre") or {}).get("licoes", []) if agora - l["ts"] < 3600]
    andares = {}
    for b in bots:
        nome = "Laboratório" if b.get("training") else config.FLOORS[b["floor"]][1]
        andares[nome] = andares.get(nome, 0) + 1
    linhas = [
        f"Saldo AO VIVO: ${cart['saldo'] + aberto:.2f} ({money(cart['saldo'] + aberto - cart['inicial'])} desde o início de ${cart['inicial']:.0f})",
        f"Em aberto (operações rodando): {money(aberto)}" + ("  ⚠ ATENÇÃO" if aberto <= -0.25 * cart['inicial'] else ""),
        f"Já realizado (operações fechadas): ${cart['saldo']:.2f}",
        f"Última hora: {len(hora)} operações fechadas, {wins} no lucro, resultado {money(ganhos)}",
        f"Abertas agora: {ops} · saldo livre ${cart['livre']:.2f}",
        f"Robôs: {formados} formados, {len(bots) - formados} em treinamento",
        "Andares: " + ", ".join(f"{k} {v}" for k, v in andares.items()),
        f"Melhores: {melhor}",
        f"Piores: {pior}",
        f"Mestre: {len(lic)} lições/aulas na última hora",
    ]
    if cart.get("rodada", 1) > 1:
        linhas.append(f"Banca já reiniciou: rodada {cart['rodada']}")
    vivo = cart["saldo"] + aberto
    titulo = f"Walker Jhol: ${vivo:.2f} ao vivo ({money(vivo - cart['inicial'])}) · aberto {money(aberto)}"
    return titulo, "\n".join(linhas), ganhos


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
            titulo, texto, ganhos = resumo(self.emp)
            vivo_pos = "+" in titulo.split("(")[1][:2] if "(" in titulo else ganhos >= 0
            enviar(self.top, titulo, texto, tags="chart_with_upwards_trend" if vivo_pos else "chart_with_downwards_trend")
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
