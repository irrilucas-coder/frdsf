"""Notícias de mercado para o Mestre: lê os feeds (RSS) de sites de cripto a cada 5 minutos,
em segundo plano, e guarda as manchetes mais recentes. Se a internet falhar, segue sem elas."""
import html
import re
import threading
import time
import urllib.request

FONTES = [
    ("Cointelegraph", "https://br.cointelegraph.com/rss"),
    ("Livecoins", "https://livecoins.com.br/feed/"),
    ("Portal do Bitcoin", "https://portaldobitcoin.uol.com.br/feed/"),
    ("CoinDesk", "https://www.coindesk.com/arc/outboundfeeds/rss/"),
]
A_CADA = 300

_lock = threading.Lock()
_manchetes = []   # [{ts, titulo, fonte, link}]
_iniciado = False


def _limpa(txt):
    txt = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", txt, flags=re.S)
    txt = re.sub(r"<[^>]+>", "", txt)
    return html.unescape(txt).strip()


def ler_rss(xml, fonte, limite=8):
    out = []
    for item in re.findall(r"<item\b.*?</item>", xml, flags=re.S | re.I)[:limite]:
        t = re.search(r"<title[^>]*>(.*?)</title>", item, flags=re.S | re.I)
        if not t:
            continue
        titulo = _limpa(t.group(1))
        lk = re.search(r"<link[^>]*>(.*?)</link>", item, flags=re.S | re.I)
        if titulo:
            out.append({"titulo": titulo[:160], "fonte": fonte, "link": _limpa(lk.group(1)) if lk else ""})
    return out


def _baixa(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (walker-jhol)"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.read(600_000).decode("utf-8", "replace")


def atualizar():
    novas = []
    for fonte, url in FONTES:
        try:
            novas += ler_rss(_baixa(url), fonte)
        except Exception:  # site fora do ar ou bloqueado: tenta o próximo
            continue
    if not novas:
        return 0
    with _lock:
        vistos = {m["titulo"] for m in _manchetes}
        agora = time.time()
        add = [dict(m, ts=agora) for m in novas if m["titulo"] not in vistos]
        _manchetes[:0] = add
        del _manchetes[40:]
    return len(add)


def _loop():
    while True:
        try:
            atualizar()
        except Exception:
            pass
        time.sleep(A_CADA)


def iniciar():
    global _iniciado
    if not _iniciado:
        _iniciado = True
        threading.Thread(target=_loop, daemon=True, name="noticias").start()


def ultimas(n=10):
    with _lock:
        return [dict(m) for m in _manchetes[:n]]
