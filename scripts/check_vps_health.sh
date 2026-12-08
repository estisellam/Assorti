#!/usr/bin/env bash
# Confirm the public API health check and Ollama both answer.
# Backend: GET /api/v1/health (process and database).
# Ollama:  GET /api/tags on the host, and the same URL from the backend container
#          when that container is running.
set -euo pipefail

ENV_FILE="${ENV_FILE:-.env}"
COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.prod.yml}"
HTTP_PORT="80"
OLLAMA_BASE_URL_VALUE="http://127.0.0.1:11434"

if [[ -f "${ENV_FILE}" ]]; then
  http_port_line="$(grep -E '^HTTP_PORT=' "${ENV_FILE}" | tail -n 1 || true)"
  ollama_line="$(grep -E '^OLLAMA_BASE_URL=' "${ENV_FILE}" | tail -n 1 || true)"
  if [[ -n "${http_port_line}" ]]; then
    HTTP_PORT="${http_port_line#HTTP_PORT=}"
  fi
  if [[ -n "${ollama_line}" ]]; then
    OLLAMA_BASE_URL_VALUE="${ollama_line#OLLAMA_BASE_URL=}"
  fi
fi

https_port="443"
https_port_line="$(grep -E '^HTTPS_PORT=' "${ENV_FILE}" | tail -n 1 || true)"
if [[ -n "${https_port_line}" ]]; then
  https_port="${https_port_line#HTTPS_PORT=}"
fi
api_url="https://127.0.0.1:${https_port}/api/v1/health"
api_body="$(curl -fsSk "${api_url}")"
printf '%s\n' "${api_body}"
printf '%s' "${api_body}" | grep -q '"status":"healthy"' || {
  # The response may be pretty-printed.
  printf '%s' "${api_body}" | grep -q '"status": "healthy"'
}

host_tags="$(curl -fsS "http://127.0.0.1:11434/api/tags")"
printf '%s' "${host_tags}" | grep -q 'gemma3:4b'

if command -v docker >/dev/null 2>&1 && [[ -f "${COMPOSE_FILE}" ]]; then
  if docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" ps --status running --services 2>/dev/null | grep -qx backend; then
    docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" exec -T \
      --user 10001 --entrypoint python backend -c \
      "import os, urllib.request; urllib.request.urlopen(os.environ['OLLAMA_BASE_URL'].rstrip('/') + '/api/tags', timeout=5).read()" \
      >/dev/null
  fi
fi

echo "Backend health and Ollama both answered."
