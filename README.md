# Notes

Простий веб-застосунок на Python, Flask і PostgreSQL.

## Docker Compose

Потрібні Docker та Docker Compose v2.

```sh
cp .env.example .env
docker compose up --build -d --wait
```

Застосунок: http://localhost:8000. Порт можна змінити через `APP_PORT` у `.env`.
Пароль у прикладі призначений для локального запуску.

```sh
curl http://localhost:8000/notes
curl -X POST http://localhost:8000/notes \
  -H 'Content-Type: application/json' \
  -d '{"content":"Prepare Docker homework"}'
```

`GET /` — головна сторінка, `GET /notes` — список нотаток,
`POST /notes` — додавання нотатки, `GET /health` — перевірка застосунку та БД.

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
cp .env.example .env
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
docker compose up -d --wait db
python app.py
```

Якщо `.env` уже створений, копіювати його повторно не потрібно.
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
