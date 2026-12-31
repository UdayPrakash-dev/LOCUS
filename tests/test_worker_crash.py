import os
import signal
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import delete, func, select

from src import worker
from src.config import settings
from src.database.connection import SessionLocal
from src.database.models import Chunk, Document, IndexJob
from src.services.documents import create_document
from src.services.indexing import create_chunk_index
from src.services.opensearch import client

INDEX = "test_chunks"

# A worker that kills itself right after OpenSearch has the chunks.
CRASHING_WORKER = """
import os, signal
from src import worker

real_index_chunks = worker.index_chunks

def index_then_die(*args):
    real_index_chunks(*args)
    os.kill(os.getpid(), signal.SIGKILL)

worker.index_chunks = index_then_die
worker.run_once()
"""


@pytest.fixture
def uploaded_job(tmp_path, monkeypatch):
    """Save one real pending job, then remove everything after the test."""
    with SessionLocal() as session:
        if session.scalar(select(IndexJob).where(IndexJob.status == "pending")):
            pytest.skip("Other jobs are pending. Let the worker finish them first.")

    path = tmp_path / "guide.md"
    path.write_text("# Setup\nInstall Docker.\n# Testing\nRun pytest.")
    with SessionLocal.begin() as session:
        job = create_document(session, "guide.md", str(path), "md")
        job_id, doc_id = job.id, job.doc_id

    monkeypatch.setattr(settings, "CHUNK_INDEX", INDEX)
    client.indices.delete(index=INDEX, ignore_unavailable=True)
    create_chunk_index(client, INDEX)
    yield job_id, doc_id

    client.indices.delete(index=INDEX)
    with SessionLocal.begin() as session:
        session.execute(delete(Chunk).where(Chunk.doc_id == doc_id))
        session.execute(delete(IndexJob).where(IndexJob.id == job_id))
        session.execute(delete(Document).where(Document.id == doc_id))


def current_state(job_id: int, doc_id: int) -> tuple[str, int, int]:
    """Return the job's status and the chunk counts in Postgres and OpenSearch."""
    client.indices.refresh(index=INDEX)
    in_opensearch = client.count(index=INDEX)["count"]
    with SessionLocal() as session:
        status = session.get(IndexJob, job_id).status
        query = select(func.count()).select_from(Chunk).where(Chunk.doc_id == doc_id)
        return status, session.scalar(query), in_opensearch


def test_job_survives_a_killed_worker(uploaded_job):
    job_id, doc_id = uploaded_job

    # 1. Run a worker in its own process. It gets killed halfway.
    result = subprocess.run(
        [sys.executable, "-c", CRASHING_WORKER],
        env={**os.environ, "CHUNK_INDEX": INDEX},
    )
    assert result.returncode == -signal.SIGKILL
    assert current_state(job_id, doc_id) == ("running", 0, 2)

    # 2. Pretend 20 minutes have passed, then recover the job.
    with SessionLocal.begin() as session:
        job = session.get(IndexJob, job_id)
        job.claimed_at = datetime.now(timezone.utc) - timedelta(minutes=20)
    with SessionLocal.begin() as session:
        worker.recover_stuck_jobs(session)

    # 3. A healthy worker finishes it: nothing lost, nothing duplicated.
    assert worker.run_once() is True
    assert current_state(job_id, doc_id) == ("done", 2, 2)
