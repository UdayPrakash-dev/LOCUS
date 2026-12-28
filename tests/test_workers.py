import pytest
from sqlalchemy import delete, update

from src.database.connection import SessionLocal
from src.database.models import Document, IndexJob
from src.services.documents import create_document
from src.worker import claim_job


@pytest.fixture
def two_jobs():
    """Save two real pending jobs, then remove them after the test."""
    with SessionLocal() as session:
        jobs = [create_document(session, "Test", "/tmp/a.md", "md") for _ in range(2)]
        job_ids = [job.id for job in jobs]
        doc_ids = [job.doc_id for job in jobs]
        session.commit()
    yield job_ids
    with SessionLocal() as session:
        session.execute(delete(IndexJob).where(IndexJob.id.in_(job_ids)))
        session.execute(delete(Document).where(Document.id.in_(doc_ids)))
        session.commit()


def test_claimed_job_is_running(two_jobs):
    with SessionLocal() as session:
        job = claim_job(session)
        assert job.status == "Running"
        assert job.attempts == 1
        session.rollback()


def test_two_workers_get_different_jobs(two_jobs):
    with SessionLocal() as worker_a, SessionLocal() as worker_b:
        job_a = claim_job(worker_a)
        job_b = claim_job(worker_b)  # worker_a hasn't committed yet
        assert job_a.id != job_b.id
        worker_a.rollback()
        worker_b.rollback()


def test_no_pending_jobs_gives_none():
    with SessionLocal() as session:
        session.execute(update(IndexJob).values(status="done"))
        assert claim_job(session) is None
        session.rollback()  # puts the real statuses back
