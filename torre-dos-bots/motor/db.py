"""Base de dados da empresa (SQLite, arquivo data/walker.db no servidor).

Guarda TODA operação fechada com o contexto completo da entrada e da saída, e uma foto do
saldo a cada minuto. É daqui que saem o diagnóstico dos erros, as regras aprendidas e o
relatório do celular: números reais, nada inventado."""
import json
import os
import sqlite3
import threading

_lock = threading.Lock()
_conn = None

ESQUEMA = """
CREATE TABLE IF NOT EXISTS trades (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts_abre REAL, ts_fecha REAL, bot TEXT, bot_id INTEGER, dept TEXT, andar INTEGER, treino INTEGER,
  moeda TEXT, lado TEXT, entrada REAL, saida REAL, valor REAL, margem REAL, alav INTEGER,
  pnl REAL, motivo TEXT, dur REAL, nota REAL, fatores TEXT,
  clima_1h TEXT, tend_5m TEXT, var1h REAL, hora INTEGER, mae REAL, mfe REAL, modo TEXT
);
CREATE INDEX IF NOT EXISTS trades_fecha ON trades(ts_fecha);
CREATE INDEX IF NOT EXISTS trades_bot ON trades(bot_id);
CREATE TABLE IF NOT EXISTS avaliacoes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts REAL, bot TEXT, bot_id INTEGER, dept TEXT, moeda TEXT, lado TEXT, preco REAL, nota REAL, qualidade REAL,
  decisao TEXT, motivo TEXT, votos TEXT, relatorio TEXT, stop REAL, alvo REAL, rr REAL,
  resultado TEXT, pnl REAL, resolvido INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS aval_ts ON avaliacoes(ts);
CREATE TABLE IF NOT EXISTS equity (
  ts REAL PRIMARY KEY, saldo REAL, aberto REAL, vivo REAL, abertas INTEGER, n_long INTEGER, n_short INTEGER
);
"""


def abrir(data_dir):
    global _conn
    with _lock:
        if _conn is None:
            _conn = sqlite3.connect(os.path.join(data_dir, "walker.db"), check_same_thread=False, timeout=10)
            _conn.row_factory = sqlite3.Row
            _conn.executescript(ESQUEMA)
            try:
                _conn.execute("ALTER TABLE trades ADD COLUMN qualidade REAL")
            except sqlite3.OperationalError:
                pass  # coluna já existe
            _conn.commit()
    return _conn


def grava_trade(r):
    if _conn is None:
        return
    cols = ["ts_abre", "ts_fecha", "bot", "bot_id", "dept", "andar", "treino", "moeda", "lado", "entrada", "saida",
            "valor", "margem", "alav", "pnl", "motivo", "dur", "nota", "fatores", "clima_1h", "tend_5m", "var1h",
            "hora", "mae", "mfe", "modo", "qualidade"]
    r = dict(r)
    if isinstance(r.get("fatores"), dict):
        r["fatores"] = json.dumps(r["fatores"])
    with _lock:
        _conn.execute(f"INSERT INTO trades ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                      [r.get(c) for c in cols])
        _conn.commit()


def grava_avaliacao(r):
    if _conn is None:
        return None
    with _lock:
        cur = _conn.execute(
            "INSERT INTO avaliacoes (ts,bot,bot_id,dept,moeda,lado,preco,nota,qualidade,decisao,motivo,votos,relatorio,stop,alvo,rr)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (r["ts"], r["bot"], r["bot_id"], r["dept"], r["moeda"], r["lado"], r["preco"], r["nota"], r["qualidade"],
             r["decisao"], r["motivo"], json.dumps(r["votos"]), json.dumps(r["relatorio"], default=str), r["stop"], r["alvo"], r["rr"]))
        _conn.commit()
        return cur.lastrowid


def atualiza_avaliacao(aid, resultado, pnl):
    if _conn is None or not aid:
        return
    with _lock:
        _conn.execute("UPDATE avaliacoes SET resultado=?, pnl=?, resolvido=1 WHERE id=?", (resultado, pnl, aid))
        _conn.commit()


def grava_equity(ts, saldo, aberto, abertas, n_long, n_short):
    if _conn is None:
        return
    with _lock:
        _conn.execute("INSERT OR REPLACE INTO equity VALUES (?,?,?,?,?,?,?)",
                      (ts, saldo, aberto, saldo + aberto, abertas, n_long, n_short))
        _conn.commit()


def consulta(sql, args=()):
    if _conn is None:
        return []
    with _lock:
        return [dict(x) for x in _conn.execute(sql, args).fetchall()]
