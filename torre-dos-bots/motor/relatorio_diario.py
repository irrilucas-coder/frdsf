"""Relatório diário para análise: todo dia (às 6h15, hora do servidor) junta os números das últimas
24 horas e envia para o GitHub, num ramo separado ("relatorios"), na pasta relatorios/.

Precisa de um token do GitHub com permissão só de escrita em conteúdo deste repositório, guardado
no servidor em data/github_token (nunca no código nem no chat). Sem token, não envia nada.
Para testar na hora: crie o arquivo data/enviar_relatorio."""
import base64
import json
import os
import time
import urllib.error
import urllib.request

import config
import db

REPO = getattr(config, "GITHUB_REPO", "")
RAMO = getattr(config, "GITHUB_RAMO_RELATORIOS", "relatorios")
HORA = getattr(config, "RELATORIO_DIARIO_HORA", (6, 15))
API = "https://api.github.com"


def _token(data_dir):
    try:
        with open(os.path.join(data_dir, "github_token")) as f:
            return f.read().strip()
    except OSError:
        return ""


def _api(token, metodo, caminho, corpo=None):
    req = urllib.request.Request(API + caminho, method=metodo, data=json.dumps(corpo).encode() if corpo is not None else None,
                                 headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                                          "User-Agent": "walker-jhol", "X-GitHub-Api-Version": "2022-11-28"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode() or "{}")


def _garante_ramo(token):
    st, _ = _api(token, "GET", f"/repos/{REPO}/branches/{RAMO}")
    if st == 200:
        return True
    st, repo = _api(token, "GET", f"/repos/{REPO}")
    if st != 200:
        return False
    st, ref = _api(token, "GET", f"/repos/{REPO}/git/ref/heads/{repo['default_branch']}")
    if st != 200:
        return False
    st, _ = _api(token, "POST", f"/repos/{REPO}/git/refs", {"ref": f"refs/heads/{RAMO}", "sha": ref["object"]["sha"]})
    return st in (200, 201)


def _envia_arquivo(token, caminho, texto, msg):
    st, atual = _api(token, "GET", f"/repos/{REPO}/contents/{caminho}?ref={RAMO}")
    corpo = {"message": msg, "branch": RAMO, "content": base64.b64encode(texto.encode()).decode()}
    if st == 200 and atual.get("sha"):
        corpo["sha"] = atual["sha"]
    st, _ = _api(token, "PUT", f"/repos/{REPO}/contents/{caminho}", corpo)
    return st in (200, 201)


def _grupo(linhas, chave):
    g = {}
    for t in linhas:
        k = t.get(chave)
        x = g.setdefault(str(k), {"n": 0, "ganhos": 0, "pnl": 0.0})
        x["n"] += 1; x["ganhos"] += t["pnl"] > 0; x["pnl"] = round(x["pnl"] + t["pnl"], 4)
    return dict(sorted(g.items(), key=lambda kv: kv[1]["pnl"]))


