"""A empresa: bots, operações em papel com preço real, promoções e proteção automática."""
import json
import os
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import binance
import config
import radar
import regime
from dna import DEPT_NAME, TF_SEC, ajusta_10s, desfaz_10s, make_dna, mutate, stats  # noqa: F401
from estrategias import espelho, descreve, saidas_antecipadas, sinais, leitura_rapida
import entrevista
import analise
import db
import diagnostico
import comite
import funding
import mestre
import relatorio
import relatorio_diario
import treino
from indicadores import ema
from simulador import preco_breakeven, resultado

def now():
    return time.time()


def today_key(ts=None):
    tz = timezone(timedelta(hours=config.TZ_OFFSET_HOURS))
    return datetime.fromtimestamp(ts or now(), tz).strftime("%Y-%m-%d")


class Empresa:
    def __init__(self, data_dir=config.DATA_DIR):
        self.data_dir = data_dir
        os.makedirs(data_dir, exist_ok=True)
        self.path = os.path.join(data_dir, "estado.json")
        self.cache = {}       # (símbolo, tf) -> candles
        self.book = {}
        self.btc1m = []
        self.errors = []
        self.radar_at = 0
        self.news_at = 0
        self.hist = entrevista.Historico()
        self.publish = None
        self.lock = threading.RLock()   # o estudo roda em paralelo; o lock protege o estado da empresa
        self._fecha_lock = threading.RLock()  # fechamento de operações (ciclo + checagem de 1 em 1 s)
        self._cands, self._livro, self._pts_cache = [], {}, {}  # candidatos do ciclo, livro e análises já feitas
        db.abrir(self.data_dir)                # base de dados: toda operação com o contexto completo
        self.estudando = None
        self.s = None
        if os.path.exists(self.path):
            with open(self.path) as f:
                s = json.load(f)
            if s.get("versao") == VERSAO:
                self.s = s
                mudou_tf = 0
                for b in self.s["bots"]:
                    b["lado"] = "ambos"  # todos operam long e short
                    b.setdefault("andar_desde", now())  # sobe/desce conta a partir de agora
                    for p in ([b["pos"]] if b.get("pos") else []) + b.get("extras", []):
                        if not p.get("comite"):
                            p["legado"] = True  # aberta no modo "só fecha no lucro": segue a regra antiga
                    if config.TF_FIXO and b["dna"].get("tf") != config.TF_FIXO:
                        antes = b["dna"].get("tf")
                        b["dna"]["tf"] = config.TF_FIXO
                        if config.TF_FIXO == "10s":
                            ajusta_10s(b["dna"])
                        elif antes == "10s":
                            desfaz_10s(b["dna"])
                        b["review_at"] = min(b.get("review_at", now()), now() + random.uniform(0, 600))
                        mudou_tf += 1
                if mudou_tf:
                    self.log(f"{mudou_tf} bots passam a analisar velas de {config.TF_FIXO} e vão reestudar para se ajustar", "hire")
                self.log("Motor reiniciado: estado anterior carregado", "hire")
                self.contrata_novos()
            else:
                os.replace(self.path, self.path + ".antigo")
        if self.s is None:
            self.s = {"bots": [], "next_id": 1, "feed": [], "feed_id": 0, "news": [],
                      "c": {"ops": 0, "wins": 0, "pnl": 0.0, "real": 0.0, "real_day": 0.0, "real_week": 0.0, "promo": 0, "fire": 0},
                      "week": week_key(), "floor_hit": False, "climas": {},
                      "day": today_key(), "panic_until": 0, "company_stop": False,
                      "ages": {}, "majors": [], "novas": [], "memes": [], "radar": [], "started": now(), "versao": VERSAO,
                      "vagas": [], "ent": {"sessoes": 0, "formaturas": 0, "voltas": 0}}
            for k, (dept, lado) in enumerate(VAGAS_INICIAIS):
                b = self.new_bot(dept, make_dna(dept), lado=lado)
                b["next_study"] = k * 20  # escalonado: começam a estudar um depois do outro
                self.s["bots"].append(b)
            self.contrata_novos(avisar=False)
            self.log(f"Empresa aberta: {len(self.s['bots'])} estagiários contratados. Todos começam no centro de treinamento", "hire")
            self.news("Walker Jhol abre as portas: 20 estagiários começam a estudar os gráficos")

    # ------------------------------------------------------------ util
    def log(self, text, cls=""):
        self.s["feed_id"] += 1
        self.s["feed"].append({"id": self.s["feed_id"], "ts": now(), "text": text, "cls": cls})
        self.s["feed"] = self.s["feed"][-200:]
        print(time.strftime("%H:%M:%S"), text, flush=True)

    def news(self, text):
        self.s["news"].insert(0, {"ts": now(), "text": text})
        self.s["news"] = self.s["news"][:15]

    def new_bot(self, dept, dna, parent=None, rel=None, coins=None, lado="long"):
        i = self.s["next_id"]
        self.s["next_id"] += 1
        return {"id": i, "name": nome_bot(i), "dept": dept, "dna": dna, "lado": lado,
                "parent": parent, "born": now(), "entrevista": rel, "coins": coins or [],
                "floor": 0, "hist": [], "floor_trades": 0, "total": 0, "pnl": 0.0, "peak": 0.0, "max_dd": 0.0,
                "pos": None, "last_bar": 0, "auth": None,
                "limits": {"amt": 6.0, "goal": config.DEFAULT_GOAL, "loss": config.DEFAULT_LOSS},
                "day": {"pnl": 0.0, "done": None}, "streak": 0, "pause_until": 0, "state": "novo",
                "rest_until": 0, "trades_today": 0, "training": True, "review_fails": 0,
                "review_at": now() + config.REVIEW_EVERY, "review": None, "learned": [],
                "formado": False, "next_study": 0, "sessoes": 0, "curva": [], "estudo": None}

    def contrata_novos(self, avisar=True):
        """Garante os bots das estratégias públicas (Supertrend, Bollinger+RSI, MACD, Estocástico)."""
        novos = []
        for dept, qtd in NOVOS_DEPTOS.items():
            tem = sum(1 for b in self.s["bots"] if b["dept"] == dept) + self.s.get("vagas_fechadas", {}).get(dept, 0)
            for _ in range(qtd - tem):
                b = self.new_bot(dept, make_dna(dept), lado="ambos")
                b["next_study"] = now() + len(novos) * 5
                if dept == "leitura":  # leem o mercado ao vivo: começam a operar na hora
                    b["training"], b["formado"] = False, True
                    b["review_at"] = now() + config.REVIEW_EVERY
                self.s["bots"].append(b); novos.append(b)
        if novos and avisar:
            deps = ", ".join(sorted({DEPT_NAME[b["dept"]] for b in novos}))
            self.log(f"{len(novos)} bots novos contratados com estratégias conhecidas do mercado ({deps}). "
                     f"Começam no centro de treinamento", "hire")
            self.news(f"Walker Jhol contrata {len(novos)} bots com estratégias clássicas do mercado")

    def bots(self):
        return self.s["bots"]

    def save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(self.s, f)
        os.replace(tmp, self.path)

    def err(self, e):
        self.errors.append({"ts": now(), "msg": str(e)[:300]})
        self.errors = self.errors[-10:]
        print("ERRO:", e, flush=True)

    # ------------------------------------------------------------ mercado
    def candles(self, sym, tf):
        """Candles fechados do símbolo, atualizando o cache só quando um candle novo fechou."""
        key = (sym, tf)
        c = self.cache.get(key)
        t = now() * 1000
        if not c or c[-1]["T"] + TF_SEC[tf] * 1000 < t:
            if c and tf == "10s" and t - c[-1]["t"] < 3600 * 1000:
                novas = binance.klines(sym, tf, 400, start=c[-1]["t"] + 10000)
                c = (c + [k for k in novas if k["T"] < t])[-400:]
            else:
                rows = binance.klines(sym, tf, 300)
                c = [k for k in rows if k["T"] < t]  # só fechados
            self.cache[key] = c
        return c

    def interview_universe(self, dept):
        n = config.TRAIN_COINS
        if dept == "meme":
            return self.s["memes"][:n] if len(self.s["memes"]) >= 2 else []
        if dept == "hunt" and len(self.s["novas"]) >= 2:
            return self.s["novas"][:n]
        return self.s["majors"][:n]

    def panel_syms(self):
        """Moedas dos telões: as principais primeiro (BTC, ETH, SOL, BNB, XRP, DOGE), depois memes e novas."""
        if getattr(config, "MOEDAS", None):
            return list(dict.fromkeys(self.moedas() + ["ETHUSDT"]))[:6]  # telões: as nossas moedas
        principais = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT"]
        ok = set(self.s["majors"]) | set(self.s["memes"]) | set(self.s["novas"])
        lista = [s for s in principais if s in ok or s == "BTCUSDT"]
        for s in self.s["majors"][:6] + self.s["memes"][:3] + self.s["novas"][:2]:
            if s not in lista:
                lista.append(s)
        return lista[:10]

    def universo_treino(self, b):
        """Moedas da sessão de estudo: as da especialidade atual + outras sorteadas do departamento."""
        if getattr(config, "MOEDAS", None):
            return self.moedas()
        if b["dept"] in ("super", "bbrsi", "macd", "stoch", "leitura"):
            pool = list(self.s["majors"]) + list(self.s["memes"])[:10]
        elif b["dept"] == "meme":
            pool = list(self.s["memes"])
        elif b["dept"] == "hunt":
            pool = list(self.s["novas"]) or list(self.s["majors"])
        else:
            pool = list(self.s["majors"])
        if len(pool) < 2:
            return []
        atuais = [s for s in ((b.get("estudo") or {}).get("moedas") or []) if s + "USDT" in pool]
        base = [s + "USDT" for s in atuais][:config.MAX_ESPEC]
        resto = [s for s in pool if s not in base]
        random.shuffle(resto)
        return base + resto[:max(0, config.TRAIN_COINS - len(base))]

    def spreads(self):
        return {r["s"]: r["spr"] for r in self.s["radar"]}

    def moedas(self):
        """As moedas da empresa. Nos Futuros a PEPE se chama 1000PEPEUSDT (preço x1000)."""
        lista = list(getattr(config, "MOEDAS", None) or ([config.MOEDA_UNICA] if config.MOEDA_UNICA else []))
        if binance.MERCADO == "futuros":
            lista = [{"PEPEUSDT": "1000PEPEUSDT", "SHIBUSDT": "1000SHIBUSDT", "BONKUSDT": "1000BONKUSDT"}.get(x, x) for x in lista]
        return lista

    def pool_depto(self, dept):
        if dept in ("super", "bbrsi", "macd", "stoch", "leitura"):
            return list(self.s["majors"]) + list(self.s["memes"])[:10]
        if dept == "meme":
            return list(self.s["memes"])
        if dept == "hunt":
            return list(self.s["novas"]) or list(self.s["majors"])
        return list(self.s["majors"])

    def universe(self, bot):
        """Moedas que o bot analisa: a especialidade primeiro e, para os formados, também as outras
        moedas do departamento (menos as que ele aprendeu ao vivo que não dão certo para ele)."""
        if getattr(config, "MOEDAS", None):
            return self.moedas()
        ok = set(self.s["majors"]) | set(self.s["novas"]) | set(self.s["memes"])
        if bot.get("training"):
            estudo = [s for s in (bot.get("coins_estudo") or []) if s in ok]
            return estudo or [s for s in self.pool_depto(bot["dept"]) if s in ok][:8]
        esp = [s for s in bot["coins"] if s in ok]
        if not config.TODAS_MOEDAS_DEPTO:
            return esp
        evita = set(bot.get("evita", []))
        resto = [s for s in self.pool_depto(bot["dept"]) if s in ok and s not in esp and s not in evita]
        return (esp + resto)[: config.MAX_MOEDAS_BOT]

    # ------------------------------------------------------------ entrevistas
    def refresh_radar(self):
        if self.publish:
            try:
                self.publish()  # mantém o painel atualizado enquanto o radar lê o mercado (pode levar minutos)
            except Exception:
                pass
        if not getattr(self, "mercado_ok", False):
            m = binance.usar_futuros()
            self.mercado_ok = True
            self.log("Dados de mercado: Futuros da Binance (perpétuos)" if m == "futuros" else
                     "Futuros bloqueado nesta região: usando os preços do Spot e simulando as operações como Futuros", "hire")
        majors, novas, memes, tabela = radar.atualizar(self.s["ages"])
        if majors:
            antes = set(self.s["novas"])
            self.s["majors"], self.s["novas"], self.s["memes"], self.s["radar"] = majors, novas, memes, tabela
            for n in set(novas) - antes:
                if antes:
                    self.news(f"Radar aprova {n[:-4]} para os Caçadores de moedas novas")
            for r in tabela:
                if r.get("age_h") is not None and r["age_h"] < 72 and r["s"] not in self.s.setdefault("listagens", []):
                    self.s["listagens"].append(r["s"])
                    self.news(f"Nova listagem na Binance: {r['base']} (há {int(r['age_h'])} horas)")
                    self.log(f"Radar encontrou listagem nova: {r['base']} ({'aprovada' if r['ok'] else 'ainda bloqueada: ' + r['why']})", "hire")
        self.radar_at = now()

    def check_panic(self):
        self.btc1m = binance.klines("BTCUSDT", "1m", config.PANIC_WINDOW + 2)
        if len(self.btc1m) <= config.PANIC_WINDOW:
            return
        ref = self.btc1m[-config.PANIC_WINDOW - 1]["o"]
        drop = (self.btc1m[-1]["c"] / ref - 1) * 100
        if drop < config.PANIC_DROP:
            if now() >= self.s["panic_until"]:
                self.log(f"Mercado em pânico: BTC caiu {abs(drop):.1f}% em {config.PANIC_WINDOW} min. Novas entradas pausadas".replace(".", ","), "auth")
                self.news(f"BTC cai {abs(drop):.1f}% em minutos: Walker Jhol pausa novas entradas".replace(".", ","))
            self.s["panic_until"] = now() + config.PANIC_SECONDS

    def market_news(self):
        rows = [r for r in self.s["radar"] if r["ok"]]
        if not rows:
            return
        btc = next((r for r in self.s["radar"] if r["s"] == "BTCUSDT"), None)
        mov = max(rows, key=lambda r: abs(r["chg"]))
        memes = [r for r in rows if r.get("meme")]
        novas = sorted((r for r in self.s["radar"] if r.get("age_h") is not None and r["age_h"] < 24 * 30), key=lambda r: r["age_h"])
        sobe = max(rows, key=lambda r: r["chg"]); cai = min(rows, key=lambda r: r["chg"])
        opts = [f"{mov['base']} {'sobe' if mov['chg'] >= 0 else 'cai'} {abs(mov['chg']):.1f}% em 24h".replace(".", ",")]
        if btc:
            opts.append(f"BTC a ${btc['p']:,.0f} ({btc['chg']:+.1f}% em 24h)".replace(",", "X").replace(".", ",").replace("X", "."))
        opts.append(f"Maior alta do radar: {sobe['base']} {sobe['chg']:+.1f}% · maior queda: {cai['base']} {cai['chg']:+.1f}%".replace(".", ","))
        if memes:
            mm = max(memes, key=lambda r: abs(r["chg"]))
            opts.append(f"Meme coins: {mm['base']} {'dispara' if mm['chg'] >= 0 else 'despenca'} {abs(mm['chg']):.1f}% em 24h".replace(".", ","))
        if novas:
            n = novas[0]
            opts.append(f"Listagem recente na Binance: {n['base']} (há {int(n['age_h'] // 24)} dias), volume de US$ {n['vol']/1e6:.0f} milhões".replace(".", ","))
        pos = sum(1 for r in rows if r["chg"] > 0)
        opts.append(f"Mercado {'otimista' if pos > len(rows) / 2 else 'cauteloso'}: {pos} de {len(rows)} moedas do radar no positivo")
        self.news(random.choice(opts))
        self.news_at = now()

    # ------------------------------------------------------------ regras
    def carteira(self):
        """Carteira demo da empresa: saldo, valor em operações abertas e saldo livre."""
        cart = self.s.setdefault("carteira", {"inicial": config.DEMO_SALDO, "saldo": config.DEMO_SALDO})
        if cart["inicial"] != config.DEMO_SALDO:  # saldo demo mudou na configuração: ajusta mantendo o resultado já feito
            delta = config.DEMO_SALDO - cart["inicial"]
            cart["inicial"] = config.DEMO_SALDO
            cart["saldo"] = round(cart["saldo"] + delta, 6)
        uso = sum(p.get("margem", p["amount"]) for p in self.todas_posicoes() if p["mode"] in ("demo", "testnet", "estagio"))
        return {"inicial": cart["inicial"], "saldo": cart["saldo"], "em_uso": round(uso, 2),
                "livre": round(cart["saldo"] - uso, 2), "rodada": cart.get("rodada", 1),
                "inicio_rodada": cart.get("inicio_rodada", self.s.get("started", now())),
                "ops_rodada": cart.get("ops_rodada", 0), "pico_rodada": cart.get("pico_rodada", cart["inicial"]),
                "reinicios": cart.get("reinicios", [])[-20:]}

    def confere_banca(self):
        """Banca demo zerada: registra a rodada e reinicia com o saldo inicial. Com lucro, nunca reinicia."""
        cart = self.s["carteira"]
        cart["pico_rodada"] = max(cart.get("pico_rodada", cart["inicial"]), cart["saldo"])
        if cart["saldo"] >= config.DEMO_ZERA_ABAIXO:
            return
        inicio = cart.get("inicio_rodada", self.s.get("started", now()))
        reg = {"rodada": cart.get("rodada", 1), "inicio": inicio, "fim": now(), "horas": round((now() - inicio) / 3600, 1),
               "ops": cart.get("ops_rodada", 0), "saldo_final": round(cart["saldo"], 2),
               "pico": round(cart.get("pico_rodada", cart["inicial"]), 2)}
        cart.setdefault("reinicios", []).append(reg)
        cart["reinicios"] = cart["reinicios"][-50:]
        cart["rodada"] = reg["rodada"] + 1
        cart["saldo"] = cart["inicial"]
        cart["inicio_rodada"], cart["ops_rodada"], cart["pico_rodada"] = now(), 0, cart["inicial"]
        self.log(f"Banca demo zerou na rodada {reg['rodada']} (durou {reg['horas']} h, {reg['ops']} operações, "
                 f"maior saldo ${reg['pico']:.2f}). Reiniciada com ${cart['inicial']:.2f}: começa a rodada {cart['rodada']}", "fire")
        self.news(f"Banca demo zerou e foi reiniciada: começa a rodada {cart['rodada']}")
        if hasattr(self, "relatorio"):
            self.relatorio.aviso("Base 1: banca demo zerou", f"A banca demo zerou e foi reiniciada com ${cart['inicial']:.2f}. Começa a rodada {cart['rodada']}.")

    def posicoes(self, b):
        """Todas as operações abertas do bot (a principal + as extras)."""
        return ([b["pos"]] if b["pos"] else []) + b.get("extras", [])

    def todas_posicoes(self):
        return [p for b in self.bots() for p in self.posicoes(b)]

    def tira_pos(self, b, p):
        ex = b.setdefault("extras", [])
        if b["pos"] is p:
            b["pos"] = ex.pop(0) if ex else None
        elif p in ex:
            ex.remove(p)

    def max_ops(self, b):
        if b["floor"] >= config.TESTNET_FLOOR:
            return 1
        if b["id"] in getattr(self, "_top_ids", set()):
            return config.OPS_POR_BOT + 1  # os que mais lucram ganham uma vaga extra
        return config.OPS_POR_BOT

    def open_count(self, real):
        return sum(1 for p in self.todas_posicoes() if (p["mode"] == "real") == real)

    def global_clima(self):
        return self.s["climas"].get("BTCUSDT", ["lateral", {}])[0]

    def lados(self, b):
        lm = b.get("lado_mestre")
        if lm and lm.get("ate", 0) > now():
            return [lm["lado"]]  # o Mestre mandou operar só um lado por um tempo
        return ["long", "short"] if b.get("lado") == "ambos" else [b["lado"]]

    def lado_ok(self, b, sym, lado):
        return (regime.pode(b["dept"], lado, self.s["climas"].get(sym, ["lateral", {}])[0], self.global_clima())
                and self.curto_ok(sym, lado))

    def tendencia_curta(self, sym):
        """Tendência do gráfico de 5 min (médias de 21 e 55) e quanto o preço andou na última hora."""
        try:
            c = self.candles(sym, "5m")
        except binance.BinanceError:
            return "neutra", 0.0
        if len(c) < 60:
            return "neutra", 0.0
        cl = [k["c"] for k in c]
        e21, e55 = ema(cl, 21)[-1], ema(cl, 55)[-1]
        var1h = (cl[-1] / cl[-13] - 1) * 100
        if cl[-1] > e21 > e55:
            return "alta", var1h
        if cl[-1] < e21 < e55:
            return "queda", var1h
        return "neutra", var1h

    def curto_ok(self, sym, lado):
        if not getattr(config, "FILTRO_CURTO", False):
            return True
        tend, var1h = self.tendencia_curta(sym)
        if lado == "long":
            return tend != "queda" and var1h > -config.MOVIMENTO_FORTE
        return tend != "alta" and var1h < config.MOVIMENTO_FORTE

    def lado_travado(self, b, ld, sym=None):
        """Proteções: não acumula no lado em que já está perdendo e freia o lado que está no vermelho.
        O freio vale por moeda: uma moeda travada não bloqueia as outras."""
        perda_moeda, n_lado = 0.0, 0
        for o in self.bots():
            for p in self.posicoes(o):
                if p.get("lado", "long") != ld:
                    continue
                n_lado += 1
                bid, ask = self.book.get(p["s"], (0, 0))
                px = (bid if ld == "long" else ask) or p["entry"]
                u = resultado(ld, p["entry"], px, p["amount"], (now() - p["ts"]) / 3600)
                if sym is None or p["s"] == sym:
                    perda_moeda += min(0.0, u)
                if o is b and u < 0:
                    return "já tem operação perdendo nesse lado"
        if n_lado >= config.MAX_POR_LADO:
            return "limite de operações nesse lado"
        if perda_moeda <= -config.FREIO_PERDA_LADO:
            return "freio: esse lado está no vermelho nessa moeda"
        return None

    def clima_ok(self, b, sym):
        return any(self.lado_ok(b, sym, ld) for ld in self.lados(b))

    def block_reason(self, b):
        """Por que o bot não pode abrir operação agora (None = pode)."""
        top = b["floor"] == config.TOP
        if top and b["auth"] != "ok":
            return "auth"
        if b["training"] and not config.ESTAGIO:
            return "treino"
        esc = self.s.get("escalados")
        if esc is not None and b["id"] not in esc and b["floor"] < config.TESTNET_FLOOR:
            return "reserva"  # fora da escalação: estuda e espera a próxima chance
        if b["floor"] >= config.TESTNET_FLOOR:
            if b["day"]["done"]:
                return b["day"]["done"]
            if now() < b["pause_until"]:
                return "pausa"
            if now() < self.s["panic_until"]:
                return "panico"
            if top and (self.s["company_stop"] or self.s["floor_hit"]):
                return "empresa"
        if now() < b["rest_until"]:
            return "descanso"
        limite = config.MAX_TRADES_DAY if b["floor"] >= config.TESTNET_FLOOR else config.MAX_TRADES_DAY_DEMO
        if b["trades_today"] >= limite:
            return "cota"
        if not b["training"] and not any(self.clima_ok(b, x) for x in self.universe(b)):
            return "clima"
        if not b["training"] and not top and self.carteira()["livre"] < config.MIN_ORDER:
            return "saldo"
        if top:
            if self.open_count(True) >= config.MAX_OPEN_REAL:
                return "fila"
        elif self.open_count(False) >= config.MAX_OPEN_DEMO:
            return "fila"
        return None

    def mode(self, floor):
        return config.FLOORS[floor][2]

    def update_climas(self):
        # só as moedas que a empresa opera (baixar o clima de 50 moedas deixava o ciclo lento por minutos)
        syms = list(dict.fromkeys(self.moedas() + ["BTCUSDT"]))
        antes = self.global_clima()
        for x in syms:
            try:
                self.s["climas"][x] = list(regime.clima(self.candles(x, "1h")))
            except binance.BinanceError as e:
                self.err(e)
        depois = self.global_clima()
        if self.s.get("clima_avisado") != depois:
            self.s["clima_avisado"] = depois
            txt = {"alta": "Mercado em alta: os bots de compra trabalham e os de venda vão estudar",
                   "queda": "Mercado em queda: os bots de venda trabalham e os de compra vão estudar",
                   "lateral": "Mercado de lado: cada bot só opera as moedas que estão no clima dele",
                   "agitado": "Mercado agitado demais: ninguém abre operação até acalmar"}[depois]
            if antes != depois or not self.s.get("clima_inicial"):
                self.log(txt, "auth" if depois in ("queda", "agitado") else "hire")
                self.news(txt)
                self.s["clima_inicial"] = True
        self.clima_at = now()

    def iniciar_estudo(self):
        """Liga o centro de treinamento numa linha de execução separada: os bots estudam sem parar,
        e as operações continuam sendo checadas a cada ciclo, sem esperar o estudo."""
        t = threading.Thread(target=self._estudo_loop, daemon=True)
        t.start()

    def _estudo_loop(self):
        while True:
            try:
                with self.lock:
                    escolha = self._escolhe_estudo() if self.s["majors"] else None
                if not escolha:
                    time.sleep(3)
                    continue
                b, universo, spr = escolha
                self.estudando = b["name"]
                dna, moedas, rel = treino.sessao(b, universo, self.hist, spr)  # demorado: fora do lock
                with self.lock:
                    if b in self.s["bots"]:
                        self._aplica_estudo(b, dna, moedas, rel)
                self.estudando = None
            except Exception as e:  # o estudo nunca derruba o motor
                self.estudando = None
                self.err(f"estudo: {e}")
                time.sleep(5)

    def _escolhe_estudo(self):
        devidos = []
        for b in self.bots():
            if b["pos"]:
                continue
            quando = b["next_study"] if b["training"] else b["review_at"]
            if quando <= now():
                devidos.append((quando, b))
        for _, b in sorted(devidos, key=lambda x: x[0]):
            universo = self.universo_treino(b)
            if universo:
                return b, universo, self.spreads()
            b["next_study"] = now() + 60
        return None

    def training(self):
        """Mantido por compatibilidade: o estudo agora roda em paralelo (iniciar_estudo)."""
        return

    def _aplica_estudo(self, b, dna, moedas, rel):
        if True:
            b["dna"] = dna
            b["coins_estudo"] = moedas  # moedas do estágio prático enquanto ainda estuda
            b["sessoes"] = b.get("sessoes", 0) + 1
            b["curva"] = (b.get("curva", []) + [rel["nota"]])[-40:]
            b["estudo"] = rel
            self.s["ent"]["sessoes"] += 1
            if rel["mudou"]:
                b.setdefault("learned", []).append({"ts": rel["ts"], "mudou": rel["mudou"]})
                b["learned"] = b["learned"][-10:]
            esp = ", ".join(rel["moedas"]) or "nenhuma ainda"
            if rel["formado"]:
                # especialidade = moedas do estudo + as que ele provou ao vivo, menos as que ele evita
                vivas = [m for m, r in b.get("aovivo", {}).items() if r["n"] >= config.APRENDE_MIN_OPS and r["pnl"] > 0]
                evita = set(b.get("evita", []))
                b["coins"] = [m for m in dict.fromkeys(vivas + moedas) if m not in evita][:6] or moedas
                b["review_at"] = now() + config.REVIEW_EVERY
                if b["training"]:
                    b["training"], b["formado"] = False, True
                    self.s["ent"]["formaturas"] += 1
                    self.log(f"{b['name']} se formou depois de {b['sessoes']} {'sessão' if b['sessoes'] == 1 else 'sessões'} de estudo e começa a operar. "
                             f"Especialidade: {esp} ({LADO[b['lado']]}). Prova final: PF {rel['prova']['pf']:.2f} "
                             f"em {rel['prova']['n']} op.", "promo")
                    self.news(f"{b['name']} se forma no centro de treinamento e começa a operar")
                elif rel["mudou"]:
                    self.log(f"{b['name']} se aperfeiçoou no estudo diário: {mudancas(rel['mudou'])}", "promo")
            else:
                b["next_study"] = now() + config.TRAIN_EVERY
                if not b["training"] and (b.get("placar") or {}).get("total", 0) > 0:
                    b["review_at"] = now() + config.REVIEW_EVERY  # lucrando ao vivo: continua operando, só não mudou a estratégia
                elif not b["training"]:
                    b["training"] = True
                    b["andar_desde"] = now()
                    self.s["ent"]["voltas"] += 1
                    self.log(f"{b['name']} não passou na prova do estudo diário e voltou ao treinamento para se aperfeiçoar", "demo")
                elif b["sessoes"] % 6 == 0:
                    self.log(f"{b['name']} segue estudando ({b['sessoes']} sessões, nota {rel['nota']:+.2f}). "
                             f"Melhores moedas até agora: {esp}", "")

    def roll_day(self):
        k = today_key()
        if k != self.s["day"]:
            self.s["day"] = k
            for b in self.bots():
                b["day"] = {"pnl": 0.0, "done": None}
                b["streak"] = 0
                b["trades_today"] = 0
            self.s["c"]["real_day"] = 0.0
            self.s["company_stop"] = False
            if week_key() != self.s["week"]:
                self.s["week"] = week_key()
                self.s["c"]["real_week"] = 0.0
            elif self.s["c"]["real_week"] <= -config.CAPITAL * config.WEEKLY_LOSS_PCT / 100:
                self.s["company_stop"] = True
            self.log("Novo dia: metas e limites diários zerados", "hire")
            self.news("Começa um novo dia de pregão na Walker Jhol")

    # ------------------------------------------------------------ operações
    def try_enter(self, b):
        tf = b["dna"]["tf"]
        syms = self.universe(b)
        if not syms:
            return
        # avalia só quando fechou um candle novo no tempo gráfico do bot
        bar = int(now() // TF_SEC[tf])
        if bar == b["last_bar"]:
            return
        b["last_bar"] = bar
        b["state"] = "analisando"
        if self.block_reason(b):
            return
        if not b["training"]:
            syms = [x for x in syms if self.clima_ok(b, x)]
        esp = [x for x in syms if x in b.get("coins", [])]
        resto = [x for x in syms if x not in esp]
        random.shuffle(resto)
        syms = esp + resto
        olhadas = []
        rapida = None  # melhor leitura do gráfico, caso a estratégia não dê sinal em nenhuma moeda
        pode_rapida = (config.LEITURA_RAPIDA and b["floor"] < config.TESTNET_FLOOR and not self.posicoes(b))
        for s in syms:
            try:
                c = self.candles(s, tf)
            except binance.BinanceError as e:
                self.err(e); continue
            if len(c) < 220:
                continue
            olhadas.append(s[:-4])
            for ld in self.lados(b):
                if not self.lado_ok(b, s, ld):
                    continue
                if getattr(config, "FILTRO_CURTO", False) and self.lado_travado(b, ld, s):
                    continue
                if diagnostico.bloqueado(self, b["dept"], ld, self.tendencia_curta(s)[0]):
                    continue  # a base de dados mostrou que essa combinação perde
                # no máximo 2 bots no mesmo lado da mesma moeda (não concentra o risco)
                if not config.MOEDA_UNICA and sum(1 for p in self.todas_posicoes() if p["s"] == s and p["lado"] == ld) >= config.MAX_POR_MOEDA_LADO:
                    continue
                if not config.MOEDA_UNICA and any(p["s"] == s for p in self.posicoes(b)):  # não repete moeda que ele já opera
                    continue
                if pode_rapida:
                    nt = leitura_rapida(c, ld)
                    if nt >= config.LEITURA_RAPIDA_NOTA and (rapida is None or nt > rapida[0]):
                        rapida = (nt, s, ld, c)
                if sinais(b["dept"], c, b["dna"], ld)[-1]:
                    porque = descreve(c, ld)
                    if b["dept"] == "leitura":
                        try:
                            comp, vend = binance.livro(s)
                            razao = comp / vend if vend else 1.0
                            a_favor = razao if ld == "long" else (1 / razao if razao else 1.0)
                            if a_favor < 0.9:  # livro contra a operação: não entra
                                continue
                            porque += f" · livro {a_favor:.1f}× a favor"
                        except binance.BinanceError:
                            pass
                    self.registra_analise(b, tf, olhadas, s[:-4] + (" long" if ld == "long" else " short"))
                    if getattr(config, "RITMO", False):
                        # não entra direto: passa pela análise completa e disputa a próxima entrada da empresa
                        pts, nt = self.analisa_entrada(b, s, ld, c)
                        b["analise"]["nota"] = round(nt)
                        if nt >= config.NOTA_MIN:
                            self._cands.append((nt, b, s, ld, porque + " · " + analise.texto(pts, nt), pts))
                        return
                    self.enter(b, s, ld, porque)
                    return
        if rapida:
            nt, s, ld, c = rapida
            self.registra_analise(b, tf, olhadas, s[:-4] + (" long" if ld == "long" else " short") + " (leitura)")
            self.enter(b, s, ld, f"leitura rápida do gráfico (nota {nt:.0f}) · " + descreve(c, ld))
            return
        if getattr(config, "RITMO", False) and getattr(config, "NOTA_ANALISE_PURA", 0):
            # sem sinal da estratégia: só entra se a análise completa for forte
            melhor = None
            for s in syms:
                try:
                    c = self.candles(s, tf)
                except binance.BinanceError:
                    continue
                if len(c) < 220:
                    continue
                for ld in self.lados(b):
                    if not self.curto_ok(s, ld) or self.lado_travado(b, ld, s):
                        continue
                    if sum(1 for p in self.todas_posicoes() if p["s"] == s and p["lado"] == ld) >= config.MAX_POR_MOEDA_LADO:
                        continue
                    if diagnostico.bloqueado(self, b["dept"], ld, self.tendencia_curta(s)[0]):
                        continue
                    pts, nt = self.analisa_entrada(b, s, ld, c)
                    if melhor is None or nt > melhor[0]:
                        melhor = (nt, s, ld, pts)
            if melhor:
                nt, s, ld, pts = melhor
                b["analise"]["nota"] = round(nt)
                if nt >= config.NOTA_ANALISE_PURA:
                    self.registra_analise(b, tf, olhadas, s[:-4] + (" long" if ld == "long" else " short") + " (análise)")
                    b["analise"]["nota"] = round(nt)
                    self._cands.append((nt - 5, b, s, ld, "análise forte, sem sinal da estratégia · " + analise.texto(pts, nt), pts))
                    return
        self.registra_analise(b, tf, olhadas, None)

    def aprende_ao_vivo(self, b, sym, net):
        """Cada operação fechada ensina o bot: moeda boa entra na especialidade, moeda ruim ele evita."""
        av = b.setdefault("aovivo", {})
        r = av.setdefault(sym, {"n": 0, "pnl": 0.0, "w": 0})
        r["n"] += 1; r["pnl"] = round(r["pnl"] + net, 4); r["w"] += net > 0
        if r["n"] < config.APRENDE_MIN_OPS:
            return
        nome = sym[:-4]
        if r["pnl"] > 0 and sym not in b["coins"]:
            b["coins"] = (b["coins"] + [sym])[-6:]
            if sym in b.get("evita", []):
                b["evita"].remove(sym)
            self.log(f"{b['name']} aprendeu ao vivo que vai bem em {nome} ({r['n']} op., {money(r['pnl'])}) e passou a se especializar nela", "promo")
        elif r["pnl"] < 0 and sym not in b.setdefault("evita", []):
            b["evita"].append(sym)
            if sym in b["coins"] and len(b["coins"]) > 1:
                b["coins"].remove(sym)
            self.log(f"{b['name']} aprendeu ao vivo que não vai bem em {nome} ({r['n']} op., {money(r['pnl'])}) e parou de operar essa moeda", "demo")

    def registra_analise(self, b, tf, moedas, sinal):
        """Guarda a última análise do bot (para o painel) e conta as análises da empresa."""
        b["analise"] = {"ts": now(), "tf": tf, "moedas": moedas[:6], "n": len(moedas), "sinal": sinal}
        c = self.s["c"]
        c["analises"] = c.get("analises", 0) + len(moedas)

    def _pnl_24h(self, por):
        return {l[por]: l for l in db.consulta(f"SELECT {por}, COUNT(*) n, SUM(pnl) pnl FROM trades WHERE ts_fecha >= ? GROUP BY {por}",
                                               (now() - 86400,))}

    def muda_estrategia(self, bot_id, acao):
        """Ações do dono no agente selecionado (botões do painel)."""
        b = next((x for x in self.bots() if x["id"] == bot_id), None)
        if not b:
            return False
        res = self._pnl_24h("bot_id")
        nome = b["name"]
        if acao == "reestudar":
            if b["training"]:
                b["next_study"] = now()
            else:
                b["review_at"] = now()
            self.log(f"Dono mandou {nome} reestudar agora", "auth")
        elif acao == "copiar_melhor":
            colegas = [x for x in self.bots() if x["dept"] == b["dept"] and x is not b and res.get(x["id"], {}).get("pnl", 0) > 0]
            if not colegas:
                return False
            mb = max(colegas, key=lambda x: res[x["id"]]["pnl"])
            b["dna"] = mutate(dict(mb["dna"]))
            b["andar_desde"] = now()
            self.log(f"Dono mandou {nome} copiar a estratégia de {mb['name']} ({money(res[mb['id']]['pnl'])} em 24 h)", "auth")
        elif acao == "trocar_setor":
            por_dept = self._pnl_24h("dept")
            opcoes = sorted((d for d in por_dept if d != b["dept"] and d in DEPT_NAME and por_dept[d]["pnl"] > 0),
                            key=lambda d: -por_dept[d]["pnl"])
            if not opcoes:
                return False
            novo = opcoes[0]
            colegas = [x for x in self.bots() if x["dept"] == novo]
            melhor = max(colegas, key=lambda x: res.get(x["id"], {}).get("pnl", 0)) if colegas else None
            antigo = b["dept"]
            b["dept"] = novo
            b["dna"] = mutate(dict(melhor["dna"])) if melhor else make_dna(novo)
            b["review_at"] = now()
            b["andar_desde"] = now()
            self.log(f"Dono trocou a estratégia de {nome}: {DEPT_NAME[antigo]} → {DEPT_NAME[novo]} "
                     f"(o setor que mais lucra em 24 h: {money(por_dept[novo]['pnl'])})", "auth")
        elif acao == "reserva":
            self.s["escalados"] = [i for i in (self.s.get("escalados") or []) if i != bot_id]
            self.log(f"Dono mandou {nome} para a reserva", "auth")
        elif acao == "escalar":
            esc = self.s.get("escalados") or []
            if bot_id not in esc:
                self.s["escalados"] = esc + [bot_id]
            self.log(f"Dono escalou {nome} para operar", "auth")
        else:
            return False
        return True

    def escala(self):
        """Escolhe quem opera: os melhores das últimas 24 h (fechadas + em aberto). Entre ESCALA_MIN e ESCALA_MAX."""
        linhas = db.consulta("SELECT bot_id, COUNT(*) n, SUM(pnl) pnl FROM trades WHERE ts_fecha >= ? GROUP BY bot_id", (now() - 86400,))
        res = {l["bot_id"]: l for l in linhas}
        rank = []
        for b in self.bots():
            r = res.get(b["id"], {"n": 0, "pnl": 0.0})
            aberto = 0.0
            for p in self.posicoes(b):
                lado = p.get("lado", "long")
                bid, ask = self.book.get(p["s"], (0, 0))
                aberto += resultado(lado, p["entry"], (bid if lado == "long" else ask) or p["entry"], p["amount"], (now() - p["ts"]) / 3600)
            nota_estudo = ((b.get("estudo") or {}).get("nota") or 0) * 0.1  # desempate: quem foi melhor no estudo
            rank.append((r["pnl"] + aberto + nota_estudo, r["n"], b, r["pnl"] + aberto))
        rank.sort(key=lambda x: -x[0])
        positivos = sum(1 for x in rank if x[3] > 0)  # no lucro de verdade (sem contar a nota de estudo)
        n = max(config.ESCALA_MIN, min(config.ESCALA_MAX, positivos))
        antes = set(self.s.get("escalados") or [])
        esc = [b["id"] for _, _, b, _ in rank[:n]]
        self.s["escalados"] = esc
        self._top_ids = {b["id"] for _, _, b, real in rank[:config.TOP_DUAS_OPS] if real > 0}
        entram = [b["name"] for _, _, b, _ in rank[:n] if b["id"] not in antes]
        saem = [b["name"] for b in self.bots() if b["id"] in antes and b["id"] not in esc]
        self.log(f"Escalação: {n} bots operando ({positivos} no lucro em 24 h)" + (f" · entram {', '.join(entram[:6])}" if entram and antes else "")
                 + (f" · vão para a reserva {', '.join(saem[:6])}" if saem else ""), "hire")

    def corta_piores(self):
        """Tira da empresa quem está no prejuízo nas últimas 24 h (os piores primeiro) e não repõe a vaga.
        Também marca os que mais lucram, que ganham preferência e uma operação extra."""
        linhas = db.consulta("SELECT bot_id, COUNT(*) n, SUM(pnl) pnl FROM trades WHERE ts_fecha >= ? GROUP BY bot_id", (now() - 86400,))
        res = {l["bot_id"]: l for l in linhas}
        rank = []
        for b in self.bots():
            r = res.get(b["id"], {"n": 0, "pnl": 0.0})
            aberto = sum(resultado(p.get("lado", "long"), p["entry"],
                                   (self.book.get(p["s"], (0, 0))[0 if p.get("lado", "long") == "long" else 1] or p["entry"]),
                                   p["amount"], (now() - p["ts"]) / 3600) for p in self.posicoes(b))
            rank.append((r["pnl"] + aberto, r["n"], b))
        rank.sort(key=lambda x: x[0])
        self._top_ids = {b["id"] for tot, n, b in rank[-config.TOP_DUAS_OPS:] if tot > 0}
        sai = [x for x in rank if x[1] >= config.CORTE_MIN_OPS and x[0] < 0][:config.CORTE_MAX]
        sai = sai[:max(0, len(self.bots()) - config.MIN_BOTS)]
        fechadas = self.s.setdefault("vagas_fechadas", {})
        for tot, n, b in sai:
            for p in self.posicoes(b):
                lado = p.get("lado", "long")
                bid, ask = self.book.get(p["s"], (0, 0))
                self.close(b, (bid if lado == "long" else ask) or p["entry"], "bot removido por desempenho", p)
            self.s["bots"].remove(b)
            fechadas[b["dept"]] = fechadas.get(b["dept"], 0) + 1
            self.s["c"]["fire"] += 1
            self.log(f"{b['name']} saiu da empresa por desempenho: {money(tot)} em {n} operações nas últimas 24 h", "fire")
        if sai:
            self.news(f"Walker Jhol enxuga a equipe: {len(sai)} bots com pior resultado saem; ficam {len(self.bots())}")

    def enxuga_se_pedido(self):
        """Comando do dono: criar o arquivo data/enxugar mantém só os bots no verde (resultado positivo nas
        últimas 24 h, contando as operações abertas). Os outros saem e a vaga não é reposta."""
        flag = os.path.join(self.data_dir, "enxugar")
        if not os.path.exists(flag):
            return
        os.remove(flag)
        res = self._pnl_24h("bot_id")
        rank = []
        for b in self.bots():
            aberto = 0.0
            for p in self.posicoes(b):
                lado = p.get("lado", "long")
                bid, ask = self.book.get(p["s"], (0, 0))
                aberto += resultado(lado, p["entry"], (bid if lado == "long" else ask) or p["entry"], p["amount"], (now() - p["ts"]) / 3600)
            rank.append((res.get(b["id"], {}).get("pnl", 0.0) + aberto, b))
        verdes = [b for tot, b in rank if tot > 0]
        if not verdes:
            self.log("Comando enxugar: ninguém está no verde agora; a equipe ficou como estava", "auth")
            return
        fechadas = self.s.setdefault("vagas_fechadas", {})
        sairam = []
        for tot, b in rank:
            if tot > 0:
                continue
            for p in self.posicoes(b):
                lado = p.get("lado", "long")
                bid, ask = self.book.get(p["s"], (0, 0))
                self.close(b, (bid if lado == "long" else ask) or p["entry"], "bot removido (fora do verde)", p)
            self.s["bots"].remove(b)
            fechadas[b["dept"]] = fechadas.get(b["dept"], 0) + 1
            sairam.append(b["name"])
        self.s["escalados"] = [b["id"] for b in verdes]
        self.s["escala_at"] = now()
        self.log(f"Comando enxugar: ficam só os {len(verdes)} no verde ({', '.join(b['name'] for b in verdes)}); "
                 f"saíram {len(sairam)}", "auth")
        self.news(f"Base 1 enxuga a equipe: ficam só os {len(verdes)} agentes no verde")

    def reseta_se_pedido(self):
        """Comando do dono: criar o arquivo data/resetar começa tudo do zero (banca de volta ao valor inicial,
        resultados, base de dados, comitê e escalação). Os robôs continuam, com a estratégia que já estudaram."""
        flag = os.path.join(self.data_dir, "resetar")
        if not os.path.exists(flag):
            return
        os.remove(flag)
        for b in self.bots():
            b["pos"], b["extras"] = None, []
            for k, v in (("hist", []), ("estagio", []), ("pnl", 0.0), ("total", 0), ("floor_trades", 0), ("peak", 0.0),
                         ("max_dd", 0.0), ("placar", None), ("alav_stats", {}), ("aulas", []), ("aovivo", {}), ("evita", []),
                         ("mestre", None), ("lado_mestre", None), ("floor", 0), ("streak", 0), ("trades_today", 0)):
                b[k] = v
            b["andar_desde"] = now()
            b["day"] = {"pnl": 0.0, "done": None}
        self.s["carteira"] = {"inicial": config.DEMO_SALDO, "saldo": config.DEMO_SALDO, "rodada": 1, "inicio_rodada": now(),
                              "ops_rodada": 0, "pico_rodada": config.DEMO_SALDO, "reinicios": []}
        self.s["c"] = {k: (0.0 if isinstance(v, float) else 0) for k, v in self.s["c"].items()}
        for k, v in (("trades", []), ("equity", []), ("comite", {"aprovadas": 0, "rejeitadas": 0, "aguardar": 0, "ultimas": []}),
                     ("auditoria", None), ("diag", None), ("bloqueios", {}), ("regras_log", []), ("pesos_analise", {}),
                     ("aguardando", {}), ("rejeitadas_rec", {}), ("escalados", None), ("vagas_fechadas", {})):
            self.s[k] = v
        self.s.pop("funding", None)
        self.s["escala_at"] = now() - config.ESCALA_A_CADA + 300  # nova escalação em 5 min
        self.s["corte_at"] = now()
        if hasattr(self, "funding"):
            del self.funding
        for t in ("trades", "avaliacoes", "equity"):
            db.consulta(f"DELETE FROM {t}")
        if db._conn is not None:
            with db._lock:
                db._conn.commit()
        self.contrata_novos()
        self.log(f"RESET: tudo começa do zero. Banca de volta a ${config.DEMO_SALDO:.2f}, resultados e base de dados apagados", "auth")
        self.news("Base 1 recomeça do zero: banca nova e histórico limpo")

    def fecha_antigas_se_pedido(self):
        """Comando do dono: criar o arquivo data/fechar_antigas encerra, a preço de mercado, todas as
        operações antigas (abertas no modo "só fecha no lucro")."""
        flag = os.path.join(self.data_dir, "fechar_antigas")
        if not os.path.exists(flag):
            return
        os.remove(flag)
        n, total = 0, 0.0
        for b in list(self.bots()):
            for p in self.posicoes(b):
                if not p.get("legado"):
                    continue
                lado = p.get("lado", "long")
                bid, ask = self.book.get(p["s"], (0, 0))
                px = (bid if lado == "long" else ask) or p["entry"]
                total += resultado(lado, p["entry"], px, p["amount"], (now() - p["ts"]) / 3600)
                self.close(b, px, "encerrada pelo dono", p)
                n += 1
        self.log(f"Comando do dono: {n} operações antigas encerradas ({money(total)})", "auth")
        self.news(f"Dono encerra {n} operações antigas: o comitê do Master Chef assume com stop técnico")

    def lado_da_tendencia(self, s):
        """Lado permitido pela tendência da moeda (15 min, 1 h e 4 h). None = sem direção clara, não opera."""
        cache = getattr(self, "_tend_cache", {})
        hit = cache.get(s)
        if hit and now() - hit[0] < 60:
            return hit[1]
        import pesquisa
        try:
            t15 = pesquisa._tend(self.candles(s, "15m"), 20, 50)
            t1h = pesquisa._tend(self.candles(s, "1h"), 20, 50)
            t4h = pesquisa._tend(self.candles(s, "4h"), 20, 50)
        except binance.BinanceError:
            return None
        ts = [t15, t1h, t4h]
        altas, quedas = ts.count("alta"), ts.count("queda")
        if altas >= 2 and quedas == 0:
            lado = "long"
        elif quedas >= 2 and altas == 0:
            lado = "short"
        elif t15 == t1h == "alta" and t4h != "queda":
            lado = "long"
        elif t15 == t1h == "queda" and t4h != "alta":
            lado = "short"
        else:
            lado = None
        cache[s] = (now(), lado)
        self._tend_cache = cache
        return lado

    def comite_decide(self):
        """Protocolo Master Chef: as melhores oportunidades passam pelo comitê; só a aprovada entra."""
        bonus = lambda b: max(-10.0, min(10.0, 2 * (b.get("placar") or {}).get("total", 0)))  # quem lucra tem preferência
        cands = sorted(self._cands, key=lambda x: -(x[0] + bonus(x[1])))[:config.COMITE_TOP]
        aprovadas = 0
        cart = self.carteira()
        pico = max(self.s["carteira"].get("pico_rodada", cart["inicial"]), cart["saldo"])
        aguard = {k: t for k, t in (self.s.get("aguardando") or {}).items() if now() - t < 240}
        cm = self.s.setdefault("comite", {"aprovadas": 0, "rejeitadas": 0, "aguardar": 0, "ultimas": []})
        abertas = self.todas_posicoes()
        fi = self.funding.info() if hasattr(self, "funding") else {}
        taxas_f = {x["moeda"]: x["rate"] for x in (fi.get("lista") or [])}
        rec = {k: t for k, t in (self.s.get("rejeitadas_rec") or {}).items() if now() - t < 180}
        recentes = {k: t for k, t in (self.s.get("entradas_recentes") or {}).items() if now() - t < config.SEM_REPETIR_SEG}
        for nt, b, s, ld, porque, pts in cands:
            if getattr(config, "SO_TENDENCIA", False):
                ok_lado = self.lado_da_tendencia(s)
                if ld != ok_lado:
                    continue  # contra a tendência (ou moeda sem direção): não entra, em nenhum modo
            if getattr(config, "INVERTER", False):
                # estratégia invertida: onde a estratégia do agente manda comprar, ele vende (e vice-versa)
                porque = f"INVERTIDA (a estratégia dizia {'compra' if ld == 'long' else 'venda'}) · " + porque
                ld = "short" if ld == "long" else "long"
            if rec.get(f"{b['id']}|{s}|{ld}"):
                continue  # rejeitada há menos de 3 min: não reavalia a mesma coisa
            if f"{s}|{ld}" in recentes:
                continue  # alguém já entrou nessa moeda e lado há pouco: ninguém entra igual
            if sum(1 for p in abertas if p["s"] == s and p.get("lado") == ld) >= config.MAX_POR_MOEDA_LADO:
                continue
            try:
                c1, c5, c15 = self.candles(s, "1m"), self.candles(s, "5m"), self.candles(s, "15m")
                c60 = self.candles(s, "1h")
            except binance.BinanceError:
                continue
            bid, ask = self.book.get(s, (0, 0))
            chave = f"{b['id']}|{s}|{ld}"
            base = s.replace("1000", "")[:-4]
            escolha = self.escolhe_alav(b, nt)
            for alav in [x for x in sorted(config.ALAVANCAGENS, reverse=True) if x <= escolha]:
              rel = comite.avaliar({
                "lado": ld, "preco": (ask if ld == "long" else bid) or c1[-1]["c"], "c1": c1, "c5": c5, "c15": c15, "c60": c60,
                "nota": nt, "pontos": pts, "tese": f"{b['name']} ({DEPT_NAME[b['dept']]}): {porque}", "bid": bid, "ask": ask,
                "moeda": s, "btc_tend5": self.tendencia_curta("BTCUSDT")[0], "funding": taxas_f.get(base),
                "notional": config.DEMO_MARGEM * alav, "margem": config.DEMO_MARGEM, "banca": cart["saldo"], "pico": pico,
                "exposicao": cart["em_uso"], "mesmo_lado": sum(1 for p in abertas if p.get("lado") == ld),
                "aguardando": chave in aguard, "aprendizado": getattr(config, "MODO_APRENDIZADO", False),
                "vetos": {k: v["veto"] for k, v in ((self.s.get("auditoria") or {}).get("vetos") or {}).items()},
                "livre": getattr(config, "DEMO_LIVRE", False)})
              if not any(x.startswith("stop perto") for x in rel.get("problemas_risco", [])):
                  break  # com essa alavancagem o stop vem antes da liquidação
            rel["escolha_alav"] = escolha
            rel["confianca"] = self.calibracao(rel["qualidade"])
            rel["agentes_favor"] = [f"{b['name']} (tese)"] + [n for n, v in (("Contra", rel["votos"]["contra"]), ("Dados", rel["votos"]["dados"]), ("Risco", rel["votos"]["risco"])) if v == "APROVA"]
            rel["agentes_contra"] = [n for n, v in (("Contra", rel["votos"]["contra"]), ("Dados", rel["votos"]["dados"]), ("Risco", rel["votos"]["risco"])) if v != "APROVA"]
            aid = db.grava_avaliacao({"ts": now(), "bot": b["name"], "bot_id": b["id"], "dept": b["dept"], "moeda": s, "lado": ld,
                                      "preco": rel["preco"], "nota": nt, "qualidade": rel["qualidade"], "decisao": rel["decisao"],
                                      "motivo": rel["motivo"], "votos": rel["votos"], "relatorio": rel, "stop": rel["stop"],
                                      "alvo": rel["alvo"], "rr": rel["rr"]})
            rel.update({"ts": now(), "bot": b["name"], "bot_id": b["id"], "id": aid})
            cm["ultimas"] = (cm["ultimas"] + [rel])[-25:]
            if rel["decisao"] == "AGUARDAR":
                cm["aguardar"] += 1
                aguard[chave] = now()
                continue
            if rel["decisao"] == "REJEITADA":
                cm["rejeitadas"] += 1
                rec[chave] = now()
                continue
            cm["aprovadas"] += 1
            aguard.pop(chave, None)
            self.s["ultima_entrada"] = now()
            self.enter(b, s, ld, f"Master Chef aprovou ({alav}x, qualidade {rel['qualidade']:.0f}, R/R {rel['rr']:.2f}) · " + porque, pts,
                       plano={"entrada": rel["preco"], "stop": rel["stop"], "alvo": rel["alvo"], "aval_id": aid, "qualidade": rel["qualidade"],
                              "alav": alav})
            self.log(f"Master Chef APROVOU {b['name']}: {'compra' if ld == 'long' else 'venda'} {s[:-4]} {alav}x · qualidade {rel['qualidade']:.0f} · "
                     f"R/R {rel['rr']:.2f} · stop {rel['stop_pct']:.2f}%", "promo")
            aprovadas += 1
            recentes[f"{s}|{ld}"] = now()
            abertas = self.todas_posicoes()
            cart = self.carteira()
            if aprovadas >= getattr(config, "APROVA_POR_CICLO", 1):
                break
        self.s["aguardando"] = aguard
        self.s["rejeitadas_rec"] = rec
        self.s["entradas_recentes"] = recentes

    def calibracao(self, qualidade):
        """Acerto REAL observado nas operações do comitê com qualidade parecida (sem isso, não há confiança estatística)."""
        lo = (qualidade // 10) * 10
        r = db.consulta("SELECT pnl FROM trades WHERE qualidade >= ? AND qualidade < ?", (lo, lo + 10))
        if len(r) < 20:
            return f"sem calibração ainda ({len(r)} de 20 operações nessa faixa de qualidade {lo:.0f}–{lo + 10:.0f})"
        w = sum(1 for x in r if x["pnl"] > 0)
        return f"acerto observado {w / len(r) * 100:.0f}% em {len(r)} operações com qualidade {lo:.0f}–{lo + 10:.0f}"

    def contexto(self, s, fatores):
        tend, var1h = self.tendencia_curta(s)
        return {"nota": round(analise.nota(fatores, self.s.get("pesos_analise", {})), 1) if fatores else None,
                "tend_5m": tend, "var1h": round(var1h, 3), "clima_1h": self.s["climas"].get(s, ["lateral", {}])[0],
                "hora": time.localtime().tm_hour}

    def analisa_entrada(self, b, s, ld, c1):
        """Checklist completo da entrada (veja analise.py). Devolve (pontos, nota 0-100)."""
        try:
            c5 = self.candles(s, "5m")
            c15 = self.candles(s, "15m")
        except binance.BinanceError:
            c5 = c15 = []
        if ld == "short":
            c1, c5, c15 = espelho(c1), espelho(c5) if c5 else c5, espelho(c15) if c15 else c15
        chave = (s, ld, c1[-1]["t"] if c1 else 0)
        base = self._pts_cache.get(chave)
        hist_lado = [t for t in (b.get("hist", []) + b.get("estagio", [])) if t.get("lado") == ld][-8:]
        if base is not None:
            pts = dict(base)
            ult = hist_lado[-8:]
            pts["memoria"] = (sum(1 for t in ult if t["pnl"] > 0) / len(ult)) if ult else 0.5
            return pts, analise.nota(pts, self.s.setdefault("pesos_analise", {}))
        lv = self._livro.get(s)
        if lv is None:
            try:
                comp, vend = binance.livro(s)
                lv = comp / vend if vend else 1.0
            except binance.BinanceError:
                lv = 1.0
            self._livro[s] = lv
        razao = lv if ld == "long" else (1 / lv if lv else 1.0)
        hist_lado = [t for t in (b.get("hist", []) + b.get("estagio", [])) if t.get("lado") == ld][-8:]
        pts = analise.pontos(c1, c5, c15, razao, hist_lado)
        self._pts_cache[chave] = pts
        return pts, analise.nota(pts, self.s.setdefault("pesos_analise", {}))

    def escolhe_alav(self, b, nota):
        """O agente escolhe a alavancagem: testa cada uma algumas vezes, depois fica com a que deu mais
        resultado médio para ele (às vezes arrisca outra, para continuar aprendendo)."""
        opc = config.ALAVANCAGENS
        st = b.setdefault("alav_stats", {})
        pouco = [a for a in opc if st.get(str(a), {}).get("n", 0) < 3]
        if pouco:
            return random.choice(pouco)
        if random.random() < 0.15:
            return random.choice(opc)
        melhor = max(opc, key=lambda a: st[str(a)]["pnl"] / st[str(a)]["n"])
        return melhor

    def enter(self, b, s, lado=None, porque="", fatores=None, plano=None):
        bid, ask = self.book.get(s, (0, 0))
        if not ask or not bid:
            try:
                bid, ask = binance.book_tickers({s}).get(s, (0, 0))
            except binance.BinanceError:
                return
            if not ask:
                return
        lado = lado or (b["lado"] if b["lado"] != "ambos" else "long")
        v = 1 if lado == "long" else -1
        px = ask if lado == "long" else bid  # compra pelo preço de venda; venda pelo preço de compra
        real = b["floor"] == config.TOP
        d = b["dna"]
        if real:
            # tamanho pelo risco: se bater o stop, perde no máximo RISK_PER_TRADE_PCT do capital
            max_risco = config.CAPITAL * config.RISK_PER_TRADE_PCT / 100
            amount = round(min(b["limits"]["amt"], max_risco / (d["stop"] / 100)), 2)
            if amount < config.MIN_ORDER:
                self.log(f"{b['name']} achou sinal em {s[:-4]}, mas o stop dessa estratégia arriscaria demais o seu capital. Ficou de fora", "demo")
                return
        margem, alav = None, 1
        if not real and getattr(config, "DEMO_ALAVANCAGEM", 0):
            # futuros com alavancagem: US$ 2 de margem x 15 = US$ 30 de posição
            margem = config.DEMO_MARGEM
            alav = config.DEMO_ALAVANCAGEM if s == "BTCUSDT" else getattr(config, "ALAV_MEME", config.DEMO_ALAVANCAGEM)
            if plano and plano.get("alav"):
                alav = plano["alav"]  # alavancagem escolhida pelo agente
            amount = round(margem * alav, 2)
            if margem > self.carteira()["livre"]:
                return  # sem saldo livre: espera alguma operação fechar
        elif b["training"]:
            amount = round(random.uniform(config.ENTRY_MIN, config.ENTRY_MAX), 2)  # estágio: saldo separado
        elif not real:
            # carteira demo: mesmo cálculo de uma conta real
            cart = self.carteira()
            risco = cart["saldo"] * config.DEMO_RISCO_PCT / 100
            teto = cart["saldo"] * config.DEMO_MAX_ENTRADA_PCT / 100
            amount = round(max(config.DEMO_MIN_ORDER, min(teto, risco / (d["stop"] / 100))), 2)
            if amount > cart["livre"]:
                return  # sem saldo livre: espera alguma operação fechar
        novo = {"s": s, "entry": px, "qty": amount / px, "amount": amount, "lado": lado, "porque": porque,
                "margem": margem or amount, "alav": alav, "fatores": fatores, "ctx": self.contexto(s, fatores), "mae": 0.0, "mfe": 0.0,
                    "tp": px * (1 + v * d["alvo"] / 100), "sl": px * (1 - v * d["stop"] / 100),
                    "be": px * (1 + v * d["be"] / 100) if d.get("be") else None, "be_ok": False,
                    "ts": now(), "checked": now() * 1000, "mode": "estagio" if b["training"] else self.mode(b["floor"]), "tf": d["tf"]}
        if plano:  # stop técnico e alvo aprovados pelo comitê (mesmas distâncias a partir do preço executado)
            ref = plano["entrada"]
            novo["sl"] = px * plano["stop"] / ref
            novo["tp"] = px * plano["alvo"] / ref
            novo["be"] = None
            novo["comite"] = True
            novo["hold_seg"] = config.HOLD_MAX
            novo["aval_id"] = plano.get("aval_id")
            novo["ctx"]["qualidade"] = plano.get("qualidade")
        if b["pos"]:
            b.setdefault("extras", []).append(novo)
        else:
            b["pos"] = novo
        b["state"] = "operando"
        b["trades_today"] += 1
        verbo = ("abriu LONG em" if lado == "long" else "abriu SHORT em") + (" (estágio)" if b["training"] else "")
        tam = f"${margem:.0f} × {alav}x" if margem else f"${amount:.2f}"
        self.log(f"{b['name']} {verbo} {s[:-4]} a {fmt(px)} ({tam}) · alvo {fmt(novo['tp'])} · stop {fmt(novo['sl'])}", "")

    def manage(self, b, p=None):
        p = p or b["pos"]
        if p is None or p.get("fechada"):
            return
        s = p["s"]
        lado = p.get("lado", "long")
        v = 1 if lado == "long" else -1
        exit_px, why = None, None
        if (getattr(config, "SO_LUCRO", False) or p.get("legado")) and p["mode"] != "real":
            # só fecha no lucro: assim que o lucro líquido (já com as taxas) chega ao mínimo, encerra
            bid, ask = self.book.get(s, (0, 0))
            sair = bid if lado == "long" else ask
            if not sair:
                return
            net = resultado(lado, p["entry"], sair, p["amount"], (now() - p["ts"]) / 3600)
            if getattr(config, "MOEDAS", None) and s not in self.moedas():
                self.close(b, sair, "fora das moedas escolhidas", p)
            elif net >= self.lucro_alvo(p):
                self.close(b, sair, "lucro", p)
            elif p.get("alav", 1) > 1 and net <= -1.0 * p.get("margem", p["amount"]):
                self.close(b, sair, "liquidação", p)  # a corretora fecha se a perda engolir a margem
            return
        try:
            m1c = getattr(self, "_m1", {}).get(s)
            if m1c and now() - m1c[0] < 3:
                m1 = m1c[1]
            else:
                m1 = binance.klines(s, "1m", 15)
                self._m1 = getattr(self, "_m1", {}); self._m1[s] = (now(), m1)
        except binance.BinanceError as e:
            self.err(e); return
        for k in m1:
            # ignora o minuto da entrada (a máxima/mínima pode ser de antes da operação)
            if k["t"] < p["ts"] * 1000 or k["T"] < p["checked"]:
                continue
            pior, melhor = (k["l"], k["h"]) if lado == "long" else (k["h"], k["l"])
            if (pior - p["sl"]) * v <= 0:  # se stop e alvo foram tocados no mesmo minuto, assume o pior
                exit_px, why = p["sl"] * (1 - v * config.SLIPPAGE), "stop loss"
                break
            if (melhor - p["tp"]) * v >= 0:
                exit_px, why = p["tp"], "stop de lucro"
                break
            if p.get("be") and not p["be_ok"] and (melhor - p["be"]) * v >= 0:
                be = preco_breakeven(p["entry"], lado)
                p["sl"] = max(p["sl"], be) if lado == "long" else min(p["sl"], be)
                p["be_ok"] = True
                self.log(f"{b['name']} levou o stop de {s[:-4]} para o empate: essa operação não dá mais prejuízo", "")
        p["checked"] = m1[-1]["t"] if m1 else p["checked"]
        bid, ask = self.book.get(s, (0, 0))
        sair = bid if lado == "long" else ask  # preço para encerrar agora
        if exit_px is None and sair and p.get("alav", 1) > 1:
            # liquidação: com alavancagem, se a perda chegar perto da margem a corretora fecha a posição
            if resultado(lado, p["entry"], sair, p["amount"], 0) <= -1.0 * p.get("margem", p["amount"]):
                exit_px, why = sair, "liquidação"
        if exit_px is None and sair and getattr(config, "MOEDAS", None) and s not in self.moedas():
            exit_px, why = sair * (1 - v * config.SLIPPAGE), "fora das moedas escolhidas"  # sobra de antes da mudança
        if exit_px is None and sair:
            if (sair - p["sl"]) * v <= 0:
                exit_px, why = sair * (1 - v * config.SLIPPAGE), "stop loss"
            elif (sair - p["tp"]) * v >= 0:
                exit_px, why = p["tp"], "stop de lucro"
            elif now() - p["ts"] > (p.get("hold_seg") or b["dna"]["hold"] * TF_SEC[p["tf"]]):
                exit_px, why = sair * (1 - v * config.SLIPPAGE), "tempo"
            else:
                try:
                    if saidas_antecipadas(b["dept"], self.candles(s, p["tf"]), b["dna"], lado)[-1]:
                        exit_px, why = sair * (1 - v * config.SLIPPAGE), "sinal de saída"
                except binance.BinanceError:
                    pass
        if exit_px:
            self.close(b, exit_px, why, p)

    def close(self, b, px, why, p=None):
        """Fecha uma operação (pode ser chamado pelo ciclo ou pela checagem de 1 em 1 segundo)."""
        p = p or b["pos"]
        if p is None:
            return
        with self._fecha_lock:
            if p.get("fechada"):
                return  # já foi fechada pela outra checagem
            p["fechada"] = True
            self._close(b, px, why, p)

    def _close(self, b, px, why, p):
        self.tira_pos(b, p)
        b["state"] = "operando" if b["pos"] else "analisando"
        lado = p.get("lado", "long")
        net = resultado(lado, p["entry"], px, p["amount"], (now() - p["ts"]) / 3600)
        if p.get("aval_id"):
            db.atualiza_avaliacao(p["aval_id"], "lucro" if net > 0 else "prejuízo", round(net, 4))
        if p.get("comite") and p.get("alav"):
            st = b.setdefault("alav_stats", {}).setdefault(str(p["alav"]), {"n": 0, "pnl": 0.0, "w": 0})
            st["n"] += 1; st["pnl"] = round(st["pnl"] + net, 4); st["w"] += net > 0
        if p.get("fatores"):  # a empresa aprende quais pontos da análise acertam
            analise.aprende(self.s.setdefault("pesos_analise", {}), p["fatores"], net > 0)
        try:
            ctx = p.get("ctx") or {}
            db.grava_trade({"ts_abre": p["ts"], "ts_fecha": now(), "bot": b["name"], "bot_id": b["id"], "dept": b["dept"],
                            "andar": b["floor"], "treino": int(bool(b.get("training"))), "moeda": p["s"], "lado": lado,
                            "entrada": p["entry"], "saida": px, "valor": p["amount"], "margem": p.get("margem"),
                            "alav": p.get("alav", 1), "pnl": net, "motivo": why, "dur": now() - p["ts"], "nota": ctx.get("nota"),
                            "fatores": p.get("fatores"), "clima_1h": ctx.get("clima_1h"), "tend_5m": ctx.get("tend_5m"),
                            "var1h": ctx.get("var1h"), "hora": ctx.get("hora"), "mae": p.get("mae"), "mfe": p.get("mfe"),
                            "modo": p["mode"], "qualidade": ctx.get("qualidade")})
        except Exception as e:
            self.err(f"base de dados: {e}")
        if p["mode"] in ("demo", "estagio"):
            velas = config.REST_CANDLES_DEMO if net > 0 else config.REST_CANDLES_LOSS_DEMO
        else:
            velas = config.REST_CANDLES if net > 0 else config.REST_CANDLES_LOSS
        b["rest_until"] = now() + velas * TF_SEC[p["tf"]]
        c = self.s["c"]
        rec = {"s": p["s"], "entry": p["entry"], "exit": px, "pnl": net, "amount": p["amount"], "mode": p["mode"], "lado": lado,
               "porque": p.get("porque", ""),
               "why": why, "ts": now(), "dur": now() - p["ts"]}
        if p["mode"] == "estagio":
            # operação de estágio: fica no currículo do bot, separada do resultado oficial
            b.setdefault("estagio", []).append(rec); b["estagio"] = b["estagio"][-60:]
            c["estagio"] = c.get("estagio", 0.0) + net; c["estagio_ops"] = c.get("estagio_ops", 0) + 1
            c["estagio_wins"] = c.get("estagio_wins", 0) + (net > 0)
            # todos trabalham com a mesma banca demo: o estágio também mexe no saldo
            self.carteira()
            self.s["carteira"]["saldo"] = round(self.s["carteira"]["saldo"] + net, 6)
            self.s["carteira"]["ops_rodada"] = self.s["carteira"].get("ops_rodada", 0) + 1
            self.aprende_ao_vivo(b, p["s"], net)
            with open(os.path.join(self.data_dir, "operacoes.jsonl"), "a") as f:
                f.write(json.dumps({"bot": b["name"], "floor": b["floor"], **rec}) + "\n")
            self.s.setdefault("trades", []).append({"bot": b["name"], "id": b["id"], "dept": b["dept"], **rec})
            self.s["trades"] = self.s["trades"][-300:]
            self.log(f"{b['name']} (estágio) fechou {p['s'][:-4]} por {why}: {money(net)}", "promo" if net > 0 else "fire")
            self.confere_banca()
            self.forma_pelo_estagio(b)
            return
        self.aprende_ao_vivo(b, p["s"], net)
        b["total"] += 1; b["floor_trades"] += 1
        b["pnl"] += net; b["peak"] = max(b["peak"], b["pnl"]); b["max_dd"] = max(b["max_dd"], b["peak"] - b["pnl"])
        b["hist"].append(rec); b["hist"] = b["hist"][-60:]
        c["ops"] += 1; c["wins"] += net > 0
        if p["mode"] in ("demo", "testnet"):
            self.carteira()  # garante que existe
            self.s["carteira"]["saldo"] = round(self.s["carteira"]["saldo"] + net, 6)
            self.s["carteira"]["ops_rodada"] = self.s["carteira"].get("ops_rodada", 0) + 1
            self.confere_banca()
        if p["mode"] == "real":
            c["real"] += net; c["real_day"] += net; c["real_week"] += net
        else:
            c["pnl"] += net
        with open(os.path.join(self.data_dir, "operacoes.jsonl"), "a") as f:
            f.write(json.dumps({"bot": b["name"], "floor": b["floor"], **rec}) + "\n")
        # histórico da empresa para o painel: últimas operações e evolução do resultado (demo)
        self.s.setdefault("trades", []).append({"bot": b["name"], "id": b["id"], "dept": b["dept"], **rec})
        self.s["trades"] = self.s["trades"][-300:]
        if p["mode"] != "real":
            self.s.setdefault("equity", []).append([round(now()), round(c["pnl"], 4)])
            self.s["equity"] = self.s["equity"][-600:]
        verbo = "fechou o LONG em" if lado == "long" else "fechou o SHORT em"
        self.log(f"{b['name']} {verbo} {p['s'][:-4]} por {why}: {money(net)}", "promo" if net > 0 else "fire")
        if b["floor"] >= config.TESTNET_FLOOR:
            self.risk(b, net, p["mode"] == "real")
        self.evaluate(b)

    def risk(self, b, net, real):
        b["day"]["pnl"] += net
        b["streak"] = 0 if net > 0 else b["streak"] + 1
        if b["day"]["pnl"] >= b["limits"]["goal"]:
            b["day"]["done"] = "meta"
            self.log(f"{b['name']} bateu a meta do dia ({money(b['day']['pnl'])}) e encerrou o expediente", "promo")
        elif b["day"]["pnl"] <= -b["limits"]["loss"]:
            b["day"]["done"] = "limite"
            self.log(f"{b['name']} chegou à perda máxima do dia ({money(b['day']['pnl'])}) e parou até amanhã", "auth")
        elif b["streak"] >= config.STREAK_PAUSE:
            b["pause_until"] = now() + config.PAUSE_SECONDS
            b["streak"] = 0
            self.log(f"{b['name']} teve {config.STREAK_PAUSE} perdas seguidas e fez uma pausa de 30 min", "demo")
        if real:
            self.capital_guard()

    def capital_guard(self):
        c, cap = self.s["c"], config.CAPITAL
        if not self.s["company_stop"] and c["real_day"] <= -cap * config.DAILY_LOSS_PCT / 100:
            self.s["company_stop"] = True
            self.log(f"Perda real do dia chegou a {money(c['real_day'])} ({config.DAILY_LOSS_PCT:.0f}% do capital). Diretoria parada até amanhã", "auth")
            self.news("Walker Jhol atinge o limite de perda do dia e para o dinheiro real até amanhã")
        if not self.s["company_stop"] and c["real_week"] <= -cap * config.WEEKLY_LOSS_PCT / 100:
            self.s["company_stop"] = True
            self.log(f"Perda real da semana chegou a {money(c['real_week'])} ({config.WEEKLY_LOSS_PCT:.0f}% do capital). Diretoria parada até a próxima semana", "auth")
        if not self.s["floor_hit"] and cap + c["real"] < cap * config.FLOOR_PCT / 100:
            self.s["floor_hit"] = True
            for b in self.bots():
                if b["auth"] == "ok":
                    b["auth"] = "pending"
            self.log(f"Capital caiu para ${cap + c['real']:.2f}, abaixo do piso de ${cap * config.FLOOR_PCT / 100:.2f}. "
                     "Todo o dinheiro real parou e só volta com a sua autorização", "auth")
            self.news("Walker Jhol protege o capital: dinheiro real parado até o dono decidir")

    def lucro_alvo(self, p):
        """Lucro mínimo para fechar: começa em LUCRO_MIN_USD e diminui se a operação ficar parada (nunca negativo)."""
        alvo, idade = config.LUCRO_MIN_USD, now() - p["ts"]
        for seg, valor in getattr(config, "LUCRO_DECAI", []):
            if idade >= seg:
                alvo = min(alvo, valor)
        return alvo

    def resultado_andar(self, b):
        """Lucro/perda desde que o bot chegou no andar atual (ou no treinamento), com as operações em aberto."""
        desde = b.get("andar_desde", 0)
        feito = sum(t["pnl"] for t in b.get("hist", []) + b.get("estagio", []) if t.get("ts", 0) >= desde)
        aberto = 0.0
        for p in self.posicoes(b):
            lado = p.get("lado", "long")
            bid, ask = self.book.get(p["s"], (0, 0))
            px = (bid if lado == "long" else ask) or p["entry"]
            aberto += resultado(lado, p["entry"], px, p["amount"], (now() - p["ts"]) / 3600)
        return feito + aberto

    def forma_pelo_estagio(self, b):
        """Estagiário que lucra ao vivo se forma e vai para a mesa de Estagiário (andar T)."""
        if not getattr(config, "SOBE_PELO_LUCRO", False) or not b["training"]:
            return
        desde = b.get("andar_desde", 0)
        if len([t for t in b.get("estagio", []) if t.get("ts", 0) >= desde]) < config.SOBE_MIN_OPS:
            return
        if self.resultado_andar(b) >= config.SOBE_LUCRO:
            b["training"], b["formado"], b["floor"], b["floor_trades"] = False, True, 0, 0
            b["review_at"] = now() + config.REVIEW_EVERY
            b["andar_desde"] = now()
            self.s["ent"]["formaturas"] += 1
            self.log(f"{b['name']} lucrou no estágio e se formou: vai para a mesa de Estagiário", "promo")
            self.news(f"{b['name']} se forma pelo resultado ao vivo")

    def evaluate(self, b):
        f = b["floor"]
        st = stats(b["hist"][-20:])
        pl = b.get("placar") or {}
        if getattr(config, "SOBE_PELO_LUCRO", False) and not b["training"] and f < config.TESTNET_FLOOR:
            # quem lucra sobe, quem perde desce (conta também o resultado das operações em aberto)
            tot = self.resultado_andar(b)
            if tot >= config.SOBE_LUCRO and b["floor_trades"] >= config.SOBE_MIN_OPS and f + 1 < config.TESTNET_FLOOR:
                return self.move(b, f + 1, True)
            if tot <= -config.DESCE_PERDA:
                if f > 0:
                    return self.move(b, f - 1, False)
                b["training"], b["next_study"], b["floor_trades"] = True, now(), 0
                b["andar_desde"] = now()
                self.s["ent"]["voltas"] += 1
                self.log(f"{b['name']} está perdendo ({money(tot)}) e voltou ao centro de treinamento para aprender", "demo")
            return
        if f < config.TOP:
            q = config.REQ[f]
            if b["floor_trades"] >= q["min"] and st["wr"] >= q["wr"] and st["pf"] >= q["pf"]:
                return self.move(b, f + 1, True)
        if f > 0 and b["floor_trades"] >= config.DEMOTE_MIN and stats(b["hist"][-config.DEMOTE_LAST:])["pf"] < config.DEMOTE_PF:
            return self.move(b, f - 1, False)
        if f == 0 and b["floor_trades"] >= config.FIRE_MIN_TRADES:
            s14 = stats(b["hist"][-config.FIRE_MIN_TRADES:])
            if s14["pf"] < config.FIRE_PF:
                # ninguém é demitido: volta a estudar e se aperfeiçoar
                b["training"], b["next_study"], b["floor_trades"] = True, now(), 0
                self.s["ent"]["voltas"] += 1
                self.log(f"{b['name']} foi mal nas últimas operações (PF {s14['pf']:.2f}) e voltou ao centro de treinamento", "demo")

    def move(self, b, to, up):
        old = b["floor"]
        b["floor"], b["floor_trades"] = to, 0
        b["andar_desde"] = now()
        b["day"], b["streak"] = {"pnl": 0.0, "done": None}, 0
        cargo, label = config.FLOORS[to][1], config.FLOORS[to][0]
        if up:
            self.s["c"]["promo"] += 1
            self.log(f"{b['name']} foi promovido a {cargo} ({label} andar)", "promo")
            if to >= 4:
                self.news(f"{b['name']} é promovido a {cargo}")
        else:
            self.log(f"{b['name']} desceu para {cargo} ({label} andar)", "demo")
        if to == config.TOP:
            b["auth"] = "pending"
            self.log(f"{b['name']} chegou à Diretoria e aguarda sua autorização para operar com dinheiro real", "auth")
            self.news(f"{b['name']} chega à Diretoria e aguarda autorização do dono")
            if hasattr(self, "relatorio"):
                self.relatorio.aviso("Base 1: bot na Diretoria", f"{b['name']} chegou à Diretoria e aguarda sua autorização para operar com dinheiro real.", 5)
        elif old == config.TOP:
            b["auth"] = None

    def fire(self, b, motivo=None):
        self.s["c"]["fire"] += 1
        self.log(motivo or f"{b['name']} foi demitido (resultado {money(b['pnl'])}). A vaga vai para entrevista", "fire")
        self.s["bots"].remove(b)
        rank = sorted(self.bots(), key=lambda x: -(x["floor"] * 10 + stats(x["hist"][-20:])["pf"] + x["pnl"]))[:3]
        parent = random.choice(rank) if rank else None
        self.s["vagas"].append({"dept": parent["dept"] if parent else b["dept"],
                                "lado": parent["lado"] if parent else b["lado"],
                                "parent": parent["name"] if parent else None, "next": 0, "tentativas": 0})

    # ------------------------------------------------------------ ações do painel
    def authorize(self, bot_id, amt, goal, loss):
        b = next((x for x in self.bots() if x["id"] == bot_id), None)
        if not b or b["floor"] != config.TOP:
            return False
        b["limits"] = {"amt": min(config.CAPITAL / 4, max(config.MIN_ORDER, amt)), "goal": min(5.0, max(0.2, goal)), "loss": min(3.0, max(0.2, loss))}
        b["auth"] = "ok"
        b["day"] = {"pnl": 0.0, "done": None}
        if self.s["floor_hit"]:
            self.s["floor_hit"] = False
            self.log("Você liberou o dinheiro real de novo depois da parada pelo piso de capital", "auth")
        l = b["limits"]
        self.log(f"Você autorizou {b['name']}: entradas de ${l['amt']:.2f}, meta de ${l['goal']:.2f} e perda máxima de ${l['loss']:.2f} por dia", "auth")
        self.news(f"{b['name']} recebe autorização e começa a operar com dinheiro real")
        return True

    def suspend(self, bot_id):
        b = next((x for x in self.bots() if x["id"] == bot_id), None)
        if not b or b["auth"] != "ok":
            return False
        b["auth"] = "pending"
        self.log(f"Você suspendeu {b['name']}", "auth")
        return True

    # ------------------------------------------------------------ ciclo
    def cycle(self):
        self.roll_day()
        if now() - self.radar_at > config.RADAR_REFRESH or not self.s["majors"]:
            try:
                self.refresh_radar()
            except binance.BinanceError as e:
                self.err(e)
        try:
            # só as moedas que a empresa usa (e as das operações abertas), não as 2.000 da Binance
            usadas = set(self.s["majors"]) | set(self.s["novas"]) | set(self.s["memes"]) | {"BTCUSDT"}
            usadas |= {p["s"] for p in self.todas_posicoes()}
            usadas |= set(self.moedas())
            usadas.add("USDTBRL")  # cotação do dólar em reais, para mostrar o saldo em R$
            self.book = binance.book_tickers(usadas)
            self.check_panic()
        except binance.BinanceError as e:
            self.err(e); return
        self.reseta_se_pedido()
        self.enxuga_se_pedido()
        self.fecha_antigas_se_pedido()
        if now() - self.s.get("escala_at", 0) >= config.ESCALA_A_CADA:
            self.s["escala_at"] = now()
            try:
                self.escala()
            except Exception as e:
                self.err(f"escalação: {e}")
        if now() - self.s.setdefault("corte_at", now() - config.CORTE_A_CADA + 600) >= config.CORTE_A_CADA:
            self.s["corte_at"] = now()
            try:
                self.corta_piores()
            except Exception as e:
                self.err(f"corte: {e}")
        if not hasattr(self, "relatorio"):
            self.relatorio = relatorio.Relatorio(self)
        self.relatorio.talvez_enviar()  # resumo de hora em hora no celular (app ntfy)
        if not hasattr(self, "rel_diario"):
            self.rel_diario = relatorio_diario.RelatorioDiario(self)
        if not getattr(self, "_rel_diario_rodando", False):  # envio diário para o GitHub (em paralelo)
            def _rd():
                try:
                    self.rel_diario.talvez_enviar()
                finally:
                    self._rel_diario_rodando = False
            self._rel_diario_rodando = True
            threading.Thread(target=_rd, daemon=True, name="relatorio-diario").start()
        if not hasattr(self, "funding"):
            self.funding = funding.Funding(self)
        if not getattr(self, "_funding_rodando", False):  # lê as taxas em paralelo (internet não atrasa os robôs)
            def _f():
                try:
                    self.funding.tick()
                except Exception as e:
                    self.err(f"funding: {e}")
                finally:
                    self._funding_rodando = False
            self._funding_rodando = True
            threading.Thread(target=_f, daemon=True, name="funding").start()
        if now() - getattr(self, "diag_at", 0) > 600:
            self.diag_at = now()
            try:
                self.s["diag"] = diagnostico.calcula(self)
                diagnostico.auditar(self)
                for txt in diagnostico.regras(self):
                    self.log(f"Regra aprendida: {txt}", "auth")
                    self.s.setdefault("regras_log", []).append({"ts": now(), "texto": txt})
                    self.s["regras_log"] = self.s["regras_log"][-30:]
            except Exception as e:
                self.err(f"diagnóstico: {e}")
        if now() - getattr(self, "mestre_at", 0) > 120:
            self.mestre_at = now()
            try:
                for lic in mestre.avalia(self):
                    self.log(f"Mestre → {lic['bot']}: {lic['texto']}", "auth")
            except Exception as e:
                self.err(f"mestre: {e}")
        if now() - self.news_at > config.NOTICIAS_A_CADA:
            self.market_news()
        if now() - getattr(self, "clima_at", 0) > 600:
            self.update_climas()
        for x in self.panel_syms():  # gráficos dos painéis das salas (só baixa quando fecha um candle)
            try:
                self.candles(x, "5m")
            except binance.BinanceError:
                pass
        # 1) operações abertas primeiro: stops e alvos não podem esperar
        for b in [x for x in self.bots() if x["pos"]]:
            try:
                for p in self.posicoes(b):
                    self.manage(b, p)
            except Exception as e:  # um bot com problema não derruba a empresa
                self.err(f"{b['name']}: {e}")
        # 2) novas entradas: quem tem mais currículo escolhe a mesa primeiro quando as vagas estão cheias
        fila = sorted((x for x in self.bots() if len(self.posicoes(x)) < self.max_ops(x)),
                      key=lambda x: -(x["floor"] * 10 + ((x.get("entrevista") or {}).get("prova") or {}).get("pf", 0)))
        self._cands, self._livro, self._pts_cache = [], {}, {}
        for b in fila:
            try:
                self.try_enter(b)
            except Exception as e:
                self.err(f"{b['name']}: {e}")
        if self._cands and getattr(config, "COMITE", False):
            if now() - self.s.get("ultima_entrada", 0) >= config.ENTRADA_A_CADA:
                self.comite_decide()
        elif self._cands and now() - self.s.get("ultima_entrada", 0) >= config.ENTRADA_A_CADA:
            nt, b, s, ld, porque, pts = max(self._cands, key=lambda x: x[0])
            self.s["ultima_entrada"] = now()
            self.enter(b, s, ld, porque, pts)
            if len(self._cands) > 1:
                self.log(f"{len(self._cands)} bots acharam entrada; {b['name']} teve a melhor análise ({nt:.0f}/100) e entrou", "")
        self.save()
        if self.publish:
            self.publish()  # mostra o painel atualizado antes das tarefas demoradas
        # 3) tarefa demorada: sessões de estudo no centro de treinamento

        self.save()

    def ao_vivo(self):
        """Atualiza o preço das moedas com operação aberta e devolve o saldo ao vivo (com o resultado parcial)."""
        syms = list({p["s"] for p in self.todas_posicoes()})[:6]

        def pega(s):
            try:
                self.book[s] = binance.book_ticker(s)
            except binance.BinanceError:
                pass
        if len(syms) == 1:
            pega(syms[0])
        elif syms:  # várias moedas: pede todas ao mesmo tempo
            with ThreadPoolExecutor(len(syms)) as ex:
                list(ex.map(pega, syms))
        upnl, px, ops, fechar = 0.0, {}, {}, []
        for b in list(self.bots()):
            for p in self.posicoes(b):
                lado = p.get("lado", "long")
                bid, ask = self.book.get(p["s"], (0, 0))
                agora = (bid if lado == "long" else ask) or p["entry"]
                px[p["s"]] = agora
                u = resultado(lado, p["entry"], agora, p["amount"], (now() - p["ts"]) / 3600)
                ops.setdefault(str(b["id"]), []).append(round(u, 5))
                p["mae"] = min(p.get("mae", 0.0), u); p["mfe"] = max(p.get("mfe", 0.0), u)
                # só no lucro: fecha no segundo em que chega ao lucro mínimo (ou se perder a margem inteira)
                tem_preco = bid if lado == "long" else ask
                if (getattr(config, "SO_LUCRO", False) or p.get("legado")) and p["mode"] != "real" and tem_preco:
                    if u >= self.lucro_alvo(p):
                        fechar.append((b, p, agora, "lucro"))
                    elif p.get("alav", 1) > 1 and u <= -p.get("margem", p["amount"]):
                        fechar.append((b, p, agora, "liquidação"))
                elif p.get("comite") and tem_preco:
                    # stop técnico e alvo do comitê, conferidos a cada segundo
                    v = 1 if lado == "long" else -1
                    risco_px = abs(p["entry"] - p.get("sl0", p["sl"]))
                    p.setdefault("sl0", p["sl"])
                    if not p.get("be_ok") and (agora - p["entry"]) * v >= risco_px:
                        be = preco_breakeven(p["entry"], lado)
                        p["sl"] = max(p["sl"], be) if lado == "long" else min(p["sl"], be)  # só aproxima, nunca afasta
                        p["be_ok"] = True
                    if (agora - p["sl"]) * v <= 0:
                        fechar.append((b, p, agora * (1 - v * config.SLIPPAGE), "stop loss"))
                    elif (agora - p["tp"]) * v >= 0:
                        fechar.append((b, p, p["tp"], "alvo"))
                if p["mode"] in ("demo", "testnet", "estagio"):
                    upnl += u
        if now() - getattr(self, "_eq_at", 0) >= 60:
            self._eq_at = now()
            try:
                todas = self.todas_posicoes()
                db.grava_equity(round(now()), self.carteira()["saldo"], round(upnl, 4), len(todas),
                                sum(1 for p in todas if p.get("lado") == "long"), sum(1 for p in todas if p.get("lado") == "short"))
            except Exception:
                pass
        for b, p, preco, why in fechar:
            try:
                self.close(b, preco, why, p)
            except Exception as e:
                self.err(f"{b['name']}: {e}")
        cart = self.carteira()
        return {"ts": now(), "saldo": round(cart["saldo"], 4), "upnl": round(upnl, 4), "vivo": round(cart["saldo"] + upnl, 4),
                "inicial": cart["inicial"], "px": px, "ops": ops, "usdtbrl": self.book.get("USDTBRL", (0, 0))[0]}

    # ------------------------------------------------------------ snapshot para o painel
    def snapshot(self):
        bots = []
        for b in self.bots():
            st = stats(b["hist"][-20:])
            ops = []
            for p in self.posicoes(b):
                lado = p.get("lado", "long")
                bid, ask = self.book.get(p["s"], (0, 0))
                agora = (bid if lado == "long" else ask) or p["entry"]
                ops.append({**{k: p[k] for k in ("s", "entry", "amount", "tp", "sl", "ts", "mode", "tf")}, "lado": lado,
                            "margem": p.get("margem", p["amount"]), "alav": p.get("alav", 1),
                            "porque": p.get("porque", ""),
                            "now": agora, "upnl": resultado(lado, p["entry"], agora, p["amount"], (now() - p["ts"]) / 3600)})
                if (getattr(config, "SO_LUCRO", False) or p.get("legado")) and p["mode"] != "real":
                    # alvo = preço do lucro mínimo; stop = preço de liquidação (não há stop de perda)
                    v = 1 if lado == "long" else -1
                    f = self.lucro_alvo(p) / p["amount"] + 2 * config.FEE_FUT
                    ops[-1]["tp"] = p["entry"] * (1 + v * f)
                    ops[-1]["sl"] = (p["entry"] * (1 - v * (1.0 * p.get("margem", p["amount"]) / p["amount"] - 2 * config.FEE_FUT))
                                     if p.get("alav", 1) > 1 else 0)
            pos = None
            if ops:  # "pos" resume todas: a primeira operação, com o resultado parcial somado de todas
                pos = {**ops[0], "upnl": round(sum(o["upnl"] for o in ops), 6), "n": len(ops)}
            bots.append({k: b[k] for k in ("id", "name", "dept", "dna", "parent", "floor", "floor_trades", "total",
                                           "pnl", "max_dd", "auth", "limits", "day", "entrevista", "coins", "lado")}
                        | {"estagio": b.get("estagio", [])[-8:], "estagio_pnl": round(sum(t["pnl"] for t in b.get("estagio", [])), 4),
                           "estagio_n": len(b.get("estagio", []))}
                        | {"hist": b["hist"][-8:], "stats": st, "pos": pos, "ops": ops, "block": self.block_reason(b), "training": b["training"], "review": b["review"],
                           "rest_until": b["rest_until"], "trades_today": b["trades_today"], "analise": b.get("analise"),
                           "mestre": b.get("mestre"), "lado_mestre": b.get("lado_mestre"), "alav_stats": b.get("alav_stats"),
                           "aovivo": dict(sorted(b.get("aovivo", {}).items(), key=lambda kv: -kv[1]["pnl"])[:12]),
                           "evita": b.get("evita", []), "learned": b.get("learned", [])[-3:],
                           "formado": b.get("formado", False), "sessoes": b.get("sessoes", 0), "curva": b.get("curva", []),
                           "estudo": b.get("estudo"), "next_study": b.get("next_study", 0),
                           "paused_until": b["pause_until"]})
        panel = {}
        for s in self.panel_syms():
            c = self.cache.get((s, "5m"))
            if c:
                panel[s] = [[k["o"], k["h"], k["l"], k["c"]] for k in c[-30:]]
        return {"ts": now(), "started": self.s["started"], "bots": bots, "c": self.s["c"],
                "feed": self.s["feed"][-60:], "news": self.s["news"], "radar": self.s["radar"],
                "majors": self.s["majors"], "novas": self.s["novas"], "panel": panel,
                "prices": {s: self.book.get(s, (0, 0))[0] for s in set(self.s["majors"]) | set(self.s["novas"]) | set(self.s["memes"])},
                "memes": self.s["memes"],
                "panic": now() < self.s["panic_until"], "company_stop": self.s["company_stop"],
                "errors": self.errors[-3:], "estudando": self.estudando, "mestre": self.s.get("mestre"),
                "relatorio": self.relatorio.info() if hasattr(self, "relatorio") else None,
                "pesos_analise": self.s.get("pesos_analise", {}), "ultima_entrada": self.s.get("ultima_entrada", 0),
                "funding": self.funding.info() if hasattr(self, "funding") else None,
                "comite": self.s.get("comite"), "auditoria": self.s.get("auditoria"),
                "relatorio_diario": getattr(getattr(self, "rel_diario", None), "status", None),
                "diag": self.s.get("diag"), "bloqueios": self.s.get("bloqueios", {}), "regras_log": self.s.get("regras_log", [])[-10:],
                "mercado": binance.MERCADO, "fonte": binance.FONTE_ATUAL, "escalados": self.s.get("escalados"),
                "carteira": {**self.carteira(), "usdtbrl": self.book.get("USDTBRL", (0, 0))[0]},
                "trades": self.s.get("trades", [])[-120:], "equity": self.s.get("equity", [])[-300:],
                "vagas": [{"dept": v["dept"], "lado": v.get("lado", "long"), "next": v["next"], "tentativas": v["tentativas"]} for v in self.s["vagas"]],
                "ent": self.s["ent"], "cfg": {"floors": config.FLOORS, "req": config.REQ, "max_trades": config.MAX_TRADES_DAY,
                                                    "max_open_demo": config.MAX_OPEN_DEMO},
                "climas": {k: v[0] for k, v in self.s["climas"].items()},
                "clima": self.global_clima(), "clima_det": self.s["climas"].get("BTCUSDT", [None, {}])[1],
                "capital": {"ini": config.CAPITAL, "atual": config.CAPITAL + self.s["c"]["real"],
                            "risco_op": config.CAPITAL * config.RISK_PER_TRADE_PCT / 100,
                            "lim_dia": config.CAPITAL * config.DAILY_LOSS_PCT / 100,
                            "lim_semana": config.CAPITAL * config.WEEKLY_LOSS_PCT / 100,
                            "piso": config.CAPITAL * config.FLOOR_PCT / 100,
                            "dia": self.s["c"]["real_day"], "semana": self.s["c"]["real_week"],
                            "piso_atingido": self.s["floor_hit"], "abertas": self.open_count(True),
                            "max_abertas": config.MAX_OPEN_REAL}}


VERSAO = 6


LADO = {"long": "compra", "short": "venda", "ambos": "long e short"}
NOMES = ["Diana", "Jano", "Apolo", "Vega", "Órion", "Ceres", "Vesta", "Atlas", "Lyra", "Febo", "Juno", "Marte",
         "Netuno", "Aurora", "Sírius", "Hera", "Plutão", "Mercúrio", "Saturno", "Vênus", "Electra", "Castor",
         "Pólux", "Altair"]


def nome_bot(i):
    """Nome do bot pelo número de contratação: Diana, Jano, Apolo… (depois da lista, Diana II, Jano II…)."""
    n, volta = NOMES[(i - 1) % len(NOMES)], (i - 1) // len(NOMES)
    return n + ("" if volta == 0 else " " + "I" * (volta + 1))
# todos operam long e short (formato de Futuros)
VAGAS_INICIAIS = ([("trend", "ambos")] * 4 + [("rev", "ambos")] * 4 + [("brk", "ambos")] * 4
                  + [("hunt", "ambos")] * 3 + [("meme", "ambos")] * 5)
# estratégias públicas conhecidas (Supertrend, Bollinger+RSI, MACD, Estocástico): 3 bots cada
NOVOS_DEPTOS = {"super": 3, "bbrsi": 3, "macd": 3, "stoch": 3, "leitura": 8, "vwap": 2, "donch": 2, "pull": 2}

GENE_NOME = {"alvo": "stop de lucro", "stop": "stop loss", "be": "breakeven", "hold": "saída por tempo",
             "ema_t": "média de tendência", "emaR": "EMA rápida", "emaL": "EMA lenta", "rsi": "RSI",
             "compra": "RSI de compra", "venda": "RSI de venda", "canal": "canal", "vol": "volume mínimo",
             "volx": "volume mínimo", "rsi_min": "RSI mínimo", "tf": "tempo gráfico", "idade": "idade mínima"}


def mudancas(m):
    partes = []
    for k, (a, b) in list(m.items())[:4]:
        partes.append(f"{GENE_NOME.get(k, k)} {a} → {b}")
    return ", ".join(partes) or "ajuste fino"


def week_key(ts=None):
    tz = timezone(timedelta(hours=config.TZ_OFFSET_HOURS))
    y, w, _ = datetime.fromtimestamp(ts or now(), tz).isocalendar()
    return f"{y}-{w:02d}"


def hora(ts):
    tz = timezone(timedelta(hours=config.TZ_OFFSET_HOURS))
    return datetime.fromtimestamp(ts, tz).strftime("%H:%M")


def fmt(p):
    if p >= 1000:
        return f"{p:,.0f}".replace(",", ".")
    if p >= 1:
        return f"{p:.2f}"
    if p >= 0.01:
        return f"{p:.4f}"
    return f"{p:.4g}"


def money(v):
    return ("+" if v >= 0 else "−") + f"${abs(v):.2f}"
