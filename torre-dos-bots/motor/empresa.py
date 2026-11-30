"""A empresa: bots, operações em papel com preço real, promoções e proteção automática."""
import json
import os
import random
import time
from datetime import datetime, timedelta, timezone

import binance
import config
import radar
from estrategias import SINAL, saida_antecipada

TF_SEC = {"5m": 300, "15m": 900}
DEPT_NAME = {"trend": "Tendência", "rev": "Reversão", "brk": "Rompimento", "hunt": "Caçadores de moedas novas"}


def now():
    return time.time()


def today_key(ts=None):
    tz = timezone(timedelta(hours=config.TZ_OFFSET_HOURS))
    return datetime.fromtimestamp(ts or now(), tz).strftime("%Y-%m-%d")


def stats(hist):
    sw = sl = w = 0.0
    for t in hist:
        if t["pnl"] > 0:
            sw += t["pnl"]; w += 1
        else:
            sl += -t["pnl"]
    n = len(hist)
    return {"n": n, "wr": w / n if n else 0.0, "pf": (sw / sl) if sl > 0 else (9.99 if sw > 0 else 0.0)}


def make_dna(dept):
    r, ri = random.uniform, random.randint
    d = {"tf": random.choice(["5m", "15m"])}
    if dept == "hunt":
        d.update(alvo=round(r(0.8, 1.8), 2), stop=round(r(0.5, 1.1), 2), volx=round(r(2, 4), 1), idade=ri(24, 72))
    else:
        d.update(alvo=round(r(0.45, 1.2), 2), stop=round(r(0.3, 0.8), 2))
    if dept == "trend":
        d.update(emaR=ri(7, 12), emaL=ri(21, 55))
    elif dept == "rev":
        d.update(rsi=ri(9, 21), compra=ri(22, 35), venda=ri(65, 78))
    elif dept == "brk":
        d.update(canal=ri(20, 50), vol=round(r(1.5, 3), 1))
    return d


