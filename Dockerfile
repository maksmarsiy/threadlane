# syntax=docker/dockerfile:1
FROM ghcr.io/astral-sh/uv:0.13.15 AS uv
FROM node:24.24.0-bookworm-slim AS frontend
WORKDIR /src
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/index.html frontend/tsconfig.json frontend/vite.config.ts ./
COPY frontend/src ./src
COPY frontend/tests ./tests
ARG THREADLANE_MODE=production
RUN case "$THREADLANE_MODE" in \
      production) npm run build ;; \
      demo) npm run build:demo ;; \
      *) exit 1 ;; \
    esac && printf '%s\n' "$THREADLANE_MODE" > /src/frontend-mode

FROM python:3.14-slim-bookworm

WORKDIR /app
ARG THREADLANE_MODE=production
ENV THREADLANE_MODE=${THREADLANE_MODE} \
    THREADLANE_FRONTEND_DIR=/app/frontend \
    PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

COPY backend/.python-version backend/pyproject.toml backend/uv.lock ./
RUN --mount=type=bind,from=uv,source=/uv,target=/bin/uv \
    uv sync --locked --no-dev --no-python-downloads --no-cache

COPY backend/app ./app
COPY backend/alembic.ini backend/entrypoint.sh ./
COPY backend/migrations ./migrations

COPY --from=frontend /src/dist ./frontend
COPY --from=frontend /src/frontend-mode ./frontend-mode

USER 10001:10001
EXPOSE 8000
CMD ["sh", "entrypoint.sh"]
