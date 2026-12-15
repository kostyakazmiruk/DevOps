# Подання робіт

ШІ використовувався для допомоги у написанні коду,
налаштуванні Docker Compose, GitHub Actions, Prometheus
та підготовці автоматизованих тестів.

Приклад, як я писав Docker Compose у своєму проєкті на NodeJs
[попереднього проєкту](https://github.com/kostyakazmiruk/ag-payment-system)


Я перевірив локально результат.
Запустив pytest, Testinfra та навантажувальне тестування. 
Виконав 600 HTTP-запитів через load.py
Змоделював збій підтвердження у v2 та перевірив
відновлення сервісу після відкату.

Після відкату додатково перевірив доступність усіх
20 подань, створених під час збою, та відсутність
дублювання записів при повторному запиті.

Ось цей код відповідає за використання наступного, якщо при тесті падає
```sh
- name: Test
  run: python cli.py test

- name: Build and archive
  run: |
    version=$(python -c 'from app import VERSION; print(VERSION)')
    docker build --label org.opencontainers.image.revision="$GITHUB_SHA" -t submissions:$version .
```

Я реалізував дві версії сервісу. 
У другій версії додав підтвердження після збереження даних. 
Під час канарі релізу 10% трафіку направив на нову версію та змоделював збій. Коли помилок стало більше 5%, а SLI впав до 90% при вимозі 99%. 
Зробив відкат на першу версію. 
Після відкату перевірив, що всі записи збереглися, а повторне подання не створює дублікатів.
Ось тут [репорт](https://github.com/kostyakazmiruk/DevOps/blob/ENG-3-submissions-canary/REPORT.md)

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