def mutate(dna):
    d = dict(dna)
    for k, v in d.items():
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            continue
        nv = v * (1 + random.gauss(0, 0.1))
        d[k] = max(2, round(nv)) if isinstance(v, int) else round(nv, 2)
    if "emaR" in d and d["emaR"] >= d["emaL"]:
        d["emaL"] = d["emaR"] + 10
    if random.random() < 0.1:
        d["tf"] = "15m" if d["tf"] == "5m" else "5m"
    return d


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
        if os.path.exists(self.path):
            with open(self.path) as f:
                self.s = json.load(f)
            self.log("Motor reiniciado: estado anterior carregado", "hire")
        else:
            self.s = {"bots": [], "next_id": 1, "feed": [], "feed_id": 0, "news": [],
                      "c": {"ops": 0, "wins": 0, "pnl": 0.0, "real": 0.0, "real_day": 0.0, "promo": 0, "fire": 0},
                      "day": today_key(), "panic_until": 0, "company_stop": False,
                      "ages": {}, "majors": [], "novas": [], "radar": [], "started": now()}
            for dept in ["trend"] * 6 + ["rev"] * 5 + ["brk"] * 5 + ["hunt"] * 4:
                self.s["bots"].append(self.new_bot(dept))
            self.log("Expediente aberto: 20 estagiários começam no térreo, operando com preços reais", "hire")
            self.news("Bots & Cia abre as portas: 20 bots começam a operar em demo com preços reais da Binance")

    # ------------------------------------------------------------ util
    def log(self, text, cls=""):
        self.s["feed_id"] += 1
        self.s["feed"].append({"id": self.s["feed_id"], "ts": now(), "text": text, "cls": cls})
        self.s["feed"] = self.s["feed"][-200:]
        print(time.strftime("%H:%M:%S"), text, flush=True)

    def news(self, text):
        self.s["news"].insert(0, {"ts": now(), "text": text})
        self.s["news"] = self.s["news"][:15]

    def new_bot(self, dept, parent=None):
        i = self.s["next_id"]
        self.s["next_id"] += 1
        return {"id": i, "name": f"Bot-{i:02d}", "dept": dept,
                "dna": mutate(parent["dna"]) if parent else make_dna(dept),
                "parent": parent["name"] if parent else None, "born": now(),
                "floor": 0, "hist": [], "floor_trades": 0, "total": 0, "pnl": 0.0, "peak": 0.0, "max_dd": 0.0,
                "pos": None, "last_bar": 0, "auth": None,
                "limits": {"amt": 6.0, "goal": config.DEFAULT_GOAL, "loss": config.DEFAULT_LOSS},
                "day": {"pnl": 0.0, "done": None}, "streak": 0, "pause_until": 0, "state": "novo"}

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
            rows = binance.klines(sym, tf, 130)
            c = [k for k in rows if k["T"] < t]  # só fechados
            self.cache[key] = c
        return c

    def universe(self, bot):
        if bot["dept"] == "hunt":
            return list(self.s["novas"]) or list(self.s["majors"])
        return list(self.s["majors"]) + list(self.s["novas"][:3])

    def refresh_radar(self):
        majors, novas, tabela = radar.atualizar(self.s["ages"])
        if majors:
            antes = set(self.s["novas"])
            self.s["majors"], self.s["novas"], self.s["radar"] = majors, novas, tabela
            for n in set(novas) - antes:
                if antes:
                    self.news(f"Radar aprova {n[:-4]} para os Caçadores de moedas novas")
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
                self.news(f"BTC cai {abs(drop):.1f}% em minutos: Bots & Cia pausa novas entradas".replace(".", ","))
            self.s["panic_until"] = now() + config.PANIC_SECONDS

    def market_news(self):
        rows = [r for r in self.s["radar"] if r["ok"]]
        if not rows:
            return
        btc = next((r for r in self.s["radar"] if r["s"] == "BTCUSDT"), None)
        mov = max(rows, key=lambda r: abs(r["chg"]))
        opts = [f"{mov['base']} {'sobe' if mov['chg'] >= 0 else 'cai'} {abs(mov['chg']):.1f}% em 24h".replace(".", ",")]
        if btc:
            opts.append(f"BTC a ${btc['p']:,.0f} ({btc['chg']:+.1f}% em 24h)".replace(",", "X").replace(".", ",").replace("X", "."))
        pos = sum(1 for r in rows if r["chg"] > 0)
        opts.append(f"Mercado {'otimista' if pos > len(rows) / 2 else 'cauteloso'}: {pos} de {len(rows)} moedas do radar no positivo")
        self.news(random.choice(opts))
        self.news_at = now()

    # ------------------------------------------------------------ regras
    def block_reason(self, b):
        if b["floor"] == config.TOP and b["auth"] != "ok":
            return "auth"
        if b["floor"] < config.TESTNET_FLOOR:
            return None
        if b["day"]["done"]:
            return b["day"]["done"]
        if now() < b["pause_until"]:
            return "pausa"
        if now() < self.s["panic_until"]:
            return "panico"
        if b["floor"] == config.TOP and self.s["company_stop"]:
            return "empresa"
        return None

    def mode(self, floor):
        return config.FLOORS[floor][2]

    def roll_day(self):
        k = today_key()
        if k != self.s["day"]:
            self.s["day"] = k
            for b in self.bots():
                b["day"] = {"pnl": 0.0, "done": None}
                b["streak"] = 0
            self.s["c"]["real_day"] = 0.0
            self.s["company_stop"] = False
            self.log("Novo dia: metas e limites diários zerados", "hire")
            self.news("Começa um novo dia de pregão na Bots & Cia")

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
        random.shuffle(syms)
        for s in syms:
            try:
                c = self.candles(s, tf)
            except binance.BinanceError as e:
                self.err(e); continue
            if len(c) < 60:
                continue
            if SINAL[b["dept"]](c, b["dna"]):
                self.enter(b, s)
                return

    def enter(self, b, s):
        bid, ask = self.book.get(s, (0, 0))
        if not ask:
            return
        real = b["floor"] == config.TOP
        amount = b["limits"]["amt"] if real else round(random.uniform(config.ENTRY_MIN, config.ENTRY_MAX), 2)
        d = b["dna"]
        b["pos"] = {"s": s, "entry": ask, "qty": amount / ask, "amount": amount,
                    "tp": ask * (1 + d["alvo"] / 100), "sl": ask * (1 - d["stop"] / 100),
                    "ts": now(), "checked": now() * 1000, "mode": self.mode(b["floor"]), "tf": d["tf"]}
        b["state"] = "operando"
        self.log(f"{b['name']} comprou {s[:-4]} a {fmt(ask)} (${amount:.2f}) · alvo {fmt(b['pos']['tp'])} · stop {fmt(b['pos']['sl'])}", "")

    def manage(self, b):
        p = b["pos"]
        s = p["s"]
        exit_px, why = None, None
        try:
            m1 = binance.klines(s, "1m", 15)
        except binance.BinanceError as e:
            self.err(e); return
        for k in m1:
            # ignora o minuto da entrada (a máxima/mínima pode ser de antes da compra)
            if k["t"] < p["ts"] * 1000 or k["T"] < p["checked"]:
                continue
            hit_sl, hit_tp = k["l"] <= p["sl"], k["h"] >= p["tp"]
            if hit_sl:  # se os dois foram tocados no mesmo minuto, assume o pior
                exit_px, why = p["sl"] * (1 - config.SLIPPAGE), "stop loss"
                break
            if hit_tp:
                exit_px, why = p["tp"], "stop de lucro"
                break
        p["checked"] = m1[-1]["t"] if m1 else p["checked"]
        bid = self.book.get(s, (0, 0))[0]
        if exit_px is None and bid:
            if bid <= p["sl"]:
                exit_px, why = bid * (1 - config.SLIPPAGE), "stop loss"
            elif bid >= p["tp"]:
                exit_px, why = p["tp"], "stop de lucro"
            elif now() - p["ts"] > config.MAX_HOLD_CANDLES * TF_SEC[p["tf"]]:
                exit_px, why = bid * (1 - config.SLIPPAGE), "tempo"
            else:
                try:
                    if saida_antecipada(b["dept"], self.candles(s, p["tf"]), b["dna"]):
                        exit_px, why = bid * (1 - config.SLIPPAGE), "sinal de saída"
                except binance.BinanceError:
                    pass
        if exit_px:
            self.close(b, exit_px, why)

    def close(self, b, px, why):
        p = b["pos"]
        b["pos"] = None
        b["state"] = "analisando"
        net = p["qty"] * px * (1 - config.FEE) - p["amount"] * (1 + config.FEE)
        c = self.s["c"]
        b["total"] += 1; b["floor_trades"] += 1
        b["pnl"] += net; b["peak"] = max(b["peak"], b["pnl"]); b["max_dd"] = max(b["max_dd"], b["peak"] - b["pnl"])
        rec = {"s": p["s"], "entry": p["entry"], "exit": px, "pnl": net, "amount": p["amount"], "mode": p["mode"],
               "why": why, "ts": now(), "dur": now() - p["ts"]}
        b["hist"].append(rec); b["hist"] = b["hist"][-60:]
        c["ops"] += 1; c["wins"] += net > 0
        if p["mode"] == "real":
            c["real"] += net; c["real_day"] += net
        else:
            c["pnl"] += net
        with open(os.path.join(self.data_dir, "operacoes.jsonl"), "a") as f:
            f.write(json.dumps({"bot": b["name"], "floor": b["floor"], **rec}) + "\n")
        self.log(f"{b['name']} vendeu {p['s'][:-4]} por {why}: {money(net)}", "promo" if net > 0 else "fire")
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
        if real and not self.s["company_stop"] and self.s["c"]["real_day"] <= -config.COMPANY_DAILY_LOSS:
            self.s["company_stop"] = True
            self.log("Perda real da empresa no dia chegou ao limite. Diretoria parada até amanhã", "auth")
            self.news("Bots & Cia atinge o limite de perda do dia e para a Diretoria até amanhã")

    def evaluate(self, b):
        f = b["floor"]
        st = stats(b["hist"][-20:])
        if f < config.TOP:
            q = config.REQ[f]
            if b["floor_trades"] >= q["min"] and st["wr"] >= q["wr"] and st["pf"] >= q["pf"]:
                return self.move(b, f + 1, True)
        if f > 0 and b["floor_trades"] >= config.DEMOTE_MIN and stats(b["hist"][-config.DEMOTE_LAST:])["pf"] < config.DEMOTE_PF:
            return self.move(b, f - 1, False)
        if f == 0 and b["total"] >= config.FIRE_MIN_TRADES:
            s14 = stats(b["hist"][-config.FIRE_MIN_TRADES:])
            if s14["pf"] < config.FIRE_PF or b["pnl"] < config.FIRE_PNL:
                self.fire(b)

    def move(self, b, to, up):
        old = b["floor"]
        b["floor"], b["floor_trades"] = to, 0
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
        elif old == config.TOP:
            b["auth"] = None

    def fire(self, b):
        self.s["c"]["fire"] += 1
        self.log(f"{b['name']} foi demitido (resultado {money(b['pnl'])})", "fire")
        self.s["bots"].remove(b)
        rank = sorted(self.bots(), key=lambda x: -(x["floor"] * 10 + stats(x["hist"][-20:])["pf"] + x["pnl"]))[:3]
        parent = random.choice(rank) if rank else None
        nb = self.new_bot(parent["dept"] if parent else b["dept"], parent)
        self.s["bots"].append(nb)
        self.log(f"{nb['name']} foi contratado no térreo" + (f" (filho de {parent['name']})" if parent else ""), "hire")

    # ------------------------------------------------------------ ações do painel
    def authorize(self, bot_id, amt, goal, loss):
        b = next((x for x in self.bots() if x["id"] == bot_id), None)
        if not b or b["floor"] != config.TOP:
            return False
        b["limits"] = {"amt": min(10.0, max(6.0, amt)), "goal": min(5.0, max(0.2, goal)), "loss": min(3.0, max(0.2, loss))}
        b["auth"] = "ok"
        b["day"] = {"pnl": 0.0, "done": None}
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
            self.book = binance.book_tickers()
            self.check_panic()
        except binance.BinanceError as e:
            self.err(e); return
        if now() - self.news_at > 600:
            self.market_news()
        for b in list(self.bots()):
            try:
                if b["pos"]:
                    self.manage(b)
                else:
                    self.try_enter(b)
            except Exception as e:  # um bot com problema não derruba a empresa
                self.err(f"{b['name']}: {e}")
        self.save()

    # ------------------------------------------------------------ snapshot para o painel
    def snapshot(self):
        bots = []
        for b in self.bots():
            st = stats(b["hist"][-20:])
            pos = None
            if b["pos"]:
                p = b["pos"]
                bid = self.book.get(p["s"], (0, 0))[0] or p["entry"]
                pos = {**{k: p[k] for k in ("s", "entry", "amount", "tp", "sl", "ts", "mode", "tf")},
                       "now": bid, "upnl": p["qty"] * bid * (1 - config.FEE) - p["amount"] * (1 + config.FEE)}
            bots.append({k: b[k] for k in ("id", "name", "dept", "dna", "parent", "floor", "floor_trades", "total",
                                           "pnl", "max_dd", "auth", "limits", "day")}
                        | {"hist": b["hist"][-8:], "stats": st, "pos": pos, "block": self.block_reason(b),
                           "paused_until": b["pause_until"]})
        panel = {}
        for s in (self.s["majors"][:6] + self.s["novas"][:4]):
            c = self.cache.get((s, "5m"))
            if c:
                panel[s] = [[k["o"], k["h"], k["l"], k["c"]] for k in c[-30:]]
        return {"ts": now(), "started": self.s["started"], "bots": bots, "c": self.s["c"],
                "feed": self.s["feed"][-60:], "news": self.s["news"], "radar": self.s["radar"],
                "majors": self.s["majors"], "novas": self.s["novas"], "panel": panel,
                "prices": {s: self.book.get(s, (0, 0))[0] for s in set(self.s["majors"]) | set(self.s["novas"])},
                "panic": now() < self.s["panic_until"], "company_stop": self.s["company_stop"],
                "errors": self.errors[-3:], "cfg": {"floors": config.FLOORS, "req": config.REQ,
                                                    "company_loss": config.COMPANY_DAILY_LOSS}}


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
