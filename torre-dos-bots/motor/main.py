"""Bots & Cia: motor com preços reais da Binance.

Uso:
    python main.py            # roda o motor e o painel em http://<ip-do-celular>:8080
    python main.py --porta 9000
"""
import argparse
import json
import os
import queue
import sys
import threading
import time

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.getcwd())

import config  # noqa: E402
import servidor  # noqa: E402
from empresa import Empresa  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--porta", type=int, default=config.PORT)
    ap.add_argument("--host", default=config.HOST, help="127.0.0.1 = só a própria máquina (recomendado na VPS)")
    args = ap.parse_args()

    emp = Empresa()
    estado = servidor.Estado()
    servidor.iniciar(estado, args.host, args.porta)
    def publica():
        with emp.lock:
            dados = emp.snapshot()
        estado.json = json.dumps(dados).encode()
    emp.publish = publica

    def ao_vivo_loop():
        # saldo e preços ao vivo a cada segundo, sem esperar o ciclo do motor (só lê o estado)
        while True:
            t = time.time()
            try:
                estado.vivo = json.dumps(emp.ao_vivo()).encode()
            except Exception:
                pass
            time.sleep(max(0.2, 1 - (time.time() - t)))
    threading.Thread(target=ao_vivo_loop, daemon=True, name="ao-vivo").start()
    try:
        emp.publish()  # mostra o painel na hora, com o estado salvo, enquanto o primeiro ciclo lê o mercado
    except Exception as e:
        emp.err(f"painel: {e}")
    print(f"Painel em http://localhost:{args.porta}  (Ctrl+C para parar)", flush=True)

    estudo_ligado = False
    while True:
        t0 = time.time()
        try:
            with emp.lock:
                emp.cycle()
        except Exception as e:  # nunca deixa o motor cair
            emp.err(f"ciclo: {e}")
        if not estudo_ligado and emp.s["majors"]:
            emp.iniciar_estudo()  # liga o centro de treinamento em paralelo depois do primeiro radar
            estudo_ligado = True
        try:
            emp.publish()
        except Exception as e:  # um erro no painel nunca derruba o motor
            emp.err(f"painel: {e}")
        # espera o próximo ciclo atendendo as ações do painel nesse meio tempo
        while time.time() - t0 < config.CYCLE_SECONDS:
            try:
                acao, body, resp = estado.acoes.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
              with emp.lock:
                if acao == "autorizar":
                    ok = emp.authorize(int(body["id"]), float(body["amt"]), float(body["goal"]), float(body["loss"]))
                elif acao == "estrategia":
                    ok = emp.muda_estrategia(int(body["id"]), str(body["acao"]))
                else:
                    ok = emp.suspend(int(body["id"]))
            except (KeyError, ValueError, TypeError):
                ok = False
            resp.put(ok)
            with emp.lock:
                emp.save()
            emp.publish()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nMotor parado. O estado fica salvo em data/estado.json.")
