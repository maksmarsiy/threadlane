# Развёртывание Threadlane на VPS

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
   from app.core.keys import RESERVED_DEMO_KEYS, key_digest
   from app.db.models import User
   from app.db.session import create_database_engine, create_session_factory

   name = input("Имя пользователя: ").strip()
   key = getpass("Ключ API: ")
   if not name or len(key) < 32 or not key.isascii() or any(c.isspace() for c in key):
       raise SystemExit("Нужны имя и случайный ASCII-ключ длиной от 32 символов без пробелов.")
   if key in RESERVED_DEMO_KEYS:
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

4. Настройте выделенный HTTPS-прокси на VPS по [шаблону Caddy](../deploy/Caddyfile). Для существующего общего прокси не заменяйте глобальную конфигурацию этим шаблоном: сначала проверьте настройки журналов для Threadlane и влияние на другие сайты. Приложение должно остаться доступно только на loopback.
5. До передачи рабочих ключей пройдите [проверку HTTPS и журналов](#https-и-журналы) с синтетическими данными. Не открывайте рабочий доступ, пока не проверены журналы ошибок, журналы доступа и подключённые сборщики. Затем проверьте вход, прямую ссылку на профиль и публикацию с изображением.

Для остановки используйте `threadlane_compose down`. Перед обновлением сделайте резервную копию PostgreSQL и файла подписи. Дамп БД содержит публикации и изображения. Храните его отдельно с ограниченным доступом и проверяйте восстановление в изолированном окружении. Для обновления применяйте ту же команду `up -d --build --wait` с прежним именем проекта и конфигурацией.

### Запуск backend без Compose

Установите Python 3.14 и uv. Задайте `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER` и `POSTGRES_PASSWORD` для отдельной production-базы. Задайте `THREADLANE_MODE=production` и `MEDIA_SIGNING_KEY_FILE` с путём к доступному процессу файлу подписи из 32 или более случайных байт. Переменную `THREADLANE_SIGNING_KEY_FILE` использует Compose.

Из каталога `backend/` выполните `uv run --locked alembic upgrade head`, подготовьте профили и запустите `uv run --locked uvicorn app.main:app --no-access-log`.

## HTTPS и журналы

Сначала используйте закрытый стенд и тестовые данные. Если порт 443 уже занят, настройте HTTPS через действующий прокси или выделите отдельный адрес для Caddy.

### Настройка прокси

[Шаблон Caddyfile](../deploy/Caddyfile) рассчитан на **отдельный экземпляр Caddy** на том же хосте, что и контейнеры production Compose. Глобальный фильтр действует на все сайты процесса. Не заменяйте им конфигурацию общего сервера.

- В копии шаблона замените `threadlane.example.com` на свой домен. Если изменили `THREADLANE_PORT`, замените `8000` на фактический порт. Контейнер приложения должен оставаться доступен только на loopback. Убедитесь, что за прокси именно production, а не демостенд.
- Настройте DNS и выпуск сертификата. До окончания проверки ограничьте доступ к приложению на внешнем периметре, сохранив возможность подтверждения домена. Не отключайте проверку TLS.
- На выделенном VPS с Caddy под systemd сохраните резервную копию прежней конфигурации. Проверьте подготовленный файл, затем установите его и перечитайте конфигурацию. Ниже пример для уже работающей службы и файла `/etc/caddy/Threadlane.candidate`, доступного пользователю `caddy`.

```bash
caddy version
sudo -u caddy caddy validate --config /etc/caddy/Threadlane.candidate --adapter caddyfile
# Только после успешной проверки:
sudo install -m 0644 /etc/caddy/Threadlane.candidate /etc/caddy/Caddyfile
sudo systemctl reload caddy
```

[Глобальный журнал](https://caddyserver.com/docs/caddyfile/options#log) исключает пространство имён `http`, включая ошибки с исходным запросом. [Журнал сайта](https://caddyserver.com/docs/caddyfile/directives/log#filter) пишет в stderr статус, длительность и объём ответа, удаляя весь объект запроса, заголовки ответа и идентификатор пользователя. Цена такого выбора: в журнале нет подробной причины HTTP-ошибки. Сами запросы проходят к FastAPI без удаления ключа или изменения пути. Не включайте debug, дополнительные журналы запросов и запись тел в трассировку.

### Контроль перед открытием доступа

Используйте Bash, Python 3 и функцию `threadlane_compose` из раздела «Подготовка и запуск». Все команды проверки выполняйте в одном терминале без `set -x`. Введите адрес своего сайта вместо примера. Пробные заголовки и пути ниже вымышлены.

```bash
set -o pipefail
site=https://threadlane.example.com
since=$(date +%s)
utc=$(date -u -d "@$since" +%Y-%m-%dT%H:%M:%SZ)
marker="tl-log-check-$since"
probe() {
  curl -q --silent --show-error --max-time 10 --output /dev/null \
    --write-out '%{http_code}\n' --header "api-key: $marker-key" "$site$1"
}
```

1. **Ошибка прокси.** До первого запуска приложения на закрытом стенде при свободном порте upstream выполните `probe "/media/$marker-before"`. Ожидается **502**. Если приложение уже работает, не останавливайте его ради теста: используйте согласованное окно проверки на этом VPS с отдельным недоступным тестовым upstream и теми же правилами журналирования. Верните рабочий адрес, проверьте и перечитайте конфигурацию. Без подтверждения сценария 502 проверка неполна.
2. **Ответы приложения.** Запустите production по инструкции выше. Проверьте ожидаемые статусы:

```bash
probe /healthz                  # 200
probe /api/users/me             # 401: вымышленный ключ
probe "/media/$marker-image"    # 403: вымышленная ссылка
```

3. **Успешный сценарий.** В отдельном браузере с одноразовым тестовым профилем войдите через HTTPS, опубликуйте тестовое изображение и откройте его. Проверьте ответы 200 профиля и изображения. Не вставляйте действующий ключ или подписанную ссылку в команды, отчёты или скриншоты.
4. **Журналы.** Дождитесь записи событий. Функция ниже ничего не сохраняет и выводит только счётчики и статусы. Для проверки значения тестового ключа введите его в скрытом приглашении для каждого потока. Нужен интерактивный терминал.

```bash
check_log() {
  python3 -c '
import getpass, json, re, sys
key = getpass.getpass("Ключ одноразового профиля: ")
if not key:
    sys.exit("Проверка не выполнена: пустой ключ")
hits = rows = 0
codes = set()
for line in sys.stdin:
    rows += 1
    text = line.replace("\\/", "/")
    bad = key in text or sys.argv[2] in text or re.search(
        r"api-key|/media/|\d+\.\d+\.[0-9a-f]{64}", text, re.I)
    if sys.argv[1] == "caddy":
        try:
            event = json.loads(line)
        except ValueError:
            event = {}
        if isinstance(event, dict) and str(event.get("logger", "")).startswith("http."):
            bad = bad or any(name in event for name in ("request", "resp_headers", "user_id"))
            if isinstance(event.get("status"), int):
                codes.add(event["status"])
    hits += int(bool(bad))
print("Строк:", rows, "подозрительных:", hits, "HTTP:", sorted(codes))
missing = sys.argv[1] == "caddy" and not {200, 401, 403, 502}.issubset(codes)
sys.exit(1 if hits or missing or not rows else 0)
' "$1" "$marker"
}
sudo journalctl -u caddy --since "@$since" -o cat --no-pager | check_log caddy
threadlane_compose logs --no-color --since "$utc" app db | check_log compose
```

Обе команды должны завершиться с кодом 0. Для Caddy нужны записи с ожидаемыми статусами и без полей запроса; для Compose список HTTP-статусов не нужен. Если поток пуст, проверьте источник, доступ и окно времени: тишина не доказывает фильтрацию. Проверьте также системные журналы, внешний балансировщик, централизованный сбор логов и трассировку, если они используются. Для нештатных форматов и кодировок отдельно проверьте, какие данные реально сохраняются.

При совпадении не публикуйте сырые журналы. Оставьте доступ закрытым, ограничьте доступ к записям, замените затронутый ключ, исправьте фильтрацию и повторите проверку. После теста выведите тестовый ключ из обращения. По итогам проверки зафиксируйте версию Caddy, дату, окружение, статусы, проверенные источники и результат без секретов.
