# Threadlane

Threadlane — корпоративный микроблог для заранее созданных пользователей, разработанный как самостоятельный портфолио-проект. В интерфейсе Folio можно публиковать записи с изображениями, ставить лайки и подписываться на коллег. В ленте видны свои записи и публикации авторов подписок. Записи с наибольшим числом лайков отображаются первыми.

Публичный демонстрационный стенд отключён. Демо доступно локально через Docker Compose.

## Локальный запуск

Установите Docker с Compose. В корне проекта выполните команду.

```sh
docker compose up -d --build --wait
```

Откройте [Folio](http://127.0.0.1:8000/). По умолчанию лента открывается от имени Дианы. Профиль можно сменить в шапке. На том же порту доступны [Swagger UI](http://127.0.0.1:8000/docs), [ReDoc](http://127.0.0.1:8000/redoc) и [OpenAPI](http://127.0.0.1:8000/openapi.json).

Если порт 8000 занят, задайте `THREADLANE_PORT` по [образцу `.env`](.env.example). Команда `docker compose down` останавливает контейнеры с сохранением тома PostgreSQL.

### Демонстрационные профили

В Swagger нажмите **Authorize**, введите ключ выбранного профиля и выполните `GET /api/users/me`. Для смены ключа сначала нажмите **Logout** в окне авторизации.

| Профиль | Ключ локального деморежима |
|---|---|
| Диана | `demo-diana` |
| Максим | `demo-maxim` |
| Оксана | `demo-oksana` |

При первом запуске пустая база получает три профиля, подписки, 12 публикаций и лайки. При запуске обновлённой версии с прежним томом приложение обновляет отпечатки ключей в существующих демопрофилях. ID, имена и связанные данные сохраняются.

Настройка production-окружения и HTTPS описана в [инструкции по развёртыванию](docs/deployment.md).

## Архитектура и структура

FastAPI обслуживает Folio, Swagger, API и изображения на одном origin. Многоэтапная сборка компилирует React и TypeScript через Vite. В рабочий образ попадают готовая статика и зависимости Python. PostgreSQL хранит публикации, реакции, подписки и байты изображений в именованном томе. Alembic управляет схемой.

| Путь | Содержимое |
|---|---|
| `backend/app/` | FastAPI, Pydantic, SQLAlchemy, Psycopg и обработка изображений Pillow |
| `backend/migrations/`, `backend/tests/` | Миграции и тесты Pytest |
| `frontend/src/`, `frontend/tests/` | Folio на React, React Router, TanStack Query, CSS Modules и Lucide React. Тесты Vitest и Testing Library. |
| `Dockerfile`, `compose*.yaml` | Сборка приложения и конфигурации запуска |
| `.github/workflows/backend.yml` | Проверки GitHub Actions |

[Архитектура](docs/architecture.md) · [Контракт API](docs/api.md) · [Требования](docs/requirements.md) · [История решений](docs/decisions.md)

## Локальная разработка

Для работы с Vite запустите backend через Compose и откройте отдельный терминал с Node.js 24.24.0 и npm 11.

```sh
cd frontend
npm ci
npm run dev
```

Откройте [Vite на порту 5173](http://127.0.0.1:5173/). Он проксирует `/api/` и `/media/` в FastAPI. Если Compose использует другой порт, передайте тот же `THREADLANE_PORT` при запуске Vite. Команда `npm run build` собирает обычную версию, `npm run build:demo` — локальную демонстрационную.

Для запуска backend без Compose нужны Python 3.14, uv и отдельная локальная база PostgreSQL. Задайте `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER` и `POSTGRES_PASSWORD`. В каталоге `backend/` примените миграции и запустите деморежим.

```sh
uv run --locked alembic upgrade head
THREADLANE_MODE=demo uv run --locked python -m app.db.seed
THREADLANE_MODE=demo uv run --locked uvicorn app.main:app --no-access-log
```

## Проверки и CI

```sh
cd frontend
npm ci
npm run lint
npm run format:check
npm run typecheck
npm test
npm run build
```

Для backend используйте выделенную тестовую БД PostgreSQL 18 и роль с правом создавать схемы. Задайте соответствующие `POSTGRES_*` перед запуском. Миграции применяются к выбранной базе, тесты создают и удаляют собственные схемы.

```sh
cd backend
uv sync --locked
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync mypy
uv run --no-sync alembic upgrade head
uv run --no-sync alembic check
THREADLANE_TEST_DB=1 uv run --no-sync pytest --cov=app --cov-branch --cov-report=term-missing
```

GitHub Actions запускает эти проверки для `main` и pull request в `main`, публикует покрытие backend в сводке задания и собирает образы для двух режимов. Развёртывание выполняется отдельно.
