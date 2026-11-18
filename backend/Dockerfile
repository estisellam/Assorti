# Required immutable approved Python 3.12 slim/bookworm image, including digest.
ARG PYTHON_IMAGE
FROM ${PYTHON_IMAGE}
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/opt/assorti/backend:/opt/assorti
WORKDIR /opt/assorti
COPY backend/requirements.beta.txt /opt/assorti/backend/requirements.beta.txt
RUN python -m pip install --no-deps --only-binary=:all: -r backend/requirements.beta.txt \
    && python -m pip check \
    && groupadd --gid 10001 assorti \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin assorti \
    && mkdir -p uploads database \
    && chown 10001:10001 uploads database \
    && chmod 0700 uploads database
COPY backend/app /opt/assorti/backend/app
COPY backend/alembic /opt/assorti/backend/alembic
COPY backend/alembic.ini /opt/assorti/backend/alembic.ini
COPY deploy/entrypoint.py deploy/restore_guard.py /opt/assorti/deploy/
USER 10001:10001
EXPOSE 8000
ENTRYPOINT ["python", "/opt/assorti/deploy/entrypoint.py"]
CMD ["serve"]
