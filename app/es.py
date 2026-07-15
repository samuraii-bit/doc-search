from elasticsearch import AsyncElasticsearch

from app.config import settings

# Индекс по ТЗ хранит только id + text. Русский анализатор = Snowball-стеммер
# (например "нефть" находит "нефтяной").
INDEX_MAPPING = {
    "mappings": {
        "properties": {
            "text": {"type": "text", "analyzer": "russian"},
        }
    }
}

es = AsyncElasticsearch(settings.es_url)


async def ensure_index() -> None:
    if not await es.indices.exists(index=settings.es_index):
        await es.indices.create(index=settings.es_index, body=INDEX_MAPPING)


async def index_document(doc_id: int, text: str, refresh: bool | str = False) -> None:
    await es.index(
        index=settings.es_index,
        id=str(doc_id),
        document={"text": text},
        refresh=refresh,
    )


async def delete_document(doc_id: int) -> None:
    # висячий id в индексе допустим — поиск умеет пропускать отсутствующие в БД
    await es.options(ignore_status=[404]).delete(index=settings.es_index, id=str(doc_id))


async def search_ids(query: str, size: int = 20) -> list[int]:
    resp = await es.search(
        index=settings.es_index,
        query={"match": {"text": query}},
        size=size,
        _source=False,
    )
    return [int(hit["_id"]) for hit in resp["hits"]["hits"]]
