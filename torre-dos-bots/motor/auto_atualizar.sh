#!/usr/bin/env bash
# Liga a atualização automática do motor da Walker Jhol.
#
# Uso (uma vez só, como root):
#   bash /opt/walkerjhol/torre-dos-bots/motor/auto_atualizar.sh
#
# A cada 10 minutos o servidor confere se há versão nova no GitHub. Se houver, baixa e
# reinicia o motor (o progresso dos bots fica salvo). Se não houver, não faz nada.
# Para desligar:  systemctl disable --now walkerjhol-atualiza.timer
set -euo pipefail

REPO="$(cd "$(dirname "$0")/../.." && pwd)"
echo "Repositório: $REPO"

cat > /usr/local/bin/walkerjhol-atualiza <<EOF
#!/usr/bin/env bash
cd "$REPO" || exit 0
git fetch -q origin || exit 0
LOCAL=\$(git rev-parse HEAD)
REMOTO=\$(git rev-parse @{u})
if [ "\$LOCAL" != "\$REMOTO" ]; then
  git pull -q --ff-only && systemctl restart walkerjhol && echo "Walker Jhol atualizado para \$(git rev-parse --short HEAD)"
fi
EOF
chmod +x /usr/local/bin/walkerjhol-atualiza

cat > /etc/systemd/system/walkerjhol-atualiza.service <<EOF
[Unit]
Description=Walker Jhol - confere e instala atualizações
After=network-online.target

[Service]
Type=oneshot
ExecStart=/usr/local/bin/walkerjhol-atualiza
EOF

cat > /etc/systemd/system/walkerjhol-atualiza.timer <<EOF
[Unit]
Description=Walker Jhol - atualização automática a cada 10 minutos

[Timer]
OnBootSec=2min
OnUnitActiveSec=10min

[Install]
WantedBy=timers.target
EOF

systemctl daemon-reload
systemctl enable --now walkerjhol-atualiza.timer
/usr/local/bin/walkerjhol-atualiza || true
echo
echo "Pronto. O servidor confere atualizações a cada 10 minutos e instala sozinho."
echo "Ver o histórico de atualizações:  journalctl -u walkerjhol-atualiza --no-pager | tail"
