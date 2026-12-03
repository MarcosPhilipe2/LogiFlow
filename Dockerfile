FROM python:3.12.16-alpine3.24@sha256:c5ba3deef00c7758561a0f03c26f44f10589263d40e732b8748e0d1f38f6dd89

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DATABASE_URL=sqlite:////dados/logiflow.db \
    PORT=8000

WORKDIR /app
COPY requirements.txt ./
RUN apk upgrade --no-cache \
    && python -m pip install --no-cache-dir --only-binary=:all: -r requirements.txt \
    && addgroup -g 10001 logiflow \
    && adduser -D -u 10001 -G logiflow logiflow \
    && mkdir /dados \
    && chown logiflow:logiflow /dados

COPY app ./app
COPY alembic ./alembic
COPY alembic.ini ./
COPY scripts ./scripts
COPY docker ./docker

USER logiflow
EXPOSE 8000
VOLUME ["/dados"]
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD ["python", "/app/docker/healthcheck.py"]
ENTRYPOINT ["python", "/app/docker/iniciar.py"]
