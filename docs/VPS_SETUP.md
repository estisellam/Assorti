# Production VPS (Hetzner CX22 or equivalent, Ubuntu 24.04)

A CX22 has 2 vCPU, 4 GB RAM, and 40 GB disk. The app runs from `docker-compose.prod.yml`. Ollama runs on the same machine, not inside Compose. Port 11434 stays closed to the internet. Allow SSH, 80, and 443 in the Hetzner firewall.

## 1. Provision the host

As root on a fresh Ubuntu 24.04 server:

```sh
curl -fsSL https://raw.githubusercontent.com/estisellam/Assorti/beta-launch/scripts/setup_vps.sh | bash
```

`scripts/setup_vps.sh` installs Docker Engine and the Compose plugin, clones `beta-launch` into `/opt/assorti`, copies `.env.example` to `.env` when that file is missing, installs Ollama, and pulls `gemma3:4b`. It adds 4 GB of swap when the machine has none. An existing `.env` is left in place.

Override the defaults with `REPO_URL`, `BRANCH`, or `APP_DIR` when the checkout should live somewhere else.

## 2. Fill secrets

Edit `/opt/assorti/.env`. Set `SECRET_KEY`, `POSTGRES_PASSWORD`, `DATABASE_URL`, `CORS_ORIGINS`, `PUBLIC_WEB_URL`, and `VITE_API_BASE_URL`. The setup script writes:

```
OLLAMA_BASE_URL=http://ollama.internal:11434
OLLAMA_MODEL=gemma3:4b
```

`ollama.internal` is mapped to the host from the backend container. The names `ollama` and `host.docker.internal` are not used, because the app rewrites those to localhost. Do not commit `.env`.

Ollama listens on all interfaces so the container can reach it. The Ollama installer denies port 11434 when `ufw` is already active. If `ufw` is off, the Hetzner firewall is what keeps that port closed.

## 3. Start the stack

```sh
cd /opt/assorti
docker compose --env-file .env -f docker-compose.prod.yml up -d --build
```

## 4. Confirm both health checks

```sh
curl -fsSk https://127.0.0.1/api/v1/health
curl -fsS http://127.0.0.1:11434/api/tags
ENV_FILE=.env bash scripts/check_vps_health.sh
```

That requires:

- `GET /api/v1/health` through Nginx to report `"status": "healthy"` (the API and the database).
- Ollama at `http://127.0.0.1:11434/api/tags` to list `gemma3:4b`.
- The same Ollama URL from inside the running backend container, using `OLLAMA_BASE_URL`.
