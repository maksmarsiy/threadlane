# syntax=docker/dockerfile:1
FROM ghcr.io/astral-sh/uv:0.13.15 AS uv
FROM python:3.14-slim-bookworm

WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

COPY backend/.python-version backend/pyproject.toml backend/uv.lock ./
RUN --mount=type=bind,from=uv,source=/uv,target=/bin/uv \
    uv sync --locked --no-dev --no-python-downloads --no-cache

COPY backend/app ./app
COPY backend/alembic.ini backend/entrypoint.sh ./
COPY backend/migrations ./migrations

USER 10001:10001
EXPOSE 8000
CMD ["sh", "entrypoint.sh"]
