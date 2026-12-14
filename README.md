# Подання робіт

Flask і PostgreSQL. [Результати релізу](REPORT.md) · [Вихідні дані](evidence)

## Запуск

Docker Compose v2, Python 3.12, GitHub CLI. Образи з CI зібрані для Linux ARM64.
На x86 потрібна емуляція ARM64. Для завантаження з GitHub Releases потрібен вхід через gh auth login.

~~~sh
cp -n .env.example .env
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
DB_PORT=15483 docker compose -p sr7test up -d --wait db
DB_PORT=15483 python cli.py test
./fetch.sh
./deploy.sh staging
./deploy.sh prod
python load.py
python verify.py
python cli.py logs results/server.jsonl
python cli.py logs missing.jsonl
~~~

Остання команда демонструє [помилку відсутнього файлу](evidence/missing.txt).
Тести створюють випадкову схему на кожен тест і видаляють її після перевірки.
Для перевірки тайм-ауту виконайте python cli.py test --timeout 0 (код 124).

Скрипт fetch.sh звіряє SHA-256 архівів, ID образів і коміти тегів v1.0.0 та v2.0.0.
Скрипт deploy.sh звіряє ID запущених контейнерів. Staging (8181/8182) має власний том PostgreSQL,
Testinfra перевіряє файл PG_VERSION, smoke.py створює та читає подання на обох версіях.
На робочому стенді (8081/8082) обидві версії використовують одну БД.
Значення POSTGRES_DB, POSTGRES_USER та POSTGRES_PASSWORD беруться з [.env.example](.env.example)
через локальну копію .env. Для наявної БД з №6 виконайте sh init_db.sh перед першим POST.

~~~sh
curl -i http://127.0.0.1:8181/submissions -H 'Content-Type: application/json' \
  -d '{"group_code":"SE-01","submission_key":"demo-001"}'
curl http://127.0.0.1:8181/submissions/1
~~~

Для GET підставте id з POST. Новий ключ дає 201, повтор з тією ж групою дає 200 і попередній id.
Інша група для зайнятого ключа, неправильний формат групи або порожній ключ дають 400.

## Відкат

Рішення ухвалює відповідальний за реліз. Підвищувати частку v2 можна лише після 20 спроб,
якщо помилок не більше 5% і p95 ≤ 250 мс. SLO серії становить 99% (198 із 200).
load.py спочатку надсилає 200 POST на v1. Команда ./deploy.sh canary вмикає FAIL_CONFIRMATION=1
тільки для робочої v2. Кожен десятий із наступних 200 POST іде на v2.
Рішення зберігається в results/decision.json. Скрипт завжди завершує експеримент відкатом.

Для ручного відновлення спрямуйте всі запити клієнта на 8081 і виконайте ./deploy.sh rollback.
Команда зупиняє v2, залишає PostgreSQL і перевіряє готовність v1. Після відкату скрипт
повторює серію на v1, читає запис за id і перевіряє повтор POST за ключем.
Для нового прогону перемістіть results у вільний каталог, виконайте ./deploy.sh prod і python load.py.
Лічильники Prometheus накопичуються від старту контейнера. Для чистого повтору перед prod
виконайте docker compose -p sr7prod -f compose.release.yml down без -v.
[Prometheus](http://localhost:9090) збирає дані щосекунди. Запит PromQL:

~~~promql
sum by (version,status) (submission_requests_total)
~~~

## Перевірка збірки

У [конвеєрі](.github/workflows/release.yml) крок Test викликає cli.py.
Код завершення pytest повертається через sys.exit. При коді 1 GitHub Actions пропускає
Build and archive та upload-artifact. Це видно у [списку кроків](evidence/ci.jsonl).
ШІ допоміг написати API, тести, конфігурацію CI, сценарій вимірювання й опис.
Результат перевірено через pytest, Testinfra, реальні HTTP-запити, журнали CI,
Prometheus та повторне читання даних після збою.

## Нотатки з роботи №6

Flask API для створення та перегляду нотаток. Дані зберігаються в PostgreSQL 16.

## Docker Compose

Потрібні Docker та Docker Compose v2.

```sh
cp -n .env.example .env
docker compose up --build -d --wait
```

Відкрийте [головну сторінку](http://localhost:8000). Параметр `--wait` чекає,
доки PostgreSQL і застосунок пройдуть перевірки доступності.

## Перевірка сервісу

```sh
docker compose ps
curl -i http://localhost:8000/health
```

`GET /health` перевіряє, чи можна прочитати таблицю `notes`. Якщо запит
успішний, навіть коли таблиця порожня, сервіс повертає HTTP 200.

```json
{"status":"ok","version":"v2"}
```

Якщо PostgreSQL недоступний або таблиці немає, сервіс повертає HTTP 503.

```json
{"error":"Database unavailable","version":"v2"}
```

Версію визначає константа `VERSION` в `app.py`. Після зміни коду
перебудуйте образ командою `docker compose up --build -d --wait`.

## Нотатки

```sh
curl http://localhost:8000/notes
curl -X POST http://localhost:8000/notes \
  -H 'Content-Type: application/json' \
  -d '{"content":"Купити каву"}'
```

Успішний POST повертає HTTP 201 і створену нотатку з полями `id` та
`content`. Порожній текст, самі пробіли або понад 1000 символів дають HTTP 400.
Повторіть GET, щоб побачити новий запис у списку.

## Налаштування

`cp -n` зберігає наявний `.env`. Пароль у `.env.example` призначений для
локального запуску. Файл `.env` не потрапляє в Git або Docker-образ.

| Змінна | Призначення |
| --- | --- |
| `APP_PORT` | Порт застосунку на комп’ютері, типово 8000 |
| `DB_HOST`, `DB_PORT` | Адреса PostgreSQL для локального Python, типово `localhost:5433` |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Назва бази, користувач і пароль |

У мережі Compose застосунок підключається до `db:5432`. Зміна параметрів
у `.env` не змінює користувача й пароль у вже створеній базі.

## Ініціалізація БД

PostgreSQL створює БД із назвою `POSTGRES_DB` та виконує `sql/init.sql`
під час першого запуску з порожнім томом. SQL створює таблицю та додає дві нотатки.

Для повторного виконання SQL у запущеному контейнері:

```sh
./init_db.sh
./init_db.sh db
```

Другий варіант явно задає назву сервісу. Повторний запуск не дублює тестові записи.

## Локальний запуск

Потрібен Python 3.12. PostgreSQL можна залишити в Docker:

```sh
cp -n .env.example .env
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
docker compose up -d --wait db
python app.py
```

Якщо контейнер застосунку вже займає порт 8000, спочатку виконайте `docker compose stop app`.
Для власного PostgreSQL задайте параметри підключення в `.env`
і виконайте `sql/init.sql` у вибраній БД перед запуском застосунку.

## Зупинка

```sh
docker compose down
```

Нотатки зберігаються в іменованому томі `postgres_data` після зупинки й перезапуску.
Команда `docker compose down -v` видаляє том разом з усіма даними.

Логи сервісів:

```sh
docker compose logs -f
```


## Перевірка змін

ШІ допоміг із кодом Flask, конфігурацією Docker Compose та документацією.
Перевірено локальний запуск, HTTP-відповіді, повторну ініціалізацію SQL
і збереження нотаток після повторного створення контейнерів.
