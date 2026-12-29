# syntax=docker/dockerfile:1.7

FROM ghcr.io/astral-sh/uv:0.14.0 AS uv-bin

FROM python:3.13-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1

COPY --from=uv-bin /uv /bin/uv

WORKDIR /app
COPY pyproject.toml uv.lock README.md LICENSE alembic.ini ./
COPY src ./src

RUN uv sync --frozen --no-dev --no-editable --extra security --extra epub

FROM python:3.13-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH" \
    PIXALL_SERVER__HOST=0.0.0.0 \
    PIXALL_SERVER__PORT=4001 \
    PIXALL_SERVER__ROLE=server \
    PIXALL_STORAGE__SQLITE_PATH=/data/pixall.db

RUN groupadd --gid 10001 pixall \
    && useradd --uid 10001 --gid pixall --home-dir /data --create-home pixall \
    && mkdir -p /data /archive \
    && chown -R pixall:pixall /data /archive

WORKDIR /app
COPY --from=builder --chown=pixall:pixall /app/.venv /app/.venv
COPY --from=builder --chown=pixall:pixall /app/alembic.ini /app/alembic.ini
COPY --from=builder --chown=pixall:pixall /app/LICENSE /app/LICENSE

USER pixall
VOLUME ["/data", "/archive"]
EXPOSE 4001

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request; headers = {}; tok = os.environ.get('PIXALL_API_TOKEN', ''); headers.update({'Authorization': 'Bearer ' + tok} if tok else {}); req = urllib.request.Request('http://127.0.0.1:' + os.environ.get('PIXALL_SERVER__PORT', '4001') + '/api/v1/status', headers=headers); urllib.request.urlopen(req, timeout=3).read()"]

ENTRYPOINT ["pixall"]
CMD ["serve"]
