from datetime import datetime, timedelta, timezone

import pytest

from src.database.connection import SessionLocal
from src.database.models import Document
from src.services.documents import create_document
from src.worker import MAX_ATTEMPTS, claim_job, recover_stuck_jobs


@pytest.fixture
def session():
    """A session whose changes are always undone."""
    with SessionLocal() as session:
        yield session
        session.rollback()


def make_running_job(session, minutes_ago: int, attempts: int):
    job = create_document(session, "a.md", "/tmp/a.md", "md")
    job.status = "running"
    job.attempts = attempts
    job.claimed_at = datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)
    session.flush()
    return job


def test_claiming_saves_the_time(session):
    create_document(session, "a.md", "/tmp/a.md", "md")
    job = claim_job(session)
    session.flush()
    assert job.claimed_at is not None


def test_stuck_job_goes_back_to_pending(session):
    job = make_running_job(session, minutes_ago=20, attempts=1)
    recover_stuck_jobs(session)
    assert job.status == "pending"


def test_recent_job_is_left_alone(session):
    job = make_running_job(session, minutes_ago=2, attempts=1)
    recover_stuck_jobs(session)
    assert job.status == "running"


def test_stuck_job_fails_after_the_last_attempt(session):
    job = make_running_job(session, minutes_ago=20, attempts=MAX_ATTEMPTS)
    recover_stuck_jobs(session)
    assert job.status == "failed"
    assert session.get(Document, job.doc_id).status == "failed"
