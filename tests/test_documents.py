import pytest
from sqlalchemy import func, select

from src.database.connection import SessionLocal
from src.database.models import Document, IndexJob
from src.services.documents import create_document


def count_rows(model) -> int:
    with SessionLocal() as session:
        return session.scalar(select(func.count()).select_from(model))


def test_crash_saves_neither_row():
    documents_before = count_rows(Document)
    jobs_before = count_rows(IndexJob)

    with pytest.raises(RuntimeError):
        with SessionLocal() as session:
            create_document(session, "Test", "/tmp/test.pdf", "pdf")
            raise RuntimeError("pretend crash")

    assert count_rows(Document) == documents_before
    assert count_rows(IndexJob) == jobs_before


def test_job_belongs_to_document():
    with SessionLocal() as session:
        job = create_document(session, "Test", "/tmp/test.pdf", "pdf")
        document = session.get(Document, job.doc_id)
        assert document.title == "Test"
        assert job.doc_version == 1
        assert job.status == "pending"
        assert job.attempts == 0
        session.rollback()  # leave the database clean
