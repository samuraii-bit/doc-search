"""Фикстуры функциональных тестов.

Изоляция от боевых данных:
- отдельная БД docsearch_test (создаётся здесь),
- отдельный индекс documents_test.
Окружение подменяется ДО импорта app, т.к. settings читает env при импорте.
Индексация в фикстурах — с refresh="wait_for" (ES near-real-time).
"""

import os
import re
from datetime import datetime

import asyncpg
import httpx
import pytest_asyncio
from httpx import ASGITransport

_BASE = os.environ.get(
    "POSTGRES_DSN", "postgresql+asyncpg://postgres:postgres@localhost:5432/docsearch"
)
_TEST_DB = "docsearch_test"
os.environ["POSTGRES_DSN"] = re.sub(r"/[^/?]+(\?.*)?$", f"/{_TEST_DB}", _BASE)
os.environ["ES_INDEX"] = "documents_test"
_ADMIN_DSN = re.sub(r"/[^/?]+(\?.*)?$", "/postgres", _BASE).replace("+asyncpg", "")

from sqlalchemy import text  # noqa: E402

from app.config import settings  # noqa: E402
from app.db import async_session, engine  # noqa: E402
from app.es import ensure_index, es  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base, Document  # noqa: E402


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _prepare():
    admin = await asyncpg.connect(_ADMIN_DSN)
    if not await admin.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", _TEST_DB):
        await admin.execute(f'CREATE DATABASE "{_TEST_DB}"')
    await admin.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await ensure_index()
    yield
    await es.indices.delete(index=settings.es_index, ignore_unavailable=True)
    await es.close()
    await engine.dispose()


@pytest_asyncio.fixture(loop_scope="session", autouse=True)
async def _clean():
    """Чистое состояние БД и индекса перед каждым тестом."""
    async with engine.begin() as conn:
        await conn.execute(text("TRUNCATE documents"))
    await es.delete_by_query(
        index=settings.es_index,
        query={"match_all": {}},
        refresh=True,
        conflicts="proceed",
    )
    yield


@pytest_asyncio.fixture(loop_scope="session")
async def client():
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest_asyncio.fixture(loop_scope="session")
async def seed():
    """Кладёт документ в БД и/или в индекс. В ES — с refresh='wait_for'."""

    async def _seed(
        doc_id: int,
        text_: str,
        created_date: datetime,
        rubrics: list[str] | None = None,
        in_db: bool = True,
        in_es: bool = True,
    ) -> None:
        if rubrics is None:
            rubrics = ["VK-test"]
        if in_db:
            async with async_session() as session:
                session.add(
                    Document(id=doc_id, text=text_, created_date=created_date, rubrics=rubrics)
                )
                await session.commit()
        if in_es:
            await es.index(
                index=settings.es_index,
                id=str(doc_id),
                document={"text": text_},
                refresh="wait_for",
            )

    return _seed
