#!/usr/bin/env bash
# Instala o motor da Walker Jhol numa VPS Ubuntu/Debian e deixa ele rodando 24 horas.
#
# Uso (na VPS, logado como root), dentro da pasta do motor:
#   bash instalar_vps.sh
#
# O que faz:
#   1. instala o Python 3;
#   2. cria o serviço "walkerjhol" no systemd, que inicia sozinho quando a VPS liga
#      e reinicia o motor se ele cair;
#   3. deixa o painel acessível SÓ de dentro da própria VPS (porta 8080 no localhost).
#      Para ver o prédio, use o túnel SSH ou o Tailscale (veja o README).
set -euo pipefail

PASTA="$(cd "$(dirname "$0")" && pwd)"
echo "Pasta do motor: $PASTA"

if [ "$(id -u)" -ne 0 ]; then
  echo "Rode como root (ou com sudo)." >&2
  exit 1
fi

echo "==> Instalando Python 3"
apt-get update -y
apt-get install -y python3

echo "==> Criando o usuário 'walker' para rodar o motor (sem privilégios de root)"
id walker >/dev/null 2>&1 || useradd --system --home "$PASTA" --shell /usr/sbin/nologin walker
mkdir -p "$PASTA/data"
chown -R walker:walker "$PASTA/data"

echo "==> Criando o serviço walkerjhol"
cat > /etc/systemd/system/walkerjhol.service <<EOF
[Unit]
Description=Walker Jhol - motor dos bots
After=network-online.target
Wants=network-online.target

[Service]
User=walker
WorkingDirectory=$PASTA
ExecStart=/usr/bin/python3 $PASTA/main.py --host 127.0.0.1 --porta 8080
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now walkerjhol
sleep 3
systemctl --no-pager status walkerjhol | head -n 5 || true

echo
echo "Pronto. O motor está rodando e volta sozinho se a VPS reiniciar."
echo "Ver o que está acontecendo:   journalctl -u walkerjhol -f"
echo "Parar / iniciar / reiniciar:  systemctl stop|start|restart walkerjhol"
echo "Para abrir o prédio no seu celular ou computador, veja 'Ver o painel' no README."
