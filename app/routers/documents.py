from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app import es, repository
from app.db import get_session
from app.schemas import DocumentOut, SearchResponse

router = APIRouter()


@router.get("/search", response_model=SearchResponse)
async def search(
    query: str = Query(min_length=1, description="Произвольный текстовый запрос"),
    session: AsyncSession = Depends(get_session),
) -> SearchResponse:
    # top-20 по релевантности из ES, затем сортировка по дате в БД (см. README "Трактовка ТЗ")
    ids = await es.search_ids(query, size=20)
    docs = await repository.get_by_ids_sorted(session, ids)
    return SearchResponse(results=[DocumentOut.model_validate(d) for d in docs])


@router.delete("/documents/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    doc_id: int,
    session: AsyncSession = Depends(get_session),
) -> Response:
    # порядок: сначала Postgres (источник правды), потом ES
    existed = await repository.delete_by_id(session, doc_id)
    if not existed:
        return Response(status_code=status.HTTP_404_NOT_FOUND)
    await es.delete_document(doc_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
