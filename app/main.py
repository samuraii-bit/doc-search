from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.db import engine
from app.es import ensure_index, es
from app.models import Base
from app.routers import documents


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await ensure_index()
    yield
    await es.close()
    await engine.dispose()


app = FastAPI(
    title="Document Search Service",
    description="Простой поисковик по текстам документов (FastAPI + PostgreSQL + Elasticsearch).",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(documents.router)
