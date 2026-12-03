"""Monitor de funding e arbitragem de funding em DEMO (cash and carry).

Como funciona a arbitragem:
  - compra a moeda à vista (spot) e vende a MESMA quantidade nos futuros (short);
  - se o preço sobe ou cai, um lado compensa o outro (posição neutra);
  - a cada período de funding (normalmente 8 h), quem está vendido nos futuros RECEBE
    valor × taxa de funding quando a taxa é positiva (e PAGA quando é negativa).

A simulação usa as taxas reais (MEXC, Bybit ou Binance, a primeira que responder), cobra as
taxas de entrada e saída nos dois lados e só troca de moeda quando compensa. Nada é enviado
para corretora nenhuma."""
import json
import time
import urllib.request

import config

MOEDAS = getattr(config, "FUNDING_MOEDAS", ["BTC", "ETH", "SOL", "XRP", "DOGE", "BNB", "ADA", "PEPE", "WIF", "TRUMP", "SUI", "LINK", "AVAX"])
CAPITAL = getattr(config, "FUNDING_CAPITAL", 100.0)
ENTRA_ANUAL = getattr(config, "FUNDING_ENTRA_ANUAL", 15.0)   # só entra se o funding anualizado passar de 15%
TAXA_SPOT = 0.001          # 0,1% por lado no spot
TAXA_FUT = 0.0005          # 0,05% por lado nos futuros
ALERTA_ANUAL = getattr(config, "FUNDING_ALERTA_ANUAL", 40.0)
A_CADA = 300               # lê as taxas a cada 5 minutos


def _get(url, timeout=12):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (walker-jhol)", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def ler_mexc(d):
    out = {}
    for x in d.get("data") or []:
        sym = x.get("symbol", "")
        if sym.endswith("_USDT"):
            out[sym[:-5]] = {"rate": float(x["fundingRate"]), "next": float(x.get("nextSettleTime") or 0) / 1000,
                             "ciclo": float(x.get("collectCycle") or 8)}
    return out


def ler_bybit(d):
    out = {}
    for x in (d.get("result") or {}).get("list") or []:
        sym = x.get("symbol", "")
        if sym.endswith("USDT") and x.get("fundingRate") not in (None, ""):
            out[sym[:-4]] = {"rate": float(x["fundingRate"]), "next": float(x.get("nextFundingTime") or 0) / 1000,
                             "ciclo": float(x.get("fundingIntervalHour") or 8)}
    return out


def ler_binance(d):
    out = {}
    for x in d if isinstance(d, list) else []:
        sym = x.get("symbol", "")
        if sym.endswith("USDT"):
            out[sym[:-4]] = {"rate": float(x["lastFundingRate"]), "next": float(x.get("nextFundingTime") or 0) / 1000, "ciclo": 8.0}
    return out


FONTES = [
    ("MEXC", "https://contract.mexc.com/api/v1/contract/funding_rate", ler_mexc),
    ("Bybit", "https://api.bybit.com/v5/market/tickers?category=linear", ler_bybit),
    ("Binance", "https://fapi.binance.com/fapi/v1/premiumIndex", ler_binance),
]


def _nome(base):
    # nos futuros algumas memes vêm em lotes de 1000 (1000PEPE)
    return base[4:] if base.startswith("1000") else base


def taxas():
    """Taxas de funding das moedas monitoradas, da primeira fonte que responder."""
    erros = []
    for fonte, url, ler in FONTES:
        try:
            todas = {_nome(k): v for k, v in ler(_get(url)).items()}
            sel = {m: dict(todas[m], fonte=fonte) for m in MOEDAS if m in todas}
            if sel:
                return sel, fonte, None
        except Exception as e:
            erros.append(f"{fonte}: {str(e)[:60]}")
    return {}, None, " · ".join(erros) or "sem dados"


def anual(rate, ciclo=8.0):
    return rate * (24 / (ciclo or 8)) * 365 * 100


