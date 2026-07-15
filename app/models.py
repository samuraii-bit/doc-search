from datetime import datetime

from sqlalchemy import ARRAY, BigInteger, DateTime, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Document(Base):
    __tablename__ = "documents"

    # id не автогенерируется: при загрузке присваивается номер строки CSV (idempotent upsert)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    rubrics: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    created_date: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
