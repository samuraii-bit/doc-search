from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Document


async def get_by_ids_sorted(session: AsyncSession, ids: list[int]) -> list[Document]:
    """Документы по списку id, отсортированные по created_date DESC.

    id, отсутствующие в БД (рассинхрон с индексом), просто не попадают в выборку.
    """
    if not ids:
        return []
    stmt = (
        select(Document)
        .where(Document.id.in_(ids))
        .order_by(Document.created_date.desc())
    )
    result = await session.scalars(stmt)
    return list(result.all())


async def delete_by_id(session: AsyncSession, doc_id: int) -> bool:
    """Удаляет документ из БД. Возвращает True, если строка существовала."""
    result = await session.execute(delete(Document).where(Document.id == doc_id))
    await session.commit()
    return result.rowcount > 0