class Funding:
    def __init__(self, emp):
        self.emp = emp
        if not emp.s.get("funding"):
            emp.s.pop("funding", None)
        self.s = emp.s.setdefault("funding", {"capital": CAPITAL, "saldo": CAPITAL, "pos": None, "recebido": 0.0,
                                              "taxas_pagas": 0.0, "pagamentos": [], "trocas": [], "inicio": time.time()})
        self.lido_at = 0.0
        self.alertado = {}

    def tick(self):
        if not getattr(config, "FUNDING_LIGADO", True) or time.time() - self.lido_at < A_CADA:
            return
        self.lido_at = time.time()
        tx, fonte, erro = taxas()
        f = self.s
        f["erro"] = erro
        if not tx:
            return
        f["taxas"], f["fonte"], f["lido"] = tx, fonte, time.time()
        self._paga(tx)
        self._decide(tx)
        self._alerta(tx)

    def _paga(self, tx):
        """Credita (ou debita) o funding quando passa a hora de pagamento da moeda em carteira."""
        p = self.s["pos"]
        if not p:
            return
        agora = time.time()
        if p.get("prox") and agora >= p["prox"]:
            r = p.get("rate_prev", 0.0)
            valor = p["notional"] * r
            self.s["saldo"] += valor
            self.s["recebido"] += valor
            p["recebido"] = p.get("recebido", 0.0) + valor
            self.s["pagamentos"] = (self.s["pagamentos"] + [{"ts": agora, "moeda": p["moeda"], "rate": r, "valor": round(valor, 4)}])[-60:]
            p["neg_seguidos"] = p.get("neg_seguidos", 0) + 1 if r < 0 else 0
            p["prox"] = None
        t = tx.get(p["moeda"])
        if t:
            p["rate_prev"] = t["rate"]  # a taxa que vale no próximo pagamento
            if not p.get("prox") or p["prox"] < agora:
                p["prox"] = t["next"] if t["next"] > agora else agora + t["ciclo"] * 3600

    def _custo_troca(self, notional):
        return notional * 2 * (TAXA_SPOT + TAXA_FUT)  # entrar ou sair: spot + futuros

    def _decide(self, tx):
        f, p = self.s, self.s["pos"]
        melhor = max(tx.items(), key=lambda kv: anual(kv[1]["rate"], kv[1]["ciclo"]))
        mb, mt = melhor
        an = anual(mt["rate"], mt["ciclo"])
        notional = round(f["saldo"] / 2, 2)  # metade compra à vista, metade é a margem do short (1x, sem risco de liquidação)
        if p is None:
            if an >= ENTRA_ANUAL:
                custo = self._custo_troca(notional) / 2
                f["saldo"] -= custo; f["taxas_pagas"] += custo
                f["pos"] = {"moeda": mb, "notional": notional, "ts": time.time(), "rate_prev": mt["rate"],
                            "prox": mt["next"], "recebido": 0.0}
                f["trocas"] = (f["trocas"] + [{"ts": time.time(), "texto": f"entrou em {mb}: funding {an:.1f}% ao ano"}])[-30:]
            return
        atual = tx.get(p["moeda"])
        an_atual = anual(atual["rate"], atual["ciclo"]) if atual else -999
        sair = p.get("neg_seguidos", 0) >= 2 or an_atual < 0
        # troca de moeda só se a diferença paga as taxas da troca em até ~3 dias
        ganho_3d = (an - an_atual) / 100 / 365 * 3 * p["notional"]
        trocar = mb != p["moeda"] and ganho_3d > self._custo_troca(p["notional"])
        if sair or trocar:
            custo = self._custo_troca(p["notional"]) / 2
            f["saldo"] -= custo; f["taxas_pagas"] += custo
            motivo = "funding ficou negativo" if sair else f"{mb} paga mais ({an:.1f}% x {an_atual:.1f}% ao ano)"
            f["trocas"] = (f["trocas"] + [{"ts": time.time(), "texto": f"saiu de {p['moeda']}: {motivo} (recebeu {p.get('recebido', 0):+.2f})"}])[-30:]
            f["pos"] = None
            self._decide(tx)  # já entra na melhor, se valer a pena

    def _alerta(self, tx):
        rel = getattr(self.emp, "relatorio", None)
        if not rel:
            return
        for m, t in tx.items():
            an = anual(t["rate"], t["ciclo"])
            if an >= ALERTA_ANUAL and time.time() - self.alertado.get(m, 0) > 8 * 3600:
                self.alertado[m] = time.time()
                rel.aviso(f"Funding alto: {m} {an:.0f}% ao ano",
                          f"{m}: funding de {t['rate'] * 100:.4f}% por período ({an:.0f}% ao ano), fonte {t['fonte']}. "
                          f"Quem está vendido nos futuros recebe.", 3)

    def info(self):
        f = dict(self.s)
        tx = f.get("taxas") or {}
        f["lista"] = sorted(({"moeda": m, "rate": t["rate"], "anual": round(anual(t["rate"], t["ciclo"]), 1),
                              "next": t["next"], "ciclo": t["ciclo"]} for m, t in tx.items()), key=lambda x: -x["anual"])
        dias = max(1e-6, (time.time() - f.get("inicio", time.time())) / 86400)
        f["resultado"] = round(f["saldo"] - f["capital"], 4)
        f["rende_anual"] = round(f["resultado"] / f["capital"] / dias * 365 * 100, 1) if dias >= 1 else None
        f.pop("taxas", None)
        return f
