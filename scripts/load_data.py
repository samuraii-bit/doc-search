"""Идемпотентная загрузка posts.csv в Postgres и Elasticsearch.

id документа = номер строки данных в CSV (1-based, без заголовка).
Повторный запуск не дублирует данные: upsert по id в БД и index по _id в ES.
"""

import argparse
import ast
import asyncio
import csv
import sys
from datetime import datetime

from elasticsearch.helpers import async_bulk
from sqlalchemy.dialects.postgresql import insert

from app.config import settings
from app.db import async_session, engine
from app.es import ensure_index, es
from app.models import Base, Document

# text в CSV бывает длинным/многострочным — поднимаем лимит поля csv
csv.field_size_limit(10 * 1024 * 1024)

DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
DB_CHUNK = 1000


def parse_rows(csv_path: str) -> list[dict]:
    rows: list[dict] = []
    with open(csv_path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader, start=1):
            rubrics = ast.literal_eval(row["rubrics"]) if row.get("rubrics") else []
            rows.append(
                {
                    "id": i,
                    "text": row["text"],
                    "created_date": datetime.strptime(row["created_date"], DATE_FORMAT),
                    "rubrics": list(rubrics),
                }
            )
    return rows


async def upsert_db(rows: list[dict]) -> None:
    async with async_session() as session:
        for start in range(0, len(rows), DB_CHUNK):
            chunk = rows[start : start + DB_CHUNK]
            stmt = insert(Document).values(chunk)
            stmt = stmt.on_conflict_do_update(
                index_elements=[Document.id],
                set_={
                    "text": stmt.excluded.text,
                    "created_date": stmt.excluded.created_date,
                    "rubrics": stmt.excluded.rubrics,
                },
            )
            await session.execute(stmt)
        await session.commit()


async def index_es(rows: list[dict]) -> None:
    actions = (
        {"_index": settings.es_index, "_id": str(r["id"]), "_source": {"text": r["text"]}}
        for r in rows
    )
    await async_bulk(es, actions, refresh=True)


async def main(csv_path: str) -> None:
    rows = parse_rows(csv_path)
    print(f"Прочитано строк: {len(rows)}")

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await ensure_index()

    await upsert_db(rows)
    print("Postgres: upsert завершён")

    await index_es(rows)
    print("Elasticsearch: индексация завершена")

    await es.close()
    await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Загрузка posts.csv в БД и индекс")
    parser.add_argument("csv_path", nargs="?", default="posts.csv")
    args = parser.parse_args()
    try:
        asyncio.run(main(args.csv_path))
    except FileNotFoundError:
        print(f"Файл не найден: {args.csv_path}", file=sys.stderr)
        sys.exit(1)
