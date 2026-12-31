import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select

from src import worker
from src.config import settings
from src.database.connection import SessionLocal
from src.database.models import Chunk, Document, IndexJob
from src.main import app
from src.services.documents import create_document
from src.services.indexing import create_chunk_index
from src.services.opensearch import client as opensearch
from src.services.search import bm25_search

INDEX = "test_chunks"
api = TestClient(app)


@pytest.fixture
def two_documents(tmp_path, monkeypatch):
    """Save and index two documents, then remove everything after the test."""
    monkeypatch.setattr(settings, "CHUNK_INDEX", INDEX)
    opensearch.indices.delete(index=INDEX, ignore_unavailable=True)
    create_chunk_index(opensearch, INDEX)

    path = tmp_path / "guide.md"
    path.write_text("# Setup\nInstall Docker.")
    doc_ids = []
    for _ in range(2):
        with SessionLocal.begin() as session:
            job = create_document(session, "guide.md", str(path), "md")
            job_id = job.id
            doc_ids.append(job.doc_id)
        run_job(monkeypatch, job_id)
    yield doc_ids

    opensearch.indices.delete(index=INDEX)
    with SessionLocal.begin() as session:
        session.execute(delete(Chunk).where(Chunk.doc_id.in_(doc_ids)))
        session.execute(delete(IndexJob).where(IndexJob.doc_id.in_(doc_ids)))
        session.execute(delete(Document).where(Document.id.in_(doc_ids)))


def run_job(monkeypatch, job_id: int) -> None:
    """Make the worker process exactly this job."""
    monkeypatch.setattr(worker, "claim_job", lambda s: s.get(IndexJob, job_id))
    assert worker.run_once() is True


def test_deleted_document_is_no_longer_found(two_documents, monkeypatch):
    removed, kept = two_documents
    response = api.delete(f"/documents/{removed}")
    assert response.status_code == 202
    run_job(monkeypatch, response.json()["job_id"])

    results = bm25_search(opensearch, INDEX, "docker", 5)
    assert [r.id for r in results] == [f"{kept}:1:0"]  # the other one stays
    with SessionLocal() as session:
        assert session.get(Document, removed).status == "deleted"
        query = select(func.count()).select_from(Chunk).where(Chunk.doc_id == removed)
        assert session.scalar(query) == 0


def test_deleting_twice_is_404(two_documents):
    doc_id = two_documents[0]
    assert api.delete(f"/documents/{doc_id}").status_code == 202
    assert api.delete(f"/documents/{doc_id}").status_code == 404


def test_deleting_an_unknown_document_is_404():
    assert api.delete("/documents/999999999").status_code == 404
