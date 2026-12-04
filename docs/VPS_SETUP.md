# Production VPS (Hetzner CX22 or equivalent)

A CX22 has 2 vCPU, 4 GB RAM, and 40 GB disk. The app runs from `docker-compose.prod.yml`. Ollama runs on the same machine, not inside Compose. Port 11434 stays closed to the internet.

## 1. Prepare the host

Install Docker and the Compose plugin, copy this repository to the VPS, and create an uncommitted `.env` from `.env.example`. Fill `SECRET_KEY`, the Postgres password, `DATABASE_URL`, `CORS_ORIGINS`, `PUBLIC_WEB_URL`, and `VITE_API_BASE_URL`. Do not commit `.env`.

In the Hetzner firewall, allow SSH, 80, and 443. Do not allow 11434.

## 2. Install Ollama and pull the model

As root, from the repository directory:

```sh
ENV_FILE=.env bash scripts/setup_vps_ollama.sh
```

The script installs Ollama, adds 4 GB of swap when the machine has none (gemma3:4b needs about 4 GB), pulls `gemma3:4b`, and sets these lines in `.env`:

```
OLLAMA_BASE_URL=http://ollama.internal:11434
OLLAMA_MODEL=gemma3:4b
```

`ollama.internal` is mapped to the host from the backend container. The names `ollama` and `host.docker.internal` are not used, because the app rewrites those to localhost.

Ollama listens on all interfaces so the container can reach it. The script denies port 11434 when `ufw` is already active. If `ufw` is off, the Hetzner firewall is what keeps that port closed.

## 3. Start the stack

```sh
docker compose --env-file .env -f docker-compose.prod.yml up -d --build
```

## 4. Confirm both health checks

```sh
ENV_FILE=.env bash scripts/check_vps_health.sh
```

That command requires:

- `GET /api/v1/health` through Nginx to report `"status": "healthy"` (the API and the database).
- Ollama's `GET /api/tags` on the host to list `gemma3:4b`.
- The same Ollama URL from inside the running backend container, using `OLLAMA_BASE_URL`.
