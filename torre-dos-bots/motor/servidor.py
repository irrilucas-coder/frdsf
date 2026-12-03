"""Servidor web do painel: entrega a página do prédio e o estado da empresa em JSON."""
import json
import os
import queue
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")


class Estado:
    def __init__(self):
        self.json = b"{}"
        self.vivo = b"{}"  # saldo e preços ao vivo (leve, atualizado a cada segundo)
        self.acoes = queue.Queue()


def make_handler(estado):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, code, body, ctype="application/json; charset=utf-8"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass  # o navegador fechou a conexão antes de terminar; não é erro do motor

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/api/estado":
                return self.send(200, estado.json)
            if path == "/api/vivo":
                return self.send(200, estado.vivo)
            if path == "/":
                path = "/index.html"
            # arquivos estáticos da pasta web (página 3D, modo clássico, three.js)
            rel = path.lstrip("/")
            ext = os.path.splitext(rel)[1].lower()
            tipos = {".html": "text/html; charset=utf-8", ".js": "application/javascript; charset=utf-8",
                     ".txt": "text/plain; charset=utf-8"}
            if ext in tipos and ".." not in rel and not rel.startswith(("/", "\\")):
                full = os.path.realpath(os.path.join(WEB_DIR, rel))
                if full.startswith(os.path.realpath(WEB_DIR) + os.sep) and os.path.isfile(full):
                    with open(full, "rb") as f:
                        return self.send(200, f.read(), tipos[ext])
            self.send(404, b'{"erro":"nao encontrado"}')

        def do_POST(self):
            path = self.path.split("?")[0]
            try:
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                return self.send(400, b'{"erro":"json invalido"}')
            if path in ("/api/autorizar", "/api/suspender", "/api/estrategia"):
                resp = queue.Queue()
                estado.acoes.put((path.rsplit("/", 1)[1], body, resp))
                try:
                    ok = resp.get(timeout=10)
                except queue.Empty:
                    ok = False
                return self.send(200 if ok else 409, json.dumps({"ok": ok}).encode())
            self.send(404, b'{"erro":"nao encontrado"}')

    return H


def iniciar(estado, host, port):
    srv = ThreadingHTTPServer((host, port), make_handler(estado))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
