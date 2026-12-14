#!/bin/sh
set -eu

# Compose задаёт ожидаемый режим независимо от маркера сборки в образе.
case "${THREADLANE_MODE:-}" in
    production|demo) ;;
    *) echo "Не задан допустимый режим запуска Threadlane." >&2; exit 1 ;;
esac
if [ ! -f frontend-mode ] || [ "$(cat frontend-mode)" != "$THREADLANE_MODE" ]; then
    echo "Маркер frontend отсутствует или не соответствует режиму запуска. Пересоберите образ." >&2
    exit 1
fi

alembic upgrade head
python -m app.db.seed
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --no-access-log
