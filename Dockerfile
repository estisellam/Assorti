# Production image. Two targets from one file:
#   backend — FastAPI on port 8000
#   web     — Nginx serving the built frontend and proxying /api and /uploads
# Build args select the base images. No secrets belong in this file.

ARG NODE_IMAGE=node:24-bookworm-slim
ARG PYTHON_IMAGE=python:3.12-slim-bookworm
ARG NGINX_IMAGE=nginx:1.27-alpine

FROM ${NODE_IMAGE} AS frontend
WORKDIR /src
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/index.html frontend/vite.config.ts frontend/tsconfig.json frontend/tsconfig.app.json frontend/tsconfig.node.json ./
COPY frontend/public ./public
COPY frontend/src ./src
# Absolute URL, baked in at build time. The client parses it with the URL constructor.
ARG VITE_API_BASE_URL
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
RUN test -n "$VITE_API_BASE_URL"
RUN npm run build

FROM ${PYTHON_IMAGE} AS backend
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/opt/assorti/backend \
    HOME=/opt/assorti \
    U2NET_HOME=/opt/assorti/models
WORKDIR /opt/assorti/backend
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 util-linux \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 assorti \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin assorti
COPY backend/requirements.beta.txt /tmp/requirements.beta.txt
RUN python -m pip install --no-deps --only-binary=:all: -r /tmp/requirements.beta.txt \
    && python -m pip check \
    && rm /tmp/requirements.beta.txt
COPY backend/app ./app
COPY backend/alembic ./alembic
COPY backend/alembic.ini ./alembic.ini
COPY deploy/prod-entrypoint.sh /opt/assorti/prod-entrypoint.sh
RUN mkdir -p /opt/assorti/uploads /opt/assorti/database /opt/assorti/models \
    && chmod 755 /opt/assorti/prod-entrypoint.sh \
    && chown -R 10001:10001 /opt/assorti
EXPOSE 8000
ENTRYPOINT ["/opt/assorti/prod-entrypoint.sh"]
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--proxy-headers", "--forwarded-allow-ips", "*"]

FROM ${NGINX_IMAGE} AS web
COPY nginx/nginx.conf /etc/nginx/nginx.conf
COPY --from=frontend /src/dist /usr/share/nginx/html
EXPOSE 80
