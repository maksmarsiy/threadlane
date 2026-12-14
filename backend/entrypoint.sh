#!/bin/sh
set -eu

if [ -f frontend-mode ] && [ "$(cat frontend-mode)" != "${THREADLANE_MODE:-production}" ]; then
    echo "Режим frontend не совпадает с режимом приложения. Пересоберите образ." >&2
    exit 1
fi

alembic upgrade head
python -m app.db.seed
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --no-access-log
