from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from src.database.models import Chunk, Document, IndexJob
from src.ingest.chunker import chunk_sections
from src.ingest.parsers import Section, parse_markdown, parse_pdf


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
