from datetime import datetime

from sqlalchemy import DateTime, ForeignKey
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)  # doc identifier
    title: Mapped[str]  # shown in results
    file_path: Mapped[str]  # where the uploaded doc is saved
    file_type: Mapped[str]  # pdf/docx/md
    version: Mapped[int] = mapped_column(
        default=1
    )  # starts at 1, we will keep increasing
    status: Mapped[str] = mapped_column(default="pending")  # pending, indexed or failed
    deleted: Mapped[bool] = mapped_column(
        default=False
    )  # marks a document as deleted, soft delete
    content_hash: Mapped[str | None] = mapped_column(index=True)


class Chunk(Base):
    __tablename__ = "chunks"

    id: Mapped[str] = mapped_column(
        primary_key=True
    )  # we build it, 12:1:0 - doc 12, version 1, chunk 0
    doc_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id")
    )  # which doc the chunk belongs to
    doc_version: Mapped[int]  # version of the doc
    position: Mapped[int]  # the order of the chunk in the doc
    section: Mapped[str | None]  # the heading it was under
    text: Mapped[str]  # content


class IndexJob(Base):
    __tablename__ = "index_jobs"

    id: Mapped[int] = mapped_column(primary_key=True)  # job identifier
    doc_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id")
    )  # which doc to index
    doc_version: Mapped[int]  # which version to index
    status: Mapped[str] = mapped_column(
        default="pending"
    )  # pending, running, done or failed
    attempts: Mapped[int] = mapped_column(default=0)
    last_error: Mapped[str | None]
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
