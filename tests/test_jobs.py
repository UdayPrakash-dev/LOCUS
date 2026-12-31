import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from src.database.connection import SessionLocal
from src.database.models import Document, IndexJob
from src.main import app
from src.services.documents import create_document

client = TestClient(app)


@pytest.fixture
def failed_job():
    """Save one failed job, then remove it after the test."""
    with SessionLocal.begin() as session:
        job = create_document(session, "a.md", "/tmp/a.md", "md")
        job.status = "failed"
        job.last_error = "No extractable text"
        job_id, doc_id = job.id, job.doc_id
    yield job_id, doc_id
    with SessionLocal.begin() as session:
        session.execute(delete(IndexJob).where(IndexJob.id == job_id))
        session.execute(delete(Document).where(Document.id == doc_id))


def test_job_status_is_returned(failed_job):
    job_id, doc_id = failed_job
    response = client.get(f"/jobs/{job_id}")
    assert response.status_code == 200
    assert response.json() == {
        "id": job_id,
        "document_id": doc_id,
        "status": "failed",
        "attempts": 0,
        "last_error": "No extractable text",
    }


def test_unknown_job_is_404():
    assert client.get("/jobs/999999999").status_code == 404


def test_job_id_must_be_a_number():
    assert client.get("/jobs/abc").status_code == 422
