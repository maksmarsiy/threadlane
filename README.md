# Threadlane

Корпоративный микроблог для заранее созданных пользователей. Folio объединяет ленту публикаций, изображения, реакции и подписки в одном интерфейсе. Лента включает публикации пользователя и авторов, на которых он подписан. Сортировку определяет сервер. [Требования](docs/requirements.md) · [Решения](docs/decisions.md)

## Быстрый запуск

Нужны Docker с Compose и свободный локальный порт 8000. При первой сборке требуется доступ к реестрам образов и пакетов. Выполните в корне проекта.

```sh
docker compose up -d --wait
docker compose ps
```

- [Folio](http://127.0.0.1:8000/) открывает демонстрационную ленту от имени Дианы. Профиль выбирается в шапке и восстанавливается после обновления вкладки.
- [Swagger UI](http://127.0.0.1:8000/docs), [ReDoc](http://127.0.0.1:8000/redoc) и [OpenAPI](http://127.0.0.1:8000/openapi.json) доступны на том же порту.
- `GET /healthz` проверяет подключение к PostgreSQL. Compose ждёт готовности БД, затем FastAPI запускается после миграций и заполнения пустой демобазы.

PostgreSQL доступен контейнерам по внутренней сети. Публикуемый порт приложения привязан к `127.0.0.1`. При занятом порте задайте `THREADLANE_PORT` в корневом `.env` по [образцу](.env.example). Для остановки используйте `docker compose down`. При следующем запуске с тем же именем Compose-проекта сохранённый том подключается снова.

### Демонстрационные профили

В Swagger нажмите **Authorize**, введите ключ выбранного профиля и выполните `GET /api/users/me`. Для смены ключа сначала нажмите **Logout** в окне авторизации.

| Профиль | Ключ локального деморежима |
|---|---|
| Диана | `test` |
| Максим | `demo-mikhail` |
| Оксана | `demo-olga` |

При первом запуске пустая БД получает три профиля, подписки, 12 публикаций и лайки. Повторный запуск сохраняет изменения. В рабочем режиме демозаполнение отключено, известные демонстрационные ключи отклоняются. Подробности и примеры ошибок описаны в [контракте API](docs/api.md).

Если том с демоданными создан до смены имён, в меню Folio и в профилях могут отображаться разные имена. Повторный запуск не переименовывает пользователей. Чтобы проверить актуальные демоданные без потери старых, выберите новое имя Compose-проекта и свободный порт, например `THREADLANE_PORT=8001 docker compose -p threadlane-demo-clean up -d --build --wait`. Не удаляйте прежний том.

## Архитектура и структура

FastAPI обслуживает Folio, Swagger, API и изображения на одном origin. Многоэтапная сборка компилирует React и TypeScript через Vite. В рабочий образ попадают готовая статика и зависимости Python. PostgreSQL хранит публикации, реакции, подписки и байты изображений в именованном томе. Alembic управляет схемой.

| Путь | Содержимое |
|---|---|
| `backend/app/` | FastAPI, Pydantic, SQLAlchemy, Psycopg и обработка изображений Pillow |
| `backend/migrations/`, `backend/tests/` | Миграции и тесты Pytest |
| `frontend/src/`, `frontend/tests/` | Folio на React, React Router, TanStack Query, CSS Modules и Lucide React. Тесты Vitest и Testing Library. |
| `Dockerfile`, `compose*.yaml` | Сборка приложения и конфигурации запуска |
| `.github/workflows/backend.yml` | Проверки GitHub Actions |

[Архитектура](docs/architecture.md)

## Локальная разработка

Для работы с Vite запустите backend через Compose и откройте отдельный терминал с Node.js 24.24.0 и npm 11.

```sh
cd frontend
npm ci
npm run dev
```

Откройте [Vite на порту 5173](http://127.0.0.1:5173/). Он проксирует `/api/` и `/media/` в FastAPI. Если Compose использует другой порт, передайте тот же `THREADLANE_PORT` при запуске Vite. Команда `npm run build` собирает обычную версию, `npm run build:demo` — локальную демонстрационную.

Для самостоятельного запуска backend нужны Python 3.14, uv и доступная из текущего окружения база PostgreSQL. Задайте `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER` и `POSTGRES_PASSWORD`. В обычном режиме (`production` по умолчанию) задайте также `MEDIA_SIGNING_KEY_FILE`: путь к доступному процессу файлу подписи. Файл должен содержать не менее 32 случайных байт. Не путайте эту переменную приложения с `THREADLANE_SIGNING_KEY_FILE`, которую читает Compose.

В каталоге `backend/` примените миграции: `uv run --locked alembic upgrade head`. Затем выберите режим:

- **Обычный.** Подготовьте профили и запустите `uv run --locked uvicorn app.main:app --no-access-log`.
- **Локальная демонстрация.** На отдельной пустой БД после миграций выполните `THREADLANE_MODE=demo uv run --locked python -m app.db.seed`, затем `THREADLANE_MODE=demo uv run --locked uvicorn app.main:app --no-access-log`. Без файла подписи деморежим использует временный ключ на время работы процесса.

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

## Обычный режим и запуск на VPS

Используйте дополнительный `compose.production.yaml` и отдельное имя проекта, чтобы получить собственный том PostgreSQL. Публикуемый порт остаётся локальным. Раздачу по HTTPS выполняет обратный прокси на VPS. Compose задаёт режим и при сборке, и при запуске. Если у образа нет маркера режима или он не совпадает с ожидаемым, приложение остановится до миграций. Пересоберите образ с тем же набором файлов Compose, который используете для запуска.

| Переменная Compose | Назначение |
|---|---|
| `THREADLANE_PORT` | Порт приложения на loopback хоста. По умолчанию 8000. |
| `POSTGRES_PASSWORD` | Обязательный пароль в обычном режиме. Для существующего тома смена переменной сама по себе пароль роли не обновляет. |
| `THREADLANE_SIGNING_KEY_FILE` | Путь на хосте к файлу подписи. Внутри контейнера он доступен только для чтения через `MEDIA_SIGNING_KEY_FILE`. |

### Подготовка и запуск

1. Установите Docker с Compose. Создайте выделенный каталог конфигурации вне каталога проекта. Сгенерируйте случайный пароль PostgreSQL и файл подписи из 32 случайных байт. Ограничьте доступ к файлу с окружением. Для Linux с обычным Docker Engine предоставьте чтение файла подписи UID 10001, например через владельца 10001 и права `0400`. Compose монтирует файловые секреты напрямую. [Файловые секреты в Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/)
2. Создайте `/srv/threadlane-config/production.env` с переменными из таблицы. Укажите абсолютный путь к файлу подписи в `THREADLANE_SIGNING_KEY_FILE`. Из каталога проекта выполните следующие команды.

   ```sh
   threadlane_compose() {
     docker compose --env-file /srv/threadlane-config/production.env -p threadlane-prod -f compose.yaml -f compose.production.yaml "$@"
   }

   threadlane_compose up -d --build --wait
   threadlane_compose ps
   curl --fail http://127.0.0.1:8000/healthz
   ```

3. В чистой обычной базе создайте профили операторской командой. Для каждого пользователя запустите её отдельно. Введите имя и уникальный случайный ключ из менеджера секретов с энтропией не менее 32 байт. Ввод ключа скрыт, БД сохраняет его отпечаток. После успешного создания команда печатает путь к профилю.

   **Первая подписка.** У новых профилей нет подписок. После проверки HTTPS и защиты журналов передайте участникам ссылки на профили коллег, например `https://threadlane.example.com/profile/2`. Подставьте свой домен и выданный командой путь. Ключи передавайте отдельно, не добавляйте их в URL. Войдите под другим пользователем, откройте ссылку, нажмите «Подписаться» и убедитесь, что коллега появился в списке «Подписки».

   ```sh
   threadlane_compose exec app python -c '
   from getpass import getpass
   from app.core.config import Settings
   from app.core.keys import DEMO_USERS, key_digest
   from app.db.models import User
   from app.db.session import create_database_engine, create_session_factory

   name = input("Имя пользователя: ").strip()
   key = getpass("Ключ API: ")
   if not name or len(key) < 32 or not key.isascii() or any(c.isspace() for c in key):
       raise SystemExit("Нужны имя и случайный ASCII-ключ длиной от 32 символов без пробелов.")
   if key in {demo_key for _, demo_key in DEMO_USERS}:
       raise SystemExit("Демонстрационные ключи запрещены.")
   sessions = create_session_factory(create_database_engine(Settings()))
   with sessions.begin() as session:
       user = User(name=name, api_key_hash=key_digest(key))
       session.add(user)
       session.flush()
       profile_path = f"/profile/{user.id}"
   print("Путь к профилю:", profile_path)
   '
   ```

4. Настройте выделенный HTTPS-прокси на VPS по [шаблону Caddy](deploy/Caddyfile). Для существующего общего прокси не заменяйте глобальную конфигурацию этим шаблоном: сначала проверьте настройки журналов для Threadlane и влияние на другие сайты. Приложение должно остаться доступно только на loopback.
5. До передачи рабочих ключей пройдите [проверку HTTPS и журналов на VPS](docs/https-proxy.md) с синтетическими данными. Не открывайте рабочий доступ, пока не проверены журналы ошибок, журналы доступа и подключённые сборщики. Затем проверьте вход, прямую ссылку на профиль и публикацию с изображением.

Для остановки используйте `threadlane_compose down`. Перед обновлением сделайте резервную копию PostgreSQL и файла подписи. Дамп БД содержит публикации и изображения. Храните его отдельно с ограниченным доступом и проверяйте восстановление в изолированном окружении. Для обновления применяйте ту же команду `up -d --build --wait` с прежним именем проекта и конфигурацией.
