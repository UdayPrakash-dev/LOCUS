import pytest
from sqlalchemy import delete, select, update

from src.database.connection import SessionLocal
from src.database.models import Chunk, Document, IndexJob
from src.services.documents import create_document
from src.worker import claim_job, parse_file, process_job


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
        assert job.status == "running"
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


def saved_chunks(session, doc_id: int) -> list[Chunk]:
    query = select(Chunk).where(Chunk.doc_id == doc_id).order_by(Chunk.position)
    return list(session.scalars(query))


def test_process_job_saves_chunks(tmp_path):
    path = tmp_path / "a.md"
    path.write_text("# Setup\nInstall Docker.\n# Testing\nRun pytest.")
    with SessionLocal() as session:
        job = create_document(session, "a.md", str(path), "md")
        process_job(session, job)
        chunks = saved_chunks(session, job.doc_id)
        assert [c.id for c in chunks] == [f"{job.doc_id}:1:0", f"{job.doc_id}:1:1"]
        assert [c.section for c in chunks] == ["Setup", "Testing"]
        assert chunks[0].text == "Install Docker."
        session.rollback()


def test_processing_twice_gives_no_duplicates(tmp_path):
    path = tmp_path / "a.md"
    path.write_text("# Setup\nInstall Docker.\n# Testing\nRun pytest.")
    with SessionLocal() as session:
        job = create_document(session, "a.md", str(path), "md")
        process_job(session, job)
        process_job(session, job)
        assert len(saved_chunks(session, job.doc_id)) == 2
        session.rollback()


def test_unknown_file_type_is_an_error(tmp_path):
    with pytest.raises(ValueError):
        parse_file(tmp_path / "a.docx", "docx")
