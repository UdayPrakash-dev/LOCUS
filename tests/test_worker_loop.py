import pytest
from opensearchpy.exceptions import ConnectionError as OpenSearchDown
from sqlalchemy import delete, select

from src import worker
from src.config import settings
from src.database.connection import SessionLocal
from src.database.models import Chunk, Document, IndexJob
from src.services.documents import create_document
from src.services.indexing import create_chunk_index
from src.services.opensearch import client
from src.services.search import bm25_search

INDEX = "test_chunks"


@pytest.fixture
def pending_job(tmp_path, monkeypatch):
    """Save one real job, and make the worker claim only this one."""
    path = tmp_path / "guide.md"
    path.write_text("# Setup\nInstall Docker.")
    with SessionLocal() as session:
        job = create_document(session, "guide.md", str(path), "md")
        job_id, doc_id = job.id, job.doc_id
        session.commit()

    monkeypatch.setattr(worker, "claim_job", lambda s: s.get(IndexJob, job_id))
    monkeypatch.setattr(settings, "CHUNK_INDEX", INDEX)
    client.indices.delete(index=INDEX, ignore_unavailable=True)
    create_chunk_index(client, INDEX)
    yield job_id, doc_id

    client.indices.delete(index=INDEX)
    with SessionLocal() as session:
        session.execute(delete(Chunk).where(Chunk.doc_id == doc_id))
        session.execute(delete(IndexJob).where(IndexJob.id == job_id))
        session.execute(delete(Document).where(Document.id == doc_id))
        session.commit()


def test_uploaded_file_becomes_searchable(pending_job):
    job_id, doc_id = pending_job
    assert worker.run_once() is True

    client.indices.refresh(index=INDEX)
    results = bm25_search(client, INDEX, "docker", 5)
    assert [r.id for r in results] == [f"{doc_id}:1:0"]

    with SessionLocal() as session:
        assert session.get(IndexJob, job_id).status == "done"
        assert session.get(Document, doc_id).status == "indexed"


def test_no_job_returns_false(monkeypatch):
    monkeypatch.setattr(worker, "claim_job", lambda session: None)
    assert worker.run_once() is False


def get_status(job_id: int, doc_id: int) -> tuple[str, str]:
    with SessionLocal() as session:
        job, doc = session.get(IndexJob, job_id), session.get(Document, doc_id)
        return job.status, doc.status


def opensearch_is_down(*args):
    raise OpenSearchDown("N/A", "connection refused", Exception("refused"))


def test_missing_file_fails_with_a_reason(pending_job, tmp_path):
    job_id, doc_id = pending_job
    (tmp_path / "guide.md").unlink()

    assert worker.run_once() is True  # the worker survives
    assert get_status(job_id, doc_id) == ("failed", "failed")
    with SessionLocal() as session:
        assert "No such file" in session.get(IndexJob, job_id).last_error


def test_temporary_error_is_retried(pending_job, monkeypatch):
    job_id, doc_id = pending_job
    monkeypatch.setattr(worker, "index_chunks", opensearch_is_down)
    monkeypatch.setattr(worker, "RETRY_WAIT_SECONDS", 0)

    worker.run_once()
    assert get_status(job_id, doc_id) == ("pending", "pending")
    with SessionLocal() as session:  # the half-finished work was undone
        query = select(Chunk).where(Chunk.doc_id == doc_id)
        assert session.scalars(query).all() == []


def test_gives_up_after_the_last_attempt(pending_job, monkeypatch):
    job_id, doc_id = pending_job
    monkeypatch.setattr(worker, "index_chunks", opensearch_is_down)
    with SessionLocal.begin() as session:
        session.get(IndexJob, job_id).attempts = worker.MAX_ATTEMPTS

    worker.run_once()
    assert get_status(job_id, doc_id) == ("failed", "failed")
