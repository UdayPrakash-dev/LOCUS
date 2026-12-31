import time
from datetime import timedelta
from pathlib import Path

from opensearchpy.exceptions import ConnectionError as OpenSearchDown
from opensearchpy.helpers import BulkIndexError
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from src.config import settings
from src.database.connection import SessionLocal
from src.database.models import Chunk, Document, IndexJob
from src.ingest.chunker import chunk_sections
from src.ingest.parsers import Section, parse_markdown, parse_pdf
from src.services.indexing import create_chunk_index, delete_chunks, index_chunks
from src.services.opensearch import client


def claim_job(session: Session) -> IndexJob | None:
    """Claim the oldest pending job, or return None. The caller commits."""
    query = (
        select(IndexJob)
        .where(IndexJob.status == "pending")
        .order_by(IndexJob.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    job = session.scalar(query)

    if job is None:
        return None
    job.status = "running"
    job.attempts += 1
    job.claimed_at = func.now()
    return job


def parse_file(path: Path, file_type: str) -> list[Section]:
    """Parse a file with the the approriate parser for its type"""

    if file_type == "pdf":
        sec = parse_pdf(path)
    elif file_type == "md":
        sec = parse_markdown(path)
    else:
        raise ValueError("Invalid file type, working file types are pdf and md")

    return sec


def process_job(session: Session, job: IndexJob) -> list[Chunk]:
    """Turn a job's file into saved chunks. The caller commits."""
    doc = session.get(Document, job.doc_id)
    if not doc:
        raise ValueError("The Doc is not yet uploaded")
    file_path = Path(doc.file_path)
    # file_type = file_path.suffix.lower()

    sections = parse_file(file_path, doc.file_type)
    chunks = chunk_sections(sections)
    new_chunks = []
    for chunk in chunks:
        new_chunks.append(
            Chunk(
                id=f"{doc.id}:{doc.version}:{chunk.position}",
                doc_id=doc.id,
                doc_version=doc.version,
                position=chunk.position,
                section=chunk.section,
                text=chunk.text,
            )
        )
    # delete if any old version of chunk exists
    session.execute(delete(Chunk).where(Chunk.doc_id == doc.id))
    # put the freshly processed chunks in place
    session.add_all(new_chunks)
    session.flush()
    return new_chunks


MAX_ATTEMPTS = 3
RETRY_WAIT_SECONDS = 10
TEMPORARY_ERRORS = (OpenSearchDown, BulkIndexError)


def handle_failure(session: Session, job: IndexJob, error: Exception) -> None:
    """Retry a temporary error within attempt no of times, or mark the job and its document status as failed"""
    # first undo half finished work, and set the erroe message
    session.rollback()
    err_msg = str(error)
    job.last_error = err_msg

    # check whether it is temporary error or permanent one, if temporary try after some time.
    if isinstance(error, TEMPORARY_ERRORS) and job.attempts < MAX_ATTEMPTS:
        job.status = "pending"
        session.commit()
        time.sleep(RETRY_WAIT_SECONDS)
    else:
        job.status = "failed"
        document = session.get(Document, job.doc_id)
        document.status = "failed"
        # Here I forgot to commit,
        # so it was raising various problems,
        # so always commit after so that you can see changes to reflect in db
        session.commit()


JOB_TIMEOUT = timedelta(minutes=10)


def recover_stuck_jobs(session: Session) -> None:
    """Retry or fail jobs whose worker died. The caller commits."""
    query = (
        select(IndexJob)
        .where(IndexJob.status == "running")
        .where(
            or_(
                IndexJob.claimed_at.is_(None),
                IndexJob.claimed_at < func.now() - JOB_TIMEOUT,
            )
        )
        .with_for_update(skip_locked=True)
    )
    for job in session.scalars(query):
        job.last_error = "The worker stopped before finishing"
        if job.attempts < MAX_ATTEMPTS:
            job.status = "pending"
        else:
            job.status = "failed"
            document = session.get(Document, job.doc_id)
            document.status = "failed"


def run_once() -> bool:
    "Process one pending job. Return False if there was None."
    with SessionLocal() as session:
        job = claim_job(session)
        if not job:
            return False
        session.commit()
        try:
            doc = session.get(Document, job.doc_id)
            # if the job was to delete the doc
            if doc.deleted == True:
                # deleting chunk rows in postgres
                session.execute(delete(Chunk).where(Chunk.doc_id == doc.id))
                # delete in opensearch also
                delete_chunks(client, settings.CHUNK_INDEX, doc.id)
                doc.status = "deleted"
            else:
                # if the job was to upload the chunks into postgres and opensearch
                # put in postgres first
                chunks = process_job(session, job)

                # now in opensearch
                index_chunks(client, settings.CHUNK_INDEX, doc.title, chunks)
                # remove the chunks of older versions from opensearch
                delete_chunks(
                    client, settings.CHUNK_INDEX, doc.id, keep_version=doc.version
                )
                # done in both postgres and opensearch, now change job status to done, and doc status to indexed
                doc.status = "indexed"

            job.status = "done"
            job.last_error = None
            session.commit()
        except Exception as error:
            handle_failure(session, job, error)
        return True


def main() -> None:
    create_chunk_index(client, settings.CHUNK_INDEX)
    print("Worker Started")
    while True:
        if not run_once():
            with SessionLocal.begin() as session:
                recover_stuck_jobs(session)
            time.sleep(1)


if __name__ == "__main__":
    main()
