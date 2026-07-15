# Поисковик по документам

Простой сервис полнотекстового поиска по документам.
**FastAPI** (async) + **PostgreSQL** (источник правды) + **Elasticsearch** (индекс).

## Стек
- FastAPI + uvicorn
- PostgreSQL 16, SQLAlchemy 2.0 (async, asyncpg)
- Elasticsearch 8.16 (AsyncElasticsearch)
- pytest + httpx (функциональные тесты)
- Docker Compose

## Быстрый старт (Docker)

Нужен только Docker.

```bash
# 1. Поднять api + postgres + elasticsearch (дождётся healthy у зависимостей)
docker compose up -d --build

# 2. Загрузить данные из posts.csv в БД и индекс (идемпотентно)
docker compose exec api python -m scripts.load_data
```

Сервис: <http://localhost:8000>, Swagger UI: <http://localhost:8000/docs>.

## Эндпоинты

### `GET /search?query=<текст>`
Ищет по тексту документов, возвращает до 20 документов со всеми полями БД
(`id`, `rubrics`, `text`, `created_date`), упорядоченных по `created_date` (убывание).
Пустой `query` → `422`.

```bash
curl -G "http://localhost:8000/search" --data-urlencode "query=скин"
```
> На Windows `cmd` кириллицу в URL нужно кодировать вручную, иначе uvicorn отклонит запрос:
> `curl "http://localhost:8000/search?query=%D1%81%D0%BA%D0%B8%D0%BD"`.
> В bash/WSL достаточно варианта с `--data-urlencode` выше.

### `DELETE /documents/{id}`
Удаляет документ из БД, затем из индекса. Нет документа → `404`, успех → `204`.

```bash
curl -i -X DELETE http://localhost:8000/documents/1
```

## Тесты

```bash
docker compose exec -T api pytest -q
```
Тесты используют отдельную БД `docsearch_test` и индекс `documents_test`
(боевые данные не затрагиваются).

## Документация OpenAPI

`docs.json` в корне — сгенерированная спецификация. Перегенерировать:

```bash
docker compose exec api python -m scripts.export_openapi
```

## Структура

```
app/
  config.py        # настройки (env)
  db.py            # async engine / session
  models.py        # SQLAlchemy-модель Document
  schemas.py       # Pydantic-схемы ответа
  es.py            # клиент ES, mapping, поиск/индексация/удаление
  repository.py    # выборка по id с сортировкой, удаление
  routers/documents.py  # GET /search, DELETE /documents/{id}
  main.py          # приложение + создание таблиц/индекса на старте
scripts/
  load_data.py     # загрузка posts.csv (upsert + bulk index)
  export_openapi.py
tests/             # функциональные тесты
```

## Локальный запуск без Docker

Нужны запущенные PostgreSQL и Elasticsearch. Настройки — через env (см. `.env.example`):
`POSTGRES_DSN`, `ES_URL`, `ES_INDEX`.

```bash
pip install -r requirements.txt
python -m scripts.load_data
uvicorn app.main:app --reload
```

## Данные и схема

В `posts.csv` **нет** поля `id` — при загрузке он присваивается как номер строки данных
(1-based, первый документ = `id 1`). Загрузчик идемпотентен (upsert по `id`), повторный
запуск не дублирует данные. `rubrics` в CSV — строка Python-списка, парсится в массив.
`created_date` — naive timestamp, хранится как есть.

## Трактовка ТЗ

ТЗ требует «первые 20 документов, упорядоченные по дате создания», при этом поиск идёт
по релевантности в Elasticsearch. **Релевантность и сортировка по дате конфликтуют**:
нельзя одновременно взять «самые релевантные» и «самые свежие».

Дополнительное ограничение: по структуре индекса он хранит только `id` и `text` —
даты в индексе нет, поэтому полноценная сортировка по дате на стороне ES невозможна.

**Выбранный вариант:** ES возвращает top-20 по релевантности (`size=20`), эти 20
документов достаются из БД и показываются в порядке `created_date DESC`.
То есть «20 самых релевантных, отображённых в порядке даты». Это детерминированно
и не вводит магических чисел (никакого «cap на size»).

Следствие для консистентности: если ES вернул `id`, которого уже нет в БД (например,
документ удалён из БД, но удаление из индекса не прошло), поиск просто пропускает
такой `id` и не падает.