def monta(emp):
    agora = time.time()
    d0 = agora - 86400
    trades = db.consulta("SELECT * FROM trades WHERE ts_fecha >= ?", (d0,))
    for t in trades:
        t.pop("fatores", None)
    eq = db.consulta("SELECT ts, vivo FROM equity WHERE ts >= ? ORDER BY ts", (d0,))
    av = db.consulta("SELECT decisao, motivo, votos, resultado, nota, qualidade, rr, moeda, lado, dept FROM avaliacoes WHERE ts >= ?", (d0,))
    rej = {}
    for a in av:
        if a["decisao"] == "REJEITADA" or "aprendizado" in (a["motivo"] or ""):
            k = (a["motivo"] or "").split(":")[0][:60]
            rej[k] = rej.get(k, 0) + 1
    cart = emp.carteira()
    bots = sorted(({"bot": b["name"], "dept": b["dept"], "andar": b["floor"], "treino": b.get("training"),
                    "placar": b.get("placar")} for b in emp.s["bots"]), key=lambda x: (x["placar"] or {}).get("total", 0))
    dados = {
        "gerado": time.strftime("%Y-%m-%d %H:%M", time.localtime(agora)),
        "moedas": getattr(config, "MOEDAS", None),
        "config": {k: getattr(config, k, None) for k in ("DEMO_MARGEM", "DEMO_ALAVANCAGEM", "ALAV_MEME", "ENTRADA_A_CADA",
                                                          "NOTA_MIN", "NOTA_ANALISE_PURA", "MODO_APRENDIZADO", "SO_LUCRO", "COMITE")},
        "carteira": cart,
        "patrimonio_24h": {"inicio": eq[0]["vivo"] if eq else None, "fim": eq[-1]["vivo"] if eq else None,
                           "minimo": min((e["vivo"] for e in eq), default=None), "maximo": max((e["vivo"] for e in eq), default=None)},
        "operacoes_24h": {"n": len(trades), "ganhos": sum(1 for t in trades if t["pnl"] > 0),
                          "pnl": round(sum(t["pnl"] for t in trades), 4),
                          "por_moeda": _grupo(trades, "moeda"), "por_estrategia": _grupo(trades, "dept"),
                          "por_lado": _grupo(trades, "lado"), "por_motivo_saida": _grupo(trades, "motivo"),
                          "por_tendencia_5m": _grupo(trades, "tend_5m")},
        "comite_24h": {"total": len(av), "por_decisao": {k: sum(1 for a in av if a["decisao"] == k) for k in ("APROVADA", "REJEITADA", "AGUARDAR")},
                       "aprendizado": sum(1 for a in av if "aprendizado" in (a["motivo"] or "")),
                       "motivos": dict(sorted(rej.items(), key=lambda kv: -kv[1])[:12])},
        "auditoria": emp.s.get("auditoria"),
        "diagnostico": {k: (emp.s.get("diag") or {}).get(k) for k in ("total", "fechadas", "abertas", "licoes", "por_nota")},
        "regras_ativas": emp.s.get("bloqueios"),
        "pesos_analise": emp.s.get("pesos_analise"),
        "funding": {k: v for k, v in (emp.s.get("funding") or {}).items() if k in ("capital", "saldo", "recebido", "taxas_pagas", "pos", "fonte", "erro")},
        "bots_piores": bots[:8], "bots_melhores": bots[-8:],
        "erros_recentes": emp.errors[-10:],
    }
    ini, fim = dados["patrimonio_24h"]["inicio"], dados["patrimonio_24h"]["fim"]
    o = dados["operacoes_24h"]
    md = [f"# Walker Jhol · relatório de {dados['gerado']}", "",
          f"- Patrimônio 24 h: {ini:.2f} → {fim:.2f} ({fim - ini:+.2f})" if ini is not None else "- Patrimônio 24 h: sem fotos suficientes",
          f"- Operações fechadas: {o['n']} ({o['ganhos']} no lucro), resultado {o['pnl']:+.2f}",
          f"- Comitê: {dados['comite_24h']['por_decisao']} · aprendizado {dados['comite_24h']['aprendizado']}",
          f"- Saldo realizado: {cart['saldo']:.2f} · livre {cart['livre']:.2f}", "",
          "Dados completos em JSON no arquivo de mesmo nome (.json)."]
    return dados, "\n".join(md)


class RelatorioDiario:
    def __init__(self, emp):
        self.emp = emp
        self.ultimo_dia = emp.s.get("relatorio_diario_dia")
        self.status = None

    def talvez_enviar(self):
        flag = os.path.join(self.emp.data_dir, "enviar_relatorio")
        forcar = os.path.exists(flag)
        lt = time.localtime()
        dia = time.strftime("%Y-%m-%d", lt)
        na_hora = (lt.tm_hour, lt.tm_min) >= HORA and self.ultimo_dia != dia
        if not (forcar or na_hora):
            return
        if forcar:
            os.remove(flag)
        token = _token(self.emp.data_dir)
        if not token or not REPO:
            self.status = "sem token do GitHub (data/github_token)"
            return
        try:
            dados, md = monta(self.emp)
            if not _garante_ramo(token):
                self.status = "não consegui criar/acessar o ramo de relatórios (confira o token)"
                return
            ok = _envia_arquivo(token, f"relatorios/{dia}.json", json.dumps(dados, ensure_ascii=False, indent=1, default=str), f"Relatório {dia}")
            ok = _envia_arquivo(token, f"relatorios/{dia}.md", md, f"Resumo {dia}") and ok
            ok = _envia_arquivo(token, "relatorios/ultimo.json", json.dumps(dados, ensure_ascii=False, indent=1, default=str), f"Último relatório ({dia})") and ok
            self.status = f"enviado {time.strftime('%d/%m %H:%M')}" if ok else "falha ao enviar (confira o token)"
            if ok:
                self.ultimo_dia = dia
                self.emp.s["relatorio_diario_dia"] = dia
        except Exception as e:
            self.status = f"erro: {str(e)[:100]}"
