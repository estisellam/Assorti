#!/usr/bin/env bash
# Install Ollama on an Ubuntu VPS (Hetzner CX22, 4 GB RAM, or equivalent),
# pull gemma3:4b, and point the production .env at it.
# Run as root from the app directory: sudo ENV_FILE=.env bash scripts/setup_vps_ollama.sh
# Does not open port 11434. Keep that port closed in the Hetzner firewall.
set -euo pipefail

MODEL="gemma3:4b"
ENV_FILE="${ENV_FILE:-.env}"
# Hostname is added by docker-compose.prod.yml (extra_hosts). It is not
# "ollama" or "host.docker.internal", which the app rewrites to localhost.
OLLAMA_BASE_URL_VALUE="http://ollama.internal:11434"

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Run this script as root on the Ubuntu VPS." >&2
  exit 1
fi

if [[ ! -r /etc/os-release ]] || ! grep -q '^ID=ubuntu$' /etc/os-release; then
  echo "This script supports Ubuntu only." >&2
  exit 1
fi

if [[ ! -f "${ENV_FILE}" ]]; then
  echo "Missing ${ENV_FILE}. Copy .env.example to .env and fill the secrets first." >&2
  exit 1
fi

# gemma3:4b asks for about 4 GB. A CX22 has 4 GB of RAM, so add swap when none exists.
if [[ -z "$(swapon --show=NAME --noheadings)" ]]; then
  if [[ ! -f /swapfile ]]; then
    fallocate -l 4G /swapfile
    chmod 600 /swapfile
    mkswap /swapfile
  fi
  swapon /swapfile
  grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

if ! command -v ollama >/dev/null 2>&1; then
  curl -fsSL https://ollama.com/install.sh | sh
fi

install -d /etc/systemd/system/ollama.service.d
cat > /etc/systemd/system/ollama.service.d/override.conf <<'EOF'
[Service]
Environment="OLLAMA_HOST=127.0.0.1:11434"
EOF
systemctl daemon-reload
systemctl enable ollama
systemctl restart ollama

ready=0
for _ in $(seq 1 30); do
  if curl -fsS "http://127.0.0.1:11434/api/tags" >/dev/null; then
    ready=1
    break
  fi
  sleep 1
done
if [[ "${ready}" -ne 1 ]]; then
  echo "Ollama did not answer on 127.0.0.1:11434." >&2
  exit 1
fi

ollama pull "${MODEL}"

python3 - "${ENV_FILE}" "${OLLAMA_BASE_URL_VALUE}" "${MODEL}" <<'PY'
import sys
from pathlib import Path

path, base_url, model = sys.argv[1:]
file = Path(path)
lines = file.read_text(encoding="utf-8").splitlines()
updates = {"OLLAMA_BASE_URL": base_url, "OLLAMA_MODEL": model}
seen = set()
rewritten = []
for line in lines:
    key = line.split("=", 1)[0] if "=" in line and not line.startswith("#") else None
    if key in updates:
        rewritten.append(f"{key}={updates[key]}")
        seen.add(key)
    else:
        rewritten.append(line)
for key, value in updates.items():
    if key not in seen:
        rewritten.append(f"{key}={value}")
file.write_text("\n".join(rewritten) + "\n", encoding="utf-8")
PY

# The daemon listens on localhost only. Forward the Docker bridge to that port
# so the backend container can still call ollama.internal, then close 11434
# to every other source.
sysctl -w net.ipv4.conf.all.route_localnet=1
mkdir -p /etc/sysctl.d
echo 'net.ipv4.conf.all.route_localnet=1' > /etc/sysctl.d/99-assorti-ollama.conf
if ! iptables -t nat -C PREROUTING -p tcp --dport 11434 -j DNAT --to-destination 127.0.0.1:11434 2>/dev/null; then
  iptables -t nat -A PREROUTING -p tcp --dport 11434 -j DNAT --to-destination 127.0.0.1:11434
fi
apt-get update
apt-get install -y ufw iptables
if command -v ufw >/dev/null 2>&1; then
  ufw allow OpenSSH
  ufw allow 80/tcp
  ufw allow 443/tcp
  ufw allow from 172.16.0.0/12 to any port 11434 proto tcp
  ufw deny 11434/tcp
  ufw --force enable
fi

echo "Ollama is installed and ${MODEL} is pulled."
echo "OLLAMA_BASE_URL=${OLLAMA_BASE_URL_VALUE} is set in ${ENV_FILE}."
echo "Leave port 11434 closed in the Hetzner firewall, then rebuild the stack."
echo "Confirm with: bash scripts/check_vps_health.sh"
