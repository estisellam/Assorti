#!/usr/bin/env bash
# Prepare a fresh Ubuntu 24.04 VPS (Hetzner CX22 or equivalent).
# Installs Docker, clones this repo, copies .env.example to .env when missing,
# installs Ollama, and pulls gemma3:4b.
# Run as root: bash scripts/setup_vps.sh
#   or, before the clone: curl -fsSL <raw-script-url> | bash
# Does not open port 11434. Fill .env before starting Compose.
set -euo pipefail

REPO_URL="${REPO_URL:-https://github.com/estisellam/Assorti.git}"
BRANCH="${BRANCH:-beta-launch}"
APP_DIR="${APP_DIR:-/opt/assorti}"
MODEL="gemma3:4b"

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Run this script as root on the Ubuntu VPS." >&2
  exit 1
fi

if [[ ! -r /etc/os-release ]]; then
  echo "This script supports Ubuntu 24.04 only." >&2
  exit 1
fi
# shellcheck disable=SC1091
. /etc/os-release
if [[ "${ID:-}" != "ubuntu" || "${VERSION_ID:-}" != "24.04" ]]; then
  echo "This script supports Ubuntu 24.04 only (found ${ID:-unknown} ${VERSION_ID:-unknown})." >&2
  exit 1
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y ca-certificates curl git python3

if ! command -v docker >/dev/null 2>&1 || ! docker compose version >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sh
fi
docker compose version >/dev/null

if [[ -d "${APP_DIR}/.git" ]]; then
  git -C "${APP_DIR}" fetch origin "${BRANCH}"
  git -C "${APP_DIR}" checkout "${BRANCH}"
  git -C "${APP_DIR}" pull --ff-only origin "${BRANCH}"
else
  git clone --branch "${BRANCH}" "${REPO_URL}" "${APP_DIR}"
fi

if [[ ! -f "${APP_DIR}/.env" ]]; then
  cp "${APP_DIR}/.env.example" "${APP_DIR}/.env"
  echo "Copied .env.example to ${APP_DIR}/.env. Replace the placeholders before starting the app."
fi

ENV_FILE="${APP_DIR}/.env" bash "${APP_DIR}/scripts/setup_vps_ollama.sh"

echo "Checking Ollama at http://127.0.0.1:11434"
tags="$(curl -fsS "http://127.0.0.1:11434/api/tags")"
printf '%s' "${tags}" | grep -q "${MODEL}"

http_port="80"
http_port_line="$(grep -E '^HTTP_PORT=' "${APP_DIR}/.env" | tail -n 1 || true)"
if [[ -n "${http_port_line}" ]]; then
  http_port="${http_port_line#HTTP_PORT=}"
fi
health_url="http://127.0.0.1:${http_port}/api/v1/health"
if curl -fsS "${health_url}" >/dev/null 2>&1; then
  ENV_FILE="${APP_DIR}/.env" bash "${APP_DIR}/scripts/check_vps_health.sh"
else
  echo "Ollama answered on localhost:11434 and ${MODEL} is present."
  echo "The API is not running yet. Edit ${APP_DIR}/.env, then start and confirm both checks:"
  echo "  cd ${APP_DIR}"
  echo "  docker compose --env-file .env -f docker-compose.prod.yml up -d --build"
  echo "  ENV_FILE=.env bash scripts/check_vps_health.sh"
  echo "That check requires GET /api/v1/health and http://127.0.0.1:11434/api/tags."
fi
