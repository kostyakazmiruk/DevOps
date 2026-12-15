# Notes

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
